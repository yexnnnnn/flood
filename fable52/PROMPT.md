# 沈家庵村 3D 地形地图 · 给 Claude Fable 5.2 的完整资料包

把整个 `fable52/` 文件夹（或 `fable52_package.zip`）上传给 Fable 5.2，然后把下面「Prompt」一节整段贴进去。

## 文件清单

| 文件 | 是什么 |
|---|---|
| `data/output_hh.asc` + `.prj` | 高程（DEM）。ESRI ASCII 格网，1 角秒（约 30 m），WGS84。166 列 × 130 行。左下角 115.6548611°E, 39.5779167°N，格距 0.000277778°。覆盖约 115.6549–115.7010°E、39.5779–39.6140°N（约 4 × 4 km）。文件里没有记录来源，是项目早期提供的。 |
| `data/shenjia_an_4km_osm.geojson` | OpenStreetMap 导出，459 个要素：道路 336、建筑 75、水系 15、土地利用 14、自然 13。 |
| `data/shenjia_an_houses.json` | 654 个屋顶：从卫星截图（Mapbox）识别，对齐到 OSM；渡外云居按 OSM 轮廓补齐。坐标是相对原点 115.678°E, 39.596°N 的米数（x 向东、z 向南），字段 x, z, m2（面积）, ang（朝向，弧度）, kind, zone。分区：沈家庵老村 383、一渡青青小镇 152、渡外云居 75、一渡新新小镇 44。 |
| `reference/real_53cd8e9.html` | 选定的效果参考（亮绿色写实版，commit 53cd8e9）。浏览器直接打开就能转、能缩放。 |
| `reference/top_view.jpg` | 同一模型的俯视截图，看颜色和密度用。 |
| `scripts/build_3d.py` | 原来生成地形的脚本（10 m 网格、Catmull-Rom 重采样、坡度加权的山脊噪声、中心 2.4 km 贴写实底图）。依赖项目里其他文件，只作参考，不需要跑。 |
| `scripts/map_styles.py` | 写实底图（M7）的配色和分层做法，参考用。 |
| `scripts/build_map.py` | app 里对参考模型做的改动：以家为轴心旋转、禁止平移、`postMessage` 回到初始视角、观察点钉在地面上。 |

## 关键坐标

- 裁切中心：115.6785°E, 39.595°N，范围 2.4 km × 2.4 km。
- 经纬度换算成米（项目里一直用的）：1° 经度 = 85 780.96 m，1° 纬度 = 110 540 m。
- 家（一渡新新小镇 1 期）：115.68151°E, 39.59014°N。在裁切坐标里是 x = 258.2 m（东），z = 537.2 m（南）。海拔约 132 m，离河 69 m。
- 河：拒马河。避难点：集贤小学，步行 1656 m，爬升 40 m。

## Prompt

```
Build a single self-contained HTML page (WebGL2, no external requests, must run in iOS Safari and in a WKWebView) that shows a 3D terrain diorama of Shenjia'an village, Laishui County, Hebei, China, on the Juma River.

Inputs (attached):
- data/output_hh.asc — 1-arc-second DEM, ESRI ASCII grid, WGS84, 166 x 130 cells, lower-left 115.6548611E 39.5779167N, cell 0.000277778 deg.
- data/shenjia_an_4km_osm.geojson — OSM roads, buildings, waterways, landuse, natural.
- data/shenjia_an_houses.json — 654 roof footprints in metres from origin 115.678E 39.596N (x east, z south), with area m2 and orientation ang (radians).
- reference/real_53cd8e9.html and reference/top_view.jpg — the look I want. Match it.

Geometry:
- Crop 2.4 km x 2.4 km centred on 115.6785E 39.595N. Convert degrees to metres with 85780.96 m per degree of longitude and 110540 m per degree of latitude.
- Resample the DEM to a 10 m mesh with Catmull-Rom interpolation. Add slope-weighted ridge noise so the 30 m slopes don't look smooth.
- Carve the Juma River and the waterways from the OSM data; water surface flat at the river level, fading where the bank is higher.
- Extrude every house from shenjia_an_houses.json as a small box with a pitched or flat roof, sized from m2 and turned by ang.
- Roads from OSM as white ribbons draped on the terrain. Trees as instanced round clusters, dense on the slopes and along the river, none on roads, houses or water.
- Show the edge of the crop as a clean cut block (diorama side walls).

Look:
- Bright, sunny miniature model. Patchwork of light green fields, dark green tree clusters, white roads, houses with grey, blue, teal and red roofs, turquoise water.
- Soft directional sun shadows (one shadow map) and baked ambient occlusion under trees and houses. No dark or moody lighting.

Camera and input:
- The camera pivots on the home at 115.68151E 39.59014N, which stays at the centre of the screen. No panning.
- One finger / mouse drag rotates (yaw and pitch, pitch clamped so you never see under the ground). Pinch / wheel zooms. Gentle inertia.
- Start view: pitched about 50 degrees, far enough out to show most of the village (about 1.5 km across the screen).
- Listen for window.postMessage({type:'home'}) and fly back to the start view.
- Optional ?bg=RRGGBB query parameter for the page background.

Performance: keep the file under about 3 MB, 60 fps on an iPhone 13. Write clean code with comments explaining the numbers.
```

## 费用参考（2026 年 11 月的公开信息）

- API：每百万输入 token 8 美元，每百万输出 token 40 美元。
- 订阅：Pro 20 美元/月、Max 100 美元/月、Ultra 200 美元/月；Fable 最多用每周额度的一半，消耗比其他模型快。
- 公开案例：3 个 3D 模型约 10 美元（Meshy 的对比文章）；3D 编程任务中位数约 11.79 美元一次（Arena）；一个网页设计任务约 175 美元（MindStudio）。
