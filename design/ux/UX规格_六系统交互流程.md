# UX 规格 · 六系统交互流程 ＋ 尾声双线

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`文档地图_20260918.md` ｜ `裁定_Y7Y8_QGHI_20260912.md` ｜ `sprint1_复盘汇编_20260912.md`


> 版本：v1（Phase 4 预制作 · 设计侧 UX 规格）
> 角色：design-strategist（文策渊）
> 状态：待主理人 + 用户拍板
> 依据：GDD 01–07（六系统 + 尾声双线）· `_一致性评审.md`（Y1/Y3/Y4 已定 · X1–X4 闭环）· ADR-006 色盲模式（4 类交互点）· `docs/architecture/main.md` §9（Serif 使用位置）
> 引擎现状：`YYZA/game/systems/notebook.rpy`（B 套 UI 唯一权威：notebook / timeline / genealogy / ending 四屏 + helper：`reached_layer` / `clues_by_cat` / `visible_annotations`）
> 输出路径：`design/ux/UX规格_六系统交互流程.md`

---

## ⓪ 总览：六系统 ＋ 尾声双线 → notebook 四屏对接矩阵

| 系统 | GDD | 主 UI 载体（notebook 四屏） | 引擎变量（状态变化落点） | 状态 |
|---|:--:|---|---|---|
| 01 推理拼图 | GDD-01 | `notebook_screen`（H/R 栏 · 拖拽组合）＋ 层门图标 | `collected` / `clue_order` / `clue_meta` / `layer` / `evidence_score` | ✅ 实现 |
| 02 手帐 | GDD-02 | `notebook_screen`（4 页签 H/R/U/timeline）＋ `notebook_timeline` | `tab`(screen) / `sel`(screen) / `visible_annotations(cid)` / `persistent.max_layer_ever` | ✅ 实现 |
| 03 选择点 | GDD-03 | `ending_screen`（D.6 终局画面）＋ 各模型内联 UI | `choice_selected` / `stay_at_layer` / `accept_layer` / `reject_layer(5)` / `week_count` | ✅ 实现 |
| 04 空白时间 | GDD-04 | `notebook_timeline`（存活元素归 02） | `persistent` 内部 / U11 触发 | ⚠️ 系统已废弃（存活元素见 §S4） |
| 05 倒带 | GDD-05 | F.7 记号（存活元素归 07） | `f7_marker_click_count` / `f7_marker_clicked` / `week_count` | ⚠️ 系统已废弃（存活元素见 §S5） |
| 06 结局登记 | GDD-06 | `genealogy_screen`（谱系图）＋ `ending_screen` ＋ `endings.rpy` 文本源 | `persistent.achieved_endings` / `persistent.max_layer_ever` / `ENDING_LINE` | ✅ 实现 |
| 07 尾声双线 | GDD-07 | `ch3_dual_memory`（剧本内联）＋ F.7 记号 | `week_count` / `f7_marker_click_count` / `f7_marker_clicked` / R18 `add_clue` | ✅ 实现（Round 3） |

**贯穿铁律**（每个系统都适用，后文不重复）：
- 铁律 A：**不出现任何数字分母**（共 6 层 / 结局 3/6 / 还有 N 个 / 未解 x/y）—— A.5 神秘感守则。
- 铁律 B：**不出现系统腔提示**（"未解锁" / "进度不足" / "你似乎还有什么没调查"）。
- 铁律 C：**结局文本一律进 `endings.rpy`**（约束 #3 · 控制清单 C-13），剧本层不得硬编码终局文案。
- 铁律 D：**色盲开关 `preferences.colorblind=False` 时 UI 与默认零差异**（ADR-006 · EP-02 零差异硬门）。

---

## S1 · 01 推理拼图系统

### 1.1 交互流程

```
[场景层] 玩家点击场景物证 / 剧本 H-Flag 触发
   → COLLECT：写入手帐 H 类（紧贴触发句，无弹窗）
   → JOURNAL：玩家在手帐内把 2–3 块证/推拖到一起
      ├─ 成功 → 轻微闪光 0.3s（不弹提示）→ 产出新块/钥
      ├─ 失败 → 块静默弹回（无音效/无文字/无红点，H.3.2）
      └─ 求助 → 手帐右上角 3 按钮（梳理/提示/确认，常驻不自动弹）
   → LAYER GATE：层达成（R 集满足 C.4.1）→ 层门点亮 → 交 03 选择点
```

### 1.2 界面元素与操作

| 元素 | 位置 | 操作 | 状态变化 | 反馈 |
|---|---|---|---|---|
| 证/推/钥卡片 | `notebook_screen` H/R 栏 | 拖拽至组合区 | `collected` / `clue_order` 追加 | 卡片进入列表（无计数） |
| 组合区（推步） | `notebook_screen` 详情区 | 拖 2–3 块 | 组合成功 → 新 `piece_created`；失败 → 静默 | 成功微光；失败无任何反馈 |
| 层门图标 | 谱系图/终局 | 自动点亮 | `layer` / `persistent.max_layer_ever` 更新 | 点亮演出（不显示 3/5） |
| 求助三档 | `notebook_screen` 右上角 | 点击 | `help_requested(tier)`（内部，不入收据，Y1 已定） | ①梳理=分组列表 ②提示=方向一句 ③确认=只判成立 |

### 1.3 notebook 对接点
- H/R 栏：`notebook_screen` 左右布局（左列表 `clues_by_cat` / 右详情 + 追记 `visible_annotations`）。
- 追记只写"追问"，如 `R08` L4/L5 追加两行；返回低层不消失（C.3b）。
- 色盲符号：H/R/U 页签前置 ●/◆/▲（见 §色盲）。

### 1.4 关键纪律
- ⛔ 不自动连线 / 不自动播推理动画（约束 #9）
- ⛔ 失败不提示"你还缺 X"（H.3.2 硬约束）
- ⛔ L5 步 15 必须玩家亲手拖（H.5.4）

---

## S2 · 02 手帐系统

### 2.1 交互流程

```
[常驻入口] 热键 / 右上角手帐图标（随时可开）
   → notebook_screen（4 页签：案件线索 H / 推理钥匙 R / 未解之物 U / 时间轴 timeline）
   → 页签切换 → 点条目 → 详情 + 追记浮层（visible_annotations 按 max_layer_ever 显现）
   → 求助 3 按钮常驻右上角
```

### 2.2 界面元素与操作

| 元素 | 规格 | 操作 | 状态变化 | 反馈 |
|---|---|---|---|---|
| 四页签 | H/R/U/timeline | 点击切换 | `tab`（screen 局部） | 页签高亮 |
| 条目列表 | H/R 页脚极小"有新条目"提示；**U 栏零计数** | 点击条目 | `sel`（screen 局部） | 详情打开 |
| 详情 + 追记 | 中性描述 + 追记（半透明纸条样式，Serif Light 22–26px） | 浏览 | `visible_annotations(cid)` 读取时计算 | 追记浮现（不主动弹） |
| 求助三档 | 梳理/提示/确认 | 点击 | `help_requested(tier)` | 见 S1.2 |
| 时间轴页 | `notebook_timeline`：6:6:0 对照，页脚固定「第二位见证者：—」 | 主动打开 | U11 触发（内部） | **无高亮/无提示/无弹窗** |

### 2.3 铁律要点
- U 栏：无总数、无条数、无红点、无音效（第六层共犯感的守点）。
- 追记只增不减；回到低层不消失（C.3b）。
- 求助次数**不计入收据 R23**（Y1 已定），仅作 U11 判定内部参考（Y2 默认落定）。

---

## S3 · 03 选择点表决系统

### 3.1 六模型交互总览

| 节点 | 模型 | 界面 | 操作 | 状态变化 | 反馈 |
|:--:|---|---|---|---|---|
| N1 | 发现式问答（Y3） | 描述框（自由文本，不列候选） | 玩家描述容器 | `desc_fail_count`；匹配成功 → R01 | 成功→开棺演出；失败→静默重描（H.3.2） |
| N2 | 举证式对质 | 双栏陈词 + 中央证据投递区 | 从手帐选证据投给一方 | `choice_selected(N2, option)` | 角色加固/反驳 → 站队 |
| N3 | 指认反砖（Y4） | 十块砖墙面板 | 点选一块砖 | 提交 R08 → 砖翻转 | 砖翻转演出（不评价对错）→ 墙塌升 L4 |
| N4 | 身份组装 | 四个分离身份块（手帐 H 类） | 拖到一起合成 | 变体分支（P3/L4.5/P1/P2/P5） | 依拼入证据不同进入不同变体 |
| N5′ | 批注回溯 | 已读文本「标记」按钮 | 标记可疑句 | `marked_suspicious_list` → 追记 | 追记浮现 → 亲手组合 L5 步 15 |
| N6′ | 终极表决（不新增 UI） | D.6 终局画面两按钮 | 认同/不接受 | `accept_layer(5)` / `reject_layer(5)` | 认同→E5；不接受→世界崩坏→E6 |

### 3.2 D.6 终局画面（统一规格 · `ending_screen`）

```
黑屏 2 秒 → 一句话（ENDING_LINE 变体）→ 两个按钮
  右：〔就这样结束〕= 认同/停下（必须保留，D.6）
  左：〔返回选择点〕= 局部回档（香月改稿，G.1 / 03 §3.7b）
```

- 选择点前自动存档；已到达 N 节点可自由跳回；已读跳过（05 GDD §3.5 硬约束）。
- 色盲：选项前缀 ●◆▲（`screens.rpy:201 screen choice()`，EP-02-S03）。

---

## S4 · 04 空白时间系统 —— ⚠️ 已废弃（2026-09-11）

> **主人裁定（2026-09-11）**：空白时间/倒带系统已主动删除（"对玩家的提升太过明显"），勿复活。
> 记录：`docs/00_看板与总览/开发进度.md §六`。GDD-04/05 文件保留作历史参考，**不作为 Phase 5 实现依据**。

### 4.1 存活元素：时间轴页（归 02 手帐）
- **实现位置**：`notebook_timeline`（notebook.rpy）—— 4 页签之第 4 页，常驻但零吸引。
- **功能**：显示各日动线；空白时段用"空带（斜纹）"、在场画实线；页脚固定「第二位见证者：—」。
- **交互**：玩家主动打开 → 亲手数出 6 : 6 : 0 → 触发 U11（N6′ 必要条件，04 GDD §3.6 口径保留）。
- **状态变化**：U11 内部 flag（`persistent` 子结构，不显示给玩家）。
- ⛔ 不做高亮、不弹提醒、不写"6:6:0"字面（玩家亲手数，F.6②）。

### 4.2 已删除部分（勿复活）
- Lv1/Lv2/Lv3 三级强度播放系统（黑屏「我……」等）——**不实现**。
- 明线暗线物理隔离机制（`dark_lines.rpy` 保留为数据层，播放逻辑不实现）。

---

## S5 · 05 倒带系统 —— ⚠️ 已废弃（2026-09-11）

### 5.1 存活元素：F.7 极轻记号（归 07 尾声双线）
- **实现位置**：`ch3_dual_memory_f7_entry`（`script/ch03.rpy:491` 区域，GDD-07 §3.3）。
- **交互**：二周目（`week_count == 2`）L5 尾声段 4 末尾，字幕「（……）」可点击 → `jump ch3_dual_memory_scene_3_dark`（段 3 暗线回放）→ 返回段 4 → 进 final。
- **状态变化**：`f7_marker_click_count += 1`（仅统计）· `f7_marker_clicked = True`（本次判定）· R18 `add_clue`（段 3 暗线末尾，07 §3.4）。
- ⛔ 无阈值、任意点击触发、可重复点击（F.7 第二遍效应核心）。

### 5.2 已删除部分（勿复活）
- 首次倒带演出（画面定格/时间轴逆流/六次空白重放）——**不实现**。
- 回档计数系统（`total_rewinds` 收据厚度）——**不实现**；收据 R23 数据源以 06 结局登记口径为准（见 `裁定_Y7Y8_QGHI_20260912.md` Q-H）。
- R18/R19 迁移位置裁定见 Q-H（R18→07 段 3 暗线末尾；R19→07 `ch3_final_scene` 前段）。

---

## S6 · 06 结局登记系统

### 6.1 交互流程

```
[触发] 03 选择点 choice_result → EndingRegistry 判定 → play_ending(ending_id)
   → ending_screen：黑屏 2 秒 → 一句话（ENDINGS_LINE）→ 两按钮
   → 谱系图 genealogy_screen：已解锁层名显示，空位留白
   → persistent.achieved_endings 追加
```

### 6.2 界面元素与操作

| 元素 | 规格 | 操作 | 状态变化 | 反馈 |
|---|---|---|---|---|
| 谱系图 | 只列已解锁层名；第 6 格显示"数字本身"；**不显示总数** | 查看 | `reached_layer()`（max(layer, max_layer_ever)） | 层名/留白 |
| 终局画面 | `ending_screen`：黑屏→一句→两按钮 | 选择 | Return("retry"/"accept") | 按钮语义反转（N6′） |
| 结局文本源 | `endings.rpy`（C-13 唯一权威） | — | `ENDING_LINE.get(layer)` | 见裁定 Y8 新增 E6/E7 常量 |
| 变体挂载 | 不显示数量（玩家不知道 L4 有多个版本） | 被动 | `variant_triggered(variant_key)` | 无 UI 标记 |

### 6.3 铁律要点
- ⛔ 不显示「共 6 层 / 结局 3/6 / 还有 N 个」。
- ⛔ 结局文本一律进 `endings.rpy`，本文档内不出现结局台词（Y8 裁定另文提供 E6/E7 文本常量）。
- 结局顺序 = 层级序（E1→E6），不是解锁序（7.5）。

---

## S7 · 07 尾声双线回忆系统

### 7.1 交互流程

```
[入口] 二周目 L5 尾声 ch3_epilogue_intro 结束
   → $ if week_count == 2 → jump ch3_dual_memory（4 段交错，53s）
       段1 12s（咖啡馆）→ 段2 15s（走廊）→ 段3 18s（现场）→ 段4 8s（沉默+F.7 记号）
   → F.7 记号可点击（无阈值）→ ch3_dual_memory_scene_3_dark（段 3 暗线回放）→ 回段 4
   → jump ch3_final_scene → 二周目终局（认同→E5 / 停下→E7）
   [三周目] week_count == 3 → 不触发本系统，直走 N6′→E6（不改动 03/05 GDD）
```

### 7.2 界面元素与操作

| 元素 | 规格 | 操作 | 状态变化 | 反馈 |
|---|---|---|---|---|
| 双线画面 | 同一套背景 + 滤镜切换（主角=暖 / 香月=冷） | 观看 | 无（纯演出） | 错位由观众自行看出 |
| 香月独白 | 白名单受限（Q-I 最终版） | 观看 | 无 | 只陈述状态，不认罪 |
| F.7 记号 | `（……）` 可点击 | 点击 | `f7_marker_click_count += 1` / `f7_marker_clicked = True` | 暗线回放（可重复） |
| 段 3 暗线末尾 | R18 `add_clue` | 自动 | `collected` 追加 R18 | 手帐 R 栏新增（无弹窗） |

### 7.3 纪律
- ⛔ 无角色说「香月是执笔者」（约束 #8；L5 无揭谜者）。
- ⛔ F.7 记号不显示"点击这里"/"发现新内容"（无提示文本）。
- ⛔ 三周目重走不重复触发（`week_count == 2` 硬编码分支，07 §3.5）。

---

## S8 · 状态变量总表（引擎变量 ↔ 系统）

| 变量 | 类型/载体 | 所属系统 | 说明 |
|---|---|---|---|
| `collected` / `clue_order` / `clue_meta` | run state（default） | 01/02/06 | 线索收集与手帐排列 |
| `layer` | run state（default） | 01/03/06 | 当前层（0–5） |
| `persistent.max_layer_ever` | meta state | 02/06 | 跨稿最高层（追记/谱系图判定） |
| `persistent.achieved_endings` | meta state | 06 | 已达成结局列表 |
| `persistent.n6_seen` | meta state | 03/06 | N6 是否已见 |
| `desc_fail_count` | run state（default） | 03-N1 | 描述失败计数（≥2 后可自查手帐） |
| `week_count` | run state（default） | 03/07 | 周目计数（1/2/3） |
| `f7_marker_click_count` | run state（default） | 07 | F.7 累计点击（仅统计） |
| `f7_marker_clicked` | run state（default） | 07 | F.7 本次是否点击（bool） |
| `preferences.colorblind` | preferences | 全局 | 色盲符号开关（默认 False） |
| `trust_kazuki` / `evidence_score` | run state（default） | 01 | 内部计数（不显示给玩家） |

---

## S9 · 色盲模式 4 类交互点符号叠加位置（ADR-006 对齐）

> 符号库：`data/colorblind_symbols.rpy`（EP-02-S01）；开关：`preferences.colorblind`（默认 False）；`False` 时零差异。

| # | 交互点 | 落点 | 符号 | 叠加位置 |
|:--:|---|---|---|---|
| 1 | **选择按钮** | `screens.rpy:201 screen choice()`（N1–N5′ 表决） | 第 1/2/3 项 ●/◆/▲ | 选项文字前 1 字符宽，与文字同字号 |
| 2 | **证据分类** | `notebook_screen` 页签（notebook.rpy:70-81） | H=● R=◆ U=▲ 时间轴=○ | 页签文字前，accent `#b8924a` |
| 3 | **结局标记** | `ending_screen`（notebook.rpy:227）＋ 谱系图（notebook.rpy:202-208） | 结局编号前 △；谱系图层名前 □ | 编号/层名前 1 字符宽 |
| 4 | **F.7 极轻记号** | `ch3_dual_memory_f7_entry`（ch03.rpy:491 区域） | 中心叠加 ● | 点击区几何中心，色保持 `#555555` 不新增色，24–32px |

**符号实现要点**（EP-02 对齐）：
- 符号是字符（Unicode），随 `preferences.text_size_scale` 缩放；50% 档不遮挡原信息（ADR-006 §7）。
- 禁止"隐藏符号 = 加空格占位"（会造成 False 分支像素差异，EP-02 §七零差异硬门）。
- 黑影三态颜色 `#3A3A3F→#6B6B72→#8A8A92` 明确不覆盖（ADR-006 §1.2）。
- 结局文本/层名符号：结局编号前 △（warning），谱系图层名前 □（结构容器）。

---

## S10 · 交付边界与风险

### 10.1 本规格不覆盖
- 视觉/样式/具体像素布局 → art-director（`design/art-bible` + ui-design-specs）。
- Ren'Py 实现细节（screen 代码、动画参数）→ engineering-lead（Phase 5）。
- F.7 记号点击后文字变化的具体呈现 → 已由 Q-G 裁定（`裁定_Y7Y8_QGHI_20260912.md`）。

### 10.2 已知风险
| # | 风险 | 缓解 |
|:--:|---|---|
| R1 | 04/05 系统已废弃但 GDD 文件仍在，工程侧可能误读 | 本文 §S4/S5 明确"勿复活"；Phase 5 拆分以本文为准 |
| R2 | `endings.rpy` 现有 `ENDING_LINE` 为过时占位文案，与 E-ID 体系不同维度 | 见裁定 Y7/Y8：Phase 5 需按 E-ID 重构常量 |
| R3 | N4 身份组装需要 `get_visible_relations` helper（notebook.rpy 尚未实现） | Phase 5 补 helper；输入来自 H 类 + 时间轴（02 §3.1） |
| R4 | 色盲符号在暗调皮肤识别度 | EP-02-S07 三档截图验收；必要时仅调符号亮度 |

---

> **本规格与 GDD 01–07 / ADR-006 的一致性由 `design/gdd/_一致性评审.md` 统一验证。**
> 任何 GDD 修改须回查本规格；本规格修改须同步 `裁定_Y7Y8_QGHI_20260912.md`。
