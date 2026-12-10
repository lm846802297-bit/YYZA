# 《有翼之暗》UI 切图规格清单

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`文档地图_20260918.md` ｜ `美术圣经_v2_重建草案_20260911.md` ｜ `v3.5_phase4_密室庄美术规格.md`


> 产出日期：2026-09-11 ｜ 配套代码层暗调皮肤已先行落地（`gui.rpy` 暗金调色 + `systems/notebook.rpy` 五屏暗遮罩/暗金描边）。
> 本文档是**美术级 UI 切图的待办规格**：当前界面靠代码占位可玩，下列切图产齐后可一键替换 `add`/`background` 提升质感。

## 一、命名与落位（硬性）

- **落位**：`YYZA/game/images/ui/`
- **命名**：`ui_{模块}_{元素}_{状态}.png`（**全 ASCII**，Ren'Py 不能用中文文件名当 image 名）
- **全屏级底色**：1920×1080 / JPEG q90 或 PNG-24
- **组件级元素**：按九宫格（Frame）或实际像素，PNG-24 带 alpha
- **唯一权威**：`design/art-bible/资产规格与命名规范.md` §2（地点/时段码表不适用 UI，本清单为 UI 专属补充）

## 二、风格锚点（切图必逐字复用）

```
暗黑哥特写实厚涂风格，低饱和暗色调，戏剧化单光源明暗对比，
暗金（#b8924a / #d9b86a）描边与做旧高光，黑铁/羊皮纸材质，
电影级 16:9 宽幅构图，超精细材质细节，阴郁肃杀氛围。
```
参数 `dst_intent=Text2Image` / `image_ratio=16:9`（全屏底）或按元素尺寸 / `seed=3`（换 seed = 换一批风格）。
⚠ 与 BG 锚点的区别：UI 切图不含场景人物，"空无一人"不适用；但**暗金描边色必须与 `gui.rpy` 当前 `accent_color=#b8924a` 一致**，否则切图与代码按钮色脱节。

## 三、切图清单（按模块）

| 模块 | 元素 | 状态 | 尺寸 | 命名 | 说明 |
|---|---|---|---|---|---|
| title 标题画面 | 背景 | — | 1920×1080 | `ui_title_bg.png` | 哥特纹章/暗翼剪影，游戏名可留空由文字渲染 |
| title | 开始/继续/设定按钮 | idle/hover | 组件 | `ui_title_btn_idle.png` / `ui_title_btn_hover.png` | 暗金描边铜牌 |
| main_menu 主菜单 | 背景 | — | 1920×1080 | `ui_mainmenu_bg.png` | 同 title 调性或更简 |
| main_menu | 按钮 | idle/hover/selected | 组件 | `ui_mm_btn_{idle,hover,selected}.png` | — |
| dialog 对话框 | 对话底框 | — | 1920×~420 | `ui_dialog_box.png` | 九宫格，下栏暗皮卷轴 |
| dialog | 人名框 | — | 组件 | `ui_name_box.png` | 上沿小牌 |
| notebook 手帐 | 主面板底 | — | 1180×720 | `ui_notebook_panel.png` | 对应代码 `frame xsize 1180 ysize 720` |
| notebook | 页签 | idle/sel | 组件 | `ui_notebook_tab_{idle,sel}.png` | 案件线索/推理钥匙/未解之物/时间轴 |
| notebook | 详情卡 | — | 组件 | `ui_notebook_detail.png` | 右侧 600×560 |
| timeline 时间轴 | 面板底 | — | 900×~ | `ui_timeline_panel.png` | 斜纹空带纹理 |
| genealogy 谱系 | 面板底 | — | 760×~ | `ui_genealogy_panel.png` | — |
| ending 终局 | 暗角 vignette | — | 1920×1080 | `ui_ending_vignette.png` | 可选，强化黑屏收束 |
| save/load 存档 | 槽位框 | — | 组件 | `ui_slot.png` | — |
| save/load | 页面按钮 | idle/hover | 组件 | `ui_page_btn_{idle,hover}.png` | — |
| pref 设置 | 面板 | — | 组件 | `ui_pref_panel.png` | — |
| pref | 滑块/开关 | — | 组件 | `ui_slider.png` / `ui_check.png` | — |
| history 历史 | 面板 | — | 组件 | `ui_history_panel.png` | — |
| confirm 确认 | 面板 | — | 组件 | `ui_confirm_panel.png` | — |
| quick 快捷栏 | 按钮 | idle/hover | 组件 | `ui_quick_{idle,hover}.png` | 自动/存档/快进/跳过 |
| misc | 滚动条 | — | 组件 | `ui_scrollbar.png` | 纵向 |
| misc | 进度条 | — | 组件 | `ui_bar.png` | — |

## 四、接入方式（代码侧预留）

- 全屏底：`screen ...: add "ui_title_bg"` 或 `add "ui_ending_vignette"`
- 面板：`frame: background "ui_notebook_panel"`（替换当前 `background "#121009e8"` 色块）
- 按钮：在 `screens.rpy` 对应 style 设 `background`；页签改 `notebook.rpy` 内 `textbutton` 的 `background`
- ⚠ 接入前务必 `renpy lint` + `launch_test` 真机验证（参考 `MEMORY.md` §六/§七）

## 五、生产优先级

1. **P0（玩家最常看）**：`ui_dialog_box` / `ui_name_box` / `ui_title_bg` / `ui_notebook_panel` + 页签
2. **P1**：主菜单、存档、设置、历史、确认、快捷栏
3. **P2**：时间轴/谱系面板、终局 vignette、滚动条/进度条

> 当前代码皮肤已能让游戏以暗金哥特调性可玩；切图是"质感升级"而非"功能阻塞"。
> 生成方式：可用 ImageGen 按本清单逐条出图（注意暗金色一致），或交美术。产出后回填本表"已产"列。
