// Run one player against one stream in headless Chromium and write a JSON trace.
// usage: node run.js <player> <src> <seconds> <out.json>
const pw = require('playwright'); const fs = require('fs'); const {screen} = require('./screen.js');
// SGAIC_SHOTS=DIR also keeps every screenshot as a PNG
// SGAIC_BROWSER: chromium (Playwright's build, default), chrome (installed Google Chrome), msedge, webkit, firefox
// SGAIC_HEADED=1 shows the window; SGAIC_CONSOLE_ALL=1 keeps every console line (capped), not only errors and warnings
const BROWSER = process.env.SGAIC_BROWSER || 'chromium';
const [player, src, secs, out, act] = process.argv.slice(2);
(async () => {
  const engine = ['webkit', 'firefox'].includes(BROWSER) ? pw[BROWSER] : pw.chromium;
  const opts = {headless: !process.env.SGAIC_HEADED}; if (process.env.PW_EXEC) opts.executablePath = process.env.PW_EXEC;
  if (engine === pw.chromium) { opts.args = ['--autoplay-policy=no-user-gesture-required']; if (['chrome', 'msedge'].includes(BROWSER)) opts.channel = BROWSER; }
  const b = await engine.launch(opts);
  const page = await b.newPage(); const t0 = Date.now(); const net = [];
  page.on('request', r => net.push({t: Date.now() - t0, url: r.url(), ev: 'req'}));
  page.on('requestfailed', r => net.push({t: Date.now() - t0, url: r.url(), ev: 'fail', err: r.failure() && r.failure().errorText}));
  const bodies = [];
  page.on('response', async r => { net.push({t: Date.now() - t0, url: r.url(), ev: 'resp', status: r.status()}); if (/\.mpd|\.m3u8|\/sgai\/ads|\.json(\?|$)/.test(r.url()) && !/node_modules/.test(r.url())) { try { bodies.push({t: Date.now() - t0, url: r.url(), status: r.status(), body: (await r.text()).slice(0, 20000)}); } catch (e) {} } });
  // Livesim2's MPDs name time.akamai.com for UTCTiming; answer it here from the local clock, which is also Livesim2's
  await page.route('https://time.akamai.com/**', x => x.fulfill({status: 200, contentType: 'text/plain', headers: {'access-control-allow-origin': '*'}, body: new Date().toISOString()}));
  const console_ = []; page.on('console', m => { if ((process.env.SGAIC_CONSOLE_ALL || /error|warn/i.test(m.type())) && console_.length < 20000) console_.push({t: Date.now() - t0, type: m.type(), text: m.text().slice(0, 500)}); });
  page.on('pageerror', e => console_.push({t: Date.now() - t0, type: 'pageerror', text: String(e).slice(0, 500)}));
  // SGAIC_SHAKA_SINGLE=1: no ad container for Shaka, so ads play in the content's own video element
  // SGAIC_LIB_HLSJS, SGAIC_LIB_SHAKA: another installed copy of the player, a folder name under node_modules
  const LIB = player.startsWith('hlsjs') ? process.env.SGAIC_LIB_HLSJS : player === 'shaka' ? process.env.SGAIC_LIB_SHAKA : '';
  const url = 'http://localhost:8000/player.html?' + (process.env.SGAIC_DEBUG && player.startsWith('hlsjs') ? 'debug=1&' : '') + (process.env.SGAIC_AUTOPLAY ? 'autoplay=1&' : '') + (LIB ? 'lib=' + LIB + '&' : '') + (process.env.SGAIC_SHAKA_SINGLE && player === 'shaka' ? 'single=1&' : '') + 'p=' + player + '&src=' + encodeURIComponent(src) + (act ? '&act=' + encodeURIComponent(act) : '');
  const SHOTS = process.env.SGAIC_SHOTS; if (SHOTS) fs.mkdirSync(SHOTS, {recursive: true});
  await page.goto(url); const samples = [];
  const CLIP = await page.evaluate(() => { const b = document.getElementById('wrap').getBoundingClientRect(); return {x: b.x, y: b.y, width: 640, height: 360}; });
  const end = t0 + (+secs) * 1000;
  while (Date.now() < end) { await page.waitForTimeout(500); try {
    const s = {t: Date.now() - t0, wall: new Date().toISOString(), ...(await page.evaluate(() => window.__sample()))};
    try { const png = await page.screenshot({clip: CLIP}); s.scr = screen(png); if (SHOTS) fs.writeFileSync(`${SHOTS}/${String(s.t).padStart(6, '0')}.png`, png); } catch (e) { s.scr = {err: String(e).slice(0, 80)}; }
    samples.push(s);
  } catch (e) {} }
  const ev = await page.evaluate(() => window.__ev);
  fs.writeFileSync(out, JSON.stringify({player, src, act: act ? JSON.parse(act) : [], secs: +secs, start: new Date(t0).toISOString(), ua: await page.evaluate(() => navigator.userAgent), browser: {kind: BROWSER, version: b.version()}, mse: await page.evaluate(() => ({mse: !!window.MediaSource, mms: !!window.ManagedMediaSource, avc: !!(window.MediaSource && MediaSource.isTypeSupported('video/mp4; codecs="avc1.64001e"')), aac: !!(window.MediaSource && MediaSource.isTypeSupported('audio/mp4; codecs="mp4a.40.2"')), nativeHls: document.createElement('video').canPlayType('application/vnd.apple.mpegurl')})), events: ev, samples, net: net.filter(n => !/node_modules|player\.html/.test(n.url)), bodies: bodies.slice(0, 600), console: console_}, null, 1));
  await b.close();
})();
