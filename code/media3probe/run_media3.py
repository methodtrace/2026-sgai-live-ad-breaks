"""Run the matrix cases in Media3 (ExoPlayer) on an Android emulator or device, through adb.

For each (case, repetition): starts the probe app with the stream URL, waits for its trace, pulls it,
attaches the server-side record (hlsgen request log, Livesim2 SGAI session) and writes
<out>/<sid>.json.gz in the same format as code/harness/matrix.py, with player "media3".

The emulator reaches the computer's servers through adb reverse (localhost:8090, 8888 inside the emulator
map to the computer), so the same URLs work as in the browser runs.

usage: python3 run_media3.py --out DIR [--reps 3] [--only CASE,...] [--adb PATH] [--apk PATH] [--ext-url URL]

Ports 8090 and 8888 are always reversed; for --ext-url on localhost its port is reversed too, plus any
ports given with --reverse (for example the ad origin of the external source, 8001).
"""
import argparse, gzip, json, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'harness'))
import matrix  # noqa: E402  (PLAN, DASHOPT and URL patterns shared with the browser runs)

PKG = 'org.sgaiconformance.probe'
EXT_URL = None
ADB = 'adb'
FILES = f'/sdcard/Android/data/{PKG}/files'
CASES = ['v-none', 'v-uri', 'v-list', 'v-pre', 'v-post', 'v-once', 'v-resume-omit', 'v-resume-pos', 'v-limit', 'v-snap',
         'v-mid', 'v-two', 'v-asset404', 'v-list404', 'v-item404', 'v-empty', 'l-none', 'l-uri', 'l-list', 'l-preload',
         'l-join', 'd-sgai', 'd-none', 'dv-uri', 'dv-url', 'apple', 'apple-local',
         'v-replay', 'v-seekover', 'v-jump', 'v-jump-again', 'v-seekinto', 'v-pod', 'v-hd', 'v-ad-noaudio', 'v-seg404', 'l-pre']
QUICK = ['v-none', 'v-uri', 'v-list', 'v-resume-omit', 'v-asset404', 'v-post', 'v-snap', 'v-mid', 'l-list', 'l-join', 'd-sgai',
         'dv-uri', 'apple', 'apple-local', 'v-jump', 'v-seekinto', 'v-pod', 'v-hd', 'v-ad-noaudio', 'l-pre']


def adb(*args, check=True, capture=True):
    r = subprocess.run([ADB] + list(args), check=check, capture_output=capture, text=True, timeout=120)
    return r.stdout.strip() if capture else ''


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.loads(r.read())
    except Exception as e:
        return {'error': str(e)}


def one(case, rep, out):
    kind, secs, act = matrix.PLAN[case]
    if case in matrix.ALIGN:
        time.sleep((matrix.ALIGN[case] - time.time() % 60) % 60)
    sid = f'{case}-media3-r{rep}-{int(time.time())}'
    if kind == 'hls':
        src = matrix.HLS.format(case=case, sid=sid)
    elif kind == 'dash':
        opt, ints = matrix.DASHOPT[case]
        src = matrix.DASH.format(opt=opt, sid=sid, interests=ints).replace('/livesim2//', '/livesim2/')
    elif kind == 'dashstatic':
        src = f'http://localhost:8090/dash/{case}.mpd?sid={sid}'
    elif kind == 'ext':
        if not EXT_URL:
            raise RuntimeError('ext-live needs --ext-url')
        src = EXT_URL
    elif case == 'apple-local':
        src = matrix.APPLE_LOCAL.format(sid=sid)
    else:
        src = matrix.APPLE
    adb('shell', 'am', 'force-stop', PKG)
    reverse()        # the reverse mapping can vanish between runs, and the device then gets no stream
    host_ms = int(time.time() * 1000)
    try:
        dev_ms = int(adb('shell', 'date', '+%s%3N'))
    except Exception:
        dev_ms = host_ms     # clock offset unknown; recorded as 0
    cmd = ['shell', 'am', 'start', '-W', '-n', f'{PKG}/.MainActivity', '--es', 'url', f"'{src}'", '--es', 'sid', sid,
           '--ei', 'secs', str(secs), '--es', 'kind', 'dash' if kind.startswith('dash') else 'hls']
    if act:
        cmd += ['--es', 'act', "'" + json.dumps(act).replace(' ', '') + "'"]
    adb(*cmd)
    deadline = time.time() + secs + 60
    while time.time() < deadline:
        time.sleep(3)
        if adb('shell', 'ls', f'{FILES}/{sid}.done', check=False).endswith('.done'):
            break
    tmp = os.path.join(out, sid + '.tmp.json')
    adb('pull', f'{FILES}/{sid}.json', tmp)
    r = json.load(open(tmp)); os.remove(tmp)
    r.update({'case': case, 'rep': rep, 'sid': sid, 'kind': kind, 'clock_offset_ms': dev_ms - host_ms,
              'device': adb('shell', 'getprop', 'ro.product.model') + ' / Android ' + adb('shell', 'getprop', 'ro.build.version.release')})
    r['adb_reverse'] = adb('reverse', '--list', check=False)
    if kind in ('hls', 'dashstatic') or case == 'apple-local':
        r['server'] = get(f'http://localhost:8090/log?sid={sid}')
    elif kind == 'dash':
        r['server'] = get(f'http://localhost:8888/api/sgai/sessions/{sid}')
    with gzip.open(os.path.join(out, sid + '.json.gz'), 'wt') as f:
        json.dump(r, f)
    adb('shell', 'rm', '-f', f'{FILES}/{sid}.json', f'{FILES}/{sid}.done', check=False)
    if any(n.get('ev') == 'fail' and 'localhost' in n.get('url', '') and 'ConnectException' in n.get('err', '') for n in r.get('net', [])):
        os.remove(os.path.join(out, sid + '.json.gz'))
        raise ConnectionError('the phone could not reach the servers (adb reverse); trace discarded')
    return sid


PORTS = set()


def reverse():
    have = adb('reverse', '--list', check=False)
    for p in sorted(PORTS):
        if f'tcp:{p} tcp:{p}' not in have:
            adb('reverse', f'tcp:{p}', f'tcp:{p}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True); ap.add_argument('--reps', type=int, default=3)
    ap.add_argument('--only'); ap.add_argument('--adb', default='adb'); ap.add_argument('--apk')
    ap.add_argument('--ext-url'); ap.add_argument('--reverse', default='', help='extra ports to reverse, comma separated')
    a = ap.parse_args(); ADB = a.adb; EXT_URL = a.ext_url; os.makedirs(a.out, exist_ok=True)
    devs = [l for l in adb('devices').splitlines()[1:] if l.strip().endswith('device')]
    if not devs:
        sys.exit('no Android device or emulator is connected (adb devices shows none)')
    if a.apk:
        adb('install', '-r', '-g', a.apk)
    PORTS |= {8090, 8888} | {int(x) for x in a.reverse.split(',') if x}
    if EXT_URL and ('//localhost:' in EXT_URL or '//127.0.0.1:' in EXT_URL):
        PORTS.add(int(EXT_URL.split('//', 1)[1].split('/', 1)[0].split(':')[1]))
    reverse()
    adb('shell', 'settings', 'put', 'global', 'stay_on_while_plugged_in', '7', check=False)
    cases = a.only.split(',') if a.only else CASES
    jobs = [(c, r) for r in range(1, a.reps + 1) for c in cases]
    print(f'{len(jobs)} runs on {devs[0].split()[0]}', flush=True)
    bad = 0
    for i, (c, r) in enumerate(jobs, 1):
        for attempt in (1, 2):
            try:
                print(f'{i}/{len(jobs)} {one(c, r, a.out)}', flush=True); bad = 0
                break
            except ConnectionError as e:
                print(f'{i}/{len(jobs)} {c} r{r}: {e}' + ('; resetting adb reverse and retrying' if attempt == 1 else ''), flush=True)
                adb('reverse', '--remove-all', check=False); reverse()
            except Exception as e:
                print(f'{i}/{len(jobs)} FAILED {c} r{r}: {e}', flush=True)
                break
        else:
            bad += 1
            if bad >= 3:
                sys.exit('stopped: three runs in a row could not reach the servers. Check that the servers run '
                         '(docs/RUNNING.md) and that adb sees the phone, then rerun.')
