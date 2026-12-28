"""Run one player in the real Safari (through safaridriver, WebDriver) and write the same JSON trace as run.js.

Playwright's WebKit build has no HLS Interstitials support (it plays the primary only and requests no asset), so Apple's own interstitial player is reached only through Safari itself.
Safari's WebDriver gives no network log; requests come from the server-side record that matrix.py attaches.

usage: python3 run_safari.py <player> <src> <seconds> <out.json> [actions-json]
Needs: macOS Safari, `sudo safaridriver --enable` once, and the selenium package (pip install selenium==4.27.1).
"""
import json, signal, sys, time
from datetime import datetime, timezone
from urllib.parse import quote

from selenium import webdriver

player, src, secs, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
act = sys.argv[5] if len(sys.argv) > 5 else None
url = f'http://localhost:8000/player.html?p={player}&src={quote(src, safe="")}' + (f'&act={quote(act, safe="")}' if act else '')
def _timeout(*_):
    raise TimeoutError('run_safari watchdog: run exceeded its length plus 60 s')


signal.signal(signal.SIGALRM, _timeout)
signal.alarm(int(secs) + 60)       # a hung run would leave its session paired and break all later runs
d = webdriver.Safari()
try:
    d.set_page_load_timeout(30)
    d.set_script_timeout(10)
    t0 = time.time()
    d.get(url)
    samples, end = [], t0 + secs
    while time.time() < end:
        time.sleep(0.5)
        try:
            s = d.execute_script('return window.__sample ? window.__sample() : null')
            if s:
                s.update({'t': int((time.time() - t0) * 1000), 'wall': datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')})
                samples.append(s)
        except Exception:
            pass
    ev = d.execute_script('return window.__ev') or []
    ua = d.execute_script('return navigator.userAgent')
    caps = d.capabilities
    mse = d.execute_script("""return {mse: !!window.MediaSource, mms: !!window.ManagedMediaSource,
        nativeHls: document.createElement('video').canPlayType('application/vnd.apple.mpegurl')}""")
    rec = {'player': player, 'src': src, 'act': json.loads(act) if act else [], 'secs': secs,
           'start': datetime.fromtimestamp(t0, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z'),
           'ua': ua, 'browser': {'kind': 'safari', 'version': caps.get('browserVersion')}, 'mse': mse,
           'events': ev, 'samples': samples, 'net': [], 'bodies': [], 'console': []}
    json.dump(rec, open(out, 'w'))
finally:
    signal.alarm(20)
    d.quit()
    signal.alarm(0)
