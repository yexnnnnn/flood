#!/usr/bin/env python3
"""Booklet version 1: the 32-page plan (plus a 3-panel route fold-out), 106 x 231 mm.
Maps are drawn from real data: OSM (shenjia_an_4km_osm.geojson) and the DEM routes in v2/ui/route_data.json.
usage: python3 booklet/build_v1.py  ->  booklet/booklet_v1.html"""
import json, math, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
G = json.load(open('/projects/sandbox/_main/shenjia_an_4km_osm.geojson'))
R = json.load(open(os.path.join(ROOT, 'v2', 'ui', 'route_data.json')))
APP = open(os.path.join(ROOT, 'app', 'index.html'), encoding='utf-8').read()
QMARK = re.search(r'<path id="askQ" d="([^"]+)"', APP).group(1)
CSS = re.search(r'<style>(.*?)</style>', open(os.path.join(HERE, 'booklet.html'), encoding='utf-8').read(), re.S).group(1)
HOME = (115.68151, 39.59014)
SH = R['shelters']

# ---------------------------------------------------------------- location map (OSM)
def proj_fn(box, W, H):
    (x0, y0), (x1, y1) = box
    kx = math.cos(math.radians((y0 + y1) / 2))
    sx = W / ((x1 - x0) * kx); sy = H / (y1 - y0); s = min(sx, sy)
    ox = (W - (x1 - x0) * kx * s) / 2; oy = (H - (y1 - y0) * s) / 2
    return lambda lon, lat: (ox + (lon - x0) * kx * s, oy + (y1 - lat) * s)

def lines(geom):
    t, c = geom['type'], geom['coordinates']
    if t == 'LineString': return [c]
    if t == 'MultiLineString': return c
    if t == 'Polygon': return c
    if t == 'MultiPolygon': return [r for p in c for r in p]
    return []

def osm_map(W, H, box, route_keys=('school', 'village', 'fire'), bg='#E6EDE0'):
    P = proj_fn(box, W, H)
    d = lambda pts, close=False: 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in (P(*p[:2]) for p in pts)) + (' Z' if close else '')
    out = [f'<svg viewBox="0 0 {W} {H}" width="100%" style="display:block"><rect width="{W}" height="{H}" fill="{bg}"/>']
    lay = {'water': [], 'wood': [], 'farm': [], 'bld': [], 'river': [], 'road': [], 'path': []}
    for f in G['features']:
        p, g = f['properties'], f['geometry']
        if p.get('natural') == 'water': lay['water'] += [d(r, True) for r in lines(g)]
        elif p.get('natural') == 'wood': lay['wood'] += [d(r, True) for r in lines(g)]
        elif p.get('landuse') in ('farmland',): lay['farm'] += [d(r, True) for r in lines(g)]
        elif 'building' in p: lay['bld'] += [d(r, True) for r in lines(g)]
        elif p.get('waterway') in ('river', 'stream', 'ditch'): lay['river'] += [(d(r), p['waterway']) for r in lines(g)]
        elif p.get('highway') in ('secondary', 'tertiary', 'residential', 'unclassified', 'service'): lay['road'] += [d(r) for r in lines(g)]
        elif 'highway' in p: lay['path'] += [d(r) for r in lines(g)]
    out.append(''.join(f'<path d="{x}" fill="#d7e4c8"/>' for x in lay['farm']))
    out.append(''.join(f'<path d="{x}" fill="#b9d3a4"/>' for x in lay['wood']))
    out.append(''.join(f'<path d="{x}" fill="#9fd0e0"/>' for x in lay['water']))
    out.append(''.join(f'<path d="{x}" fill="none" stroke="#8cc6da" stroke-width="{4 if k == "river" else 1.2}" stroke-linecap="round"/>' for x, k in lay['river']))
    out.append(''.join(f'<path d="{x}" fill="none" stroke="#fff" stroke-width=".7"/>' for x in lay['path']))
    out.append(''.join(f'<path d="{x}" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/>' for x in lay['road']))
    out.append(''.join(f'<path d="{x}" fill="#c9c3bb"/>' for x in lay['bld']))
    col = {'school': '#FF5A2A', 'village': '#d18b00', 'fire': '#8a5bd6'}
    for k in route_keys:
        out.append(f'<path d="{d(SH[k]["path"])}" fill="none" stroke="{col[k]}" stroke-width="2.4" stroke-dasharray="{ "0" if k == "school" else "4 3"}" stroke-linecap="round" stroke-linejoin="round"/>')
    names = {'school': '集贤小学', 'village': '村委会', 'fire': '防火站'}
    for k in route_keys:
        x, y = P(*SH[k]['pt'])
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{col[k]}" stroke="#fff" stroke-width="2"/><text x="{x + 8:.1f}" y="{y + 3.5:.1f}" font-family="SC" font-size="10" font-weight="700" fill="#293D32" paint-order="stroke" stroke="#fff" stroke-width="3">{names[k]}</text>')
    hx, hy = P(*HOME)
    out.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="14" fill="#2f6bff" fill-opacity=".15"/><circle cx="{hx:.1f}" cy="{hy:.1f}" r="5.5" fill="#2f6bff" stroke="#fff" stroke-width="2"/>'
               f'<text x="{hx + 9:.1f}" y="{hy + 15:.1f}" font-family="SC" font-size="10" font-weight="700" fill="#2f6bff" paint-order="stroke" stroke="#fff" stroke-width="3">家 · 一渡新新小镇1期</text>')
    # scale bar (500 m)
    (x0, y0), (x1, y1) = box
    m_per_px = (x1 - x0) * 111320 * math.cos(math.radians(y0)) / (P(x1, y0)[0] - P(x0, y0)[0])
    L = 500 / m_per_px
    out.append(f'<g transform="translate(14 {H - 16})"><path d="M0,0 H{L:.1f}" stroke="#293D32" stroke-width="1.5"/><path d="M0,-4 V0 M{L:.1f},-4 V0" stroke="#293D32" stroke-width="1.5"/>'
               f'<text x="0" y="-7" font-family="Inter" font-size="8" fill="#293D32">500 m</text></g>')
    out.append(f'<g transform="translate({W - 20} 24)"><path d="M0,-10 L5,4 L0,1 L-5,4 Z" fill="#293D32"/><text y="16" text-anchor="middle" font-family="Inter" font-size="8" fill="#293D32">N</text></g>')
    out.append('</svg>')
    return ''.join(out)

pts = [HOME] + [tuple(SH[k]['pt']) for k in SH] + [tuple(p) for k in SH for p in SH[k]['path']]
lo = min(p[0] for p in pts); hi = max(p[0] for p in pts); la = min(p[1] for p in pts); lb = max(p[1] for p in pts)
mx, my = (hi - lo) * .18, (lb - la) * .12
BOX = ((lo - mx, la - my), (hi + mx, lb + my))
MAP_LOC = osm_map(300, 560, BOX)

# ---------------------------------------------------------------- fold-out: the walk to 集贤小学 as a profile, minute by minute
def foldout():
    s = SH['school']; prof = s['profile']; dist = s['dist']; W, H = 860, 250
    z0 = min(z for _, z in prof) - 4; z1 = max(z for _, z in prof) + 4
    X = lambda m: 40 + m / dist * (W - 80); Y = lambda z: H - 40 - (z - z0) / (z1 - z0) * (H - 110)
    line = 'M' + ' L'.join(f'{X(m):.1f},{Y(z):.1f}' for m, z in prof)
    area = line + f' L{X(dist):.1f},{H - 40} L{X(0):.1f},{H - 40} Z'
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" style="display:block;overflow:visible">',
         '<defs><linearGradient id="pf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF9ED" stop-opacity=".45"/><stop offset="1" stop-color="#FFF9ED" stop-opacity="0"/></linearGradient></defs>',
         f'<path d="{area}" fill="url(#pf)"/><path d="{line}" fill="none" stroke="#FFF9ED" stroke-width="2.2"/>',
         f'<line x1="40" y1="{H - 40}" x2="{W - 40}" y2="{H - 40}" stroke="#FFF9ED" stroke-opacity=".4"/>']
    v = .6 * 60   # metres per minute at her pace
    for t in range(0, int(dist / v) + 1, 5):
        m = t * v; x = X(m); big = t % 15 == 0
        o.append(f'<line x1="{x:.1f}" y1="{H - 40}" x2="{x:.1f}" y2="{H - 40 + (9 if big else 5)}" stroke="#FFF9ED" stroke-opacity="{1 if big else .6}"/>')
        if big: o.append(f'<text x="{x:.1f}" y="{H - 18}" text-anchor="middle" font-family="Inter" font-size="10" fill="#FFF9ED">{t} 分</text>')
    xe = X(dist)
    o.append(f'<text x="{xe:.1f}" y="{H - 18}" text-anchor="middle" font-family="Inter" font-size="10" font-weight="700" fill="#FFF9ED">65 分</text>')
    lm, lz = s['low']; hm, hz = s['high']
    for (m, z, t) in ((hm, hz, f'最高处 {hz:.0f} m'), (lm, lz, f'最低处 {lz:.0f} m · 村中心')):
        o.append(f'<circle cx="{X(m):.1f}" cy="{Y(z):.1f}" r="4" fill="#FFF9ED"/><text x="{X(m):.1f}" y="{Y(z) - 10:.1f}" text-anchor="middle" font-family="SC" font-size="10" fill="#FFF9ED">{t}</text>')
    o.append(f'<circle cx="{X(0):.1f}" cy="{Y(prof[0][1]):.1f}" r="6" fill="#2f6bff" stroke="#fff" stroke-width="2"/><text x="{X(0):.1f}" y="{Y(prof[0][1]) - 12:.1f}" font-family="SC" font-size="11" font-weight="700" fill="#FFF9ED">家</text>')
    o.append(f'<circle cx="{xe:.1f}" cy="{Y(prof[-1][1]):.1f}" r="6" fill="#FF7A45" stroke="#fff" stroke-width="2"/><text x="{xe:.1f}" y="{Y(prof[-1][1]) - 12:.1f}" text-anchor="end" font-family="SC" font-size="11" font-weight="700" fill="#FFF9ED">集贤小学</text>')
    o.append('</svg>')
    return ''.join(o)

FOLD_MAP = osm_map(560, 330, BOX, route_keys=('school',))

def P(cls, body, n=None, sec=None, dark=False):
    fol = f'<div class="fol"{" style=opacity:.8" if dark else ""}><span>{sec or ""}</span><span>{n:02d}</span></div>' if n else ''
    return f'<section class="p {cls}">{body}{fol}</section>'

def prov(text, cat, why, src, n, c='#2f6bff'):
    return P('', f'''<div class="pad"><div class="sec"><b>04</b>老人说 · {cat}</div></div>
  <div class="big-q" style="color:{c}">{text}</div>
  <div class="pad" style="top:auto;bottom:16mm"><p style="font-size:7.8pt">{why}</p><div class="en">出处：{src}</div></div>''', n, '谚语')

pages = []
# 1 cover
pages.append(P('why dark', f'''<div class="pad"><div class="sec" style="opacity:.85">沈家庵村 · 涞水 · 拒马河</div>
  <h1 style="margin-top:52mm;font-size:40pt">What<br>do you<br>see<svg viewBox="340 668 19 28" style="height:.78em;margin-left:.06em;vertical-align:-.02em"><path d="{QMARK}" fill="#FFF9ED"/></svg></h1>
  <p style="font-size:10pt;margin-top:7mm">一个让全村一起看天、看水的洪水预警工具</p>
  <div class="en" style="opacity:.8">A village flood early-warning tool built on what people see, hear and remember.</div></div>
  <div class="fol" style="opacity:.8"><span>Booklet · 版本一</span><span>2026</span></div>'''))
# 2-3 location
pages.append(P('', '''<div class="pad"><div class="sec"><b>01</b>地点</div><h2>沈家庵村<small>Shenjia'an, Laishui, Hebei</small></h2>
  <p>村子在涞水，紧挨拒马河。家在一渡新新小镇 1 期。</p>
  <div style="margin-top:10mm"><div class="num" style="font-size:22pt">39.590° N</div><div class="num" style="font-size:22pt;margin-top:2mm">115.682° E</div><div class="lab">家的坐标</div></div>
  <p style="margin-top:12mm;font-size:7.6pt">右页的地图用 OpenStreetMap 的道路、河流和房屋画成。三条线是从家出发去三个避难点的步行路线：实线去集贤小学，虚线去村委会和防火站。</p></div>''', 2, '地点'))
pages.append(P('tool', f'<div style="position:absolute;inset:0">{MAP_LOC}</div>', 3, '地点'))
# 4-5 why
pages.append(P('why dark', '''<div class="pad"><div class="sec"><b>02</b>为什么做</div><h2>洪水来之前，<br>村子其实早就知道。</h2>
  <p>山戴了帽，溪水变黄，燕子飞得很低。村里的老人一眼就看得出来，这些说法一代代传下来，变成了谚语。</p>
  <p>可是这些知识只在嘴上。说的人越来越少，听的人越来越少；真到下大雨的夜里，也没有一个地方能把大家看到的事情放在一起。</p>
  <p>预警发布到县、到乡；村里的人真正需要知道的是：我家门口现在怎么样，我该走哪条路。</p></div>''', 4, '为什么做', True))
pages.append(P('why dark', '''<div class="pad"><div class="sec"><b>02</b>为什么做</div>
  <div class="ph" style="height:170mm;margin-top:8mm">此处放：拒马河洪水照片<br>或村里被淹的影像<br>（待你提供，不用网图）</div></div>''', 5, '为什么做', True))
# 6-7 her
pages.append(P('', '''<div class="pad"><div class="sec"><b>03</b>她</div><h2>她走得慢<small>She walks slowly</small></h2>
  <p>她住在一渡新新小镇 1 期，拄拐杖，出门要人陪。村里留下的多是像她这样的老人：走得慢，但最会看天。</p>
  <img class="shot" src="shots/my.png" style="width:66%;margin:8mm auto 0"></div>''', 6, '她'))
pages.append(P('why dark', '''<div class="pad"><div class="sec"><b>03</b>她</div>
  <div style="margin-top:14mm"><div class="num" style="font-size:52pt">64<small>岁</small></div><div class="lab">年龄</div></div>
  <div style="margin-top:12mm"><div class="num" style="font-size:52pt">0.6<small>m/s</small></div><div class="lab">步行速度，雨天或夜里按 0.5 m/s</div></div>
  <div style="margin-top:12mm"><div class="num" style="font-size:52pt">65<small>分钟</small></div><div class="lab">走到 1.7 km 外的集贤小学；雨天或夜里 76 分钟</div></div>
  <p style="margin-top:12mm">等河水涨了再走，她就来不及了。</p></div>''', 7, '她', True))
# 8-11 proverbs
pages.append(prov('有雨山戴帽<br>无雨云拦腰', '看云', '山顶被云层覆盖，可能意味着山地附近水汽较多；需要观察云层是否继续降低、加厚。', '中国天气网；水利部山洪防御科普资料', 8))
pages.append(prov('燕子低飞<br>要下雨', '看动物', '雨前空气湿度大，小飞虫翅膀受潮飞得低，燕子跟着低飞捕食。', '民间天气谚语 · 出处待核实', 9, '#3f8a45'))
pages.append(prov('清水忽变黄<br>山洪在上方', '看水', '河水突然由清变浑，可能意味着上游降雨、侵蚀或泥沙正在进入河道。', '重庆市应急管理局 · 项目整理的易记表达', 10, '#ff5a0a'))
pages.append(prov('山洪响<br>河水涨', '听声音', '山谷突然传来不同于风雨雷电的轰鸣、巨石撞击声，可能是洪流或泥石流正在形成或逼近。', '国家应急广播 · 项目整理的易记表达', 11, '#ff1450'))
# 12-13 engine
pages.append(P('tool', '''<div class="pad"><div class="sec"><b>05</b>它怎么判断</div><h2>规则引擎，不是 AI<small>A rule engine, not AI</small></h2>
  <div class="flow">
    <div class="b"><b>居民报告</b>邻居说出看到的现象，地图上出现一个点</div><div class="ar">+</div>
    <div class="b"><b>老人的谚语</b>23 条天气征兆，8 种河水和山坡异常</div><div class="ar">+</div>
    <div class="b"><b>真实雨量</b>Open-Meteo，村子坐标，每 15 分钟更新</div><div class="ar">↓</div>
    <div class="b" style="background:#293D32;color:#fff"><b>全村一个等级</b>蓝 · 黄 · 橙 · 红</div></div></div>''', 12, '它怎么判断'))
pages.append(P('tool', '''<div class="pad"><div class="sec"><b>05</b>它怎么判断</div><h2>怎么算<small>How it is decided</small></h2>
  <div style="margin-top:5mm">
  <div class="lv" style="--c:var(--blue)"><i></i><div><b>蓝</b><span>出现任何一条老人说的天气征兆，或开始下雨</span></div></div>
  <div class="lv" style="--c:var(--yel);--t:var(--yelT)"><i></i><div><b>黄</b><span>大雨（24 小时 ≥ 25 mm）加 2 种不同征兆；或者暴雨（24 小时 ≥ 50 mm，或预报 12 小时 ≥ 50 mm）</span></div></div>
  <div class="lv" style="--c:var(--ora)"><i></i><div><b>橙</b><span>河水或山坡异常：清水变黄、溪水突涨或断流、山坡裂缝</span></div></div>
  <div class="lv" style="--c:var(--red)"><i></i><div><b>红</b><span>山洪响、泥石流、地面震动；或河水异常加暴雨</span></div></div></div>
  <p style="font-size:7.2pt">征兆在 6 小时内有效，河水和山坡异常在 3 小时内有效。</p></div>''', 13, '它怎么判断'))
# 14-15 levels
pages.append(P('', '''<div class="pad"><div class="sec"><b>06</b>四级预警</div><h2>每一级做什么<small>What to do at each level</small></h2>
  <div style="margin-top:5mm">
  <div class="lv" style="--c:var(--blue)"><i></i><div><b>蓝 · 留意</b><span>山地天气可能发生变化，请开始关注云层和天气变化。</span></div></div>
  <div class="lv" style="--c:var(--yel);--t:var(--yelT)"><i></i><div><b>黄 · 准备</b><span>天气可能向强降雨发展，请准备避险，远离河沟和低洼区域。</span></div></div>
  <div class="lv" style="--c:var(--ora)"><i></i><div><b>橙 · 离开河沟</b><span>请立即远离河道、沟谷和危险坡体，向安全地点转移。</span></div></div>
  <div class="lv" style="--c:var(--red)"><i></i><div><b>红 · 立即撤离</b><span>立即向沟谷两侧高处撤离，不要停留观察，不要返回取物。</span></div></div></div></div>''', 14, '四级预警'))
circ = ''.join(f'<div style="display:flex;align-items:center;gap:6mm;margin-top:9mm"><i style="width:22mm;height:22mm;border-radius:50%;background:radial-gradient(circle,{c[0]} 0,{c[1]} 30%,{c[2]} 62%,transparent 72%)"></i><div><div style="font:700 18pt/1 SC;color:{c[3]}">{c[4]}</div><div class="lab">{c[5]}</div></div></div>'
               for c in [('#eef3ff', '#2f6bff', '#8fb3ff', '#2f6bff', '蓝', '天气征兆出现'), ('#fffbe6', '#ffb800', '#ffdd55', '#c48a00', '黄', '降雨风险增加'),
                         ('#fff0e6', '#ff5a0a', '#ffb489', '#ff5a0a', '橙', '上游水情异常'), ('#fff0f4', '#ff1450', '#ff92b2', '#ff1450', '红', '灾害正在发生或迫近')])
pages.append(P('', f'<div class="pad"><div class="sec"><b>06</b>四级预警</div><div style="margin-top:6mm">{circ}</div><p style="margin-top:10mm;font-size:7.4pt">地图上的圆点就是等级。她走得慢，黄色就要动身。</p></div>', 15, '四级预警'))
# 16-17 home states
pages.append(P('tool', '''<div class="pad"><div class="sec"><b>07</b>首页</div><h2>看 · 听 · 察<small>See · Hear · Notice</small></h2>
  <p>首页只问一个问题，三个动词轮流出现。按住麦克风，说出你看到的就行，不用打字。</p>
  <div class="row" style="margin-top:6mm"><img class="shot" src="shots/see.png" style="width:50%"><img class="shot" src="shots/hear.png" style="width:50%"></div>
  <div class="row" style="margin-top:3mm;font:400 6.8pt/1.45 var(--sans)"><div style="width:50%">See → 云、水</div><div style="width:50%">Hear → 天空、声音</div></div></div>''', 16, '首页'))
pages.append(P('', '<img class="full" src="shots/home.png"><div class="fol" style="color:#fff;opacity:.9;bottom:3mm"><span>Notice → 动物、地面</span><span>17</span></div>'))
# 18-19 BE ALERT
pages.append(P('', '''<div class="pad"><div class="sec"><b>08</b>BE ALERT</div><h2>全村现在怎么样<small>Village alert panel</small></h2>
  <p>点右上角的 BE ALERT，打开全村的情况。</p>
  <div style="margin-top:4mm">
  <div class="step" style="border-color:rgba(41,61,50,.15)"><em>1</em><div><b>等级卡</b><span>上面一行是等级，下面一行是该做什么；底部是 24 小时雨量和观察条数。</span></div></div>
  <div class="step" style="border-color:rgba(41,61,50,.15)"><em>2</em><div><b>观察条</b><span>每一种现象一段颜色：天空、动物、家里、河水……</span></div></div>
  <div class="step" style="border-color:rgba(41,61,50,.15)"><em>3</em><div><b>雨量曲线</b><span>实线是过去 24 小时，虚线是未来 12 小时。</span></div></div>
  <div class="step" style="border-color:rgba(41,61,50,.15)"><em>4</em><div><b>谚语库</b><span>34 条现象，每条写着它的意思和出处。</span></div></div></div></div>''', 18, 'BE ALERT'))
pages.append(P('', '<img class="full" src="shots/alert.png">'))
# 20-21 family
pages.append(P('why dark', '''<div class="pad"><div class="sec"><b>09</b>家人</div><h2>谁陪她走<small>Family</small></h2>
  <p>YZ 是紧急联系人，33 岁。JW 就是她，要人陪。可以添加更多家人：名字缩写、角色、年龄、行动能力。</p>
  <img class="shot" src="shots/fam.png" style="width:66%;margin:7mm auto 0"></div>''', 20, '家人', True))
pages.append(P('', '<img class="full" src="shots/plan.png">'))
# fold-out (3 panels)
pages.append(f'''<section class="p fold hand"><div style="position:absolute;left:9mm;top:12mm;width:90mm">
  <div class="sec"><b>10</b>拉页 · 从家到集贤小学</div><h2 style="font-size:24pt">1.7 km<br>65 分钟<small>按她 0.6 m/s 的速度。雨天或夜里 76 分钟。</small></h2>
  <p>没有台阶，全程爬升 40 m，不过河，离河 835 m。</p><p>最低点在村中心（{SH['school']['low'][1]:.0f} m），下雨时先看这一段有没有积水，不要蹚水。</p></div>
  <div style="position:absolute;left:108mm;top:14mm;width:200mm;border-radius:5mm;overflow:hidden;box-shadow:0 2mm 6mm rgba(80,20,30,.25)">{FOLD_MAP}</div>
  <div style="position:absolute;left:12mm;right:12mm;bottom:20mm">{foldout()}</div>
  <div class="fol" style="opacity:.8"><span>拉页</span><span>沿路的高程，每 5 分钟一格</span></div></section>''')
# 22-23 shelters
pages.append(P('hand', '''<div class="pad"><div class="sec"><b>11</b>避难点</div><h2>三个地方可以去<small>Three shelters</small></h2>
  <table style="margin-top:8mm">
    <tr><th>避难点</th><th>距离</th><th>步行</th><th>爬升</th><th>离河</th></tr>
    <tr><td><b>集贤小学</b><br>推荐</td><td class="n">1.7</td><td>65 分<br>雨夜 76</td><td>40 m</td><td>835 m</td></tr>
    <tr><td>村委会<br>最近，比家低 12 m</td><td class="n">1.2</td><td>51 分<br>雨夜 59</td><td>29 m</td><td>443 m</td></tr>
    <tr><td>防火站<br>前两个去不了时</td><td class="n">2.5</td><td>91 分<br>雨夜 107</td><td>56 m</td><td>163 m</td></tr></table>
  <p style="font-size:7.4pt">距离单位 km。路线用 OpenStreetMap 道路和 DEM 高程算出。</p></div>''', 22, '避难点', True))
pages.append(P('', '<img class="full" src="shots/shel.png">'))
# 24-25 cutaway + supplies
pages.append(P('', '<img class="full" src="shots/cut.png">'))
pages.append(P('hand', '''<div class="pad"><div class="sec"><b>12</b>到了集贤小学</div><h2>里面有什么<small>At the shelter</small></h2>
  <table style="margin-top:6mm"><tr><th colspan="2">按 120 人、住 3 天准备（Sphere 2018）</th></tr>
    <tr><td>厕所</td><td class="n">6</td></tr><tr><td>饮用水（18.9 L 桶）</td><td class="n">60</td></tr>
    <tr><td>床位</td><td class="n">120</td></tr><tr><td>被子</td><td class="n">120</td></tr><tr><td>垫子</td><td class="n">120</td></tr>
    <tr><td>餐</td><td class="n">1080</td></tr><tr><td>急救包</td><td>待确认</td></tr></table>
  <p style="font-size:7.4pt">房间：登记、医疗点、厕所、饮水、休息区、家庭区、入口。剖面图是示意，要到现场核对。</p></div>''', 25, '避难点', True))
# 26-27 design process
pages.append(P('', '''<div class="pad"><div class="sec"><b>13</b>设计过程</div><h2>从 Figma 到 app<small>Frames and the built pages</small></h2>
  <div class="row" style="margin-top:6mm"><img class="shot" src="shots/f021.png" style="width:50%"><img class="shot" src="shots/my.png" style="width:50%"></div>
  <div class="row" style="margin-top:4mm"><img class="shot" src="shots/f031.png" style="width:50%"><img class="shot" src="shots/shel.png" style="width:50%"></div>
  <div class="row" style="margin-top:2mm;font:400 6.6pt/1.4 var(--sans);opacity:.6"><div style="width:50%">Figma 原稿</div><div style="width:50%">app 里的页面</div></div></div>''', 26, '设计过程'))
pages.append(P('', '''<div class="pad"><div class="sec"><b>13</b>设计过程</div><h2>不能改的东西<small>The recipe</small></h2>
  <div class="card" style="margin-top:5mm;background:rgba(232,232,231,.6)"><b style="font-size:9pt">毛玻璃</b>
    <p style="font-size:7.2pt;margin-top:1.5mm">背景模糊 12.85 · 填充 rgba(232,232,231,.5) · 内描边 1.11 px 白 58% · 模糊 2.35 · 不透明度 .88 · 边缘 10 px 羽化</p></div>
  <div class="card" style="margin-top:4mm;background:rgba(232,232,231,.6)"><b style="font-size:9pt">标题</b>
    <p style="font-size:7.2pt;margin-top:1.5mm">Hanuman 450，固定 36 px；问号用 Figma 原来的轮廓，不用字体里的问号</p></div>
  <h2 style="font-size:12pt;margin-top:8mm">做过的版本<small>19 versions</small></h2>
  <p style="font-size:7pt;line-height:1.9">v7 规则引擎、BE ALERT 面板、英文版<br>v9 平面配色、等级圆点<br>v11 02、03 页用 HTML 重做，不再糊<br>v13 圆形展开动效、三个避难点<br>v14 去掉卡顿、背景用 Figma 原渐变<br>v17 等级卡和雨量曲线</p></div>''', 27, '设计过程'))
# 28-29 motion
pages.append(P('tool', '''<div class="pad"><div class="sec"><b>14</b>动效</div><h2>从点的地方展开<small>Circular reveal</small></h2>
  <p>点家人图标，新页面从图标的位置以圆形展开。</p>
  <div class="row" style="margin-top:6mm;gap:2.5mm"><div class="shot" style="position:relative;width:33.3%;aspect-ratio:402/874;overflow:hidden"><img src="shots/see.png" style="position:absolute;inset:0;width:100%"><img src="shots/my.png" style="position:absolute;inset:0;width:100%;clip-path:circle(14% at 89% 16%)"></div><div class="shot" style="position:relative;width:33.3%;aspect-ratio:402/874;overflow:hidden"><img src="shots/see.png" style="position:absolute;inset:0;width:100%"><img src="shots/my.png" style="position:absolute;inset:0;width:100%;clip-path:circle(48% at 89% 16%)"></div><div class="shot" style="position:relative;width:33.3%;aspect-ratio:402/874;overflow:hidden"><img src="shots/see.png" style="position:absolute;inset:0;width:100%"><img src="shots/my.png" style="position:absolute;inset:0;width:100%;clip-path:circle(130% at 89% 16%)"></div></div>
  <div class="row" style="margin-top:2mm;font:400 6.6pt/1.4 var(--sans);opacity:.6;gap:2.5mm"><div style="width:33.3%">170 ms</div><div style="width:33.3%">330 ms</div><div style="width:33.3%">520 ms</div></div></div>''', 28, '动效'))
pages.append(P('tool', '''<div class="pad"><div class="sec"><b>14</b>动效</div><h2>手势<small>Gestures</small></h2>
  <div style="margin-top:4mm">
  <div class="step" style="border-color:rgba(41,61,50,.15)"><em>↑</em><div><b>按住说，往上滑取消</b><span>录音胶囊跟着手指走，松手就发送。</span></div></div>
  <div class="step" style="border-color:rgba(41,61,50,.15)"><em>↔</em><div><b>左右滑</b><span>切换 Family、Myself、Safe plan，也切换三个避难点。</span></div></div>
  <div class="step" style="border-color:rgba(41,61,50,.15)"><em>←</em><div><b>从左边缘拖</b><span>返回上一页。</span></div></div>
  <div class="step" style="border-color:rgba(41,61,50,.15)"><em>↓</em><div><b>往下拖房间卡</b><span>关掉剖面图里的房间说明。</span></div></div></div></div>''', 29, '动效'))
# 30 to confirm, 31 sources, 32 back
pages.append(P('', '''<div class="pad"><div class="sec">Notes</div><h2>还要核实的<small>To confirm</small></h2>
  <p style="font-size:7.8pt;line-height:2">· 雨量等级参考 GB/T 28592-2012《降水量等级》，数值待核对原文<br>· 物资按 120 人、3 天、18.9 L 一桶估算，待村委会确认<br>· 村委会、防火站的物资还不知道<br>· 集贤小学剖面图是示意，房间位置待实地核对<br>· 动物和家里的谚语出处待核实<br>· 第 5 页的洪水照片待提供</p></div>''', 30, 'Notes'))
pages.append(P('', '''<div class="pad"><div class="sec">Sources</div><h2>数据来源<small>Sources</small></h2>
  <p style="font-size:7.8pt;line-height:2">路线、道路、房屋：OpenStreetMap<br>高程：DEM（output_hh.asc）<br>雨量：Open-Meteo（模型数据，不是雨量站实测）<br>避难所物资：Sphere Handbook 2018<br>谚语解释：中国天气网、水利部、国家应急广播、各地应急管理局科普资料</p></div>''', 31, 'Sources'))
pages.append(P('why dark', '''<div class="pad" style="display:flex;flex-direction:column;justify-content:flex-end;bottom:18mm">
  <div class="prov" style="font-size:16pt;line-height:1.6">老人说的话，<br>是村子自己的预警。</div>
  <div class="en" style="opacity:.8;margin-top:5mm">What do you see? · 沈家庵村洪水预警</div>
  <div class="ph" style="width:24mm;height:24mm;margin-top:6mm;font-size:6pt;padding:1mm">二维码<br>打开 app</div></div>'''))

css = CSS + '''
@page fold{size:318mm 231mm;margin:0}
.p.fold{page:fold;width:318mm}
.p.fold::before,.p.fold::after{content:'';position:absolute;top:0;bottom:0;border-left:.25mm dashed rgba(255,249,237,.35)}
.p.fold::before{left:106mm}.p.fold::after{left:212mm}
'''
html = f'''<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>What do you see? · booklet 版本一</title><style>{css}</style></head><body>
{''.join(pages)}
</body></html>'''
open(os.path.join(HERE, 'booklet_v1.html'), 'w', encoding='utf-8').write(html)
print('pages', len(pages), '(incl. 1 fold-out)')
