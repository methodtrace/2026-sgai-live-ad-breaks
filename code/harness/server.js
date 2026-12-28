// Static server for the harness pages and player builds (node_modules), plus a request log endpoint.
const http = require('http'), fs = require('fs'), path = require('path');
const root = __dirname, port = +(process.env.HARNESS_PORT || 8000);
const types = {'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.json':'application/json','.map':'application/json','.m3u8':'application/vnd.apple.mpegurl','.mpd':'application/dash+xml','.mp4':'video/mp4','.m4s':'video/iso.segment'};
http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  let p = path.normalize(path.join(root, decodeURIComponent(u.pathname)));
  if (!p.startsWith(root)) { res.writeHead(403); return res.end(); }
  fs.stat(p, (e, st) => {
    if (e || !st.isFile()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, {'Content-Type': types[path.extname(p)] || 'application/octet-stream', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store'});
    fs.createReadStream(p).pipe(res);
  });
}).listen(port, () => console.log('harness on ' + port));
