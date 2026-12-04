// Static server for the composition (root = the video project folder that holds comp/ and tools/).
// Used by render.mjs; run standalone for preview:  node tools/serve.mjs [port]  → open /comp/index.html?play=1
import http from 'node:http';
import { createReadStream, statSync } from 'node:fs';
import { resolve, extname, sep, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
  '.svg': 'image/svg+xml', '.ttf': 'font/ttf', '.woff2': 'font/woff2', '.woff': 'font/woff', '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg', '.mp4': 'video/mp4', '.map': 'application/json' };

export function startServer(port = 0, root = ROOT) {
  const server = http.createServer((req, res) => {
    const p = resolve(root, '.' + decodeURIComponent(new URL(req.url, 'http://x').pathname));
    if (p !== root && !p.startsWith(root + sep)) { res.writeHead(403).end(); return; }
    let st; try { st = statSync(p); } catch { res.writeHead(404).end('not found'); return; }
    if (!st.isFile()) { res.writeHead(404).end('not a file'); return; }
    res.writeHead(200, { 'content-type': TYPES[extname(p).toLowerCase()] || 'application/octet-stream',
      'content-length': st.size, 'cache-control': 'no-cache' });
    createReadStream(p).pipe(res);
  });
  return new Promise((ok) => server.listen(port, '127.0.0.1', () => ok({ server, port: server.address().port })));
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const { port } = await startServer(Number(process.argv[2] || 8765));
  console.log(`serving ${ROOT}\n  preview: http://127.0.0.1:${port}/comp/index.html?play=1\n  frame:   http://127.0.0.1:${port}/comp/index.html?f=450`);
}
