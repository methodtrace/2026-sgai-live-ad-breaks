"""Summarize DASH SGAI runs: per player, ad-list requests relative to each break, beacons, ad events, errors.
usage: python3 summarize_dash.py <run.json[.gz]> ...   Break start times come from the MPD bodies the run captured (Event presentationTime / timescale).
For traces without bodies (day1), livesim2's sgai_p60 numbering is used: event id N starts at (N-1)*60 s UTC,
checked once against an MPD from the same server (id 29858834, presentationTime 161237698200000 at 90 kHz)."""
import json, gzip, sys, re
from datetime import datetime, timezone
def load(p): return json.load(gzip.open(p) if p.endswith('.gz') else open(p))
for p in sys.argv[1:]:
    r = load(p)
    starts = {}
    for b in r.get('bodies', []):
        ts = re.search(r'alternativeMPD[^>]*timescale="(\d+)"', b['body'])
        for m in re.finditer(r'<Event presentationTime="(\d+)"[^>]*id="(\d+)"', b['body']):
            if ts: starts[m.group(2)] = int(m.group(1)) / int(ts.group(1))
    t0 = datetime.fromisoformat(r['start'].replace('Z', '+00:00')).timestamp()
    ver = next((e['data'].get('version') for e in r['events'] if e['type'] == 'loaded'), None)
    print(f"== {r['player']} {ver}  start {r['start']}  {r['secs']}s")
    for n in r['net']:
        if n['ev'] != 'req' or '/sgai/' not in n['url']: continue
        m = re.search(r'break=(\d+)', n['url']); kind = n['url'].split('/sgai/')[1].split('?')[0]
        lead = starts.get(m.group(1), (int(m.group(1)) - 1) * 60) - (t0 + n['t'] / 1000) if m else None
        print(f"  {n['t']/1000:7.2f}s  {kind:32s} break {m.group(1) if m else '-'}  {'lead %+.1fs' % lead if lead is not None else ''}")
    ad = [(e['t'] / 1000, e['type']) for e in r['events'] if e['src'] == 'ads' and e['type'] not in ('CUEPOINTS_CHANGED',)]
    print('  ad events:', ', '.join(f'{t:.1f} {k}' for t, k in ad) or 'none')
    errs = [e for e in r['events'] if re.search('error|fatal', e['type'], re.I)]
    print('  errors:', len(errs), ' http>=400:', sorted({n['status'] for n in r['net'] if n['ev'] == 'resp' and n['status'] >= 400}))
