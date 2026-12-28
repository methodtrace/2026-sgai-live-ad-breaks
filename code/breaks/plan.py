"""Pairwise plan over ordinary live-break properties: every pair of values of any two properties occurs in some stream.
usage: plan.py ordinary|changes|faults|more|media3|avplayer <out.json> <reps> [<plan seed>]
ordinary: the pairwise streams in four arms (HLS and DASH, guided and stitched).  A stitcher puts a segment boundary at the break, so the
stitched arm has no phase, ad list, resume offset or snapping.  DASH streams announce the break 4 s ahead where HLS uses 0: a manifest
stays valid for minimumUpdatePeriod (2 s).  changes: breaks altered after they were announced (EXPECTED.md).
faults: a late, failed or empty ad decision, and a network that is gone for a while during the break (EXPECTED.md)."""
import itertools, json, os, random, sys
F = {'seg': [2, 4, 6], 'phase': [0, 0.3, 0.7], 'lead': [0, 10, 40], 'win': [24, 36, 60], 'form': ['uri', 'list1', 'list2'], 'res': ['absent', 'equal'], 'snap': ['none', 'both']}


def pairs(row):
    return {(a, row[a], b, row[b]) for a, b in itertools.combinations(F, 2)}


def cover(seed):
    rnd = random.Random(seed); rows = [dict(zip(F, r)) for r in itertools.product(*F.values())]
    need = set().union(*map(pairs, rows)); out = []
    while need:
        rnd.shuffle(rows); best = max(rows, key=lambda r: len(pairs(r) & need)); out.append(best); need -= pairs(best)
    return out


def predicted_lost(r):
    """The simple prediction stored as predicted_lost in the run records and results: hls.js with default settings loses the ad when the tag comes before its segment and both ends of the
    break count as aligned (phase 0 or in the second half; length divisible by seg).  The rule of the paper is live_break_rule()."""
    n = 16 if r['form'] == 'list2' else 8
    return r['lead'] > 0 and r['phase'] in (0, 0.7) and n % r['seg'] == 0


def live_break_rule(r):
    """The rule of Section 4.3 of the paper for hls.js 1.7.5 with default settings, fitted on the first plan and fixed before the second (seed 101).
    'pass', 'fail' or None (no prediction).  hls.js calls the start aligned when the stream asks for snapping or the break lies at the start or
    in the second half of a segment.  An ad it calls unaligned plays in a media source of its own and is shown whole.  An ad it calls aligned is
    appended to the program's buffer and is lost or cut, unless the decision is the same when the tag arrives and when the ad plays (snapping, tag
    ahead) and both ends really lie on boundaries.  No prediction where a return point off the boundary can be seen in time to undo the decision."""
    n = 16 if r['form'] == 'list2' else 8; snap = r['snap'] == 'both'; whole = n % r['seg'] == 0
    if not snap and r['phase'] == 0.3: return 'pass'
    if snap and r['lead'] and r['phase'] == 0: return 'pass' if whole else 'fail'
    if snap and not r['lead'] and r['phase'] == 0 and not whole: return None
    if not snap and r['lead'] and n == 8 and not (whole and r['phase'] == 0): return None
    return 'fail'


CHANGES = [('end', 'before', 'ad_l'), ('end', 'during', 'ad_l'), ('extend', 'during', 'ad_l'), ('zero', 'before', 'ad_a'), ('drop', 'before', 'ad_a'), ('swap', 'before', 'ad_a')]
PLAYERS = {('hls', 'guided'): ['hlsjs', 'hlsjs:sep', 'shaka'], ('dash', 'guided'): ['shaka'], ('hls', 'stitched'): ['hlsjs', 'shaka'], ('dash', 'stitched'): ['shaka', 'dashjs']}

# the second set of browser players, selected with PLAYER_SET=second: the open dash.js pull request 4868 (guided
# DASH only; it reads only the draft's @url, so its streams use attr=url) and the Video.js 10 elements (hls.js, its own HLS engine, dash.js)
SECOND = {('hls', 'guided'): ['vj10-hlsjs'], ('dash', 'guided'): ['dashpr'], ('hls', 'stitched'): ['vj10-spf', 'vj10-hlsjs'], ('dash', 'stitched'): ['vj10-dash']}
if os.environ.get('PLAYER_SET') == 'second': PLAYERS = SECOND
if os.environ.get('PLAYER_SET') == 'all': PLAYERS = {k: v + [p for p in SECOND[k] if p == 'dashpr'] for k, v in PLAYERS.items()}
if os.environ.get('PLAYER_SET') == 'avplayer': PLAYERS = {k: ['avplayer'] for k in PLAYERS if k[0] == 'hls'}
if os.environ.get('PLAYER_SET') == 'media3': PLAYERS = {k: ['media3'] for k in PLAYERS}


FAULTS = {'decision-5s': {'delay': 5}, 'decision-30s': {'delay': 30}, 'decision-error': {'fail': 'error'}, 'decision-empty': {'fail': 'empty'},
          'drop-start-8s': {'drop': 8, 'dropat': 2}, 'drop-mid-5s': {'drop': 5, 'dropat': 16}, 'drop-mid-15s': {'drop': 15, 'dropat': 16}}


def spec(d): return ','.join(f'{k}={v}' for k, v in d.items())


def ordinary(seed=None):
    rows = min((cover(s) for s in range(30)), key=len) if seed is None else cover(seed)
    for i, r in enumerate(rows, 1):
        ad = {'form': r['form']}; dl = r['lead'] or 4
        yield f'o{i:02d}', 'hls', 'guided', r, predicted_lost(r)
        yield f'o{i:02d}', 'dash', 'guided', {'seg': r['seg'], 'phase': r['phase'], 'lead': dl, 'win': r['win'], **ad, 'maxdur': r['res']}, None
        yield f'o{i:02d}', 'hls', 'stitched', {'seg': r['seg'], 'win': r['win'], **ad}, None
        yield f'o{i:02d}', 'dash', 'stitched', {'seg': r['seg'], 'lead': dl, 'win': r['win'], **ad}, None


def changes():
    for chg, when, ad in CHANGES:
        for proto, mech in PLAYERS:
            yield f'{chg}-{when}', proto, mech, {'chg': chg, 'when': when, 'ad': ad, 'win': 60, 'cutform': 'full', 'cutlead': 4, **({'ann': 'open'} if mech == 'stitched' and proto == 'dash' else {})}, None
            if proto == 'hls' and mech == 'guided' and chg in ('end', 'zero'):
                yield f'{chg}-{when}-bare', proto, mech, {'chg': chg, 'when': when, 'ad': ad, 'win': 60, 'cutform': 'bare', 'cutlead': 4}, None


def faults():
    for name, f in FAULTS.items():
        for proto, mech in PLAYERS:
            if 'empty' in name and proto == 'dash': continue          # an MPD has no counterpart to a list without ads
            yield name, proto, mech, {**f, 'form': 'list1', 'lead': 10, 'win': 60, 'ad': 'ad_a' if 'decision' in name else 'ad_l'}, None


def more():
    """Additional browser runs (EXPECTED.md): (name, protocol, arm, settings, players).  late: a change told 4 s before the edge reaches the break.
    at6: the changes on 6 s segments with the break 1.8 s inside one.  hang: requests get no answer while the network is gone.  sep: the second
    plan (seed 101) for hls.js with in place off."""
    hls, dash = ['hlsjs', 'hlsjs:sep', 'shaka'], ['shaka', 'dashpr']
    for chg, when, ad in CHANGES:
        base = {'chg': chg, 'when': when, 'ad': ad, 'win': 60, 'cutform': 'full', 'cutlead': 4}
        for proto, ps in (('hls', hls), ('dash', dash)):
            if chg == 'drop' and proto == 'dash': continue          # an MPD update may not remove an event (5.10.2.4)
            yield f'at6-{chg}-{when}', proto, 'guided', {**base, 'seg': 6, 'phase': 0.3}, ps
            if when == 'before': yield f'{chg}-late', proto, 'guided', {**base, 'when': 'late'}, ps
    for s in (5, 15):
        d = {'drop': s, 'dropat': 16, 'dropform': 'hang', 'form': 'list1', 'lead': 10, 'win': 60, 'ad': 'ad_l'}
        yield f'hang-mid-{s}s', 'hls', 'guided', d, ['hlsjs:sep', 'shaka']
        yield f'hang-mid-{s}s', 'hls', 'stitched', d, ['hlsjs', 'shaka']
        yield f'hang-mid-{s}s', 'dash', 'guided', d, dash
        yield f'hang-mid-{s}s', 'dash', 'stitched', d, ['shaka', 'dashjs']
    for i, r in enumerate(cover(101), 1): yield f'n{i:02d}', 'hls', 'guided', r, ['hlsjs:sep']


def phones(player):
    """The runs of more() for Media3 and AVPlayer.  Media3 also plays every stitched DASH stream against a server that refuses a segment before
    its availability time (avail=strict), and the refused network losses in an app that prepares the player again after an error (media3:again)."""
    if player == 'media3':
        for tag, rows in (('ordinary', ordinary()), ('changes', changes()), ('faults', faults())):
            for name, proto, mech, d, _ in rows:
                if (proto, mech) == ('dash', 'stitched'): yield f'strict-{name}', proto, mech, {**d, 'avail': 'strict'}, [player]
        for name, proto, mech, d, _ in faults():
            if name.startswith('drop') and (proto, mech) == ('hls', 'stitched'): yield f'again-{name}', proto, mech, d, ['media3:again']
    for name, proto, mech, d, _ in more():
        if proto == 'hls' and name[0] != 'n': yield name, proto, mech, d, [player]


if __name__ == '__main__':
    kind, out, reps = sys.argv[1], sys.argv[2], int(sys.argv[3])
    if kind in ('media3', 'avplayer'):          # all repetitions of a stream in a row, so that a run cut short leaves whole cells
        rows = {(proto, spec({**d, 'mech': mech}), ps[0]): (n, mech) for n, proto, mech, d, ps in reversed(list(phones(kind)))}
        jobs = [{'id': f'{n}-{proto}-{mech}-{p}-r{rep}', 'player': p, 'proto': proto, 'spec': sp, 'secs': 125 if 'drop' in sp or 'delay' in sp or 'fail' in sp else 100}
                for (proto, sp, p), (n, mech) in reversed(rows.items()) for rep in range(1, reps + 1)]
        json.dump(jobs, open(out, 'w'), indent=0); print(len(jobs), 'runs'); sys.exit()
    if kind == 'more':
        jobs = [{'id': f'{n}-{proto}-{mech}-{p}-r{rep}', 'player': p, 'proto': proto, 'spec': spec({**d, 'mech': mech}) + (',attr=url' if p == 'dashpr' else ''),
                 'secs': 125 if 'hang' in n else 100} for rep in range(1, reps + 1) for n, proto, mech, d, ps in more() for p in ps]
        json.dump(jobs, open(out, 'w'), indent=0); print(len(jobs), 'runs'); sys.exit()
    cases = list(changes() if kind == 'changes' else faults() if kind == 'faults' else ordinary(int(sys.argv[4]) if len(sys.argv) > 4 else None)); jobs, seen = [], {}
    for rep in range(1, reps + 1):
        for name, proto, mech, d, lost in cases:
            sp = spec({**d, 'mech': mech}); first = seen.setdefault((proto, sp), name)
            if first != name: continue          # two rows of the plan can give the same stitched stream
            for p in PLAYERS[proto, mech]:
                if p.startswith('vj10') and rep > 1: continue          # a wrapper check, one run per stream
                jobs.append({'id': f'{name}-{proto}-{mech}-{p}-r{rep}', 'player': p, 'proto': proto, 'spec': sp + (',attr=url' if p == 'dashpr' else ''), 'secs': 125 if kind == 'faults' else 100 if kind == 'changes' or p == 'hlsjs' else 85, 'predicted_lost': lost if p == 'hlsjs' else None})
    json.dump(jobs, open(out, 'w'), indent=0); print(len(cases), 'streams listed,', len(seen), 'distinct,', len(jobs), 'runs')
