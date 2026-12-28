"""How long before a live break hls.js creates the ad's player, and how much of the ad is missing on screen.

One row for each ad that hls.js announced and that had finished when its run stopped. hls.js creates the player when it
sees the tag, so the lead tells a tag announced ahead of its segment from one that came with it. Paper, Section 4.3.

usage: python3 tag_lead.py --out FILE.csv RUNDIR[:PREFIX[:PLAYER,...]] [...]
"""
import argparse, csv, gzip, json, os

from evaluate import presented
from events_vs_frames import LENGTH, run_files, showings


def ads(path):
    with gzip.open(path) as f:
        d = json.load(f)
    ext = d['kind'] == 'ext'; pres = presented(d); shown = showings(pres, d['samples'] if ext else (), start=True)
    made, out, begin = {}, [], None
    for e in d['events']:
        x = e['data'] or {}; key = (x.get('id'), str(x.get('asset')))
        if e['type'] == 'hlsInterstitialAssetPlayerCreated':
            made[key] = e['t']
        elif e['type'] == 'hlsInterstitialAssetStarted':
            begin = e['t'] / 1000
            first = min((t for (i, _), t in made.items() if i == x.get('id')), default=e['t'])
        elif e['type'] == 'hlsInterstitialAssetEnded' and begin is not None and begin >= 3:      # a break under way at the join is left out
            ad = next((a for a in sorted(LENGTH, key=len, reverse=True) if a in str(x.get('uri'))), 'ad_a')
            seen = sum(s for lab, s, _, t in shown if lab == ad and begin - 0.3 <= t <= e['t'] / 1000)
            out.append({'rundir': os.path.basename(os.path.dirname(path)), 'case': d['case'], 'player': d['player'], 'rep': d['rep'], 'start_s': round(begin, 1),
                        'lead_s': round(begin - first / 1000, 1), 'missing_s': round((10 if ext else LENGTH[ad]) - seen, 1)})
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('dirs', nargs='+')
    a = ap.parse_args()
    rows = [r for s in a.dirs for p in run_files(s) for r in ads(p)]      # small files, a few seconds in all
    with open(a.out, 'w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f'{len(rows)} ads -> {a.out}')
