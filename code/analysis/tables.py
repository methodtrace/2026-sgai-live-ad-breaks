"""Turn matrix.csv files into the companion study's conformance table (Markdown) and a long CSV.

Rows are behaviors (check x case), columns are players. A cell is the verdict over repetitions
(pass, fail, mixed) with passes/n; '-' where the check does not apply to that player.

usage: python3 tables.py --out DIR RESULTDIR [RESULTDIR ...]
       python3 tables.py --out DIR --cols hlsjs:1.7.5,shaka:5.3.9,~shaka:5.2.12,... RESULTDIR [...]
With --cols, columns are (player, version) pairs in the given order, matched on the version string with any
leading 'v' dropped, and a later result directory overrides an earlier one for the same cell. A column marked
'~' is an earlier version: its cell shows '=' where the verdict equals that player's first (headline) column.
"""
import argparse, csv, os
from collections import OrderedDict

ALL_PLAYERS = ['hlsjs', 'hlsjs-noinplace', 'shaka', 'dashjs', 'dashjs-pr4868', 'videojs', 'vj10-hlsjs', 'vj10-spf', 'vj10-dash', 'media3', 'native']
NAMES = {'hlsjs': 'hls.js', 'hlsjs-noinplace': 'hls.js, append in place off,', 'shaka': 'Shaka', 'dashjs': 'dash.js', 'dashjs-pr4868': 'dash.js PR #4868', 'videojs': 'Video.js',
         'media3': 'Media3', 'native': 'Safari',
         'vj10-hlsjs': 'Video.js 10 hlsjs-video', 'vj10-spf': 'Video.js 10 hls-video', 'vj10-dash': 'Video.js 10 dash-video'}
# presentation order and plain-language row labels
ROWS = OrderedDict([
    (('plays', 'v-uri'), 'HLS VOD: X-ASSET-URI plays'),
    (('resume_position', 'v-uri'), 'HLS VOD: X-RESUME-OFFSET=0 resumes at START-DATE'),
    (('plays', 'v-list'), 'HLS VOD: X-ASSET-LIST plays'),
    (('list_order', 'v-list'), 'HLS VOD: asset-list items in array order'),
    (('load_after_buffer', 'v-list'), 'HLS VOD: asset list loaded after primary buffered to START-DATE'),
    (('load_after_buffer', 'v-uri'), 'HLS VOD: asset loaded after primary buffered to START-DATE'),
    (('plays', 'v-resume-omit'), 'HLS VOD: X-RESUME-OFFSET absent, interstitial plays'),
    (('resume_position', 'v-resume-omit'), 'HLS VOD: X-RESUME-OFFSET absent, resumes at START-DATE + duration'),
    (('resume_position', 'v-resume-pos'), 'HLS VOD: X-RESUME-OFFSET=10 resumes at START-DATE + 10 s'),
    (('playout_limit', 'v-limit'), 'HLS VOD: X-PLAYOUT-LIMIT ends the interstitial'),
    (('resume_position', 'v-limit'), 'HLS VOD: X-PLAYOUT-LIMIT below duration sets the resumption point'),
    (('entry_at_start', 'v-mid'), 'HLS VOD: START-DATE off a segment boundary is honored'),
    (('snap', 'v-snap'), 'HLS VOD: X-SNAP=OUT,IN transitions at the nearest segment boundary'),
    (('tag_order', 'v-two'), 'HLS VOD: same-time interstitials in tag order'),
    (('cue_pre', 'v-pre'), 'HLS VOD: CUE=PRE before primary'),
    (('cue_post', 'v-post'), 'HLS VOD: CUE=POST after primary ends'),
    (('cue_once', 'v-once'), 'HLS VOD: CUE=ONCE not replayed after seeking back'),
    (('error_cancel', 'v-asset404'), 'HLS VOD: asset 404 cancels, resume offset 0'),
    (('error_cancel', 'v-list404'), 'HLS VOD: asset-list 404 cancels, resume offset 0'),
    (('item_skip', 'v-item404'), 'HLS VOD: failing asset-list item skipped'),
    (('empty_list', 'v-empty'), 'HLS VOD: empty asset list, primary continues'),
    (('primary_id_interstitial', 'v-uri'), 'HLS: _HLS_primary_id on interstitial requests'),
    (('primary_id_primary', 'v-uri'), 'HLS: _HLS_primary_id (or session header) on primary requests'),
    (('plays', 'l-uri'), 'HLS live: X-ASSET-URI plays'),
    (('plays', 'l-list'), 'HLS live: X-ASSET-LIST plays'),
    (('no_blank', 'l-list'), 'HLS live: picture never still or blank over 2 s'),
    (('live_resume', 'l-list'), 'HLS live: resumes at START-DATE + duration'),
    (('preload_window', 'l-preload'), 'HLS live: Preload date range honored'),
    (('join_plays_ad', 'l-join'), 'HLS live: joining mid-break presents the interstitial'),
    (('join_returns', 'l-join'), 'HLS live: after joining mid-break, the primary returns'),
    (('join_start_offset', 'l-join'), 'HLS live: _HLS_start_offset on mid-break join'),
    (('plays', 'v-hd'), 'HLS VOD: 1280x720 asset in a 640x360 primary plays'),
    (('resume_position', 'v-hd'), 'HLS VOD: 1280x720 asset, primary resumes at START-DATE'),
    (('plays', 'v-ad-noaudio'), 'HLS VOD: video-only asset in a primary with audio plays'),
    (('resume_position', 'v-ad-noaudio'), 'HLS VOD: video-only asset, primary resumes at START-DATE'),
    (('asset_failure_recovers', 'v-seg404'), 'HLS VOD (informative): asset segment 404 mid-interstitial, primary returns'),
    (('no_blank', 'v-seg404'), 'HLS VOD (informative): asset segment 404, picture never still or blank over 2 s'),
    (('replay_after_seek_back', 'v-replay'), 'HLS VOD: without CUE=ONCE, plays again after seeking back'),
    (('seek_over_plays', 'v-seekover'), 'HLS VOD (informative): seeking across an unrestricted interstitial plays it'),
    (('restrict_jump', 'v-jump'), 'HLS VOD: X-RESTRICT=JUMP, seeking across plays the interstitial first'),
    (('restrict_jump_target', 'v-jump'), 'HLS VOD (informative): X-RESTRICT=JUMP, after the interstitial the seek lands at its target'),
    (('restrict_jump_again', 'v-jump-again'), 'HLS VOD: X-RESTRICT=JUMP, also after it was played once'),
    (('seek_into_range', 'v-seekinto'), 'HLS VOD: seeking into the replaced range starts the interstitial from its start'),
    (('resume_position', 'v-seekinto'), 'HLS VOD: after seeking into the range, resumes at START-DATE + 10 s'),
    (('pod_pre_mid', 'v-pod'), 'HLS VOD: PRE plus two-ad mid-roll in one session'),
    (('pod_post', 'v-pod'), 'HLS VOD: POST after PRE and mid-roll in one session'),
    (('live_pre_first', 'l-pre'), 'HLS live: CUE=PRE plays before the primary on join'),
    (('live_pre_once', 'l-pre'), 'HLS live: later CUE=PRE tags are not played mid-session'),
    (('no_blank', 'l-pre'), 'HLS live: CUE=PRE stream, picture never still or blank over 2 s'),
    (('ignore', 'v-uri'), 'HLS: player without interstitial support plays primary through'),
    (('plays', 'd-sgai'), 'DASH live: Alternative MPD replace plays the pod'),
    (('dash_resolve_window', 'd-sgai'), 'DASH live: no resolution before earliestResolutionTimeOffset (60 s)'),
    (('dash_resolve_window', 'd-resolve'), 'DASH live: no resolution before earliestResolutionTimeOffset (10 s)'),
    (('dash_imported_window', 'd-sgai'), 'DASH live: imported ad MPDs not resolved before their Period starts'),
    (('dash_impressions', 'd-sgai'), 'DASH live: impression callback for every ad'),
    (('dash_completes', 'd-sgai'), 'DASH live: complete callback for every ad played to its end'),
    (('dash_noad_continues', 'd-noad'), 'DASH live: failed resolution, main content continues'),
    (('dash_join_executes', 'd-join'), 'DASH live: joining during an active event presents the alternative'),
    (('dash_starts_at_zero', 'd-join'), 'DASH live: joining during an active event, the ad starts at its beginning'),
    (('ignore', 'd-sgai'), 'DASH: player without SGAI support plays main content through'),
    (('plays', 'dv-uri'), 'DASH static: Alternative MPD replace event with @uri (the standard\'s name) plays'),
    (('plays', 'dv-url'), 'DASH static: Alternative MPD replace event with @url (draft-only name) plays'),
    (('resume_position', 'dv-uri'), 'DASH static: replace, resumes at PRT + APDA (28 s)'),
    (('plays', 'dv-insert'), 'DASH static: insert event plays'),
    (('resume_position', 'dv-insert'), 'DASH static: insert, main resumes at PRTA (20 s)'),
    (('dash_max_duration', 'dv-maxdur'), 'DASH static: maxDuration 12 s ends a 32 s alternative presentation'),
    (('resume_position', 'dv-maxdur'), 'DASH static: maxDuration 12 s, resumes at 32 s'),
    (('plays', 'dv-return'), 'DASH static: returnOffset 4 s, the 8 s alternative presentation plays in full'),
    (('resume_position', 'dv-return'), 'DASH static: returnOffset 4 s, resumes at PRT + 4 s'),
    (('dash_max_duration_zero', 'dv-zero'), 'DASH static: maxDuration 0, event not executed'),
    (('dash_execute_once', 'dv-once'), 'DASH static: executeOnce, not executed again after seeking back'),
    (('dash_replay', 'dv-replay'), 'DASH static: without executeOnce, executed again after seeking back'),
    (('dash_nojump', 'dv-nojump'), 'DASH static: noJump, seeking across executes the event first'),
    (('resume_position', 'dv-nojump'), 'DASH static: noJump, after the forced execution main resumes at PRT + APDA (28 s)'),
    (('dash_seekover_skips', 'dv-seekover'), 'DASH static: seeking past the active interval without noJump does not execute the event'),
    (('dash_late_clip', 'dv-late'), 'DASH static: executed late at 23 s, clip ends the ad at PRT + maxDuration'),
    (('dash_starts_at_zero', 'dv-late'), 'DASH static: executed late at 23 s, the ad starts at its beginning'),
    (('resume_position', 'dv-late'), 'DASH static: executed late, resumes at 25 s (Table 57; Table 62 gives 28 s)'),
    (('plays', 'ext-live'), 'External live HLS (Eyevinn sgai-ad-proxy): interstitial plays'),
    (('ext_full_ad', 'ext-live'), 'External live HLS (Eyevinn sgai-ad-proxy): each 10 s interstitial shown for 10 s'),
    (('no_blank', 'ext-live'), 'External live HLS (Eyevinn sgai-ad-proxy): picture never still or blank over 2 s'),
    (('anchor_plays', 'apple'), 'Anchor: Apple public interstitial sample plays'),
    (('anchor_requests', 'apple-local'), 'Anchor: Apple sample via local mirror, pre-roll asset and mid-roll list requested'),
])


# How strongly the specification asks for each behavior, with the clause; the second column of the versioned tables.
# HLS: the draft's own requirement word in Appendix D or 4.4.5.1. DASH: "shall", or "defined" where the text or a table
# says what happens without a requirement word. "implied" follows from another sentence. None: no clause asks for it (or
# two clauses disagree), so the row is informative and its cells read yes or no instead of pass or fail.
DEF57, DEF63 = 'defined (Table 57)', 'defined (Table 63)'
STRENGTH = {
    'plays': 'SHOULD (D.2)', ('plays', 'v-post'): 'defined (4.4.5.1)', 'resume_position': 'defined (D.2)', 'list_order': 'SHOULD (D.2)',
    'load_after_buffer': 'SHOULD (D.1)', 'playout_limit': 'SHOULD (D.2)', 'entry_at_start': 'SHOULD (D.2)', 'snap': 'SHOULD (D.2)',
    'tag_order': 'SHOULD (D.2)', 'cue_pre': 'defined (4.4.5.1)', 'cue_post': 'defined (4.4.5.1)', 'cue_once': 'SHOULD NOT (4.4.5.1)',
    'error_cancel': 'SHOULD (D.5)', 'item_skip': 'SHOULD (D.5)', 'empty_list': 'SHOULD (D.5)', 'primary_id_interstitial': 'SHOULD (D.4)',
    'primary_id_primary': 'SHOULD (D.4)', 'no_blank': None, 'live_resume': 'defined (D.2)', 'preload_window': 'SHOULD (D.2), MAY ignore (F)',
    'join_plays_ad': None, 'join_returns': 'defined (D.2)', 'join_start_offset': 'SHOULD (D.4)', 'asset_failure_recovers': None,
    'replay_after_seek_back': None, 'seek_over_plays': None, 'restrict_jump': 'MUST NOT, at the UI (D.2)', 'restrict_jump_target': None,
    'restrict_jump_again': 'MUST NOT, at the UI (D.2)', 'seek_into_range': 'SHOULD (D.5)', 'pod_pre_mid': 'defined (4.4.5.1)',
    'pod_post': 'defined (4.4.5.1)', 'live_pre_first': 'defined (4.4.5.1)', 'live_pre_once': 'implied (4.4.5.1)', 'ext_full_ad': 'implied (D.2)',
    'anchor_plays': None, 'anchor_requests': None,
    ('plays', 'd-sgai'): 'defined (5.16.2.2)', ('plays', 'dv-uri'): 'defined (5.16.2.2)', ('plays', 'dv-url'): None, ('plays', 'dv-insert'): 'defined (5.16.2.2)', ('plays', 'dv-return'): DEF57,
    'dash_resolve_window': 'defined (5.16.2.2.1)', 'dash_imported_window': 'defined (5.3.2.6.1)', 'dash_impressions': 'expected (5.10.4.5)', 'dash_completes': 'expected (5.10.4.5)',
    'dash_noad_continues': 'defined (5.16.2.2)', ('resume_position', 'dv-uri'): DEF57, ('resume_position', 'dv-insert'): DEF57,
    ('resume_position', 'dv-maxdur'): DEF57, ('resume_position', 'dv-return'): DEF57, ('resume_position', 'dv-nojump'): 'implied (Table 57)', 'dash_starts_at_zero': 'defined (5.16.2.2.6)',
    ('resume_position', 'dv-late'): None, 'dash_max_duration': 'shall (Table 63)', 'dash_max_duration_zero': DEF63, 'dash_execute_once': DEF63,
    'dash_replay': DEF63, 'dash_nojump': DEF63, 'dash_seekover_skips': 'defined (5.16.2.2)', 'dash_late_clip': 'shall (Table 62)',
    'dash_join_executes': 'defined (Table 61)'}
# the draft puts X-RESTRICT on the player's user interface; the scripted seeks here test the library, so no verdict is given
AT_UI = {'restrict_jump', 'restrict_jump_again'}
strength = lambda ck, case: STRENGTH.get((ck, case), STRENGTH.get(ck))


# groups for the by-class count: (check, case) or check -> class
CLASS = {
    **dict.fromkeys(['plays', 'list_order', 'load_after_buffer', 'entry_at_start', 'snap', 'tag_order', 'cue_pre', 'cue_post', 'pod_pre_mid', 'pod_post',
                     'playout_limit'], 'On-demand playback'),
    **dict.fromkeys([('resume_position', c) for c in ('v-uri', 'v-resume-omit', 'v-resume-pos', 'v-limit', 'v-hd', 'v-ad-noaudio')], 'Return to the primary'),
    **dict.fromkeys([('plays', 'l-uri'), ('plays', 'l-list'), ('plays', 'ext-live'), 'live_resume', 'join_returns', 'ext_full_ad', 'live_pre_first', 'live_pre_once'], 'Live breaks'),
    **dict.fromkeys(['cue_once', 'replay_after_seek_back', 'restrict_jump_target', 'seek_into_range', ('resume_position', 'v-seekinto')], 'Seeks and state'),
    **dict.fromkeys(['error_cancel', 'item_skip', 'empty_list'], 'Failed or empty ads'),
    **dict.fromkeys(['primary_id_interstitial', 'primary_id_primary', 'join_start_offset', 'preload_window'], 'Session identifiers, preload'),
    **dict.fromkeys([('plays', c) for c in ('d-sgai', 'dv-uri', 'dv-insert')] + ['dash_noad_continues'], 'Execution'),
    **dict.fromkeys([('resume_position', c) for c in ('dv-uri', 'dv-insert', 'dv-maxdur', 'dv-return')] + [('plays', 'dv-return'), 'dash_max_duration', 'dash_max_duration_zero'], 'Ad length, return point'),
    **dict.fromkeys(['dash_execute_once', 'dash_replay', 'dash_nojump', 'dash_seekover_skips', ('resume_position', 'dv-nojump')], 'Seeks and state'),
    **dict.fromkeys(['dash_join_executes', 'dash_starts_at_zero', 'dash_late_clip'], 'Late entry'),
    **dict.fromkeys(['dash_resolve_window', 'dash_imported_window', 'dash_impressions', 'dash_completes'], 'Resolution, callbacks')}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('dirs', nargs='+')
    ap.add_argument('--rows', choices=['hls', 'dash'], help='with --cols: only the HLS or the DASH behaviors, without the fallback rows')
    ap.add_argument('--skip', default='', help='with --cols: player:version:case,... cells left out (e.g. runs that could not reach a host)')
    ap.add_argument('--cols', help='player:version,... (versioned columns; ~ marks an earlier version)')
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    if a.cols:
        return versioned(a)
    cells, versions = {}, {}
    for d in a.dirs:
        for r in csv.DictReader(open(os.path.join(d, 'matrix.csv'))):
            cells[(r['check'], r['case'], r['player'])] = r
            versions[r['player']] = r['version']
    PLAYERS = [p for p in ALL_PLAYERS if p in versions]
    versions = {p: ('' if v == 'native' else v) for p, v in versions.items()}     # Safari's version is in the run's env
    lines = ['| Behavior | ' + ' | '.join(f"{NAMES[p]} {versions.get(p, '')}" for p in PLAYERS) + ' |',
             '|---|' + '---|' * len(PLAYERS)]
    long = []
    for (ck, case), lab in ROWS.items():
        row = []
        for p in PLAYERS:
            c = cells.get((ck, case, p))
            if not c:
                row.append('-')
                continue
            row.append(f"{c['verdict']} ({c['passes']}/{c['n']})")
            long.append({'behavior': lab, 'check': ck, 'case': case, 'player': NAMES[p], 'version': c['version'],
                         'verdict': c['verdict'], 'passes': c['passes'], 'n': c['n']})
        if any(c != '-' for c in row):      # rows with no measured cell are left out
            lines.append(f'| {lab} | ' + ' | '.join(row) + ' |')
    open(os.path.join(a.out, 'matrix.md'), 'w').write('\n'.join(lines) + '\n')
    with open(os.path.join(a.out, 'matrix_long.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, list(long[0])); w.writeheader(); w.writerows(long)
    print(f'{len(ROWS)} rows, {len(long)} cells')


def versioned(a):
    norm = lambda v: v[1:] if v.startswith('v') else v
    cells = {}
    for d in a.dirs:
        for r in csv.DictReader(open(os.path.join(d, 'matrix.csv'))):
            cells[(r['check'], r['case'], r['player'], norm(r['version']))] = r
    skip = {tuple(x.split(':')) for x in a.skip.split(',') if x}
    cells = {k: r for k, r in cells.items() if (k[2], k[3], k[1]) not in skip}
    cols = []
    for spec in a.cols.split(','):
        older = spec.startswith('~'); p, v = spec.lstrip('~').split(':', 1)
        cols.append((p, v, older))
    head = {}
    for p, v, older in cols:
        head.setdefault(p, (p, v))
    head['hlsjs-noinplace'] = head.get('hlsjs')      # a second configuration of the headline version, compared with it
    label = lambda p, v: f"{NAMES[p]} {'' if p == 'native' and v == 'native' else v}".strip()
    lines = ['| Behavior | Asked for | ' + ' | '.join(label(p, v) for p, v, _ in cols) + ' |', '|---|---|' + '---|' * len(cols)]
    long = []
    for (ck, case), lab in ROWS.items():
        if a.rows and (ck == 'ignore' or lab.startswith('DASH') != (a.rows == 'dash')):
            continue
        row = []
        for p, v, older in cols:
            c = cells.get((ck, case, p, v))
            if not c:
                row.append('-'); continue
            h = cells.get((ck, case) + head[p])
            if older and h and h['verdict'] == c['verdict']:
                row.append('=')
            else:
                word = c['verdict'] if strength(ck, case) and ck not in AT_UI else {'pass': 'yes', 'fail': 'no'}.get(c['verdict'], 'mixed')
                row.append(f"{word} ({c['passes']}/{c['n']})")
            long.append({'behavior': lab, 'check': ck, 'case': case, 'player': NAMES[p], 'version': v,
                         'verdict': c['verdict'], 'passes': c['passes'], 'n': c['n']})
        if any(x not in ('-', '=') for x in row):
            lines.append(f"| {lab.replace(' (informative)', '')} | {strength(ck, case) or 'no clause'} | " + ' | '.join(row) + ' |')
    by_class(a, cells, cols)
    open(os.path.join(a.out, 'matrix.md'), 'w').write('\n'.join(lines) + '\n')
    with open(os.path.join(a.out, 'matrix_long.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, list(long[0])); w.writeheader(); w.writerows(long)
    print(f'{len(lines) - 2} rows, {len(long)} cells')


def by_class(a, cells, cols):
    """Counts of the rows that carry a verdict (those with a clause that binds the library), by class and column, and
    of the failing ones by how strongly the clause speaks."""
    count, rows, strong = {}, {}, {}
    for (ck, case), lab in ROWS.items():
        if ck == 'ignore' or lab.startswith('DASH') != (a.rows == 'dash') or not strength(ck, case) or ck in AT_UI:
            continue
        k = CLASS.get((ck, case)) or CLASS[ck]
        rows[k] = rows.get(k, 0) + 1
        for p, v, _ in cols:
            c = cells.get((ck, case, p, v))
            if c and c['verdict'] != 'pass':
                w = (strength(ck, case).split()[0].rstrip(','), p, v); strong[w] = strong.get(w, 0) + 1
            count[k, p, v, c['verdict'] if c else '-'] = count.get((k, p, v, c['verdict'] if c else '-'), 0) + 1
    with open(os.path.join(a.out, 'by_class.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['class', 'rows', 'player', 'version', 'pass', 'fail', 'mixed', 'not_observed'])
        for k, n in rows.items():
            for p, v, _ in cols:
                w.writerow([k, n, p, v, *(count.get((k, p, v, x), 0) for x in ('pass', 'fail', 'mixed', '-'))])
    with open(os.path.join(a.out, 'by_strength.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['asked_for', 'player', 'version', 'failing_rows'])
        w.writerows([*k, n] for k, n in strong.items())


if __name__ == '__main__':
    main()
