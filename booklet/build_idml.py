#!/usr/bin/env python3
"""Booklet (teacher's structure: Statement / Why / Tool / Handbook on how), 16 pages, 106 x 231 mm.
No app screenshots: GIS maps from real data (gis.py) and frames left for Google Maps screenshots.
One layout, two outputs:
  out/booklet.idml + out/Links/   InDesign 2021 (IDML 16), editable text, paragraph styles, placed links
  out/preview.html -> preview PDF  for checking without InDesign
usage: python3 booklet/gis.py && python3 booklet/build_idml.py"""
import json, os, re, shutil, struct, zlib, zipfile, html, math, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); LNK = os.path.join(OUT, 'Links')
os.makedirs(LNK, exist_ok=True)
MM = 72 / 25.4; PW, PH = 106, 231; BLEED = 3
ST = json.load(open(os.path.join(HERE, 'gis', 'stats.json')))
R = json.load(open(os.path.join(HERE, '..', 'v2', 'ui', 'route_data.json'))); SH = R['shelters']
CHROME = '/inner_container/opt/playwright/chromium-1232/chrome-linux64/chrome'
ENV = dict(os.environ, HOME='/projects/sandbox/_ab')

# ------------------------------------------------------------------ swatches (RGB) and paragraph styles
SW = {'ink': (41, 61, 50), 'ink2': (93, 107, 99), 'cream': (255, 249, 237), 'paper': (246, 243, 238), 'mapbg': (230, 237, 224), 'white': (255, 255, 255),
      'blue': (47, 107, 255), 'yellow': (255, 184, 0), 'yellowT': (196, 138, 0), 'orange': (255, 90, 10), 'red': (255, 20, 80), 'route': (232, 67, 31),
      'green': (63, 138, 69), 'dark': (41, 61, 50)}
# name: family, style, size pt, leading pt, tracking (1/1000 em), caps, extra
PS = {'sec':   ('Inter', 'Regular', 6.5, 9, 140, True), 'fol': ('Inter', 'Regular', 5.6, 7, 60, True),
      'h1':    ('Hanuman', 'Regular', 40, 41, -10, False), 'h2': ('Noto Serif SC', 'Regular', 18, 23, 0, False),
      'sub':   ('Inter', 'Light', 8.5, 12, 0, False), 'body': ('Noto Sans SC', 'Regular', 8.2, 14.5, 0, False),
      'small': ('Noto Sans SC', 'Regular', 7, 12, 0, False), 'en': ('Inter', 'Light', 7, 10.5, 0, False),
      'num':   ('Inter', 'Light', 40, 40, -30, False), 'numS': ('Inter', 'Light', 24, 26, -20, False),
      'lab':   ('Noto Sans SC', 'Regular', 6.8, 10, 0, False), 'bold': ('Noto Sans SC', 'Bold', 9.5, 13.5, 0, False),
      'q':     ('Hanuman', 'Regular', 17, 20, 0, False), 'prov': ('Noto Serif SC', 'Regular', 9.5, 17, 0, False),
      'vert':  ('Noto Serif SC', 'Regular', 38, 50, 0, False), 'step': ('Inter', 'Light', 24, 24, 0, False)}

# ------------------------------------------------------------------ layout primitives (mm, page coordinates)
def T(x, y, w, h, paras, color='ink', vertical=False, align='left'):
    return dict(k='text', x=x, y=y, w=w, h=h, paras=paras, color=color, vertical=vertical, align=align)
def IMG(x, y, w, h, f, r=0): return dict(k='img', x=x, y=y, w=w, h=h, f=f, r=r)
def RECT(x, y, w, h, fill=None, r=0, stroke=None, dash=False, sw=.25, op=100):
    return dict(k='rect', x=x, y=y, w=w, h=h, fill=fill, r=r, stroke=stroke, dash=dash, sw=sw, op=op)
def BG(f): return IMG(-BLEED, -BLEED, PW + 2 * BLEED, PH + 2 * BLEED, f)
def folio(n, sec, color='ink'): return T(9, PH - 9, PW - 18, 5, [('fol', f'{sec}\t{n:02d}')], color)
def head(num, sec, title, sub, color='ink', y=12):
    return [T(9, y, 88, 5, [('sec', f'{num}  {sec}')], color), T(9, y + 8, 88, 26, [('h2', title), ('sub', sub)], color)]

# ------------------------------------------------------------------ raster assets drawn here (backgrounds, level circles)
def png(path, w, h, px):   # px(x, y) -> (r, g, b, a)
    raw = b''.join(b'\x00' + bytes(v for x in range(w) for v in px(x, y)) for y in range(h))
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw, 9)) + ch(b'IEND', b''))
def lerp(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))
def stops(st, t):
    for (a, ca), (b, cb) in zip(st, st[1:]):
        if t <= b: return lerp(ca, cb, (t - a) / (b - a or 1))
    return st[-1][1]
hexc = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
# 02-frame gradient (Figma 02-1): #F9B9E7 0 · #F56BA7 24% · #9F617F 54% · #374A31 82% · #DFE5DC 100%, plus the soft pink glow top-left
WHY = [(0, hexc('#F9B9E7')), (.24, hexc('#F56BA7')), (.54, hexc('#9F617F')), (.82, hexc('#374A31')), (1, hexc('#DFE5DC'))]
def why_px(x, y, w=448, h=952):
    c = stops(WHY, y / (h - 1)); gx, gy = (x - w * .18) / (w * .36), (y - h * .25) / (h * .41); g = max(0, 1 - math.hypot(gx, gy)) * .59
    c = lerp(c, hexc('#F9B9E7'), g); return tuple(int(v) for v in c) + (255,)
png(f'{LNK}/bg_why.png', 448, 952, why_px)
LVC = {'blue': ('#eef3ff', '#2f6bff', '#8fb3ff'), 'yellow': ('#fffbe6', '#ffb800', '#ffdd55'), 'orange': ('#fff0e6', '#ff5a0a', '#ffb489'), 'red': ('#fff0f4', '#ff1450', '#ff92b2')}
for k, (core, mid, halo) in LVC.items():
    st = [(0, hexc(core) + (255,)), (.13, hexc(mid) + (242,)), (.4, hexc(mid) + (128,)), (.7, hexc(halo) + (46,)), (1, hexc(halo) + (0,))]
    png(f'{LNK}/lv_{k}.png', 240, 240, lambda x, y: tuple(int(v) for v in stops(st, min(1, math.hypot(x - 119.5, y - 119.5) / 120))))

def chrome_pdf(html_path, pdf_path):
    subprocess.run([CHROME, '--headless', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer', '--virtual-time-budget=6000',
                    f'--print-to-pdf={pdf_path}', 'file://' + html_path], env=ENV, capture_output=True, timeout=180)
def svg_to_pdf(svg, pdf):
    s = open(svg).read(); w, h = re.search(r'width="([\d.]+)" height="([\d.]+)"', s).groups()
    tmp = svg + '.html'
    open(tmp, 'w').write(f'<!doctype html><style>@page{{size:{w}pt {h}pt;margin:0}}html,body{{margin:0}}svg{{display:block;width:{w}pt;height:{h}pt}}</style>{s}')
    chrome_pdf(tmp, pdf); os.remove(tmp)
for n in ('map_location', 'map_river', 'map_route', 'profile'):
    svg_to_pdf(os.path.join(HERE, 'gis', n + '.svg'), f'{LNK}/{n}.pdf'); shutil.copy(os.path.join(HERE, 'gis', n + '.svg'), f'{LNK}/{n}.svg')
# 03-frame background (Figma 03-1 gradients and inner glow), rendered from the app's bg03.svg
shutil.copy(os.path.join(HERE, '..', 'app', 'assets', 'pages', 'bg03.svg'), f'{LNK}/bg_hand.svg')
svg_to_pdf(f'{LNK}/bg_hand.svg', f'{LNK}/bg_hand.pdf')
# Figma question mark (the outline used in the app title)
APP = open(os.path.join(HERE, '..', 'app', 'index.html'), encoding='utf-8').read()
QM = re.search(r'<path id="askQ" d="([^"]+)"', APP).group(1)
open(f'{LNK}/qmark.svg', 'w').write(f'<svg xmlns="http://www.w3.org/2000/svg" width="19" height="28" viewBox="340 668 19 28"><path d="{QM}" fill="#FFF9ED"/></svg>')
svg_to_pdf(f'{LNK}/qmark.svg', f'{LNK}/qmark.pdf')

def gmaps(x, y, w, h, what, ll, color='ink'):
    return [RECT(x, y, w, h, None, 3, color, True, .3), T(x + 4, y + h / 2 - 9, w - 8, 18, [('lab', f'Google Maps 截图：{what}'), ('lab', f'坐标 {ll}'), ('lab', '左下角保留 © Google')], color, align='center')]

# ------------------------------------------------------------------ pages
s = SH['school']; vill = SH['village']; fire = SH['fire']
P = []
P.append([BG('bg_why.png'), T(9, 12, 88, 5, [('sec', '沈家庵村 · 涞水 · 拒马河')], 'cream'),
          T(9, 62, 88, 62, [('h1', 'What\u2028do you\u2028see')], 'cream'), IMG(32.8, 90.2, 6.4, 9.4, 'qmark.pdf'),
          T(9, 132, 88, 20, [('body', '一个让全村一起看天、看水的洪水预警工具'), ('en', 'A village flood early-warning tool built on what people see, hear and remember.')], 'cream'),
          T(9, PH - 9, 88, 5, [('fol', 'Booklet\t2026')], 'cream')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper'),
          T(9, 12, 88, 5, [('sec', '01  Statement')]),
          T(9, 22, 88, 190, [('h2', '洪水来之前，\u2028村子其实早就知道。'), ('body', ''),
             ('body', '山戴了帽，溪水变黄，燕子飞得很低。村里的老人一眼就看得出来，这些说法一代代传下来，变成了谚语。'),
             ('body', '可是这些知识只在嘴上。说的人越来越少，听的人越来越少；真到下大雨的夜里，也没有一个地方能把大家看到的事情放在一起。'),
             ('body', '**What do you see?** 把每一位村民变成一个观察点：把看到、听到的说出来，老人的谚语和真实雨量一起判断，告诉全村现在是什么等级、该做什么、往哪里走。'), ('body', ''),
             ('en', 'Before a flood, the village already knows. This tool lets everyone report what they notice, and turns old sayings and real rainfall into one clear alert.')]),
          folio(2, 'Statement')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'white'), T(9, 12, 88, 5, [('sec', '01  Statement · 老人说')]),
          T(30, 46, 52, 150, [('vert', '有雨山戴帽\u2028无雨云拦腰')], 'blue', vertical=True),
          T(9, 196, 88, 22, [('small', '山顶被云盖住，说明山里水汽多。要接着看云是不是继续变低、变厚。'), ('en', '出处：中国天气网；水利部山洪防御科普资料')]),
          folio(3, 'Statement')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('02', 'Why', '村子就在河边', 'The village sits on the Juma River') +
         [T(9, 44, 88, 14, [('body', '沈家庵村在涞水，紧挨拒马河。山里下的雨，会顺着沟谷和河道很快下来。')]),
          IMG(9, 60, 88, 88 * 340 / 250, 'map_location.pdf', 3),
          T(9, 182, 88, 30, [('lab', '实线：家到集贤小学；虚线：到村委会、防火站。'), ('lab', '地图：OpenStreetMap 道路、水系、房屋；DEM 山体阴影。')]),
          folio(4, 'Why')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('02', 'Why', '河边哪里会先淹', 'Land close to the river level') +
         [IMG(9, 44, 88, 88 * 300 / 250, 'map_river.pdf', 3),
          T(9, 152, 88, 24, [('small', '颜色是地面比附近河道高多少：红色不到 3 m，橙色 3–6 m，黄色 6–10 m。按 30 m 精度的 DEM 估算，只是示意，要到现场核对。')])] +
         gmaps(9, 178, 88, 34, '沈家庵村卫星图', '39.5901, 115.6815') + [folio(5, 'Why')])
P.append([BG('bg_why.png')] + head('02', 'Why', '她走得慢', 'She walks slowly', 'cream') +
         [T(9, 44, 88, 24, [('body', '她 64 岁，住在一渡新新小镇 1 期，拄拐杖，出门要人陪。村里留下的多是像她这样的老人：走得慢，但最会看天。')], 'cream'),
          T(9, 76, 88, 22, [('num', '0.6 m/s'), ('lab', '她的步行速度；雨天或夜里按 0.5 m/s')], 'cream'),
          T(9, 106, 88, 22, [('num', f'{s["dist"] / 1000:.1f} km'), ('lab', '从家到集贤小学')], 'cream'),
          T(9, 136, 88, 22, [('num', f'{s["t0.6"]:.0f} 分钟'), ('lab', f'走过去要多久；雨天或夜里 {s["t0.5"]:.0f} 分钟')], 'cream'),
          T(9, 172, 88, 20, [('body', '等河水涨了再走，她就来不及了。')], 'cream'), folio(6, 'Why', 'cream')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'mapbg')] + head('03', 'Tool', '看 · 听 · 察', 'See · Hear · Notice') +
         [T(9, 44, 88, 18, [('body', '首页只问一个问题，三个动词轮流出现。按住麦克风说一句话就行，不用打字。')])] +
         sum([[RECT(9, 70 + i * 44, 88, 38, 'white', 4), T(14, 76 + i * 44, 78, 28, [('q', q), ('small', c)])]
              for i, (q, c) in enumerate([('What do you see?', '看：云、水。山戴帽、钩钩云、溪水变黄'), ('What do you hear?', '听：天空、声音。夜里闷雷、山谷轰鸣'), ('What do you notice?', '察：动物、地面。燕子低飞、蚂蚁搬家、山坡裂缝')])], []) +
         [folio(7, 'Tool')])
flow = [('居民报告', '邻居说出看到的现象，地图上出现一个点', 'white', 'ink'), ('老人的谚语', '23 条天气征兆，8 种河水和山坡异常', 'white', 'ink'),
        ('真实雨量', 'Open-Meteo，村子坐标，每 15 分钟更新', 'white', 'ink'), ('全村一个等级', '蓝 · 黄 · 橙 · 红', 'dark', 'cream')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'mapbg')] + head('03', 'Tool', '它怎么判断', 'A rule engine, not AI') +
         sum([[RECT(9, 48 + i * 32, 88, 22, f, 4), T(14, 51.5 + i * 32, 78, 16, [('bold', a), ('small', b)], c),
               T(9, 70.5 + i * 32, 88, 9, [('numS', ['+', '+', '↓', ''][i])], 'ink2', align='center')] for i, (a, b, f, c) in enumerate(flow)], []) +
         [T(9, 180, 88, 30, [('small', '天气征兆单独出现，最多到蓝色。黄色要大雨加两种不同征兆，或者暴雨。河水、山坡异常直接到橙色。征兆 6 小时内有效，河水和山坡异常 3 小时内有效。')]), folio(8, 'Tool')])
lv = [('blue', '蓝', '出现任何一条老人说的天气征兆，或开始下雨', 'blue'), ('yellow', '黄', '大雨（24 小时 ≥ 25 mm）加 2 种不同征兆；或者暴雨（24 小时 ≥ 50 mm，或预报 12 小时 ≥ 50 mm）', 'yellowT'),
      ('orange', '橙', '河水或山坡异常：清水变黄、溪水突涨或断流、山坡裂缝', 'orange'), ('red', '红', '山洪响、泥石流、地面震动；或河水异常加暴雨', 'red')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('03', 'Tool', '四个等级', 'Four levels') +
         sum([[IMG(6, 46 + i * 40, 26, 26, f'lv_{k}.png'), T(34, 50 + i * 40, 63, 34, [('bold', n), ('small', t)], c)] for i, (k, n, t, c) in enumerate(lv)], []) +
         [T(9, 206, 88, 8, [('lab', '降雨分级参考 GB/T 28592-2012《降水量等级》，数值待核对。')], 'ink2'), folio(9, 'Tool')])
steps = [('看到、听到就说', '山戴帽、水变黄、夜里闷雷、燕子低飞，都算。'), ('按住麦克风', '说一句话就行。往上滑可以取消。'), ('确认', '屏幕会显示它听懂的现象，点确认。'),
         ('看地图上的点', '你的报告变成地图上的一个点，邻居都能看到。'), ('看右上角 BE ALERT', '它的颜色就是全村现在的等级。')]
P.append([IMG(-BLEED, -BLEED, PW + 6, PH + 6, 'bg_hand.pdf')] + head('04', 'Handbook on how', '怎么报告', 'How to report', 'cream') +
         sum([[RECT(9, 50 + i * 32, 88, .25, 'cream', op=40), T(9, 54 + i * 32, 12, 14, [('step', str(i + 1))], 'cream'), T(22, 55 + i * 32, 75, 24, [('bold', a), ('small', b)], 'cream')] for i, (a, b) in enumerate(steps)], []) +
         [folio(10, 'Handbook', 'cream')])
acts = [('blue', '蓝 · 留意', '山地天气可能发生变化，请开始关注云层和天气变化。', 'blue'), ('yellow', '黄 · 准备', '天气可能向强降雨发展，请准备避险，远离河沟和低洼区域。', 'yellowT'),
        ('orange', '橙 · 离开河沟', '请立即远离河道、沟谷和危险坡体，向安全地点转移。', 'orange'), ('red', '红 · 立即撤离', '立即向沟谷两侧高处撤离，不要停留观察，不要返回取物。', 'red')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('04', 'Handbook on how', '每一级做什么', 'What to do at each level') +
         sum([[RECT(9, 48 + i * 38, 88, .25, 'ink', op=20), RECT(9, 54 + i * 38, 5, 5, a[0], 2.5), T(18, 52.5 + i * 38, 79, 30, [('bold', a[1]), ('body', a[2])], a[3])] for i, a in enumerate(acts)], []) +
         [T(9, 205, 88, 10, [('bold', '她走得慢，黄色就要动身。')]), folio(11, 'Handbook')])
P.append([IMG(-BLEED, -BLEED, PW + 6, PH + 6, 'bg_hand.pdf')] + head('04', 'Handbook on how', '往哪里走', f'{s["dist"] / 1000:.1f} km · {s["t0.6"]:.0f} 分钟 · 雨天或夜里 {s["t0.5"]:.0f} 分钟', 'cream') +
         [IMG(9, 44, 88, 88 * 250 / 270, 'map_route.pdf', 3),
          RECT(9, 129, 88, 88 * 120 / 270 + 4, 'white', 3), IMG(9, 131, 88, 88 * 120 / 270, 'profile.pdf'),
          T(9, 176, 88, 36, [('small', f'圆圈里的数字是按她的速度走了几分钟。没有台阶，全程爬升 {s["up"]:.0f} m，不过河，离河 {s["river"]:.0f} m。'),
                             ('small', f'最低点在村中心（{ST["low"]} m）。下雨时先看这一段有没有积水，不要蹚水。')], 'cream'), folio(12, 'Handbook', 'cream')])
rows = [('集贤小学\u2028推荐', s), ('村委会\u2028最近，比家低 12 m', vill), ('防火站\u2028前两个去不了时', fire)]
tbl = [RECT(9, 46, 88, .25, 'cream', op=50), T(9, 47.5, 30, 5, [('lab', '避难点')], 'cream'), T(40, 47.5, 16, 5, [('lab', '距离')], 'cream'),
       T(57, 47.5, 20, 5, [('lab', '步行（雨夜）')], 'cream'), T(80, 47.5, 17, 5, [('lab', '离河')], 'cream')]
for i, (n, d) in enumerate(rows):
    y = 55 + i * 17
    tbl += [RECT(9, y - 1.5, 88, .25, 'cream', op=50), T(9, y, 30, 14, [('small', n)], 'cream'), T(40, y, 16, 10, [('numS', f'{d["dist"] / 1000:.1f}')], 'cream'),
            T(57, y, 22, 12, [('small', f'{d["t0.6"]:.0f} 分\u2028({d["t0.5"]:.0f} 分)')], 'cream'), T(80, y, 17, 10, [('small', f'{d["river"]:.0f} m')], 'cream')]
sup = [('厕所', '6'), ('饮用水（18.9 L 桶）', '60'), ('床位 · 被子 · 垫子', '120'), ('餐', '1080'), ('急救包', '待确认')]
tbl += [T(9, 110, 88, 6, [('bold', '集贤小学里有什么（按 120 人、住 3 天）')], 'cream')]
for i, (a, b) in enumerate(sup):
    y = 119 + i * 8
    tbl += [RECT(9, y - 1.2, 88, .25, 'cream', op=50), T(9, y, 60, 6, [('small', a)], 'cream'), T(70, y, 27, 6, [('small', b)], 'cream', align='right')]
P.append([IMG(-BLEED, -BLEED, PW + 6, PH + 6, 'bg_hand.pdf')] + [T(9, 12, 88, 5, [('sec', '04  Handbook on how')], 'cream'), T(9, 20, 88, 22, [('h2', '三个地方可以去'), ('sub', 'Three shelters')], 'cream')] + tbl +
         gmaps(9, 164, 88, 46, '集贤小学卫星图或街景', f'{s["pt"][1]}, {s["pt"][0]}', 'cream') + [folio(13, 'Handbook', 'cream')])
card = [('blue', '天', '有雨山戴帽，无雨云拦腰\u2028天上钩钩云，地下雨淋淋\u2028天上灰布悬，雨丝定连绵', 'blue'),
        ('green', '动物 · 家里', '燕子低飞要下雨\u2028蚂蚁搬家蛇过道，大雨不久就来到\u2028水缸穿裙，大雨淋淋', 'green'),
        ('orange', '水 · 山（马上离开）', '清水忽变黄，山洪在上方\u2028溪水突然涨，树枝顺水淌\u2028溪水突然断，山沟莫久看', 'orange'),
        ('red', '马上往高处跑', '山洪响，河水涨', 'red')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'white')] + head('04', 'Handbook on how', '记住这几句', 'Sayings to remember · 剪下来贴在门后') +
         [RECT(9, 46, 88, 168, 'paper', 4, 'ink', True, .3)] +
         sum([[RECT(15, 55 + i * 40, 4, 4, c[0], 2), T(22, 53 + i * 40, 72, 36, [('bold', c[1]), ('prov', c[2])], c[3])] for i, c in enumerate(card)], []) +
         [folio(14, 'Handbook')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper'), T(9, 12, 88, 5, [('sec', 'Notes')]),
          T(9, 20, 88, 100, [('h2', '还要核实的'), ('sub', 'To confirm'), ('small', ''),
             ('small', '· 雨量等级参考 GB/T 28592-2012《降水量等级》，数值待核对原文'), ('small', '· 物资按 120 人、3 天、18.9 L 一桶估算，待村委会确认'),
             ('small', '· 村委会、防火站的物资还不知道'), ('small', '· 河边低地图按 30 m DEM 估算，要实地核对'), ('small', '· 动物和家里的谚语出处待核实')]),
          T(9, 120, 88, 90, [('h2', '数据来源'), ('sub', 'Sources'), ('small', ''),
             ('small', '道路、水系、房屋：OpenStreetMap'), ('small', '高程：DEM（1 角秒，约 30 m）'), ('small', '雨量：Open-Meteo（模型数据，不是雨量站实测）'),
             ('small', '避难所物资：Sphere Handbook 2018'), ('small', '谚语解释：中国天气网、水利部、国家应急广播、各地应急管理局科普资料')]),
          folio(15, 'Notes')])
P.append([BG('bg_why.png'), T(9, 150, 88, 30, [('h2', '老人说的话，\u2028是村子自己的预警。')], 'cream'),
          T(9, 178, 88, 6, [('en', 'What do you see? · 沈家庵村洪水预警')], 'cream'),
          RECT(9, 188, 24, 24, None, 2, 'cream', True, .3), T(9, 197, 24, 8, [('lab', '二维码')], 'cream', align='center')])
assert len(P) == 16

# ------------------------------------------------------------------ HTML preview
def css_style(n):
    f, st, sz, ld, tr, caps = PS[n]
    w = {'Light': 300, 'Regular': 400, 'Bold': 700}[st]
    fam = {'Inter': "'Inter','Noto Sans SC'", 'Hanuman': "'Hanuman','Noto Serif SC'"}.get(f, f"'{f}'")
    return f'.{n}{{font-family:{fam};font-weight:{w};font-size:{sz}pt;line-height:{ld}pt;letter-spacing:{tr / 1000}em;{"text-transform:uppercase;" if caps else ""}margin:0}}'
rgb = lambda c: 'rgb(%d,%d,%d)' % SW[c]
def runs(t):
    t = html.escape(t).replace('\u2028', '<br>'); return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t) or '&nbsp;'
def h_item(it):
    b = f'left:{it["x"]}mm;top:{it["y"]}mm;width:{it["w"]}mm;height:{it["h"]}mm;'
    if it['k'] == 'rect':
        return (f'<div style="position:absolute;{b}border-radius:{it["r"]}mm;{"background:" + rgb(it["fill"]) + ";" if it["fill"] else ""}'
                f'{"border:" + str(it["sw"]) + "pt " + ("dashed " if it["dash"] else "solid ") + rgb(it["stroke"]) + ";box-sizing:border-box;" if it["stroke"] else ""}opacity:{it["op"] / 100}"></div>')
    if it['k'] == 'img':
        f = it['f'].replace('.pdf', '.svg') if it['f'].endswith('.pdf') else it['f']
        return f'<img src="Links/{f}" style="position:absolute;{b}object-fit:fill;border-radius:{it["r"]}mm">'
    ps = ''.join(f'<p class="{n}"{" style=text-align:" + it["align"] if it["align"] != "left" else ""}>{runs(t) if n != "fol" else "<span>" + "</span><span>".join(map(html.escape, t.split(chr(9)))) + "</span>"}</p>' for n, t in it['paras'])
    return f'<div style="position:absolute;{b}color:{rgb(it["color"])};{"writing-mode:vertical-rl;" if it["vertical"] else ""}">{ps}</div>'
fonts = f'''@font-face{{font-family:Inter;src:url(../../app/assets/fonts/Inter.ttf)}}@font-face{{font-family:Hanuman;src:url(../../app/assets/fonts/Hanuman.ttf)}}
@font-face{{font-family:'Noto Sans SC';src:url(../fonts/NotoSansSC-Regular.otf);font-weight:400}}@font-face{{font-family:'Noto Sans SC';src:url(../fonts/NotoSansSC-Bold.otf);font-weight:700}}
@font-face{{font-family:'Noto Serif SC';src:url(../fonts/NotoSerifSC-Regular.otf)}}'''
doc = (f'<!doctype html><html lang="zh"><meta charset="utf-8"><style>{fonts}@page{{size:{PW}mm {PH}mm;margin:0}}*{{box-sizing:border-box}}body{{margin:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}}'
       f'.pg{{position:relative;width:{PW}mm;height:{PH}mm;overflow:hidden;break-after:page}}.fol{{display:flex;justify-content:space-between;opacity:.6}}'
       + ''.join(css_style(n) for n in PS) + '</style><body>' + ''.join(f'<section class="pg">{"".join(h_item(i) for i in p)}</section>' for p in P) + '</body></html>')
open(f'{OUT}/preview.html', 'w', encoding='utf-8').write(doc)

# ------------------------------------------------------------------ IDML
X = html.escape
NS = 'xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="16.0"'
HDR = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
pt = lambda v: round(v * MM, 3)
W, H = pt(PW), pt(PH)
uid = [0]
def nid(p): uid[0] += 1; return f'{p}{uid[0]}'
def path(x0, y0, x1, y1):
    pts = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]
    return ('<Properties><PathGeometry><GeometryPathType PathOpen="false"><PathPointArray>' +
            ''.join(f'<PathPointType Anchor="{x} {y}" LeftDirection="{x} {y}" RightDirection="{x} {y}"/>' for x, y in pts) +
            '</PathPointArray></GeometryPathType></PathGeometry></Properties>')
def corners(r):
    if not r: return ''
    r = pt(r); return ''.join(f' {c}CornerOption="RoundedCorner" {c}CornerRadius="{r}"' for c in ('TopLeft', 'TopRight', 'BottomLeft', 'BottomRight'))
def png_size(f):
    d = open(f, 'rb').read(24); return struct.unpack('>II', d[16:24])
def pdf_size(f):
    m = re.search(rb'/MediaBox\s*\[\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*\]', open(f, 'rb').read()); a = list(map(float, m.groups())); return a[2] - a[0], a[3] - a[1]
stories = []
def story_xml(sid, it):
    out = []
    for n, t in it['paras']:
        al = {'left': '', 'center': ' Justification="CenterAlign"', 'right': ' Justification="RightAlign"'}[it['align']]
        out.append(f'<ParagraphStyleRange AppliedParagraphStyle="ParagraphStyle/{n}" FillColor="Color/{it["color"]}"{al}>')
        parts = re.split(r'(\*\*.+?\*\*)', t) if t else ['']
        for k, p in enumerate(parts):
            bold = p.startswith('**'); p = p[2:-2] if bold else p
            style = ' FontStyle="Bold"' if bold else ''
            out.append(f'<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/[No character style]"{style}><Content>{X(p)}</Content></CharacterStyleRange>')
        out.append('<CharacterStyleRange AppliedCharacterStyle="CharacterStyle/$ID/[No character style]"><Br/></CharacterStyleRange></ParagraphStyleRange>')
    orient = 'Vertical' if it['vertical'] else 'Horizontal'
    return (HDR + f'<idPkg:Story {NS}><Story Self="{sid}" AppliedTOCStyle="n" UserText="true" IsEndnoteStory="false" TrackChanges="false" StoryTitle="$ID/" AppliedNamedGrid="n">'
            f'<StoryPreference OpticalMarginAlignment="false" OpticalMarginSize="12" FrameType="TextFrameType" StoryOrientation="{orient}" StoryDirection="LeftToRightDirection"/>'
            f'<InCopyExportOption IncludeGraphicProxies="true" IncludeAllResources="false"/>' + ''.join(out) + '</Story></idPkg:Story>')
def item_xml(it, ox, oy):
    x0, y0 = ox + pt(it['x']), oy + pt(it['y']); x1, y1 = x0 + pt(it['w']), y0 + pt(it['h'])
    if it['k'] == 'rect':
        fill = f'Color/{it["fill"]}' if it['fill'] else 'Swatch/None'; stroke = f'Color/{it["stroke"]}' if it['stroke'] else 'Swatch/None'
        dash = ' StrokeType="StrokeStyle/$ID/Dashed"' if it['dash'] else ''
        tr = f'<TransparencySetting><BlendingSetting Opacity="{it["op"]}"/></TransparencySetting>' if it['op'] != 100 else ''
        return (f'<Rectangle Self="{nid("r")}" ContentType="Unassigned" FillColor="{fill}" StrokeColor="{stroke}" StrokeWeight="{it["sw"] if it["stroke"] else 0}"{dash}{corners(it["r"])} '
                f'ItemTransform="1 0 0 1 0 0" AppliedObjectStyle="ObjectStyle/$ID/[None]">{path(x0, y0, x1, y1)}{tr}</Rectangle>')
    if it['k'] == 'img':
        f = it['f']; fp = os.path.join(LNK, f)
        if f.endswith('.pdf'): gw, gh = pdf_size(fp); tag, fmt, extra = 'PDF', '$ID/Adobe Portable Document Format (PDF)', '<PDFAttribute PageNumber="1" PDFCrop="CropMedia" TransparentBackground="true"/>'
        else: gw, gh = png_size(fp); tag, fmt, extra = 'Image', '$ID/Portable Network Graphics (PNG)', ''
        sx, sy = (x1 - x0) / gw, (y1 - y0) / gh
        return (f'<Rectangle Self="{nid("r")}" ContentType="GraphicType" FillColor="Swatch/None" StrokeColor="Swatch/None" StrokeWeight="0"{corners(it["r"])} ItemTransform="1 0 0 1 0 0" AppliedObjectStyle="ObjectStyle/$ID/[Normal Graphics Frame]">'
                f'{path(x0, y0, x1, y1)}<FrameFittingOption FittingOnEmptyFrame="FillProportionally"/>'
                f'<{tag} Self="{nid("g")}" ItemTransform="{sx:.6f} 0 0 {sy:.6f} {x0} {y0}"><Properties><GraphicBounds Left="0" Top="0" Right="{gw}" Bottom="{gh}"/></Properties>{extra}'
                f'<Link Self="{nid("l")}" LinkResourceURI="file:Links/{f}" LinkResourceFormat="{fmt}" StoredState="Normal" LinkClassID="35906" LinkClientID="257" LinkResourceModified="false" LinkObjectModified="false" ShowInUI="true" CanEmbed="true" CanUnembed="true" CanPackage="true" ImportPolicy="NoAutoImport" ExportPolicy="NoAutoExport"/>'
                f'</{tag}></Rectangle>')
    sid = nid('st'); stories.append((sid, story_xml(sid, it)))
    return (f'<TextFrame Self="{nid("tf")}" ParentStory="{sid}" PreviousTextFrame="n" NextTextFrame="n" ContentType="TextType" ItemTransform="1 0 0 1 0 0" AppliedObjectStyle="ObjectStyle/$ID/[Normal Text Frame]">'
            f'{path(x0, y0, x1, y1)}<TextFramePreference TextColumnCount="1" AutoSizingType="Off" VerticalJustification="TopAlign" FirstBaselineOffset="AscentOffset" InsetSpacing="0 0 0 0"/></TextFrame>')

# spreads: page 1 alone (right), then 2-3 ... 14-15, page 16 alone (left)
groups = [[0]] + [[i, i + 1] for i in range(1, 15, 2)] + [[15]]
spreads = []
pno = 0
for gi, g in enumerate(groups):
    pages_xml = []; items = []
    for j, pi in enumerate(g):
        left = len(g) == 2 and j == 0 or (len(g) == 1 and pi == 15)
        ox = -W if left else 0; oy = -H / 2
        pages_xml.append(f'<Page Self="pg{pi + 1}" Name="{pi + 1}" AppliedTrapPreset="TrapPreset/$ID/kDefaultTrapStyleName" AppliedMaster="n" OverrideList="" TabOrder="" GridStartingPoint="TopOutside" UseMasterGrid="true" '
                         f'GeometricBounds="0 0 {H} {W}" ItemTransform="1 0 0 1 {ox} {oy}" MasterPageTransform="1 0 0 1 0 0"><Properties><PageColor type="enumeration">UseMasterColor</PageColor></Properties>'
                         f'<MarginPreference ColumnCount="1" ColumnGutter="12" Top="{pt(12)}" Bottom="{pt(12)}" Left="{pt(9)}" Right="{pt(9)}" ColumnDirection="Horizontal" ColumnsPositions="0 {W - 2 * pt(9)}"/></Page>')
        items += [item_xml(it, ox, oy) for it in P[pi]]
    bind = 'BindingLocation="1"' if len(g) == 2 else ('BindingLocation="0"' if g[0] == 0 else 'BindingLocation="1"')
    sx = f'Spread_sp{gi + 1}'
    spreads.append((sx, HDR + f'<idPkg:Spread {NS}><Spread Self="sp{gi + 1}" PageCount="{len(g)}" {bind} AllowPageShuffle="true" ShowMasterItems="true" PageTransitionType="None" FlattenerOverride="Default" ItemTransform="1 0 0 1 0 {gi * (H + 50)}">'
                    + ''.join(pages_xml) + ''.join(items) + '</Spread></idPkg:Spread>'))

def color(n, c): return f'<Color Self="Color/{n}" Model="Process" Space="RGB" ColorValue="{c[0]} {c[1]} {c[2]}" ColorOverride="Normal" AlternateSpace="NoAlternateColor" AlternateColorValue="" Name="{n}" ColorEditable="true" ColorRemovable="true" Visible="true" SwatchCreatorID="7937"/>'
graphic = (HDR + f'<idPkg:Graphic {NS}>'
           '<Color Self="Color/Black" Model="Process" Space="CMYK" ColorValue="0 0 0 100" ColorOverride="Specialblack" AlternateSpace="NoAlternateColor" AlternateColorValue="" Name="Black" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>'
           '<Color Self="Color/Paper" Model="Process" Space="CMYK" ColorValue="0 0 0 0" ColorOverride="Specialpaper" AlternateSpace="NoAlternateColor" AlternateColorValue="" Name="Paper" ColorEditable="true" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>'
           '<Color Self="Color/Registration" Model="Registration" Space="CMYK" ColorValue="100 100 100 100" ColorOverride="Specialregistration" AlternateSpace="NoAlternateColor" AlternateColorValue="" Name="Registration" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>'
           + ''.join(color(n, c) for n, c in SW.items()) +
           '<Ink Self="Ink/$ID/Process Cyan" Name="$ID/Process Cyan" Angle="75" ConvertToProcess="false" Frequency="70" NeutralDensity="0.61" PrintInk="true" TrapOrder="1" InkType="Normal"/>'
           '<Ink Self="Ink/$ID/Process Magenta" Name="$ID/Process Magenta" Angle="15" ConvertToProcess="false" Frequency="70" NeutralDensity="0.76" PrintInk="true" TrapOrder="2" InkType="Normal"/>'
           '<Ink Self="Ink/$ID/Process Yellow" Name="$ID/Process Yellow" Angle="0" ConvertToProcess="false" Frequency="70" NeutralDensity="0.16" PrintInk="true" TrapOrder="3" InkType="Normal"/>'
           '<Ink Self="Ink/$ID/Process Black" Name="$ID/Process Black" Angle="45" ConvertToProcess="false" Frequency="70" NeutralDensity="1.7" PrintInk="true" TrapOrder="4" InkType="Normal"/>'
           '<Swatch Self="Swatch/None" Name="None" ColorEditable="false" ColorRemovable="false" Visible="true" SwatchCreatorID="7937"/>'
           '<StrokeStyle Self="StrokeStyle/$ID/Solid" Name="$ID/Solid"/><StrokeStyle Self="StrokeStyle/$ID/Dashed" Name="$ID/Dashed"/>'
           '</idPkg:Graphic>')
fams = {}
for f, st, *_ in PS.values(): fams.setdefault(f, set()).add(st)
fonts_xml = HDR + f'<idPkg:Fonts {NS}>' + ''.join(
    f'<FontFamily Self="di{i}" Name="{X(f)}">' + ''.join(f'<Font Self="di{i}Font{j}" FontFamily="{X(f)}" Name="{X(f)} {s_}" PostScriptName="$ID/" Status="Installed" FontStyleName="{s_}" FontType="OpenTypeTT" WritingScript="0" FullName="{X(f)} {s_}" FullNameNative="{X(f)} {s_}" FontStyleNameNative="{s_}" PlatformName="$ID/" Version=""/>' for j, s_ in enumerate(sorted(sts))) + '</FontFamily>'
    for i, (f, sts) in enumerate(fams.items())) + '</idPkg:Fonts>'
def pstyle(n):
    f, st, sz, ld, tr, caps = PS[n]
    return (f'<ParagraphStyle Self="ParagraphStyle/{n}" Name="{n}" Imported="false" NextStyle="ParagraphStyle/{n}" KeyboardShortcut="0 0" FontStyle="{st}" PointSize="{sz}" Tracking="{tr}" '
            f'FillColor="Color/ink" Capitalization="{"AllCaps" if caps else "Normal"}" Hyphenation="false" SpaceAfter="{2 if n in ("body", "small") else 0}">'
            f'<Properties><BasedOn type="string">$ID/[No paragraph style]</BasedOn><PreviewColor type="enumeration">Nothing</PreviewColor><AppliedFont type="string">{X(f)}</AppliedFont><Leading type="unit">{ld}</Leading>'
            + ('<TabList type="list"><ListItem type="record"><Alignment type="enumeration">RightAlign</Alignment><AlignmentCharacter type="string">.</AlignmentCharacter><Leader type="string"></Leader><Position type="unit">' + str(round(pt(88), 2)) + '</Position></ListItem></TabList>' if n == 'fol' else '')
            + '</Properties></ParagraphStyle>')
styles = (HDR + f'<idPkg:Styles {NS}>'
          '<RootCharacterStyleGroup Self="u79"><CharacterStyle Self="CharacterStyle/$ID/[No character style]" Imported="false" SplitDocument="false" EmitCss="true" StyleUniqueId="$ID/" IncludeClass="true" Name="$ID/[No character style]"/></RootCharacterStyleGroup>'
          '<RootParagraphStyleGroup Self="u78"><ParagraphStyle Self="ParagraphStyle/$ID/[No paragraph style]" Name="$ID/[No paragraph style]" Imported="false" FontStyle="Regular" PointSize="12"><Properties><AppliedFont type="string">Noto Sans SC</AppliedFont></Properties></ParagraphStyle>'
          '<ParagraphStyle Self="ParagraphStyle/$ID/NormalParagraphStyle" Name="$ID/NormalParagraphStyle" Imported="false" NextStyle="ParagraphStyle/$ID/NormalParagraphStyle" KeyboardShortcut="0 0"><Properties><BasedOn type="string">$ID/[No paragraph style]</BasedOn><PreviewColor type="enumeration">Nothing</PreviewColor></Properties></ParagraphStyle>'
          + ''.join(pstyle(n) for n in PS) + '</RootParagraphStyleGroup>'
          '<RootCellStyleGroup Self="u8b"><CellStyle Self="CellStyle/$ID/[None]" AppliedParagraphStyle="ParagraphStyle/$ID/[No paragraph style]" Name="$ID/[None]"/></RootCellStyleGroup>'
          '<RootTableStyleGroup Self="u8d"><TableStyle Self="TableStyle/$ID/[No table style]" Name="$ID/[No table style]"/><TableStyle Self="TableStyle/$ID/[Basic Table]" Name="$ID/[Basic Table]"/></RootTableStyleGroup>'
          '<RootObjectStyleGroup Self="u95"><ObjectStyle Self="ObjectStyle/$ID/[None]" Name="$ID/[None]"/><ObjectStyle Self="ObjectStyle/$ID/[Normal Graphics Frame]" Name="$ID/[Normal Graphics Frame]"/>'
          '<ObjectStyle Self="ObjectStyle/$ID/[Normal Text Frame]" Name="$ID/[Normal Text Frame]"/><ObjectStyle Self="ObjectStyle/$ID/[Normal Grid]" Name="$ID/[Normal Grid]"/></RootObjectStyleGroup>'
          '</idPkg:Styles>')
prefs = (HDR + f'<idPkg:Preferences {NS}>'
         f'<DocumentPreference PageHeight="{H}" PageWidth="{W}" PagesPerDocument="16" FacingPages="true" DocumentBleedTopOffset="{pt(BLEED)}" DocumentBleedBottomOffset="{pt(BLEED)}" '
         f'DocumentBleedInsideOrLeftOffset="{pt(BLEED)}" DocumentBleedOutsideOrRightOffset="{pt(BLEED)}" DocumentBleedUniformSize="true" SlugTopOffset="0" SlugBottomOffset="0" SlugInsideOrLeftOffset="0" SlugRightOrOutsideOffset="0" '
         'DocumentSlugUniformSize="false" PreserveLayoutWhenShuffling="true" AllowPageShuffle="true" OverprintBlack="true" PageBinding="LeftToRight" ColumnDirection="Horizontal" ColumnGuideLocked="true" MasterTextFrame="false" SnippetImportUsesOriginalLocation="false" Intent="PrintIntent" StartPageNumber="1"/>'
         f'<MarginPreference ColumnCount="1" ColumnGutter="12" Top="{pt(12)}" Bottom="{pt(12)}" Left="{pt(9)}" Right="{pt(9)}" ColumnDirection="Horizontal" ColumnsPositions="0 {W - 2 * pt(9)}"/>'
         '<ViewPreference HorizontalMeasurementUnits="Millimeters" VerticalMeasurementUnits="Millimeters" LineMeasurementUnits="Points" TextSizeMeasurementUnits="Points" TypographicMeasurementUnits="Points" PrintDialogMeasurementUnits="Millimeters" CursorKeyIncrement="0.25" GuideSnaptoZone="4" ShowFrameEdges="true" ShowRulers="true"/>'
         '</idPkg:Preferences>')
designmap = (HDR + '<?aid style="50" type="document" readerVersion="6.0" featureSet="257" product="16.0(55)" ?>\n'
             f'<Document xmlns:idPkg="http://ns.adobe.com/AdobeInDesign/idml/1.0/packaging" DOMVersion="16.0" Self="d" StoryList="{" ".join(s for s, _ in stories)}" ZeroPoint="0 0" ActiveLayer="uLayer" '
             'CMYKProfile="Coated FOGRA39 (ISO 12647-2:2004)" RGBProfile="sRGB IEC61966-2.1" SolidColorIntent="UseColorSettings" AfterBlendingIntent="UseColorSettings" DefaultImageIntent="UseColorSettings" '
             'RGBPolicy="PreserveEmbeddedProfiles" CMYKPolicy="CombinationOfPreserveAndSafeCmyk" AccurateLABSpots="false">'
             '<Language Self="Language/$ID/English%3a USA" Name="$ID/English: USA" SingleQuotes="&#x2018;&#x2019;" DoubleQuotes="&#x201c;&#x201d;" PrimaryLanguageName="$ID/English" SublanguageName="$ID/USA" Id="269" HyphenationVendor="Hunspell" SpellingVendor="Hunspell"/>'
             '<idPkg:Graphic src="Resources/Graphic.xml"/><idPkg:Fonts src="Resources/Fonts.xml"/><idPkg:Styles src="Resources/Styles.xml"/><idPkg:Preferences src="Resources/Preferences.xml"/>'
             '<Layer Self="uLayer" Name="Layer 1" Visible="true" Locked="false" IgnoreWrap="false" ShowGuides="true" LockGuides="false" UI="true" Expendable="true" Printable="true"><Properties><LayerColor type="enumeration">LightBlue</LayerColor></Properties></Layer>'
             + ''.join(f'<idPkg:Spread src="Spreads/{sx}.xml"/>' for sx, _ in spreads) +
             '<Section Self="sec1" Length="16" Name="" ContinueNumbering="false" IncludeSectionPrefix="false" PageNumberStyle="Arabic" PageStart="pg1" SectionPrefix="" PageNumberStart="1" Marker="" AlternateLayoutLength="16" AlternateLayout="Letter V"/>'
             + ''.join(f'<idPkg:Story src="Stories/Story_{s}.xml"/>' for s, _ in stories) + '</Document>')
container = HDR + '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="designmap.xml" media-type="text/xml"/></rootfiles></container>'
idml = f'{OUT}/booklet.idml'
with zipfile.ZipFile(idml, 'w') as z:
    z.writestr(zipfile.ZipInfo('mimetype'), 'application/vnd.adobe.indesign-idml-package', compress_type=zipfile.ZIP_STORED)
    for name, data in [('META-INF/container.xml', container), ('designmap.xml', designmap), ('Resources/Graphic.xml', graphic), ('Resources/Fonts.xml', fonts_xml),
                       ('Resources/Styles.xml', styles), ('Resources/Preferences.xml', prefs)] + [(f'Spreads/{a}.xml', b) for a, b in spreads] + [(f'Stories/Story_{a}.xml', b) for a, b in stories]:
        z.writestr(name, data.encode('utf-8'), compress_type=zipfile.ZIP_DEFLATED)
print('idml', os.path.getsize(idml), 'stories', len(stories), 'spreads', len(spreads))
