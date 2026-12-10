# pressure_windows 读档风险 —— 核查与结论（2026-11-05）

> 🔗 **导航**：`docs/00_看板与总览/文档地图_20260918.md`
> 🔗 **上游**：`docs/02_系统设计/报告_恐怖游戏逆向拆解_精选五款_20261029.md` §4.5（原文标注「读档未测」）
> 🔗 **关联**：`docs/00_看板与总览/开发进度.md` §一千零四十九（逆向实装 #4 时限窗口）
> 结论：**✅ 风险不成立（引擎源码层证伪）** —— 现役实现无需改动

---

## 一、问题的提出

报告 §4.5 在验证「回滚」路径后，明确留了一条未测项：

> ⚠️ **仍有一处未测**：**读档**（非回滚）时 roster 从存档恢复，`next_event` 是渲染期算出的运行态量——
> 源码显示它在 `render()` 里被重设、且 `started` 若已为 True 则不重置（`render` 只在 `not started` 时赋 `next_event`）。
> ⇒ 若存档点恰在计时中，读档后可能出现"`next_event` 已是很小的旧值 ⇒ 立刻 timeout"。
> **本文未做读档实测**（需构造中途存档）。⛔ **首版纪律：计时窗口只放在"无存档点"的连续演出内**，
> 或进入前显式 `$ renpy.block_rollback()`＋禁用存档——**这条不要凭本节的推导省掉**。

这条「首版纪律」是否已落进现役代码，此前没人核过。本轮补这一项。

---

## 二、现役实现的事实核查

唯一生产调用点在 `script/d3_amine.rpy:1157-1175`（`label d3_micro_expression_test` 内）：

```renpy
$ _pw = "hisae_d3_question"
$ _pw_secs = pw_seconds(_pw)
call screen pressure_choice(_pw, _pw_secs)
```

| 检查项 | 实测结果 |
| --- | --- |
| 是否用 `renpy.block_rollback()` | ❌ 未用 |
| 是否禁用存档（`config.save = False`） | ❌ 未用 |
| 是否落在「无存档点的连续演出」内 | ⚠️ 段落内无 `scene` 切换，但**玩家随时可点 quick_menu「存档」** |

**关键实测**：`quick_menu` 是 `config.overlay_screens` 常驻（`screens.rpy:869`），
且 **`zorder 100`** 高于 `pressure_choice` 的 **`zorder 60`**（`pressure_windows.rpy:76`），
其中含「存档」按钮（`screens.rpy:849 ShowMenu('save')`）⇒ **玩家在计时窗口内确实可以存档**。

⇒ 报告标注的读档风险**路径可达**，不是理论假设。这一点必须先承认，不能因为「大概不会出问题」就跳过。

---

## 三、源码级证伪（15 项断言全 PASS）

我没有停在「报告说要防」这一步，而是直接读引擎源码，把风险推导链的**每一个环节**都验了一遍。

### 3.1 关键源码链

| 环节 | 源码位置 | 事实 |
| --- | --- | --- |
| ① 存档只存 store 变量 | `renpy/rollback.py:664-684 get_roots()` | 遍历 `store_dicts` 的 `ever_been_changed`，**不涉及 screen/displayable** |
| ② `save()` 走 `log.freeze()` | `renpy/loadsave.py:177` | `roots = renpy.game.log.freeze(None)` |
| ③ freeze 用 get_roots 定存档面 | `renpy/rollback.py:1066` | `roots = self.get_roots()` |
| ④ timer 的 SL 声明开启 replaces | `renpy/sl2/sldisplayables.py:170` | `DisplayableParser("timer", Timer, "default", 0, replaces=True)` |
| ⑤ **仅当 replaces 且 updating 才传** | `renpy/sl2/slast.py:1063` | `if self.replaces and ctx.updating:` |
| ⑥ updating 由 phase 决定 | `renpy/sl2/slast.py:2681` | `context.updating = current_screen.phase == UPDATE` |
| ⑦ **UPDATE 语义＝第二次及以后显示** | `renpy/display/screen.py:310` | `UPDATE = 2  # Showing the screen for the second and later times.` |
| ⑧ 存在独立的 SHOW 阶段 | `renpy/display/screen.py` | `SHOW` 常量独立于 `UPDATE` |
| ⑨ TimerState 初值 | `renpy/display/behavior.py:2698-2703` | `started = False` / `next_event = None` |
| ⑩ render 只在未 started 时重设 | `renpy/display/behavior.py:2752-2755` | `if not self.state.started: ... self.state.next_event = st + self.delay` |
| ⑪ 只有传 replaces 才继承 state | `renpy/display/behavior.py:2746-2747` | `if isinstance(replaces, Timer): self.state = replaces.state` |
| ⑫ 到期判定 | `renpy/display/behavior.py:2772-2774` | `if st < state.next_event: ... return`（未到期） |

### 3.2 推导

1. **Timer 不进存档面**：`Timer` 是 displayable，由 screen 持有，**不在 store 变量里** ⇒ `get_roots()` 取不到它 ⇒ 存档文件里没有 `TimerState`（环节 ①②③）。
2. **读档后 screen 是重新 `show`**，`phase = SHOW` 而非 `UPDATE`（环节 ⑦⑧）⇒ `ctx.updating = False`（环节 ⑥）⇒ **不传 `replaces`**（环节 ⑤）⇒ `Timer.__init__` 走 `else` 分支创建**全新 `TimerState`**（环节 ⑪）。
3. 全新 `state.started = False`、`next_event = None`（环节 ⑨）⇒ 首次 `render()` 执行 `next_event = st + delay`（环节 ⑩）。
4. 到期判定要求 `st >= next_event`（环节 ⑫）；此时 `st ≈ 0`、`next_event = delay > 0` ⇒ **`st < next_event` 成立 ⇒ 从头开始计时，不会立刻 timeout**。

⇒ **报告担心的「`next_event` 已是很小的旧值 ⇒ 立刻 timeout」不会发生**，因为 `next_event` 根本进不了存档。

### 3.3 复现命令

```bash
PYTHONIOENCODING=utf-8 python tools/_pw_load_static_verify.py
# 输出：15 项断言，全部 PASS，末尾打印「读档风险不成立」结论
```

> ⚠️ 该脚本落在 `tools/_pw_load_static_verify.py`（`.gitignore` 的 `tools/_*.py` 规则 ⇒ **本地态，不进库**）。
> 本文件正文已完整抄录全部断言依据（上表 12 条源码位置 ＋ 15 项断言结论），
> 跨会话/跨机复现时按上表逐条 `grep` 引擎源码即可重建，不依赖该脚本存在。

---

## 四、为什么「回滚」与「读档」结论一致但不共因果

报告 §4.5 已验证**回滚**安全（`AlwaysRollback` 让计时状态参与回滚、`st` 基准重算）。
本轮验证的是**读档**，机制完全不同：

| | 回滚 | 读档 |
| --- | --- | --- |
| 状态来源 | 内存里的 rollback log | 磁盘存档文件 |
| `TimerState` 是否参与 | ✅ 参与（`AlwaysRollback`） | ❌ 不参与（不在 store roots） |
| 是否传 `replaces` | ✅ 传（同一 screen 刷新，`updating=True`） | ❌ 不传（重新 show，`updating=False`） |
| 结果 | 沿用旧 state，但 `st` 归零 ⇒ 重新等 | 全新 state，`next_event` 重算 |

⇒ 两条路径**都安全，但靠的是不同机制**。这正是当初不能拿「回滚已验」推断「读档也安全」的原因——本轮把它补上了。

---

## 五、结论与处置

**结论：现役实现无需改动。**

报告 §4.5 的「首版纪律」（`block_rollback()` ＋ 禁用存档）在其写作时是**合理的保守冗余**——
当时读档未测，按最坏情况防御是对的。现在读档已在源码层证伪风险，
这条纪律**不再是必须**，但保留它也**没有坏处**（只是多两道保险）。

### 5.1 我试过的改动（已回退）

我曾按报告纪律给 `d3_amine.rpy` 加过 10 行（`config.save=False` ＋ `block_rollback()` ＋ 恢复行）。
回退理由：

1. **`config.save` 的恢复行存在被跳过的风险**——`call screen` 期间玩家按右键进游戏菜单
   （`_game_menu` 走 `renpy.call_in_new_context`，`00action_menu.rpy:120`），若在菜单里选择「返回主菜单」或读档，
   那句 `$ config.save = _pw_old_save` 就不会执行 ⇒ **存档能力被永久禁用**，属比原风险更严重的缺陷。
2. **风险本身已被证伪**，加这层防御收益为零，却引入新的状态泄漏面。
3. 项目纪律「最小改动」＋「不为已证伪的风险加代码」。

⇒ 已完整回退，`d3_amine.rpy` 现为 **1973 行、纯 LF、U+FFFD=0、`pressure_choice` 单处调用**，与改动前逐字节一致（备份 `.bak_pw_saveguard_20261105` 可比对）。

### 5.2 若日后仍想加防御（可选，非必须）

如果未来出于「双保险」心理仍要加，**⛔ 不要用 `config.save` 临时开关**（理由见 5.1 第 1 条）。可用：

```renpy
# screen 侧自包含：不依赖跨语句状态
screen pressure_choice(key, seconds, auto=None):
    modal True
    # 屏蔽窗口期的存档入口（不影响剧本层全局状态）
    key "game_menu" action NullAction()
```

这样即使玩家按右键也进不了游戏菜单，且无需恢复任何全局变量。

---

## 六、本轮未做的事（如实登记）

| 项 | 原因 |
| --- | --- |
| 真机探针实测读档 | 同机 3 个并行会话的 `renpy.exe` 争锁，`start_callbacks` 探针跑满 300s 超时、结果文件未生成；`--warp` 亦超时（印证判据 35zab）。改用引擎源码静态实证（15 项断言）。 |
| 构造真实「计时中存档 → 读档」场景 | 需真机可用，同上。源码证伪已足够定论（风险机制不存在，无需场景复现）。 |
| 改动任何游戏代码 | 结论是「无需改动」，故零改动。 |

**证据强度说明**：本轮结论来自**引擎源码路径分析**，不是真机行为观测。
对「某对象是否进入存档面」这类**结构性**问题，源码是决定性证据（`get_roots()` 的取数范围就是定义）；
若日后环境允许，补一次真机读档实测可进一步加固，但不影响本结论成立。

---

## 七、方法论沉淀

> **「未测」项的正确处置顺序：**
> ① 先查该风险路径**是否可达**（本轮：`quick_menu` zorder 100 > 屏 60，玩家确实能存档）；
> ② 再查风险**机制是否存在**（本轮：`get_roots()` 取数范围决定 Timer 不进存档）；
> ③ 机制不存在 ⇒ 判「无需防御」，⛔ 不要因报告写了「必须防」就照加；
> ④ 机制存在 ⇒ 才谈防御手段，且防御本身不得引入更严重的缺陷。

⛔ 反面教训（本轮差点犯）：报告写「首版纪律：进入前禁用存档」，照着加 `config.save = False` 看似稳妥，
实际引入「恢复行可能被跳过 ⇒ 存档永久禁用」的新缺陷——**用更坏的 bug 去防一个不存在的 bug**。
