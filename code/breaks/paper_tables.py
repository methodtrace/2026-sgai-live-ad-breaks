"""Build the tables of the guided and stitched breaks in the paper and its supplement from data/results and data/runs.

Tables totals, faults and reports are in the paper; streams, perstream, more, seed, faults_all and hang are in the supplement.
usage: python3 code/breaks/paper_tables.py [out.md]   (from the repository root; default data/results/paper_tables.md)
"""
import csv, glob, json, os, re, sys
from decimal import ROUND_HALF_UP, Decimal

R = [r for f in ('brk1', 'avp', 'brk2', 'brk3', 'brk5', 'brk6') if os.path.exists(f'data/results/{f}.csv') for r in csv.DictReader(open(f'data/results/{f}.csv'))]


def reruns():
    """brk7: strict-X: Media3 on stitched DASH with segments withheld until they exist; it takes the place of the earlier run of stream X.
    again-X: stream X in an app that prepares Media3 again after an error.  A stream with fewer than three runs is left out."""
    for r in csv.DictReader(open('data/results/brk7.csv')):
        if int(r['runs']) < 3: continue
        r['file'] = r['stream']; kind, _, name = r['stream'].partition('-')
        if kind in ('strict', 'again'): r['stream'] = name
        if kind == 'strict': R[:] = [x for x in R if (x['player'], x['version'], x['protocol'], x['arm'], x['stream']) != ('media3', r['version'], 'dash', 'stitched', name)]
        R.append(r)


reruns()
PLAYERS = [('avplayer', '', 'AVPlayer, macOS 27.2.1'), ('shaka', '', 'Shaka Player 5.4.0'), ('media3', '1.11.2', 'Media3 1.11.2'), ('hlsjs:sep', '', 'hls.js 1.7.5, in place off'),
           ('hlsjs', '', 'hls.js 1.7.5, default'), ('dashjs', '', 'dash.js 5.3.0'), ('dashpr', '', 'dash.js pull request #4868')]
CHANGES = [('end-before', 'Cut, told before'), ('end-before-bare', 'Cut, told before, short tag'), ('end-during', 'Cut, told during'), ('end-during-bare', 'Cut, told during, short tag'),
           ('extend-during', 'Extend'), ('zero-before', 'Cancel'), ('zero-before-bare', 'Cancel, short tag'), ('drop-before', 'Withdraw'), ('swap-before', 'Swap')]


def cells(player, version, proto, arm):
    return {r['stream']: r for r in R if r['player'] == player and version in r['version'] and r['protocol'] == proto and r['arm'] == arm}


def main_set(c):
    """The 21 HLS and 17 DASH streams: no faults, no extra runs (brk6), and no DASH withdrawal, which the standard prohibits (5.10.2.4)."""
    return {s: r for s, r in c.items() if (re.fullmatch(r'o\d\d', s) or s in dict(CHANGES)) and not (r['protocol'] == 'dash' and r['arm'] == 'guided' and s == 'drop-before')}


def with_ad(c): return {s: r for s, r in c.items() if not s.startswith(('zero-', 'drop-'))}          # a canceled or withdrawn break holds no ad once it is stitched


def sec(s, places=2):
    """Round each number of a result cell half up, once, from the milliseconds in the result file."""
    return ' to '.join(f"{Decimal(x).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP):f}" for x in s.split(' to ')) if s else s


def passed(r): return r['passes'] == r['runs']


def table(head, rows): return '\n'.join('| ' + ' | '.join(map(str, r)) + ' |' if r is not None else '|' + '---|' * len(head) for r in [head, None, *rows])


def share(c, ordinary):
    v = [passed(r) for s, r in c.items() if s.startswith('o') == ordinary]
    return f'{sum(v)} of {len(v)}' if v else '-'


def totals():
    rows = []
    for p, v, name in [*PLAYERS, ('vj10-spf', '', "Video.js 10.10.0, its own HLS engine")]:
        st, gd = ([main_set(cells(p, v, proto, arm)) for proto in ('hls', 'dash')] for arm in ('stitched', 'guided')); st = [with_ad(c) for c in st]
        rows.append([name, *(f'{sum(map(passed, c.values()))} of {len(c)}' if c else '-' for c in st), *(share(c, o) for c in gd for o in (True, False))])
    return table(['Player', 'Stitched HLS', 'Stitched DASH', 'Guided HLS, ordinary', 'Guided HLS, changed', 'Guided DASH, ordinary', 'Guided DASH, changed'], rows)


def reports():
    """The dash.js pull request is left out: the harness kept no ad events for it."""
    rows = []; plan = {(r['player'], r['protocol'], r['stream']): r['flagged_in_all_runs'] == 'True' for r in csv.DictReader(open('data/results/events_vs_plan.csv'))}
    for p, v, name in PLAYERS:
        if p == 'dashpr': continue
        for proto in ('hls', 'dash'):
            bad = [r for r in main_set(cells(p, v, proto, 'guided')).values() if not passed(r)]
            if bad:
                normal = [r for r in bad if r['claimed_started'] == r['claimed_ended'] not in ('', '0') and not r['errors']]
                rows.append([f'{name}, {proto.upper()}', len(bad), len(normal), sum(bool(r['errors']) for r in bad), sum(plan[p, proto, r['stream']] for r in bad)])
    return table(['Player', 'Failed on screen', 'Reported as a normal break', 'Raised an error', 'Exposed by the plan'], rows)


def spec(r): return dict(x.split('=') for x in r['spec'].split(','))


def streams():
    c = cells('hlsjs', '', 'hls', 'guided'); form = {'uri': 'one address', 'list1': 'list of one', 'list2': 'list of two'}; rows = []
    for s in sorted(x for x in c if x.startswith('o')):
        d = spec(c[s]); rows.append([s, d['seg'], d['phase'], d['lead'], d['win'], form[d['form']], d['res'], 'on' if d['snap'] == 'both' else 'off'])
    return table(['Stream', 'Segment (s)', 'Position in segment', 'Announced ahead (s)', 'Window (s)', 'Ad', 'Resume offset', 'Snap'], rows)


def perstream():
    use = [('avplayer', '', 'hls', 'AVPlayer'), ('shaka', '', 'hls', 'Shaka, HLS'), ('media3', '1.11.2', 'hls', 'Media3'), ('hlsjs:sep', '', 'hls', 'hls.js, in place off'), ('hlsjs', '', 'hls', 'hls.js, default'),
           ('shaka', '', 'dash', 'Shaka, DASH'), ('dashpr', '', 'dash', 'dash.js pull request')]
    cols = [cells(p, v, proto, 'guided') for p, v, proto, _ in use]; rows = []
    for s, label in [(f'o{i:02d}', f'o{i:02d}') for i in range(1, 13)] + CHANGES:
        def show(c):
            if s not in c: return '-'
            r = c[s]; ads = ' + '.join(x.strip() for x in r['shown_s'].split('|')) or '0'
            wrong = f", other ad {'/'.join(re.findall(r'=([0-9.]+)', r['wrong_ad_s']))}" if r['wrong_ad_s'] else ''
            return f"{'' if passed(r) else 'x '}{ads}{wrong}; {re.sub(r' .never.*', '', r['back_s']) or 'no return'}"
        rows.append([label, *map(show, cols)])
    return table(['Stream', *(u[3] for u in use)], rows)


FAULTS = [('decision-5s', 'Decision takes 5 s'), ('decision-30s', 'Decision takes 30 s'), ('decision-error', 'Decision fails'), ('decision-empty', 'Decision is empty'),
          ('drop-start-8s', 'Network gone 8 s at the start'), ('drop-mid-5s', 'Network gone 5 s in the ad'), ('drop-mid-15s', 'Network gone 15 s in the ad')]
OTHERS = [('avplayer', 'hls', 'AVPlayer'), ('media3', 'hls', 'Media3'), ('hlsjs:sep', 'hls', 'hls.js, in place off'), ('hlsjs', 'hls', 'hls.js, default'), ('shaka', 'hls', 'Shaka, HLS'), ('shaka', 'dash', 'Shaka, DASH'), ('dashpr', 'dash', 'dash.js pull request')]


def stuck(r):
    """True when the longest still picture runs to the end of the recording."""
    p = next(p for d in (['brk7-media3', 'brk7-avplayer'] if 'file' in r else ['avp-faults', 'brk5-faults', 'brk5-faults-media3', 'brk5-recover']) for p in glob.glob(f"data/runs/{d}/{r.get('file', r['stream'])}-{r['protocol']}-{r['arm']}-{r['player'].replace(':', '_')}-r1.json"))
    d = json.load(open(p)); f = [(t, p, n) for t, e, vis, p, n in d['F'] if vis and p >= 0]; new = max(b[0] for a, b in zip(f, f[1:]) if a[1:] != b[1:])
    return d['job']['secs'] * 1000 - 1500 - new > 900 * float(r['longest_still_s'].split(' to ')[0])


def faults():
    rows = []
    for name, proto, (gp, v), sp in (('AVPlayer', 'hls', ('avplayer', ''), 'avplayer'), ('Shaka', 'hls', ('shaka', ''), 'shaka'), ('Media3, app does not restart', 'hls', ('media3', '1.11.2'), 'media3'), ('Media3, app prepares again', 'hls', ('media3:again', ''), 'media3:again'),
                                     ('hls.js, default', 'hls', ('hlsjs', ''), 'hlsjs'), ('hls.js, in place off', 'hls', ('hlsjs:sep', ''), None),
                                     ('hls.js, in place off, page restarts', 'hls', ('hlsjs:rec', ''), 'hlsjs:rec'), ('Shaka', 'dash', ('shaka', ''), 'shaka'), ('Media3', 'dash', ('media3', '1.11.2'), 'media3'),
                                     ('dash.js', 'dash', ('dashpr', ''), 'dashjs')):
        arms = [cells(p, v, proto, arm) for p, arm in ((gp, 'guided'), (sp, 'stitched'))]
        def n(kind): return [f'{sum(map(passed, x))} of {len(x)}' if x else '-' for x in ([r for s, r in c.items() if s.startswith(kind)] for c in arms)]
        still = ['; '.join(('to end' if stuck(c[f'drop-mid-{n}s']) else sec(c[f'drop-mid-{n}s']['longest_still_s'].split(' to ')[-1], 1)) for n in (5, 15)) if 'drop-mid-5s' in c else '-' for c in arms]
        if any(arms):
            rows.append([f'{name}, {proto.upper()}', *n('decision'), *n(('drop-start', 'drop-mid')), *still])
    return table(['Player', 'Decision, guided', 'Decision, stitched', 'Network, guided', 'Network, stitched', 'Still (s), guided', 'Still (s), stitched'], rows)


def faults_all():
    rows = []
    for arm in ('guided', 'stitched'):
        for proto in ('hls', 'dash'):
            for p, v, name in [*PLAYERS, ('hlsjs:rec', '', 'hls.js 1.7.5, in place off, page restarts loading'), ('media3:again', '', 'Media3 1.11.2, app prepares again')]:
                c = cells(p, v, proto, arm)
                got = {s: c[s] for s, _ in FAULTS if s in c}
                if not got: continue
                def show(s):
                    if s not in got: return '-'
                    r = got[s]; return f"{'' if passed(r) else 'x '}{r['shown_s'] or '0'}; {re.sub(r' .never.*', '', r['back_s']) or 'no return'}; {sec(r['longest_still_s'])}"
                rows.append([f"{name.split(' #')[0]}, {arm} {proto.upper()}", *(show(s) for s, _ in FAULTS)])
    return table(['Player', *(n for _, n in FAULTS)], rows)


def brief(r):
    ads = ' + '.join(x.strip() for x in r['shown_s'].split('|')) or '0'; wrong = f", other ad {'/'.join(re.findall(r'=([0-9.]+)', r['wrong_ad_s']))}" if r['wrong_ad_s'] else ''
    mark = '' if passed(r) else 'x ' if r['passes'] == '0' else f"({r['passes']} of {r['runs']}) "
    return f"{mark}{ads}{wrong}; {re.sub(r' .never.*', '', r['back_s']) or 'no return'}"


def more():
    """The changes again: with 6 s segments and the break 1.8 s inside one, and told 4 s before the edge reaches the break."""
    cols = [cells(p, '1.11.2' if p == 'media3' else '', proto, 'guided') for p, proto, _ in OTHERS]; rows = []
    for s, label in (('at6-end-before', 'Cut, told before'), ('at6-end-during', 'Cut, told during'), ('at6-extend-during', 'Extend'), ('at6-zero-before', 'Cancel'), ('at6-drop-before', 'Withdraw'), ('at6-swap-before', 'Swap'),
                     ('end-late', 'Cut'), ('zero-late', 'Cancel'), ('drop-late', 'Withdraw'), ('swap-late', 'Swap')):
        rows.append(['6 s segments' if s.startswith('at6') else 'told 4 s before', label, *(brief(c[s]) if s in c else '-' for c in cols)])
    return table(['Setting', 'Change', *(b[2] for b in OTHERS)], rows)


def hang():
    """The two losses in mid-ad, with requests refused (brk5) and with requests that stay unanswered (brk6)."""
    rows = []
    for name, proto, arm, p in (('AVPlayer', 'hls', 'guided', 'avplayer'), ('AVPlayer', 'hls', 'stitched', 'avplayer'), ('Media3', 'hls', 'guided', 'media3'), ('Media3', 'hls', 'stitched', 'media3'),
                                ('hls.js, in place off', 'hls', 'guided', 'hlsjs:sep'), ('hls.js', 'hls', 'stitched', 'hlsjs'), ('Shaka', 'hls', 'guided', 'shaka'), ('Shaka', 'hls', 'stitched', 'shaka'),
                                ('Shaka', 'dash', 'guided', 'shaka'), ('Shaka', 'dash', 'stitched', 'shaka'), ('dash.js pull request', 'dash', 'guided', 'dashpr'), ('dash.js', 'dash', 'stitched', 'dashjs')):
        c = cells(p, '1.11.2' if p == 'media3' else '', proto, arm); rows.append([f'{name}, {proto.upper()}', arm] + ['-' if s not in c else f"{'' if passed(c[s]) else 'x '}{'to end' if s.startswith('drop') and stuck(c[s]) else sec(c[s]['longest_still_s'])}" for s in ('drop-mid-5s', 'hang-mid-5s', 'drop-mid-15s', 'hang-mid-15s')])
    return table(['Player', 'Version', '5 s, refused', '5 s, unanswered', '15 s, refused', '15 s, unanswered'], rows)


def seed():
    path = 'data/results/brk4.csv'
    if not os.path.exists(path): return ''
    sep = {r['stream']: r for r in R if r['player'] == 'hlsjs:sep'}; want = {j['id'].split('-')[0]: j.get('predicted') for j in json.load(open('data/runs/brk4-seed101.plan.json'))}; rows = []
    for r in sorted((r for r in csv.DictReader(open(path)) if r['stream'] in want and r['player'] == 'hlsjs'), key=lambda r: r['stream']):
        d = spec(r); ads = ' + '.join(x.strip() for x in r['shown_s'].split('|')) or '0'
        rows.append([r['stream'], d['seg'], d['phase'], d['lead'], d['win'], d['form'], d['res'], 'on' if d['snap'] == 'both' else 'off', want[r['stream']] or 'none', 'pass' if passed(r) else 'fail', ads, sec(r['longest_still_s']), brief(sep[r['stream']])])
    return table(['Stream', 'Segment (s)', 'Position', 'Ahead (s)', 'Window (s)', 'Ad', 'Resume offset', 'Snap', 'Predicted', 'Result', 'Ad shown (s)', 'Longest still (s)', 'In place off'], rows)


if __name__ == '__main__':
    with open(sys.argv[1] if len(sys.argv) > 1 else 'data/results/paper_tables.md', 'w') as f:
        f.write('\n'.join(f'## {t.__name__}\n\n{t()}\n' for t in (totals, faults, reports, streams, perstream, more, seed, faults_all, hang)))
