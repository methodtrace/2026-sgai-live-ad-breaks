"""Play the break streams (code/breaks) in Media3 on an Android emulator or phone, through adb. Writes the same files as code/breaks/run.js.
usage: run_breaks.py <plan.json> <out dir> <server port> [--adb PATH] [--apk PATH] [--reps N] [--only REGEX on the run id] [--until UNIX TIME]     (skips runs already in the out dir)
The stream server (code/breaks/server.py) runs on the computer; adb reverse makes its port reachable from the phone as localhost."""
import argparse, json, os, re, subprocess, sys, time, urllib.request
PKG = 'org.sgaiconformance.probe'; FILES = f'/sdcard/Android/data/{PKG}/files'
ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('out'); ap.add_argument('port')
ap.add_argument('--adb', default='adb'); ap.add_argument('--apk'); ap.add_argument('--reps', type=int, default=99); ap.add_argument('--only', default=''); ap.add_argument('--until', type=float, help='Unix time after which no run starts')
A = ap.parse_args()


def adb(*args, check=True, timeout=60):
    return subprocess.run([A.adb, *args], check=check, capture_output=True, text=True, timeout=timeout).stdout.strip()


def one(j, path):
    sid = re.sub(r'[^\w-]', '_', j['id']) + f'-{int(time.time() * 1000)}'
    url = f"http://localhost:{A.port}/s/{sid}/{j['spec']}/{'main.mpd' if j['proto'] == 'dash' else 'master.m3u8'}"
    adb('shell', 'am', 'force-stop', PKG); adb('reverse', f'tcp:{A.port}', f'tcp:{A.port}')
    adb('shell', 'am', 'start', '-W', '-n', f'{PKG}/.MainActivity', '--es', 'url', f"'{url}'", '--es', 'sid', sid, '--ei', 'secs', str(j['secs']), '--es', 'kind', j['proto'], '--es', 'mode', 'frames', *(['--ez', 'again', 'true'] if j['player'].endswith(':again') else []))
    end = time.time() + j['secs'] + 45
    while not adb('shell', 'ls', f'{FILES}/{sid}.done', check=False).endswith('.done'):
        if time.time() > end: raise TimeoutError('no trace')
        time.sleep(2)
    tmp = path + '.part'; adb('pull', f'{FILES}/{sid}.json', tmp); r = json.load(open(tmp)); os.remove(tmp)
    adb('shell', 'rm', '-f', f'{FILES}/{sid}.json', f'{FILES}/{sid}.done', check=False)
    E = [[e['t'], 'error' if e['type'] == 'AD_ERROR' else e['type'], e['data']] for e in r['events'] if e['src'] == 'ads' or e['type'] in ('error', 'discontinuity')]
    with urllib.request.urlopen(f'http://localhost:{A.port}/log/{sid}', timeout=10) as f: log = json.load(f)
    json.dump({'job': j, 'F': r['F'], 'E': E, 'V': r['version'], 'server': log, 'released': r['released'], 'reader': r['reader'], 'ua': r['ua']}, open(path, 'w'))
    return len(r['F']), r['reader']


if __name__ == '__main__':
    if not [x for x in adb('devices').splitlines()[1:] if x.strip().endswith('device')]: sys.exit('no Android device or emulator is connected')
    if A.apk:
        try: adb('install', '-r', '-g', A.apk, timeout=180)
        except subprocess.CalledProcessError: adb('uninstall', PKG, check=False); adb('install', '-g', A.apk, timeout=180)   # an older build signed with another key
    os.makedirs(A.out, exist_ok=True); bad = 0
    jobs = [j for j in json.load(open(A.plan)) if int(j['id'].rsplit('-r', 1)[1]) <= A.reps and re.search(A.only, j['id'])]
    for i, j in enumerate(jobs, 1):
        path = os.path.join(A.out, re.sub(r'[^\w.-]', '_', j['id']) + '.json')
        if os.path.exists(path): continue
        if A.until and time.time() + j['secs'] + 15 > A.until: sys.exit('stopped: the time is up')
        for attempt in (1, 2):
            try: print(f"{i}/{len(jobs)} ok {j['id']} {one(j, path)}", flush=True); bad = 0; break
            except Exception as e: print(f"{i}/{len(jobs)} FAILED {j['id']}: {e!r}"[:300], flush=True)
        else:
            bad += 1
            if bad >= 3: sys.exit('stopped: three streams in a row failed')
