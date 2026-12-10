# 周目变体登记：三族九态（`raven_tower`／`greenhouse`／`rose_pergola`）

> 建立：2026-10-22 ｜ 依据：主人 m00361 裁定（「双版本就加 --all 豁免」）＋ m00781 授权（补真机截图）＋判据 35pi（BG 布局一致性门禁）
> 目的：把「同一场景的周目渐进态」登记成**可查、可验、可追溯**的美术资产，而不是散落在 `week.rpy` 数据表里的一句注释。

## 一、一句话结论

`bg_raven_tower`／`bg_raven_tower_63b`／`bg_raven_tower_63c` **同机位、同构图**，是**同一场景的三个周目状态**（一周目常态 → 二周目 v1／v2 中间态 → 二周目 v3 全面荒废），⛔ **不是布局漂移**，因此不重制、在门禁里登记为豁免。

> 🔴 **订正（2026-10-22 真机取证后发现）**：本表初版写成「一周目＝63b」，**错**。
> 代码事实：`get_week2_bg_progressive()` 在 `persistent.week_ever_reached < 2` 时**原样返回常态图**（`YYZA/game/systems/week.rpy:176-177`）⇒ **一周目看到的是 `bg_raven_tower`，绝不会出现 63b**；63b 只属于二周目第 1–2 次重访，63c 属于第 3 次及以后（同一函数 `week.rpy:181-187`，`idx = min(count-1, 2)`）。已用真机截图三态取证（见 §二「真机截图」行）。

## 二、登记表

| 项 | `bg_raven_tower`（常态） | `bg_raven_tower_63b`（v1／v2） | `bg_raven_tower_63c`（v3） |
| --- | --- | --- | --- |
| 上屏名 | `bg_raven_tower` | `bg_raven_tower_63b` | `bg_raven_tower_63c` |
| 源库文件（美术库） | `美术/有翼之暗_BG/images/63_鸦舍鸟笼塔.png` | `美术/有翼之暗_BG/images/63b_鸦舍塔_白昼鸦群.png` | `美术/有翼之暗_BG/images/63c_鸦舍塔_空笼荒废.png` |
| 游戏内文件 | `YYZA/game/images/bg/bg_raven_tower.jpg` | `YYZA/game/images/bg/bg_raven_tower_63b.jpg` | `YYZA/game/images/bg/bg_raven_tower_63c.jpg` |
| 尺寸／体积 | 1920×1080 ／ 391,737 B | 1920×1080 ／ 454,364 B | 1920×1080 ／ 391,790 B |
| 别名声明 | `YYZA/game/images_bg.rpy:318` | `YYZA/game/images_bg.rpy:320` | `YYZA/game/images_bg.rpy:322` |
| 触发条件 | **一周目**（`week_ever_reached < 2`）一律常态 | **二周目第 1、2 次**进入该场景（`count` = 1／2 ⇒ `idx` = 0／1） | **二周目第 3 次及以后**（`idx` 顶到 2 后一直取最后一项） |
| 上屏点（唯一） | `YYZA/game/script/d1_arrival.rpy:1126` `scene expression get_week2_bg_progressive("bg_raven_tower") with dissolve` ⇒ 该函数返回值决定三态 | 同左（数据表 `YYZA/game/systems/week.rpy:146-150` `BG_WEEK2_PROGRESSIVE["bg_raven_tower"]`） | 同左 |
| 静态变体表（一次性替换路径） | — | — | `BG_WEEK2_VARIANTS["bg_raven_tower"] = "bg_raven_tower_63c"`（`YYZA/game/systems/week.rpy:115-122`） |
| 画面差异 | 冷绿光、笼门闭合、无鸟群、地面较干净 | 日光洒入、笼门大开、群鸟飞散、浮尘 | 暗部、单束天光、笼门闭合、笼内残骸 |
| 共同点（同机位证据） | 环形石墙同排窗洞、中央鸟笼同位置同比例、地面羽毛与骨骼分布一致 | 同左 | 同左 |
| 亮度均值（灰度） | —（未单列） | 93.1 | 51.9 |
| 对基准 `bg_raven_tower` 的梯度相关 | 基准 | **0.531**（门禁实测，记入豁免表） | **0.879** |
| `63b` 与 `63c` 之间 | — | **0.466** | 同左 |
| 判定 | 同机位同族，常态锚点 | 同机位双版本（周目渐进态），⛔ 非漂移 | 同左 |
| **真机截图**（Ren'Py 落盘，1920×1080） | `美术/有翼之暗_BG/周目变体登记_20261022/真机_week1_normal_bg_raven_tower.png` | `…/真机_week2_v1_bg_raven_tower_63b.png` | `…/真机_week2_v3_bg_raven_tower_63c.png` |
| 并排图（PIL 合成，非真机） | `…/raven_tower_周目三态并排_20261022.png`（三态横向对照，1920×440） | `…/raven_tower_63b_预览_20261022.png`（1280×720） | `…/raven_tower_63c_预览_20261022.png`（1280×720） |

> ✅ **截图性质分两类，⛔ 不可混称**：
> · **真机截图**（`真机_*.png`）＝`renpy.exe 8.5.3` 实际运行、全屏渲染后由 `renpy.screenshot()` 落盘，**1920×1080**、无 UI 覆盖层（探针内 `store.quick_menu = False`）。
> · **PIL 合成**（`*_预览_*.png`／`*_并排_*.png`）＝素材文件缩放拼接，**⛔ 不是真机截图**，仅用于美术页对照阅读。

## 二·补、温室（greenhouse）与蔷薇园藤架（rose_pergola）三态登记（2026-10-22 补 · 主人 m02694）

> 数据源：`YYZA/game/systems/week.rpy:144-163` `BG_WEEK2_PROGRESSIVE`（三族各有 v1／v2／v3）；触发函数 `get_week2_bg_progressive()`（`week.rpy:170-187`，`week_ever_reached < 2` 原样返回常态图；`idx = min(count-1, len-1)`）。
> 口径与 raven 一致：**一周目一律常态图**，v1／v2／v3 只属于二周目第 1／2／3 次起的重访。

### 2.1 温室 ｜ 常态 `bg_greenhouse` → `bg_greenhouse_81b`（v1／v2）→ `bg_greenhouse_ruins`（v3）

| 项 | `bg_greenhouse`（常态） | `bg_greenhouse_81b`（v1／v2） | `bg_greenhouse_ruins`（v3） |
| --- | --- | --- | --- |
| 游戏内文件 | `YYZA/game/images/bg/bg_greenhouse.jpg` | `YYZA/game/images/bg/bg_greenhouse_81b.jpg` | `YYZA/game/images/bg/bg_greenhouse_ruins.jpg` |
| 尺寸／体积 | 1920×1080 ／ 417,229 B | 1920×1080 ／ 480,254 B | 1920×1080 ／ 307,780 B |
| 别名声明 | `YYZA/game/images_bg.rpy:399` | `…:401` | `…:210` |
| 触发条件 | **一周目**（`week_ever_reached < 2`）一律常态 | 二周目第 1、2 次（`count`=1／2 ⇒ `idx`=0／1；v2 暂用 v1 兜底，`week.rpy:154` 注释「等美术补玻璃裂缝版」） | 二周目第 3 次起 |
| 上屏点（唯一） | `YYZA/game/script/d1_arrival.rpy:1149`（label `search_greenhouse`，L1144）`scene expression get_week2_bg_progressive("bg_greenhouse") with dissolve` ⇒ 返回值决定三态 | 同左 | 同左 |
| 画面差异 | 温室玻璃完好、绿植繁茂、铁架正常 | 枝叶枯黄、藤蔓断裂（`week.rpy:153` 标注 mean=67.7） | 玻璃碎裂、植物枯死、铁架锈蚀 |
| **真机截图**（1920×1080） | `美术/有翼之暗_BG/周目变体登记_20261022/真机_week1_normal_bg_greenhouse.png` | `…/真机_week2_v1_bg_greenhouse_81b.png` | `…/真机_week2_v3_bg_greenhouse_ruins.png` |

### 2.2 蔷薇园藤架 ｜ 常态 `bg_rose_pergola`（别名 → `_54b`）→ `_withered_v1`（v1）→ `_withered_v2`（v2）→ `_drought`（v3）

| 项 | `bg_rose_pergola`（常态，别名） | `bg_rose_pergola_withered_v1`（v1） | `bg_rose_pergola_drought`（v3） |
| --- | --- | --- | --- |
| 游戏内文件 | 别名 → `YYZA/game/images/bg/bg_rose_pergola_54b.jpg` | `YYZA/game/images/bg/bg_rose_pergola_withered_v1.jpg` | `YYZA/game/images/bg/bg_rose_pergola_drought.jpg` |
| 尺寸／体积 | 1920×1080 ／ 560,091 B | 1920×1080 ／ 548,647 B | 1920×1080 ／ 417,114 B |
| 别名声明 | `YYZA/game/images_bg.rpy:271`（另 `:624` 有一处**同内容重复声明**，见 §七） | `…:278`（另 `:626` 重复） | `…:272` |
| 触发条件 | **一周目**一律常态（别名指向盛夏繁花期 54b） | 二周目第 1 次（`idx`=0，`week.rpy:159` 标注 mean≈63） | 二周目第 3 次起 |
| 上屏点（唯一） | `YYZA/game/script/d1_arrival.rpy:1172`（label `search_rose_pergola`，L1167）`scene expression get_week2_bg_progressive("bg_rose_pergola") with dissolve` | 同左 | 同左 |
| 画面差异 | 蔷薇盛放、喷泉满水 | 半枯：几朵蔷薇枯黄、喷泉水位微降 | 全面干涸：蔷薇枯死、喷泉干涸、天光惨白 |
| 中间态 v2 | — | — | v2＝`bg_rose_pergola_withered_v2`（1920×1080／536,470 B，`week.rpy:160` 标注 mean≈58；二周目第 2 次） |
| **真机截图**（1920×1080） | `…/真机_week1_normal_bg_rose_pergola.png` | `…/真机_week2_v1_bg_rose_pergola_withered_v1.png` | `…/真机_week2_v3_bg_rose_pergola_drought.png` |

> ✅ **9 张真机图同批拍出**（2026-10-22，同一探针 `_bg_shot_probe2_20261022.rpy`，全屏 2560×1080 ⇒ 画面区 1920×1080）：三族各「一周目常态／二周目 v1／二周目 v3」，`renpy.screenshot()` 全部 ok=True，取证后状态已还原并只读复核（`reached=3 fullscreen=False`）。日志：`美术/有翼之暗_BG/周目变体登记_20261022/_bg_shot2.log`。

## 三、门禁留痕（为什么它不再报红）

1. `tools/bg_layout_allowlist.json` 第 3 条：`family=raven_tower`／`image=bg_raven_tower_63b`／`baseline=bg_raven_tower`／`corr=0.531`／`reason`＝二周目渐进异变 v1 中间态（同机位同构图，非漂移）／`evidence`＝判据 35pi ＋ `week.rpy:144-163` 设计意图 ＋ 2026-10-22 并排比对 ＋ 旁证 `_63c` 0.879 ／`since=2026-10-22`。
2. 门禁已扩「**弱引用**」口径：`"bg_*"` 字符串字面量（数据表动态选图的真实形态）也计入上屏引用 —— 否则这两张**只在数据表里出现**的图会整体失明（旧口径 refs=0）。
3. 门禁已上「**族内双基准**」：判读用族内最佳近邻 ＋ 连通分量检测（≥0.60 算连通），同一族的多个周目态不再靠「谁是基准」决定命运。

## 四、复验命令（一条不写盘）

```bash
python tools/check_bg_layout.py            # 期望 rc=0 PASS；raven 两行应显示 0.531（豁免）／0.879（✅）
python tools/check_bg_layout.py --all      # 期望 rc=0；含未上屏变体，同一族仍 PASS
python tools/ctrl_bg_layout.py             # 期望 19/19 成立（含 ⑪⑫⑬ 族内连通三例）
```

## 五、真机取证方法（可复现，探针已归档）

一次性探针源码已归档：`tools/_archive_products_20261022/_bg_shot_probe_20261022.rpy.txt`（运行日志同目录 `_bg_shot_20261022.log`）。**关键四步**：

1. **入口用 `--warp <文件名>:<label 行号>`**，⛔ 不要 warp 到 label 里面某一行——`renpy/warp.py` 取「该行之前最近的语句」，落进 label 中部会**跳过前半段**（实测后果：收尾的 persistent 还原没执行，把本机 `week_ever_reached` 从 3 留成 2）。
2. **原始状态先存后还原**：`persistent.week_ever_reached`／`_preferences.fullscreen`／`store.quick_menu` 取值入变量，末尾还原后再 `renpy.quit()`；**结束后另跑一个只读 `VERIFY` label** 复核（本机复核读数：`reached=3 fullscreen=False`，与取证前一致）。
3. **尺寸要原生 1920×1080**：普通窗口受桌面可用区限制会缩到 1738×977；改为**全屏**渲染（桌面 2560×1080 ⇒ 按高 1080 等比，画面区恰为 1920×1080），`renpy.screenshot()` 落盘即为 1920×1080。
4. **干净画面**：截图前 `store.quick_menu = False` 关掉常驻快捷菜单覆盖层（`screens.rpy:946`）。

## 六、剩余待办（本登记不覆盖）

- **v2 独立美术**：`BG_WEEK2_PROGRESSIVE` 的 v2 目前**暂用 v1（63b）兜底**（`week.rpy:148` 注释「等美术补笼门脱落版」）⇒ 补图后按新口径只需把名字写进数据表即被自动纳入族内连通判定；若与锚群断开，门禁会点名「第二个机位群」。
- **元宝生图通道**：2026-10-22 当日**账号冻结不可用**，本轮截图全部本地 Ren'Py／PIL 生成（判据 35pf：通道不可用时不硬撑）。

## 七、补充发现（2026-10-22 · ⛔ 本批未改，仅登记）

1. ✅ **重复声明已清理（2026-10-22 · 主人 m02836 授权）**：`YYZA/game/images_bg.rpy` 里**共 9 个名字**各有两处同内容声明（不止 rose 一族：`bg_castle_ravens_36e`／`bg_salon`／`bg_guest_room`／`bg_manor_tatami`／`bg_world_break_spire`／`bg_arima_entrance` ＋ `bg_rose_pergola` 三张）。做法＝保留规范分组里**先出现**的那条，删掉「孤儿声明补录组」的重复行（上方注释留痕）。`renpy lint` ⇒ 0 error；lint 的图片计数 **1,263 → 1,254**（重复语句原本被重复计入）。⚠️ `:635` 注释提到的 `bg_rose_pergola_54b_v1_withered` 仍是无声明行的死资产，本批未处理。
2. **v2 中间态仍是「暂用 v1 兜底」**（`week.rpy:148`、`:154` 两处注释），只 `rose_pergola` 已有独立 v2 美术。补图后只需把名字写进 `BG_WEEK2_PROGRESSIVE`，门禁族内连通判定会自动纳入。
3. **文档文件名仍带 `_raven_tower`**（本文件），内容已扩为三族。⛔ 未改名：`docs/00_看板与总览/开发进度.md`、`文档地图`、记忆日志均已按旧名引用，改名会产生幽灵指针（判据 35lp）。
