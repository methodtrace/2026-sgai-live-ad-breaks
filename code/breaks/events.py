"""Check the players' own ad events against the plan of the break, without looking at the picture.
A run is flagged when the number of ads reported differs from the number due, when an ad's start-to-completion time is over 1 s off its planned
length, or when the playhead stands more than 4 s from the break at the moment the first ad starts.  Here the playhead is read from the code
of the last program frame before that moment; an app can ask the player for it.  The reason column says which test fired.  Reports of under 0.3 s are ignored: AVPlayer and Media3 give one for a break that was cancelled.
usage: python3 code/breaks/events.py [out.csv]     (from the repository root; default data/results/events_vs_plan.csv)"""
import collections, csv, glob, json, os, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else 'data/results/events_vs_plan.csv'
sys.argv = [sys.argv[0], '.', '.', '0']; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score import score
from server import content, parse
DIRS = ['avp-ordinary', 'avp-changes', 'brk1-ordinary', 'brk1-changes', 'brk3-1.11.2-ordinary', 'brk3-1.11.2-changes']
START, END = ('hlsInterstitialAssetStarted', 'AD_STARTED'), ('hlsInterstitialAssetEnded', 'AD_COMPLETE')


def check(r):
    j = r['job']; c = parse(j['spec']); dash = j['proto'] == 'dash'; avp = j['player'] == 'avplayer'
    due = [n for _, n in content(c, 1e9, 'dash' if dash else 'hls')]
    if avp and c['form'] == 'list2': due = [sum(due)]          # AVPlayer reports a break and not its ads
    st = [t / 1000 for t, n, d in r['E'] if (n == 'interstitialCurrent' and d and d.get('event') if avp else n in START)]
    en = [t / 1000 for t, n, d in r['E'] if (n == 'interstitialDidFinish' if avp else n in END)]
    ads = []
    for s in st:                                                      # each start takes the first completion not yet taken
        e = next((e for e in en if e >= s), None); ads.append((s, e))
        if e is not None: en = en[en.index(e) + 1:]
    ads = [(s, e) for s, e in ads if e is None or e - s > 0.3]
    why = []
    if len(ads) != len(due): why.append('count')
    if any(e is None or abs(e - s - n) > 1 for (s, e), n in zip(ads, due)): why.append('length')
    head = [n / 30 for t, e, vis, p, n in r['F'] if vis and p == 0 and ads and t / 1000 <= ads[0][0]][-1:]          # program time when the first ad starts
    if head and abs(head[0] - c['at']) > 4: why.append('start')
    return bool(score(r).get('ok')), why


if __name__ == '__main__':
    cells = collections.defaultdict(list)
    for d in DIRS:
        for p in sorted(glob.glob(f'data/runs/{d}/*-guided-*.json')):
            r = json.load(open(p)); j = r['job']; cells[j['player'], j['proto'], j['id'].split(f"-{j['proto']}-")[0]].append(check(r))
    with open(OUT, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['player', 'protocol', 'stream', 'passes_on_screen', 'flagged_in_all_runs', 'reason'])
        for k, v in sorted(cells.items()): w.writerow([*k, all(o for o, _ in v), all(y for _, y in v), ' '.join(sorted({x for _, y in v for x in y}))])
    n = collections.defaultdict(lambda: [0, 0, 0])
    for (p, proto, s), v in cells.items():
        if proto == 'dash' and s == 'drop-before': continue
        bad = not all(o for o, _ in v); n[p, proto][0] += bad; n[p, proto][1] += bad and all(y for _, y in v); n[p, proto][2] += not bad and any(y for _, y in v)
    for k, v in n.items(): print(*k, 'failed on screen', v[0], 'flagged', v[1], 'false alarms', v[2])
