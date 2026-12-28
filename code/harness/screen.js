// What the browser composites, read from a screenshot: the colour of the top-left cell (the same cell player.html reads
// from the video elements) and a hash of the whole picture. The test media burn their media time into every frame, so two
// samples with the same hash show a still picture, whatever the player reports.
const zlib = require('zlib'), crypto = require('crypto');

function decode(png) {          // 8-bit RGB or RGBA, not interlaced: what Chromium and WebKit write
  let p = 8, w, h, ch; const idat = [];
  while (p < png.length) {
    const n = png.readUInt32BE(p), type = png.toString('ascii', p + 4, p + 8), d = png.subarray(p + 8, p + 8 + n);
    if (type === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); ch = {2: 3, 6: 4}[d[9]]; if (d[8] !== 8 || !ch || d[12]) throw new Error('PNG format'); }
    if (type === 'IDAT') idat.push(d);
    p += 12 + n;
  }
  const raw = zlib.inflateSync(Buffer.concat(idat)), stride = w * ch, out = Buffer.alloc(stride * h);
  for (let y = 0; y < h; y++) {
    const f = raw[y * (stride + 1)], src = y * (stride + 1) + 1, dst = y * stride;
    for (let x = 0; x < stride; x++) {
      const a = x >= ch ? out[dst + x - ch] : 0, b = y ? out[dst - stride + x] : 0, c = x >= ch && y ? out[dst - stride + x - ch] : 0;
      let v = raw[src + x];
      if (f === 1) v += a; else if (f === 2) v += b; else if (f === 3) v += (a + b) >> 1;
      else if (f === 4) { const q = a + b - c, pa = Math.abs(q - a), pb = Math.abs(q - b), pc = Math.abs(q - c); v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
      out[dst + x] = v & 255;
    }
  }
  return {w, h, ch, out};
}

function screen(png) {
  const {w, ch, out} = decode(png), i = 20 * w * ch + 20 * ch;
  return {c: [out[i], out[i + 1], out[i + 2]], h: crypto.createHash('md5').update(out).digest('hex').slice(0, 10)};
}
module.exports = {screen};
