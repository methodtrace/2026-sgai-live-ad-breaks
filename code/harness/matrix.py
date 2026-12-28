"""Run the conformance matrix: every (case, player, repetition) in the plan, two at a time.

Each run writes <out>/<sid>.json.gz: the browser trace from run.js plus the server-side record for that
session (hlsgen request log for HLS cases, Livesim2 SGAI session for DASH cases).

usage: python3 matrix.py --out DIR [--reps 3] [--only CASE,...] [--players p,...] [--workers 2]
Needs: harness server on :8000, hlsgen on :8090, Livesim2 on :8888 (see code/README.md).
"""
import argparse, gzip, json, os, subprocess, sys, time, urllib.request, uuid
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
HLSGEN = os.environ.get('SGAIC_HLSGEN', 'http://localhost:8090')
HLS = HLSGEN + '/p/{case}/master.m3u8?sid={sid}'
DASH = 'http://localhost:8888/livesim2/{opt}/primary_main/manifest.mpd?sessionId={sid}{interests}'
APPLE = 'https://devstreaming-cdn.apple.com/videos/streaming/examples/interstitial-sample/mvp_interstitial_sample.m3u8'
APPLE_LOCAL = 'http://localhost:8090/apple/{sid}/interstitial-sample/mvp_interstitial_sample.m3u8'

# case: (kind, seconds, actions) ; actions are [ms after first 'playing', 'seek', primary seconds]
PLAN = {
    'v-none': ('hls', 40, []), 'v-uri': ('hls', 45, []), 'v-list': ('hls', 45, []),
    'v-pre': ('hls', 30, []), 'v-post': ('hls', 30, [[3000, 'seek', 112]]),
    'v-once': ('hls', 60, [[32000, 'seek', 10]]),
    'v-resume-omit': ('hls', 45, []), 'v-resume-pos': ('hls', 45, []), 'v-limit': ('hls', 50, []),
    'v-snap': ('hls', 45, []), 'v-two': ('hls', 45, []),
    'v-asset404': ('hls', 40, []), 'v-list404': ('hls', 40, []), 'v-item404': ('hls', 40, []), 'v-empty': ('hls', 40, []),
    'l-none': ('hls', 90, []), 'l-uri': ('hls', 90, []), 'l-list': ('hls', 90, []),
    'v-mid': ('hls', 45, []),              # control for v-snap: START-DATE at 20.6 s without X-SNAP
    'l-preload': ('hls', 90, []),
    'l-join': ('hls', 60, []),             # started 12 s after a full UTC minute (see ALIGN)
    # diagnostics: video-only variant of the stall cases, low-timestamp live
    'v-resume-omit-vo': ('hls', 45, []), 'v-asset404-vo': ('hls', 40, []), 'v-uri-vo': ('hls', 45, []),
    'l-uri-lowts': ('hls', 90, []), 'l-list-lowts': ('hls', 90, []),
    'l-uri-p05': ('hls', 90, []), 'l-uri-p15': ('hls', 90, []),    # START-DATE inside a segment
    # diagnostics: playlist window of 20 s and 44 s (l-uri has 30 s); omitted X-RESUME-OFFSET with the break at 22 s and 24 s
    'l-uri-w10': ('hls', 90, []), 'l-uri-w22': ('hls', 90, []), 'v-resume-omit-22': ('hls', 45, []), 'v-resume-omit-24': ('hls', 45, []),
    # diagnostics: the tag listed only once the playlist covers START-DATE; a failed ad with a resume offset; JUMP without SKIP
    'l-uri-late': ('hls', 90, []), 'l-list-late': ('hls', 90, []), 'v-asset404-pos': ('hls', 40, []), 'v-list404-pos': ('hls', 40, []),
    'v-jump-only': ('hls', 40, [[3000, 'seek', 40]]),
    'l-uri-vo': ('hls', 90, []), 'l-list-vo': ('hls', 90, []),
    'd-sgai': ('dash', 90, []),            # sgai_p60:16, interests match: two 8 s ads
    'd-noad': ('dash', 90, []),            # sgai_p60:16, no interests: /sgai/ads answers 404
    'd-resolve': ('dash', 90, []),         # sgai_p60:16;resolve=10: earliestResolutionTimeOffset 10 s
    'd-none': ('dash', 90, []),            # plain live, no SGAI
    'apple': ('apple', 60, []),            # Apple's public interstitial sample (anchor)
    'apple-local': ('apple', 60, []),      # the same sample through hlsgen's /apple/ mirror, so its interstitial requests are logged
    # static DASH VOD with one Alternative MPD replace event at 20 s pointing straight at ad_a (no List MPD):
    # dv-uri writes the schema attribute @uri, dv-url the @url of the draft's semantics table (dash.js PR 4868)
    'dv-uri': ('dashstatic', 40, []), 'dv-url': ('dashstatic', 40, []),
    # second pass: seeking, navigation restrictions, replay, multi-break VOD, heterogeneous and failing
    # assets, live pre-roll (HLS); ISO/IEC 23009-1:2026 5.16 timing attributes and a live mid-break join (DASH)
    'v-replay': ('hls', 60, [[32000, 'seek', 10]]),          # control for v-once: no CUE=ONCE, so it plays again
    'v-seekover': ('hls', 40, [[3000, 'seek', 40]]),         # informative control for v-jump
    'v-jump': ('hls', 40, [[3000, 'seek', 40]]),             # X-RESTRICT=JUMP: seek across START-DATE
    'v-jump-again': ('hls', 60, [[32000, 'seek', 5], [36000, 'seek', 40]]),   # JUMP after the interstitial was played
    'v-seekinto': ('hls', 40, [[3000, 'seek', 24]]),         # D.5: seek into the replaced range 20 to 30 s
    'v-pod': ('hls', 85, [[50000, 'seek', 105]]),            # PRE + two-ad mid-roll at 20 s + POST
    'v-hd': ('hls', 45, []), 'v-ad-noaudio': ('hls', 45, []), 'v-seg404': ('hls', 45, []),
    'l-pre': ('hls', 90, []),
    'dv-insert': ('dashstatic', 40, []), 'dv-maxdur': ('dashstatic', 50, []), 'dv-return': ('dashstatic', 40, []),
    'dv-zero': ('dashstatic', 40, []), 'dv-once': ('dashstatic', 60, [[32000, 'seek', 10]]),
    'dv-replay': ('dashstatic', 60, [[32000, 'seek', 10]]), 'dv-nojump': ('dashstatic', 40, [[3000, 'seek', 40]]),
    'dv-seekover': ('dashstatic', 40, [[3000, 'seek', 40]]), 'dv-late': ('dashstatic', 40, [[3000, 'seek', 23]]),
    'd-join': ('dash', 60, []),            # sgai_p60:16, started 12 s after a full UTC minute (see ALIGN)
    # a live HLS interstitial stream from an independent source, URL given with --ext-url (code/external/external_source.sh)
    'ext-live': ('ext', 120, []),
}
DASHOPT = {'d-join': ('sgai_p60:16', '&interests=travel,sailing'), 'd-sgai': ('sgai_p60:16', '&interests=travel,sailing'), 'd-noad': ('sgai_p60:16', ''),
           'd-resolve': ('sgai_p60:16;resolve=10', '&interests=travel,sailing'), 'd-none': ('', '')}
# Live runs start at a fixed second of the UTC minute so that every machine sees the same phase of the break
# schedule (breaks start on full minutes and last 8 or 16 s). Players start about 6 s (hls.js) to 20 s (Shaka)
# behind the live edge, so a run started at second 40 has its playhead at second 20 to 34: past the break, with
# the next one 26 to 40 s of playhead ahead.
# DASH players start 6 to 8 s behind the live edge, so a DASH join at second 12 has its playhead about 5 s into the 16 s
# event.
ALIGN = {'l-join': 12, 'd-join': 12}   # start the run at this second of the UTC minute
for _c in ('l-uri', 'l-list', 'l-none', 'l-preload', 'l-pre', 'l-uri-lowts', 'l-list-lowts', 'l-uri-vo', 'l-list-vo', 'l-uri-p05', 'l-uri-p15',
           'l-uri-w10', 'l-uri-w22', 'l-uri-late', 'l-list-late', 'd-sgai', 'd-noad', 'd-resolve', 'd-none'):
    ALIGN[_c] = 40
PLAYERS = {'hls': ['hlsjs', 'shaka', 'videojs'], 'apple': ['hlsjs', 'shaka', 'videojs'], 'dash': ['shaka', 'dashjs', 'dashjs-pr4868', 'videojs'],
           'dashstatic': ['shaka', 'dashjs', 'dashjs-pr4868', 'videojs'], 'ext': ['hlsjs', 'shaka', 'videojs']}
# second-pass cases run only in the implementing players (fallback is already covered by v-uri, dv-uri, d-sgai)
SECOND = {'v-replay', 'v-seekover', 'v-jump', 'v-jump-again', 'v-seekinto', 'v-pod', 'v-hd', 'v-ad-noaudio', 'v-seg404',
          'l-pre', 'dv-insert', 'dv-maxdur', 'dv-return', 'dv-zero', 'dv-once', 'dv-replay', 'dv-nojump', 'dv-seekover',
          'dv-late', 'd-join'}
NONIMPL = {'videojs', 'dashjs'}
if os.environ.get('SGAIC_NOINPLACE'):     # hls.js with interstitialAppendInPlace: false (player.html hlsjs-noinplace)
    for k in ('hls', 'apple', 'ext'):
        PLAYERS[k] = PLAYERS[k] + ['hlsjs-noinplace']
EXT_URL = None
if os.environ.get('SGAIC_BROWSER') == 'webkit':     # Playwright's WebKit: also its native HLS player (no interstitials)
    for k in ('hls', 'apple', 'ext'):
        PLAYERS[k] = PLAYERS[k] + ['native']
if os.environ.get('SGAIC_VJ10'):     # Video.js 10 media elements only (player.html vj10-*); hlsjs-video implements interstitials
    PLAYERS = {'hls': ['vj10-hlsjs', 'vj10-spf'], 'apple': ['vj10-hlsjs', 'vj10-spf'], 'ext': ['vj10-hlsjs', 'vj10-spf'],
               'dash': ['vj10-dash'], 'dashstatic': ['vj10-dash']}
    NONIMPL = NONIMPL | {'vj10-spf', 'vj10-dash'}
SAFARI = os.environ.get('SGAIC_BROWSER') == 'safari'
if SAFARI:     # the real Safari through safaridriver (run_safari.py): Apple's own interstitial player, HLS only
    PLAYERS = {'hls': ['native'], 'apple': ['native'], 'ext': ['native'], 'dash': [], 'dashstatic': []}


def players_for(case):
    ps = PLAYERS[PLAN[case][0]]
    return [p for p in ps if p not in NONIMPL] if case in SECOND else ps


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.loads(r.read())
    except Exception as e:
        return {'error': str(e)}


def safari_reset():
    """After a failed Safari run its WebDriver session can stay paired, and every later run then fails. Stop safaridriver, Safari and
    webinspectord, the system's link between the two, so that the next run starts a fresh session; macOS starts webinspectord again when needed."""
    for c in (['pkill', '-x', 'safaridriver'], ['osascript', '-e', 'tell application "Safari" to quit'],
              ['pkill', '-x', 'Safari'], ['pkill', '-x', 'webinspectord']):
        try:
            subprocess.run(c, capture_output=True, timeout=20)
        except Exception:
            pass
        time.sleep(2)


def one(case, player, rep, out):
    kind, secs, act = PLAN[case]
    if case in ALIGN:
        now = time.time()
        time.sleep((ALIGN[case] - now % 60) % 60)
    # The random part keeps the server logs of two batches apart that run at the same time
    sid = f'{case}-{player}-r{rep}-{int(time.time())}x{uuid.uuid4().hex[:8]}'
    if kind == 'hls':
        src = HLS.format(case=case[:-3] if case.endswith('-vo') else case, sid=sid) + ('&vo=1' if case.endswith('-vo') else '')
    elif kind == 'dash':
        opt, ints = DASHOPT[case]
        src = DASH.format(opt=opt, sid=sid, interests=ints).replace('/livesim2//', '/livesim2/')
    elif kind == 'ext':
        src = EXT_URL
    elif kind == 'dashstatic':
        src = f'http://localhost:8090/dash/{case}.mpd?sid={sid}'
        if player == 'dashjs-pr4868' and case in SECOND:    # the PR reads only @url; test its other behaviors
            src += '&attr=url'
    elif case == 'apple-local':
        src = APPLE_LOCAL.format(sid=sid)
    else:
        src = APPLE
    tmp = os.path.join(out, sid + '.tmp.json')
    runner = [sys.executable, os.path.join(HERE, 'run_safari.py')] if SAFARI else ['node', os.path.join(HERE, 'run.js')]
    cmd = runner + [player, src, str(secs), tmp] + ([json.dumps(act)] if act else [])
    p = subprocess.run(cmd, cwd=HERE, timeout=secs + 120, stderr=subprocess.PIPE, text=True)
    if p.returncode:      # the last lines say why
        raise RuntimeError(f'{os.path.basename(cmd[1])} exit {p.returncode}: ' + ' / '.join(p.stderr.strip().splitlines()[-6:])[-900:])
    r = json.load(open(tmp)); os.remove(tmp)
    r.update({'case': case, 'rep': rep, 'sid': sid, 'kind': kind, 'src': src})
    if kind in ('hls', 'dashstatic') or case == 'apple-local':
        r['server'] = get(f'{HLSGEN}/log?sid={sid}')
    elif kind == 'dash':
        r['server'] = get(f'http://localhost:8888/api/sgai/sessions/{sid}')
    with gzip.open(os.path.join(out, sid + '.json.gz'), 'wt') as f:
        json.dump(r, f)
    return sid


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True); ap.add_argument('--reps', type=int, default=3)
    ap.add_argument('--only'); ap.add_argument('--players'); ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--ext-url', help='live HLS interstitial stream for the ext-live case')
    ap.add_argument('--resume', action='store_true', help='skip (case, player, rep) that already have a trace in --out')
    a = ap.parse_args(); a.out = os.path.abspath(a.out); os.makedirs(a.out, exist_ok=True)
    EXT_URL = a.ext_url
    cases = a.only.split(',') if a.only else [c for c in PLAN if c != 'ext-live' or EXT_URL]
    if 'ext-live' in cases and not EXT_URL:
        ap.error('ext-live needs --ext-url')
    jobs = [(c, p, r) for r in range(1, a.reps + 1) for c in cases for p in players_for(c)
            if not a.players or p in a.players.split(',')]
    if a.resume:
        have = {f.rsplit('-', 1)[0] for f in os.listdir(a.out) if f.endswith('.json.gz')}
        jobs = [j for j in jobs if f'{j[0]}-{j[1]}-r{j[2]}' not in have]
    print(f'{len(jobs)} runs', flush=True)
    with ThreadPoolExecutor(1 if SAFARI else a.workers) as ex:      # safaridriver allows one session at a time
        dead = 0      # Safari cases in a row that failed every try; after three the rest is skipped, not waited out

        def safe(j):
            global dead
            if dead >= 3:
                return f'SKIPPED {j}: Safari failed three cases in a row'
            tries = 6 if SAFARI else 1
            for attempt in range(1, tries + 1):
                try:
                    sid = one(*j, a.out); dead = 0
                    return sid
                except Exception as e:
                    err = f'FAILED {j}: {str(e)[:1000]}'
                    if SAFARI:
                        safari_reset()
                        print(f'   reset Safari after: {err}' + (', retrying' if attempt < tries else ''), flush=True)
            if SAFARI:
                dead += 1
            return err
        lost = 0
        for i, sid in enumerate(ex.map(safe, jobs), 1):
            print(f'{i}/{len(jobs)} {sid}', flush=True)
            lost += sid.startswith(('FAILED', 'SKIPPED'))
    if lost:
        sys.exit(f'{lost} of {len(jobs)} runs left no trace')
