# 测试框架设计 · Phase 4 预制作（工程侧）

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`（按类别查全部）
> 🔗 **关联**：`sprint1_复盘汇编_20260912.md` ｜ `文档地图_20260918.md` ｜ `ADR-008_包体积门控重设.md`


- **版本**：v1.0（2026-09-12）
- **负责人**：engineering-lead（程基岩）
- **性质**：**设计文档，不落实现代码**。Phase 5 制作时按本设计补测试实现。
- **关联**：`docs/architecture/main.md` §七 测试策略、`docs/architecture/control_checklist.md` §三 CI 检查项

---

## 一、三层测试架构

```
┌─────────────────────────────────────────────────────────────┐
│  L3 行为层（Ren'Py 自动化测试）   成本高 · 覆盖业务逻辑     │
│    单元：check_week2/3_unlocked / record_ending_reached      │
│    集成：roundtrip 存档 / 色盲开关切换 / 字号缩放            │
├─────────────────────────────────────────────────────────────┤
│  L2 真机层（launch_test.py）      成本中 · 覆盖启动/崩溃     │
│    20s 启动 + errors.txt/traceback.txt 增量检查              │
├─────────────────────────────────────────────────────────────┤
│  L1 静态层（check_rpy / lint / dupes） 成本低 · 覆盖语法/规范 │
│    FATAL=0 基线 / renpy lint / audit_dupes / 包体积          │
└─────────────────────────────────────────────────────────────┘
```

- **门控原则**：L1 每 commit 必过；L2 每 commit 必过（Phase 4 期间）；L3 按 Story 验收触发（行为变更必测）
- **基线**（Phase 3 实测）：`check_rpy.py` FATAL 0 / WARN 2（C-05 工具误报）/ INFO 1；Phase 4 要求**不恶化**

---

## 二、L1 静态层

### 2.1 工具清单

| 工具 | 现状 | 复用方式 | 硬门阈值 |
|---|---|---|---|
| `tools/check_rpy.py` | 已有 | 直接复用 | FATAL=0（WARN 2 误报允许 / INFO 1 允许） |
| `renpy lint` | SDK 内建 | 直接复用 | FATAL=0 |
| `tools/audit_dupes.py` | 已有 | 直接复用 | 无重复 screen/style/function |
| `tools/audit_asset_size.py` | **不存在** | **需新增**（见 §五） | 总包仅记录、无硬门（ADR-008 §10） |

### 2.2 需新增的静态检查（针对三大 Epic）

1. **EP-01 字体引用一致性**：grep 断言 `gui.nameplate_font`/`tracing_font`/`chapter_font` 指向的 otf 文件存在；
   断言 `gui.text_font` 未被改动（正文仍 Sans）
2. **EP-02 符号硬编码检查**：禁止在 `systems/notebook.rpy` / `screens.rpy` 出现裸 `"●"`/`"◆"` 等硬编码字符
   （必须经 `COLORBLIND_SYMBOLS` dict），防止映射漂移
3. **EP-03 键名冻结检查**：grep 断言 persistent 键名写为 `week_ever_reached`/`locked_features`，不允许变体拼写
4. **OFL 合规检查**：`game/fonts/OFL.txt` 存在 + `options.rpy` 致谢段含「SIL OFL 1.1」

---

## 三、L2 真机层

### 3.1 复用 `tools/launch_test.py`
- 现状：起 Ren'Py 20s，检查 `errors.txt`/`traceback.txt` mtime 增量，无新写入 = 通过
- **EP-01 附加用例**：首次名牌触发时 Serif 加载耗时 < 500ms（在启动日志/遥测中打点，人工核对）
- **EP-02 附加用例**：启动即达任意 menu 选择点（脚本化点击），验证色盲开关切换不崩溃
- **EP-03 附加用例**：启动后走 `label ch01_start` 3 行触发点，验证 persistent 初始化不抛错

### 3.2 真机截图基线
- 每个 Epic 收口前，对 4 类交互点（选择按钮 / 证据分类 / 结局标记 / F.7）各存一张 `colorblind=True/False` 对比图
- 基线图存放：`tools/_scene_thumbs/`（已有目录，复用）；新图命名 `ep02_<交互点>_<on|off>.png`

---

## 四、L3 行为层（Ren'Py 自动化测试方案）

### 4.1 方案选型（设计，不实现）
- **首选**：Ren'Py 官方 `renpy.test` 单测框架（`renpy.exe YYZA test` 或 pytest 模式），断言 store 变量与 persistent 值
- **备选**：自写 `tools/behavior_test.py`：调 `renpy.exe` 带 `--test` 参数跑一个测试 label（如 `label test_roundtrip`），
  测试 label 内用 Ren'Py 语法操作存档/persistent 并 `assert`；失败即非零退出
- **原则**：行为测试必须**可断言值**（week_ever_reached / locked_features / preferences.colorblind），不做像素级断言（像素走 L2 截图）

### 4.2 行为测试用例清单（按 Epic）

#### EP-01 · 字体（行为层）
| ID | 用例 | 断言 |
|---|---|---|
| T-EP01-01 | 启动后 `gui.nameplate_font` 指向存在的 otf | 文件存在断言 |
| T-EP01-02 | `preferences.text_size_scale` 三档切换 | 0.5/1.0/1.5 生效、符号不缩放 |
| T-EP01-03 | 字号 50% 档下名牌渲染不抛错 | 无 traceback |

#### EP-02 · 色盲（行为层）
| ID | 用例 | 断言 |
|---|---|---|
| T-EP02-01 | `preferences.colorblind=False` 时 4 交互点符号为空串 | 渲染文本不含 ●◆▲○□△ |
| T-EP02-02 | `preferences.colorblind=True` 时选择按钮前缀顺序 ●◆▲ | 首 3 项 caption 前缀匹配 |
| T-EP02-03 | 开关持久化 | 重启后值保留 |
| T-EP02-04 | 50% 缩放 + True 不抛错 | 无 traceback、无布局报错 |

#### EP-03 · 周目（行为层，核心 roundtrip）
| ID | 用例 | 断言 |
|---|---|---|
| T-EP03-01 | RT-1：新存档一周目通关 | week_ever_reached==1；achieved_endings 追加 |
| T-EP03-02 | RT-2：二周目达成 | week_ever_reached==2；locked_features["week_2_dual_memory"]==True |
| T-EP03-03 | RT-3：新开 B 存档 | week_count==1（当前周目重置）；week_ever_reached==2（历史保留） |
| T-EP03-04 | RT-4：B 存档 dual 支线可见 | _is_w2_or_more==True |
| T-EP03-05 | RT-6：三周目达成 | week_ever_reached==3；locked_features["week_3_true_ending"]==True |
| T-EP03-06 | RT-7：三周目后新存档直跳 final | ch3_dual_memory → ch3_final_scene 路径 |
| T-EP03-07 | 结局幂等 | achieved_endings 无重复 |

---

## 五、tools/ 复用与新增矩阵

| 工具 | 状态 | 三大 Epic 用途 |
|---|---|---|
| `check_rpy.py` | 复用 | 全 Epic 回归基线 |
| `launch_test.py` | 复用 | 全 Epic 每 commit 启动验证 |
| `audit_dupes.py` | 复用 | 全 Epic 防重复 screen/style/function |
| `progress_report.py` | 复用 | Phase 4 进度报告 |
| **`audit_asset_size.py`** | **新增** | EP-01 S-10 包体积校验（分类体积 + 剩余余量输出，main.md §6.1） |
| **`behavior_test.py`** | **新增** | EP-03 roundtrip（T-EP03-01~07）主载体；EP-01/02 行为用例可选复用 |
| **`migrate_persistent.py`** | **新增（模板）** | EP-03 S-06 键名迁移模板 |

> 新增工具只做「脚本 + 输出格式」，不内置游戏逻辑；游戏逻辑断言放在 Ren'Py 测试 label 内（避免 python 层与 game 层重复实现）。

---

## 六、Phase 5 每个 commit 的 CI 门序列

```
[1] renpy lint          FATAL=0                        （失败即阻断）
[2] check_rpy.py        FATAL=0 且基线不恶化            （失败即阻断）
[3] audit_dupes.py      无重复                          （失败即阻断）
[4] launch_test.py      20s 无新 errors.txt             （失败即阻断）
[5] behavior_test.py    T-EP0x-xx（该 commit 涉 Epic）  （行为变更时必跑）
[6] （收口）audit_asset_size.py  总包仅记录（无硬门）           （EP-01 S-10 / 里程碑）
```

- 每 commit 必跑 1–4；5 按变更范围触发；6 在 Epic 收口与 Phase 4 结束前跑
- commit 信息建议前缀 `[EP01/EP02/EP03]` 便于 CI 路由触发对应行为用例

---

## 七、测试证据路径约定

- 每个 Story 完成时，验收记录写入 `production/verification/<Epic>-<Story>.md`（Phase 5 落盘）
- 证据三件套：静态输出（check_rpy/lint 日志）+ 真机输出（launch_test 日志 + 截图）+ 行为断言（behavior_test 报告）
- 基线文件：`tools/_check_rpy_r5.log` / `_launch_test_r5.log` / `_lint_r5.log` 为 Phase 3 基线，不可删

---

## 八、风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| Ren'Py 自动化测试框架不熟悉 | L3 进度延误 | 首选官方 renpy.test；备选自写 --test 通道，均只做值断言 |
| 新增工具重复实现游戏逻辑 | 双份逻辑漂移 | 工具只调 Ren'Py，不断言游戏逻辑；逻辑断言在游戏测试 label 内 |
| 截图基线随美术变更失效 | L2 对比失真 | 基线图与 Phase 4 美术冻结版对齐，重冻结走评审 |
