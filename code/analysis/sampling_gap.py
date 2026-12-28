#!/usr/bin/env python3
"""Time between two samples of screen and playhead, over the runs behind Appendix B (paper, Section 3.3).

usage: sampling_gap.py --out FILE.csv RUNDIR [...]
"""
import argparse, csv, gzip, json, os
from concurrent.futures import ProcessPoolExecutor

from events_vs_frames import run_files


def gaps(path):
    with gzip.open(path) as f:
        t = [s['t'] / 1000 for s in json.load(f)['samples']]
    return [b - a for a, b in zip(t, t[1:])]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('dirs', nargs='+')
    a = ap.parse_args()
    files = [p for d in a.dirs for p in run_files(d)]
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        x = sorted(g for r in ex.map(gaps, files, chunksize=16) for g in r)
    with open(a.out, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['runs', 'gaps', 'median_s', 'p99_s', 'max_s'])
        w.writerow([len(files), len(x), f'{x[len(x) // 2]:.2f}', f'{x[int(0.99 * len(x))]:.2f}', f'{x[-1]:.2f}'])
