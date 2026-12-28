"""One row per stream, arm and player over its runs: passes, ad seconds shown, return point, longest still picture, completions claimed.
usage: table.py <out.csv> <runs dir> [<dir> ...]     prints the pass counts per player and arm"""
import collections, csv, glob, json, os, sys
from concurrent.futures import ProcessPoolExecutor
OUT, DIRS = sys.argv[1], sys.argv[2:]
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score import parse, score


def one(p):
    r = json.load(open(p)); o = score(r); j = r['job']; c = parse(j['spec'])
    stream = j['id'].split(f"-{j['proto']}-")[0]
    return (stream, j['proto'], c['mech'], j['player'], r.get('V')), o, j


def rng(v, near=min):
    """The range over the runs, or one value when they lie within 0.1: the smallest, and for still pictures the largest (near=max)."""
    v = [x for x in v if x is not None]
    return '' if not v else f'{near(v):g}' if max(v) - min(v) < 0.1 else f'{min(v):g} to {max(v):g}'


if __name__ == '__main__':
    cells = collections.defaultdict(list); jobs = {}
    with ProcessPoolExecutor() as ex:
        for k, o, j in ex.map(one, sorted(p for d in DIRS for p in glob.glob(d + '/*.json'))): cells[k].append(o); jobs[k] = j
    tot = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    with open(OUT, 'w', newline='') as f:
        w = csv.writer(f); w.writerow('stream,protocol,arm,player,version,runs,passes,shown_s,wrong_ad_s,back_s,longest_still_s,claimed_started,claimed_ended,in_place,undecodable_frames,errors,predicted_lost,spec'.split(','))
        for k in sorted(cells, key=str):
            o = cells[k]; n = sum(bool(x.get('ok')) for x in o)
            w.writerow([*k, len(o), n, ' | '.join(rng(v) for v in zip(*(x['shown'] for x in o))), ' '.join(sorted({f'{a}={s}' for x in o for a, s in x['wrong'].items()})), rng([x['back'] for x in o]) + (' (never in %d)' % sum(x['back'] is None for x in o) if any(x['back'] is None for x in o) else ''),
                        rng([x['still'] for x in o], max), rng([x['said'][0] for x in o]), rng([x['said'][1] for x in o]), '/'.join(sorted({str(x['inplace']) for x in o})), sum(x['bad'] for x in o), ' '.join(sorted({e for x in o for e in x['errors']})), jobs[k].get('predicted_lost'), jobs[k]['spec']])
            t = tot[k[1], k[2], k[3]]; t[0] += 1; t[1] += n == len(o); t[2] += 0 < n < len(o); t[3] += len(o); t[4] += n
    print(f"{'':34}cells  pass all  mixed   runs  runs ok")
    for k in sorted(tot): print(f'{k[0]:5}{k[1]:10}{k[2]:19}{tot[k][0]:5}{tot[k][1]:10}{tot[k][2]:7}{tot[k][3]:7}{tot[k][4]:9}')
