"""Print a compact timeline of one or more matrix runs (for calibrating checks by eye).
usage: python3 inspect_run.py <run.json.gz> ..."""
import gzip, json, sys


def main(p):
    r = json.load(gzip.open(p))
    t0 = None
    print(f"== {r['sid']}  {r['player']}  act={r.get('act')}")
    srv = r.get('server') if isinstance(r.get('server'), list) else []
    from datetime import datetime
    start = datetime.fromisoformat(r['start'].replace('Z', '+00:00')).timestamp()
    for e in srv:
        if '/media/primary_main' in e['path']:
            continue
        q = {k: v for k, v in e['q'].items() if k != 'sid'}
        print(f"  srv {e['t'] - start:6.2f} {e['status']} {e['path']} {q if q else ''} {'psid' if e.get('psid') else ''}")
    for e in r['events']:
        if e['src'] in ('ads', 'player', 'page') and e['type'] not in ('CUEPOINTS_CHANGED', 'hlsInterstitialsUpdated', 'hlsInterstitialsBufferedToBoundary', 'timelineregionadded'):
            print(f"  ev  {e['t'] / 1000:6.2f} {e['type']} {json.dumps(e['data'])[:120] if e['data'] else ''}")
    line = []
    for s in r['samples'][::2]:
        x = s.get('extra') or {}
        tag = '*' if x.get('inBreak') else ''
        pc = x.get('primaryCT')
        line.append(f"{s['t'] / 1000:.0f}:{s['ct']:.1f}{tag}" + (f"/{pc:.1f}" if pc is not None and tag else ''))
    print('  ct ', ' '.join(line))


for p in sys.argv[1:]:
    main(p)
