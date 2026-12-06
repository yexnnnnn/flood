#!/usr/bin/env python3
"""GIS figures for the booklet, from real data only (pure Python, no numpy):
  DEM    /projects/sandbox/_main/output_hh.asc  (1 arc-second, WGS84)
  OSM    /projects/sandbox/_main/shenjia_an_4km_osm.geojson
  routes v2/ui/route_data.json (OSM roads + DEM)
Writes booklet/gis/*.svg and hillshade.png; numbers used in the text go to gis/stats.json."""
import json, math, os, struct, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'gis'); os.makedirs(OUT, exist_ok=True)
MAIN = '/projects/sandbox/_main'
G = json.load(open(f'{MAIN}/shenjia_an_4km_osm.geojson'))
R = json.load(open(os.path.join(HERE, '..', 'v2', 'ui', 'route_data.json')))
SH = R['shelters']; HOME = (115.68151, 39.59014)
NAME = {'school': '集贤小学', 'village': '村委会', 'fire': '防火站'}
COL = {'school': '#E8431F', 'village': '#C98A00', 'fire': '#7B52C9'}

# ---------------------------------------------------------------- DEM
L = open(f'{MAIN}/output_hh.asc').read().split('\n')
NH = next(i for i, l in enumerate(L) if not l.split()[0][0].isalpha())
hd = {l.split()[0].lower(): float(l.split()[1]) for l in L[:NH]}
NC, NR, X0, Y0, CS = int(hd['ncols']), int(hd['nrows']), hd['xllcorner'], hd['yllcorner'], hd['cellsize']
_v = [float(t) for l in L[NH:] for t in l.split()]
Z = [_v[i * NC:(i + 1) * NC] for i in range(NR)]
assert len(_v) >= NC * NR, (len(_v), NC * NR)
X1, Y1 = X0 + NC * CS, Y0 + NR * CS
KX = math.cos(math.radians((Y0 + Y1) / 2)) * 111320; KY = 110540
def zat(lon, lat):
    c = (lon - X0) / CS - .5; r = (Y1 - lat) / CS - .5
    c = min(max(c, 0), NC - 1.001); r = min(max(r, 0), NR - 1.001); i, j = int(r), int(c); fr, fc = r - i, c - j
    return (Z[i][j] * (1 - fc) + Z[i][j + 1] * fc) * (1 - fr) + (Z[i + 1][j] * (1 - fc) + Z[i + 1][j + 1] * fc) * fr

def png(path, w, h, rows):
    raw = b''.join(b'\x00' + bytes(r) for r in rows)
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b''))

# hillshade x tint, upsampled 4x with bilinear height
UP = 4; W, H = NC * UP, NR * UP
zmin = min(min(r) for r in Z); zmax = max(max(r) for r in Z)
ramp = [(0, (214, 230, 206)), (.18, (226, 236, 210)), (.4, (236, 230, 205)), (.7, (222, 207, 186)), (1, (246, 243, 238))]
def tint(t):
    for (a, ca), (b, cb) in zip(ramp, ramp[1:]):
        if t <= b: u = (t - a) / (b - a); return [ca[k] + (cb[k] - ca[k]) * u for k in range(3)]
    return list(ramp[-1][1])
az, alt = math.radians(315), math.radians(42)
rows = []
for y in range(H):
    row = []
    for x in range(W):
        lon = X0 + (x + .5) / W * (X1 - X0); lat = Y1 - (y + .5) / H * (Y1 - Y0); d = CS / UP
        dzdx = (zat(lon + d, lat) - zat(lon - d, lat)) / (2 * d * KX); dzdy = (zat(lon, lat + d) - zat(lon, lat - d)) / (2 * d * KY)
        slope = math.atan(1.6 * math.hypot(dzdx, dzdy)); aspect = math.atan2(dzdy, -dzdx)
        sh = math.sin(alt) * math.cos(slope) + math.cos(alt) * math.sin(slope) * math.cos(az - aspect)
        sh = max(0, min(1, sh)); c = tint((zat(lon, lat) - zmin) / (zmax - zmin)); k = .55 + .55 * sh
        row += [max(0, min(255, int(v * k))) for v in c]
    rows.append(row)
png(f'{OUT}/hillshade.png', W, H, rows)
import base64
HILL = 'data:image/png;base64,' + base64.b64encode(open(f'{OUT}/hillshade.png', 'rb').read()).decode()

# ---------------------------------------------------------------- projection for a crop box, svg helpers
def frame(box, Wd, Ht):
    (a, b), (c, d) = box; s = min(Wd / ((c - a) * KX), Ht / ((d - b) * KY))
    ox = (Wd - (c - a) * KX * s) / 2; oy = (Ht - (d - b) * KY * s) / 2
    return (lambda lon, lat: (ox + (lon - a) * KX * s, oy + (d - lat) * KY * s)), s
def rings(g):
    t, c = g['type'], g['coordinates']
    return [c] if t == 'LineString' else c if t in ('MultiLineString', 'Polygon') else [r for p in c for r in p] if t == 'MultiPolygon' else []
def dpath(P, pts, close=False): return 'M' + ' L'.join('%.1f,%.1f' % P(*p[:2]) for p in pts) + (' Z' if close else '')
def lab(x, y, t, size=9, w=700, fill='#293D32', anchor='start'):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-family="Noto Sans SC" font-size="{size}" font-weight="{w}" fill="{fill}" paint-order="stroke" stroke="#fff" stroke-width="2.6" stroke-linejoin="round">{t}</text>'

# river geometry in metres, for distances
RIVER = []
for f in G['features']:
    p = f['properties']
    if p.get('waterway') == 'river' or p.get('natural') == 'water':
        for r in rings(f['geometry']): RIVER.append([((x - X0) * KX, (y - Y0) * KY) for x, y in r])
def d_river(lon, lat):
    px, py = (lon - X0) * KX, (lat - Y0) * KY; best = 1e9
    for r in RIVER:
        for (ax, ay), (bx, by) in zip(r, r[1:]):
            vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy or 1e-9
            t = max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L2)); best = min(best, math.hypot(ax + t * vx - px, ay + t * vy - py))
    return best

def base(box, Wd, Ht, P, s, roads=True, bld_fill=None, routes=(), places=True, hill=True):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {Wd} {Ht}" width="{Wd}" height="{Ht}">',
         f'<clipPath id="cl"><rect width="{Wd}" height="{Ht}"/></clipPath><g clip-path="url(#cl)"><rect width="{Wd}" height="{Ht}" fill="#E6EDE0"/>']
    if hill:
        x0, y0 = P(X0, Y1); x1, y1 = P(X1, Y0)
        o.append(f'<image href="{HILL}" xlink:href="{HILL}" x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" preserveAspectRatio="none"/>')
    for f in G['features']:
        p, g = f['properties'], f['geometry']
        if p.get('natural') == 'water': o += [f'<path d="{dpath(P, r, True)}" fill="#8FC8DE"/>' for r in rings(g)]
        elif p.get('waterway') in ('river', 'stream', 'ditch'): o += [f'<path d="{dpath(P, r)}" fill="none" stroke="#8FC8DE" stroke-width="{2.6 if p["waterway"] == "river" else 1}" stroke-linecap="round"/>' for r in rings(g)]
    if roads:
        for f in G['features']:
            p, g = f['properties'], f['geometry']; h = p.get('highway')
            if h: o += [f'<path d="{dpath(P, r)}" fill="none" stroke="#fff" stroke-opacity="{.95 if h in ("secondary", "tertiary", "residential", "unclassified") else .6}" stroke-width="{1.6 if h in ("secondary", "tertiary") else 1 if h in ("residential", "unclassified", "service") else .5}" stroke-linecap="round"/>' for r in rings(g)]
    for f in G['features']:
        if 'building' in f['properties']:
            fill = bld_fill(f) if bld_fill else '#9b948b'
            o += [f'<path d="{dpath(P, r, True)}" fill="{fill}" stroke="#fff" stroke-width=".3"/>' for r in rings(f['geometry'])]
    for k in routes:
        o.append(f'<path d="{dpath(P, SH[k]["path"])}" fill="none" stroke="#fff" stroke-width="4.6" stroke-linecap="round" stroke-linejoin="round"/>'
                 f'<path d="{dpath(P, SH[k]["path"])}" fill="none" stroke="{COL[k]}" stroke-width="2.4" stroke-dasharray="{"none" if k == "school" else "4 3"}" stroke-linecap="round" stroke-linejoin="round"/>')
    if places:
        for f in G['features']:
            p = f['properties']
            if f['geometry']['type'] == 'Point' and p.get('name') and p['name'] != '沈家庵村':
                x, y = P(*f['geometry']['coordinates']); o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.6" fill="#5d6b63"/>' + lab(x + 4, y + 3, p['name'], 7.5, 400, '#5d6b63'))
        f = next(f for f in G['features'] if f['properties'].get('name') == '拒马河')
        c = f['geometry']['coordinates']; mid = c[len(c) // 3]; x, y = P(*mid)
        o.append(lab(x + 6, y, '拒马河', 9, 400, '#3a86a8'))
    return o

def finish(o, P, s, Wd, Ht, keys=('school', 'village', 'fire')):
    for k in keys:
        x, y = P(*SH[k]['pt'])
        dx, dy, an = {'school': (-7, 3.4, 'end'), 'village': (7, 13, 'start'), 'fire': (7, 3.4, 'start')}[k]
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.6" fill="{COL[k]}" stroke="#fff" stroke-width="1.8"/>' + lab(x + dx, y + dy, NAME[k], 9, anchor=an))
    hx, hy = P(*HOME)
    o.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="12" fill="#2F6BFF" fill-opacity=".16"/><circle cx="{hx:.1f}" cy="{hy:.1f}" r="5" fill="#2F6BFF" stroke="#fff" stroke-width="1.8"/>' + lab(hx + 8, hy + 14, '家', 9.5, 700, '#2F6BFF'))
    L500 = 500 * s
    o.append(f'<g transform="translate(12 {Ht - 14})"><rect x="-4" y="-17" width="{L500 + 30:.1f}" height="22" rx="3" fill="#fff" fill-opacity=".75"/><path d="M0,0 H{L500:.1f} M0,-4 V0 M{L500:.1f},-4 V0" stroke="#293D32" stroke-width="1.2" fill="none"/>'
             f'<text x="0" y="-7" font-family="Inter" font-size="7.5" fill="#293D32">0</text><text x="{L500:.1f}" y="-7" text-anchor="middle" font-family="Inter" font-size="7.5" fill="#293D32">500 m</text></g>')
    o.append(f'<g transform="translate({Wd - 16} 22)"><path d="M0,-10 L5,4 L0,1 L-5,4 Z" fill="#293D32"/><text y="15" text-anchor="middle" font-family="Inter" font-size="7.5" fill="#293D32">N</text></g>')
    o.append('</g></svg>')
    return ''.join(o)

def crop(cx, cy, Wd, Ht, span_m):
    w = span_m / KX; h = span_m * Ht / Wd / KY
    return ((cx - w / 2, cy - h / 2), (cx + w / 2, cy + h / 2))

stats = {}
# 1 location map (page Why · river), 250 x 340 pt
pts = [HOME] + [tuple(SH[k]['pt']) for k in SH]
cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2; cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
W1, H1 = 250, 340; box = crop(cx, cy - .0016, W1, H1, 3000); P, s = frame(box, W1, H1)
open(f'{OUT}/map_location.svg', 'w').write(finish(base(box, W1, H1, P, s, routes=('school', 'village', 'fire')), P, s, W1, H1))

# 2 height above the nearest river point (a simple HAND-style map from the DEM)
RZ = []
CL = [[((x - X0) * KX, (y - Y0) * KY) for x, y in r] for f in G['features'] if f['properties'].get('waterway') == 'river' for r in rings(f['geometry'])]
for r in CL:
    for (ax, ay), (bx, by) in zip(r, r[1:]):
        n = max(1, int(math.hypot(bx - ax, by - ay) / 15))
        for i in range(n + 1):
            x, y = ax + (bx - ax) * i / n, ay + (by - ay) * i / n; RZ.append((x, y, zat(X0 + x / KX, Y0 + y / KY)))
GRID = {}
for x, y, z in RZ: GRID.setdefault((int(x // 150), int(y // 150)), []).append((x, y, z))
def hand(lon, lat):
    px, py = (lon - X0) * KX, (lat - Y0) * KY; gx, gy = int(px // 150), int(py // 150); best = (1e18, 0)
    for rr in range(0, 12):
        for i in range(gx - rr, gx + rr + 1):
            for j in range(gy - rr, gy + rr + 1):
                if max(abs(i - gx), abs(j - gy)) != rr: continue
                for x, y, z in GRID.get((i, j), ()):
                    d = (x - px) ** 2 + (y - py) ** 2
                    if d < best[0]: best = (d, z, x, y)
        if best[0] < (rr * 150) ** 2: break
    if len(best) < 4: return 99, 1e9
    # river level = the lowest DEM sample on the centreline within 300 m of the nearest point (30 m cells smear the banks)
    _, _, nx, ny = best; zr = min(z for (x, y, z) in RZ if (x - nx) ** 2 + (y - ny) ** 2 < 300 ** 2)
    return zat(lon, lat) - zr, math.sqrt(best[0])
bands = [(3, (229, 36, 59), '低于河面以上 3 m'), (6, (242, 140, 40), '3–6 m'), (10, (242, 201, 76), '6–10 m')]
W2, H2 = 250, 300; box2 = crop(HOME[0] - .001, HOME[1] + .003, W2, H2, 2200); P2, s2 = frame(box2, W2, H2)
(a0, b0), (c0, d0) = box2; GW, GH = 250, 300; rows2 = []; area = [0, 0, 0]
cell_m2 = ((c0 - a0) * KX / GW) * ((d0 - b0) * KY / GH)
for yy in range(GH):
    row = []
    for xx in range(GW):
        lon = a0 + (xx + .5) / GW * (c0 - a0); lat = d0 - (yy + .5) / GH * (d0 - b0); hgt, dd = hand(lon, lat)
        k2 = next((i for i, bb in enumerate(bands) if hgt < bb[0]), None)
        if k2 is None or dd > 1500: row += [255, 255, 255, 0]
        else: row += list(bands[k2][1]) + [150]; area[k2] += 1
    rows2.append(row)
def png4(path, w, h, rows):
    raw = b''.join(b'\x00' + bytes(r) for r in rows)
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b''))
png4(f'{OUT}/hand.png', GW, GH, rows2)
HAND = 'data:image/png;base64,' + base64.b64encode(open(f'{OUT}/hand.png', 'rb').read()).decode()
o = base(box2, W2, H2, P2, s2, places=False)
o.insert(3, f'<image href="{HAND}" xlink:href="{HAND}" x="0" y="0" width="{W2}" height="{H2}" preserveAspectRatio="none"/>')
hh, _ = hand(*HOME); stats['home_above_river'] = round(hh, 1)
stats['shelter_above_river'] = {k: round(hand(*SH[k]['pt'])[0], 1) for k in SH}
stats['area_ha'] = [round(a * cell_m2 / 1e4, 1) for a in area]; stats['bands'] = [[bb[0], '#%02x%02x%02x' % bb[1], bb[2]] for bb in bands]
leg = ''.join(f'<rect x="12" y="{14 + i * 13}" width="9" height="9" rx="2" fill="rgb{bb[1]}" fill-opacity=".75"/><text x="25" y="{21.5 + i * 13}" font-family="Noto Sans SC" font-size="7.5" fill="#293D32">{["比河高 0–3 m", "3–6 m", "6–10 m"][i]}</text>' for i, bb in enumerate(bands))
o.append(f'<rect x="7" y="8" width="78" height="46" rx="3" fill="#fff" fill-opacity=".8"/>{leg}')
open(f'{OUT}/map_river.svg', 'w').write(finish(o, P2, s2, W2, H2, keys=('school', 'village')))

# 3 route to 集贤小学, 270 x 250 pt
k = 'school'; pp = SH[k]['path']
cx = (min(p[0] for p in pp) + max(p[0] for p in pp)) / 2; cy = (min(p[1] for p in pp) + max(p[1] for p in pp)) / 2
W3, H3 = 270, 250; box3 = crop(cx, cy, W3, H3, 1700); P3, s3 = frame(box3, W3, H3)
o = base(box3, W3, H3, P3, s3, routes=('school',), places=False)
v = 36  # her pace: 0.6 m/s = 36 m per minute
acc = 0; nxt = 10 * v; prev = pp[0]
for p in pp[1:]:
    seg = math.hypot((p[0] - prev[0]) * KX, (p[1] - prev[1]) * KY)
    while acc + seg >= nxt:
        u = (nxt - acc) / seg; q = (prev[0] + (p[0] - prev[0]) * u, prev[1] + (p[1] - prev[1]) * u); x, y = P3(*q)
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7.5" fill="#fff"/><text x="{x:.1f}" y="{y + 2.6:.1f}" text-anchor="middle" font-family="Inter" font-size="7" font-weight="700" fill="#E8431F">{int(nxt / v)}</text>')
        nxt += 10 * v
    acc += seg; prev = p
open(f'{OUT}/map_route.svg', 'w').write(finish(o, P3, s3, W3, H3, keys=('school',)))

# 4 elevation profile along the walk, 270 x 120 pt
prof = SH[k]['profile']; D = SH[k]['dist']; W4, H4 = 270, 120
z0 = min(z for _, z in prof) - 3; z1 = max(z for _, z in prof) + 3
X = lambda m: 14 + m / D * (W4 - 28); Y = lambda z: H4 - 24 - (z - z0) / (z1 - z0) * (H4 - 50)
line = 'M' + ' L'.join(f'{X(m):.1f},{Y(z):.1f}' for m, z in prof)
o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W4} {H4}" width="{W4}" height="{H4}">',
     f'<path d="{line} L{X(D):.1f},{H4 - 24} L{X(0):.1f},{H4 - 24} Z" fill="#E8431F" fill-opacity=".12"/><path d="{line}" fill="none" stroke="#E8431F" stroke-width="1.6"/>',
     f'<line x1="14" y1="{H4 - 24}" x2="{W4 - 14}" y2="{H4 - 24}" stroke="#293D32" stroke-opacity=".35" stroke-width=".6"/>']
for t in range(0, 61, 10):
    x = X(t * v); o.append(f'<line x1="{x:.1f}" y1="{H4 - 24}" x2="{x:.1f}" y2="{H4 - 20}" stroke="#293D32" stroke-width=".6"/><text x="{x:.1f}" y="{H4 - 11}" text-anchor="middle" font-family="Inter" font-size="7" fill="#293D32">{t} 分</text>')
lm, lz = SH[k]['low']; hm, hz = SH[k]['high']
for m, z, t in ((hm, hz, f'最高 {hz:.0f} m'), (lm, lz, f'最低 {lz:.0f} m · 村中心')):
    o.append(f'<circle cx="{X(m):.1f}" cy="{Y(z):.1f}" r="2.4" fill="#E8431F"/><text x="{X(m):.1f}" y="{Y(z) - 6:.1f}" text-anchor="middle" font-family="Noto Sans SC" font-size="7.5" fill="#293D32">{t}</text>')
o.append(f'<text x="{X(0):.1f}" y="{Y(prof[0][1]) - 7:.1f}" font-family="Noto Sans SC" font-size="8" font-weight="700" fill="#2F6BFF">家</text>'
         f'<text x="{X(D):.1f}" y="{Y(prof[-1][1]) - 7:.1f}" text-anchor="end" font-family="Noto Sans SC" font-size="8" font-weight="700" fill="#E8431F">集贤小学 · 65 分</text></svg>')
open(f'{OUT}/profile.svg', 'w').write(''.join(o))
stats['low'] = round(lz); stats['high'] = round(hz)
json.dump(stats, open(f'{OUT}/stats.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(stats, ensure_ascii=False))


# ================================================================ booklet v3 figures
SANS, INTER = 'Noto Sans SC', 'Inter'
def svgdoc(W, H, body): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">{body}</svg>'
def txt(x, y, t, size=8, w=400, fill='#293D32', anchor='start', fam=SANS, halo=False):
    h = ' paint-order="stroke" stroke="#F6F3EE" stroke-width="2.6" stroke-linejoin="round"' if halo else ''
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-family="{fam}" font-size="{size}" font-weight="{w}" fill="{fill}"{h}>{t}</text>'

# 5 ridgeline: the DEM as stacked west-east profiles, north at the back (heights you can read, not a flat map)
W5, H5 = 250, 250; rows_ = list(range(0, NR, 3)); EX = 0.1   # pt per metre
gap = (H5 - 112) / len(rows_); o = []
hr = min(range(NR), key=lambda r: abs((Y1 - (r + .5) * CS) - HOME[1])); hr = min(rows_, key=lambda r: abs(r - hr))
for k, r in enumerate(rows_):
    base_y = 96 + k * gap; lat = Y1 - (r + .5) * CS
    pts = [(c / (NC - 1) * W5, base_y - (Z[r][c] - zmin) * EX) for c in range(NC)]
    d = 'M0,%.1f ' % (base_y + 2) + ' '.join('L%.1f,%.1f' % p for p in pts) + ' L%d,%.1f Z' % (W5, base_y + 2)
    o.append(f'<path d="{d}" fill="#F6F3EE" stroke="{"#E8431F" if r == hr else "#293D32"}" stroke-width="{1.1 if r == hr else .45}" stroke-opacity="{1 if r == hr else .75}"/>')
    # river along this row: low DEM cells within 120 m of the centreline
    seg = []
    for c in range(NC):
        lon = X0 + (c + .5) * CS
        if hand(lon, lat)[1] < 90: seg.append(pts[c])
        elif seg: o.append('<polyline points="%s" fill="none" stroke="#3a86a8" stroke-width="1.2" stroke-linecap="round"/>' % ' '.join('%.1f,%.1f' % p for p in seg)); seg = []
    if seg: o.append('<polyline points="%s" fill="none" stroke="#3a86a8" stroke-width="1.6"/>' % ' '.join('%.1f,%.1f' % p for p in seg))
    if r == hr:
        hc = (HOME[0] - X0) / CS - .5; hx = hc / (NC - 1) * W5; hy = base_y - (zat(*HOME) - zmin) * EX
        o.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="3.4" fill="#2F6BFF" stroke="#fff" stroke-width="1.2"/>' + txt(hx + 6, hy - 6, '家', 8.5, 700, '#2F6BFF', halo=True))
o.insert(0, f'<rect width="{W5}" height="{H5}" fill="#F6F3EE"/>')
pk = max(((r, c) for r in range(NR) for c in range(NC)), key=lambda rc: Z[rc[0]][rc[1]])
o.append(f'<rect width="{W5}" height="28" fill="#F6F3EE"/>' + txt(4, 11, f'最高 {zmax:.0f} m · 最低 {zmin:.0f} m', 7.5, 400, '#5d6b63') + txt(4, 22, '每条线是一条东西向的地面剖面，北在后', 7, 400, '#5d6b63'))
o.append(txt(4, H5 - 4, '西', 7, 400, '#5d6b63') + txt(W5 - 4, H5 - 4, '东', 7, 400, '#5d6b63', 'end') + txt(W5 / 2, H5 - 4, f'宽约 {NC * CS * KX / 1000:.1f} km，高度放大约 {EX / (W5 / (NC * CS * KX)):.0f} 倍', 7, 400, '#5d6b63', 'middle'))
open(f'{OUT}/ridgeline.svg', 'w').write(svgdoc(W5, H5, ''.join(o)))
stats['zmin'], stats['zmax'] = round(zmin), round(zmax)

# 6 cross-section: 集贤小学 -> home -> across the Juma River (DEM along the line)
a, b = SH['school']['pt'], HOME
vx, vy = (b[0] - a[0]) * KX, (b[1] - a[1]) * KY; Lh = math.hypot(vx, vy); ux, uy = vx / Lh, vy / Lh; Ltot = Lh + 1200
N6 = 240; sec = []
for i in range(N6 + 1):
    m = i / N6 * Ltot; lon = a[0] + ux * m / KX; lat = a[1] + uy * m / KY; sec.append((m, zat(lon, lat), hand(lon, lat)[1]))
W6, H6 = 250, 120; s0 = min(z for _, z, _ in sec) - 4; s1 = max(z for _, z, _ in sec) + 6
Xs = lambda m: 10 + m / Ltot * (W6 - 20); Ys = lambda z: H6 - 22 - (z - s0) / (s1 - s0) * (H6 - 46)
ln = ' L'.join(f'{Xs(m):.1f},{Ys(z):.1f}' for m, z, _ in sec)
o = [f'<path d="M{ln} L{Xs(Ltot):.1f},{H6 - 22} L{Xs(0):.1f},{H6 - 22} Z" fill="#D9D2C6"/><path d="M{ln}" fill="none" stroke="#293D32" stroke-width="1"/>']
riv = [(m, z) for m, z, d in sec if d < 60]
if riv:
    rm = min(riv, key=lambda q: q[1]); o.append(f'<path d="M{Xs(riv[0][0]):.1f},{Ys(rm[1]) - 1:.1f} H{Xs(riv[-1][0]):.1f}" stroke="#3a86a8" stroke-width="3"/>' + txt(Xs(rm[0]), Ys(rm[1]) - 12, '拒马河', 7.5, 400, '#3a86a8', 'middle'))
for m, lab_, col, an in ((0, '集贤小学', '#E8431F', 'start'), (Lh, '家', '#2F6BFF', 'middle')):
    z = zat(a[0] + ux * m / KX, a[1] + uy * m / KY)
    o.append(f'<circle cx="{Xs(m):.1f}" cy="{Ys(z):.1f}" r="3" fill="{col}" stroke="#fff" stroke-width="1"/>' + txt(Xs(m) - (4 if an == 'start' else 0), Ys(z) - 7, lab_, 7.5, 700, col, an))
o.append(f'<line x1="10" y1="{H6 - 22}" x2="{W6 - 10}" y2="{H6 - 22}" stroke="#293D32" stroke-opacity=".3"/>' + txt(10, H6 - 10, '0', 7, 400, '#5d6b63', fam=INTER) + txt(W6 - 10, H6 - 10, f'{Ltot / 1000:.1f} km', 7, 400, '#5d6b63', 'end', INTER) + txt(W6 / 2, H6 - 10, '剖面：集贤小学 → 家 → 过河往东', 7, 400, '#5d6b63', 'middle'))
open(f'{OUT}/section.svg', 'w').write(svgdoc(W6, H6, ''.join(o)))

# 7 warning chain (diagram, not data)
W7, H7 = 250, 290; lv7 = ['气象局', '省', '市', '县', '乡镇', '村委会']; o = []
for i, t in enumerate(lv7):
    y = 8 + i * 34; w = 150 - i * 12; x = 20 + (150 - w) / 2
    o.append(f'<rect x="{x:.1f}" y="{y}" width="{w}" height="24" rx="12" fill="#fff" stroke="#293D32" stroke-opacity=".25"/>' + txt(95, y + 15.5, t, 9, 400, anchor='middle'))
    o.append(f'<path d="M95,{y + 25} V{y + 33} M91,{y + 29} L95,{y + 33} L99,{y + 29}" fill="none" stroke="#293D32" stroke-width="1"/>')
yb = 8 + 6 * 34
o.append(f'<rect x="35" y="{yb}" width="120" height="30" rx="15" fill="#293D32"/>' + txt(95, yb + 19, '村民：收到一个颜色和一句话', 8.5, 700, '#FFF9ED', 'middle'))
o.append(f'<path d="M160,{yb + 15} C210,{yb + 15} 215,120 175,40" fill="none" stroke="#E8431F" stroke-width="1.1" stroke-dasharray="3 3"/>'
         f'<path d="M187,{yb - 52} l8,8 m0,-8 l-8,8" stroke="#E8431F" stroke-width="1.6"/>' + txt(200, yb - 40, '看到的', 8, 700, '#E8431F') + txt(200, yb - 29, '传不回去', 8, 700, '#E8431F'))
o.append(txt(95, H7 - 4, '示意：预警从上往下走一条路', 7, 400, '#5d6b63', 'middle'))
open(f'{OUT}/chain.svg', 'w').write(svgdoc(W7, H7, ''.join(o)))

# 8 village state (illustration of how reports look on the map; positions are not real reports)
W8, H8 = 250, 300; box8 = crop(HOME[0] - .0012, HOME[1] + .0012, W8, H8, 1500); P8, s8 = frame(box8, W8, H8)
o = base(box8, W8, H8, P8, s8, places=False)
gr = {'b': ('#2f6bff', '#8fb3ff'), 'y': ('#ffb800', '#ffdd55')}
o.append(''.join(f'<radialGradient id="g{k}"><stop offset="0" stop-color="#fff"/><stop offset=".15" stop-color="{c}" stop-opacity=".9"/><stop offset=".45" stop-color="{c}" stop-opacity=".45"/><stop offset=".75" stop-color="{h}" stop-opacity=".15"/><stop offset="1" stop-color="{h}" stop-opacity="0"/></radialGradient>' for k, (c, h) in gr.items()))
for dx, dy, k, r in ((-260, 180, 'b', 34), (-190, 140, 'b', 30), (-230, 250, 'y', 40), (140, -120, 'b', 28), (-320, -60, 'b', 26)):
    x, y = P8(HOME[0] + dx / KX, HOME[1] + dy / KY); o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="url(#g{k})"/>')
o.append('<rect x="7" y="8" width="112" height="20" rx="3" fill="#fff" fill-opacity=".85"/>' + txt(12, 21, '示意：圆点位置不是真实报告', 7.5, 400, '#5d6b63'))
open(f'{OUT}/map_state.svg', 'w').write(finish(o, P8, s8, W8, H8, keys=('school', 'village')))

# 9 shelters by height relative to home and distance from the river
hz0 = R['home_z']; W9, H9 = 250, 150; o = []
items = [('家', hz0, R['home_river'], '#2F6BFF')] + [(NAME[k], SH[k]['z'], SH[k]['river'], COL[k]) for k in ('school', 'village', 'fire')]
Yh = lambda z: 75 - (z - hz0) * 3.2; Xr = lambda d: 30 + d / 900 * (W9 - 100)
o.append(f'<line x1="22" y1="{Yh(hz0):.1f}" x2="{W9 - 8}" y2="{Yh(hz0):.1f}" stroke="#2F6BFF" stroke-opacity=".4" stroke-dasharray="3 3"/>' + txt(W9 - 8, Yh(hz0) + 10, '和家一样高', 7, 400, '#2F6BFF', 'end'))
o.append(f'<line x1="22" y1="{H9 - 24}" x2="{W9 - 8}" y2="{H9 - 24}" stroke="#293D32" stroke-opacity=".3"/>' + f'<rect x="12" y="10" width="6" height="{H9 - 34}" fill="#8FC8DE"/>' + txt(15, H9 - 12, '河', 7.5, 700, '#3a86a8', 'middle'))
for t in (0, 300, 600, 900): o.append(txt(Xr(t), H9 - 12, f'{t} m', 6.5, 400, '#5d6b63', 'middle', INTER))
o.append(txt(W9 - 8, H9 - 12, '离河距离', 6.5, 400, '#5d6b63', 'end'))
for n, z, d, c in items:
    x, y = Xr(min(d, 900)), Yh(z); o.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x:.1f}" y2="{H9 - 24}" stroke="{c}" stroke-opacity=".4"/><circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{c}" stroke="#fff" stroke-width="1.4"/>')
    dy = {'家': 12, '防火站': -6}.get(n, 3)
    o.append(txt(x + 7, y + dy, f'{n} {z - hz0:+.0f} m', 8, 700, c, halo=True))
open(f'{OUT}/heights.svg', 'w').write(svgdoc(W9, H9, ''.join(o)))
json.dump(stats, open(f'{OUT}/stats.json', 'w'), ensure_ascii=False, indent=1)
print('v3 figures done')
