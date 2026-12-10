# 周目变体登记_20261022 · 说明

本目录是**三族周目九态**（`raven_tower`／`greenhouse`／`rose_pergola`）的美术页登记素材：**真机截图 9 张**（3 族 × 一周目常态／二周目 v1／二周目 v3）＋**PIL 合成对照 4 张**（raven 专用）。
区分很硬：`真机_*.png` 是 `renpy.exe` 实际运行后由 `renpy.screenshot()` 落盘的图（1920×1080，⛔ 无 UI 覆盖层）；`*_预览_*.png`／`*_并排_*.png` 是素材文件缩放拼接，**⛔ 不是真机截图**。

| 文件 | 内容 |
| --- | --- |
| `真机_week1_normal_bg_raven_tower.png` | **真机**：`bg_raven_tower` 常态（一周目）——笼门闭合／无鸟群／冷绿光，1920×1080 |
| `真机_week2_v1_bg_raven_tower_63b.png` | **真机**：`bg_raven_tower_63b`（二周目第 1–2 次，v1／v2）——日光／笼门大开／群鸟，1920×1080 |
| `真机_week2_v3_bg_raven_tower_63c.png` | **真机**：`bg_raven_tower_63c`（二周目第 3 次起，v3）——空笼／单束天光／残骸，1920×1080 |
| `raven_tower_周目三态并排_20261022.png` | 三态横向对照板（1920×440，三张真机图各缩到 640×360） |
| `raven_tower_63b_预览_20261022.png` | `bg_raven_tower_63b` 素材预览，1280×720 |
| `raven_tower_63c_预览_20261022.png` | `bg_raven_tower_63c` 素材预览，1280×720 |
| `raven_tower_双版本并排_20261022.png` | 双版本并排对照板（1920×626），底部带门禁读数 0.531（63b）／0.879（63c） |
| `真机_week1_normal_bg_greenhouse.png` | **真机**：`bg_greenhouse` 常态（一周目）——玻璃完好／绿植繁茂，1920×1080 |
| `真机_week2_v1_bg_greenhouse_81b.png` | **真机**：`bg_greenhouse_81b`（二周目 v1／v2）——枝叶枯黄／藤蔓断裂，1920×1080 |
| `真机_week2_v3_bg_greenhouse_ruins.png` | **真机**：`bg_greenhouse_ruins`（二周目 v3）——玻璃碎裂／植物枯死／铁架锈蚀，1920×1080 |
| `真机_week1_normal_bg_rose_pergola.png` | **真机**：`bg_rose_pergola` 常态（一周目，别名→`_54b` 盛夏繁花），1920×1080 |
| `真机_week2_v1_bg_rose_pergola_withered_v1.png` | **真机**：`bg_rose_pergola_withered_v1`（二周目 v1 半枯），1920×1080 |
| `真机_week2_v3_bg_rose_pergola_drought.png` | **真机**：`bg_rose_pergola_drought`（二周目 v3 全面干涸），1920×1080 |

- 登记表（三态触发条件／上屏点／门禁留痕／复验命令／真机取证四步）：`docs/06_美术需求/周目变体登记_raven_tower_20261022.md`
- 源库原文件：`美术/有翼之暗_BG/images/63_鸦舍鸟笼塔.png`、`63b_鸦舍塔_白昼鸦群.png`、`63c_鸦舍塔_空笼荒废.png`
- 判定依据：判据 35pi ＋ 主人 m00361（63b／63c＝同机位双版本，非布局漂移）＋ m00781（补真机截图）
- ⚠️ 九张真机图同批拍出（2026-10-22，同一探针 `_bg_shot_probe2_20261022.rpy`，全屏 2560×1080 ⇒ 画面区 1920×1080），日志 `_bg_shot2.log`
- ⚠️ 口径订正：**一周目显示常态图 `bg_raven_tower`，不是 63b**（`get_week2_bg_progressive` 在 `week_ever_reached < 2` 时原样返回）；63b 只在二周目第 1–2 次重访出现
