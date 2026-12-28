"""Draw the companion study's figures from the stored traces and data/results. Output: OUTDIR/*.pdf (default docs/figures)

usage: python3 code/analysis/figures.py [OUTDIR]   (run from the repository root; needs matplotlib)
"""
import csv, glob, gzip, json, os, sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch
from matplotlib.lines import Line2D

sys.path.insert(0, 'code/analysis')
from evaluate import presented          # noqa: E402
from events_vs_frames import EVENTS     # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else 'docs/figures'
WIDTH = 6.5                             # inches: the text width of the PDF
CONTENT, AD, STILL, INK, HLS, OTHER = '#C9CED6', '#D9822B', '#3B3B3B', '#222222', '#B3261E', '#2B5C8A'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8, 'xtick.labelsize': 7,
                     'ytick.labelsize': 7, 'legend.fontsize': 7, 'legend.frameon': False, 'axes.spines.top': False,
                     'axes.spines.right': False, 'pdf.fonttype': 42, 'savefig.bbox': 'tight', 'savefig.pad_inches': 0.03})


def load(pattern):
    with gzip.open(sorted(glob.glob(pattern))[0]) as f:
        return json.load(f)


def harness():
    fig, ax = plt.subplots(figsize=(WIDTH, 2.35)); ax.set(xlim=(0, 100), ylim=(0, 40)); ax.axis('off')

    def box(x, y, w, h, text, fill='white'):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=1', fc=fill, ec=INK, lw=0.9))
        ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=7, linespacing=1.35)

    def arrow(a, b):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=9, lw=0.9, color=INK, shrinkA=0, shrinkB=0))
    box(0, 25, 27, 12, 'HLS generator\nDASH: Livesim2\none behavior per stream', '#EEF1F5')
    box(0, 5, 27, 12, 'Independent sources\nEyevinn ad proxy\nApple sample', '#EEF1F5')
    box(34, 14, 15, 14, 'Player\nin its default\nconfiguration', '#FBE9D6')
    arrow((27, 31), (34, 24.5)); arrow((27, 11), (34, 17.5))
    for y, t in ((28.5, 'Requests\nwhat the player asked for'), (15.5, 'Events\nwhat the player reports'), (2.5, 'Screen, every 0.5 s\nwhat a viewer sees')):
        box(56, y, 27, 10, t)
        arrow((49, 21), (56, y + 5)); arrow((83, y + 5), (89, 21))
    box(89, 14, 11, 14, 'Checks\nclause by\nclause', '#EEF1F5')
    fig.savefig(f'{OUT}/harness.pdf'); plt.close(fig)


def timeline():
    runs = [('hls.js 1.7.5\ndefault', 'data/runs/cur4/l-uri-hlsjs-r1-*'), ('hls.js 1.7.5\nin place off', 'data/runs/cur4-noinplace/l-uri-*-r1-*'),
            ('Shaka 5.4.0', 'data/runs/cur7-shaka540/l-uri-shaka-r1-*'), ('Media3 1.11.1', 'data/runs/media3-live/l-uri-media3-r1-*')]
    fig, ax = plt.subplots(figsize=(WIDTH, 2.7)); h = 0.34
    for row, (name, pat) in enumerate(runs):
        d, y = load(pat), len(runs) - 1 - row
        start, _, _, done = EVENTS[d['player']]
        ev = [(e['t'] / 1000, e['type'], (e['data'] or {}).get('details')) for e in d['events']]
        t0 = next(t for t, k, _ in ev if k == start)
        pres = presented(d)
        for (t, lab, *_), nxt in zip(pres, pres[1:]):       # a frozen stretch starts at its first repeated frame
            lab = 'still' if nxt[1] == 'still' else lab
            colour = {'main': CONTENT, 'still': STILL}.get(lab, AD if (lab or '').startswith('ad_') else 'white')
            a, b = max(t - t0, -6), min(nxt[0] - t0, 40)
            if a < b:
                ax.barh(y, b - a, left=a, height=h, color=colour, lw=0, hatch=None)
        for t, k, det in ev:
            t -= t0
            if -6 <= t <= 40 and k in (start, done):
                ax.plot(t, y + h / 2 + 0.13, marker='>' if k == start else 's', ms=5, color=INK, mec=INK, clip_on=False)
            if -6 <= t <= 40 and det == 'bufferStalledError':
                ax.plot(t, y + h / 2 + 0.33, marker='x', ms=5, color=HLS, mew=1.4)
    ax.set(yticks=range(len(runs)), yticklabels=[n for n, _ in runs][::-1], xlim=(-6, 40), ylim=(-0.35, len(runs) - 0.35),
           xlabel="Seconds after the player's start event for an 8 s ad")
    ax.set_xticks(range(-5, 41, 5)); ax.spines['left'].set_visible(False); ax.tick_params(axis='y', length=0, labelsize=8)
    ax.legend(handles=[Patch(color=CONTENT, label='program, moving'), Patch(color=AD, label='ad, moving'), Patch(color=STILL, label='one frozen frame'),
                       Line2D([], [], marker='>', ls='', color=INK, ms=5, label='ad started (event)'), Line2D([], [], marker='s', ls='', color=INK, ms=5, label='ad ended (event)'),
                       Line2D([], [], marker='x', ls='', color=HLS, ms=5, mew=1.4, label='stall error (event)')],
              ncol=3, loc='lower center', bbox_to_anchor=(0.45, 1.0), handlelength=1.3, columnspacing=1.6)
    fig.savefig(f'{OUT}/timeline.pdf'); plt.close(fig)


def position_and_window():
    inst = list(csv.DictReader(open('data/results/counting_rules_instances.csv')))
    where = {('plan', 'l-uri'): (0.0, 8), ('phase', 'l-uri-p05'): (0.5, 8), ('phase', 'l-uri-p15'): (1.5, 8), ('proxy-early', 'ext-live'): (0.6, 10), ('proxy-late', 'ext-live'): (1.4, 10),
             ('proxy-boundary', 'ext-live'): (0.0, 10), ('late', 'l-uri-late'): (0.0, 8)}
    fig, (a, b) = plt.subplots(1, 2, figsize=(WIDTH, 2.5), gridspec_kw={'width_ratios': [1.25, 1], 'wspace': 0.32})
    seen = {}
    for r in inst:
        k = (r['set'], r['case'])
        if k not in where or r['open'] == 'True' or r['player'] not in ('hlsjs', 'hlsjs-noinplace') or float(r['start_s']) < 3:      # under way at the join
            continue
        x, length = where[k]; off = r['player'] != 'hlsjs'
        y = 100 * float(r['shown_s']) / length
        n = seen[k, off] = seen.get((k, off), -1) + 1
        a.plot(x + (0.028 if off else -0.028) + (n % 3 - 1) * 0.012, y, marker='o' if k[0].startswith('proxy') else 'v' if k[0] == 'late' else '^', ms=4, ls='', mfc='white' if off else HLS,
               mec=OTHER if off else HLS, mew=0.9)
    a.axvspan(1.0, 2.0, color='#F3E3E1', lw=0, zorder=0); a.axvspan(0, 0.1, color='#F3E3E1', lw=0, zorder=0); a.text(1.97, 53, 'counts as\naligned', ha='right', va='center', fontsize=7, color='#6B2A25')
    a.set(xlim=(-0.12, 2.0), ylim=(-5, 116), xlabel='Start of the break within its 2 s segment (s)', ylabel='Ad shown (% of its length)')
    a.set_xticks([0, 0.5, 1.0, 1.5, 2.0]); a.set_yticks([0, 25, 50, 75, 100])
    a.legend(handles=[Line2D([], [], marker='s', ls='', color=HLS, ms=4.5, label='default'), Line2D([], [], marker='s', ls='', mfc='white', mec=OTHER, ms=4.5, label='in place off'),
                      Line2D([], [], marker='^', ls='', mfc='none', mec=INK, ms=4.5, label='my generator'),
                      Line2D([], [], marker='v', ls='', mfc='none', mec=INK, ms=4.5, label='same, late tag'), Line2D([], [], marker='o', ls='', mfc='none', mec=INK, ms=4.5, label='Eyevinn proxy')],
             ncol=3, loc='lower left', bbox_to_anchor=(-0.02, 1.0), handletextpad=0.3, columnspacing=1)
    pts = []
    for case, win in (('l-uri-w10', 20), ('l-uri', 30), ('l-uri-w22', 44)):
        for f in glob.glob(f'data/runs/cur5-hlsjs/{case}-hlsjs-r*.json.gz'):
            d = load(f); start, _, _, done = EVENTS['hlsjs']
            ev = [(e['t'] / 1000, e['type']) for e in d['events'] if e['type'] in (start, done)]
            pres = presented(d); i = next(i for i, p in enumerate(pres) if p[1] == 'still'); k = i
            while k < len(pres) and pres[k][1] == 'still':
                k += 1
            pts.append((win, pres[k][0] - pres[i - 1][0], ev[1][0] - ev[0][0]))
    for j, (w, picture, event) in enumerate(sorted(pts)):
        b.plot(w + (j % 3 - 1) * 0.7, picture, 'o', color=STILL, ms=4); b.plot(w + (j % 3 - 1) * 0.7, event, 's', mfc='white', mec=INK, ms=4)
    b.plot([14, 50], [16, 52], color='#8A8A8A', lw=0.9, ls='--', zorder=0); b.text(33, 31.5, 'window + 2 s', color='#6B6B6B', fontsize=7)
    b.axhline(8, color=AD, lw=1.2); b.text(50, 9, 'length of the ad', ha='right', color='#8F5210', fontsize=7)
    b.set(xlim=(14, 50), ylim=(0, 54), xlabel='Live playlist window (s)', ylabel='Duration (s)'); b.set_xticks([20, 30, 44])
    b.legend(handles=[Line2D([], [], marker='o', ls='', color=STILL, ms=4, label='picture frozen'), Line2D([], [], marker='s', ls='', mfc='white', mec=INK, ms=4, label='started to ended')],
             ncol=1, loc='lower left', bbox_to_anchor=(-0.02, 1.0), handletextpad=0.3)
    a.text(-0.2, 1.22, 'a', transform=a.transAxes, fontweight='bold', fontsize=9); b.text(-0.2, 1.22, 'b', transform=b.transAxes, fontweight='bold', fontsize=9)
    fig.savefig(f'{OUT}/position_window.pdf'); plt.close(fig)
    return sorted(pts)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    harness(); timeline(); print(position_and_window())
