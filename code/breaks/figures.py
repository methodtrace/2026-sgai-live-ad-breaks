"""Draw the break figures from data/runs and data/results. usage: python3 code/breaks/figures.py [outdir]   (from the repository root)"""
import csv, glob, json, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle

OUT = sys.argv[1] if len(sys.argv) > 1 else 'figures'
AT = 108                                    # the changed breaks start at this program time (s)
PROGRAM, AD, STILL, INK, GOOD, BAD = '#9DC3E6', '#C4500C', '#141414', '#222222', '#7FB59A', '#B3261E'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8, 'xtick.labelsize': 7, 'ytick.labelsize': 7.5, 'legend.fontsize': 7, 'legend.frameon': False,
                     'axes.spines.top': False, 'axes.spines.right': False, 'pdf.fonttype': 42, 'savefig.bbox': 'tight', 'savefig.pad_inches': 0.03})


def strips(path, until=45):
    """(start, end, kind) in seconds from the last program frame before the break; kind: program, ad or still (no new frame for over 1 s)."""
    r = json.load(open(path)); f = [(t / 1000, p, n) for t, e, vis, p, n in r['F'] if vis and p >= 0]
    t0 = max(t for t, p, n in f if p == 0 and n / 30 < AT); new, last = [], None
    for t, p, n in f:
        if (p, n) != last: new.append((t - t0, p)); last = (p, n)
    end = r['job']['secs'] - t0; new.append((end, None)); out = []
    for (a, p), (b, _) in zip(new, new[1:]):
        kind = 'still' if b - a > 1 else 'program' if p == 0 else 'ad'
        if out and out[-1][2] == kind and a - out[-1][1] < 0.01: out[-1][1] = b
        else: out.append([a, b, kind])
    # Shaka keeps the program element under the ad and moves it along, so single program frames are presented where nobody sees them (screencheck.js)
    out = [x for i, x in enumerate(out) if not (x[2] == 'program' and x[1] - x[0] < 0.3 and 0 < i < len(out) - 1 and out[i - 1][2] == out[i + 1][2] == 'ad')]
    for x, y in zip(out, out[1:]): x[1] = y[0]
    whole = []                              # one bar per stretch: bars that touch show a hairline where they meet
    for x in out:
        if whole and whole[-1][2] == x[2]: whole[-1][1] = x[1]
        else: whole.append(x)
    out = whole
    ads = [t for t, p, n in f if p]; back = next((n / 30 - AT for t, p, n in f if ads and t > ads[-1] and p == 0), None)
    return [(max(a, -5), min(b, until), k) for a, b, k in out if b > -5 and a < until], back


def frozen():
    """Shortest freeze (s) in the 170 s recordings of the stream of Figure 1; the recording drawn there stops before the program returns."""
    return min(max(b - a for a, b, k in strips(p, 170)[0] if k == 'still') for p in glob.glob('data/runs/brk9-long/long-end-during-w60-hlsjs-r*.json'))


def early():
    rows = [('Stitched, all four players', 'brk1-changes/end-during-hls-stitched-hlsjs-r1'), ('AVPlayer', 'avp-changes/end-during-hls-guided-avplayer-r1'),
            ('Shaka 5.4.0', 'brk1-changes/end-during-hls-guided-shaka-r1'), ('Media3 1.11.2', 'brk3-1.11.2-changes/end-during-hls-guided-media3-r1'),
            ('hls.js 1.7.5, in place off', 'brk1-changes/end-during-hls-guided-hlsjs_sep-r1'), ('hls.js 1.7.5, default', 'brk1-changes/end-during-hls-guided-hlsjs-r1')]
    fig, ax = plt.subplots(figsize=(6.5, 2.35)); color = {'program': PROGRAM, 'ad': AD, 'still': STILL}
    for y, (label, p) in enumerate(rows):
        s, back = strips(f'data/runs/{p}.json')
        for a, b, k in s: ax.barh(y, b - a, left=a, height=0.62, color=color[k], lw=0)
        note = f'frozen for {frozen():.0f} s' if back is None else 'returns on time' if abs(back - 20) < 0.5 and s_ad(s) < 21.5 else f'{s_ad(s) - 20:.0f} s of ad too many, then behind' if abs(back - 20) < 0.5 else f'misses {back - 20:.0f} s of program'
        ax.text(45.8, y, note, va='center', fontsize=7, color=INK)
    ax.axvline(20, color=STILL, lw=1, ls='--'); ax.text(20, -0.62, 'new end of the break', ha='center', fontsize=7, color=STILL)
    ax.set(yticks=range(len(rows)), yticklabels=[r[0] for r in rows], xlim=(-5, 45), xlabel='Seconds since the break began'); ax.invert_yaxis(); ax.tick_params(axis='y', length=0)
    ax.legend(handles=[Patch(color=PROGRAM, label='program'), Patch(color=AD, label='ad'), Patch(color=STILL, label='still picture')], ncol=3, loc='upper center', bbox_to_anchor=(0.45, -0.24))
    fig.savefig(f'{OUT}/early_end.pdf'); plt.close(fig)


def drop():
    rows = [(f'{n}, {a}', i, p) for i, (n, d, k) in enumerate( (('AVPlayer', 'avp-faults', 'avplayer'), ('Media3 1.11.2', 'brk5-faults-media3', 'media3'), ('hls.js 1.7.5', 'brk5-recover', 'hlsjs_rec'), ('Shaka 5.4.0', 'brk5-faults', 'shaka')))
            for a in ('guided', 'stitched') for p in sorted(glob.glob(f'data/runs/{d}/drop-mid-15s-hls-{a}-{k}*-r1.json'))[:1]]
    rows.insert(4, ('Media3, stitched, app prepares again', 1, 'data/runs/brk7-media3/again-drop-mid-15s-hls-stitched-media3_again-r1.json'))
    fig, ax = plt.subplots(figsize=(6.5, 0.27 * len(rows) + 0.45)); color = {'program': PROGRAM, 'ad': AD, 'still': STILL}
    for y, (n, i, p) in enumerate(rows):
        yy = y + 0.35 * i; s, _ = strips(p, 60)
        for x0, x1, k in s: ax.barh(yy, x1 - x0, left=x0, height=0.72, color=color[k], lw=0)
        still = sum(x1 - x0 for x0, x1, k in s if k == 'still'); ax.text(60.8, yy, 'no restart by the app' if s[-1][2] == 'still' else f'{still:.0f} s of still picture' if still else 'no interruption', va='center', fontsize=7, color=INK)
    ax.set(yticks=[y + 0.35 * i for y, (_, i, _) in enumerate(rows)], yticklabels=[n for n, _, _ in rows], xlim=(-5, 60), xlabel='Seconds since the break began'); ax.invert_yaxis(); ax.tick_params(axis='y', length=0)
    ax.legend(handles=[Patch(color=PROGRAM, label='program'), Patch(color=AD, label='ad'), Patch(color=STILL, label='still picture')], ncol=3, loc='upper center', bbox_to_anchor=(0.45, -0.24))
    fig.savefig(f'{OUT}/drop.pdf'); plt.close(fig)


def s_ad(s): return sum(b - a for a, b, k in s if k == 'ad')


def designs():
    """Who switches: the stitched and the guided design side by side."""
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 2.05), gridspec_kw={'wspace': 0.06})
    def row(ax, y, kinds, x0=0.0, w=0.62):
        for i, k in enumerate(kinds):
            if k: ax.add_patch(Rectangle((x0 + i * w, y), w - 0.05, 0.42, fc=PROGRAM if k == 'p' else AD, lw=0))
    def box(ax, x, y, w, h, text): ax.add_patch(Rectangle((x, y), w, h, fc='white', ec=INK, lw=0.8)); ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=7.5)
    def arrow(ax, a, b): ax.annotate('', b, a, arrowprops={'arrowstyle': '-|>', 'lw': 0.8, 'color': INK, 'shrinkA': 0, 'shrinkB': 0})
    def switch(ax, x, y): ax.add_patch(Rectangle((x, y), 0.07, 0.62, fc=STILL, lw=0))
    for ax, title in zip(axes, ('Stitched: the server switches', 'Guided: the player switches')):
        ax.set(xlim=(-0.1, 6.6), ylim=(0, 4.1)); ax.axis('off'); ax.text(3.2, 3.95, title, ha='center', va='top', fontsize=8.5, fontweight='bold')
    a, b = axes
    box(a, 0, 2.55, 1.6, 0.75, 'stitching\nserver'); box(a, 0, 0.55, 1.6, 0.75, 'player'); arrow(a, (0.8, 2.55), (0.8, 1.32))
    a.text(4.15, 3.25, 'one list of segments', ha='center', fontsize=7); row(a, 2.65, 'ppaapp', 2.3); switch(a, 2.3 + 2 * 0.62 - 0.06, 2.55); switch(a, 2.3 + 4 * 0.62 - 0.06, 2.55)
    a.text(4.15, 1.25, 'plays one stream', ha='center', fontsize=7); row(a, 0.65, 'ppaapp', 2.3)
    box(b, 0, 2.55, 1.6, 0.75, 'program\nserver'); box(b, 0, 0.55, 1.6, 0.75, 'player'); arrow(b, (0.8, 2.55), (0.8, 1.32)); box(b, 5.0, 1.55, 1.5, 0.62, 'ad server')
    b.text(4.15, 3.25, 'program and a signal', ha='center', fontsize=7); row(b, 2.65, 'pppppp', 2.3); b.plot([2.3 + 2 * 0.62 - 0.025] * 2, [2.5, 3.2], color=INK, lw=0.9, ls=':')
    arrow(b, (1.6, 1.15), (5.0, 1.78)); b.text(3.2, 1.72, 'asks for the ad', ha='center', fontsize=7)
    row(b, 0.65, 'ppaapp', 2.3); switch(b, 2.3 + 2 * 0.62 - 0.06, 0.55); switch(b, 2.3 + 4 * 0.62 - 0.06, 0.55); b.text(4.15, 0.12, 'leaves the program and comes back', ha='center', fontsize=7)
    fig.legend(handles=[Patch(color=PROGRAM, label='program'), Patch(color=AD, label='ad'), Patch(color=STILL, label='the switch')], ncol=3, loc='lower center', bbox_to_anchor=(0.5, -0.09))
    fig.savefig(f'{OUT}/designs.pdf'); plt.close(fig)


def grid():
    R = [r for f in ('brk1', 'avp', 'brk2', 'brk3') for r in csv.DictReader(open(f'data/results/{f}.csv'))]
    names = [('avplayer', '', 'hls', 'AVPlayer'), ('hlsjs:sep', '', 'hls', 'hls.js, in place off'), ('media3', '1.11.2', 'hls', 'Media3'), ('shaka', '', 'hls', 'Shaka'), ('hlsjs', '', 'hls', 'hls.js, default'),
             ('shaka', '', 'dash', 'Shaka'), ('dashpr', '', 'dash', 'dash.js pull request')]
    ordi = [f'o{i:02d}' for i in range(1, 13)]
    chg = ['extend-during', 'swap-before', 'drop-before', 'zero-before', 'zero-before-bare', 'end-before', 'end-before-bare', 'end-during', 'end-during-bare']
    head = ['extend', 'swap', 'withdraw', 'cancel', 'cancel, short tag', 'cut before', 'cut before, short tag', 'cut during', 'cut during, short tag']
    fig, ax = plt.subplots(figsize=(6.5, 2.75))
    for y, (p, v, proto, label) in enumerate(names):
        yy = y + (0.5 if proto == 'dash' else 0); got = {r['stream']: r['passes'] == r['runs'] for r in R if r['player'] == p and r['protocol'] == proto and r['arm'] == 'guided' and r['version'].startswith(v) and not (proto == 'dash' and r['stream'] == 'drop-before')}          # DASH prohibits it
        for x, s in enumerate(ordi + chg):
            xx = x + (0.5 if x >= 12 else 0)
            if s in got:
                ax.add_patch(Rectangle((xx, yy), 0.9, 0.86, fc=GOOD if got[s] else BAD, lw=0))
                if not got[s]: ax.text(xx + 0.45, yy + 0.45, '×', color='white', ha='center', va='center', fontsize=8)
        ax.text(-0.3, yy + 0.43, f'{label} ({"HLS" if proto == "hls" else "DASH"})', ha='right', va='center', fontsize=7.5)
        ax.text(22, yy + 0.43, f'{sum(got.values())} of {len(got)}', va='center', fontsize=7.5)
    for x, h in enumerate(head): ax.text(x + 12.95, -0.12, h, rotation=48, ha='left', va='bottom', fontsize=6.8)
    for x in range(12): ax.text(x + 0.45, -0.12, str(x + 1), ha='center', va='bottom', fontsize=6.8)
    ax.text(5.9, -0.85, 'ordinary breaks, streams 1 to 12', ha='center', va='bottom', fontsize=7.5)
    ax.set(xlim=(-0.1, 24), ylim=(7.6, -0.1)); ax.axis('off')
    fig.savefig(f'{OUT}/grid.pdf'); plt.close(fig)


if __name__ == '__main__':
    designs(); early(); grid(); drop()
