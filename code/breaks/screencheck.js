// What a viewer sees while Shaka plays a guided ad: the page is filmed, and the coded top row of every filmed picture is decoded.
// Program frames that the page reports during the ad (page.html) lie behind the ad element unless they show up here.
// usage: node screencheck.js <port> <out.json> <secs> <id>=<proto>:<spec> ...     NODE_PATH holds playwright
const {chromium} = require('playwright'), fs = require('fs'); const [port, out, secs, ...jobs] = process.argv.slice(2), base = `http://localhost:${port}`;
async function one(j) {
  const [, id, proto, spec] = j.match(/^(\w+)=(\w+):(.*)$/), b = await chromium.launch({args: ['--autoplay-policy=no-user-gesture-required']}), pg = await b.newPage({viewport: {width: 640, height: 360}});
  const dec = await b.newPage(), cdp = await pg.context().newCDPSession(pg), shots = [];
  cdp.on('Page.screencastFrame', e => { shots.push([e.metadata.timestamp, e.data]); cdp.send('Page.screencastFrameAck', {sessionId: e.sessionId}).catch(() => {}); });
  const sid = `screen_${id}_${Date.now()}`; await pg.goto(`${base}/page?p=shaka&src=${encodeURIComponent(`${base}/s/${sid}/${spec}/${proto === 'dash' ? 'main.mpd' : 'master.m3u8'}`)}`);
  const t0 = Date.now() / 1000 - await pg.evaluate(() => now()) / 1000; await pg.waitForTimeout(40000);
  await cdp.send('Page.startScreencast', {format: 'png', everyNthFrame: 1}); await pg.waitForTimeout((secs - 40) * 1000); await cdp.send('Page.stopScreencast');
  const F = await pg.evaluate(() => F), seen = [];
  for (const [t, d] of shots) seen.push([+(t - t0).toFixed(3), ...await dec.evaluate(async d => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = 640; c.height = 1; const x = c.getContext('2d'); x.drawImage(i, 0, 20, 640, 1, 0, 0, 640, 1);
    const p = x.getImageData(0, 0, 640, 1).data, b = []; for (let k = 0; k < 20; k++) b.push(p[(k * 32 + 16) * 4] > 128 ? 1 : 0); if (b[0] !== 1 || b[1] !== 0 || b.slice(2, 19).reduce((a, c) => a + c, 0) % 2 !== b[19]) return [-1, 0]; const n = a => a.reduce((s, c) => s * 2 + c, 0); return [n(b.slice(2, 5)), n(b.slice(5, 19))]; }, d)]);
  await b.close();
  const between = L => { const ad = L.filter(x => x[1] > 0).map(x => x[0]); return L.filter(x => x[1] === 0 && x[0] > ad[0] && x[0] < ad[ad.length - 1]); };
  return {id, proto, spec, filmed: seen.length, program_frames_reported_during_ad: between(F.filter(x => x[2]).map(x => [x[0] / 1000, x[3], x[4]])), program_pictures_seen_during_ad: between(seen), seen};
}
Promise.all(jobs.map(one)).then(r => { fs.writeFileSync(out, JSON.stringify(r)); for (const x of r) console.log(x.id, 'pictures filmed', x.filmed, '| program frames reported during the ad', x.program_frames_reported_during_ad.length, '| seen', x.program_pictures_seen_during_ad.length, x.program_pictures_seen_during_ad.slice(0, 3)); });
