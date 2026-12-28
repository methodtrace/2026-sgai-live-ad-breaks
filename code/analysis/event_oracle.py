"""Judge the same runs twice: from the player's own reports, and from the screen.

A conformance test needs something that says whether a run passed. DUE lists, for each case, the ads that a conforming
player shows within the run and for how long. Each run gets a verdict from the screen and one from each of eight tests
that see only what the player and the server's request log say. The script counts the runs that the screen fails and
the test passes (missed) and the runs that the screen passes and the test fails (false alarms).

  screen     as many ads were shown as were due (live: at least as many), each for the time due, and no picture stood still or was missing for over 2 s;
             which ads they were, and in which order, is checked by creative_order.py
  requests   some ad was requested from the server, and of each requested ad every video segment due
  events     at least one ad was announced, and every announced ad was reported complete
  +requests  events and requests
  +length    events, and each completion came the time due after the start, within 1 s
  +plan      +length, and as many ads were reported complete as were due
  +error free    events, and the player reported no error between the start and the end of an ad
  +errors    events, and the player reported no error of any kind in the whole recording
  +both      +plan and +errors

Where no ad is due, "requests" passes a run in which no ad segment was sent, and "events" one in which no ad was reported complete.
Position is outside the comparison: a player that shows the right ads and returns to the wrong point passes on screen.
An ad announced less than its length plus 2 s before the end of the run is not judged, nor one already under way when
the run starts (the first 3 s behind the proxy, the first ad in the session that joins inside a break).
usage: python3 event_oracle.py --out FILE.csv [--runs FILE.csv] SET=RUNDIR[:PREFIX[:PLAYER,...]] [...]
"""
import argparse, csv, gzip, json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from counting_rules import instances
from evaluate import presented
from events_vs_frames import EVENTS, LENGTH, is_error, run_files, showings, still_time

# seconds of each ad due in the run, in order. Left out: cases for which no clause settles whether or for how long the ad plays
# (v-replay, v-seekover, v-jump-again, v-seg404), and d-join, where the ads due depend on the moment of the join
FULL = {'v-uri': 1, 'v-list': 2, 'v-pre': 1, 'v-post': 1, 'v-once': 1, 'v-resume-omit': 1, 'v-resume-pos': 1, 'v-snap': 1, 'v-mid': 1, 'v-two': 2,
        'v-jump': 1, 'v-pod': 4, 'v-hd': 1, 'v-ad-noaudio': 1, 'l-uri': 1, 'l-uri-p05': 1, 'l-uri-p15': 1, 'l-list': 2, 'l-preload': 2,
        'v-item404': 1, 'v-seekinto': 1, 'l-join': 1, 'l-pre': 1, 'd-sgai': 2, 'd-resolve': 2, 'dv-uri': 1, 'dv-url': 1, 'dv-insert': 1,
        'dv-return': 1, 'dv-once': 1, 'dv-replay': 2, 'dv-nojump': 1}
DUE = {**{c: [8] * n for c, n in FULL.items()}, 'ext-live': [10], 'v-limit': [12], 'dv-maxdur': [12], 'dv-late': [5],
       **{c: [] for c in ('v-asset404', 'v-list404', 'v-empty', 'd-noad', 'dv-zero', 'dv-seekover')}}
FAILED_AD = {'v-asset404', 'v-list404', 'v-item404', 'v-empty', 'd-noad'}
SEEK = {'v-once', 'v-jump', 'v-seekinto', 'dv-once', 'dv-replay', 'dv-nojump', 'dv-seekover', 'dv-late'}


def group(case):
    return 'failed ad' if case in FAILED_AD else 'seek' if case in SEEK else 'DASH' if case.startswith('d') else 'live' if case[0] in 'le' else 'on demand'


TESTS = ('requests', 'events', '+requests', '+length', '+plan', '+error free', '+errors', '+both')


def judge(path):
    with gzip.open(path) as f:
        d = json.load(f)
    if d['player'] not in EVENTS or d['case'] not in DUE:
        return None
    due, ext, live = DUE[d['case']], d['kind'] == 'ext', d['case'].startswith(('l-', 'ext-', 'd-'))
    cap = due[0] if due and len(set(due)) == 1 else None        # every case has ads of one length
    length = lambda ad: cap or LENGTH[ad or 'ad_a']
    pres = presented(d); end = pres[-1][0]
    # an ad can be under way when the run starts, behind the proxy and in the session that joins inside a break; it is not judged
    first, skip = 3 if ext else 0, int(d['case'] == 'l-join')
    shown = [s for s in showings(pres, d['samples'] if ext else (), start=True) if s[3] >= first][skip:]
    inst = [i for i in instances(d, end)[skip:] if i['start'] >= first and i['start'] + length(i['ad']) + 2 < end]
    # an ad still on screen when the run stops had no time to finish
    over = [s for s in shown if s[2] or s[1] >= length(s[0]) - 1]
    right = [abs(s[1] - length(s[0])) <= 1 for s in over]
    number = lambda n: n >= len(due) if live and due and d['case'] != 'l-pre' else n == len(due)      # a live run can span further breaks
    screen = all(right) and number(len(over)) and still_time(d, pres) <= 2
    reported = [i for i in inst if i['complete'] is not None]
    done = len(reported) == len(inst) > 0 if due else not reported
    on_time = done and all(abs(i['complete'] - i['start'] - length(i['ad'])) <= 1 for i in reported)
    clean = done and not any(is_error(e) for e in d['events'])
    during = done and not any(is_error(e) and any(i['start'] < e['t'] / 1000 < i['end'] for i in inst) for e in d['events'])
    # the generator logs the ad's segments with the run's name on HLS only
    log = d['server'] if d['kind'] == 'hls' else None
    requested = None
    if log is not None:
        seg = defaultdict(set)
        for e in log:
            p = e['path'].split('/')
            if '/media/' in e['path'] and p[-1].startswith('chunk-0-') and e.get('status', 200) < 400:
                seg[p[-2]].add(p[-1])
        ads = {a: s for a, s in seg.items() if a in LENGTH}      # the primary's segments are in the log too
        requested = bool(ads) and all(len(s) >= min(LENGTH[a], cap) / 2 for a, s in ads.items()) if due else not ads
    return {'case': d['case'], 'group': group(d['case']), 'player': d['player'], 'rep': d['rep'], 'screen': screen, 'requests': requested, 'events': done,
            '+length': on_time, '+plan': on_time and number(len(reported)), '+requests': None if requested is None else done and requested,
            '+error free': during, '+errors': clean, '+both': on_time and clean and number(len(reported)),
            'due': '; '.join(map(str, due)), 'shown': '; '.join(f'{l} {s:.1f}' for l, s, _, _ in shown),
            'reported': '; '.join(f"{i['complete'] - i['start']:.1f}" if i['complete'] is not None else 'open' for i in inst), 'still': round(still_time(d, pres), 1)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--runs'); ap.add_argument('sets', nargs='+')
    a = ap.parse_args(); jobs = []
    for s in a.sets:
        name, spec = s.split('=', 1); jobs += [(name, f) for f in run_files(spec)]
    with ProcessPoolExecutor() as ex:
        rows = [{'set': n, **r} for (n, _), r in zip(jobs, ex.map(judge, [f for _, f in jobs], chunksize=8)) if r]
    tab, pairs = defaultdict(lambda: [0, 0, 0, 0]), defaultdict(list)
    for r in rows:
        for t in TESTS:
            if r[t] is not None:
                c = tab[r['set'], r['player'], r['group'], t]
                c[0] += 1; c[1] += not r['screen']; c[2] += r[t] and not r['screen']; c[3] += r['screen'] and not r[t]
                pairs[r['set'], r['player'], r['group'], t, r['case']].append((not r['screen'], r[t] and not r['screen'], r['screen'] and not r[t]))
    # the same by case: how many cases fail on the screen in every run, and how many of those the test passes in every run
    for k, c in tab.items():
        p = [v for q, v in pairs.items() if q[:4] == k]
        c += [len(p), sum(all(f for f, *_ in v) for v in p), sum(all(m for _, m, _ in v) for v in p), sum(all(a for *_, a in v) for v in p), sum(len(set(v)) > 1 for v in p)]
    for path, head, body in ((a.out, ['set', 'player', 'group', 'test', 'runs', 'screen_fails', 'missed', 'false_alarms', 'cases', 'cases_fail', 'cases_missed', 'cases_false_alarm', 'cases_split'], [[*k, *v] for k, v in tab.items()]),
                             (a.runs, list(rows[0]), [list(r.values()) for r in rows])):
        if path:
            with open(path, 'w', newline='') as f:
                w = csv.writer(f); w.writerow(head); w.writerows(body)
    print(f'{len(rows)} runs -> {a.out}')


if __name__ == '__main__':
    main()
