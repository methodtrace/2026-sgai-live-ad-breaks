"""Evaluate matrix runs against the conformance checks.

Reads every <sid>.json.gz in the run directories, derives per-run observations (break intervals, resume
position, stalls, request timing and parameters) and applies the checks of CHECKS. Writes:
  <out>/observations.csv   one row per run
  <out>/checks.csv         one row per (run, check): pass | fail | na, with the measured value
  <out>/matrix.csv         one row per (check, case, player): verdict over repetitions
A verdict is pass or fail when every repetition agrees, 'mixed' otherwise, 'na' when no repetition applies.

usage: python3 evaluate.py --out DIR RUNDIR [RUNDIR ...]
Spec references: HLS = draft-pantos-hls-rfc8216bis-22 (Appendix D unless noted); DASH = ISO/IEC 23009-1:2026
(sixth edition), 5.16 Alternative MPD events and Table 57 timing, read from the author's licensed copy.
"""
import argparse, csv, glob, gzip, json, os, re
from collections import defaultdict
from datetime import datetime

TOL = 0.75          # seconds, position tolerance (VOD timelines are exact; samples every 0.5 s)
DTOL = 1.0          # seconds, duration tolerance: both ends of a break are read from samples 0.5 s apart
STALL = 2.0         # seconds without progress, outside a break, counted as a stall
# seconds of ad a break must show for 'plays': the scheduled ad time less one second of sampling and switch error
PLAYLEN = {'v-list': 15, 'v-two': 15, 'l-list': 15, 'd-sgai': 15, 'd-resolve': 15, 'v-limit': 11, 'ext-live': 4, 'dv-maxdur': 4}
PLAYLEN_DEFAULT = 7
SCHED = {'v-uri': 20, 'v-list': 20, 'v-resume-omit': 20, 'v-resume-pos': 20, 'v-limit': 20, 'v-two': 20,
         'v-asset404': 20, 'v-list404': 20, 'v-item404': 20, 'v-empty': 20, 'v-once': 20, 'v-snap': 20.6,
         'v-pre': 30, 'v-post': 30, 'v-mid': 20.6}
# v-snap: a player that honors X-SNAP=OUT leaves the primary at the 20 s segment boundary, so the primary needs to
# be buffered only to 20 s there (Media3); players that leave at START-DATE 20.6 keep 20.6
sched_eff = lambda o: 20.0 if o['case'] == 'v-snap' and o.get('primary_before_break1') is not None and abs(o['primary_before_break1'] - 20.0) <= 0.3 else SCHED[o['case']]
# expected primary resume position (VOD), from the case definition and Appendix D
RESUME = {'v-uri': 20, 'v-list': 20, 'v-resume-omit': 28, 'v-resume-pos': 30, 'v-limit': 32, 'v-two': 20,
          'v-asset404': 20, 'v-list404': 20, 'v-item404': 20, 'v-empty': 20, 'v-once': 20, 'v-mid': 20.6,
          'v-replay': 20, 'v-seekinto': 30, 'v-hd': 20, 'v-ad-noaudio': 20,
          # DASH, ISO/IEC 23009-1:2026 Table 57: RT = PRT + APDA (replace), PRTA (insert), PRT + returnOffset
          'dv-uri': 28, 'dv-url': 28, 'dv-insert': 20, 'dv-maxdur': 32, 'dv-return': 24, 'dv-late': 25,
          'dv-once': 28, 'dv-replay': 28, 'dv-nojump': 28}   # dv-nojump: replace, RT = PRT + APDA after the forced execution
ERRCASES = {'v-asset404', 'v-list404', 'v-item404', 'v-empty'}   # resume may be observed without a break
IMPL = {'hls': {'hlsjs', 'hlsjs-noinplace', 'vj10-hlsjs', 'shaka', 'media3', 'native'}, 'apple': {'hlsjs', 'hlsjs-noinplace', 'vj10-hlsjs', 'shaka', 'media3', 'native'}, 'ext': {'hlsjs', 'hlsjs-noinplace', 'vj10-hlsjs', 'shaka', 'media3', 'native'}, 'dash': {'shaka', 'dashjs-pr4868'}, 'dashstatic': {'shaka', 'dashjs-pr4868'}}


COLORS = {'main': (48, 48, 48), 'ad_a': (149, 37, 25), 'ad_b': (22, 60, 138), 'ad_long': (26, 107, 42), 'black': (0, 0, 0),
          'ad_hd': (146, 140, 25), 'ad_vo': (114, 34, 141)}


def nearest(c):
    name, d = min(((k, sum((a - b) ** 2 for a, b in zip(c, v))) for k, v in COLORS.items()), key=lambda x: x[1])
    return name if d < 40 ** 2 else 'other'


def label(sample):
    """What the viewer sees in this sample. With a screenshot (browser batches cur4 and later) it is the nearest
    reference colour of the player's area on screen, None for the white page behind an empty player. Without one it is
    the colour of the shown video element (an overlay video wins over the main one), None when no frame is available."""
    scr = sample.get('scr')
    if scr and scr.get('c'):
        return None if min(scr['c']) > 230 else nearest(scr['c'])
    cands = [p for p in (sample.get('px') or []) if isinstance(p, dict) and p.get('c') and p.get('shown', True)]
    labs = []
    for p in cands:
        labs.append(nearest(p['c']))
    ads = [l for l in labs if l.startswith('ad_')]
    return ads[-1] if ads else (labs[0] if labs else None)


def presented(r):
    """[(t, label, ct, pdt)] for every sample."""
    # Media3 reports the ad's own position as currentPosition during a break; its probe also reports the primary's
    # (extra.primaryCT). A frame grabbed just after the break can still carry the ad position (mac4: after=8.0 in
    # 1 of 3 runs of many cases), so for Media3 the primary position is used throughout.
    m3 = r.get('player') == 'media3'
    still = still_samples(r)
    return [(s['t'] / 1000, 'still' if i in still else label(s),
             (s.get('extra') or {}).get('primaryCT', s['ct']) if m3 else s['ct'],
             (s.get('extra') or {}).get('pdt')) for i, s in enumerate(r['samples'])]


def position(x):
    """Playback position of the media element in front: Shaka plays its ads in an element of their own."""
    shown = [p['ct'] for p in x['px'] if p.get('shown') and 'ct' in p] if isinstance(x.get('px'), list) else []
    return shown[-1] if len(shown) > 1 else x['ct']


def still_samples(r):
    """Indexes of samples that show a picture standing still for more than STALL seconds, the first sample of each such
    stretch excepted. Every frame of the test media carries its media time, so a moving picture never repeats: two
    equal screenshots in a row are one frame. Media3 and Safari runs have no screenshot, and the
    external source shows plain colours; there the position of what is playing is used. Stretches before anything has moved (startup), Apple's own media and the black slate that Livesim2
    puts into the primary during an ad break are left out."""
    S = r['samples']
    if r['kind'] == 'apple' or not S:
        return set()
    if any((s.get('scr') or {}).get('h') for s in S) and r['kind'] != 'ext':     # the external source's pictures are plain colours
        key = [(s.get('scr') or {}).get('h') for s in S]
    elif r.get('player') in ('media3', 'native') or r['kind'] == 'ext':
        # in a live playlist Media3 counts ct from the start of the window, which slides, so content is timed by its date
        def clock(s):
            pdt = (s.get('extra') or {}).get('pdt')
            return pdt if pdt and s.get('ct') is not None and not (label(s) or '').startswith('ad_') else position(s)
        key = [clock(s) for s in S]
    else:
        return set()
    out, i, moved = set(), 0, False
    while i < len(S):
        k = i
        while k + 1 < len(S) and key[k + 1] is not None and key[k + 1] == key[i]:
            k += 1
        if moved and (S[k]['t'] - S[i]['t']) / 1000 > STALL and label(S[i]) is not None and not (r['kind'] == 'dash' and label(S[i]) == 'black'):
            out.update(range(i + 1, k + 1))
        moved = moved or (k == i and i > 0 and label(S[i]) is not None)
        i = k + 1
    return out


def px_breaks(pres, slate=False):
    """Maximal runs of ad frames, [(start, end, [ads in order])]; a run ends at the first frame that is not an ad, or
    where the picture stops moving. One black sample between two ad frames is the change of ads, not the end of the
    break, unless black is content (slate=True: Livesim2 shows it in the primary)."""
    out, cur = [], None
    for k, (t, lab, _, _) in enumerate(pres):
        if lab == 'black' and not slate and cur is not None and k + 1 < len(pres) and (pres[k + 1][1] or '').startswith('ad_'):
            continue
        if lab and lab.startswith('ad_'):
            if cur is None:
                cur = [t, t, [lab]]
            else:
                cur[1] = t
                if cur[2][-1] != lab:
                    cur[2].append(lab)
        elif lab in ('main', 'black', 'other', 'still') and cur is not None:
            out.append((cur[0], t, cur[2])); cur = None
    if cur is not None:
        # no picture at all from the ad's last frame to the end of the run (over 2 s): the ad ended there
        gone = pres[-1][1] is None and pres[-1][0] - cur[1] > STALL
        out.append((cur[0], min(p[0] for p in pres if p[0] > cur[1]) if gone else None, cur[2]))
    return out


def ts(iso):
    return datetime.fromisoformat(iso.replace('Z', '+00:00')).timestamp()


def event_breaks(r):
    """[(start_s, end_s, label)] in run seconds, from the player's own interstitial events."""
    out, cur = [], None
    for e in r['events']:
        t = e['t'] / 1000
        if e['type'] in ('hlsInterstitialStarted', 'AD_BREAK_STARTED'):
            if cur is None:
                cur = (t, (e['data'] or {}).get('id') if e['data'] else None)
        elif e['type'] in ('hlsInterstitialEnded', 'AD_BREAK_ENDED') and cur:
            out.append((cur[0], t, cur[1])); cur = None
    if cur:
        out.append((cur[0], None, cur[1]))
    return merge(out)


def merge(bs, gap=0.3):
    """Join breaks that follow each other within gap seconds (back-to-back interstitials are one break)."""
    out = []
    for b in bs:
        if out and out[-1][1] is not None and b[0] - out[-1][1] <= gap:
            out[-1] = (out[-1][0], b[1], out[-1][2])
        else:
            out.append(b)
    return out


def in_break(t, bs):
    return any(b0 - 0.25 <= t <= (b1 if b1 is not None else 1e9) + 0.25 for b0, b1, *_ in bs)


def stalls(pres, bs, end=None):
    """Longest stretch (s) of main-content samples whose playhead does not move, after the first progress,
    outside breaks, not counting the end of a VOD primary (ct within 1 s of end)."""
    longest, run0, last, moved = 0.0, None, None, False
    for t, lab, ct, _ in pres:
        if in_break(t, bs) or (lab or '').startswith('ad_') or (end and ct >= end - 1):
            run0, last = None, None
            continue
        if last is not None and abs(ct - last) < 0.05:
            if moved:
                run0 = run0 if run0 is not None else prev
                longest = max(longest, t - run0)
        else:
            if last is not None:
                moved = True
            run0 = None
        last, prev = ct, t
    return round(longest, 2)


def observe(r):
    # diagnostic variants (-vo video only, -lowts low live timestamps) are checked as their base case;
    # evaluate them into a separate output directory
    o = {'sid': r['sid'], 'variant': r['case'], 'case': r['case'][:-3] if r['case'].endswith('-vo') else r['case'].replace('-lowts', ''), 'player': r['player'], 'rep': r['rep'], 'kind': r['kind']}
    o['version'] = next((e['data'].get('version') for e in r['events'] if e['type'] == 'loaded'), None)
    if o['version'] == 'native' and 'Version/' in (r.get('ua') or ''):      # Safari: its version from the user agent
        o['version'] = r['ua'].split('Version/')[1].split()[0]
    pres = presented(r)
    has_px = any(l for _, l, _, _ in pres)
    o['has_px'] = has_px
    ebs = event_breaks(r)
    pbs = px_breaks(pres, slate=r['kind'].startswith('dash')) if has_px else []
    # presentation (frame colour) is the reference when recorded; the Apple anchor uses Apple's own media,
    # whose colours are not ours, so it falls back to the player's events
    bs = pbs if has_px and r['kind'] != 'apple' else ebs
    # Media3 after a CUE=POST interstitial: the player reaches STATE_ENDED and the screen keeps the ad's last frame,
    # so the frames never return to main content; the break's end is then taken from AD_BREAK_ENDED (same start)
    if r.get('player') == 'media3' and bs and bs[-1][1] is None:
        m = [b for b in ebs if b[1] is not None and abs(b[0] - bs[-1][0]) <= 1.5]
        if m:
            bs = bs[:-1] + [[bs[-1][0], m[0][1]]]
            o['last_break_end_from_events'] = True
    o['n_breaks'] = len(bs)
    o['breaks'] = json.dumps([[round(b[0], 2), round(b[1], 2) if b[1] is not None else None] for b in bs])
    o['event_breaks'] = json.dumps([[round(b[0], 2), round(b[1], 2) if b[1] is not None else None] for b in ebs])
    o['ad_sequence'] = ','.join(sum((list(b[2]) for b in pbs), [])) if has_px else ''
    o['labels'] = ''.join({'main': 'm', 'ad_a': 'A', 'ad_b': 'B', 'ad_long': 'L', 'ad_hd': 'H', 'ad_vo': 'V', 'black': 'k', 'other': '?', 'still': '=', None: '.'}[l] for _, l, _, _ in pres)
    o['stall_max'] = stalls(pres, bs, end=120 if r['case'].startswith('v-') else None)
    # longest run (s) without a moving picture (no frame, a black frame, or one frame standing still), after the first
    # frame was shown. The stream's last picture stays up when a session ends, so counting stops once the primary has
    # reached its end; what happens to a post-roll after that is judged by cue_post and pod_post
    blank, run0, seen, vod = 0.0, None, False, r['case'].startswith('v-')
    for t, lab, ct, _ in pres:
        if vod and lab == 'main' and ct > 118:
            break
        if lab and lab != 'still' and (lab != 'black' or r['kind'] == 'dash'):     # Livesim2's slate is content
            seen, run0 = True, None
        elif seen:
            run0 = t if run0 is None else run0
            blank = max(blank, t - run0 + 0.5)
    o['blank_max'] = round(blank, 2)
    o['moving_samples'] = sum(l is not None and l not in ('still', 'black') for _, l, _, _ in pres)
    start = ts(r['start'])
    srv = r.get('server') if isinstance(r.get('server'), list) else []
    ireq = [e for e in srv if e['path'].startswith(('/asset/', '/list/'))
            or (e['path'].startswith('/apple/') and ('/bipbop_' in e['path'] or e['path'].endswith('/ads.json')))]
    o['apple_pre_req'] = any('/bipbop_preroll' in e['path'] for e in ireq) if r['case'] == 'apple-local' else None
    o['apple_list_req'] = any(e['path'].endswith('/ads.json') for e in ireq) if r['case'] == 'apple-local' else None
    o['n_interstitial_req'] = len(ireq) + sum(1 for n in r['net'] if n['ev'] == 'req' and '/sgai/ads' in n['url'])
    o['primary_id_on_interstitial'] = (all(('_HLS_primary_id' in e['q']) or e.get('psid') for e in ireq) if ireq else None)
    preq = [e for e in srv if e['path'].startswith('/p/')]
    o['primary_id_on_primary'] = (any(('_HLS_primary_id' in e['q']) or e.get('psid') for e in preq) if preq else None)   # D.4 names the request for the primary asset, so one tagged playlist request is enough
    first = min((e['t'] - start for e in ireq), default=None)
    o['first_interstitial_req_s'] = round(first, 2) if first is not None else None
    bend = None
    if first is not None:
        for s in r['samples']:
            if s['t'] / 1000 <= first and s.get('buffered') and not (s.get('extra') or {}).get('inBreak'):
                bend = s['buffered'][1]
    o['buffered_end_source'] = 'player' if bend is not None else None
    if first is not None and r['kind'] == 'hls' and r['case'].startswith('v-'):
        # The buffered range is sampled every half second and Media3 reports none, so also use the primary
        # segments requested before the first interstitial request (2 s each, contiguous from chunk 1, per rendition;
        # the lower rendition bounds the buffer). Both are lower bounds: take the larger.
        fabs = min(e['t'] for e in ireq)
        got = {}
        for e in srv:
            m = re.match(r'/media/primary_main/chunk-(\d+)-(\d+)\.m4s$', e['path'])
            if m and e['t'] < fabs:
                got.setdefault(m.group(1), set()).add(int(m.group(2)))
        if got:
            ends = []
            for ks in got.values():
                k = 0
                while k + 1 in ks:
                    k += 1
                ends.append(k * 2.0)
            if bend is None or min(ends) > bend:
                bend = min(ends); o['buffered_end_source'] = 'requests'
    o['buffered_end_at_first_req'] = round(bend, 2) if bend is not None else None
    main = [(t, ct, pdt) for t, lab, ct, pdt in pres if (lab == 'main' if has_px else not in_break(t, bs))]
    if bs and bs[0][1] is not None:
        b0, b1 = bs[0][0], bs[0][1]
        o['break1_len'] = round(b1 - b0, 2)
        pre = [m for m in main if m[0] < b0]
        # Media3: a frame of main content can be grabbed while the probe still reports the break (primary position
        # held at START-DATE); such transitional samples do not give the resumption point
        ib = {s['t'] / 1000 for s in r['samples'] if (s.get('extra') or {}).get('inBreak')} if r.get('player') == 'media3' else set()
        post = [m for m in main if m[0] >= b1 and m[0] not in ib]
        # browser runs: a screenshot can show the primary again while the media element is still being switched back and
        # reads 0 or the end of the ad; such a sample does not run on into the next one and gives no position
        while (r.get('player') != 'media3' and len(post) > 2
               and (post[0][1] == 0 or abs((post[1][1] - post[0][1]) - (post[1][0] - post[0][0])) > 1.0)):
            post = post[1:]
        if pre and post and not ib:
            # the switches happened somewhere between two samples: positions at the middle of those gaps, for checks whose
            # tolerance is finer than the sampling interval
            last_ad = max((p[0] for p in pres if p[0] < b1 and (p[1] or '').startswith('ad_')), default=b0)
            # where the ad runs on its own clock, its first sample also says when it started, which narrows the first gap
            ad_ct = next((p[2] for p in pres if p[0] == b0 and (p[1] or '').startswith('ad_')), None)
            start_ad = max(pre[-1][0], b0 - ad_ct) if ad_ct is not None and ad_ct < 2 else b0
            o['before_mid'] = round(pre[-1][1] + (start_ad - pre[-1][0]) / 2, 2)
            o['after_mid'] = round(post[0][1] - (post[0][0] - last_ad) / 2, 2)
        if pre:
            o['primary_before_break1'] = round(pre[-1][1], 2)
            o['pdt_before_break1'] = round(pre[-1][2] + (b0 - pre[-1][0]), 2) if pre[-1][2] else None
        if ib:
            # Media3 holds the primary position at the point it left the primary for the whole break; read it there
            # (exact) rather than from the last main sample, which is up to one 0.5 s sampling interval earlier
            held = [(s.get('extra') or {}).get('primaryCT') for s in r['samples']
                    if (s.get('extra') or {}).get('inBreak') and b0 - 1 <= s['t'] / 1000 <= b1]
            if held and held[0] is not None:
                o['primary_before_break1'] = round(held[0], 2)
        if len(post) >= 2:
            # first two main samples after the break: playhead extrapolated back to the break end
            (t1, c1, d1), (t2, c2, d2) = post[0], post[1]
            o['primary_after_break1'] = round(c2 - (t2 - b1), 2) if abs((c2 - c1) - (t2 - t1)) < 0.2 else round(c1, 2)
            o['pdt_after_break1'] = round(d2 - (t2 - b1), 2) if d2 else None
            if ib:
                # Media3: the frame-based break end lags the player's own switch back to the primary by up to one
                # grab; extrapolate instead from the midpoint between the last in-break sample and the first after it
                last_in = max((x for x in ib if x < t1), default=None)
                if last_in is not None and t1 - last_in < 1.5:
                    o['primary_after_break1'] = round(c1 - (t1 - last_in) / 2, 2)
    elif bs and bs[0][1] is None:
        o['break1_len'] = None
        pre = [m for m in main if m[0] < bs[0][0]]
        if pre:
            o['primary_before_break1'] = round(pre[-1][1], 2)
    o['final_ct'] = round(main[-1][1], 2) if main else None
    # live: playhead program date-time at each asset-list request, and _HLS_start_offset values
    lreq = [e for e in srv if e['path'].startswith('/list/')]
    def pdt_at(t):
        best = None
        for st, lab, ct, pdt in pres:
            if st <= t and pdt and lab == 'main':
                best = pdt + (t - st)
        return best
    o['list_req'] = json.dumps([{'t': round(e['t'] - start, 2), 'iid': e['q'].get('_HLS_interstitial_id'),
                                 'pdt': (round(pdt_at(e['t'] - start), 2) if pdt_at(e['t'] - start) else None),
                                 'start_offset': e['q'].get('_HLS_start_offset')} for e in lreq])
    o['first_label'] = next((l for _, l, _, _ in pres if l and (l == 'main' or l.startswith('ad_'))), None)
    o['first_break_start'] = round(bs[0][0], 2) if bs else None
    if r['case'] == 'd-join':   # the first playhead, in seconds of the UTC minute if it is on the primary (epoch time); the event covers 0 to 16
        c0 = next((s['ct'] for s in r['samples'] if s.get('ct')), None)
        o['join_in_event'] = c0 is not None and (c0 < 1e9 or c0 % 60 < 16)
    o['ad_requested'] = any(e['path'].startswith(('/media/ads/', '/media/extra/')) for e in srv) if srv else None
    o['final_label'] = pres[-1][1] if pres else None
    # largest forward step of the primary beyond the time that passed, for sessions without a seek after the start: a
    # player that drops a failed ad but still applies its length as the resume offset skips content here
    # (a position of 0 in mid-session is the media element being reloaded, not a place in the program)
    placed = [m for m in main if m[1]]
    steps = [(c1 - c0) - (t1 - t0) for (t0, c0, _), (t1, c1, _) in zip(placed, placed[1:])]
    o['primary_skip'] = round(max(steps, default=0), 2) if r['case'] in ('v-asset404', 'v-list404') else None
    # position inside the ad at the first sampled ad frame, where the ad has a video element of its own
    o['ad_first_pos'] = next((round(p['ct'], 2) for s, q in zip(r['samples'], pres) if (q[1] or '').startswith('ad_')
                              for p in (s.get('px') or []) if isinstance(p, dict) and p.get('shown') and p.get('c') and p.get('ct') is not None and nearest(p['c']) == q[1]), None)
    o['run_start'] = start
    if r['kind'] == 'dash':
        o.update(dash_obs(r, start))
    return o


def dash_obs(r, start):
    o = {}
    ert, sched = {}, {}
    for b in r.get('bodies', []):
        if 'alternativeMPD' not in b['body']:
            continue
        tsm = re.search(r'alternativeMPD[^>]*timescale="(\d+)"', b['body'])
        for m in re.finditer(r'<Event presentationTime="(\d+)"[^>]*id="(\d+)">\s*<ReplacePresentation[^>]*earliestResolutionTimeOffset="(\d+)"', b['body']):
            if tsm:
                sched[m.group(2)] = int(m.group(1)) / int(tsm.group(1))
                ert[m.group(2)] = int(m.group(3)) / int(tsm.group(1))
    leads, over, per_break = [], [], defaultdict(int)
    for n in r['net']:
        if n['ev'] != 'req' or '/sgai/ads' not in n['url']:
            continue
        bid = re.search(r'break=(\d+)', n['url']).group(1)
        per_break[bid] += 1
        if bid in sched:
            lead = sched[bid] - (start + n['t'] / 1000)
            leads.append(round(lead, 1))
            if lead > ert[bid] + 0.5:
                over.append(round(lead - ert[bid], 1))
    o['resolve_leads'] = json.dumps(leads)
    o['resolve_over_ert'] = json.dumps(over)
    o['ert'] = json.dumps(sorted(set(ert.values())))
    o['resolve_dupes'] = sum(v - 1 for v in per_break.values())
    # Linked Periods (5.3.2.6.1): an imported ad MPD is not to be resolved earlier than its PeriodStart minus
    # ImportedMPD@earliestResolutionTimeOffset (Livesim2 writes 0). PeriodStart is taken from the presented
    # frames: the first frame of that ad after the request.
    pres = presented(r)
    leads2 = []
    for n in r['net']:
        if n['ev'] != 'req' or '/vod/ads/' not in n['url'] or not n['url'].split('?')[0].endswith('.mpd'):
            continue
        ad = n['url'].split('/vod/ads/')[1].split('/')[0]
        tr = n['t'] / 1000
        tf = next((t for t, l, _, _ in pres if t >= tr and l == ad), None)
        if tf is not None:
            leads2.append(round(tf - tr, 1))
    o['imported_leads'] = json.dumps(leads2)
    o['imported_lead_max'] = max(leads2) if leads2 else None
    srv = r.get('server') if isinstance(r.get('server'), dict) else {}
    ev = (srv.get('session') or {}).get('events', [])
    pods = [e.get('pod') for e in ev if e.get('kind') == 'decision']
    beac = defaultdict(set)
    for e in ev:
        if e.get('kind') == 'beacon':
            beac[(e['evId'], e['adId'])].add(e['event'])
    o['decisions'] = len(pods)
    o['beacons'] = json.dumps({f'{k[0]}:{k[1]}': sorted(v) for k, v in beac.items()})
    full = {'impression', 'firstQuartile', 'midpoint', 'thirdQuartile', 'complete'}
    # a pod still playing when the run stopped has not reached its last beacons: only pods whose first beacon came at
    # least 17 s (two 8 s ads and one second) before the last sample count
    first = {}
    for e in ev:
        if e.get('kind') == 'beacon':
            first.setdefault(e['evId'], ts(re.sub(r'\.(\d{6})\d*Z', r'.\1Z', e['time'])))
    stop = start + r['samples'][-1]['t'] / 1000
    played = [k for k, v in beac.items() if v and first[k[0]] + 17 <= stop]
    o['beacon_sets_complete'] = (all(full <= beac[k] for k in played) if played else None)
    o['impression_missing'] = json.dumps(sorted(f'{k[0]}:{k[1]}' for k in played if 'impression' not in beac[k]))
    o['complete_missing'] = json.dumps(sorted(f'{k[0]}:{k[1]}' for k in played if 'complete' not in beac[k]))
    return o


# ---- checks -------------------------------------------------------------------------------------------
def chk(name, clause, applies, test):
    return {'name': name, 'clause': clause, 'applies': applies, 'test': test}


def j(x):
    return json.loads(x) if isinstance(x, str) else x


V = lambda o: o['kind'] == 'hls' and o['case'].startswith('v-')
L = lambda o: o['kind'] == 'hls' and o['case'].startswith('l-')
IMPL_P = lambda o: o['player'] in IMPL.get(o['kind'], set())
# a pass on an error-handling check needs the player to have attempted the interstitial at all; a player
# that never requests one (Safari's own player) would otherwise pass them vacuously. Such a pass is left
# out (no verdict); a failure stands (hls.js stalls before requesting the failing asset).
ATTEMPT = lambda o: int(o.get('n_interstitial_req') or 0) > 0
# a player that never starts has no stall and requests no ad, so it must not pass on that (Video.js 8, live DASH)
STARTED = lambda o: int(o.get('moving_samples') or 0) >= 20
VACUOUS = {'error_cancel', 'empty_list', 'asset_failure_recovers', 'live_pre_once'}
CHECKS = [
    chk('ignore', 'HLS D.1: devices without interstitial support SHOULD ignore them; DASH: non-supporting players keep the main content',
        lambda o: not IMPL_P(o) and o['kind'] in ('hls', 'dash', 'dashstatic') and o['case'] not in ('v-none', 'l-none', 'd-none'),
        lambda o: (o['n_interstitial_req'] == 0 and STARTED(o) and o['blank_max'] <= STALL and o['stall_max'] < STALL and o['ad_sequence'] == '', f"req={o['n_interstitial_req']} stall={o['stall_max']} seq={o['ad_sequence']}")),
    chk('baseline', 'control: primary without interstitials plays without stalls',
        lambda o: o['case'] in ('v-none', 'l-none', 'd-none'),
        lambda o: (STARTED(o) and o['blank_max'] <= STALL and o['stall_max'] < STALL and o['n_breaks'] == 0, f"stall={o['stall_max']} breaks={o['n_breaks']}")),
    chk('plays', 'HLS D.1/D.2 (X-ASSET-URI, X-ASSET-LIST); DASH 5.16.3/5.16.4 (insert, replace): the break plays',
        lambda o: IMPL_P(o) and o['case'] in ('v-uri', 'v-list', 'v-resume-omit', 'v-resume-pos', 'v-limit', 'v-two', 'v-once', 'v-snap', 'v-pre', 'v-post', 'v-item404', 'l-uri', 'l-list', 'd-sgai', 'd-resolve', 'dv-uri', 'dv-url', 'ext-live',
                                                 'v-replay', 'v-pod', 'v-hd', 'v-ad-noaudio', 'dv-insert', 'dv-maxdur', 'dv-return', 'dv-once', 'dv-replay'),
        lambda o: (o['n_breaks'] >= 1 and o.get('break1_len') is not None and o['break1_len'] >= PLAYLEN.get(o['case'], PLAYLEN_DEFAULT), f"breaks={o['n_breaks']} len={o.get('break1_len')} seq={o['ad_sequence']}")),
    chk('no_stall', 'continuity: no primary stall over 2 s outside breaks',
        lambda o: IMPL_P(o) and o['case'] not in ('v-none', 'l-none', 'd-none', 'v-post'),
        lambda o: (o['stall_max'] < STALL, f"stall={o['stall_max']}")),
    chk('no_blank', 'continuity: no stretch over 2 s without a moving picture (frozen, blank or black) once playback started',
        lambda o: IMPL_P(o) and o['case'] not in ('v-none', 'l-none', 'd-none', 'd-noad', 'apple', 'apple-local') and o.get('has_px') in (True, 'True'),
        lambda o: (o['blank_max'] <= STALL, f"without moving picture={o['blank_max']}")),
    chk('resume_position', 'HLS D.2 X-RESUME-OFFSET (absent = duration; with X-PLAYOUT-LIMIT below duration = limit); D.5 errors resume at 0',
        lambda o: IMPL_P(o) and o['case'] in RESUME and (o['n_breaks'] or o['case'] in ERRCASES),   # an ad that never played has no return point
        lambda o: (o.get('primary_after_break1') is not None and abs(o['primary_after_break1'] - RESUME[o['case']]) <= TOL
                   if o['n_breaks'] else (o['case'] in ERRCASES and o['stall_max'] < STALL and (o.get('primary_skip') or 0) <= DTOL and o['final_ct'] is not None and o['final_ct'] > RESUME[o['case']] + 2),
                   f"after={o.get('primary_after_break1')} expected={RESUME[o['case']]} final={o['final_ct']}")),
    chk('playout_limit', 'HLS D.2 X-PLAYOUT-LIMIT: the interstitial SHOULD end at the limit (12 s)',
        lambda o: IMPL_P(o) and o['case'] == 'v-limit',
        lambda o: (o.get('break1_len') is not None and abs(o['break1_len'] - 12) <= DTOL, f"len={o.get('break1_len')}")),
    chk('list_order', 'HLS D.2: assets of an X-ASSET-LIST SHOULD play back-to-back in array order',
        lambda o: IMPL_P(o) and o['case'] in ('v-list', 'l-list'),
        lambda o: (o['ad_sequence'].startswith('ad_a,ad_b'), f"sequence={o['ad_sequence']}")),
    chk('tag_order', 'HLS D.2: interstitials scheduled for the same time SHOULD play in tag order; resume offsets cumulative',
        lambda o: IMPL_P(o) and o['case'] == 'v-two',
        lambda o: (o['ad_sequence'].startswith('ad_a,ad_b') and o.get('primary_after_break1') is not None and abs(o['primary_after_break1'] - 20) <= TOL, f"sequence={o['ad_sequence']} after={o.get('primary_after_break1')}")),
    chk('cue_pre', 'HLS 4.4.5.1 CUE=PRE: played before primary playback begins',
        lambda o: IMPL_P(o) and o['case'] == 'v-pre',
        lambda o: (o['n_breaks'] >= 1 and (o['first_label'] or '').startswith('ad_') and (o.get('primary_before_break1') or 0) < 0.5, f"break1={j(o['breaks'])[:1]}")),
    chk('cue_post', 'HLS 4.4.5.1 CUE=POST: played after the primary ends',
        lambda o: IMPL_P(o) and o['case'] == 'v-post',
        lambda o: (o['n_breaks'] >= 1 and o.get('break1_len') is not None and o['break1_len'] > 6 and (o.get('primary_before_break1') or 0) > 118, f"before={o.get('primary_before_break1')} len={o.get('break1_len')}")),
    chk('cue_once', 'HLS 4.4.5.1 CUE=ONCE: SHOULD NOT trigger again after replaying the trigger point',
        lambda o: IMPL_P(o) and o['case'] == 'v-once',
        lambda o: (o['n_breaks'] == 1, f"breaks={o['n_breaks']}")),
    chk('snap', 'HLS D.2 X-SNAP=OUT,IN: transitions at the segment boundary nearest START-DATE (20.6 -> 20) and the resumption point',
        lambda o: IMPL_P(o) and o['case'] == 'v-snap',
        lambda o: (o.get('primary_before_break1') is not None and abs(o.get('before_mid', o['primary_before_break1']) - 20.0) <= 0.3 and o.get('primary_after_break1') is not None and abs(o.get('after_mid', o['primary_after_break1']) - 20.0) <= 0.3,
                   f"before={o.get('before_mid', o.get('primary_before_break1'))} after={o.get('after_mid', o.get('primary_after_break1'))}")),
    chk('error_cancel', 'HLS D.5: asset or asset-list error cancels the interstitial with resume offset 0',
        lambda o: IMPL_P(o) and o['case'] in ('v-asset404', 'v-list404') and ATTEMPT(o),   # not tested when the player stops before it asks for the ad
        lambda o: (o['stall_max'] < STALL and o['final_ct'] is not None and o['final_ct'] > 24 and not any((b[1] or 0) - b[0] > 2 for b in j(o['breaks'])) and (o.get('primary_skip') or 0) <= DTOL,
                   f"stall={o['stall_max']} final={o['final_ct']} skipped={o.get('primary_skip')}")),
    chk('item_skip', 'HLS D.5: an asset-list item that errors is skipped; the rest plays',
        lambda o: IMPL_P(o) and o['case'] == 'v-item404',
        lambda o: (o['ad_sequence'] == 'ad_b', f"sequence={o['ad_sequence']}")),
    chk('empty_list', 'HLS D.5: empty ASSETS applies the resume offset without playing content',
        lambda o: IMPL_P(o) and o['case'] == 'v-empty',
        lambda o: (o['stall_max'] < STALL and o['final_ct'] is not None and o['final_ct'] > 24 and o['ad_sequence'] == '', f"stall={o['stall_max']} final={o['final_ct']}")),
    chk('load_after_buffer', 'HLS D.1: the client SHOULD load the interstitial after buffering the primary to the scheduled time',
        lambda o: IMPL_P(o) and V(o) and o['case'] in SCHED and o['case'] not in ('v-pre', 'v-post') and o['first_interstitial_req_s'] is not None,
        lambda o: (o['buffered_end_at_first_req'] is not None and o['buffered_end_at_first_req'] >= sched_eff(o) - 0.5, f"buffered_end={o['buffered_end_at_first_req']} sched={sched_eff(o)} req_at={o['first_interstitial_req_s']}")),
    chk('primary_id_interstitial', 'HLS D.4: interstitial requests SHOULD carry _HLS_primary_id (or X-Playback-Session-Id)',
        lambda o: IMPL_P(o) and o['kind'] == 'hls' and o['n_interstitial_req'] > 0,
        lambda o: (bool(o['primary_id_on_interstitial']), f"{o['primary_id_on_interstitial']}")),
    chk('primary_id_primary', 'HLS D.4: a client that cannot set X-Playback-Session-Id SHOULD also put _HLS_primary_id on the primary request',
        lambda o: IMPL_P(o) and o['kind'] == 'hls' and o['n_interstitial_req'] > 0,
        lambda o: (bool(o['primary_id_on_primary']), f"{o['primary_id_on_primary']}")),
    chk('live_resume', 'HLS D.2: live, X-RESUME-OFFSET absent: primary resumes at START-DATE + duration (16 s; 8 s for l-uri)',
        lambda o: IMPL_P(o) and L(o) and o['case'] not in ('l-none', 'l-join') and o.get('pdt_before_break1') and o.get('pdt_after_break1'),
        lambda o: (abs(o['pdt_after_break1'] - o['pdt_before_break1'] - (8 if o['case'] == 'l-uri' else 16)) <= 1.0, f"pdt jump={round(o['pdt_after_break1'] - o['pdt_before_break1'], 2)}")),
    chk('entry_at_start', 'HLS D.2: without X-SNAP the interstitial starts at START-DATE (20.6 s) and resumes there (offset 0)',
        lambda o: IMPL_P(o) and o['case'] == 'v-mid',
        lambda o: (o.get('primary_before_break1') is not None and abs(o['primary_before_break1'] - 20.6) <= TOL, f"before={o.get('primary_before_break1')} after={o.get('primary_after_break1')}")),
    chk('preload_window', 'HLS D.2 and F: with a Preload date range, the asset list is loaded once the playhead passes a point inside it (START-DATE-40 s to START-DATE-25 s; the target tag itself appears near START-DATE-10 s)',
        lambda o: IMPL_P(o) and o['case'] == 'l-preload' and any(int(r['iid'].split('-')[1]) > float(o['run_start']) + 35 and r['pdt'] for r in j(o.get('list_req', '[]'))),
        # only breaks starting at least 35 s after the run starts: with about 6 s of live latency their whole preload window is ahead of the playhead
        lambda o: (lambda r: (int(r['iid'].split('-')[1]) - 40 - 1 <= r['pdt'] <= int(r['iid'].split('-')[1]) - 25 + 1, f"list loaded at START-DATE{r['pdt'] - int(r['iid'].split('-')[1]):+.1f} s (playhead) for {r['iid']}"))(
            next(r for r in j(o['list_req']) if int(r['iid'].split('-')[1]) > float(o['run_start']) + 35 and r['pdt']))),
    chk('join_start_offset', 'HLS D.4: a client starting live playback inside an interstitial SHOULD send _HLS_start_offset on the X-ASSET-LIST request',
        lambda o: IMPL_P(o) and o['case'] == 'l-join' and j(o.get('list_req', '[]')),
        lambda o: (j(o['list_req'])[0]['start_offset'] is not None, f"first list request {j(o['list_req'])[0]}")),
    chk('join_returns', 'HLS D.2: after an interstitial joined midway ends, primary playback resumes (the primary is on screen again before the run ends)',
        lambda o: IMPL_P(o) and o['case'] == 'l-join',
        lambda o: (bool(re.search('[AB].*mmmm', o['labels'])), f"labels={o['labels']}")),
    chk('join_plays_ad', 'HLS D.1/D.4: a client joining during a live interstitial presents the interstitial, not the primary underneath',
        lambda o: IMPL_P(o) and o['case'] == 'l-join',
        lambda o: ((o.get('first_label') or '').startswith('ad_'), f"first shown={o.get('first_label')} labels={o['labels'][:24]}")),
    chk('dash_resolve_window', 'DASH 5.16.5 @earliestResolutionTimeOffset and 5.16.2.2.1: the alternative MPD is retrieved between PRT - T and PRT',
        lambda o: IMPL_P(o) and o['kind'] == 'dash' and o['case'] in ('d-sgai', 'd-resolve', 'd-noad') and j(o.get('resolve_leads', '[]')),
        lambda o: (j(o['resolve_over_ert']) == [], f"leads={o['resolve_leads']} ert={o['ert']} over={o['resolve_over_ert']}")),
    chk('dash_imported_window', 'DASH 5.3.2.6.1: a Linked Period is not to be resolved earlier than PeriodStart - ImportedMPD@earliestResolutionTimeOffset (0 s in Livesim2 List MPDs)',
        lambda o: IMPL_P(o) and o['kind'] == 'dash' and o['case'] in ('d-sgai', 'd-resolve') and o.get('imported_lead_max') is not None,
        lambda o: (o['imported_lead_max'] <= 1.0, f"leads={o['imported_leads']}")),
    chk('dash_impressions', 'Livesim2 SGAI callbacks: every ad played sends an impression beacon',
        lambda o: IMPL_P(o) and o['kind'] == 'dash' and o['case'] in ('d-sgai', 'd-resolve') and o.get('beacons') not in (None, '{}'),
        lambda o: (j(o['impression_missing']) == [], f"missing={o['impression_missing']}")),
    chk('dash_completes', 'Livesim2 SGAI callbacks: every ad played to its end sends complete',
        lambda o: IMPL_P(o) and o['kind'] == 'dash' and o['case'] in ('d-sgai', 'd-resolve') and o.get('beacons') not in (None, '{}'),
        lambda o: (j(o['complete_missing']) == [], f"missing={o['complete_missing']}")),
    chk('dash_noad_continues', 'DASH 5.16.2.2.1: if resolution fails, the event is not executed and the main presentation continues seamlessly',
        lambda o: IMPL_P(o) and o['case'] == 'd-noad' and ATTEMPT(o),     # a player that never asks for the decision has not seen it fail
        lambda o: (o['stall_max'] < STALL, f"stall={o['stall_max']}")),
    chk('ext_full_ad', 'HLS D.2 (DURATION=10, X-RESUME-OFFSET=10): every interstitial on the external source that starts more than 25 s after the join is presented for its 10 s',
        lambda o: IMPL_P(o) and o['case'] == 'ext-live',
        lambda o: (any(b[1] is not None and b[0] > 25 and b[1] < 119 for b in j(o['breaks'])) and all(abs((b[1] - b[0]) - 10) <= DTOL for b in j(o['breaks']) if b[1] is not None and b[0] > 25 and b[1] < 119),
                   f"lens={[round(b[1] - b[0], 1) for b in j(o['breaks']) if b[1] is not None]}")),
    # ---- second pass ----
    chk('replay_after_seek_back', 'informative (no requirement; HLS 4.4.5.1 and D.2 allow it): without CUE=ONCE an interstitial plays again when the user moves the playhead back before it (control for cue_once)',
        lambda o: IMPL_P(o) and o['case'] == 'v-replay',
        lambda o: (o['n_breaks'] >= 2, f"breaks={o['n_breaks']}")),
    chk('restrict_jump', 'HLS D.2 X-RESTRICT=JUMP: MUST NOT seek from before START-DATE to after it without first playing the interstitial',
        lambda o: IMPL_P(o) and o['case'] == 'v-jump',
        lambda o: (o['n_breaks'] >= 1 and (o.get('break1_len') or 0) > 4, f"breaks={o['n_breaks']} len={o.get('break1_len')}")),
    chk('restrict_jump_target', 'informative (HLS D.2 does not say where): after the interstitial, the seek lands at the 40 s target',
        lambda o: IMPL_P(o) and o['case'] == 'v-jump' and o['n_breaks'] >= 1,
        lambda o: (o.get('primary_after_break1') is not None and o['primary_after_break1'] >= 40 - TOL, f"after={o.get('primary_after_break1')}")),
    chk('restrict_jump_again', 'HLS D.2 X-RESTRICT=JUMP: ... even if the interstitial was played through earlier',
        lambda o: IMPL_P(o) and o['case'] == 'v-jump-again',
        lambda o: (o['n_breaks'] >= 2, f"breaks={o['n_breaks']} final={o['final_ct']}")),
    chk('seek_over_plays', 'informative (no requirement): seeking across an unrestricted interstitial plays it (control for restrict_jump / dash_nojump)',
        lambda o: IMPL_P(o) and o['case'] == 'v-seekover',
        lambda o: (o['n_breaks'] >= 1, f"breaks={o['n_breaks']} final={o['final_ct']}")),
    chk('seek_into_range', 'HLS D.5: seeking between START-DATE and the resumption point SHOULD begin playback at the start of the interstitial',
        lambda o: IMPL_P(o) and o['case'] == 'v-seekinto',
        lambda o: (o['n_breaks'] >= 1 and o.get('break1_len') is not None and o['break1_len'] >= 7, f"breaks={o['n_breaks']} len={o.get('break1_len')}")),
    chk('pod_pre_mid', 'HLS 4.4.5.1 CUE=PRE and D.2: pre-roll first, then the two-ad mid-roll, in one VOD session',
        lambda o: IMPL_P(o) and o['case'] == 'v-pod',
        lambda o: (o['first_label'] == 'ad_a' and o['n_breaks'] >= 2, f"first={o['first_label']} seq={o['ad_sequence']}")),
    chk('pod_post', 'HLS 4.4.5.1 CUE=POST in a session that also had PRE and mid-roll interstitials: played to its end',
        lambda o: IMPL_P(o) and o['case'] == 'v-pod',
        lambda o: (o['n_breaks'] >= 3 and j(o['breaks'])[2][1] is not None and 6 < j(o['breaks'])[2][1] - j(o['breaks'])[2][0] < 8 + 2,
                   f"breaks={o['breaks']} seq={o['ad_sequence']}")),
    chk('asset_failure_recovers', 'informative (no clause): after an asset whose second segment fails, the primary is on screen and moving again before the run ends',
        lambda o: IMPL_P(o) and o['case'] == 'v-seg404',
        lambda o: (o['labels'].endswith('mmmm') and (o['final_ct'] or 0) > 24, f"labels={o['labels']} final={o['final_ct']}")),
    chk('live_pre_first', 'HLS 4.4.5.1 CUE=PRE in a live stream: played before primary playback begins',
        lambda o: IMPL_P(o) and o['case'] == 'l-pre',
        lambda o: ((o['first_label'] or '').startswith('ad_'), f"first={o['first_label']} breaks={o['breaks']}")),
    chk('live_pre_once', 'HLS 4.4.5.1 CUE=PRE: PRE interstitials appearing after playback began are not played',
        lambda o: IMPL_P(o) and o['case'] == 'l-pre',
        lambda o: (o['n_breaks'] <= 1, f"breaks={o['breaks']}")),
    chk('dash_max_duration', 'DASH 5.16.5 @maxDuration: the alternative presentation shall be terminated at maxDuration (12 s of a 32 s ad)',
        lambda o: IMPL_P(o) and o['case'] == 'dv-maxdur',
        lambda o: (o.get('break1_len') is not None and abs(o['break1_len'] - 12) <= DTOL, f"len={o.get('break1_len')}")),
    chk('dash_max_duration_zero', 'DASH 5.16.5: if @maxDuration is zero, the event is not executed',
        lambda o: IMPL_P(o) and o['case'] == 'dv-zero',
        lambda o: (o['n_breaks'] == 0 and o['stall_max'] < STALL, f"breaks={o['n_breaks']} ad_requested={o['ad_requested']}")),
    chk('dash_execute_once', 'DASH 5.16.5 @executeOnce: executed only the first time the media time is traversed',
        lambda o: IMPL_P(o) and o['case'] == 'dv-once',
        lambda o: (o['n_breaks'] == 1, f"breaks={o['n_breaks']}")),
    chk('dash_replay', 'DASH 5.16.5 @executeOnce absent ("no restrictions"): executed again after seeking back (control for dash_execute_once)',
        lambda o: IMPL_P(o) and o['case'] == 'dv-replay',
        lambda o: (o['n_breaks'] >= 2, f"breaks={o['n_breaks']}")),
    chk('dash_nojump', 'DASH 5.16.5 @noJump: the playhead may not move from before PRT to after EAP without executing the event',
        lambda o: IMPL_P(o) and o['case'] == 'dv-nojump',
        lambda o: (o['n_breaks'] >= 1 and (o.get('break1_len') or 0) > 4, f"breaks={o['n_breaks']} len={o.get('break1_len')}")),
    chk('dash_seekover_skips', 'DASH 5.16.2.2.1: a seek re-executes the event only if it lands at or before EAP; seeking from 3 s to 40 s (EAP 28 s) without noJump does not execute it',
        lambda o: IMPL_P(o) and o['case'] == 'dv-seekover',
        lambda o: (o['n_breaks'] == 0 and (o['final_ct'] or 0) >= 40, f"breaks={o['n_breaks']} final={o['final_ct']}")),
    chk('dash_late_clip', 'DASH Table 57 / 5.16.4 @clip=true: executed at PRTA = 23 s, the ad ends at PRT + maxDuration (5 s shown)',
        lambda o: IMPL_P(o) and o['case'] == 'dv-late',
        lambda o: (o.get('break1_len') is not None and abs(o['break1_len'] - 5) <= DTOL, f"len={o.get('break1_len')}")),
    chk('dash_starts_at_zero', 'DASH 5.16.2.2.6: the alternative presentation starts from its beginning (ASO = 0) unless startWithOffset is true, also when executed late',
        lambda o: IMPL_P(o) and o['case'] in ('dv-late', 'd-join') and o.get('ad_first_pos') is not None and (o['case'] != 'd-join' or o.get('join_in_event')),
        lambda o: (o['ad_first_pos'] <= 0.5 + TOL, f"first ad frame at {o['ad_first_pos']}")),     # one sampling interval plus the tolerance
    chk('dash_join_executes', 'DASH 5.16.4 Event@presentationTime: joining while the event is active presents the alternative, not the primary underneath',
        lambda o: IMPL_P(o) and o['case'] == 'd-join' and o.get('join_in_event'),   # a playhead that starts before the event does not test a join
        lambda o: ((o.get('first_label') or '').startswith('ad_'), f"first shown={o['first_label']} first_break={o['first_break_start']}")),
    chk('anchor_requests', 'anchor: Apple public sample through the local mirror, the player requests the pre-roll asset and the mid-roll asset list',
        lambda o: IMPL_P(o) and o['case'] == 'apple-local',
        lambda o: (bool(o['apple_pre_req']) and bool(o['apple_list_req']), f"pre={o['apple_pre_req']} list={o['apple_list_req']} req={o['n_interstitial_req']}")),
    chk('anchor_plays', 'anchor: Apple public sample, at least one interstitial plays',
        lambda o: IMPL_P(o) and o['kind'] == 'apple' and o['player'] != 'native',      # Safari's video element reports no interstitial events
        lambda o: (o['n_breaks'] >= 1 and any((b[1] or 1e9) - b[0] > 2 for b in j(o['breaks'])), f"breaks={o['breaks']}")),
]

for _c in CHECKS:
    if _c['name'] in VACUOUS or _c['name'] == 'resume_position':
        _c['applies'] = (lambda ap, te, nm: lambda o: ap(o) and (
            ATTEMPT(o) or (nm == 'resume_position' and o['case'] not in ERRCASES) or (not te(o)[0] and o['case'] not in ('v-asset404', 'v-list404'))))(_c['applies'], _c['test'], _c['name'])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('dirs', nargs='+')
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    obs, rows = [], []
    for d in a.dirs:
        for p in sorted(glob.glob(os.path.join(d, '*.json.gz'))):
            o = observe(json.load(gzip.open(p)))
            o['rundir'] = os.path.basename(os.path.normpath(d))
            obs.append(o)
            for c in CHECKS:
                if not c['applies'](o):
                    continue
                ok, val = c['test'](o)
                rows.append({'sid': o['sid'], 'rundir': o['rundir'], 'case': o['case'], 'player': o['player'], 'version': o['version'],
                             'rep': o['rep'], 'check': c['name'], 'result': 'pass' if ok else 'fail', 'value': val, 'clause': c['clause']})
    keys = sorted({k for o in obs for k in o})
    with open(os.path.join(a.out, 'observations.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(obs)
    with open(os.path.join(a.out, 'checks.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    agg = defaultdict(list)
    for r in rows:
        agg[(r['check'], r['case'], r['player'], r['version'])].append(r['result'])
    with open(os.path.join(a.out, 'matrix.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['check', 'case', 'player', 'version', 'n', 'passes', 'verdict'])
        for (ck, case, pl, ver), res in sorted(agg.items()):
            v = 'pass' if all(x == 'pass' for x in res) else 'fail' if all(x == 'fail' for x in res) else 'mixed'
            w.writerow([ck, case, pl, ver, len(res), res.count('pass'), v])
    print(f'{len(obs)} runs, {len(rows)} check results, {len(agg)} matrix cells')


if __name__ == '__main__':
    main()
