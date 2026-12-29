// A pretend Home Assistant with the add-on behind it, for timing and testing how the app starts. Made-up data only.
// Usage: node mock-ha.js <port> <dir with cert.pem and key.pem>     Control: GET /ctl?old=1&version=2&down=1…
const https = require('https'), fs = require('fs'), crypto = require('crypto'), zlib = require('zlib'), { WebSocketServer } = require('ws');
const [port, dir] = [+process.argv[2], process.argv[3]];
const ctl = { old: '', version: '1', down: '', path: 'first', token: 'test-token', kill: '' };
const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
const noise = (n, seed) => { let s = '', h = seed; while (s.length < n) { h = sha(h); s += h; } return s.slice(0, n); };
const sessions = new Set();
let log = [];

// About as big as the real page and pictures.
const pictures = Object.fromEntries([...Array(60)].map((_, i) => [`img/p${i}.png`, Buffer.from(noise(50000, 'p' + i), 'hex')]));
const oldPage = () => `<!DOCTYPE html><title>t</title><img src="img/p1.png"><script>/*${noise(110000, 'x')}*/
(async()=>{const ping=await(await fetch('api/ping')).json();const s=await(await fetch('api/state')).json();
document.title=s.n;requestAnimationFrame(()=>requestAnimationFrame(()=>{console.log('BF shown');console.log('BF fresh '+s.n)}))})()</script>`;
const newPage = () => `<!DOCTYPE html><title>t</title><img src="img/p1.png"><script>/*${noise(110000, 'x')}*/
const say=(m)=>console.log('BF '+m),phone=window.BabyApp&&BabyApp.saved?BabyApp:null;let link=phone?phone.link():'online',wait=[];
window.babyBusy=()=>false;window.babyLink=(s)=>{if(s!==link)say('link '+s);link=s;if(s==='online'){wait.forEach((f)=>f());wait=[]}};
const get=async(p,again)=>{if(link!=='online')await new Promise((f)=>wait.push(f));const r=await fetch('api/'+p);
if(r.status===401&&phone&&!again){link='connecting';phone.expired();return get(p,true)}return r.json()};
document.addEventListener('visibilitychange',()=>{if(!document.hidden)get('state').then((s)=>say('again '+s.n))});
if(link!=='online'){const l=document.createElement('link');l.rel='preconnect';l.href=location.origin;document.head.append(l)}
(async()=>{say('page v${ctl.version} link '+link);const old=phone&&phone.saved();if(old)requestAnimationFrame(()=>requestAnimationFrame(()=>say('shown '+document.images[0].naturalWidth)));
const [,s]=await Promise.all([get('ping'),get('state')]);if(phone)phone.save(JSON.stringify(s));requestAnimationFrame(()=>requestAnimationFrame(()=>{if(!old)say('shown');say('fresh '+s.n)}))})()</script>`;
const files = () => ({ 'index.html': Buffer.from(newPage()), ...pictures });
let n = 0;

const server = https.createServer({ cert: fs.readFileSync(dir + '/cert.pem'), key: fs.readFileSync(dir + '/key.pem') }, (req, res) => {
  const u = new URL(req.url, 'https://x');
  if (u.pathname === '/ctl') {
    for (const [k, v] of u.searchParams) ctl[k] = v;
    if (ctl.kill) { sessions.clear(); ctl.kill = ''; }
    const out = JSON.stringify(log); log = [];
    return res.end(out);
  }
  if (ctl.down) return req.socket.destroy();
  const m = /^\/api\/hassio_ingress\/([^/]+)\/(.*)$/.exec(u.pathname);
  const send = (code, body, type, head = {}) => {
    log.push(`${code} ${m ? m[2] || 'page' : u.pathname}`);
    if (/text|json/.test(type) && /gzip/.test(req.headers['accept-encoding'] || '')) { body = zlib.gzipSync(body); head['Content-Encoding'] = 'gzip'; }
    res.writeHead(code, { 'Content-Type': type, 'Content-Length': body.length, ...head }); res.end(body);
  };
  if (!m) return send(404, 'no', 'text/plain');
  if (!sessions.has((/ingress_session=(\w+)/.exec(req.headers.cookie || '') || [])[1])) return send(401, '401', 'text/plain');
  if (m[1] !== ctl.path) return send(503, '503', 'text/plain');
  const f = m[2] || 'index.html';
  if (f === 'api/ping') return send(200, '{"ok":true,"ingress":true}', 'application/json');
  if (f === 'api/state') return send(200, JSON.stringify({ n: ++n, pad: noise(6000, 's') }), 'application/json');
  if (ctl.old) {
    if (f === 'index.html') return send(200, oldPage(), 'text/html', { 'Cache-Control': 'no-store' });
    return pictures[f] ? send(200, pictures[f], 'image/png', { 'Cache-Control': 'max-age=86400' }) : send(404, 'no', 'text/plain');
  }
  const all = files();
  if (f === 'assets.json') all[f] = Buffer.from(JSON.stringify({ files: Object.fromEntries(Object.entries(all).map(([k, b]) => [k, sha(b)])) }));
  if (!all[f]) return send(404, 'no', 'text/plain');
  const etag = `"${sha(all[f]).slice(0, 20)}"`;
  if (req.headers['if-none-match'] === etag) { log.push('304 ' + f); res.writeHead(304, { ETag: etag }); return res.end(); }
  send(200, all[f], f.endsWith('png') ? 'image/png' : f.endsWith('json') ? 'application/json' : 'text/html', { ETag: etag, 'Cache-Control': 'no-cache' });
});
const wss = new WebSocketServer({ noServer: true });
server.on('upgrade', (req, sock, head) => {
  if (ctl.down) return sock.destroy();
  wss.handleUpgrade(req, sock, head, (ws) => {
    const say = (o) => ws.send(JSON.stringify(o));
    say({ type: 'auth_required' });
    ws.on('message', (d) => {
      const o = JSON.parse(d);
      if (o.type === 'auth') { if (o.access_token === ctl.token) return say({ type: 'auth_ok' }); log.push('login refused'); return say({ type: 'auth_invalid' }); }
      log.push('login ' + o.type.split('/').pop());
      if (o.type.endsWith('/session')) { const s = crypto.randomBytes(16).toString('hex'); sessions.add(s); return say({ id: o.id, type: 'result', success: true, result: { session: s } }); }
      if (o.type.endsWith('/info')) return say({ id: o.id, type: 'result', success: true, result: { ingress_url: `/api/hassio_ingress/${ctl.path}/` } });
      if (o.type.endsWith('/validate_session')) return say({ id: o.id, type: 'result', success: sessions.has(o.session), result: {}, error: { code: 'x', message: 'no' } });
    });
  });
});
server.listen(port, () => console.log('mock ready'));
