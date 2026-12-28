"""Score simple ad-counting rules against the picture on screen.

Every ad a player announces in the HLS cases is one instance: from its start event to its completion, the next start,
the end of the break or the end of the run. The rules use only what an application on the page can read: the player's
events, its reported playback position and the clock. The screen decides whether they are right.

  impression rules   start            the player dispatched its start event
                     start+position   ... and the playback position advanced by at least 0.5 s during the instance
  completion rules   complete         the player dispatched its completion event
                     +length          ... within 1 s of the creative's length after the start event
                     +no error        ... and dispatched no asset error during the instance
                     +both            both of these conditions

over  = counted, although no moving ad frame was shown (impressions) or the ad was not shown to its end (completions)
under = not counted, although it was shown (to its end)
Instances that start in the last 1.5 s of a run are left out; for completions also those still open when the run stops.

usage: python3 counting_rules.py --out FILE.csv [--instances FILE.csv] NAME=RUNDIR[:PREFIX[:PLAYER,...]] ...
       PREFIX keeps only cases whose name starts with it (v- or l-), PLAYER only that player's runs. Batches with the same NAME are added up.
"""
import argparse, csv, gzip, json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from evaluate import position, presented
from events_vs_frames import EVENTS, LENGTH, run_files, showings

SKIP = ('v-none', 'l-none')
IMPRESSION, COMPLETION = ('start', 'start+position'), ('complete', '+length', '+no error', '+both')
CREATIVE = tuple(LENGTH)
MOVED = 0.5      # seconds. Over all sets, ads that never appeared move the position by 0.21 s at most, ads that appeared by 1.1 s at least


def instances(d, end):
    start, _, _, done = EVENTS[d['player']]
    out, cur = [], None
    for e in d['events']:
        t, x = e['t'] / 1000, e['data'] or {}
        if e['type'] == start:
            if cur:
                cur['end'] = cur['end'] or t; out.append(cur)
            cur = {'start': t, 'end': None, 'complete': None, 'error': False,
                   'ad': next((a for a in sorted(CREATIVE, key=len, reverse=True) if a in str(x.get('uri') or '')), None)}
        elif cur and e['type'] == done and cur['complete'] is None:
            cur['complete'] = t; cur['end'] = cur['end'] or t
        elif cur and e['type'] in ('AD_STOPPED', 'AD_BREAK_ENDED', 'hlsInterstitialsPrimaryResumed'):
            cur['end'] = cur['end'] or t
        elif cur and cur['end'] is None and e['type'] in ('hlsInterstitialAssetError', 'AD_ERROR'):
            cur['error'] = True
    if cur:
        out.append(cur)
    for i in out:
        i['open'] = i['end'] is None
        i['end'] = i['end'] or end
    return out


def advance(d, a, b):
    """Seconds by which the reported position moved forward at no more than playing speed, between a and b."""
    s = [(x['t'] / 1000, position(x)) for x in d['samples'] if a <= x['t'] / 1000 <= b]
    return sum(c1 - c0 for (t0, c0), (t1, c1) in zip(s, s[1:]) if 0.02 < c1 - c0 <= (t1 - t0) * 1.5 + 0.3)


def score(path):
    with gzip.open(path) as f:
        d = json.load(f)
    if d['player'] not in EVENTS or d['kind'] not in ('hls', 'ext') or d['case'] in SKIP:
        return []
    end, pres = d['samples'][-1]['t'] / 1000, presented(d)
    length = {**LENGTH, 'ad_a': 10} if d['kind'] == 'ext' else LENGTH
    # the same showings as Table 4, with their start times
    shown = [(t0, t0 + sec, lab, ended) for lab, sec, ended, t0 in showings(pres, d['samples'] if d['kind'] == 'ext' else (), start=True)]
    inst = [i for i in instances(d, end) if i['start'] < end - 1.5]
    for i in inst:
        i['shown'] = []
    for s in shown:      # a showing belongs to the instance it overlaps most
        best = max(inst, key=lambda i: min(i['end'] + 0.6, s[1]) - max(i['start'] - 0.3, s[0]), default=None)
        if best and min(best['end'] + 0.6, s[1]) - max(best['start'] - 0.3, s[0]) > 0:
            best['shown'].append(s)
    out = []
    for i in inst:
        ad = i['ad'] or ('ad_long' if d['case'] == 'v-limit' else 'ad_a')      # the length comes from the test plan, never from the picture
        ok_len = i['complete'] is not None and abs(i['complete'] - i['start'] - length[ad]) <= 1
        out.append({'case': d['case'], 'player': d['player'], 'rep': d['rep'], 'start_s': round(i['start'], 1), 'end_s': round(i['end'], 1), 'ad': ad,
                    'shown_s': round(sum(b - a for a, b, *_ in i['shown']), 1), 'was_shown': bool(i['shown']), 'was_full': any(e and b - a >= length[l] - 1 for a, b, l, e in i['shown']),
                    'open': i['open'] or any(not e for *_, e in i['shown']), 'start': True, 'start+position': advance(d, i['start'], i['end']) >= MOVED,
                    'complete': i['complete'] is not None, '+length': ok_len, '+no error': i['complete'] is not None and not i['error'],
                    '+both': ok_len and not i['error']})
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--instances'); ap.add_argument('sets', nargs='+')
    a = ap.parse_args(); jobs = []
    for s in a.sets:
        name, spec = s.split('=', 1); jobs += [(name, f) for f in run_files(spec)]
    with ProcessPoolExecutor() as ex:      # one run per file, independent
        rows = [{'set': n, **r} for (n, _), rs in zip(jobs, ex.map(score, [f for _, f in jobs], chunksize=8)) for r in rs]
    tab = defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        for rules, truth, keep in ((IMPRESSION, r['was_shown'], True), (COMPLETION, r['was_full'], not r['open'])):
            for rule in rules if keep else ():
                c = tab[r['set'], r['player'], rule]
                c[0] += truth; c[1] += r[rule]; c[2] += r[rule] and not truth; c[3] += truth and not r[rule]
    with open(a.out, 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['set', 'player', 'rule', 'true_count', 'counted', 'over', 'under'])
        w.writerows([*k, *v] for k, v in tab.items())
    if a.instances:
        with open(a.instances, 'w', newline='') as f:
            w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f'{len(jobs)} runs, {len(rows)} announced ads -> {a.out}')


if __name__ == '__main__':
    main()
