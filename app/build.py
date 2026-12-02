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
single = {k: v.get(k, 0) for k, v in ((k, D.sig_level(k)) for k in D.SIG)}
data = dict(
    signs=signs, single=single, rules=D.RULES,
    lv=[{k: L[k] for k in ('k', 'name', 'mid', 'halo', 'txt')} for L in D.LV],
    act=['已记录', '留意', '准备', '离开河沟', '立即撤离'],
    names={k: v['s'] for k, v in D.SIG.items()},
)
t = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
t = (t.replace('{{BEALERT}}', ''.join(icons['bealert'])).replace('{{FAMILY}}', ''.join(icons['family']))
      .replace('{{TENT}}', ''.join(icons['tent'])).replace('{{MIC}}', ''.join(mic)).replace('{{QMARK}}', qmark)
      .replace('{{DATA}}', json.dumps(data, ensure_ascii=False)))
open(os.path.join(HERE, 'index.html'), 'w', encoding='utf-8').write(t)
print('wrote index.html', len(t))
