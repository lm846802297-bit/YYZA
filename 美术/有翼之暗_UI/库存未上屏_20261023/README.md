# UI 库存（零引用）· 库存未上屏_20261023

> **建立时间**：2026-10-23｜**授权**：主人 m03811（「搬 22 张零引用 UI 资产进 `美术/有翼之暗_UI/库存未上屏_20261023/`（git mv 记 R100）」）
> **性质**：**可逆退役区**——文件不删、只迁出游戏目录；git 侧记 **R100 rename**（历史可追）。
> **登记口径**：判「零引用」的三步（⛔ 少一步结论必错）——① 扫 `YYZA/game/**/*.rpy` 的 basename **与 format 前缀**（如 `ui_cb_symbol_`）；② 扫 `tools/**/*.py` 区分「生成器提到」与「运行期消费」；③ 回读命中行的**注释语境**（「勿用」「备用」≠ 在用）。
> **体检报告**：`美术/有翼之暗_UI/资产体检_20261023/UI资产体检_20261023.md`（149 张清晰度实测：**零放大**；本目录 22 张为零引用定性）

## ⚠️ 与旧裁定的关系（必读）

`.workbuddy/memory/2026-10-07.md:436` / `2026-09-12.md:1488` / `MEMORY_DETAIL.md:941` 记有 **2026-10-03 主人裁定「孤儿素材『不删不移』、仅台账登记」**，`fx_photo_grain.png`、`fx_redline_edit.png` 属该名单。

本次迁移**不违反**该裁定精神（仍是「不删」），但**移**了位置，依据是 **2026-10-23 主人 m03811 的明确指令**——它是更新的一条指令，覆盖这几张的「不移」部分。⇒ 后续若有人看到旧记录，以本页＋ m03811 为准。

## 清单（22 张 / 4.42 MB）

| # | 文件 | 尺寸 | 模式 | 体积 | 为什么没在用 |
| ---: | --- | --- | --- | ---: | --- |
| 1 | `cursor_link.png` | 48×48 | RGBA | 0.3 KB | 已弃用 —— `YYZA/game/options.rpy:174` 已声明归档到 `assets_archive/cursor_link_archived_20261010_ui01d.png` |
| 2 | `cursor_touch.png` | 48×48 | RGBA | 0.3 KB | 备用未接线 —— `YYZA/game/options.rpy:165`「引擎无 touch 样式名触发点，留作触屏备用」；现役指针为 `cursor_default.png`／`cursor_button.png` |
| 3 | `fx_photo_grain.png` | 1280×720 | RGBA | 2257.7 KB | 生成器遗留·未接线 —— 仅 `tools/gen_fx.py` 产出；原为 L5 胶片颗粒（2026-10-07 演出遮罩整体取消后无消费方）；属 2026-10-03「孤儿素材」名单 |
| 4 | `fx_redline_edit.png` | 1280×720 | RGBA | 9.7 KB | 生成器遗留·未接线 —— 仅 `tools/gen_fx.py` 产出；原为 L6 红笔圈改（同上次取消）；属 2026-10-03「孤儿素材」名单 |
| 5 | `ui_cb_symbol_neutral.png` | 48×48 | RGBA | 1.3 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 6 | `ui_cb_symbol_primary.png` | 48×48 | RGBA | 1.2 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 7 | `ui_cb_symbol_secondary.png` | 48×48 | RGBA | 0.6 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 8 | `ui_cb_symbol_square.png` | 48×48 | RGBA | 0.5 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 9 | `ui_cb_symbol_tertiary.png` | 48×48 | RGBA | 1.0 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 10 | `ui_cb_symbol_warning.png` | 48×48 | RGBA | 1.3 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 11 | `ui_ending_vignette.png` | 1920×1080 | RGBA | 7.9 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 12 | `ui_f7_marker_hover.png` | 48×48 | RGBA | 4.8 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 13 | `ui_logo_main.png` | 1200×280 | RGBA | 40.0 KB | 生成器遗留·未接线 —— 仅 `tools/gen_logo.py` 产出；运行期 logo 走文字/`ui_title_bg.jpg` 合成 |
| 14 | `ui_mainmenu_bg.png` | 1920×1080 | RGB | 1613.2 KB | 被替代 —— 现役主菜单背景是 `YYZA/game/gui.rpy:282` 的 `images/ui/title_bg.jpg` |
| 15 | `ui_mm_btn_hover.png` | 280×54 | RGBA | 11.1 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 16 | `ui_mm_btn_idle.png` | 280×54 | RGBA | 11.1 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 17 | `ui_mm_btn_selected.png` | 280×54 | RGBA | 11.1 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 18 | `ui_orn_border_top.png` | 1000×315 | RGBA | 455.7 KB | 生成器遗留·未接线 —— 无任何生成器、无 .rpy 引用（2026-09-12 记录为「1000×315 备用未接」） |
| 19 | `ui_orn_flourish.png` | 300×129 | RGBA | 34.1 KB | 明确勿用 —— `YYZA/game/systems/replay.rpy:547` 注释「勿用…那是实心大色块」 |
| 20 | `ui_orn_flourish_r.png` | 300×129 | RGBA | 34.1 KB | 明确勿用 —— 同上（镜像版） |
| 21 | `ui_title_btn_hover.png` | 320×58 | RGBA | 13.6 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |
| 22 | `ui_title_btn_idle.png` | 320×58 | RGBA | 13.6 KB | 生成器遗留·未接线 —— 运行期零引用（按钮态/装饰图，样式改由 colors/Frame 程序化生成） |

## 怎么复用（搬回路线）

1. `git mv "美术/有翼之暗_UI/库存未上屏_20261023/<文件名>" "YYZA/game/images/ui/<文件名>"`（⛔ 别只 `cp`，会丢 rename 历史）
2. 在 `YYZA/game/**/*.rpy` 里**先接线再用**：`add "images/ui/<文件名>"` / `Transform("images/ui/<文件名>", xysize=(w,h))` / `Frame(...)`
3. `renpy.exe "…/YYZA" lint` ⇒ 0 error；`python tools/check_image_defined.py` ⇒ 强/弱候选 0
4. 若要长期在位，把本表对应行删掉，并在 `docs/00_看板与总览/文件存放规范_20261015.md` §五 记一笔

## 维护

- 本目录只放**运行期零引用**的 UI 资产；有新图进来必须同时在「清单」表登记「为什么没在用」。
- 判断某张是否真的零引用，⛔ 别只 `grep` 文件名——本项目有 format 串引用（`frame_panel_%s_%s.png` 等），必须查**前缀**。

## 增补（2026-11-01）：icon_clue 16/24 旧尺寸档 6 张

> **授权**：主人 m05148 贴回建议表 A 行（「归档进库存区，或补 _16/_24 引用」⇒ 取归档）。
> **原路径**：`YYZA/game/images/ui/icons/`（注意复用时要搬回 **icons/** 子目录，⛔ 别按搬回路线第 1 条直接放到 `images/ui/` 根）。
> **零引用判定**（按本页三步口径）：全库 12 处 `icon_clue` 引用＝base ×3（`notebook_3d.rpy:383/395/441`）＋`_20` ×3（`notebook.rpy:316/330/344`）＋`_14` ×5（`notebook_3d.rpy:896-898` image 声明＋`:922-923` 页签）＋注释 1（`notebook.rpy:27`）；**16/24 两档零命中、也无动态模板构造该尺寸**。
> **发现者**：`tools/scan_undeclared_art.py`（提交 `d1a702b4`，登记 checkers.json screen 档）——归档后该器读数应归零。

| # | 文件 | 尺寸 | 模式 | 体积 | 为什么没在用 |
| ---: | --- | --- | --- | ---: | --- |
| 23 | `icon_clue_h_16.png`（原 icons/） | 16×16 | RGBA | 706 B | 缩放迭代旧档 —— 现役＝base（G7 大图）＋`_20`（列表行）＋`_14`（页签），16 档无消费方 |
| 24 | `icon_clue_h_24.png`（原 icons/） | 24×24 | RGBA | 1015 B | 同上 |
| 25 | `icon_clue_r_16.png`（原 icons/） | 16×16 | RGBA | 558 B | 同上 |
| 26 | `icon_clue_r_24.png`（原 icons/） | 24×24 | RGBA | 868 B | 同上 |
| 27 | `icon_clue_u_16.png`（原 icons/） | 16×16 | RGBA | 575 B | 同上 |
| 28 | `icon_clue_u_24.png`（原 icons/） | 24×24 | RGBA | 717 B | 同上 |
