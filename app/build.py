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

# ---- D-group signs and residents' rain reports also get spoken keywords, so the rule engine can use them
D_KW = {'thick': ['云越来越厚', '云越压越低', '云变厚', '云压得很低'], 'surge': ['断流后又涨', '又突然涨', '干了又涨'],
        'debris': ['泥石流', '石头和树冲下来', '裹着石头', '冲下来好多石头'], 'quake': ['地在抖', '地面震动', '地在动', '房子在抖']}
for k, kw in D_KW.items():
    signs.append(dict(id=k, kw=kw, f=D.SIG[k]['f'], why=D.SIG[k]['why'], src=D.SIG[k]['src']))
RAIN = [  # residents' rain reports: not sayings, they are the "real weather" side of the engine
    ('r1', '开始下雨', '居民报告：开始下雨', '下雨时，前面出现的天气征兆更可信。', ['下雨了', '开始下雨', '在下雨', '小雨', '毛毛雨', '掉雨点']),
    ('r2', '下大雨', '居民报告：雨下得很大', '大雨加上至少两种不同的老人征兆，预警从蓝色升到黄色。', ['大雨', '雨很大', '雨下得大', '雨好大', '瓢泼']),
    ('r3', '暴雨', '居民报告：暴雨，雨大得看不清路', '暴雨单独出现就升到黄色；同时出现河水异常时升到红色。', ['暴雨', '倾盆', '雨像倒', '看不清路', '雨大得']),
]
for i, short, full, why, kw in RAIN:
    signs.append(dict(id=i, kw=kw, f=full, why=why, src='居民雨情报告'))

# which sense / place each sign belongs to (the chips and bar of the village panel), and its role in the engine:
# p = weather sign (an elders' saying; on its own it only ever makes blue), h = hazard (river / slope; acts at once), r = rain
KIND = {**{k: 'sky' for k in ['01', '02', '03', '04', '05', '06', '07', '08', 'b1', 'b2', 'thick']},
        '10': 'sound', '14': 'sound', **{k: 'animal' for k in ['e1', 'e2', 'e3', 'e4', 'e5', 'e6']},
        **{k: 'home' for k in ['09', 'f1', 'f2', 'f3', 'f4']}, **{k: 'water' for k in ['11', '12', '13', 'surge', 'debris']},
        '15': 'ground', 'quake': 'ground', 'r1': 'rain', 'r2': 'rain', 'r3': 'rain'}
ROLE = {k: ('h' if v in ('water', 'ground') or k == '14' else 'r' if v == 'rain' else 'p') for k, v in KIND.items()}
KINDS = ['water', 'ground', 'sound', 'rain', 'sky', 'animal', 'home']   # fixed order, most serious first
single = {k: v.get(k, 0) for k, v in ((k, D.sig_level(k)) for k in D.SIG)}
single.update({e[0]: 1 for e in EXTRA}); single.update({'r1': 1, 'r2': 1, 'r3': 1})
for k in KIND:
    if ROLE[k] == 'p': single[k] = 1                                    # weather signs alone are blue
rules = D.RULES + EXTRA_RULES

# ------------------------------------------------------------------ English
FOLK_EN = 'Folk weather saying · source to be verified'
CWN = 'China Weather Network'
EN = {  # id: (short, full saying, why, source, spoken keywords)
 '01': ('Cap on the mountain', 'When rain is coming the mountain wears a cap; when it is not, cloud wraps its waist.', 'Cloud sitting on the peak can mean a lot of moisture over the mountains. Watch whether it keeps lowering and thickening.', CWN + '; Ministry of Water Resources flash-flood material', ['cap on the mountain', 'cloud on the mountain', 'mountain top in cloud', 'cloud covering the mountain', 'peak in cloud', 'mountain is wearing']),
 '02': ('Hook clouds', 'Hook clouds in the sky, soaking rain on the ground.', 'Hooked cirrus often runs ahead of a warm front or a low. The weather may turn wet.', CWN + ' (Hubei); Guangdong Meteorological Service', ['hook cloud', 'hooked cloud', 'hook shaped', 'cirrus', 'hooks']),
 '03': ('Tower clouds at dawn', 'Tower clouds early in the morning, pouring rain in the afternoon.', 'Castellanus clouds on a warm-season morning show unstable air at mid levels. If low-level convection grows, thunderstorms may follow.', 'Chinese Academy of Sciences outreach (interview with meteorologists)', ['tower cloud', 'towering cloud', 'castle cloud', 'castellanus', 'pagoda', 'turret']),
 '04': ('Clouds crossing clouds', 'Clouds crossing clouds, rain pouring down.', 'Cloud layers moving in different directions show the wind changing with height, common near fronts or lows.', CWN + ' (Hubei)', ['crossing', 'two layers of cloud', 'different directions', 'opposite ways', 'criss cross']),
 '05': ('Cotton-ball clouds', 'Cotton-ball clouds, rain coming soon.', 'Floccus clouds mean the mid-level air may be unstable. With enough moisture and rising air they can grow into thunderstorms.', CWN, ['cotton', 'fluffy clumps', 'floccus', 'puffs', 'puffy']),
 '06': ('Grey cloth across the sky', 'Grey cloth hanging in the sky, steady rain for days.', 'A grey, sheet-like sky is thick nimbostratus, which can bring widespread, long-lasting rain.', CWN, ['grey sky', 'gray sky', 'overcast', 'grey cloth', 'all grey', 'all gray', 'gloomy']),
 '07': ('Red sky at morning', 'Red sky in the morning, stay at home; red sky at night, travel far.', 'A red dawn may reflect cloud or moisture to the west. Read it together with how the clouds are moving.', 'Chinese Academy of Sciences outreach (interview with meteorologists)', ['red sky in the morning', 'morning red', 'red dawn', 'red this morning', 'red sunrise']),
 '08': ('Dark cloud meets the sunset', 'When dark cloud swallows the setting sun, if it does not rain today it rains tomorrow.', 'Cloud in the west covering the sunset can mean a rain system is approaching.', CWN + ' (Tianjin)', ['sunset', 'dark cloud in the west', 'setting sun', 'sun went into cloud', 'sun went behind']),
 '09': ('Muggy heat', 'Extreme heat brings wind, extreme mugginess brings rain.', 'Lasting muggy heat can come with plenty of moisture and unstable air, but mugginess alone does not mean heavy rain.', CWN + ' (Tianjin)', ['muggy', 'humid', 'stuffy', 'sticky', 'sultry', 'cant breathe']),
 '10': ('Night thunder', 'On a hot night, dull thunder rolling from east to west.', 'Steady, dull thunder from distant mountains at night can mean strong convection nearby. Watch for rain overnight.', 'Ministry of Water Resources (cited by ' + CWN + ')', ['thunder', 'rumbling', 'rumble']),
 '11': ('Clear water turns yellow', 'When clear water suddenly turns yellow, a flash flood is up above.', 'River water turning muddy all at once can mean rain, erosion or sediment upstream is entering the channel.', 'Chongqing Emergency Management Bureau · project phrasing', ['muddy', 'turned yellow', 'brown water', 'changed colour', 'changed color', 'murky']),
 '12': ('Stream suddenly rises', 'When the stream suddenly rises, branches ride the water.', 'A sudden rise carrying brush and trees can mean a flood or debris flow is coming down from upstream.', 'China National Emergency Broadcasting · project phrasing', ['water is rising', 'rising fast', 'branches', 'logs', 'sudden rise', 'swelling']),
 '13': ('Stream suddenly stops', 'When the stream suddenly stops, do not stand in the gully watching.', 'A stream drying up or dropping all at once can mean a collapse upstream has blocked it. The blockage may burst later.', 'China National Emergency Broadcasting · project phrasing', ['stopped flowing', 'dried up', 'no water', 'water dropped', 'water went down']),
 '14': ('Roar of a flash flood', 'When the gully roars, the river rises.', 'A roar unlike wind, rain or thunder, or boulders knocking together, can mean a flood or debris flow is forming or on its way.', 'China National Emergency Broadcasting · project phrasing', ['roar', 'roaring', 'boulders', 'rocks crashing', 'booming']),
 '15': ('Cracks on the slope', 'More cracks on the slope, stones falling without stop.', 'New cracks widening, soil and stones falling, or unusual seepage can warn of a landslide or rockfall.', 'Emergency agencies geohazard material · project phrasing', ['crack', 'falling rocks', 'rockfall', 'stones falling', 'seeping', 'soil falling']),
 'thick': ('Cloud thickening', 'Cloud gradually thickening and lowering', 'One cloud sign growing stronger over time.', 'Rule: persistence over time', ['cloud getting thicker', 'cloud getting lower', 'clouds thickening']),
 'surge': ('Stops, then surges', 'The stream stops and then surges', 'A blockage may have burst and the flood is coming down.', 'China National Emergency Broadcasting', ['stopped and then', 'surged back', 'came back all at once']),
 'debris': ('Rocks and trees in the flow', 'The water rises fast, carrying mud, rocks and trees', 'A debris flow or flash flood has arrived.', 'China National Emergency Broadcasting', ['debris flow', 'mudslide', 'rocks and trees', 'mud and rocks']),
 'quake': ('The ground is shaking', 'Clear ground shaking, with the gully changing', 'A large debris flow or collapse is happening.', 'Chongqing Emergency Management Bureau', ['ground is shaking', 'ground shaking', 'house is shaking', 'tremor']),
 'e1': ('Swallows flying low', 'Swallows flying low, rain is on the way.', 'Before rain the air is humid, small insects fly low with damp wings, and swallows follow them down to feed.', FOLK_EN, ['swallows flying low', 'swallow', 'swallows']),
 'e2': ('Ants moving house', 'Ants move house and snakes cross the road: heavy rain is coming soon.', 'Rising humidity and falling pressure before rain make ants move their nests uphill, and snakes come out.', FOLK_EN, ['ants', 'snake']),
 'e3': ('Dragonflies flying low', 'Dragonflies flying low: if not rain, then cloud.', 'Like swallows, dragonflies chase the insects that fly low in damp air.', FOLK_EN, ['dragonfl']),
 'e4': ('Loaches jumping', 'When loaches jump, rain arrives.', 'Before rain the pressure falls and the water holds less oxygen, so loaches and fish rise to the surface or jump.', FOLK_EN, ['loach', 'fish jumping', 'fish at the surface', 'fish coming up']),
 'e5': ('Frogs croaking', 'When frogs croak loudly, heavy rain is coming.', 'In humid air frogs are more active and call much more.', FOLK_EN, ['frog', 'toad', 'croak']),
 'e6': ('Hens late to roost', 'Hens late to roost and ducks calling: wind and rain soon.', 'In muggy, humid weather poultry is restless and slow to go into the coop.', FOLK_EN, ['hens', 'chickens', 'ducks', 'coop', 'roost']),
 'f1': ('Water jar sweating', 'When the water jar wears a skirt, heavy rain pours.', 'When the air is very humid, the cool outside of the jar collects a ring of water drops.', FOLK_EN, ['water jar', 'jar is sweating', 'water vat', 'condensation']),
 'f2': ('Damp pillar stones', 'A halo round the moon means wind; damp pillar stones mean rain.', 'The stone bases of pillars getting damp show very humid air and a higher chance of rain.', 'Su Xun, Bian Jian Lun (11th c.)', ['pillar stone', 'stone base', 'floor is damp', 'wall is damp', 'stones are damp']),
 'f3': ('Chimney smoke stays low', 'When the chimney gives no smoke, it is sure to be a rainy day.', 'With low pressure and damp air, smoke does not rise easily and hangs near the roof.', FOLK_EN, ['smoke', 'chimney']),
 'f4': ('Salt getting damp', 'When the salt jar gets damp, heavy rain is hard to escape.', 'Salt absorbs moisture from the air. Damp salt shows very humid air.', FOLK_EN, ['salt']),
 'b1': ('Halo round the sun', 'A halo round the sun brings rain by midnight; a halo round the moon brings wind by noon.', 'The ring round the sun or moon is light bent by ice crystals in cirrostratus, which often comes ahead of a front.', FOLK_EN, ['halo', 'ring around the sun', 'ring around the moon', 'ring round the']),
 'b2': ('Rainbow in the west', 'Rainbow in the east, sunshine; rainbow in the west, rain.', 'A morning rainbow in the west means rain to the west, and weather systems usually move from west to east.', FOLK_EN, ['rainbow in the west', 'western rainbow', 'morning rainbow']),
 'r1': ('Rain starting', 'A resident reports: it has started to rain', 'When it rains, the weather signs seen earlier become more trustworthy.', 'Resident rain report', ['started raining', 'starting to rain', 'its raining', 'drizzl', 'light rain', 'spitting']),
 'r2': ('Heavy rain', 'A resident reports: heavy rain', 'Heavy rain plus at least two different elders\u2019 signs moves the alert from blue to yellow.', 'Resident rain report', ['heavy rain', 'raining hard', 'pouring', 'lots of rain']),
 'r3': ('Downpour', 'A resident reports: a downpour, too heavy to see the road', 'A downpour on its own makes yellow; together with a river sign it makes red.', 'Resident rain report', ['downpour', 'torrential', 'see the road', 'buckets', 'cloudburst']),
}
NAMES_ZH = {**{k: v['s'] for k, v in D.SIG.items()}, **{e[0]: e[2] for e in EXTRA}, **{r[0]: r[1] for r in RAIN}}
LV_EN = [('—', 'No signs yet', 'Keep an eye on the sky, the light and the gullies for the signs the elders talk about.'),
         ('Blue', 'Weather signs seen', 'Mountain weather may be changing. Start watching the clouds and the weather.'),
         ('Yellow', 'Rain risk rising', 'The weather may be heading for heavy rain. Get ready to leave; keep away from the river, gullies and low ground.'),
         ('Orange', 'Upstream water abnormal', 'Leave the river channel, gullies and unstable slopes now and move to a safe place.'),
         ('Red', 'Disaster happening or imminent', 'Evacuate now to high ground on either side of the valley. Do not stop to watch, do not go back for belongings.')]
ZH_SRC = {s['id']: s for s in signs}

UI = {
 'zh': dict(lang='zh-CN', speech='zh-CN', title='Be Alert · 沈家庵', mapTitle='沈家庵村 3D', locTitle='回到我的位置',
   cfTag='待核实 · 社区观察', txPh='请描述你看到的现象…', mLoc='公开位置', mTime='观察时间', photo='+ 添加所见照片',
   demoTag='演示模式 · 自动填入示例观察', cancel1='上滑取消', cancel2='松开取消', sample='今天清早，天边出现了一层层的宝塔云。',
   q=['「', '」'], recorded='已记录', unverified='社区观察 · 待核实', nomatch='暂未匹配到老人谚语',
   nomatchWhy='这条观察已经放到地图上。附近有更多相似观察时，规则引擎会一起判断。',
   precChip='征兆已计入', precSub='天气征兆单独出现只算蓝色', rainChip='雨情已计入', rainSub='下雨会让天气征兆更可信',
   villageNow='村里现在：', obsN='{n} 条观察', toReach='到{k}还差 ', needRain='大雨', needSigns='再 {n} 种不同征兆', yours='你的观察：',
   pTitle='村庄预警', lib='谚语库', back='返回', figOf='条观察', all='全部',
   rainT='雨量', now='现在', mmH='每小时雨量 mm', rainPast='过去 24 小时', rainNext='未来 12 小时', rainSrc='Open-Meteo 模型数据，不是雨量站实测', rainWait='正在获取雨量…',
   rainFail='没取到雨量数据，只用居民报告', rainSim='演示：模拟雨情', sim=['无雨', '有雨', '大雨', '暴雨'], rainLv=['无雨', '有雨', '大雨', '暴雨'],
   how='怎么算', c1='出现任何一条老人说的天气征兆，或开始下雨',
   c2='大雨（24 小时 ≥ 25 mm）加 2 种不同征兆；或者暴雨（24 小时 ≥ 50 mm，或预报 12 小时 ≥ 50 mm）',
   c3='河水或山坡异常：清水变黄、溪水突涨或断流、山坡裂缝', c4='山洪响、泥石流、地面震动；或河水异常加暴雨',
   note='规则引擎，不是 AI。降雨分级参考 GB/T 28592-2012《降水量等级》；12 小时 50 mm 是暴雨蓝色预警的发布标准。',
   demoData='演示数据：另外 3 户的观察', libN='共 {n} 条', roleP='征兆 · 单独只算蓝', roleH='灾情 · 直接{k}', roleR='雨情',
   strong='征兆在叠加', lvSuffix='色', kinds=dict(water='河水', ground='山坡', sound='声音', rain='降雨', sky='天空', animal='动物', home='家里'),
   act=['已记录', '留意', '准备', '离开河沟', '立即撤离'], mm='mm', ago='{m} 分钟前', who='邻居'),
 'en': dict(lang='en', speech='en-US', title="Be Alert · Shenjia'an", mapTitle="Shenjia'an village 3D", locTitle='Back to my location',
   cfTag='Unverified · community observation', txPh='Describe what you notice…', mLoc='Location', mTime='Time', photo='+ Add a photo',
   demoTag='Demo mode · a sample observation is filled in', cancel1='Slide up to cancel', cancel2='Release to cancel',
   sample='Early this morning, tower clouds were stacking up over the ridge.',
   q=['\u201c', '\u201d'], recorded='Recorded', unverified='Community observation · unverified', nomatch="No elders' saying matched yet",
   nomatchWhy='This observation is on the map. When neighbours report similar things, the rule engine weighs them together.',
   precChip='Sign counted', precSub='A weather sign on its own only makes blue', rainChip='Rain counted', rainSub='Rain makes the weather signs more trustworthy',
   villageNow='Village now: ', obsN='{n} observations', toReach='{k} needs ', needRain='heavy rain', needSigns='{n} more different sign(s)', yours='You said: ',
   pTitle='Village alert', lib='Sayings', back='Back', figOf='observations', all='All',
   rainT='Rainfall', now='Now', mmH='mm per hour', rainPast='past 24 h', rainNext='next 12 h', rainSrc='Open-Meteo model data, not a rain gauge', rainWait='Getting rainfall…',
   rainFail="No rainfall data; using residents' reports only", rainSim='Demo: simulate rain', sim=['None', 'Rain', 'Heavy', 'Downpour'], rainLv=['no rain', 'rain', 'heavy rain', 'downpour'],
   how='How it is decided', c1="Any weather sign from the elders' sayings, or rain starts",
   c2='Heavy rain (≥ 25 mm in 24 h) plus 2 different signs; or a downpour (≥ 50 mm in 24 h, or forecast in 12 h)',
   c3='River or slope sign: muddy water, the stream rising or stopping, cracks on the slope',
   c4='Flash-flood roar, debris flow, ground shaking; or a river sign plus a downpour',
   note="A rule engine, not AI. Rain grades follow China's GB/T 28592-2012; 50 mm in 12 h is the threshold for a rainstorm blue warning.",
   demoData='Demo data: observations from 3 other households', libN='{n} in all', roleP='Sign · blue on its own', roleH='Hazard · {k} at once', roleR='Rain',
   strong='signs stacking up', lvSuffix='', kinds=dict(water='River', ground='Ground', sound='Sound', rain='Rain', sky='Sky', animal='Animals', home='At home'),
   act=['Recorded', 'Watch', 'Get ready', 'Leave the riverbed', 'Evacuate now'], mm='mm', ago='{m} min ago', who='Neighbour'),
}
VERSION = 'v17'
SEEDS = [('06', 'A', 125), ('e2', 'B', 70), ('09', 'C', 35)]   # demo only: sign, household, minutes ago

def build(lang):
    ui = UI[lang]
    if lang == 'zh':
        sg = signs; names = NAMES_ZH
        lv = [{k: L[k] for k in ('k', 'name', 'mid', 'halo', 'txt', 'act')} for L in D.LV]
    else:
        sg = [dict(id=s['id'], kw=EN[s['id']][4], f=EN[s['id']][1], why=EN[s['id']][2], src=EN[s['id']][3]) for s in signs]
        names = {k: v[0] for k, v in EN.items()}
        lv = [dict(k=LV_EN[i][0], name=LV_EN[i][1], act=LV_EN[i][2], **{k: L[k] for k in ('mid', 'halo', 'txt')}) for i, L in enumerate(D.LV)]
    data = dict(signs=sg, single=single, rules=rules, lv=lv, act=ui['act'], names=names, kind=KIND, role=ROLE, kinds=KINDS,
                ui=ui, seeds=SEEDS, version=VERSION)
    t = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
    pg = open(os.path.join(HERE, 'pages.html'), encoding='utf-8').read()
    css, rest = pg.split('<!--CSS-->')[1].split('<!--HTML-->'); html, js = rest.split('<!--JS-->')
    t = t.replace('{{PAGES_CSS}}', css).replace('{{PAGES_HTML}}', html).replace('{{PAGES_JS}}', js)
    for k, v in json.load(open(os.path.join(HERE, 'assets', 'pages', 'frag.json'))).items(): t = t.replace('{{F.' + k + '}}', v)
    for k, v in ui.items():
        if isinstance(v, str): t = t.replace('{{T.' + k + '}}', v)
    t = (t.replace('{{FAMILY}}', ''.join(icons['family'])).replace('{{TENT}}', ''.join(icons['tent']))
          .replace('{{MIC}}', ''.join(mic)).replace('{{QMARK}}', qmark).replace('{{DATA}}', json.dumps(data, ensure_ascii=False)))
    assert '{{' not in t, t[t.index('{{'):t.index('{{') + 40]
    out = 'index.html' if lang == 'zh' else 'en.html'
    open(os.path.join(HERE, out), 'w', encoding='utf-8').write(t)
    print('wrote', out, len(t))
missing = [s['id'] for s in signs if s['id'] not in EN]
assert not missing, missing
build('zh'); build('en')
