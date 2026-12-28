"""Fill the tables of docs/companion-study.md from data/results.

Tables sit between '<!-- table:NAME -->' and '<!-- /table -->'. NAME is hls, dash, events (the rows where event and
picture part), events_all, class, coverage, oracle or rules.
usage: python3 code/analysis/companion_tables.py [out.md]   (run from the repository root; default: the document itself)
"""
import csv, os, re, sys
from collections import defaultdict

STUDY = 'docs/companion-study.md'
# (case, label, players); rows whose player has no run are left out
EVENT_ROWS = [('v-uri', 'On demand, one 8 s ad', 'hlsjs shaka media3'), ('l-uri', 'Live, one 8 s ad a minute', 'hlsjs hlsjs-noinplace shaka media3'),
              ('l-join', 'Live, joined 12 s into the minute, two 8 s ads', 'hlsjs hlsjs-noinplace shaka media3'),
              ('v-post', 'Post-roll, one 8 s ad', 'hlsjs shaka media3'), ('v-asset404', 'Ad address returns 404', 'hlsjs hlsjs-noinplace shaka media3'),
              ('v-seg404', 'Second segment of the ad fails', 'hlsjs shaka media3'), ('v-item404', 'First of two ads returns 404', 'hlsjs shaka media3'),
              ('v-limit', 'Limit of 12 s on a 32 s ad', 'hlsjs shaka media3'), ('v-seekinto', 'Seek into the replaced range', 'hlsjs shaka media3'),
              ('v-jump', 'Forced by X-RESTRICT=JUMP, one 8 s ad', 'media3'), ('d-sgai', 'DASH live, two 8 s ads a minute', 'shaka'), ('d-noad', 'DASH ad decision returns 404', 'shaka'),
              ('dv-maxdur', 'DASH, maxDuration 12 s on a 32 s ad', 'shaka'), ('dv-return', 'DASH, returnOffset 4 s, one 8 s ad', 'shaka'), ('l-pre', 'Live, CUE=PRE each minute, one 8 s ad', 'hlsjs hlsjs-noinplace shaka media3')]
MAIN = {'v-uri': 'hlsjs', 'l-uri': 'hlsjs hlsjs-noinplace shaka media3', 'l-join': 'hlsjs', 'v-post': 'hlsjs', 'v-asset404': 'hlsjs-noinplace shaka media3', 'v-seekinto': 'shaka media3',
        'd-noad': 'shaka', 'dv-maxdur': 'shaka', 'dv-return': 'shaka', 'l-pre': 'hlsjs media3'}      # the rows of the table in the text
EVENT_NAMES = {'hlsjs': 'hls.js', 'hlsjs-noinplace': 'hls.js, in place off', 'shaka': 'Shaka', 'media3': 'Media3'}
EVENT_FILES = ['media3-full', 'media3-live', 'cur4', 'cur4-noinplace', 'cur7-shaka540']      # a later file overrides
SHORT = [('HLS VOD (informative): ', 'VOD, informative: '), ('HLS VOD: ', 'VOD: '), ('HLS live: ', 'Live: '), ('HLS: ', ''),
         ('DASH live: ', 'Live: '), ('DASH static: ', 'Static: '), ('External live HLS (Eyevinn sgai-ad-proxy): ', 'Eyevinn live source: ')]


def matrix(name):
    out = []
    for line in open(f'data/results/headline-{name}/matrix.md').read().splitlines():
        line = re.sub(r'(pass|yes) \(3/3\)|(fail|no) \(0/3\)', lambda m: m[1] or m[2], line)
        for a, b in SHORT:
            line = line.replace('| ' + a, '| ' + b, 1)
        out.append(line.replace('dash.js PR #4868 pr4868-5.1.0', 'dash.js PR #4868').replace('hls.js, append in place off, 1.7.5', 'hls.js 1.7.5, in place off'))
    return '\n'.join(out)


def events(main):
    d = {}
    for f in EVENT_FILES:
        path, new = f'data/results/{f}/events_vs_frames.csv', defaultdict(list)
        if os.path.exists(path):
            for r in csv.DictReader(open(path)):
                new[r['case'], r['player']].append(r)
        d.update(new)

    def span(rs, k):
        v = sorted({float(r[k]) for r in rs if r[k] != ''})
        if not v:
            return '-'
        f = (lambda x: f'{x:.1f}') if 'seconds' in k else (lambda x: f'{x:.0f}')
        return f(v[0]) if len(v) == 1 else f'{f(v[0])} to {f(v[-1])}'
    keys = ['ad_starts', 'ad_impressions', 'ad_playing', 'ad_completes', 'ad_errors', 'full', 'ad_seconds', 'still_seconds']
    out = ['| Case | Player | Start | Impr. | Play | End | Err. | Full | Ad (s) | Still (s) |', '|' + '---|' * 10]
    for case, label, players in EVENT_ROWS:
        for p in (MAIN.get(case, '') if main else players).split():
            if d.get((case, p)):
                out.append(f'| {label} | {EVENT_NAMES[p]} | ' + ' | '.join(span(d[case, p], k) for k in keys) + ' |')
    return '\n'.join(out)


ORDER = ['shall', 'SHOULD', 'defined', 'expected', 'implied']


def by_class():
    out, split = [], []
    for name, spec, cols in (('hls', 'HLS', ['hlsjs', 'hlsjs-noinplace', 'shaka', 'media3']), ('dash', 'DASH', ['shaka'])):
        rows = [r for r in csv.DictReader(open(f'data/results/headline-{name}/by_class.csv')) if r['version'] in ('1.7.5', '5.4.0', '1.11.1')]
        total = {}
        def cell(p, f, u):
            return f'{f} of {p + f + u}' + (f' ({u} n.o.)' if u else '')
        for k in dict.fromkeys(r['class'] for r in rows):
            v = {r['player']: (int(r['pass']), int(r['fail']) + int(r['mixed']), int(r['not_observed'])) for r in rows if r['class'] == k}
            for c in cols:
                total[c] = [a + b for a, b in zip(total.get(c, (0, 0, 0)), v[c])]
            out.append((spec, k, v, cols))
        out.append((spec, 'All rows with a verdict', {c: tuple(total[c]) for c in cols}, cols))
        st = [r for r in csv.DictReader(open(f'data/results/headline-{name}/by_strength.csv')) if r['version'] in ('1.7.5', '5.4.0', '1.11.1') and r['player'] in cols]
        split.append((spec, {c: ', '.join(f"{r['failing_rows']} {r['asked_for']}" for r in sorted(st, key=lambda r: ORDER.index(r['asked_for'])) if r['player'] == c) or 'none' for c in cols}))
    lines = ['| Spec. | Behavior | hls.js 1.7.5 | hls.js, in place off | Shaka 5.4.0 | Media3 1.11.1 |', '|---|---|---|---|---|---|']
    for spec, k, v, cols in out:
        lines.append(f'| {spec} | {k} | ' + ' | '.join(cell(*v[c]) if c in v else '-' for c in ('hlsjs', 'hlsjs-noinplace', 'shaka', 'media3')) + ' |')
        if k.startswith('All'):
            v = dict(split)[spec]
            lines.append(f'| {spec} | The failing rows by requirement | ' + ' | '.join(v.get(c, '-') for c in ('hlsjs', 'hlsjs-noinplace', 'shaka', 'media3')) + ' |')
    return '\n'.join(lines)


def coverage():
    rows = [r for r in csv.DictReader(open('data/results/coverage.csv')) if r['clause'] != 'none']
    lines = ['| Specification | Requirements listed | Tested | Tested in part | Not tested |', '|---|---|---|---|---|']
    for s, name in (('HLS draft-22', 'HLS draft, Appendix D and 4.4.5.1'), ('ISO/IEC 23009-1:2026', 'DASH sixth edition, 5.16 and related clauses')):
        n = [sum(r['specification'] == s and r['status'] == x for r in rows) for x in ('tested', 'partly', 'untested')]
        lines.append(f'| {name} | {sum(n)} | ' + ' | '.join(map(str, n)) + ' |')
    return '\n'.join(lines)


def rules():
    d = {(r['set'], r['player'], r['rule']): r for r in csv.DictReader(open('data/results/counting_rules.csv'))}
    cols = [('plan', 'hlsjs'), ('plan', 'hlsjs-noinplace'), ('plan', 'shaka'), ('plan', 'media3'), ('proxy-late', 'hlsjs'), ('proxy-late', 'shaka')]
    lines = ['| Count, and rule | hls.js | hls.js, in place off | Shaka | Media3 | Proxy, hls.js | Proxy, Shaka |', '|---|---|---|---|---|---|---|']
    for rule, label in (('start', None), ('start', 'Start event'), ('start+position', 'Start event and position advances'), ('complete', None), ('complete', 'Completion event'),
                        ('+length', 'Completion at the ad\'s length'), ('+no error', 'Completion without asset error'), ('+both', 'Completion with both conditions')):
        v = [d[(*c, rule)] for c in cols]
        if label is None:
            lines.append(f"| *{'Ads that appeared' if rule == 'start' else 'Ads shown in full'}* | " + ' | '.join(f"*{r['true_count']}*" for r in v) + ' |')
        else:
            lines.append(f'| {label} | ' + ' | '.join(f"{r['over']} / {r['under']}" for r in v) + ' |')
    return '\n'.join(lines)


def oracle():
    """Counts pairs of case and configuration whose three runs agree."""
    rows = list(csv.DictReader(open('data/results/event_oracle.csv')))
    lines = ['| What the test reads | Pairs judged | Fail on screen | Missed | hls.js | Shaka | Media3 | False alarms |', '|---|---|---|---|---|---|---|---|']
    for test, label in (('requests', 'Segment requests at the server'), ('events', 'Start and completion events'), ('+requests', 'Events and requests'), ('+error free', 'Events, no error between start and end'),
                        ('+errors', 'Events, no error in the whole recording'), ('+length', 'Events, completion on time'), ('+plan', 'Events, on time and as many as due'), ('+both', 'The same, no error in the whole recording')):
        q = [r for r in rows if r['test'] == test]
        n = lambda k, p='': sum(int(r[k]) for r in q if r['player'].startswith(p))
        lines.append(f"| {label} | {n('cases')} | {n('cases_fail')} | {n('cases_missed')} | " + ' | '.join(f"{n('cases_missed', p)} of {n('cases_fail', p)}" for p in ('hlsjs', 'shaka', 'media3')) + f" | {n('cases_false_alarm')} |")
    return '\n'.join(lines)


BODY = {'hls': matrix('hls'), 'dash': matrix('dash'), 'events': events(True), 'events_all': events(False), 'class': by_class(), 'coverage': coverage(), 'oracle': oracle(), 'rules': rules()}
text = open(STUDY).read()
for name in BODY:
    text, n = re.subn(rf'(<!-- table:{name} -->\n).*?(\n<!-- /table -->)', lambda m: m[1] + BODY[name] + m[2], text, flags=re.S)
    assert n == 1, name
open(sys.argv[1] if len(sys.argv) > 1 else STUDY, 'w').write(text)
