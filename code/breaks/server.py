"""Stream server for the break tests: one live timeline per session, one ad break, HLS Interstitials or DASH Alternative MPD.

Every property of the stream comes from the URL, so a test plan is a list of parameter sets and not a list of cases.
A session starts with T0 seconds of program already published, and the break lies at a known media time.
  /s/<sid>/<spec>/master.m3u8 | main.mpd     spec: key=value pairs joined by ','
  seg     primary segment duration in s (2, 4, 6)          win   playlist window in s
  phase   break position inside its segment, 0 to 1        lead  seconds between the tag's first listing and the live edge reaching the break
  form    uri | list1 | list2                              res   absent | equal (X-RESUME-OFFSET = length of the break)
  snap    none | both                                      cut   seconds into the ad at which an early return is asked for (0: none)
  mech    guided | stitched (the same break put into the playlist or MPD by the server: the control; phase must be 0)
  delay   seconds that the ad decision takes.  Guided: the asset list or ad MPD is answered that late.  Stitched: the server asks when the break is
          announced, and if the answer is not there when the live edge reaches the break, the program runs on
  fail    none | error (the asset list or ad MPD is answered with HTTP 500) | empty (HLS: a list without ads).  Stitched: the program runs on
  drop, dropat   the network is gone for drop seconds, from dropat seconds after the live edge reached the break: every request of the
          session, playlists included, has its connection closed without an answer
  dropform  refuse: the connection is closed at once.  hang: the request gets no answer until the network is back, and is then served
  avail   DASH: open serves any segment; strict answers 404 until the segment's availability time (5.3.9.5.3)
changes to a break that has been announced (chg), all published once the live edge reaches change_edge():
  end      the ad ends X = 20 s in.  HLS: a second tag with the same ID adds X-PLAYOUT-LIMIT and X-RESUME-OFFSET.  DASH: status="update", maxDuration = X
  extend   a break limited to X grows by 8 s.  HLS cannot change a limit already sent (4.4.5.1), so a second interstitial starts at X.  DASH: update, maxDuration = X + 8
  zero     the break is called off.  HLS: the second tag adds X-PLAYOUT-LIMIT=0 and X-RESUME-OFFSET=0.  DASH: update, maxDuration = 0
  drop     the break is called off by removing the tag or the event (allowed while its dates lie past the playlist, 6.2.1)
  swap     ad_a gives way to ad_b.  HLS: the tag is removed and one with a new ID takes its place.  DASH: update with a new uri
  when     before: listed 18 s before the live edge reaches the break; late: 4 s before it; during: listed cutlead seconds before the edge reaches the point of change, while the ad plays
  cutform  bare: the second HLS tag holds only ID and the new attributes; full: every attribute.  DASH, full: Event@duration changes too
  cutlead  a DASH client may rely on a manifest until minimumUpdatePeriod (2 s) after it was fetched (5.4.1), so 2 or more
  pid      new: in stitched DASH the program Period after the break gets a new id when its start moves (diagnostic)
  ann      stitched DASH.  early: every Period of the break is listed, with its start, lead seconds ahead.  open: a Period is listed 4 s before it starts
           and the last one listed has no duration, so a change never moves or removes a Period whose start was published (5.3.2.1)
cut=N is the same as chg=end,when=during with X = N.
usage: server.py <coded media dir> <player packages dir> <port>
"""
import json, os, sys, threading, time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
MEDIA, PKG, PORT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3])
HERE = os.path.dirname(os.path.abspath(__file__))
EPOCH, T0, BREAK0 = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp(), 66, 108
LEN = {'ad_a': 8, 'ad_b': 8, 'ad_l': 32}
S, LOG, SPEC, L = {}, {}, {}, threading.Lock()
DEF = {'seg': 2, 'win': 36, 'phase': 0, 'lead': 40, 'form': 'uri', 'res': 'absent', 'snap': 'none', 'cut': 0, 'delay': 0, 'ad': 'ad_a', 'mech': 'guided', 'cutform': 'bare', 'cutlead': 0, 'chg': 'none', 'when': 'during', 'maxdur': 'equal', 'pid': 'keep', 'ann': 'early', 'attr': 'uri', 'fail': 'none', 'drop': 0, 'dropat': 0, 'dropform': 'refuse', 'avail': 'open'}


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def parse(spec):
    c = dict(DEF)
    for kv in filter(None, spec.split(',')):
        k, v = kv.split('=')
        c[k] = v if isinstance(DEF[k], str) else float(v)
    c['seg'] = int(c['seg'])
    c['ads'] = {'uri': [c['ad']], 'list1': [c['ad']], 'list2': ['ad_a', 'ad_b']}[c['form']]
    c['at'], c['len'] = BREAK0 + c['phase'] * c['seg'], sum(LEN[a] for a in c['ads'])
    if c['cut'] and c['chg'] == 'none': c['chg'] = 'end'
    c['x'] = int(c['cut']) or 20
    if c['chg'] == 'extend': c['len'] = c['x']
    return c


def change_edge(c):
    """Live edge at which the change is published (None: no change)."""
    if c['chg'] == 'none': return None
    return c['at'] - {'before': 18, 'late': 4}[c['when']] if c['when'] != 'during' else c['at'] + c['x'] - c['cutlead']


def changed(c, e): return c['chg'] != 'none' and e >= change_edge(c)


def content(c, e, proto):
    """The break as announced at live edge e: [(program, seconds)]."""
    if c['chg'] == 'none' or not changed(c, e): return [(a, LEN[a]) for a in c['ads']] if c['chg'] != 'extend' else [(c['ad'], c['x'])]
    if c['chg'] == 'end': return [(c['ad'], c['x'])]
    if c['chg'] == 'swap': return [('ad_b', LEN['ad_b'])]
    if c['chg'] == 'extend': return [(c['ad'], c['x']), ('ad_a', 8)] if proto == 'hls' and c['mech'] == 'guided' else [(c['ad'], c['x'] + 8)]
    return []          # zero, drop


def unfilled(c): return c['fail'] != 'none' or c['delay'] > c['lead']          # a stitcher has no ad to insert


def edge(sid):
    with L:
        t = S.setdefault(sid, time.time())
    return T0 + time.time() - t


def self_note(sid, what):
    with L: LOG.setdefault(sid, []).append([time.time(), what])


class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass

    def out(self, body, ctype='application/vnd.apple.mpegurl', code=200):
        body = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        for k, v in (('Content-Type', ctype), ('Content-Length', len(body)), ('Access-Control-Allow-Origin', '*'), ('Cache-Control', 'no-store')):
            self.send_header(k, str(v))
        self.end_headers()
        if self.command != 'HEAD': self.wfile.write(body)

    do_HEAD = lambda self: self.do_GET()

    def do_GET(self):
        path = self.path.split('?')[0]; p = path.strip('/').split('/')
        base = f'http://localhost:{PORT}'
        try:
            if p[0] in ('s', 'm', 'ad') and self.dropped(p): return
            if p[0] == 'page':
                return self.out(open(os.path.join(HERE, 'page.html'), 'rb').read(), 'text/html')
            if p[0] == 'pkg':
                f = os.path.normpath(os.path.join(PKG, *p[1:])); assert f.startswith(PKG)
                return self.out(open(f, 'rb').read(), 'text/javascript')
            if p[0] == 'log':
                return self.out(json.dumps({'t0': S.get(p[1]), 'log': LOG.get(p[1], [])}), 'application/json')
            if p[0] == 'm':          # /m/<sid>/<prog>/<file>: init, chunk-<rep>-<k>, cat-<rep>-<g>-<k> (g chunks as one segment) or run-
                f = p[3]; self.note(p[1], f'{p[2]}/{f}')
                if self.too_early(p[1], p[2], f): self_note(p[1], f'early {p[2]}/{f}'); return self.out('', code=404)
                if f.startswith('cat'):
                    _, rep, g, k = f[:-4].split('-'); g, k = int(g), int(k)
                    fs = [f'chunk-{rep}-{(k - 1) * g + j + 1}.m4s' for j in range(g)]
                elif f.startswith('run'):          # run-<rep>-<first chunk>-<chunks>: after a break the program's segments start at its end
                    _, rep, k, g = f[:-4].split('-'); fs = [f'chunk-{rep}-{int(k) + j}.m4s' for j in range(int(g))]
                else:
                    fs = [f]
                return self.out(b''.join(open(os.path.join(MEDIA, p[2], x), 'rb').read() for x in fs), 'video/mp4')
            if p[0] == 'ad':         # /ad/<sid>/<prog>/master|0|1.m3u8 or ad.mpd
                self.note(p[1], f'{p[2]}/{p[3]}')
                if p[3] == 'ad.mpd':
                    return self.out(admpd([p[2]], p[1], base), 'application/dash+xml')
                if p[3] == 'master.m3u8': return self.out(master())
                n, r = LEN[p[2]] // 2, p[3][0]
                return self.out('\n'.join(['#EXTM3U', '#EXT-X-VERSION:7', '#EXT-X-TARGETDURATION:2', '#EXT-X-PLAYLIST-TYPE:VOD', '#EXT-X-MEDIA-SEQUENCE:1',
                                           f'#EXT-X-MAP:URI="{base}/m/{p[1]}/{p[2]}/init-{r}.mp4"'] +
                                          [f'#EXTINF:2.000,\n{base}/m/{p[1]}/{p[2]}/chunk-{r}-{k}.m4s' for k in range(1, n + 1)] + ['#EXT-X-ENDLIST', '']))
            if p[0] == 's':
                sid, c, f = p[1], parse(p[2]), p[3]
                if f in ('list.json', 'break.mpd'):
                    self.note(sid, f); time.sleep(c['delay'])
                    if c['fail'] == 'error': return self.out('', code=500)
                    if f == 'break.mpd': return self.out(admpd(c['ads'], sid, base), 'application/dash+xml')
                    return self.out(json.dumps({'ASSETS': [{'URI': f'{base}/ad/{sid}/{a}/master.m3u8', 'DURATION': LEN[a]} for a in c['ads'] if c['fail'] != 'empty']}), 'application/json')
                if f == 'master.m3u8': return self.out(master())
                if f == 'main.mpd': self_note(sid, 'main.mpd'); return self.out(mpd(sid, c, base, p[2]), 'application/dash+xml')
                return self.out(hls(sid, c, base, p[2], f[0]))
        except (FileNotFoundError, AssertionError, KeyError, IndexError):
            pass
        self.out('', code=404)

    def note(self, sid, what): self_note(sid, what)

    def too_early(self, sid, prog, f):
        """Stitched DASH with avail=strict: is the end of this segment still ahead of the live edge?"""
        c = SPEC.get(sid)
        if not c or c['avail'] != 'strict' or c['mech'] != 'stitched' or f.startswith('init'): return False
        n = [int(x) for x in f[:-4].split('-')[2:]]
        if prog == 'main': end = n[0] * n[1] * 2 if f.startswith('cat') else (n[0] + 1) * 2
        else:
            t = c['at']
            for a, d in content(c, edge(sid), 'dash'):
                if a == prog: break
                t += d
            end = t + n[-1] * 2
        return end > edge(sid) + 0.05

    def dropped(self, p):
        if p[0] == 's': SPEC[p[1]] = parse(p[2])
        c = SPEC.get(p[1])
        if not c or not c['drop'] or not 0 <= edge(p[1]) - c['at'] - c['dropat'] < c['drop']: return False
        self_note(p[1], 'dropped ' + '/'.join(p[2:] if p[0] != 's' else p[3:]))
        if c['dropform'] == 'hang': time.sleep(max(0, c['at'] + c['dropat'] + c['drop'] - edge(p[1]))); return False
        self.close_connection = True
        return True


def master():
    return '\n'.join(['#EXTM3U', '#EXT-X-VERSION:7', '#EXT-X-INDEPENDENT-SEGMENTS',
                      '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="a",NAME="m",DEFAULT=YES,AUTOSELECT=YES,CHANNELS="2",URI="1.m3u8"',
                      '#EXT-X-STREAM-INF:BANDWIDTH=400000,CODECS="avc1.64001e,mp4a.40.2",RESOLUTION=640x360,FRAME-RATE=30.000,AUDIO="a"', '0.m3u8', ''])


def stitched(c, e):
    """[(start, length, program, first 2 s chunk)] of the stitched timeline, published up to live edge e, and the end of the break."""
    g, br = c['seg'], [] if unfilled(c) else content(c, e, 'any'); end = c['at'] + sum(n for _, n in br)
    out, t = [], 0
    while t < c['at']: out.append((t, g, 'main', t // 2 + 1)); t += g
    for a, n in br:
        for k in range(1, n // 2 + 1): out.append((t, 2, a, k)); t += 2
    while t + g <= e: out.append((t, g, 'main', int(t) // 2 + 1)); t += g
    return [x for x in out if x[0] + x[1] <= e], end


def hls_stitched(sid, c, base, r):
    x, _ = stitched(c, edge(sid)); lo = max(0, next((i for i, y in enumerate(x) if y[0] + y[1] > x[-1][0] + x[-1][1] - c['win']), 0))
    disc = sum(x[i][2] != x[i - 1][2] for i in range(1, lo + 1))
    o = ['#EXTM3U', '#EXT-X-VERSION:7', f'#EXT-X-TARGETDURATION:{c["seg"]}', f'#EXT-X-MEDIA-SEQUENCE:{lo + 1}', f'#EXT-X-DISCONTINUITY-SEQUENCE:{disc}']
    for i in range(lo, len(x)):
        t, d, a, k = x[i]
        if i == lo or a != x[i - 1][2]:
            o += ([] if i == lo else ['#EXT-X-DISCONTINUITY']) + [f'#EXT-X-MAP:URI="{base}/m/{sid}/{a}/init-{r}.mp4"', f'#EXT-X-PROGRAM-DATE-TIME:{iso(EPOCH + t)}']
        o.append(f'#EXTINF:{d:.3f},\n{base}/m/{sid}/{a}/run-{r}-{k}-{d // 2}.m4s')
    return '\n'.join(o) + '\n'


def hls(sid, c, base, spec, r):
    if c['mech'] == 'stitched': return hls_stitched(sid, c, base, r)
    e, g = edge(sid), c['seg'] // 2
    last = int(e // c['seg']); first = max(1, last - int(c['win'] // c['seg']) + 1); start = (first - 1) * c['seg']
    o = ['#EXTM3U', '#EXT-X-VERSION:7', f'#EXT-X-TARGETDURATION:{c["seg"]}', f'#EXT-X-MEDIA-SEQUENCE:{first}',
         f'#EXT-X-PROGRAM-DATE-TIME:{iso(EPOCH + start)}', f'#EXT-X-MAP:URI="{base}/m/{sid}/main/init-{r}.mp4"']
    covered = last * c['seg']          # a tag with lead 0 comes with the segment that holds the break
    if (covered > c['at'] or e >= c['at'] - c['lead'] and c['lead'] > 0) and c['at'] + c['len'] + 8 > start:
        ch = changed(c, e); uri = lambda ad: f'X-ASSET-URI="{base}/ad/{sid}/{ad}/master.m3u8"'
        asset = uri(c['ads'][0]) if c['form'] == 'uri' else f'X-ASSET-LIST="{base}/s/{sid}/{spec}/list.json"'
        def tag(i, at, n, asset, *more): return [f'ID="{i}"', 'CLASS="com.apple.hls.interstitial"', f'START-DATE="{iso(EPOCH + at)}"', f'DURATION={n:.1f}', asset, *more]
        def put(a): o.append('#EXT-X-DATERANGE:' + ','.join(a))
        more = ([f'X-RESUME-OFFSET={c["len"]:.1f}'] if c['res'] == 'equal' or c['chg'] == 'extend' else []) + (['X-SNAP="OUT,IN"'] if c['snap'] == 'both' else [])
        if c['chg'] == 'extend': more.append(f'X-PLAYOUT-LIMIT={c["x"]:.1f}')
        first_tag = tag('b1', c['at'], c['len'], asset, *more)
        if ch and c['chg'] == 'swap': put(tag('b2', c['at'], LEN['ad_b'], uri('ad_b'), *more))
        elif not (ch and c['chg'] == 'drop'): put(first_tag)
        if ch and c['chg'] in ('end', 'zero'):
            x = c['x'] if c['chg'] == 'end' else 0
            put((first_tag if c['cutform'] == 'full' else ['ID="b1"']) + [f'X-PLAYOUT-LIMIT={x:.1f}', f'X-RESUME-OFFSET={x:.1f}'])
        if ch and c['chg'] == 'extend': put(tag('b2', c['at'] + c['x'], 8, uri('ad_a'), 'X-RESUME-OFFSET=8.0'))
        if ch: self_note(sid, 'change listed')
    o += [f'#EXTINF:{c["seg"]:.3f},\n{base}/m/{sid}/main/cat-{r}-{g}-{k}.m4s' for k in range(first, last + 1)]
    return '\n'.join(o) + '\n'


AS = ('<AdaptationSet id="{r}" contentType="{ct}" segmentAlignment="true" startWithSAP="1" mimeType="{ct}/mp4"><SegmentTemplate timescale="1000" duration="{d}" startNumber="1" '
      'initialization="{b}/init-{r}.mp4" media="{b}/{pat}"/><Representation id="{r}" codecs="{co}" bandwidth="{bw}" {x}/></AdaptationSet>')


def sets(b, d, pat):
    return (AS.format(r=0, ct='video', d=d, b=b, pat=pat.format(r=0), co='avc1.64001e', bw=300000, x='width="640" height="360" frameRate="30"') +
            AS.format(r=1, ct='audio', d=d, b=b, pat=pat.format(r=1), co='mp4a.40.2', bw=64000, x='audioSamplingRate="48000"'))


def admpd(ads, sid, base):
    """A static MPD. One ad: one Period. Two ads: two regular Periods, so that no imported MPD is involved."""
    ps = ''.join(f'<Period id="{a}" duration="PT{LEN[a]}S">{sets(f"{base}/m/{sid}/{a}", 2000, "chunk-{r}-$Number$.m4s")}</Period>' for a in ads)
    return (f'<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static" profiles="urn:mpeg:dash:profile:isoff-live:2011" minBufferTime="PT2S" '
            f'mediaPresentationDuration="PT{sum(LEN[a] for a in ads)}S">{ps}</MPD>')


def mpd(sid, c, base, spec):
    e = edge(sid); ev = tail = ''; dur = ''
    main = lambda extra='', first=1: sets(f"{base}/m/{sid}/main", c["seg"] * 1000, "cat-{r}-" + str(c["seg"] // 2) + "-$Number$.m4s").replace('startNumber="1"', f'startNumber="{first}"{extra}')
    ch = changed(c, e)
    if c['mech'] == 'stitched':
        br = [] if unfilled(c) else content(c, e, 'dash')
        if c['ann'] == 'open':
            t, ps = c['at'], []
            for a, n in br: ps.append((t, a)); t += n
            ps = [x for x in ps + [(t, 'main')] if x[0] <= e + 4] if br else []; dur = f' duration="PT{int(c["at"])}S"' if ps else ''
            for i, (t, a) in enumerate(ps):
                d = f' duration="PT{int(ps[i + 1][0] - t)}S"' if i + 1 < len(ps) else ''
                body = main(f' presentationTimeOffset="{int(t * 1000)}"', int(t) // c['seg'] + 1) if a == 'main' else sets(f'{base}/m/{sid}/{a}', 2000, 'chunk-{r}-$Number$.m4s')
                tail += f'<Period id="{"p1" if a == "main" else a}" start="PT{int(t)}S"{d}>{body}</Period>'
        elif e >= c['at'] - c['lead'] and br:
            t = c['at']; dur = f' duration="PT{int(t)}S"'
            for a, n in br:
                tail += f'<Period id="{a}" start="PT{int(t)}S" duration="PT{int(n)}S">{sets(f"{base}/m/{sid}/{a}", 2000, "chunk-{r}-$Number$.m4s")}</Period>'; t += n
            tail += f'<Period id="p1{"b" if ch and c["pid"] == "new" else ""}" start="PT{int(t)}S">{main(f" presentationTimeOffset={chr(34)}{int(t * 1000)}{chr(34)}", int(t) // c["seg"] + 1)}</Period>'
    elif e >= c['at'] - c['lead'] and not (ch and c['chg'] == 'drop'):
        n = sum(x for _, x in content(c, e, 'dash')); full = ch and c['cutform'] == 'full' and n
        uri = f'{base}/ad/{sid}/ad_b/ad.mpd' if ch and c['chg'] == 'swap' else f'{base}/s/{sid}/{spec}/break.mpd'
        ev = (f'<EventStream schemeIdUri="urn:mpeg:dash:event:alternativeMPD:replace:2025" timescale="1000"><Event presentationTime="{int(c["at"] * 1000)}" '
              f'duration="{int((n if full else c["len"]) * 1000)}" id="1"{" status=" + chr(34) + "update" + chr(34) if ch else ""}><ReplacePresentation {c["attr"]}="{uri}" '
              f'earliestResolutionTimeOffset="20000"{"" if c["maxdur"] == "absent" and not ch else f" maxDuration={chr(34)}{int(n * 1000)}{chr(34)}"} clip="true"/></Event></EventStream>')
    if ch: self_note(sid, 'change listed')
    return (f'<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="dynamic" profiles="urn:mpeg:dash:profile:isoff-live:2011" minBufferTime="PT2S" '
            f'availabilityStartTime="{iso(S[sid] - T0)}" publishTime="{iso(time.time())}" minimumUpdatePeriod="PT2S" timeShiftBufferDepth="PT{int(c["win"])}S" suggestedPresentationDelay="PT12S">'
            f'<Period id="p0" start="PT0S"{dur}>{ev}{main()}</Period>{tail}'
            f'<UTCTiming schemeIdUri="urn:mpeg:dash:utc:direct:2014" value="{iso(time.time())}"/></MPD>')


if __name__ == '__main__':
    ThreadingHTTPServer(('', PORT), H).serve_forever()
