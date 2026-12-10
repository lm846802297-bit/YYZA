# 交接单：`check_drive_dlc.py` 的 E 项红灯属**字面匹配误报**，非生成器缺陷

> **给谁**：负责 `check_drive_dlc.py` / `gen_solution_cards_rpy.py` / 解答卡驱动域的那个会话。
> **谁写的**：2026-10-26 处理「野长濑立绘 + 音频探针」的会话（⛔ 未代改，按并行纪律只交接）。
> **一句话**：`check_drive_dlc` 报「E 生成器 C1 显式驱动覆盖分支缺失」是**假红**——
> 生成器写的 `if alias in ("C1", "AP") and _exp:` **语义上完全覆盖**检查器要求的
> `if alias == "C1" and _exp:`，只是检查器用**字面子串**匹配，认不出来。

---

## 一、现象（可复现）

```bash
python tools/check_drive_dlc.py
# rc=1
# ❌ E 生成器 C1 显式驱动覆盖分支缺失（drive_explicit 抽取 或 alias==C1 分支）
# ❌ 不通过 1 条 —— 阳性对照 ctrl_drive_dlc.py 应能逐条打红
```

**只有这 1 条**（实测 `grep -c "❌"` = 2，其中第 2 条是「不通过 1 条」的汇总行）。

## 二、取证（逐条可核对）

**① 检查器的判据** —— `tools/check_drive_dlc.py:127`：

```python
elif 'card["drive_explicit"]' not in gen_t or 'if alias == "C1" and _exp:' not in gen_t:
    fails.append("E 生成器 C1 显式驱动覆盖分支缺失（drive_explicit 抽取 或 alias==C1 分支）")
```

⇒ 使用 `in` 做**字面子串**比对。

**② 生成器的实际写法** —— `tools/gen_solution_cards_rpy.py:158`：

```python
if alias in ("C1", "AP") and _exp:
    card["drive"] = sorted(set(_exp))
```

**③ 语义等价性**：`alias in ("C1", "AP")` **包含** `alias == "C1"`。
∴ 生成器**有** C1 的显式覆盖分支，且**额外**放开 AP 域。

**④ 那个 AP 扩展是主人裁定的** —— 同文件 `:153-157` 有原始注释：

```
# 🆕 2026-10-25（主人裁定 B）：AP 域也允许【实装】`驱动=` 显式覆盖。
#   依据：AP 域 43 张卡实测「正则推断 == 源文档驱动=」**43/43 全一致**
#   ⇒ 启用显式覆盖是**零副作用**的（不会静默改掉任何既有卡）。
#   动机：AP-X6「麦卡托知道自己是椎月之子」须加门槛（C1 不剧透，
#   该事实 d7_church.rpy:1345 第 7 天才揭）。⛔ 只此一处，其余 X 卡不变。
```

⇒ **⛔ 不能为了让检查器变绿，把生成器改回 `alias == "C1"`** —— 那会**撤销 2026-10-25 主人裁定的 AP 扩展**，并让 AP-X6 的门槛失效（＝C1 剧透风险）。

**⑤ `card["drive_explicit"]` 抽取仍在** —— 检查器的**另一个**或条件已满足：

```bash
grep -c 'card\["drive_explicit"\]' tools/gen_solution_cards_rpy.py   # → 1
```

## 三、应当怎么修（建议，供该会话裁定）

**修检查器，⛔ 不改生成器。** 把 `:127` 的字面判据改成**语义等价的多形态匹配**：

```python
import re
_HAS_C1_OVERRIDE = re.search(
    r'alias\s*(?:==\s*["\']C1["\']|in\s*\([^)]*["\']C1["\'][^)]*\))'
    r'\s*and\s*_exp', gen_t)
elif 'card["drive_explicit"]' not in gen_t or not _HAS_C1_OVERRIDE:
```

要点：
1. 必须同时认 `== "C1"` 与 `in (..., "C1", ...)` 两种形态；
2. 断言 `and _exp`（否则「认了形态却没真用 `_exp`」会漏）；
3. 改完**必须重跑阳性对照** `python tools/ctrl_drive_dlc.py` —— 它自己是「应能逐条打红」的对照器，⛔ 别只跑主器看它变绿就算修好（判据 35u：阳性对照是唯一凭据）。

**⚠️ 阳性对照可能也要同步**：若 `ctrl_drive_dlc.py` 里有「注入 E 类缺陷」的样本用的是字面 `alias == "C1"`，改成多形态匹配后该样本可能**注入后仍被认作合规** ⇒ 阳性对照会失效。**必须**在对照里补一个「只写 `in (...)` 也算合规」的正向样本 ＋ 一个「两种形态都没有」的负向样本。

## 四、为什么本会话不代改

- 判据 35ms／多 agent 协作规范：**并行会话在途的文件不代改**。
- `tools/gen_solution_cards_rpy.py` 当前 `git status` 为 ` M`（该会话在改，mtime 2026-10-26 07:29）。
- 本会话本轮只动立绘／音频探针／硬特征检查器，与驱动域**零交集**。

## 五、复现命令（照单执行即可）

```bash
cd "C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
python tools/check_drive_dlc.py          # 现状 rc=1
grep -n 'if alias == "C1" and _exp:' tools/check_drive_dlc.py          # 判据 127 行
grep -n 'alias in ("C1", "AP") and _exp' tools/gen_solution_cards_rpy.py  # 实装 158 行
python tools/ctrl_drive_dlc.py           # 阳性对照（修完必须重跑）
```
