# EP-01 · Serif 字体接入

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`文档地图_20260918.md` ｜ `ADR-008_包体积门控重设.md` ｜ `sprint1_复盘汇编_20260912.md`


- **Epic ID**：EP-01
- **对应 ADR**：ADR-005（字体方案，技术追认 art-bible v3 §3.3）
- **状态**：Ready for Sprint（Phase 4 预制作拆分）
- **负责人**：engineering-lead（程基岩）
- **引擎**：Ren'Py 8.5.3
- **目标交付**：Phase 5 制作的 Story 清单 + 可测验收标准（本文件只出设计，不落实现代码）

---

## 一、Context

art-bible v3 §3.3 已拍板「部分 Serif」：正文 96% 场景保持 Sans，仅 6 处使用点切换到 Serif。
ADR-005 定为**方案 A · 完整包接入**（Source Han Serif CN Regular + Light 两字重，全字库覆盖，
+20MB 已入资产清单 R-01），并硬性要求 SIL OFL 1.1 授权打包（OFL.txt + about 致谢）。

**Phase 4 需先拆为可执行 Story 的原因**：
1. 字体是资产 + 代码 + 授权三件事，落地顺序有依赖（先有字体文件，才能改引用）
2. 6 处使用点分布在 4 个文件（gui.rpy / notebook.rpy / ch01-03 / ch03 尾声 / about），每处可独立验收
3. 字号缩放三档接口（50/100/150%）与 ADR-006 色盲符号协同，需同步验收

### 1.1 现状核对（2026-09-12 实测，与权威文档的偏差标注）

| 项 | main.md/ADR 表述 | 实际现状 | 对拆分的影响 |
|---|---|---|---|
| fonts/ 目录 | `game/fonts/` 含 4 文件 | **`game/fonts/` 不存在**；`SourceHanSansLite.ttf` 在 `game/` 根目录 | S-01 需先决策目录形态（默认迁移到 fonts/） |
| 关于页 | `gui/about.rpy` | **`about.rpy` 不存在**；关于页 = `screens.rpy:536 screen about()` + `options.rpy:29-36 gui.about` 文本 | S-07/S-09 指向 `options.rpy` 文本区 |
| 尾声 | `script/epilogue.rpy` | **`epilogue.rpy` 不存在**；尾声在 `ch03.rpy`（ch3_dual_memory:390 / _play:408 / ch3_final_scene:578） | S-06 指向 `ch03.rpy:408` 开场 |
| 章节页标题 | ch01/02/03.rpy 章节页 | 三章**无转场章节页画面**（仅文件头注释 + 结尾切片语 ch01:641/ch02:654） | S-05 标为条件性 Story |

---

## 二、Goals / Non-Goals

**Goals**：
- 6 处使用点全部切换为 Serif，字重/字号符合 ADR-005 §3.1 规格
- `preferences.text_size_scale` 三档（0.5/1.0/1.5）可线性缩放 Serif 元素
- SIL OFL 1.1 授权闭环（OFL.txt 随包 + 致谢段）
- 包体积无硬门（2026-09-12 裁定取消，ADR-008 §10；仅记录），加载失败回退 Sans 天然可用

**Non-Goals**（明确不做）：
- ❌ 不做**全 Serif**（正文/对话/选项仍 Sans，main.md §9.1）
- ❌ 不做 pyftsubset 子集化（ADR-005 方案 B 已否决，缺字风险不可接受）
- ❌ 不做系统字体 fallback（ADR-005 方案 C 已否决）
- ❌ 不改 `gui.text_font`（正文 Sans 不变，gui.rpy:59）
- ❌ 不重画字体资产、不引入第三方字体

---

## 三、Story 拆分

> 命名：`EP01-S01` … 依赖：`EP01-S0x` 必须先行。验收标准均可通过
> `check_rpy.py` / `launch_test.py` / 真机截图 三类手段验证。

### EP01-S01 · 字体资产落盘（fonts/ 目录 + Serif 两字重 + OFL.txt）
- **任务描述**：创建 `YYZA/game/fonts/`；放入 `SourceHanSerif-Regular.otf`、`SourceHanSerif-Light.otf`（全字库 CN，GB18030 覆盖）；放入 `OFL.txt`（SIL OFL 1.1 原文，官方 208 行版本）。
- **涉及文件**：新增 `game/fonts/SourceHanSerif-Regular.otf`、`game/fonts/SourceHanSerif-Light.otf`、`game/fonts/OFL.txt`；决策项：现有 `game/SourceHanSansLite.ttf` 是否迁移到 `game/fonts/`（默认迁移，同步改 `gui.rpy:59/62/65` 三处路径；若评审要求最小改动可暂留根目录，记入 ADR-005 附录）
- **验收标准**：
  1. `game/fonts/` 下存在 3 个新文件，Serif 两字重字节数均 > 5MB（全字库）
  2. 若迁移 Sans：`gui.rpy:59/62/65` 三处路径指向 `fonts/SourceHanSansLite.ttf`，`launch_test.py` 20s 无新 errors.txt
  3. 未迁移 Sans：`gui.rpy` 三处路径不变，仅新增 fonts/ 下 Serif + OFL
- **依赖**：无（本 Epic 首个 Story）

### EP01-S02 · gui.rpy 三字体别名
- **任务描述**：在 `gui.rpy` 字体区（第 59–65 行附近）追加 3 个别名，正文 `text_font` 不动：
  `nameplate_font = "SourceHanSerif-Regular.otf"`、`tracing_font = "SourceHanSerif-Light.otf"`、`chapter_font = "SourceHanSerif-Light.otf"`。
  **字重降级规则（美术侧 Phase 4 裁定）**：50% 档下 Light 元素（追记 / 章节页 / 卷标题）落 10–13px，Light 字重 <12px 过细 → 该档自动改用 Regular 字重（`tracing_font` / `chapter_font` 在 50% 档解析为 `SourceHanSerif-Regular.otf`）；名牌本就 Regular，无影响。降级逻辑建议收敛为一个 helper（如 `serif_font(kind, scale)`），供 S-04/05/06 复用。
- **涉及文件**：`gui.rpy:59-65`（追加，不改 59 行 text_font）
- **验收标准**：
  1. `define gui.nameplate_font` / `gui.tracing_font` / `gui.chapter_font` 三行存在且路径与 S-01 落盘文件一致
  2. `gui.text_font` 仍为 `SourceHanSansLite.ttf`（grep 断言未变）
  3. `renpy lint` FATAL = 0
  4. 字号缩放 50% 档下追记 / 章节页标题渲染为 Regular 字重；100% / 150% 档为 Light（截图 / 断言，与 EP01-S08 协同）
- **依赖**：EP01-S01

### EP01-S03 · 角色名牌切换 Serif Regular
- **任务描述**：`who` 前缀（说话人名牌）style 字体切到 `gui.nameplate_font`；字号保持现有 `gui.name_text_size`（gui.rpy:71）基准，验收时与 ADR-005 规格（20–22px 设计基准）比对截图。
- **涉及文件**：`gui.rpy:62`（`name_text_font` 改为引用 nameplate_font）或名牌 style 定义处
- **验收标准**：
  1. 对话出现说话人时，名牌字符渲染为 Serif Regular（真机截图与 Sans 版本对比可辨）
  2. 名牌区域无裁切/换行回归（对比切换前后截图，namebox 尺寸不变）
  3. `launch_test.py` 20s 无新 errors.txt
- **依赖**：EP01-S02

### EP01-S04 · 追记浮层切换 Serif Light
- **任务描述**：`visible_annotations` 渲染的追记文本（`systems/notebook.rpy` 第 134–136 行 `text "▪ 追记"` 与 `text "[line]"`）切到 `gui.tracing_font`。
- **涉及文件**：`systems/notebook.rpy:125-136`（追记 frame 段）
- **验收标准**：
  1. 手帐详情页出现追记时，追记文本渲染为 Serif Light（截图对比）
  2. 追记 frame 宽度 540 不溢出（`xsize 540` 不变，长追记仍换行不裁切）
  3. 追记字号与正文（`text size 26` 详情 / `size 22` 追记）可分辨
- **依赖**：EP01-S02

### EP01-S05 · 章节页标题切换 Serif Light（条件性）
- **任务描述**：现状 ch01/02/03 **无转场章节页画面**（核对：仅有文件头注释 + 结尾切片语 `ch01.rpy:641` / `ch02.rpy:654`）。本 Story 为条件性：若 Phase 5 制作时新增章节转场标题文本 → 使用 `gui.chapter_font`（Serif Light）；若维持现状 → 标记 N/A 并在验收中说明「三章无章节页，无遗漏」。
- **涉及文件**：`script/ch01.rpy:641`、`script/ch02.rpy:654`、`script/ch03.rpy`（结尾段）——仅在出现章节标题类文本时改
- **验收标准**：
  1. grep `script/ch0*.rpy` 无遗漏的章节标题 text 节点（有则已切 chapter_font）
  2. 若无章节页：验收记录写明「N/A：无章节页画面」，不阻塞
- **依赖**：EP01-S02

### EP01-S06 · 尾声卷标题切换 Serif Light
- **任务描述**：尾声双线开场卷标题（`ch3_dual_memory_play` 段）切到 `gui.chapter_font`（Serif Light）。实现时在 `ch03.rpy:408` 开场处确认是否存在卷标题文本节点，有则替换字体。
- **涉及文件**：`script/ch03.rpy:390-420`（ch3_dual_memory → ch3_dual_memory_play 开场）
- **验收标准**：
  1. 二周目触发 dual_memory 后，尾声开场卷标题渲染为 Serif Light（截图）
  2. 卷标题无裁切，字号与正文区分明显
- **依赖**：EP01-S02、EP03-S04（需周目触发可达尾声；可先以手工跳转 label 验证）

### EP01-S07 · 关于页/制作人员名单标题切换 Serif Regular
- **任务描述**：关于页标题（`screens.rpy:536 screen about()` 的 `use game_menu(_("关于"))` 标题区）切到 `gui.nameplate_font`（Serif Regular）；`options.rpy:29-36` 的 `gui.about` 正文保持 Sans（非标题不换字体）。
- **涉及文件**：`screens.rpy:536-545`（about 屏标题）、`gui.rpy`（若需标题 style 变量）
- **验收标准**：
  1. 游戏菜单 → 关于，页面标题「关于」渲染为 Serif Regular（截图）
  2. 关于正文（gui.about 文本）仍为 Sans，无整体字体漂移
- **依赖**：EP01-S02

### EP01-S08 · 字号缩放三档接口
- **任务描述**：新增 `default preferences.text_size_scale = 1.0`（三档 0.5/1.0/1.5）；在设置面板（`screens.rpy:717 screen preferences()`）加「字号缩放」控件；Serif 元素（名牌/追记/章节页/卷标题/关于标题）尺寸 = 基准 × scale；**色盲符号（●◆▲○□△）随字号缩放**（ADR-006 §7，字符级叠加）；**不缩放对象**：UI 图标、按钮图形（非字符级视觉标记）。
- **涉及文件**：`gui.rpy`（default 声明）、`screens.rpy:717+`（设置项）、S-03/04/06/07 对应元素（接入 scale）、EP01-S02 helper（字重降级）
- **验收标准**：
  1. 设置面板出现三档控件，切换后名牌/追记字号线性变化（截图 50/100/150% 三档）
  2. 50% 档下 Serif 元素 ≥ 10px 可读；Light 字重 50% 档降级 Regular（ADR-005 §3.6 / EP01-S02）
  3. 色盲符号（●◆▲○□△）随 scale 线性缩放，50% 档 12px 仍可辨（与 EP02-S07 协同验收）
  4. `launch_test.py` 20s 无新 errors.txt
- **依赖**：EP01-S02、EP01-S03/S04/S06/S07 至少其一（提供可观察元素）

### EP01-S09 · 字体致谢段
- **任务描述**：在 `options.rpy:29-36` 的 `gui.about` 文本区追加「字体致谢」段：明列 Source Han Sans / Source Han Serif，SIL OFL 1.1 出处（openfontlicense.org）。缺失 = 授权违规（ADR-005 §3.3，不可选）。
- **涉及文件**：`options.rpy:29-36`
- **验收标准**：
  1. `gui.about` 文本含「思源黑体 / Source Han Sans」「思源宋体 / Source Han Serif」「SIL OFL 1.1」三关键词
  2. 关于页可见致谢段（真机截图）
  3. `check_rpy.py` 无新增 FATAL（C-05 误报 2 条 WARN 维持基线）
- **依赖**：EP01-S01（OFL.txt 存在为致谢的前提）

### EP01-S10 · 加载回退验证 + 包体积 audit
- **任务描述**：验证 Serif 加载失败回退 Sans（Ren'Py 原生行为，不需自定义代码）；跑 `audit_asset_size.py` 记录总包（无硬门，ADR-008 §10）（硬门见 ADR-008；基线/余量见 main.md §6.1）。若 `audit_asset_size.py` 尚不存在，本 Story 含新增该工具的需求（移交 test_plan.md §四）。
- **涉及文件**：`tools/audit_asset_size.py`（新增/复用）、`YYZA/game/` 资产目录
- **验收标准**：
  1. 临时改名 Serif otf 后启动游戏：不崩溃、不阻断，名牌回退 Sans（还原后恢复 Serif）
  2. `audit_asset_size.py` 输出各分类体积 + 剩余余量，总包仅记录（无硬门，ADR-008 §10）
  3. Serif 首次名牌显示延迟 < 500ms（惰性加载，非启动阻塞；launch_test 观察）
- **依赖**：EP01-S01~S09 全部

---

## 四、Story 依赖图（Mermaid）

```mermaid
graph LR
    S01[EP01-S01 字体资产落盘] --> S02[EP01-S02 三别名]
    S02 --> S03[EP01-S03 名牌]
    S02 --> S04[EP01-S04 追记]
    S02 --> S05[EP01-S05 章节页*]
    S02 --> S06[EP01-S06 尾声卷标题]
    S02 --> S07[EP01-S07 关于标题]
    S03 & S04 & S06 & S07 --> S08[EP01-S08 字号缩放]
    S01 --> S09[EP01-S09 致谢段]
    S01 & S02 & S03 & S04 & S05 & S06 & S07 & S08 & S09 --> S10[EP01-S10 回退+audit]
```

- S-05 为条件性（当前三章无章节页，可标记 N/A 快速通过）
- S-06 表面依赖 EP03（周目触发可达尾声），但可用 `jump ch3_dual_memory_play` 手工验证，不阻塞并行

---

## 五、验收汇总表（Phase 5 制作完成时逐项勾选）

| Story | 验收要点 | 验证手段 |
|---|---|---|
| S01 | fonts/ 3 文件落盘；Sans 迁移决策记录 | ls + launch_test |
| S02 | 3 别名存在；text_font 未变 | grep + lint |
| S03 | 名牌 Serif 渲染 | 截图 + launch_test |
| S04 | 追记 Serif 渲染 | 截图 |
| S05 | 章节页 N/A 或已切 | grep |
| S06 | 尾声卷标题 Serif | 截图 |
| S07 | 关于标题 Serif / 正文 Sans | 截图 |
| S08 | 三档缩放 + 符号不缩放 | 截图三档 |
| S09 | 致谢段关键词 | grep + 截图 |
| S10 | 回退 Sans + 包体积仅记录 | launch_test + audit |
