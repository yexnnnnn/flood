#!/usr/bin/env python3
"""Build app/index.html from template.html + icon paths exported from Figma + the proverb library in v2/design.py."""
import json, os, sys, io, contextlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'v2'))
with contextlib.redirect_stdout(io.StringIO()):
    import design as D

icons = json.load(open(os.path.join(HERE, 'assets', 'icons.json')))
mic = json.load(open(os.path.join(HERE, 'assets', 'mic.json')))
qmark = json.load(open(os.path.join(HERE, 'assets', 'title_paths.json')))['q']

# keywords residents might actually say for each sign (spoken, everyday words)
KW = {
    '01': ['戴帽', '山顶有云', '云盖住山', '云罩着山', '山头被云', '山被云盖'],
    '02': ['钩钩云', '钩卷云', '钩子云', '钩状'],
    '03': ['宝塔云', '宝塔', '堡状', '城堡云', '塔一样'],
    '04': ['云交云', '云往两边', '两层云', '云交错', '云来回'],
    '05': ['棉花云', '棉花', '絮状', '一团一团'],
    '06': ['灰布', '灰蒙蒙', '满天灰', '阴沉沉', '天很阴'],
    '07': ['朝霞', '早霞', '早上天红', '早晨天红', '东边红'],
    '08': ['落日', '太阳落山', '乌云接', '夕阳被', '西边乌云'],
    '09': ['闷热', '好闷', '很闷', '闷得', '喘不过气', '潮乎乎'],
    '10': ['闷雷', '打雷', '雷声', '轰隆'],
    '11': ['变黄', '变浑', '浑了', '黄泥水', '水变色', '泥水'],
    '12': ['涨水', '水涨', '突然涨', '树枝', '柴草', '漂下来'],
    '13': ['断流', '没水了', '水变小', '水少了', '干了', '不流了'],
    '14': ['山洪响', '轰鸣', '巨响', '石头撞', '轰轰', '响声'],
    '15': ['裂缝', '落石', '掉石头', '掉土', '渗水', '滚石'],
}
signs = [dict(id=k, kw=v, f=D.SIG[k]['f'], why=D.SIG[k]['why'], src=D.SIG[k]['src']) for k, v in KW.items()]

# ---- additional folk weather sayings (animals, things at home, sky). Widely circulated sayings; the exact
# written source is still to be verified except where noted. Explanations are the usual meteorological reading.
FOLK = '民间天气谚语 · 出处待核实'
EXTRA = [
    ('e1', 'E', '燕子低飞', '燕子低飞要下雨', '雨前空气湿度大，小飞虫翅膀受潮飞得低，燕子跟着低飞捕食。', FOLK, ['燕子低飞', '燕子飞得低', '燕子贴着地']),
    ('e2', 'E', '蚂蚁搬家', '蚂蚁搬家蛇过道，大雨不久就来到', '雨前湿度上升、气压降低，蚂蚁会把巢搬到高处，蛇也会出洞活动。', FOLK, ['蚂蚁搬家', '蚂蚁排队', '蚂蚁往高处', '蛇过道', '蛇出来']),
    ('e3', 'E', '蜻蜓低飞', '蜻蜓低飞，不雨也阴', '和燕子一样，空气潮湿时蜻蜓追着低飞的小虫，飞得很低。', FOLK, ['蜻蜓低飞', '蜻蜓飞得低', '好多蜻蜓']),
    ('e4', 'E', '泥鳅跳', '泥鳅跳，雨来到', '雨前气压低，水里溶解氧减少，泥鳅和鱼会浮到水面或跳动。', FOLK, ['泥鳅', '鱼跳', '鱼出水', '鱼浮头', '鱼往上蹦']),
    ('e5', 'E', '青蛙叫', '青蛙呱呱叫，大雨就来到', '空气湿润时青蛙皮肤舒适，活动和鸣叫明显增多。', FOLK, ['青蛙', '蛤蟆', '蛙叫', '呱呱']),
    ('e6', 'E', '鸡迟宿', '鸡迟宿，鸭欢叫，风雨不久到', '天气闷湿时家禽烦躁，迟迟不进窝。', FOLK, ['鸡不进窝', '鸡迟宿', '鸭子叫', '鸭欢叫', '鸡不回窝']),
    ('f1', 'F', '水缸穿裙', '水缸穿裙，大雨淋淋', '空气湿度很高时，水缸外壁温度低，水汽在缸外凝结成一圈水珠。', FOLK, ['水缸', '缸外有水', '缸出汗', '缸穿裙']),
    ('f2', 'F', '础润而雨', '月晕而风，础润而雨', '柱子下的石墩返潮，说明空气湿度很大，降雨的可能增加。', '苏洵《辨奸论》', ['石墩', '柱子底下', '础润', '石头返潮', '地面返潮', '墙返潮']),
    ('f3', 'F', '烟囱不冒烟', '烟囱不出烟，一定阴雨天', '气压低、空气潮湿时，烟不容易上升，会压在屋顶附近。', FOLK, ['烟不往上', '烟囱', '烟往下', '烟压着']),
    ('f4', 'F', '盐返潮', '盐罐返潮，大雨难逃', '食盐容易吸收空气中的水分，返潮说明空气湿度很大。', FOLK, ['盐返潮', '盐化了', '盐罐', '盐潮']),
    ('b1', 'B', '日晕', '日晕三更雨，月晕午时风', '太阳或月亮周围的光圈是卷层云的冰晶折射形成的，卷层云常出现在锋面前方。', FOLK, ['日晕', '月晕', '太阳有圈', '月亮有圈', '光圈', '风圈']),
    ('b2', 'B', '西边彩虹', '东虹日头西虹雨', '早晨西边出彩虹，说明西边有雨区，天气系统一般自西向东移动。', FOLK, ['西边彩虹', '西虹', '彩虹在西边', '早上彩虹']),
]
for i, g, short, full, why, src, kw in EXTRA:
    signs.append(dict(id=i, kw=kw, f=full, why=why, src=src))
EXTRA_RULES = [   # project rules: animal / household signs only count as yellow when they appear together
    {'lv': 2, 'ids': ['e1', 'e2']}, {'lv': 2, 'ids': ['e3', 'e4']}, {'lv': 2, 'ids': ['f1', '09']},
    {'lv': 2, 'ids': ['b1', '06']}, {'lv': 2, 'ids': ['f2', 'f4']},
]
single = {k: v.get(k, 0) for k, v in ((k, D.sig_level(k)) for k in D.SIG)}
single.update({e[0]: 1 for e in EXTRA})
data = dict(
    signs=signs, single=single, rules=D.RULES + EXTRA_RULES,
    lv=[{k: L[k] for k in ('k', 'name', 'mid', 'halo', 'txt')} for L in D.LV],
    act=['已记录', '留意', '准备', '离开河沟', '立即撤离'],
    names={**{k: v['s'] for k, v in D.SIG.items()}, **{e[0]: e[2] for e in EXTRA}},
)
t = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
t = (t.replace('{{BEALERT}}', ''.join(icons['bealert'])).replace('{{FAMILY}}', ''.join(icons['family']))
      .replace('{{TENT}}', ''.join(icons['tent'])).replace('{{MIC}}', ''.join(mic)).replace('{{QMARK}}', qmark)
      .replace('{{DATA}}', json.dumps(data, ensure_ascii=False)))
open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8').write(t)
print('wrote index.html', len(t))
