#!/usr/bin/env python3
"""app/map3d.html from 3d/real.html at commit 53cd8e9 (the bright 写实 version the prototype map was captured from; e40410f re-lit it darker).
Changes: the camera pivots on the user's home (一渡新新小镇), so the home stays fixed at the centre of the screen
while the map rotates (1 finger) and zooms (pinch / wheel). Panning is turned off. Idle spin is off.
The parent page can send {type:'home'} to fly back to the start view.
usage: python3 app/build_map.py [path/to/3d/real.html]"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '3d', 'real.html')
s = open(src, encoding='utf-8').read()

LON0, LAT0, KX, KY = 115.6785, 39.595, 85780.96, 110540.0       # crop centre and metres per degree used by 3d/build_3d.py
HOME_LL = (115.68151, 39.59014)                                   # 一渡新新小镇 1期
hx, hz = round((HOME_LL[0] - LON0) * KX, 1), round(-(HOME_LL[1] - LAT0) * KY, 1)

def R(a, b):
    global s
    assert a in s, a[:70]
    s = s.replace(a, b, 1)

R("const SPIN = Q.get('spin') !== '0'", "const SPIN = Q.get('spin') === '1'")
R("const homeDist = () => 3600 * clamp(1.65 / (innerWidth / Math.max(1, innerHeight)), 1, 3.6);",
  "const homeDist = () => 1550 * clamp(.62 / (innerWidth / Math.max(1, innerHeight)), .8, 1.6);")
R("const HOME = { tx: 60, tz: 40, yaw: .72, pitch: .64, dist: homeDist() };",
  f"const HOME = {{ tx: {hx}, tz: {hz}, yaw: .72, pitch: .9, dist: homeDist() }};")
R("const LIM = { d0: 160, d1: 16000, p0: .14, p1: 1.42, r: 1050 };",
  "const LIM = { d0: 140, d1: 5200, p0: .32, p1: 1.42, r: 1050 };")
# pivot locked on the home: no panning at all
R("const r = Math.hypot(CAM.tx, CAM.tz); if (r > LIM.r) { CAM.tx *= LIM.r / r; CAM.tz *= LIM.r / r; } }",
  "CAM.tx = HOME.tx; CAM.tz = HOME.tz; }")
R("function pan(dx, dy) {", "function pan(dx, dy) { return;")
R("mode = ptr.size >= 2 ? 'two' : (e.button === 2 || e.button === 1 || e.shiftKey) ? 'pan' : 'rot';",
  "mode = ptr.size >= 2 ? 'two' : 'rot';")
# messages from the app shell
R("let goal = null;",
  "let goal = null;\naddEventListener('message', e => { const m = e.data || {}; if (m.type === 'home') { goal = Object.assign({}, HOME); lastInput = now(); } });")

# ---- observation pins that live on the map (rotate / zoom with it). The app sends {type:'pins', list:[{id,c,h,wait}]};
# each pin gets a spot on land 45–110 m from the home, clear of the river and of the other pins. Tapping one posts {type:'pinTap', id}.
R("// test hook", r"""// ------------------------------------------------------------------ observation pins
(() => { const st = document.createElement('style'); st.textContent = `
#pins{position:fixed;inset:0;pointer-events:none;z-index:5}
.mp{position:absolute;left:0;top:0;width:0;height:0;will-change:transform}
.mp .d{position:absolute;left:-9px;top:-9px;width:18px;height:18px;border-radius:50%;background:var(--c);pointer-events:auto;cursor:pointer;
  box-shadow:0 0 0 2.5px #fff,0 4px 10px rgba(20,30,25,.35);transform:scale(0);transition:transform .7s cubic-bezier(.34,1.56,.64,1)}
.mp.wait .d{background:#fff;box-shadow:inset 0 0 0 3.5px var(--c),0 0 0 1.5px #fff,0 4px 10px rgba(20,30,25,.3)}
.mp .d::after{content:'';position:absolute;inset:-12px;border-radius:50%}
.mp .h{position:absolute;left:-22px;top:-22px;width:44px;height:44px;border-radius:50%;background:radial-gradient(circle,var(--h),transparent 70%);
  opacity:0;transition:opacity .8s;animation:mpB 3s ease-in-out infinite}
.mp .r{position:absolute;left:-9px;top:-9px;width:18px;height:18px;border-radius:50%;border:1.5px solid var(--c);opacity:0}
.mp.on .d{transform:scale(1)} .mp.on .h{opacity:.8} .mp.on .r{animation:mpR 1.1s ease-out .15s}
.mp .d:active{transform:scale(.88)}
@keyframes mpB{50%{transform:scale(1.3);opacity:.4}}
@keyframes mpR{0%{opacity:.9;transform:scale(1)}100%{opacity:0;transform:scale(3.2)}}`; document.head.appendChild(st); })();
const pinLayer = document.createElement('div'); pinLayer.id = 'pins'; document.body.appendChild(pinLayer);
const PINS = new Map();
function pinSpot(id) {
  const H0 = hAt(HOME.tx, HOME.tz), used = [...PINS.values()].filter(p => p.x !== undefined);
  for (let ring = 0; ring < 6; ring++) for (let a = 0; a < 18; a++) {
    const r = 48 + ring * 13, ang = -2.2 + id * 2.1 + ring * .5 + (a % 2 ? 1 : -1) * Math.ceil(a / 2) * .349;   // fan out from a base direction per pin
    const x = HOME.tx + Math.cos(ang) * r, z = HOME.tz + Math.sin(ang) * r;
    if (mAt(x, z, 0) > .15 || mAt(x + 6, z, 0) > .15 || mAt(x, z + 6, 0) > .15) continue;     // not in or at the edge of the river
    if (hAt(x, z) < H0 - 4) continue;
    if (used.some(p => Math.hypot(p.x - x, p.z - z) < 26)) continue;
    return [x, z];
  }
  return [HOME.tx - 55, HOME.tz - 20];
}
function seedSpot(n) {
  const want = [-2.5, -.55, 1.35][(n - 1) % 3], best = [1e9, 0, 0];
  for (const [x, z] of DATA.houses) { const dx = x - HOME.tx, dz = z - HOME.tz, d = Math.hypot(dx, dz);
    if (d < 200 || d > 650 || mAt(x, z, 0) > .1) continue;
    let da = Math.atan2(dz, dx) - want; da = Math.abs(Math.atan2(Math.sin(da), Math.cos(da)));
    const sc = da * 300 + Math.abs(d - 380) * .3; if (sc < best[0]) best.splice(0, 3, sc, x, z); }
  return best[0] < 1e9 ? [best[1] + 7, best[2] + 7] : pinSpot(n + 10);
}
function setPins(list) {
  for (const o of list) {
    let p = PINS.get(o.id);
    if (!p) { const el = document.createElement('div'); el.className = 'mp'; el.innerHTML = '<i class="h"></i><i class="r"></i><i class="d"></i>';
      const d = el.querySelector('.d'); d.addEventListener('pointerdown', e => e.stopPropagation());
      d.addEventListener('click', e => { e.stopPropagation(); parent.postMessage({ type: 'pinTap', id: o.id }, '*'); });
      pinLayer.appendChild(el); p = { el }; PINS.set(o.id, p); }
    p.seed = o.seed || 0; p.el.style.setProperty('--c', o.c); p.el.style.setProperty('--h', o.h); p.el.classList.toggle('wait', !!o.wait);
  }
}
function placePins(VP) {
  const w = innerWidth, h = innerHeight;
  for (const [id, p] of PINS) {
    if (p.x === undefined) { [p.x, p.z] = p.seed ? seedSpot(p.seed) : pinSpot(id); requestAnimationFrame(() => requestAnimationFrame(() => p.el.classList.add('on'))); }
    const y = hAt(p.x, p.z) + 1.5;
    const cx = VP[0] * p.x + VP[4] * y + VP[8] * p.z + VP[12], cy = VP[1] * p.x + VP[5] * y + VP[9] * p.z + VP[13], cw = VP[3] * p.x + VP[7] * y + VP[11] * p.z + VP[15];
    if (cw <= 0) { p.el.style.display = 'none'; continue; }
    p.el.style.display = ''; p.el.style.transform = `translate(${((cx / cw + 1) / 2 * w).toFixed(1)}px, ${((1 - cy / cw) / 2 * h).toFixed(1)}px)`;
  }
}
addEventListener('message', e => { const m = e.data || {}; if (m.type === 'pins') setPins(m.list || []); });
// test hook""")
R("  gl.viewport(0, 0, W, Hh); gl.clearColor(0, 0, 0, 0);", "  placePins(VP);\n  gl.viewport(0, 0, W, Hh); gl.clearColor(0, 0, 0, 0);")

# ---- ?focus=school: the shelter page (03-1). Pivot on 集贤小学 instead of the home, and draw the walking route
# (OSM + DEM route from v2/ui/route_data.json) as a line on the ground, with a marker at each end.
RD = json.load(open(os.path.join(HERE, '..', 'v2', 'ui', 'route_data.json'), encoding='utf-8'))
to_xz = lambda p: [round((p[0] - LON0) * KX, 1), round(-(p[1] - LAT0) * KY, 1)]
RT = {k: {'pt': to_xz(v['pt']), 'path': [to_xz(p) for p in v['path']]} for k, v in RD['shelters'].items()}
R("addEventListener('message', e => { const m = e.data || {}; if (m.type === 'pins')", f"""const RT = {json.dumps(RT)};
let FOCUS = RT[Q.get('focus')] ? Q.get('focus') : null, SCH = null, ROUTE = null;
function setFocus(k, fly) {{ if (!RT[k]) return; FOCUS = k; SCH = RT[k].pt; ROUTE = RT[k].path;
  HOME.tx = (SCH[0] * 2 + {hx}) / 3; HOME.tz = (SCH[1] * 2 + {hz}) / 3;
  HOME.dist = 700 + Math.hypot(SCH[0] - {hx}, SCH[1] - {hz}) * .45; HOME.pitch = .92; HOME.yaw = .35;
  if (fly) {{ goal = Object.assign({{}}, HOME); lastInput = now(); }} else {{ CAM.tx = HOME.tx; CAM.tz = HOME.tz; }} }}
if (FOCUS) setFocus(FOCUS, false);
addEventListener('message', e => {{ const m = e.data || {{}}; if (m.type === 'focus') setFocus(m.key, true); }});
const routeSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
routeSvg.setAttribute('style', 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:4;overflow:visible');
routeSvg.innerHTML = '<polyline id="rtC" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" opacity=".9"/>' +
  '<polyline id="rt" fill="none" stroke="#FF7A45" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="1 7"/>' +
  '<g id="rtS"><circle r="15" fill="#FF7A45" opacity=".25"/><circle r="9" fill="#FF7A45" stroke="#fff" stroke-width="3"/></g>' +
  '<g id="rtH"><circle r="6" fill="#2F6BFF" stroke="#fff" stroke-width="2.5"/></g>';
if (FOCUS) document.body.appendChild(routeSvg);
function proj(VP, x, z, lift) {{ const y = hAt(x, z) + (lift || 2);
  const cx = VP[0] * x + VP[4] * y + VP[8] * z + VP[12], cy = VP[1] * x + VP[5] * y + VP[9] * z + VP[13], cw = VP[3] * x + VP[7] * y + VP[11] * z + VP[15];
  return cw > 0 ? [(cx / cw + 1) / 2 * innerWidth, (1 - cy / cw) / 2 * innerHeight] : null; }}
function placeRoute(VP) {{ if (!FOCUS) return;
  const pts = ROUTE.map(p => proj(VP, p[0], p[1])).filter(Boolean).map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ');
  routeSvg.querySelector('#rt').setAttribute('points', pts); routeSvg.querySelector('#rtC').setAttribute('points', pts);
  const s = proj(VP, SCH[0], SCH[1], 6), h = proj(VP, ROUTE[0][0], ROUTE[0][1], 4);
  if (s) routeSvg.querySelector('#rtS').setAttribute('transform', `translate(${{s[0].toFixed(1)}} ${{s[1].toFixed(1)}})`);
  if (h) routeSvg.querySelector('#rtH').setAttribute('transform', `translate(${{h[0].toFixed(1)}} ${{h[1].toFixed(1)}})`); }}
addEventListener('message', e => {{ const m = e.data || {{}}; if (m.type === 'pins')""")
R("  placePins(VP);\n", "  placePins(VP); placeRoute(VP);\n")
# ---- pause / resume from the app ({type:'run', on}) so a covered map stops drawing; ?paused=1 draws a few frames then waits
R("function frame() {\n", """let RUN = Q.get('paused') !== '1', LIVE = true, WARM = 0;
addEventListener('message', e => { const m = e.data || {}; if (m.type === 'run') { RUN = !!m.on; WARM = 0; if (RUN && !LIVE) { LIVE = true; tl = now(); requestAnimationFrame(frame); } } });
function frame() {
  if (!RUN && ++WARM > 4) { LIVE = false; return; }
""")
out = os.path.join(HERE, 'map3d.html')
open(out, 'w', encoding='utf-8').write(s)
print('wrote', out, len(s), 'home xz', hx, hz)
