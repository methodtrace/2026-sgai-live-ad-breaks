// usage: node run.js <plan.json> <outdir> <workers> <port>     plan: [{id, player, proto, spec, secs}]; NODE_PATH holds playwright  (skips runs already in outdir)
const {chromium} = require('playwright'), fs = require('fs'); const [plan, out, w, port] = process.argv.slice(2);
const jobs = JSON.parse(fs.readFileSync(plan)); fs.mkdirSync(out, {recursive: true}); const base = `http://localhost:${port}`;
async function one(j) {
  if (fs.existsSync(`${out}/${j.id.replace(/[^\w.-]/g, '_')}.json`)) return;
  const b = await chromium.launch({executablePath: process.env.PW_EXEC || undefined, args: ['--autoplay-policy=no-user-gesture-required']});
  try {
    const sid = j.id.replace(/[^\w-]/g, '_') + '-' + Date.now(), pg = await b.newPage({viewport: {width: 640, height: 360}});
    const src = `${base}/s/${sid}/${j.spec}/${j.proto === 'dash' ? 'main.mpd' : 'master.m3u8'}`;
    await pg.goto(`${base}/page?p=${j.player}&src=${encodeURIComponent(src)}`); await pg.waitForTimeout(j.secs * 1000);
    const r = await pg.evaluate(() => ({F, E, V: window.V})); r.server = await (await fetch(`${base}/log/${sid}`)).json();
    fs.writeFileSync(`${out}/${j.id.replace(/[^\w.-]/g, '_')}.json`, JSON.stringify(Object.assign({job: j}, r))); console.log('ok', j.id);
  } catch (e) { console.log('FAILED', j.id, String(e).slice(0, 200)); } finally { await b.close(); }
}
(async () => { await Promise.all(Array.from({length: +w}, async () => { while (jobs.length) await one(jobs.shift()); })); })();
