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
  "const homeDist = () => 820 * clamp(.62 / (innerWidth / Math.max(1, innerHeight)), .8, 1.6);")
R("const HOME = { tx: 60, tz: 40, yaw: .72, pitch: .64, dist: homeDist() };",
  f"const HOME = {{ tx: {hx}, tz: {hz}, yaw: .72, pitch: .78, dist: homeDist() }};")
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
out = os.path.join(HERE, 'map3d.html')
open(out, 'w', encoding='utf-8').write(s)
print('wrote', out, len(s), 'home xz', hx, hz)
