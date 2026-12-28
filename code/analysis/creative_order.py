"""Check which ads were shown, and in which order, in the runs that pass.  Neither screen test looks at this: event_oracle.py counts the ads and
times them, and code/breaks/score.py scores each ad by name without looking at the order.
usage: python3 code/analysis/creative_order.py     (from the repository root; reads data/results/event_oracle_runs.csv and data/runs)"""
import collections, csv, glob, json, re, sys
from concurrent.futures import ProcessPoolExecutor
sys.path[:0] = ['code/hlsgen', 'code/breaks']
import hlsgen
DASH = {'d-noad': [], 'dv-seekover': [], 'dv-replay': ['ad_a'] * 2, **{c: ['ad_a'] for c in ('dv-uri', 'dv-url', 'dv-insert', 'dv-late', 'dv-once', 'dv-nojump')}}


def expected(case):
    """(ads in order, does the break repeat); None when the stream leaves the order open (live DASH)."""
    if case in DASH: return DASH[case], False
    if case == 'ext-live': return ['ad_a'], True
    if case not in hlsgen.CASES: return None, True
    c = hlsgen.CASES[case]; out = []
    for i in sorted(c['ints'], key=lambda i: (i.get('start', 0), i['id'])):
        ads = i['asset'].split(':')[1].split(','); fail = i.get('fail')
        out += [] if fail in ('asset404', 'list404', 'empty') else ads[1:] if fail == 'item404' else ads          # item404: the first address of the list is wrong
    return out, c['mode'] == 'live'


def old():
    tab = collections.defaultdict(collections.Counter)
    for r in csv.DictReader(open('data/results/event_oracle_runs.csv')):
        if r['screen'] != 'True': continue
        shown = re.findall(r'(ad_\w+) ', r['shown']); want, repeats = expected(r['case'])
        group = 'HLS on demand' if r['case'].startswith('v-') else 'HLS live' if r['case'].startswith('l-') else 'HLS live, proxy' if r['case'] == 'ext-live' else 'DASH on demand' if r['case'].startswith('dv-') else 'DASH live'
        if want is None: tab[group]['order not fixed by the stream' if all(a != b for a, b in zip(shown, shown[1:])) else 'WRONG'] += 1; continue
        if repeats: k = len(want) - 1 if r['case'] == 'l-join' else 0; want = [want[(k + i) % len(want)] for i in range(len(shown))]
        tab[group]['as expected' if shown == want else f"WRONG {r['case']} {shown} {want}"] += 1
    return tab


def new(p):
    from score import PROG, score
    from server import content, parse
    r = json.load(open(p)); o = score(r)
    if not o.get('ok'): return None
    c = parse(r['job']['spec']); seen = []
    for t, e, vis, a, n in r['F']:
        a = PROG.get(a)
        if vis and a and a != 'main' and (not seen or seen[-1] != a): seen.append(a)
    due = [a for a, _ in content(c, 1e9, 'hls' if r['job']['proto'] == 'hls' else 'dash')] if o['shown'] else []
    return len(due) > 1, 'as expected' if seen == [a for i, a in enumerate(due) if not i or due[i - 1] != a] else f"WRONG {r['job']['id']} {seen} {due}"


if __name__ == '__main__':
    for g, c in old().items(): print(f'companion study, {g}: {dict(c)}')
    files = [f for d in glob.glob('data/runs/brk[1-7]-*/') + glob.glob('data/runs/avp-*/') if not re.search('check|logs|diag|hidden', d) for f in glob.glob(d + '*.json')]
    with ProcessPoolExecutor() as ex: c = collections.Counter(x for x in ex.map(new, files, chunksize=16) if x)
    for (two, v), n in sorted(c.items()): print(f"this paper, {'two ads due' if two else 'one ad or none due'}: {v}: {n}")
