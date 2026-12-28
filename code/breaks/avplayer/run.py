"""Play plan.json in AVPlayer, two runs at a time. usage: run.py <repo root>
Needs <repo root>/local/avbreak (build.sh), <repo root>/local/plan.json (plan.py) and ../server.py on port 8347.
Logs go to data/runs/avp-<kind>. A run in which the screen locked or its window was hidden is thrown away and repeated, at most twice."""
import json, os, subprocess, sys, threading
root = sys.argv[1]; jobs = json.load(open(f'{root}/local/plan.json')); lock = threading.Lock()


def valid(path):
    return os.path.exists(path) and not any(e[1] == 'screen' and e[0] > 1500 and (e[2]['locked'] or not e[2]['windowVisible']) for e in json.load(open(path))['E'])


def worker(slot):
    while True:
        with lock:
            if not jobs: return
            j = jobs.pop(0)
        out = f"{root}/data/runs/avp-{j.pop('kind')}"; path = f"{out}/{j['id']}.json"; os.makedirs(out, exist_ok=True)
        for _ in range(3):
            if valid(path): break
            if os.path.exists(path): os.remove(path)
            subprocess.run([f'{root}/local/avbreak', json.dumps(j), '8347', out], env={**os.environ, 'AV_SLOT': str(slot)})
        print('ok' if valid(path) else 'FAILED', j['id'], flush=True)


threads = [threading.Thread(target=worker, args=(s,)) for s in (0, 1)]
for t in threads: t.start()
for t in threads: t.join()
