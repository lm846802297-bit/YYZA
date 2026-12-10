# C 档 7 张 bg 插入镜 · 真机验收（2026-10-22）

> 🔗 **关联**：`美术/有翼之暗_BG/本机重出_20261022/README_本机重出7张_20261022.md`（出图与接线）｜`美术/有翼之暗_CG/挂点真机验收_20261022/README.md`（批 CB · 7 剪影 ＋ map_4f）

## 一、为什么做这一批

批 CB 只验了 **CG 侧 8 处挂点**（7 张剪影 ＋ `cg_mephisto_map_4f`）。这 7 张 C 档 bg 是同一批插入镜的**第一帧**
（`bg → 人影 → 切回`），此前只有「数据层已接线」的结论 —— 而**图在位 ≠ 已接线 ≠ 玩家真能看见**（判据 35mz）。
本轮把它们补成**真机取证**。

## 二、入口与纪律

- 入口＝判据 **35mx**：副本 `_voice_probe.rpy` 的 `label splashscreen` 分发 ＋ env `YYZA_BG7_PROBE=1` 武装。
  ⛔ 不挂 `main.rpy` 的 start 门控（死路）｜⛔ 不用 `--warp`（会跳过前置语句，批 BM 实证）。
- 取证＝判据 **10** 三要件：`has_image`（`renpy.display.image.images` 注册表）＋ `renpy.loadable()` ＋ `renpy.screenshot()` 落盘且字节 > 0；
  驱动侧再加一条**尺寸复核 1920×1080**（判据 35ps：screenshot 出的是**游戏分辨率**，不是 physical 2560×1080）。
- 帧复现＝`scene <bg> with None` → `pause 0.6` → `screenshot()`（批 BM 纪律：⛔ 不截上一帧）。
  7 处挂点在剧本里都是 `scene bg_X with dissolve`，`scene` 会清空图层 ⇒ 落定帧＝纯 bg，无立绘叠加。
- 探针源码归档：`tools/_archive_products_20261022/_bg7_probe_20261022.rpy.txt`；驱动 `tools/_probe_bg7.py`（一次性）。

## 三、读数（本批实测）

| 项 | 读数 |
| --- | --- |
| 静态（`has_image` ＋ `loadable`） | **7/7** |
| 落盘（`ok=True` 且字节 > 0） | **7/7**（1.9–2.9 MB／张） |
| 落盘图尺寸 | **7/7 = 1920×1080** |
| 资产指纹（3713 项） | `89273e2c45cc → 89273e2c45cc` **零差异 ✅** |
| 副本 `lint` | **rc=0**（1.9s） |
| 真机跑 | **rc=0 / 10.7s**（Ren'Py 8.5.3.26051504｜physical=(2560,1080)） |
| 清场 | ✅ 已删除（副本 1295.8 MB，硬链接 3713 ＋ 真拷贝 1086，降级 0） |

> ⚠️ 脚手架结论块里打出的 `探针结果：❌ 无结果文件 _bg7_probe_result.txt` 是**假红**——它读的是**默认**结果文件名，
> 本探针按自定义名落盘（判据 **35ps** 已记此陷阱）。判定以 `_bg7_probe_result.txt` 的**真实内容**为准。

## 四、逐处挂点与目视核对

| 编号 | 图 | 挂点 | 插入形态 | 目视核对 |
| --- | --- | --- | --- | --- |
| c01 | `bg_harbin_corner_night_c01` | `d2_encounter.rpy:328` | 绢代 1918 往事追述镜 → 人影 R01 → 切回本图 | 雪街 ＋ 教堂圆顶压雪 ＋ 敞门马车 ✓（对上「教堂的圆顶压着一层白」「一辆敞着门的马车停在路边」） |
| c02 | `bg_piano_room_night_c02` | `d5_makkato.rpy:802` | 态度回响闪回镜 → 切回 `bg_hall` | 三角钢琴 ＋ 蒙白布的家具 ＋ 烛台 ✓ |
| c03 | `bg_dungeon_cell_night_c03` | `manor.rpy:739` | 地下室「像过去的牢房」想象镜 → 切回 `bg_manor_cellar` | 铁栅牢房 ＋ 草铺 ＋ 锁链 ✓ |
| c04 | `bg_pond_inwater_night_c04` | `epilogue.rpy:1970` | 元层意象镜 → 人影 R04 → 切回 `bg_meta_space` | 水面低视角 ＋ 倒着的尖塔倒影 ✓（对上「水里也有三座塔，倒着。分不清哪一边才是天」） |
| c05 | `bg_funeral_street_dawn_c05` | `epilogue.rpy:1948` | 元层意象镜 → 人影 R05 → 切回 `bg_meta_space` | 送葬车队 ＋ 花圈灵车 ＋ 晨雾 ✓ |
| c06 | `bg_pond_shore_night_c06` | `d3_amine.rpy:1444` | 梅德韦杰夫溺水追述镜 → 人影 R16 → 切回本图 | 塘边芦苇 ＋ 黑水 ＋ 远处塔影 ✓（对上「黑水一动不动，三座尖塔倒着躺在水里」） |
| c07 | `bg_nursery_night_c07` | `epilogue.rpy:2148` | 元层意象镜 → 后接既有 CG2 | 婴儿床 ＋ 摇椅 ＋ 窗台乌鸦 ✓ |

> c01／c06 各有一处 `scene` 回切（`d2_encounter.rpy:335`／`d3_amine.rpy:1450`），同一张图，不重复计挂点。

## 五、复跑

```bash
# 须用装了 requirements.txt 依赖的解释器（缺 Pillow ⇒ check_bg_layout 报 rc=3，且本驱动无法复核尺寸）
python tools/_probe_bg7.py
```

判 PASS 须 **三处同时成立**：静态 7/7 ＋ 落盘 7/7 ＋ 尺寸 7/7（且指纹零差异）。
