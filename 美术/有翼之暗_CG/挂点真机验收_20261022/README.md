# 挂点真机验收 20261022（批 CB）

**目的**：把「数据层已接线」升级成「真机看得见」——对 7 处 C 档剪影挂点 ＋ `cg_mephisto_map_4f` 原作平面图挂点
逐处取证：`has_image` ＋ `renpy.loadable()` ＋ `renpy.screenshot()` 落盘（判据 10 PASS 三要件），并逐张目视核对画面内容。

**入口范式**（判据 35mx）：探针挂副本 `_voice_probe.rpy` 的 `label splashscreen` 分发，`YYZA_CGWIRE8_PROBE=1` 武装；
⛔ 未走 `main.rpy` start 门控（死路）／⛔ 未用 `--warp`（跳过前置语句坑）。副本由 `tools/probe_scaffold.py` 硬链接生成并跑完即清。

## 结果：静态 8/8 ＋ 落盘 8/8 ＋ 资产指纹零差异

| # | 图 | 挂点（剧本文件:行） | 画面内容（目视） | 截图 |
|---|---|---|---|---|
| 1 | `cg_silhouette_harbin_night_r01` | `d2_encounter.rpy:333` | 雪夜街角，抱襁褓女性背影，身后教堂尖顶与马车 | `真机_r01_harbin.png` |
| 2 | `cg_silhouette_pond_shore_night_r16` | `d3_amine.rpy:1448` | 塘边夜色，披外套男性背影，水中倒影 | `真机_r16_pond_shore.png` |
| 3 | `cg_silhouette_piano_night_r02` | `d5_makkato.rpy:805` | 琴房夜，坐在钢琴前的侧影，烛光窗户 | `真机_r02_piano.png` |
| 4 | `cg_silhouette_cell_night_r03` | `manor.rpy:742` | 地下牢房内景，栅栏与墙上投影 | `真机_r03_cell.png` |
| 5 | `cg_silhouette_pond_night_r04` | `epilogue.rpy:1973` | 池塘水中，人形立于水面，远处塔影 | `真机_r04_pond.png` |
| 6 | `cg_silhouette_funeral_dawn_r05` | `epilogue.rpy:1951` | 清晨送葬，伞群与灵车，湿石路反光 | `真机_r05_funeral.png` |
| 7 | `cg_silhouette_cradle_night_r20` | `epilogue.rpy:2152` | 婴幼儿室夜，空摇篮、摇椅、窗边人影与鸦 | `真机_r20_cradle.png` |
| 8 | `cg_mephisto_map_4f` | `manor.rpy:1953` | 宅邸起居室＋麦卡托立绘＋35% 黑罩＋竖幅平面图居中＋右侧页签屏 | `真机_map4f.png` |

第 8 处是对**挂点实际帧**的忠实复现（`bg_manor_living_day` ＋ `spr_fit_alpha("spr_makkato_01_sm") at sprite_left`
＋ `show black at manor_tale_memory` ＋ `show cg_mephisto_map_4f at manor_map_illust with dissolve`
＋ `show screen mephisto_map_button`，前置 `store._mephisto_map_open = False`），一并补上批 BV 遗留的「未做真机截图确认」。

## 现场事实（两处订正）

1. **`renpy.screenshot()` 出的是游戏分辨率，不是物理分辨率**：探针日志 `ENTER renpy=8.5.3.26051504 physical=(2560, 1080)`，
   但 8 张 raw 实测均为 **1920×1080**（无左右黑边）。故「全屏 2560×1080 → 裁掉两侧 320px」的旧预设本次**未触发**，
   `crop_shots` 走直通分支；`_raw_*.png` 与 `真机_*.png` 逐像素一致（已断言），raw 作为冗余中间产物移入
   `.trash/_cgwire8_raw_20261022/`（移动非删除）。
2. **脚手架 `report()` 的「探针结果 ❌ 无结果文件」是误报**：`ProbeSandbox.read_result()` 读的是默认结果文件名，
   本次探针按自定义名 `_cgwire8_probe_result.txt` 落盘 ⇒ 报告块那句不代表失败；真实读数见
   `_cgwire8_probe_result.txt`（8 行 CHECK ＋ 8 行 shot）与 `_cgwire8_probe.log`。

## 复现

```bash
"C:/Users/84680/.workbuddy/binaries/python/envs/default/Scripts/python.exe" tools/_probe_cgwire8.py
```

探针源码（归档件，副本已清）：`tools/_archive_products_20261022/_cgwire8_probe_20261022.rpy.txt`。
驱动：`tools/_probe_cgwire8.py`（本次一次性脚本）；整理：`tools/_cgwire8_tidy.py`。
> 注：`tools/_*.py` 走 `.gitignore:195` 一次性脚本口径，**不入仓库**（本地留存＋归档副本）；本目录只提交证据与文档。

## 判定口径

本目录只证「真机渲染得出来、画面与挂点语义相符」。**不证**「玩家在流程里一定走到该镜」——
那属剧本可达性，见 `美术/有翼之暗_CG/可达性审计_20261022/CG可达性审计_20261022.md` §十三／§十四。
