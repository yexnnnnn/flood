# pages for booklet v3, following the hand-written outline:
# ① 地点  ② Why  ③ 谚语  ④ 五步曲  ⑤ Handbook on how  · 待核实 · 数据来源
# exec'd inside build_v3.py (uses T, IMG, RECT, BG, folio, head, gmaps, SH, ST, R)
s = SH['school']; vill = SH['village']; fire = SH['fire']; hz = R['home_z']
def fig(name, x, y, w):
    W_, H_ = map(float, re.search(r'width="([\d.]+)" height="([\d.]+)"', open(os.path.join(HERE, 'gis', name + '.svg')).read()).groups())
    return IMG(x, y, w, w * H_ / W_, name + '.pdf', 3 if name.startswith('map') else 0), y + w * H_ / W_
P = []
# 1 cover
P.append([BG('bg_why.png'), T(9, 12, 88, 5, [('sec', '沈家庵村 · 涞水 · 拒马河')], 'cream'),
          T(9, 62, 88, 62, [('h1', 'What\u2028do you\u2028see')], 'cream'), IMG(32.8, 90.2, 6.4, 9.4, 'qmark.pdf'),
          T(9, 132, 88, 20, [('body', '一个让全村一起看天、看水的洪水预警工具'), ('en', 'A community-based early warning system built on what people see, hear and remember.')], 'cream'),
          T(9, PH - 9, 88, 5, [('fol', 'Booklet\t2026')], 'cream')])
# ① 地点
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('01', '地点', '试点村子', "Pilot village · Shenjia'an") +
         [T(9, 44, 88, 40, [('body', '沈家庵村在拒马河边，北京和河北交界的地方。风景好，村子靠旅游过日子。2023 年夏天的洪水让这里遭受重创。')]),
          T(9, 92, 88, 40, [('num', '39.590° N'), ('num', '115.682° E'), ('lab', '家的坐标 · 一渡新新小镇 1 期')]),
          T(9, 146, 42, 24, [('numS', f'{hz:.0f} m'), ('lab', '家的海拔')]), T(55, 146, 42, 24, [('numS', f'{R["home_river"]:.0f} m'), ('lab', '家离拒马河')]),
          T(9, 196, 88, 14, [('lab', '海拔和距离按 DEM 和 OpenStreetMap 计算。')], 'ink2'), folio(2, '地点')])
f1, y1 = fig('map_location', 9, 20, 88)
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper'), T(9, 12, 88, 5, [('sec', '01  地点 · 地图')]), f1,
          T(9, y1 + 4, 88, 20, [('lab', '蓝点是家。实线：家到集贤小学；虚线：到村委会、防火站。'), ('lab', '道路、水系、房屋：OpenStreetMap；山体阴影：DEM。')]), folio(3, '地点')])
# ② Why
f2, y2 = fig('chain', 14, 46, 78)
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('02', 'Why', '被通知', 'Warnings travel one way') + [f2,
          T(9, y2 + 4, 88, 50, [('body', '预警从气象局发出，一级一级传下来，到村里只剩一个颜色和一句话。村民在这条链的最末端：只能接收，看到的东西传不回去。'),
                                 ('en', 'Residents receive warnings, but they do not contribute to them.')])], )
P[-1].append(folio(4, 'Why'))
f3, y3 = fig('ridgeline', 9, 44, 88); f4, y4 = fig('section', 9, y3 + 4, 88)
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('02', 'Why', '高低看得出来', 'Height matters, not a flat map') + [f3, f4,
          T(9, y4 + 3, 88, 40, [('small', '同样走 1 公里，往山上走和顺着河走完全不同。所以这不是一张平面地图 app：要看得出哪里高、哪里低、离河多近。'),
                                 ('lab', '高度来自 30 m 精度的 DEM，河边误差较大。')]), folio(5, 'Why')])
# ③ 谚语
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'white'), T(9, 12, 88, 5, [('sec', '03  谚语 · 老人说')]),
          T(30, 46, 52, 150, [('vert', '有雨山戴帽\u2028无雨云拦腰')], 'blue', vertical=True),
          T(9, 196, 88, 22, [('small', '山顶被云盖住，说明山里水汽多。要接着看云是不是继续变低、变厚。'), ('en', '出处：中国天气网；水利部山洪防御科普资料')]), folio(6, '谚语')])
cat = [('天空', 11, '天上钩钩云，地下雨淋淋', 'blue'), ('动物', 6, '蚂蚁搬家蛇过道，大雨不久就来到', 'green'), ('家里', 5, '水缸穿裙，大雨淋淋', 'green'),
       ('河水', 5, '清水忽变黄，山洪在上方', 'orange'), ('声音', 2, '山洪响，河水涨', 'red'), ('山坡', 2, '山坡裂缝增，落石声不断', 'orange'), ('降雨', 3, '居民报告：雨下得很大', 'ink')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('03', '谚语', '谚语库', 'A library of 34 signs') +
         sum([[RECT(9, 47 + i * 20, 88, .25, 'ink', op=20), T(9, 49 + i * 20, 22, 14, [('numS', str(n))], c), T(28, 49.5 + i * 20, 69, 16, [('bold', k), ('prov', p)])] for i, (k, n, p, c) in enumerate(cat)], []) +
         [T(9, 192, 88, 26, [('small', '一条征兆是提醒，几条一起出现才要行动。河水和山坡的说法一部分是项目按谚语的样子写的，不是老人原话，系统把它们当作待核实。')]), folio(7, '谚语')])
# ④ 五步曲
five = [('Observe', '看 · 听 · 察', '用自己的话说出看到的变化'), ('Map', '全村地图', '每条观察变成地图上一个圆点'), ('Assess', '规则引擎', '几条观察互相印证才算数'),
        ('Alert', '预警', '每个等级对应一件要做的事'), ('Evacuate', '撤离', '按她的速度算路线和时间')]
P.append([BG('bg_why.png')] + head('04', '五步曲', '五步', 'Observe · Map · Assess · Alert · Evacuate', 'cream') +
         sum([[RECT(9, 50 + i * 32, 88, .25, 'cream', op=40), T(9, 53 + i * 32, 12, 14, [('step', str(i + 1))], 'cream'),
               T(22, 53.5 + i * 32, 75, 26, [('q', a), ('bold', b), ('small', c)], 'cream')] for i, (a, b, c) in enumerate(five)], []) + [folio(8, '五步曲', 'cream')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'mapbg')] + head('04', '五步曲 · 1 Observe', '看 · 听 · 察 → 说', 'See · Hear · Notice, then speak') +
         sum([[RECT(9, 50 + i * 40, 88, 34, 'white', 4), T(14, 55 + i * 40, 78, 26, [('q', q), ('small', c)])]
              for i, (q, c) in enumerate([('What do you see?', '看：云、水。山戴帽、钩钩云、溪水变黄'), ('What do you hear?', '听：天空、声音。夜里闷雷、山谷轰鸣'), ('What do you notice?', '察：动物、地面。燕子低飞、蚂蚁搬家、山坡裂缝')])], []) +
         [T(9, 176, 88, 36, [('bold', '只有一个功能：按住，说一句话。'), ('small', '用自己的话、自己的口音，系统转成文字，确认后上传。不用打字，老人也能用。')]), folio(9, '五步曲')])
f5, y5 = fig('map_state', 9, 44, 88)
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'mapbg')] + head('04', '五步曲 · 2 Map', '全村的状态', 'The whole village on one map') + [f5,
          T(9, y5 + 4, 88, 50, [('small', '每条观察是一个渐变的圆，不是一个精确的针：它是一个人对周围的报告，不是仪器的测量。圆点越聚越多，颜色越叠越深，地图就显出全村在注意什么、注意得多强。')])] + [folio(10, '五步曲')])
flow = [('居民报告', '邻居说出看到的现象，地图上出现一个点', 'white', 'ink'), ('老人的谚语', '23 条天气征兆，8 种河水和山坡异常', 'white', 'ink'),
        ('真实雨量', 'Open-Meteo，村子坐标，每 15 分钟更新', 'white', 'ink'), ('全村一个等级', '蓝 · 黄 · 橙 · 红', 'dark', 'cream')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'mapbg')] + head('04', '五步曲 · 3 Assess', '怎么判断', 'A rule engine') +
         sum([[RECT(9, 48 + i * 32, 88, 22, f, 4), T(14, 51.5 + i * 32, 78, 16, [('bold', a), ('small', b)], c),
               T(9, 70.5 + i * 32, 88, 9, [('numS', ['+', '+', '↓', ''][i])], 'ink2', align='center')] for i, (a, b, f, c) in enumerate(flow)], []) +
         [T(9, 180, 88, 34, [('small', '一条观察只是线索。不同的人在同一片地方、短时间里报告相关的现象，可信度才上升。征兆 6 小时内有效，河水和山坡异常 3 小时内有效。')]), folio(11, '五步曲')])
lv = [('blue', '蓝 · 留意', '出现任何一条天气征兆，或开始下雨', '关注云层和天气变化', 'blue'),
      ('yellow', '黄 · 准备', '大雨（24 h ≥ 25 mm）加 2 种不同征兆；或暴雨（24 h ≥ 50 mm）', '准备避险，远离河沟和低洼处', 'yellowT'),
      ('orange', '橙 · 离开河沟', '河水或山坡异常：变黄、突涨、断流、裂缝', '立即离开河道、沟谷和危险坡体', 'orange'),
      ('red', '红 · 立即撤离', '山洪响、泥石流、地面震动；或河水异常加暴雨', '往沟谷两侧高处撤，不要回去取东西', 'red')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('04', '五步曲 · 4 Alert', '等级是什么，每级做什么', 'Four levels, four actions') +
         sum([[IMG(5, 46 + i * 42, 24, 24, f'lv_{k}.png'), T(31, 47 + i * 42, 66, 38, [('bold', n), ('small', w), ('body', '→ ' + a)], c)] for i, (k, n, w, a, c) in enumerate(lv)], []) +
         [T(9, 214, 88, 6, [('lab', '和气象局用同一套四个颜色。降雨分级参考 GB/T 28592-2012，待核对。')], 'ink2'), folio(12, '五步曲')])
# when: her walking time against the levels
bar = lambda y, mins, lab_, col: [RECT(9, y, 88 * mins / 110, 7, col, 3.5), T(9, y + 9, 88, 6, [('lab', lab_)])]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('04', '五步曲 · 4 Alert', '怎么做，什么时候做', 'When to leave') +
         [T(9, 46, 88, 20, [('body', '她走得慢。按 0.6 m/s，到集贤小学要 65 分钟；雨天或夜里按 0.5 m/s，要 76 分钟。')])] +
         bar(72, s['t0.6'], f'平时 {s["t0.6"]:.0f} 分钟', 'route') + bar(92, s['t0.5'], f'雨天或夜里 {s["t0.5"]:.0f} 分钟', 'orange') +
         [RECT(9, 116, 88, .25, 'ink', op=25),
          T(9, 122, 88, 80, [('bold', '所以她黄色就要动身。'), ('small', '蓝色：在家准备，看云、看水。'), ('small', '黄色：叫上陪同的家人，出发。'),
                             ('small', '橙色：已经在路上，避开河道和沟谷。'), ('small', '红色：来不及去学校，就近往高处走。'), ('small', ''),
                             ('small', '留给她的时间少于 65 分钟的预警，对她来说已经晚了。')]), folio(13, '五步曲')])
# family
person = lambda x, ini, name, rows_, col: [RECT(x, 50, 40, 40, col, 20), T(x, 63, 40, 14, [('numS', ini)], 'cream', align='center'),
                                          T(x - 2, 94, 44, 40, [('bold', name)] + [('small', r_) for r_ in rows_], align='center')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('04', '五步曲 · 5 Evacuate', '家人陪同', 'Who goes with her') +
         person(12, 'JW', '她', ['64 岁', '拄拐杖', '走得很慢 · 0.6 m/s', '要人陪'], 'dark') + person(54, 'YZ', '紧急联系人', ['33 岁', '行动正常'], 'blue') +
         [T(9, 66, 88, 8, [('numS', '↔')], 'ink2', align='center'),
          T(9, 150, 88, 60, [('small', '黄色一出现，系统同时通知她和紧急联系人。陪同的人决定出发时间：按她的速度，不是按自己的速度。'),
                             ('small', '家里还可以添加更多人：名字缩写、角色、年龄、行动能力。'), ('lab', '人物信息来自项目设定的主角，不是真实住户。')]), folio(14, '五步曲')])
f6, y6 = fig('map_route', 9, 44, 88)
P.append([IMG(-BLEED, -BLEED, PW + 6, PH + 6, 'bg_hand.pdf')] + head('04', '五步曲 · 5 Evacuate', '往哪里走', f'{s["dist"] / 1000:.1f} km · {s["t0.6"]:.0f} 分钟 · 雨天或夜里 {s["t0.5"]:.0f} 分钟', 'cream') +
         [f6, RECT(9, y6 + 4, 88, 88 * 120 / 270 + 4, 'white', 3), IMG(9, y6 + 6, 88, 88 * 120 / 270, 'profile.pdf'),
          T(9, y6 + 52, 88, 36, [('small', f'圆圈里是她走了几分钟。没有台阶，全程爬升 {s["up"]:.0f} m，不过河，离河 {s["river"]:.0f} m。最低点在村中心（{ST["low"]} m），下雨先看这段有没有积水，不要蹚水。')], 'cream'),
          folio(15, '五步曲', 'cream')])
f7, y7 = fig('heights', 9, 44, 88)
rows = [('集贤小学 · 推荐', s), ('村委会 · 最近', vill), ('防火站 · 备用', fire)]
tbl = []
for i, (n, d) in enumerate(rows):
    y = y7 + 6 + i * 13
    tbl += [RECT(9, y - 1.5, 88, .25, 'ink', op=25), T(9, y, 34, 10, [('small', n)]), T(44, y, 20, 10, [('small', f'{d["dist"] / 1000:.1f} km')]),
            T(64, y, 20, 10, [('small', f'{d["t0.6"]:.0f} 分')]), T(84, y, 13, 10, [('small', f'{d["z"] - hz:+.0f} m')], align='right')]
sup = [('厕所', '6'), ('饮用水（18.9 L 桶）', '60'), ('床位 · 被子 · 垫子', '120'), ('餐', '1080'), ('急救包', '待确认')]
ys = y7 + 50; tbl += [T(9, ys, 88, 6, [('bold', '集贤小学里有什么（按 120 人、住 3 天）')])]
for i, (a, b) in enumerate(sup):
    y = ys + 8 + i * 7.5; tbl += [RECT(9, y - 1.2, 88, .25, 'ink', op=25), T(9, y, 60, 6, [('small', a)]), T(70, y, 27, 6, [('small', b)], align='right')]
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper')] + head('04', '五步曲 · 5 Evacuate', '避难点：高低、几个、有什么', 'Three shelters') + [f7] + tbl +
         [T(9, 212, 88, 8, [('lab', '最近的不一定最安全：村委会最近，但比家低 12 m。村委会、防火站的物资待确认。')], 'ink2'), folio(16, '五步曲')])
# ⑤ Handbook on how
steps = [('看到、听到就说', '山戴帽、水变黄、夜里闷雷、燕子低飞，都算。'), ('按住麦克风', '说一句话就行。往上滑可以取消。'), ('确认', '屏幕显示它听懂的现象，点确认。'),
         ('看地图', '你的报告变成一个圆点，邻居都能看到。'), ('看颜色，做那件事', '蓝留意 · 黄准备 · 橙离开河沟 · 红立即撤离')]
P.append([IMG(-BLEED, -BLEED, PW + 6, PH + 6, 'bg_hand.pdf')] + head('05', 'Handbook on how', '怎么用', 'How to use it', 'cream') +
         sum([[RECT(9, 50 + i * 32, 88, .25, 'cream', op=40), T(9, 54 + i * 32, 12, 14, [('step', str(i + 1))], 'cream'), T(22, 55 + i * 32, 75, 24, [('bold', a), ('small', b)], 'cream')] for i, (a, b) in enumerate(steps)], []) +
         [folio(17, 'Handbook', 'cream')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'white')] + head('05', 'Handbook on how', '门后卡', 'Cut out and keep by the door') +
         [RECT(9, 46, 88, 168, 'paper', 4, 'ink', True, .3),
          T(15, 53, 76, 60, [('bold', '我的撤离'), ('small', f'去：集贤小学 · {s["dist"] / 1000:.1f} km'), ('small', f'要走：{s["t0.6"]:.0f} 分钟（雨天或夜里 {s["t0.5"]:.0f}）'),
                             ('small', '陪我：YZ（紧急联系人）'), ('small', '黄色就出发'), ('small', '村中心那段先看积水，不蹚水')]),
          RECT(15, 112, 76, .25, 'ink', op=30),
          T(15, 118, 76, 90, [('bold', '记住这几句'), ('prov', '有雨山戴帽，无雨云拦腰'), ('prov', '蚂蚁搬家蛇过道，大雨不久就来到'), ('prov', '燕子低飞要下雨'),
                              ('prov', '清水忽变黄，山洪在上方'), ('prov', '溪水突然断，山沟莫久看'), ('prov', '山洪响，河水涨')]), folio(18, 'Handbook')])
P.append([RECT(-BLEED, -BLEED, PW + 6, PH + 6, 'paper'), T(9, 12, 88, 5, [('sec', 'Notes')]),
          T(9, 20, 88, 100, [('h2', '待核实'), ('sub', 'To confirm'), ('small', ''),
             ('small', '· 2023 年洪水的日期和损失，待补来源'), ('small', '· 很多谚语出处未证实；部分河水、山谷的说法是项目自己写的'),
             ('small', '· 上传的观察可能是错的，是否需要人工再确认，还没定'), ('small', '· 判断错了会有后果：误报伤信任，漏报更危险'),
             ('small', '· 雨量等级参考 GB/T 28592-2012，数值待核对'), ('small', '· 物资按 120 人、3 天、18.9 L 一桶估算；村委会、防火站物资未知'),
             ('small', '· 高度按 30 m DEM 估算，要实地核对')]),
          T(9, 128, 88, 86, [('h2', '数据来源'), ('sub', 'Sources'), ('small', ''),
             ('small', '道路、水系、房屋：OpenStreetMap'), ('small', '高程：DEM（1 角秒，约 30 m）'), ('small', '雨量：Open-Meteo（模型数据，不是雨量站实测）'),
             ('small', '避难所物资：Sphere Handbook 2018'), ('small', '谚语解释：中国天气网、水利部、国家应急广播、各地应急管理局科普资料')]),
          folio(19, 'Notes')])
P.append([BG('bg_why.png'), T(9, 150, 88, 30, [('h2', '老人说的话，\u2028是村子自己的预警。')], 'cream'),
          T(9, 178, 88, 6, [('en', 'What do you see? · 沈家庵村洪水预警')], 'cream'),
          RECT(9, 188, 24, 24, None, 2, 'cream', True, .3), T(9, 197, 24, 8, [('lab', '二维码')], 'cream', align='center')])
NP = len(P)
