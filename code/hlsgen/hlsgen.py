"""HLS Interstitials generator.

Serves HLS primary playlists (VOD or live) with Interstitial EXT-X-DATERANGE tags defined by named test
cases, the interstitial assets and asset lists, and the media for VOD primaries and assets, and logs every
request as one JSON line. The media are the CMAF segments made by code/content/make_content.sh, so the HLS
and DASH sides of the matrix play the same bytes.

  VOD primary:  segments of primary_main served from the vodroot; PROGRAM-DATE-TIME starts at VOD_EPOCH.
  Live primary: segments of primary_main from Livesim2 (live tfdt, segment n covers [2n, 2n+2) s since 1970);
                the generator writes the sliding window and the interstitial tags.

Every URL the generator writes carries sid=<session> so that all requests of one run are attributable,
including those a player makes for assets and asset lists. Request log: <logdir>/requests.jsonl;
GET /log?sid=<sid> returns that session's entries.

GET /apple/<sid>/<path> mirrors Apple's public interstitial sample from
https://devstreaming-cdn.apple.com/videos/streaming/examples/<path>: playlists and asset lists are fetched and
rewritten so that every playlist and asset-list request (primary, interstitial assets, the asset list) comes back
here under the same sid, while media segments and init sections point straight at Apple's CDN. This makes the
interstitial requests of players without a network log (Safari's own player, Media3) visible in the request log.

usage: python3 hlsgen.py --vodroot DIR --livesim http://localhost:8888 --port 8090 --logdir DIR
Spec: draft-pantos-hls-rfc8216bis-22, Appendix D.
"""
import argparse, json, math, os, re, threading, time, urllib.request
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode, quote, urljoin

APPLE_UP = 'https://devstreaming-cdn.apple.com/videos/streaming/examples/'

SEG = 2.0                 # segment duration (s)
MAIN = 'primary_main'       # primary asset; 60 segments, 120 s
MAIN_SEGS = 60
VOD_EPOCH = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()
ADS = {'ad_a': 8.0, 'ad_b': 8.0, 'ad_long': 32.0, 'ad_hd': 8.0, 'ad_vo': 8.0}
ADDIR = {'ad_hd': 'extra', 'ad_vo': 'extra'}          # others under <vodroot>/ads (code/content/make_extra_content.sh)
ADFMT = {'ad_hd': {'res': '1280x720', 'codecs': 'avc1.64001f'}, 'ad_vo': {'video_only': True}}
LIVE_WINDOW = 15          # segments in a live playlist
LIVE_PERIOD, LIVE_BREAK = 60, 16   # live breaks: every full UTC minute, 16 s (two 8 s ads)

# Test cases. Each interstitial: start (VOD: seconds from start; live: ignored, periodic schedule),
# dur (DURATION attribute), attrs (extra attributes written verbatim), asset ('uri:<ad>' or 'list:<a>,<b>'),
# plus error injection: 'fail' in {'asset404', 'list404', 'item404', 'empty', 'seg404'} ('seg404': the asset's second
# media segment returns 404 while its playlists load).
CASES = {
    # Baseline and attribute isolation, VOD primary
    'v-uri':        {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0'}}]},
    'v-list':       {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 16, 'asset': 'list:ad_a,ad_b', 'attrs': {'X-RESUME-OFFSET': '0'}}]},
    'v-pre':        {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 30, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'CUE': '"PRE"', 'X-RESUME-OFFSET': '0'}}]},
    'v-post':       {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 30, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'CUE': '"POST"', 'X-RESUME-OFFSET': '0'}}]},
    'v-once':       {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'CUE': '"ONCE"', 'X-RESUME-OFFSET': '0'}}]},
    'v-resume-omit': {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {}}]},
    # the same break 2 s and 4 s later, where the audio buffer ends 5 ms and 21 ms short of START-DATE instead of 11 ms
    'v-resume-omit-22': {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 22, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {}}]},
    'v-resume-omit-24': {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 24, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {}}]},
    'v-resume-pos': {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '10'}}]},
    'v-limit':      {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 32, 'asset': 'uri:ad_long', 'attrs': {'X-PLAYOUT-LIMIT': '12.0'}}]},
    'v-snap':       {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20.6, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-SNAP': '"OUT,IN"', 'X-RESUME-OFFSET': '0'}}]},
    'v-mid':        {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20.6, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0'}}]},
    'v-two':        {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0'}},
                                             {'id': 'i2', 'start': 20, 'dur': 8, 'asset': 'uri:ad_b', 'attrs': {'X-RESUME-OFFSET': '0'}}]},
    # Error handling (Appendix D.5)
    'v-asset404':   {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {}, 'fail': 'asset404'}]},
    'v-list404':    {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 16, 'asset': 'list:ad_a,ad_b', 'attrs': {}, 'fail': 'list404'}]},
    'v-item404':    {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 16, 'asset': 'list:ad_a,ad_b', 'attrs': {'X-RESUME-OFFSET': '0'}, 'fail': 'item404'}]},
    'v-empty':      {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 16, 'asset': 'list:ad_a,ad_b', 'attrs': {'X-RESUME-OFFSET': '0'}, 'fail': 'empty'}]},
    # The same two failures with a resume offset of 10 s, which D.5 sets to zero when the asset or list fails
    'v-asset404-pos': {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '10'}, 'fail': 'asset404'}]},
    'v-list404-pos': {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 16, 'asset': 'list:ad_a,ad_b', 'attrs': {'X-RESUME-OFFSET': '10'}, 'fail': 'list404'}]},
    # Seeking and navigation restrictions (4.4.5.1 CUE, D.2 X-RESTRICT, D.5 seek into the replaced range)
    'v-replay':     {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0'}}]},
    'v-seekover':   {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0'}}]},
    'v-jump':       {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0', 'X-RESTRICT': '"SKIP,JUMP"'}}]},
    'v-jump-only':  {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0', 'X-RESTRICT': '"JUMP"'}}]},
    'v-jump-again': {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0', 'X-RESTRICT': '"SKIP,JUMP"'}}]},
    'v-seekinto':   {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '10'}}]},
    # A realistic VOD schedule: pre-roll, a two-ad mid-roll, post-roll
    'v-pod':        {'mode': 'vod', 'ints': [{'id': 'pre', 'start': 0, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'CUE': '"PRE"', 'X-RESUME-OFFSET': '0'}},
                                             {'id': 'mid', 'start': 20, 'dur': 16, 'asset': 'list:ad_a,ad_b', 'attrs': {'X-RESUME-OFFSET': '0'}},
                                             {'id': 'post', 'start': 110, 'dur': 8, 'asset': 'uri:ad_b', 'attrs': {'CUE': '"POST"', 'X-RESUME-OFFSET': '0'}}]},
    # Heterogeneous assets: 1280x720 ad in a 640x360 primary; a video-only ad in a primary with audio
    'v-hd':         {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_hd', 'attrs': {'X-RESUME-OFFSET': '0'}}]},
    'v-ad-noaudio': {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_vo', 'attrs': {'X-RESUME-OFFSET': '0'}}]},
    # Failure inside an asset that started: second media segment 404
    'v-seg404':     {'mode': 'vod', 'ints': [{'id': 'i1', 'start': 20, 'dur': 8, 'asset': 'uri:ad_a', 'attrs': {'X-RESUME-OFFSET': '0'}, 'fail': 'seg404'}]},
    # Live primary
    'l-pre':        {'mode': 'live', 'ints': [{'id': 'brk', 'asset': 'uri:ad_a', 'attrs': {'CUE': '"PRE"'}, 'dur': 8}]},
    'l-list':       {'mode': 'live', 'ints': [{'id': 'brk', 'asset': 'list:ad_a,ad_b', 'attrs': {}}]},
    'l-uri':        {'mode': 'live', 'ints': [{'id': 'brk', 'asset': 'uri:ad_a', 'attrs': {}, 'dur': 8}]},
    # The same with START-DATE 0.5 s and 1.5 s into a primary segment: hls.js rounds START-DATE to the nearer segment
    # boundary when it decides whether to append the ad to the primary's buffer
    'l-uri-p05':    {'mode': 'live', 'shift': 0.5, 'ints': [{'id': 'brk', 'asset': 'uri:ad_a', 'attrs': {}, 'dur': 8}]},
    'l-uri-p15':    {'mode': 'live', 'shift': 1.5, 'ints': [{'id': 'brk', 'asset': 'uri:ad_a', 'attrs': {}, 'dur': 8}]},
    # l-uri with a shorter and a longer playlist window (20 s and 44 s instead of 30 s): hls.js ends a lost ad when its tag
    # leaves the playlist, so the length of the freeze should follow the window
    'l-uri-w10':    {'mode': 'live', 'window': 10, 'ints': [{'id': 'brk', 'asset': 'uri:ad_a', 'attrs': {}, 'dur': 8}]},
    'l-uri-w22':    {'mode': 'live', 'window': 22, 'ints': [{'id': 'brk', 'asset': 'uri:ad_a', 'attrs': {}, 'dur': 8}]},
    # l-uri with the tag held back until START-DATE is 3 s old, so that the playlist covers it when the tag first appears
    'l-uri-late':   {'mode': 'live', 'lookahead': -3, 'ints': [{'id': 'brk', 'asset': 'uri:ad_a', 'attrs': {}, 'dur': 8}]},
    'l-list-late':  {'mode': 'live', 'lookahead': -3, 'ints': [{'id': 'brk', 'asset': 'list:ad_a,ad_b', 'attrs': {}}]},
    'l-none':       {'mode': 'live', 'ints': []},
    # Diagnostic: same as l-uri and l-list, but Livesim2's availabilityStartTime is one hour before the
    # generator started, so media timestamps stay below 2^33 ticks at 90 kHz (about 26.5 h).
    'l-uri-lowts':  {'mode': 'live', 'lowts': True, 'ints': [{'id': 'brk', 'asset': 'uri:ad_a', 'attrs': {}, 'dur': 8}]},
    'l-list-lowts': {'mode': 'live', 'lowts': True, 'ints': [{'id': 'brk', 'asset': 'list:ad_a,ad_b', 'attrs': {}}]},
    # Appendix F preload: the target tag appears only 4 s before START-DATE; a preload tag covering
    # [START-DATE - 40 s, START-DATE - 25 s] names the same asset-list URI 60 s ahead; without preload a
    # client can load the list only when the target appears, about 10 s of playhead before START-DATE.
    'l-preload':    {'mode': 'live', 'lookahead': 4, 'preload': (40, 15), 'ints': [{'id': 'brk', 'asset': 'list:ad_a,ad_b', 'attrs': {}}]},
    # Joining during a break (the runner starts these runs 12 s after a full minute)
    'l-join':       {'mode': 'live', 'ints': [{'id': 'brk', 'asset': 'list:ad_a,ad_b', 'attrs': {}}]},
    'v-none':       {'mode': 'vod', 'ints': []},
}

LOCK = threading.Lock()
AST = int((time.time() - 3600) // 60 * 60)   # availabilityStartTime for the lowts diagnostic cases
VO = {}   # sessions playing the video-only diagnostic variant


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def send(self, code, body=b'', ctype='text/plain'):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Expose-Headers', '*')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)
        self.record(code)

    def record(self, code):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path.startswith('/apple/'):                      # the mirror carries the sid in the path
            q['sid'] = u.path.split('/')[2]
        e = {'t': time.time(), 'path': u.path, 'q': q, 'status': code,
             'psid': self.headers.get('X-Playback-Session-Id'), 'range': self.headers.get('Range')}
        with LOCK:
            with open(os.path.join(ARGS.logdir, 'requests.jsonl'), 'a') as f:
                f.write(json.dumps(e) + '\n')

    def do_OPTIONS(self):
        self.send_response(204)
        for k, v in (('Access-Control-Allow-Origin', '*'), ('Access-Control-Allow-Headers', '*'), ('Access-Control-Allow-Methods', 'GET, HEAD, OPTIONS')):
            self.send_header(k, v)
        self.send_header('Content-Length', '0')
        self.end_headers()

    do_HEAD = lambda self: self.do_GET()

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        parts = [p for p in u.path.split('/') if p]
        try:
            if u.path == '/log':
                sid = q.get('sid')
                rows = [json.loads(l) for l in open(os.path.join(ARGS.logdir, 'requests.jsonl'))] if os.path.exists(os.path.join(ARGS.logdir, 'requests.jsonl')) else []
                return self.send(200, json.dumps([r for r in rows if r['q'].get('sid') == sid]), 'application/json')
            if parts[:1] == ['apple'] and len(parts) >= 3:      # /apple/<sid>/<path under Apple's examples/>
                return self.apple(parts[1], '/'.join(parts[2:]), u.query)
            if parts[:1] == ['p'] and len(parts) == 3:          # /p/<case>/<master|video|audio>.m3u8
                return self.primary(parts[1], parts[2], q)
            if parts[:1] == ['asset'] and len(parts) == 3:      # /asset/<ad>/<master|video|audio>.m3u8
                return self.asset(parts[1], parts[2], q)
            if parts[:1] == ['list'] and len(parts) == 2:       # /list/<case>.json
                return self.assetlist(parts[1][:-5], q)
            if parts[:1] == ['dash'] and len(parts) == 2:       # /dash/<case>.mpd, static DASH diagnostics
                return self.send(200, dash_vod(parts[1][:-4], q.get('sid', ''), q.get('attr')), 'application/dash+xml')
            if parts[:1] == ['media']:                          # /media/<asset path>/<file>
                rel = os.path.normpath('/'.join(parts[1:]))
                p = os.path.join(ARGS.vodroot, rel)
                if rel.startswith('..') or not os.path.isfile(p) or q.get('fail') == 'seg404':
                    return self.send(404)
                return self.send(200, open(p, 'rb').read(), 'application/dash+xml' if p.endswith('.mpd') else 'video/mp4')
        except KeyError:
            return self.send(404)
        return self.send(404)

    # ---- mirror of Apple's interstitial sample ----------------------------------------------------------
    def apple(self, sid, rel, query):
        up = APPLE_UP + rel + (('?' + query) if query else '')
        local = f'{ARGS.base}/apple/{sid}/'
        try:
            with urllib.request.urlopen(up, timeout=15) as r:
                body, ctype = r.read(), r.headers.get('Content-Type', 'application/octet-stream')
        except urllib.error.HTTPError as e:
            return self.send(e.code)
        except Exception:
            return self.send(502)
        if rel.endswith('.json'):
            return self.send(200, body.decode().replace(APPLE_UP, local), 'application/json')
        if not rel.endswith('.m3u8'):
            return self.send(200, body, ctype)
        def fix(uri):          # playlists stay on the mirror, everything else goes to Apple's CDN
            path = urlparse(uri).path
            if path.endswith(('.m3u8', '.json')):
                return uri.replace(APPLE_UP, local)
            return urljoin(up, uri)
        out = []
        for line in body.decode().splitlines():
            if line.startswith('#'):
                line = re.sub(r'(URI|X-ASSET-URI|X-ASSET-LIST)="([^"]+)"', lambda m: f'{m.group(1)}="{fix(m.group(2))}"', line)
            elif line.strip():
                line = fix(line.strip())
            out.append(line)
        return self.send(200, '\n'.join(out) + '\n', 'application/vnd.apple.mpegurl')

    # ---- primary playlists -------------------------------------------------------------------------
    def primary(self, case, name, q):
        c = CASES[case]
        sid = q.get('sid', '')
        if name == 'master.m3u8':
            return self.send(200, master(f'/p/{case}', sid, video_only=q.get('vo') == '1'), 'application/vnd.apple.mpegurl')
        rep = {'video.m3u8': '0', 'audio.m3u8': '1'}[name]
        if q.get('vo') == '1':
            VO[sid] = '&vo=1'
        body = vod_primary(case, c, rep, sid) if c['mode'] == 'vod' else live_primary(case, c, rep, sid)
        return self.send(200, body, 'application/vnd.apple.mpegurl')

    def asset(self, ad, name, q):
        sid = q.get('sid', '')
        if q.get('fail') == 'asset404' or ad not in ADS:
            return self.send(404)
        if name == 'master.m3u8':
            extra = {k: q[k] for k in q if k.startswith('_HLS_') or k == 'fail'}
            fmt = ADFMT.get(ad, {})
            return self.send(200, master(f'/asset/{ad}', sid, extra=extra, video_only=q.get('vo') == '1' or fmt.get('video_only', False),
                                         res=fmt.get('res', '640x360'), codecs=fmt.get('codecs', 'avc1.64001e')), 'application/vnd.apple.mpegurl')
        rep = {'video.m3u8': '0', 'audio.m3u8': '1'}[name]
        n = int(ADS[ad] / SEG)
        d = ADDIR.get(ad, 'ads')
        lines = ['#EXTM3U', '#EXT-X-VERSION:7', f'#EXT-X-TARGETDURATION:{int(SEG)}', '#EXT-X-PLAYLIST-TYPE:VOD',
                 '#EXT-X-MEDIA-SEQUENCE:1', f'#EXT-X-MAP:URI="/media/{d}/{ad}/init-{rep}.mp4?sid={sid}"']
        for k in range(1, n + 1):
            bad = '&fail=seg404' if q.get('fail') == 'seg404' and k == 2 else ''
            lines += [f'#EXTINF:{SEG:.3f},', f'/media/{d}/{ad}/chunk-{rep}-{k}.m4s?sid={sid}{bad}']
        lines.append('#EXT-X-ENDLIST')
        return self.send(200, '\n'.join(lines) + '\n', 'application/vnd.apple.mpegurl')

    def assetlist(self, case, q):
        sid, iid = q.get('sid', ''), q.get('_HLS_interstitial_id', '')
        c = CASES[case]
        it = next((i for i in c['ints'] if i['id'] == iid.split('-')[0]), c['ints'][0])
        fail = it.get('fail')
        if fail == 'list404':
            return self.send(404)
        ads = it['asset'].split(':', 1)[1].split(',')
        assets = [] if fail == 'empty' else [
            {'URI': f'{ARGS.base}/asset/{a}/master.m3u8?sid={sid}' + ('&fail=asset404' if fail == 'item404' and j == 0 else ''),
             'DURATION': ADS[a]} for j, a in enumerate(ads)]
        return self.send(200, json.dumps({'ASSETS': assets}), 'application/json')


# Static DASH cases (ISO/IEC 23009-1:2026, 5.16): the VOD primary with one Alternative MPD event at 20 s (event
# timescale 1000, active interval 8 s, earliestResolutionTimeOffset 10 s) that points straight at an ad MPD (no
# List MPD). Each case varies one attribute; expected outcomes follow Table 57 (APDA, APDadj, RT):
#   dv-uri     replace, @uri, maxDuration 8 s, clip           ad 8 s, RT = PRT + APDA = 28
#   dv-url     same, address in @url (the draft's semantics-table name; dash.js PR 4868 reads only this)
#   dv-insert  insert, no maxDuration                          ad 8 s, RT = PRTA = 20
#   dv-maxdur  replace, 32 s ad, maxDuration 12 s              ad 12 s, RT = 32
#   dv-return  replace, returnOffset 4 s                       ad 8 s, RT = PRT + RO = 24
#   dv-zero    replace, maxDuration 0                          not executed: no ad, no ad request
#   dv-once    replace, executeOnce, replay after seek back    executed once
#   dv-replay  replace, executeOnce absent, same seek back     executed again
#   dv-nojump  replace, noJump 1, seek from 3 s to 40 s        executed before playback continues at 40 s
#   dv-seekover same seek without noJump (informative control)
#   dv-late    replace, maxDuration 8 s, clip, seek to 23 s    PRTA = 23: APDadj = 5 s, ad 5 s, RT = PRT + APDA = 25
# '&attr=url' on the request writes @url instead of @uri (used only for the dash.js pull-request build).
DASH_CASES = {
    'dv-uri':      {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="8000" clip="true"', 'attr': 'uri'},
    'dv-url':      {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="8000" clip="true"', 'attr': 'url'},
    'dv-insert':   {'el': 'InsertPresentation', 'ad': 'ads/ad_a', 'a': ''},
    'dv-maxdur':   {'el': 'ReplacePresentation', 'ad': 'ads/ad_long', 'a': 'maxDuration="12000" clip="true"'},
    'dv-return':   {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="8000" returnOffset="4000"'},
    'dv-zero':     {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="0"'},
    'dv-once':     {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="8000" clip="true" executeOnce="true"'},
    'dv-replay':   {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="8000" clip="true"'},
    'dv-nojump':   {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="8000" clip="true" noJump="1"'},
    'dv-seekover': {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="8000" clip="true"'},
    'dv-late':     {'el': 'ReplacePresentation', 'ad': 'ads/ad_a', 'a': 'maxDuration="8000" clip="true"'},
}


def dash_vod(case, sid, attr=None):
    c = DASH_CASES[case]
    attr = c.get('attr') or attr or 'uri'
    scheme = 'insert' if c['el'] == 'InsertPresentation' else 'replace'
    mpd = open(os.path.join(ARGS.vodroot, MAIN, 'manifest.mpd')).read()
    ad = f"{ARGS.base}/media/{c['ad']}/manifest.mpd?sid={sid}"
    ev = (f'<EventStream schemeIdUri="urn:mpeg:dash:event:alternativeMPD:{scheme}:2025" timescale="1000">'
          f'<Event presentationTime="20000" duration="8000" id="1"><{c["el"]} {attr}="{ad}" '
          f'earliestResolutionTimeOffset="10000" {c["a"]}/></Event></EventStream>')
    # the schema's order is ProgramInformation, BaseURL, Location, PatchLocation, ServiceDescription, ..., Period
    mpd = mpd.replace('<ServiceDescription', f'<BaseURL>{ARGS.base}/media/{MAIN}/</BaseURL>\n\t<ServiceDescription', 1)
    mpd = mpd.replace('<AdaptationSet id="0"', ev + '\n\t\t<AdaptationSet id="0"', 1)
    mpd = mpd.replace('$Number$.m4s"', '$Number$.m4s?sid=' + sid + '"')
    return mpd


def master(base, sid, extra=None, video_only=False, res='640x360', codecs='avc1.64001e'):
    x = ('&' + urlencode(extra)) if extra else ''
    if video_only:      # diagnostic variant (?vo=1): no audio rendition
        return '\n'.join(['#EXTM3U', '#EXT-X-VERSION:7', '#EXT-X-INDEPENDENT-SEGMENTS',
                          f'#EXT-X-STREAM-INF:BANDWIDTH={330000 if res == "640x360" else 660000},CODECS="{codecs}",RESOLUTION={res},FRAME-RATE=30.000',
                          f'{base}/video.m3u8?sid={sid}{x}&vo=1', '']).encode()
    return '\n'.join([
        '#EXTM3U', '#EXT-X-VERSION:7', '#EXT-X-INDEPENDENT-SEGMENTS',
        f'#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",NAME="main",LANGUAGE="en",DEFAULT=YES,AUTOSELECT=YES,CHANNELS="2",URI="{base}/audio.m3u8?sid={sid}{x}"',
        f'#EXT-X-STREAM-INF:BANDWIDTH={720000 if res != "640x360" else 400000},CODECS="{codecs},mp4a.40.2",RESOLUTION={res},FRAME-RATE=30.000,AUDIO="aud"',
        f'{base}/video.m3u8?sid={sid}{x}', '']).encode()


def daterange(case, it, start_t, sid, dur=None):
    """One Interstitial EXT-X-DATERANGE line. start_t is the epoch time of START-DATE."""
    kind, val = it['asset'].split(':', 1)
    iid = it['id'] if 'start' in it else f"{it['id']}-{int(start_t)}"
    fail = it.get('fail')
    if kind == 'uri':
        a = f'{ARGS.base}/asset/{val}/master.m3u8?sid={sid}&_HLS_interstitial_id={quote(iid)}' + (f'&fail={fail}' if fail in ('asset404', 'seg404') else '') + (VO.get(sid, ''))
        asset = f'X-ASSET-URI="{a}"'
    else:
        asset = f'X-ASSET-LIST="{ARGS.base}/list/{case}.json?sid={sid}&_HLS_interstitial_id={quote(iid)}"'
    d = dur if dur is not None else it.get('dur', LIVE_BREAK)
    attrs = [f'ID="{iid}"', 'CLASS="com.apple.hls.interstitial"', f'START-DATE="{iso(start_t)}"', f'DURATION={d:.1f}', asset]
    attrs += [f'{k}={v}' for k, v in it['attrs'].items()]
    return '#EXT-X-DATERANGE:' + ','.join(attrs)


def vod_primary(case, c, rep, sid):
    lines = ['#EXTM3U', '#EXT-X-VERSION:7', f'#EXT-X-TARGETDURATION:{int(SEG)}', '#EXT-X-PLAYLIST-TYPE:VOD',
             '#EXT-X-MEDIA-SEQUENCE:1', f'#EXT-X-PROGRAM-DATE-TIME:{iso(VOD_EPOCH)}',
             f'#EXT-X-MAP:URI="/media/{MAIN}/init-{rep}.mp4?sid={sid}"']
    lines += [daterange(case, it, VOD_EPOCH + it['start'], sid) for it in c['ints']]
    for k in range(1, MAIN_SEGS + 1):
        lines += [f'#EXTINF:{SEG:.3f},', f'/media/{MAIN}/chunk-{rep}-{k}.m4s?sid={sid}']
    lines.append('#EXT-X-ENDLIST')
    return '\n'.join(lines) + '\n'


def live_primary(case, c, rep, sid):
    now = time.time()
    ast = AST if c.get('lowts') else 0              # Livesim2 availabilityStartTime (epoch s)
    pre = f'start_{ast}/' if ast else ''
    last = int((now - ast) // SEG) - 1              # newest complete segment
    first = last - c.get('window', LIVE_WINDOW) + 1
    lines = ['#EXTM3U', '#EXT-X-VERSION:7', f'#EXT-X-TARGETDURATION:{int(SEG)}', f'#EXT-X-MEDIA-SEQUENCE:{first}',
             f'#EXT-X-PROGRAM-DATE-TIME:{iso(ast + first * SEG)}',
             f'#EXT-X-MAP:URI="{ARGS.livesim}/livesim2/{pre}{MAIN}/init-{rep}.mp4"']
    # Breaks from the first whose date range still reaches into the window, up to live edge + one period (every client
    # sees the next break early). RFC8216bis 6.2.1: a DATERANGE MUST NOT be removed while any date in its range maps
    # to a segment in the playlist. In batches before cur4 the tag went as soon as START-DATE left the window.
    wstart = ast + first * SEG
    t0 = math.floor(wstart / LIVE_PERIOD) * LIVE_PERIOD
    ahead = c.get('lookahead', LIVE_PERIOD)
    for bt in range(int(t0), int(now) + LIVE_PERIOD + 1, LIVE_PERIOD):
        if 'preload' in c:
            back, pdur = c['preload']
            iid = f'brk-{bt}'
        if 'preload' in c and bt - back + pdur > wstart:
            lines.append('#EXT-X-DATERANGE:' + ','.join([f'ID="pre-{bt}"', 'CLASS="com.apple.hls.preload"', f'START-DATE="{iso(bt - back)}"',
                         f'DURATION={pdur:.1f}', f'X-URI="{ARGS.base}/list/{case}.json?sid={sid}&_HLS_interstitial_id={quote(iid)}"',
                         f'X-TARGET-ID="{iid}"', 'X-TARGET-CLASS="com.apple.hls.interstitial"']))
        if bt - now > ahead:
            continue
        for it in c['ints']:
            at = bt + c.get('shift', 0)
            if at + it.get('dur', LIVE_BREAK) > wstart:
                lines.append(daterange(case, it, at, sid, dur=it.get('dur', LIVE_BREAK)))
    for n in range(first, last + 1):
        lines += [f'#EXTINF:{SEG:.3f},', f'{ARGS.livesim}/livesim2/{pre}{MAIN}/chunk-{rep}-{n}.m4s']
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--vodroot', required=True)
    ap.add_argument('--livesim', default='http://localhost:8888')
    ap.add_argument('--port', type=int, default=8090)
    ap.add_argument('--logdir', required=True)
    ARGS = ap.parse_args()
    ARGS.base = f'http://localhost:{ARGS.port}'
    os.makedirs(ARGS.logdir, exist_ok=True)
    print(f'hlsgen on {ARGS.port}, {len(CASES)} cases', flush=True)
    ThreadingHTTPServer(('', ARGS.port), H).serve_forever()
