# 主架构 · Ren'Py 视觉小说《有翼之暗》

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`文档地图_20260918.md` ｜ `架构评审.md` ｜ `control_checklist.md`


- **版本**：v2.0（2026-09-12）
- **状态**：Accepted（Phase 3 拍板）
- **负责人**：程基岩（engineering-lead）
- **引擎**：Ren'Py 8.5.3
- **项目代号**：YYZA
- **本文件显式 supersede**：`docs/architecture/架构文档.md` v0.1（2026-09-10, 35KB）—— 保留存档供历史追溯，但 Phase 4 起**以本文件为唯一权威**

---

## 一、顶层三句（架构铁律）

1. **三态状态分层**：run state（可回退，随存档）+ meta state / persistent（不可回退，跨存档）+ week state（ADR-007 混合持久化的子结构）
2. **五层代码分层**：script / systems / data / gui / images（单向依赖，上层不 import 下层）
3. **UI 单一权威**：B 套 `systems/notebook.rpy` 唯一权威，A 套 `screens/` 四件已停用（MEMORY.md §七）

---

## 二、五层代码分层

```
YYZA/game/
├── script/            # L1 剧本层：对话流、章节、分支
│   ├── main.rpy       # 入口
│   ├── ch01.rpy       # 第一章
│   ├── ch02.rpy
│   ├── ch03.rpy
│   └── epilogue.rpy   # 尾声双线（GDD-07，Round 3 重构）
├── systems/           # L2 系统层：GDD 六系统 + 尾声双线 + 周目
│   ├── notebook.rpy   # B 套 UI（唯一权威）
│   ├── puzzle.rpy     # 推理拼图
│   ├── choice_vote.rpy # 选择点表决 N1–N5′
│   ├── blank_time.rpy # 空白时间
│   ├── rewind.rpy     # 倒带（回档）
│   ├── ending_registry.rpy # 结局登记
│   ├── epilogue_dual.rpy  # 尾声双线融合（Round 3 方案 C）
│   └── week.rpy       # 周目系统（ADR-007，Phase 4 新增）
├── data/              # L3 数据层：静态定义 + 变量 + 授权
│   ├── clues.rpy      # 推理拼图线索
│   ├── characters.rpy # 角色定义（黑影已删）
│   ├── variables.rpy  # run state + persistent 初始化
│   ├── colorblind_symbols.rpy # 色盲符号映射（ADR-006，Phase 4 新增）
│   └── license/       # 授权文件（SIL OFL 等）
├── gui/               # L4 界面层：样式 + 字体 + 皮肤
│   ├── gui.rpy        # 样式定义
│   ├── fonts.rpy      # 字体加载（ADR-005，Phase 4 可整合到 gui.rpy）
│   └── about.rpy      # 关于页（含字体致谢）
├── fonts/             # L5 资产层：字体文件 + 授权
│   ├── SourceHanSansLite.ttf
│   ├── SourceHanSerif-Regular.otf   # ADR-005，Phase 4 落盘
│   ├── SourceHanSerif-Light.otf     # ADR-005，Phase 4 落盘
│   └── OFL.txt                             # SIL OFL 1.1 授权
├── images/            # L5 资产层：立绘 + 背景 + CG + UI 图形
├── music/
└── audio/
```

**依赖方向**：script → systems → data / gui → fonts / images（严格单向，禁止反向 import）。

---

## 三、三态状态分层

继承 ADR-004（run vs persistent）并追加 ADR-007 的周目层：

| 层级 | 载体 | 内容 | 回档 | 存档 |
|---|---|---|---|---|
| **run state** | `default` 变量 | `collected`、`clue_order`、`layer`、`trust_kazuki`、`evidence_score`、当前舞台（bg/立绘/bgm） | **回退** | 随存档写入 / 读出 |
| **meta state** | `persistent` | `max_layer_ever`、`unlocked_blanks`、`rewind_count`、`achieved_endings`、`n6_seen` | **不回退** | 全局持久，跨存档共享 |
| **week state** | `persistent` 子结构 | `week_ever_reached`、`locked_features`（ADR-007 新增） | **不回退** | 跨存档，历史最高 |

**关键约束**：
- run state 由 Ren'Py 自动 pickle 进存档，**不要手写序列化**
- persistent 由 Ren'Py 持久化到 `save/persistent`，**幂等初始化**（`if persistent.X is None: persistent.X = ...`）
- week state 是 persistent 的**子结构**，不重定义第三类

---

## 四、数据流（Mermaid）

```mermaid
sequenceDiagram
    participant Player as 玩家
    participant Script as script/*.rpy
    participant Systems as systems/*.rpy
    participant Data as data/*.rpy
    participant Notebook as systems/notebook.rpy
    participant Engine as Ren'Py Engine

    Player->>Script: 点击菜单 / 选择项
    Script->>Script: $add_clue("R01") / $set_layer(2)
    Script->>Systems: call update_flags()
    Systems->>Data: 修改 run state 变量
    Data-->>Systems: variables.rpy 更新完成
    Systems->>Notebook: 触发 screen refresh
    Notebook->>Notebook: 读取 visible_annotations(cid)
    Notebook-->>Player: UI 刷新显示
    Player->>Engine: 存档 / 读档
    Engine->>Engine: pickle run state + 保留 persistent
    Engine->>Data: 更新 persistent.week_ever_reached
    Data-->>Engine: 存档完成
```

**关键节点**：
- `add_clue` / `set_layer`：script 层唯一入口，禁止在 systems 层直接修改
- `visible_annotations(cid)`：读取时计算，不落盘（避免"盘上两份、逻辑一份"漂移）
- `notebook.rpy` refresh：由 systems 层主动触发，不由 script 层直接调用 UI

---

## 五、系统耦合矩阵

### 5.1 GDD 六系统 + 尾声双线 + notebook UI 依赖

| 系统 | 依赖 data | 依赖 gui | 触发 script | 被 notebook 读取 |
|---|---|---|---|---|
| 推理拼图 puzzle | clues.rpy | gui.rpy | ch01/02/03 | ✅ 显示已收集 |
| 选择点表决 vote | variables.rpy | gui.rpy | ch01/02/03 | ✅ 显示分支历史 |
| 空白时间 blank | variables.rpy | gui.rpy | ch02/03 | ✅ 显示解锁记录 |
| 倒带 rewind | variables.rpy（persistent） | gui.rpy | ch01/02/03 | ✅ 显示回档次数 |
| 结局登记 registry | variables.rpy（persistent） | gui.rpy | ending_screen | ✅ 显示已达成 |
| 尾声双线 epilogue | characters.rpy | gui.rpy | epilogue.rpy | ✅ 显示分支路径 |
| 周目系统 week（ADR-007） | variables.rpy（persistent） | gui.rpy | ch01_start | ✅ 显示周目数 |

### 5.2 耦合图（Mermaid）

```mermaid
graph TD
    Script[script/*.rpy] --> Puzzle[systems/puzzle.rpy]
    Script --> Vote[systems/choice_vote.rpy]
    Script --> Blank[systems/blank_time.rpy]
    Script --> Rewind[systems/rewind.rpy]
    Script --> Epilogue[systems/epilogue_dual.rpy]
    Script --> Week[systems/week.rpy<br/>ADR-007]

    Puzzle --> Data[data/clues.rpy]
    Vote --> Data
    Blank --> Data
    Rewind --> Data
    Epilogue --> Data
    Week --> Data

    Puzzle --> Notebook[systems/notebook.rpy<br/>B 套 UI 单一权威]
    Vote --> Notebook
    Blank --> Notebook
    Rewind --> Notebook
    Epilogue --> Notebook
    Week --> Notebook

    Notebook --> Gui[gui/*.rpy]
    Puzzle --> Gui
    Data --> Fonts[fonts/*.otf<br/>ADR-005]
    Gui --> Fonts
```

---

## 六、性能预算

| 维度 | 预算 | 验收方式 |
|---|---|---|
| **包体积** | **无硬门**（仅记录；ADR-008 §10） | `audit_asset_size.py` Phase 4 结束前跑 |
| **单卡集成显卡** | Intel UHD 620 类（无独显） | 目标机验收 |
| **静态画面帧率** | 60 fps | launch_test 无掉帧警告 |
| **动态过场帧率** | 30 fps（可接受） | 尾声双线融合过场 |
| **内存占用** | < 512MB | 单存档运行峰值 |
| **启动耗时** | < 5s（冷启动） | launch_test 20s 窗口 |
| **Serif 字体加载** | < 500ms（惰性） | 首次触发名牌时 |

### 6.1 包体积分配（基线表 · 实测 2026-09-12，详见 ADR-008）

> Phase 3 的旧分配表（bg/CG 40MB、音频 20MB）与真实资产规模严重不符，已由 **ADR-008** 重设为下表。

| 分类 | 实测 | 说明 |
|---|---|---|
| images/bg | 164MB | 451 张，全部被剧本引用（无死图） |
| images/spr | 100MB | 376 张伪立绘（无 alpha） |
| audio/bgm | 141MB | 15 首（含 1 首 FLAC 37MB） |
| audio/sfx | 0.2MB | — |
| fonts | 50MB | Source Han Serif 两字重（ADR-005） |
| 脚本 + 数据 | 4MB | — |
| **小计（YYZA/game）** | **459MB** | — |
| Ren'Py 引擎 | ~40MB | 固定 |
| **发布包合计** | **~499MB** | — |
| CG（待导入） | 预留 ~40MB | 当前 0 |
| UI 切图（待做） | 预留 ~30MB | 当前 0 |
| **门控** | ~~550MB~~ **已取消**（ADR-008 §10） | 仅记录体积 |

---

## 七、测试策略概要

| 工具 | 硬门阈值 | 触发时机 |
|---|---|---|
| `check_rpy.py` | FATAL = 0（WARN 1 允许 / INFO 2 允许） | 每次 PR |
| `launch_test.py` | 20s 无新 `errors.txt` | 每次 PR + Phase 4 每 commit |
| `audit_dupes.py` | 无重复 screen/style/function | 每次 PR |
| `renpy lint` | FATAL = 0 | Phase 3 结束 / Phase 4 每 commit |
| `audit_asset_size.py` | 总包仅记录、不判罚（ADR-008 §10） | Phase 4 结束前 |

**基线**：现有 `check_rpy.py` 输出 FATAL 0 / WARN 1 / INFO 2，Phase 3→4 门控要求**不恶化**。

---

## 八、与 v0.1 架构文档差异表（supersede 声明）

| 项 | v0.1（架构文档.md, 35KB） | v2.0（本文件） |
|---|---|---|
| 状态分层 | 二分（run / persistent） | **三分**（run / persistent / week 子结构，ADR-007） |
| 系统列表 | 六系统 + 尾声 | 六系统 + 尾声双线（Round 3 方案 C）+ **周目系统** |
| UI 权威 | 未明确 A/B 套关系 | 明确 B 套 `systems/notebook.rpy` 唯一权威 |
| 字体策略 | 未定义 | ADR-005 追认 §3.3 部分 Serif |
| 色盲支持 | 未定义 | ADR-006 图形符号叠加（4 类交互点） |
| 周目触发 | 未定义 | ADR-007 混合持久化 |
| 授权打包 | 未定义 | OFL.txt 强制打包 + about.rpy 致谢 |
| Serif 使用位置 | 未定义 | 本文件 §9 具体清单 |
| 性能预算 | 未量化 | 无硬门（ADR-008 §10 取消） |
| v3.2 §1 黑影规格 | 未标记 | `_废弃文档索引.md` 标记作废 |

---

## 九、Serif 具体使用位置清单（Phase 4 落地检查表）

> 追认 art-bible v3 §3.3，本清单是 Phase 4 实施 ADR-005 时的逐条检查表。

| # | 位置 | 具体元素 | 字体 | 字号基准 | 触发场景 |
|---|---|---|---|---|---|
| 1 | `gui.rpy` | 角色名牌 style（`who` 前缀 / 说话人名字） | Serif Regular | 20–22 px | 每次对话出现说话人 |
| 2 | `systems/notebook.rpy` | 追记浮层文字（`visible_annotations` 渲染的追记文本） | Serif Light | 22–26 px | 尾声追记、线索追记 |
| 3 | `ch01/02/03.rpy` | 章节页标题（若有转场画面） | Serif Light | 22–26 px | 章节起始 |
| 4 | `epilogue.rpy` | 尾声卷标题（Round 3 方案 C 双线叙事） | Serif Light | 22–26 px | 尾声开场 |
| 5 | `gui.rpy` | 关于页 / 制作人员名单标题 | Serif Regular | 20 px | 关于页 |
| 6 | 全局 | 字号缩放接口 `preferences.text_size_scale` | Sans + Serif 同步 | 50/100/150% | 设置面板切换 |

### 9.1 明确**不**使用 Serif 的场景
- 正文 / 对话气泡 / 选项文本（96% 场景，仍 Sans）
- 按钮标签 / UI 图标 / 色盲符号（视觉标记，需一致）
- 系统消息 / 错误提示（需清晰，Sans 更合适）

### 9.2 字号缩放约束（与 ADR-005 §3.6 / ADR-006 §7 一致）
- Serif 元素尺寸 = 基准 × `preferences.text_size_scale`
- 50% 档下 Serif 20px → 10px，仍需可读（Light 字重 <12px 过细 → 50% 档自动降级 Regular，见 ADR-005 §3.6）
- **色盲符号（●◆▲○□△）随字号缩放**（字符级叠加，50% 档 12px 仍可辨；口径与 ADR-006 §7 统一）
- **不缩放的对象**：UI 图标、按钮图形（非字符级视觉标记，需可辨识）

---

## 十、ADR 索引

| ADR | 主题 | 状态 | 相关文件 |
|---|---|---|---|
| ADR-001 | 引擎选型（Ren'Py 8.5.3） | Accepted | 架构文档 v0.1 已引用 |
| ADR-002 | 画面形态与渲染分层 | Accepted | 架构文档 v0.1 已引用 |
| ADR-003 | 三系统实现方案 | Accepted | 架构文档 v0.1 已引用 |
| ADR-004 | 存档结构与状态分层 | Accepted | 架构文档 v0.1 已引用 |
| **ADR-005** | **字体方案（技术追认 §3.3）** | **Accepted（本轮）** | 本文件 §9 |
| **ADR-006** | **色盲模式（图形符号叠加）** | **Accepted（本轮）** | `systems/notebook.rpy` + `gui.rpy` + `data/colorblind_symbols.rpy` |
| **ADR-007** | **存档与周目系统（混合持久化）** | **Accepted（本轮）** | `systems/week.rpy` + `data/variables.rpy` + `ch01_start` |
| **ADR-008** | **包体积门控重设（220MB → 550MB → 取消）** | **Accepted（§10 修订取消门控）** | main.md §6 / §6.1 + ADR-005 §3.4 + 全项目引用点 |

---

## 十一、Phase 3 → Phase 4 门控

进入 Phase 4 前必须满足（详见 `control_checklist.md`）：

- [ ] 3 条新 ADR（005/006/007）全部标 Accepted
- [ ] `renpy lint` FATAL = 0
- [ ] `launch_test.py` 20s 无新 errors.txt
- [ ] `audit_dupes.py` 无重复
- [ ] `check_rpy.py` 基线维持 FATAL 0 / WARN 1 / INFO 2
- [ ] `design/art-bible/_废弃文档索引.md` 已建
- [ ] 主人对 5 项开放问题表态（默认 or 反悔）

---

## 十二、不做的（铁律）

- ❌ 不修改 ADR-001~004 与架构文档 v0.1（本文件显式 supersede，不删除旧文件）
- ❌ 不写任何 .rpy 代码（字体接入 / 色盲符号 / 周目触发全部留 Phase 4）
- ❌ 不 git commit
- ❌ 不修改 A 套 `screens/`（已停用，UI 单一权威是 B 套）
- ❌ 不恢复 black_shadow character（Q1 已拍板，尾声双线已覆盖）
---

## 十三、答案卡数据契约（`YYZA/game/data/solution_cards.rpy` 字段表）

> 2026-10-27 补（判据 **35vk**）。动机：`drive` 曾被借去兼作「可见性门槛」，导致**丙型卡被裁定**（违宪）。
> 本表是字段语义的**唯一契约**；生成器／运行时／文档三处必须一致，改字段先改本表。

### 13.1 字段一览

| 字段 | 语义 | 谁写 | 越界后果 |
| --- | --- | --- | --- |
| `case` / `fam` | 域（`AP`/`P-P`/`U*`/`C1`）＋族（A–G＝伪解答族，X＝丙型） | 圣经源 | 卡库命名空间门禁 `verify_formal_spec` A-26 红 |
| `title` | 卡面标题 | 圣经源 | — |
| `nature` | 定性标签。**含「不可证伪」= 丙型卡**（判定口径，见 13.2） | 圣经源 | 丙型卡被误判红／漏判 |
| `summary` / `rebuttals` | 摘要／反证链 | 圣经源 | 空 summary ⇒ 门禁记 WARN「占位卡待补」 |
| `drive` | **驳回驱动**：玩家持有其中 Flag 时 `hs_submit` 判 `rejected` | 圣经源显式 `驱动=` | 🔴 **丙型卡必须为 `[]`** —— 否则玩家一持线索就被判「✗ 被彻底驳倒」＝裁定，违反宪法「丙型永不裁定」 |
| `gate` | **可见性门槛**：列表非空时，未持有任一 Flag ⇒ `hs_visible` 返回 False（卡不出现） | 生成器按 13.2 自动生成 | 用 `gate` 做裁定／或用 `drive` 做门槛 ⇒ 两个语义再次混淆 |
| `layer` | 层门控（0＝不限层） | 圣经源 | 层门控错乱（`check_hypothesis_cards`） |
| `status` | 实装状态（`已实装(日期…)` / `预设⏸` / `⛔不投放` …） | 圣经源 | 状态与投放不一致（`check_drive_dlc`） |

### 13.2 丙型卡的判定口径与铁律

- **判定口径**：`nature` 字段包含「不可证伪」⇒ 视为丙型卡。**⛔ 不要用整行文本匹配**——`rebuttals` 里出现「不可证伪」不等于丙型卡（实测有 `U1-C6` / `U1-C14` / `AP-A10` 三张卡在反证里提到该词）。
- **铁律**：丙型卡 `drive == []`（永不裁定）。可见性需要门槛时走 `gate`。
- **现行卡数**：2026-10-27 实测 **6 张**（`AP-X1..X6`），全库仅 `AP-X6` 带 `gate=["R16"]`（来历：2026-10-25 主人裁定 B，因「麦卡托知道自己是椎月之子」须挡到教会线第七章，见 `tools/gen_solution_cards_rpy.py` 的 C1/AP 覆盖段注释）。
- **门禁**：`tools/verify_formal_spec.py`（丙型卡 `drive=[]` 全库扫描 ＋ `nature`/`rebuttals` 语义在位）。

### 13.3 三处对齐（改任一处必须同步另两处）

| 处 | 位置 | 职责 |
| --- | --- | --- |
| 数据契约 | 本节（`docs/architecture/main.md` §十三） | 字段语义的**定义处** |
| 生成器 | `tools/gen_solution_cards_rpy.py` | 从 `脚本/真相圣经/*.md` 的【实装】行生成卡；丙型卡把显式 `驱动=` 转入 `gate` 并清空 `drive` |
| 运行时 | `YYZA/game/systems/hypothesis_system.rpy` | `hs_visible` 读 `gate` 决定可见性（不涉裁定）；`hs_drive_state` 对丙型卡直接返回 `"none"`（防御数据漂移） |

- ⛔ **卡库 `.rpy` 是生成物**（判据 35tg）：要改字段一律改 `脚本/真相圣经/*.md` 源或生成器，再重跑 `python tools/gen_solution_cards_rpy.py`。
- 回归链：`python tools/gen_solution_cards_rpy.py` → `python tools/verify_formal_spec.py` → `python tools/check_drive_dlc.py` → `renpy.exe "<项目>/YYZA" lint`。
