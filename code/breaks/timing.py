"""Three timings that the pass counts don't show, from the stored traces: how far each player runs behind the live edge, how long the ad server
has between a player's request for the ad decision and the moment the viewer reaches the break, and which stitched DASH segments a player asks for
before they are available (ISO/IEC 23009-1, 5.3.9.5.3).
usage: python3 code/breaks/timing.py [out.csv]     (from the repository root; default data/results/timing.csv)"""
import collections, csv, glob, json, os, re, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else 'data/results/timing.csv'
sys.argv = [sys.argv[0], '.', '.', '0']; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from server import content, parse
FAULTS, ORDINARY = ['avp-faults', 'brk5-faults', 'brk5-faults-media3'], ['avp-ordinary', 'brk1-ordinary', 'brk2-ordinary', 'brk3-1.11.2-ordinary']


def available(c, name):
    """Program time at which a stitched DASH segment becomes available: its end."""
    m = re.match(r'(\w+)/(cat|chunk)-0-(.*)\.m4s', name)
    if not m: return None
    n = [int(x) for x in m[3].split('-')]
    if m[1] == 'main': return n[0] * n[1] * 2 if m[2] == 'cat' else n[0] * 2
    t = c['at']
    for ad, length in content(c, 1e9, 'dash'):
        if ad == m[1]: return t + n[-1] * 2
        t += length


def one(path):
    r = json.load(open(path)); j = r['job']; c = parse(j['spec']); t0 = r['server']['t0']; out = {}
    f = [(t / 1000, n / 30) for t, e, vis, p, n in r['F'] if vis and p == 0 and n / 30 < c['at']]
    if not f: return j, out
    out['behind'] = 66 + f[len(f) // 2][0] - f[len(f) // 2][1]                       # the edge is at 66 s when the session starts
    ask = [t - t0 for t, w in r['server']['log'] if w in ('list.json', 'break.mpd')]
    if ask and j['id'].startswith(('decision', 'o04')): out['budget'] = f[-1][0] + c['at'] - f[-1][1] - ask[0]
    if '-dash-stitched-' in j['id']:
        lead = [a - (66 + t - t0) for t, w in r['server']['log'] if (a := available(c, w)) is not None]; out['early'] = max(lead, default=0)
    return j, out


if __name__ == '__main__':
    got = collections.defaultdict(list)
    for group, dirs in (('faults', FAULTS), ('ordinary', ORDINARY)):
        for p in sorted(p for d in dirs for p in glob.glob(f'data/runs/{d}/*.json')):
            j, o = one(p); arm = 'stitched' if '-stitched-' in j['id'] else 'guided'
            for k, v in o.items():
                if k == 'behind' and group == 'ordinary': continue                   # segment length differs from stream to stream there
                got[k, group, j['proto'], arm if k != 'behind' else 'both', j['player']].append(v)
    with open(OUT, 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['quantity', 'streams', 'protocol', 'arm', 'player', 'runs', 'min_s', 'median_s', 'max_s'])
        for k, v in sorted(got.items()): v.sort(); w.writerow([*k, len(v), *(round(x, 1) for x in (v[0], v[len(v) // 2], v[-1]))])
    print(open(OUT).read())
