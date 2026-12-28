"""Score break runs from the decoded frames. usage: score.py <runs dir> [<dir> ...]"""
import glob, json, os, sys
sys.argv, ARGV = [sys.argv[0], '.', '.', '0'], sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from server import LEN, content, parse, unfilled
PROG = {0: 'main', 1: 'ad_a', 2: 'ad_b', 3: 'ad_l'}


def score(r):
    c = parse(r['job']['spec']); hls = r['job']['proto'] != 'dash'
    f = [(t, PROG.get(p), n) for t, e, vis, p, n in r['F'] if vis and p in PROG]
    o = {'id': r['job']['id'], 'frames': len(f), 'bad': sum(1 for x in r['F'] if x[3] < 0)}
    if not f: return o
    proto = 'hls' if hls else 'dash'; plan = content(c, 1e9, proto); late = False
    if c['fail'] != 'none' or c['mech'] == 'stitched' and unfilled(c): plan = []
    elif unfilled(c):          # a late answer, guided.  DASH: the program runs on (5.16.2.2.6).  HLS: the player may wait for the ad (D.5) or go without
        late = hls and any(vis and PROG.get(p) == c['ads'][0] for _, _, vis, p, _ in r['F'])
        if not late: plan = []
    want = sum(n for _, n in plan); due = [a for a, _ in plan]; ads = [x for x in f if x[1] != 'main']
    o['shown'] = [round(len({n for _, p, n in f if p == a}) / 30, 2) for a in due]          # seconds of distinct ad frames on screen
    main = [(t, n / 30) for t, p, n in f if p == 'main']
    # the seam: last program frame before the break point, first one after it, and the longest time without a new frame around it
    out = [x for x in main if x[1] < c['at'] + 0.5 * (c['snap'] == 'both') * c['seg'] and (not ads or x[0] < ads[0][0])]
    back = [x for x in main if x[0] > (ads[-1][0] if ads else out[-1][0] if out else 0)]
    o['leave'] = round(out[-1][1] - c['at'], 2) if out else None
    o['back'] = round(back[0][1] - c['at'], 2) if back else None                           # due: len, or cut
    ts, new, last = [], None, None
    for t, p, n in f:
        if (p, n) != last: ts.append(t); last = (p, n)
    ts.append(r['job']['secs'] * 1000 - 1500 if r['job']['secs'] * 1000 - 1500 > ts[-1] else ts[-1])
    g = [(b - a, a) for a, b in zip(ts, ts[1:]) if a > 4000]
    o['still'] = round(max(g)[0] / 1000, 3) if g else None
    st = [n for _, n, _ in r['E']]
    o['said'] = [sum(n in ('hlsInterstitialAssetStarted', 'AD_STARTED') for n in st), sum(n in ('hlsInterstitialAssetEnded', 'AD_COMPLETE') for n in st)]
    if r['job']['player'] == 'avplayer':          # one event per break, not per ad
        o['said'] = [sum(n == 'interstitialCurrent' and bool(d.get('event')) for _, n, d in r['E']), st.count('interstitialDidFinish')]
    o['inplace'] = next((d['inPlace'] for _, n, d in r['E'] if n == 'hlsInterstitialStarted'), None)
    o['errors'] = sorted({d.get('details') or str(d.get('code')) for _, n, d in r['E'] if d and n in ('hlsError', 'error')})
    others = {p for _, p, _ in ads} - set(due)                                              # an ad that should not have been shown
    o['wrong'] = {a: round(len({n for _, p, n in f if p == a}) / 30, 2) for a in sorted(others)}
    tol = 0.5 if c['chg'] in ('none', 'swap') and not c['drop'] else 1.5
    full = not others and all(abs(s - n) <= tol for s, (_, n) in zip(o['shown'], plan))
    o['ok'] = bool(full and o['still'] <= 1 + c['drop'] and o['back'] is not None and abs(o['back'] - want) <= (c['seg'] / 2 + 0.3 if c['snap'] == 'both' else 1.5 if c['drop'] else 0.5))
    return o


if __name__ == '__main__':
    for d in ARGV:
        for p in sorted(glob.glob(d + '/*.json')):
            r = json.load(open(p)); o = score(r)
            print(f"{'ok  ' if o.get('ok') else 'FAIL'} {o['id']:<16} {r['job']['player']:<10} {r['job']['spec']}\n       shown {o.get('shown')} s, left at {o.get('leave')}, back at {o.get('back')}, still {o.get('still')} s, "
                  f"said started/ended {o.get('said')}, in place {o.get('inplace')}, wrong ad {o.get('wrong')}, bad frames {o['bad']}, errors {o.get('errors')}")
