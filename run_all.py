"""Recompute every stored result from the stored run records and compare byte for byte.
usage: python3 run_all.py            check the file hashes, recompute, compare; the last line is ALL PASSED or FAILED
       python3 run_all.py --write    recompute and store the results in place of the old ones (before a new MANIFEST.sha256)
Python 3.11 or later and bash, no packages, no network. Work is spread over the cores of the machine."""
import glob, hashlib, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
if sys.version_info < (3, 11): sys.exit('run_all.py needs Python 3.11 or later; this is ' + sys.version.split()[0])
os.chdir(os.path.dirname(os.path.abspath(__file__))); WRITE = '--write' in sys.argv[1:]; os.environ['PYTHONDONTWRITEBYTECODE'] = '1'; os.environ['PYTHONUTF8'] = '1'; os.environ['PYTHON'] = sys.executable
PY, A, B, R, D = sys.executable, 'code/analysis', 'code/breaks', 'data/results', 'data/runs'
BREAKS = {'avp': 'avp-ordinary avp-changes', 'brk1': 'brk1-ordinary brk1-changes', 'brk2': 'brk2-ordinary brk2-changes brk2-vj10hlsjs brk4-vj10-ordinary brk4-vj10-changes',
          'brk3': 'brk3-1.11.2-ordinary brk3-1.11.2-changes brk3-1.12.0-rc02-ordinary brk3-1.12.0-rc02-changes', 'brk4': 'brk4-seed101',
          'brk5': 'avp-faults brk5-faults brk5-faults-media3 brk5-recover', 'brk6': 'brk6-more', 'brk7': 'brk7-avplayer brk7-media3', 'brk8': 'brk8-dashpr'}
COMPARE = {'releases-october-vs-current.md': ('cur4-old', 'cur4', 'hls.js 1.7.3, Shaka 5.2.12', 'hls.js 1.7.5, Shaka 5.3.9', ''),
           'rounds-first-vs-second.md': ('cur3', 'cur4', 'first round', 'second round', ''), 'releases-shaka-5.3.9-vs-5.4.0.md': ('cur7-shaka539', 'cur7-shaka540', 'Shaka 5.3.9', 'Shaka 5.4.0', ''),
           'machines-1-vs-2.md': ('oct-2 oct-3 oct-5 oct-6 oct-7 oct-9 oct-10', 'oct-second-machine oct-second-machine-live', 'machine 1, Linux', 'machine 2, macOS', 'l-.*|d-join|v-snap')}


def run(cmd, out=None):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode: return f"{' '.join(cmd)[:200]}\n{p.stderr[-600:]}"
    if out: open(out, 'w', newline='').write(p.stdout)


def tasks(t):
    """First the batches, which later steps read, then the tables built from them."""
    first, then = [], []
    for m in glob.glob(f'{R}/*/matrix.csv'):
        b = os.path.basename(os.path.dirname(m)); first.append(([PY, f'{A}/evaluate.py', '--out', f'{t}/{b}', f'{D}/{b}'], None))
        if os.path.exists(f'{R}/{b}/events_vs_frames.csv'): os.makedirs(f'{t}/{b}', exist_ok=True); first.append(([PY, f'{A}/events_vs_frames.py', '--out', f'{t}/{b}/events_vs_frames.csv', f'{D}/{b}'], None))
    for name, dirs in BREAKS.items(): first.append(([PY, f'{B}/table.py', f'{t}/{name}.csv', *(f'{D}/{d}' for d in dirs.split())], None))
    first += [([PY, f'{B}/events.py', f'{t}/events_vs_plan.csv'], None), ([PY, f'{B}/timing.py', f'{t}/timing.csv'], None)]
    then += [(['bash', f'{A}/headline.sh', t], None), ([PY, f'{B}/paper_tables.py', f'{t}/paper_tables.md'], None)]
    for name, (a, b, la, lb, skip) in COMPARE.items():
        then.append(([PY, f'{A}/compare_machines.py', '--out', f'{t}/{name}', '--a', *(f'{R}/{x}' for x in a.split()), '--b', *(f'{R}/{x}' for x in b.split()), '--label-a', la, '--label-b', lb, *(['--skip', skip] if skip else [])], None))
    return first, then, [([PY, f'{A}/creative_order.py'], f'{t}/creative_order.txt'), ([PY, f'{A}/companion_tables.py', f'{t}/companion-study.md'], None)]


def main():
    start = time.time(); bad = []; ok = 0
    if not WRITE:
        for line in open('MANIFEST.sha256'):
            h, p = line.rstrip('\n').split('  ', 1)
            if os.path.isfile(p) and hashlib.sha256(open(p, 'rb').read()).hexdigest() == h: ok += 1
            else: bad.append(f'file changed or missing: {p}')
        print(f'files that match MANIFEST.sha256: {ok}', flush=True)
    with tempfile.TemporaryDirectory() as t, ThreadPoolExecutor(os.cpu_count()) as ex:
        n = same = 0
        for stage in tasks(t):
            errors = [e for e in ex.map(lambda x: run(*x), stage) if e]; bad += errors; n += len(stage)
            new = sorted(os.path.relpath(os.path.join(r, f), t) for r, _, fs in os.walk(t) for f in fs)
            for f in new if WRITE else []:
                dst = 'docs/companion-study.md' if f == 'companion-study.md' else f'{R}/{f}'; os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(f'{t}/{f}', dst)
        if not WRITE:
            for f in new:
                dst = 'docs/companion-study.md' if f == 'companion-study.md' else f'{R}/{f}'
                if os.path.exists(dst) and open(dst, 'rb').read() == open(f'{t}/{f}', 'rb').read(): same += 1
                else: bad.append(f'result differs: {dst}')
            made = {f'{R}/{f}' for f in new} | {f'{R}/coverage.csv', f'{R}/screencheck.json'}
            bad += [f'not recomputed: {p}' for p in sorted(glob.glob(f'{R}/**', recursive=True)) if os.path.isfile(p) and p not in made]
        if 'WRONG' in open(f'{t}/creative_order.txt').read(): bad.append('creative_order.py found a wrong ad')
    print(f'programs run: {n}\nresult files recomputed and identical: {same}\nseconds: {time.time() - start:.0f}')
    for b in bad: print('  ' + b)
    print(f'FAILED ({len(bad)} problems)' if bad else 'STORED' if WRITE else 'ALL PASSED'); sys.exit(bool(bad))


if __name__ == '__main__': main()
