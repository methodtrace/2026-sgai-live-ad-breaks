"""Test the evaluator itself: put a known fault into runs that pass and count how often the check that should notice does.

Faults: the primary resumes 8 s too late; the picture freezes 3 s into the ad; the ad's frames are replaced by the
primary's; the last 3 s of the ad are replaced by the primary; the two ads of a list swap places; interstitial requests
lose _HLS_primary_id. A fault is caught when a check that passed on the untouched run fails on the altered one.

usage: python3 check_checks.py --out FILE.csv RUNDIR [RUNDIR ...]
"""
import argparse, copy, csv, gzip, json, os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from evaluate import CHECKS, COLORS, label, observe
from events_vs_frames import run_files

TEST = {c['name']: c for c in CHECKS}


def passes(run, check):
    o = observe(run)
    return bool(TEST[check]['applies'](o)) and bool(TEST[check]['test'](o)[0])


def in_ad(run):
    return [s for s in run['samples'] if (label(s) or '').startswith('ad_')]


def paint(sample, name):
    sample['scr']['c'] = list(COLORS[name])


def late_resume(run):
    last = in_ad(run)[-1]['t']
    for s in run['samples']:
        if s['t'] > last:
            s['ct'] += 8


def freeze(run):
    ads = in_ad(run); t0 = ads[0]['t'] + 3000
    frozen = next(s for s in ads if s['t'] >= t0)
    for s in run['samples']:
        if s['t'] >= t0:
            s['scr'] = copy.deepcopy(frozen['scr'])


def no_ad(run):
    for s in in_ad(run):
        paint(s, 'main')


def cut(run):
    ads = in_ad(run); end = ads[-1]['t'] - 3000
    for s in ads:
        if s['t'] > end:
            paint(s, 'main')


def swap(run):
    for s in in_ad(run):
        paint(s, 'ad_b' if label(s) == 'ad_a' else 'ad_a')


def no_id(run):
    for e in run['server']:
        e['q'].pop('_HLS_primary_id', None); e['psid'] = None


ONE_BREAK = {'v-uri', 'v-list', 'v-resume-pos', 'v-hd', 'v-ad-noaudio', 'dv-uri', 'dv-insert', 'dv-url'}
FAULTS = [('primary resumes 8 s late', late_resume, 'resume_position', ONE_BREAK), ('picture freezes 3 s into the ad', freeze, 'no_blank', ONE_BREAK),
          ('ad never on screen', no_ad, 'plays', ONE_BREAK), ('last 3 s of the ad missing', cut, 'plays', ONE_BREAK),
          ('two ads in the wrong order', swap, 'list_order', {'v-list'}), ('session identifier missing', no_id, 'primary_id_interstitial', {'v-uri'})]


def one(path):
    with gzip.open(path) as f:
        run = json.load(f)
    out = []
    for name, alter, check, cases in FAULTS:
        if run['case'] in cases and passes(run, 'plays') and passes(run, check):
            bad = copy.deepcopy(run); alter(bad)
            out.append((name, check, not passes(bad, check)))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('dirs', nargs='+')
    a = ap.parse_args(); n, hit = Counter(), Counter()
    cases = set().union(*(f[3] for f in FAULTS))
    files = [f for d in a.dirs for f in run_files(d) if any(os.path.basename(f).startswith(c + '-') for c in cases)]
    with ProcessPoolExecutor() as ex:
        for rs in ex.map(one, files, chunksize=4):
            for name, check, caught in rs:
                n[name, check] += 1; hit[name, check] += caught
    with open(a.out, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['fault', 'check', 'runs_altered', 'caught'])
        w.writerows([k[0], k[1], n[k], hit[k]] for k in ((x[0], x[2]) for x in FAULTS))
    for k in n:
        print(f'{k[0]}: {hit[k]} of {n[k]} caught by {k[1]}')


if __name__ == '__main__':
    main()
