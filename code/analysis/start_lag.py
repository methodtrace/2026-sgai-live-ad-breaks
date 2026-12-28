#!/usr/bin/env python3
"""Time from a player's ad start event to the first ad frame on screen, for ads that did appear (HLS cases).

usage: start_lag.py --out FILE.csv NAME=RUNDIR[:caseprefix[:players]] [...]
Sources that share NAME are pooled. An ad counts when its first frame falls between 0.6 s before and 2 s after the event;
the harness samples the screen about every half second, so 0.6 s is its resolution.
"""
import argparse, csv, gzip, json, os, statistics
from concurrent.futures import ProcessPoolExecutor
from evaluate import presented
from events_vs_frames import run_files, showings
from counting_rules import instances

EARLY, LATE = 0.6, 2.0


def lags(path):
    with gzip.open(path) as f:
        d = json.load(f)
    if d['kind'] != 'hls' or d['case'] in ('v-none', 'l-none'):
        return []
    pr = presented(d)
    shown = [s[3] for s in showings(pr, start=True)]
    out = []
    for i in instances(d, pr[-1][0]):
        c = [t - i['start'] for t in shown if -EARLY <= t - i['start'] <= LATE]
        if c:
            out.append(min(c, key=abs))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('sources', nargs='+')
    a = ap.parse_args()
    groups = {}
    for s in a.sources:
        name, src = s.split('=', 1)
        groups.setdefault(name, []).extend(run_files(src))
    with ProcessPoolExecutor(os.cpu_count()) as ex, open(a.out, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['player', 'ads', 'median_s', 'min_s', 'max_s'])
        for name, files in groups.items():
            x = [v for r in ex.map(lags, files) for v in r]
            if x:
                w.writerow([name, len(x), f'{statistics.median(x):.2f}', f'{min(x):.2f}', f'{max(x):.2f}'])


if __name__ == '__main__':
    main()
