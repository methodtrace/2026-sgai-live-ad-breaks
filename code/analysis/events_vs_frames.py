"""Compare what a player reports about its ads with what it put on screen.

For each run: the number of ad starts, impressions and completions among the player's own events, and what the screen
showed, read the same way as in evaluate.py (screenshots where the run has them, sampled every 0.5 s, so a duration is
known to about 0.5 s). An ad showing is a stretch of consecutive frames of one ad with its picture moving. Columns:
  ad_errors     error events the player dispatched (hls.js: hlsError other than an aborted request, and
                hlsInterstitialAssetError; Shaka: AD_ERROR; Media3: AD_ERROR and the player's own error)
  shown         length in seconds of every showing, in order, as "ad_a 8.1; ad_b 7.9"
  full, cut     showings of at least the ad's length less one second, and shorter ones; a showing still going when the
                run stopped is in neither
  ad_seconds    seconds of moving ad picture in total
  still_seconds seconds in which the player's area showed one frame standing still for more than 2 s, or no picture,
                after playback had started, counted from the first sample of the frame that stood still; once the primary has reached its end, only the
                frame of an ad that did not play out counts

usage: python3 events_vs_frames.py --out FILE.csv RUNDIR [RUNDIR ...]
"""
import argparse, csv, glob, gzip, json, os

from evaluate import label, observe, position, presented

HLSJS = ('hlsInterstitialAssetStarted', None, None, 'hlsInterstitialAssetEnded')
MEDIA3 = ('AD_STARTED', None, None, 'AD_COMPLETE')
# (start, impression, playing, complete); Shaka documents AD_PLAYING, not AD_STARTED, as proof that the ad renders
EVENTS = {'hlsjs': HLSJS, 'hlsjs-noinplace': HLSJS, 'vj10-hlsjs': HLSJS, 'media3': MEDIA3,
          'shaka': ('AD_STARTED', 'AD_IMPRESSION', 'AD_PLAYING', 'AD_COMPLETE')}
LENGTH = {'ad_a': 8, 'ad_b': 8, 'ad_long': 32, 'ad_hd': 8, 'ad_vo': 8}


def showings(pres, samples=(), start=False):
    """[(ad, seconds on screen, ended)], with start=True [(ad, seconds, ended, start time)]. The external source plays one
    ad again and again, so there, given the samples, a position that jumps back begins a new showing."""
    out, cur, prev, at, was = [], None, None, None, None
    for k, (t, lab, _, _) in enumerate(pres):
        now = position(samples[k]) if samples else None
        front = sum(bool(p.get('shown')) for p in samples[k]['px']) if samples else None      # another element in front is no jump
        if cur and lab != cur[0]:       # an ad that freezes ends at the first sample of its standing frame
            out.append((cur[0], (prev if lab == 'still' else t) - cur[1], True, cur[1])); cur = None
        elif cur and samples and front == was and now < at - 1 and prev - cur[1] > 1:       # the new showing's own position tells how long ago it began
            begun = max(prev, t - now)
            out.append((cur[0], begun - cur[1], True, cur[1])); cur = (lab, begun)
        prev, at, was = t, now, front
        if cur is None and lab in LENGTH:
            cur = (lab, t)
    if cur:
        out.append((cur[0], pres[-1][0] - cur[1], False, cur[1]))
    return out if start else [s[:3] for s in out]


def is_error(e):
    x = e['data'] or {}
    return e['type'] in ('AD_ERROR', 'error', 'hlsInterstitialAssetError') or (e['type'] == 'hlsError' and x.get('details') != 'aborted')


def missing(pres):
    """Indexes of the samples in stretches of more than 2 s without a picture, once there has been one."""
    out, i, seen = set(), 0, False
    while i < len(pres):
        k = i
        while k + 1 < len(pres) and (pres[k + 1][1] is None) == (pres[i][1] is None):
            k += 1
        if pres[i][1] is None and seen and pres[min(k + 1, len(pres) - 1)][0] - pres[i][0] > 2:
            out.update(range(i, k + 1))
        seen = seen or pres[i][1] is not None
        i = k + 1
    return out


def still_time(d, pres):
    """Seconds in which the picture stood still for more than 2 s or was missing."""
    sh = showings(pres, d['samples'] if d['kind'] == 'ext' else ())
    length = {**LENGTH, 'ad_a': 10} if d['kind'] == 'ext' else LENGTH      # the external source's ad
    still, vod, gone = 0.0, d['case'].startswith('v-'), missing(pres)
    ended, whole = False, bool(sh) and sh[-1][1] >= length[sh[-1][0]] - 1
    for k, ((t, lab, ct, _), nxt, s) in enumerate(zip(pres, pres[1:], d['samples'])):
        ended = ended or (vod and lab == 'main' and ct > 118)
        if lab == 'still' or (lab is None and (still or k in gone)):
            since = pres[k - 1][0] if lab == 'still' and pres[k - 1][1] not in ('still', None) else t
            still += nxt[0] - since if not ended or (label(s) in LENGTH and not whole) else 0
    return still


def run_files(spec):
    """Trace files of RUNDIR[:PREFIX[:PLAYER,...]]: cases that start with PREFIX, and only the named players."""
    d, prefix, players = (spec.split(':') + ['', ''])[:3]
    keep = [f'-{p}-r' for p in players.split(',') if p]
    names = [os.path.basename(f) for f in sorted(glob.glob(os.path.join(d, '*.json.gz')))]
    return [os.path.join(d, n) for n in names if n.startswith(prefix) and (not keep or any(k in n for k in keep))]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('dirs', nargs='+')
    a = ap.parse_args(); rows = []
    for rd in a.dirs:
        for f in sorted(glob.glob(os.path.join(rd, '*.json.gz'))):
            with gzip.open(f) as fh:
                d = json.load(fh)
            if d['player'] not in EVENTS or d['kind'] == 'apple':
                continue
            o, pres = observe(d), presented(d)
            n = [sum(e['type'] == x for e in d['events']) if x else '' for x in EVENTS[d['player']]]
            sh = showings(pres, d['samples'] if d['kind'] == 'ext' else ())
            length = {**LENGTH, 'ad_a': 10} if d['kind'] == 'ext' else LENGTH      # the external source's ad
            still = still_time(d, pres)
            rows.append({'rundir': os.path.basename(rd.rstrip('/')), 'case': d['case'], 'player': d['player'], 'version': o['version'],
                         'rep': d['rep'], 'ad_starts': n[0], 'ad_impressions': n[1], 'ad_playing': n[2], 'ad_completes': n[3], 'ad_errors': sum(map(is_error, d['events'])),
                         'full': sum(e and s >= length[l] - 1 for l, s, e in sh), 'cut': sum(e and s < length[l] - 1 for l, s, e in sh),
                         'ad_seconds': round(sum(s for _, s, _ in sh), 1), 'still_seconds': round(still, 1),
                         'shown': '; '.join(f'{l} {s:.1f}' for l, s, _ in sh)})
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    with open(a.out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f'{len(rows)} runs -> {a.out}')


if __name__ == '__main__':
    main()
