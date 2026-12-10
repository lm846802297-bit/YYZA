# -*- coding: utf-8 -*-
"""备份轮转「不可抛」门禁（判据 35rd）。

## 为什么存在

`wb_io._rotate_tag_backup()` 里的**裸** `os.remove(bak)` 与 `os.replace(bak, tgt)`
在并发/双跑时会抛：
  · `os.remove` → WorkBuddy 删除 shim 走回收站失败 → `OSError: SHFileOperationW 失败: 0x2`
  · `os.replace` → 句柄被占 → `WinError 32 另一个程序正在使用此文件`
两者都会**击穿整个生成器**，进而让 `check_gen_drift` 报假红（单跑绿、全量偶红）。
根因不是权限，而是「**清理/归档上一代备份**」这种**附带动作**被写成了会让主流程失败的形式。
⇒ 判据 35rd：备份轮转链上的 remove/unlink/replace ⛔ 一律不许抛。

## 判据（宁窄勿宽 · 判据 35jg 假阳性必须收窄而非豁免）

只抓一种形态：**操作对象是备份文件**的 `os.remove` / `os.unlink` / `os.replace`，
且**不在 try 块内**。「备份文件」＝第一个实参（replace 的源）的源码表达式命中备份词表：

    bak / bak_ / .bak / backup / bakpath / bak_path

⛔ **为什么不用更宽的口径**（本轮实测，务必别放宽）：
  · 「所有裸 os.remove/replace」⇒ 命中 **135 个文件**，绝大多数是
    `os.replace(tmp, target)` 的**原子写**——那本来就该在失败时抛（原子写的失败信号就是异常）。
    混进来＝主台账长期假红（判据 35pa：假红会遮蔽后面的真坑）。
  · 「函数名或函数体含 bak 关键字」⇒ 命中 **28 处**，全是被 `write_guarded()` 这类
    带备份的函数**顺带**包住的原子写，仍属误报。
  · 精确口径（只看**源实参**）⇒ 命中 **3 处，全部已 try 包裹**，真候选 0 ⇒ 信噪比可用。

## 射程与豁免

射程＝`tools/*.py` ＋ 项目根 `*.py`（⛔ 不含 `.trash/`／`_archive_*`／`venv`）。
豁免走 `ALLOW`（文件相对路径 → 理由），⛔ 不按文件名通配。

## 探针在途（判据 35wl·补2 · 2026-10-29）

`YYZA/game/**/*_probe.rpy` 与 `_pt_*.rpy` 被 `.gitignore:74` 的 `YYZA/game/**/*_probe.rpy`
忽略 ⇒ 它们**在射程里、却不在任何版本管理里**。实测代价：别会话做真机探针时写下的
`_pt_rounds_probe.rpy` python 块解析失败 ⇒ 本器 `problems` 分支直接判红，别人的 closeout
跟着红，红在门禁上看着像 "门禁坏了"。

⇒ 口径（与 35wl 在途降级同族，但更收紧，因为解析失败是真错）：
  · 探针文件 ＋ mtime ≤ `PROBE_INFLIGHT_MINUTES`(30) 分钟 ⇒ **⏳ 降级**（不判红，点名分钟数）；
  · 探针文件 ＋ 过窗仍存在 ⇒ **硬判红**，并提示「请删或移入 `tools/`」；
  · 探针文件 ＋ mtime 取不到／是未来时间 ⇒ **硬判红**（⛔ 无法证明在途 ⇒ 不许静默豁免）；
  · ⛔ 非探针文件永远走硬判红（降级只对探针的**解析失败**开放，真违规一律红）。
比较用**未取整秒**（35ws 教训：`round(hours,1)` 会把 31 分钟拉回 30 分钟档）。

## CLI

    python tools/check_bak_rotate_safe.py           # 扫全仓（rc=0 全绿／1 有违规）
    python tools/check_bak_rotate_safe.py --selftest  # 沙箱自证（阳性必红＋阴性零误伤＋探针在途双向）
"""
from __future__ import annotations

import ast
import fnmatch
import glob
import io
import os
import re
import sys
import tempfile
import time
# 🔴 2026-10-29 删掉 `from safe_rmtree import remove_safe`（判据 35tw 的模块）：
#    本器**运行期一个文件都不删**——`os.remove(bak)` 只出现在阳性样本的**文本**里
#    （`ast.parse` 用，从不执行），`selftest()` 的清理走 `os.unlink` ＋ try/except。
#    那个 import 因此是死引用，却让**对照沙箱**（只镜像门禁与样本，不镜像 `safe_rmtree.py`）
#    直接 `ModuleNotFoundError` ⇒ 基线就红。⇒ 死依赖一律删，别为「看起来合规」留着。

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 备份文件词表（判据 35rd）：只看**第一个实参**的源码文本
BAK_RE = re.compile(r"\bbak\b|bak_|\.bak|backup|bakpath|bak_path", re.I)
CALLS = ("remove", "unlink", "replace")

# 超集预筛（判据 35ss·补5 · 2026-10-25）：判据只认 `os.remove/unlink/replace(...)` 这一
#   **属性调用**形态 ⇒ 源码里必然出现 `os` `.` 名字 `(`（属性访问可跨空白/换行写成
#   `os\n.remove(`，故中间用 `\s*`）。⇒ 无此文本的文件**不可能**命中，可跳过 ast.parse。
#   实测（2026-10-25，射程 1164 个文件）：仅 **196** 个含该形态 ⇒ 省掉 968 次解析。
#   ⛔ 别换成 `"os" in src` 之类弱预筛（形同没筛）；⛔ 也别丢了 `\s*`（`os . remove(`
#   会漏 ⇒ 假阴性）。
_CALL_PRE = re.compile(r"\bos\s*\.\s*(?:remove|unlink|replace)\s*\(")

# 射程下限（判据 35ny：rc=0 ≠ 射程里还有东西）
MIN_FILES = 400

# 🔴 2026-10-24 射程扩展：`YYZA/game/**/*.py` ＋ `YYZA/game/**/*.rpy`
#    **为什么扩**：原来只扫 `tools/` ＋ 根，游戏侧一行都没覆盖。实测该口子**确实存在**：
#    `YYZA/game/_mr_probe.rpy:84`／`_search_probe.rpy:94` 各有一处 `os.remove(flag)`。
#    （命中的这两处删的是探针自己的 flag、不是备份轮转 ⇒ 本器不报，但它们证明
#      「游戏侧有文件系统操作代码」这件事是真的，射程缺一块。）
#    **`.rpy` 怎么扫（⛔ 不整文件 ast.parse —— Ren'Py 语法不是 Python）**：
#    只抽 `init python:` / `python:` / `python early:` 块体，按缩进切块、去公共缩进后交给
#    `scan_text()` 复用**同一套判据**（判据同源，⛔ 不另写一份）。
#    实测 376 个 .rpy ⇒ 抽出 311 个 python 块，**310 解析成功 / 1 失败**；
#    失败者是 `data/b_family_cards.rpy`：块内含 Ren'Py 风格注释行 `## 族级索引：…`
#    （Python 不认 `##`）⇒ 修法＝**把 `##` 行替换成空行**再解析（保行号对齐）。
#    ⛔ 不许「解析失败就跳过」——那会让一个语法错的文件整块免检（判据 35jm 恒绿）。
RpyRoot = "YYZA/game"

# 豁免：⛔ 只在有硬理由时加，且必须写清理由；⛔ 不按通配匹配
ALLOW = {
    # 例：'tools/_legacy_rotate.py': '一次性脚本，2026-10 已不再被任何入口调用',
}

# ─────────────────────── 探针在途（判据 35wl·补2）───────────────────────
# 探针命名约定（按 **basename** 匹配；⛔ 不按整条路径，避免被目录名骗）
PROBE_PATTERNS = ("*_probe.rpy", "_pt_*.rpy")
# 在途窗口（分钟）。与 check_write_guard 的 INFLIGHT_MINUTES 取同值，便于记忆
PROBE_INFLIGHT_MINUTES = 30.0
PROBE_HINT = "请删或移入 tools/"


def is_probe_rel(rel):
    """这个相对路径是不是「真机探针」？（判据 35wl·补2）

    只认 basename：`YYZA/game/_pt_rounds_probe.rpy` ✅；`.../_corridor_probe.rpy.bak_x` ❌
    （后缀不是 `.rpy` ⇒ 它是备份、不是活探针）。
    """
    base = str(rel).replace("\\", "/").rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(base, pat) for pat in PROBE_PATTERNS)


def probe_age_state(mtime, now=None, minutes=PROBE_INFLIGHT_MINUTES, label=""):
    """判「在途 / 过窗 / 时间不可信」→ `("inflight"|"stale"|"unknown", 分钟数或 None)`。

    🔴 比较用**未取整秒**（判据 35ws 的直接教训）：先 `round(分钟,1)` 再比较，
       31 分钟会被拉回 30.0 ⇒ 明明过窗却判在途。`label` 只用于打印，不参与判断。
    """
    if mtime is None:
        return "unknown", None
    t = float(now if now is not None else time.time())
    try:
        age_sec = t - float(mtime)
    except (TypeError, ValueError):
        return "unknown", None
    age_min = age_sec / 60.0
    if age_min < 0:          # 未来时间 ⇒ 时钟不可信 ⇒ ⛔ 不许当在途
        return "unknown", age_min
    if age_min <= minutes:
        return "inflight", age_min
    return "stale", age_min


def partition_problems(problems, mtimes, now=None, minutes=PROBE_INFLIGHT_MINUTES):
    """把解析失败项分两堆：`(inflight, hard)`。

    `problems` ＝ `[(rel, lineno, msg), ...]`；`mtimes` ＝ `{rel: mtime 或 None}`。
    每项输出 `(rel, lineno, msg, state, age_min)`。
    ⛔ 非探针文件一律进 `hard`（降级只对探针开放，判据 35wl·补2）。
    """
    inflight, hard = [], []
    for rel, lineno, msg in problems:
        if not is_probe_rel(rel):
            hard.append((rel, lineno, msg, "not-probe", None))
            continue
        state, age = probe_age_state(mtimes.get(rel), now=now, minutes=minutes)
        row = (rel, lineno, msg, state, age)
        (inflight if state == "inflight" else hard).append(row)
    return inflight, hard


def _iter_files():
    seen = set()
    pats = [os.path.join(ROOT, "tools", "*.py"), os.path.join(ROOT, "*.py")]
    for pat in pats:
        for p in sorted(glob.glob(pat)):
            rp = os.path.relpath(p, ROOT).replace("\\", "/")
            if rp in seen:
                continue
            seen.add(rp)
            yield rp, p


# Ren'Py 顶层语句头（用于判定 python 块的真实结尾）
# ⚠️ 刻意只收「一定出现在顶格的语句关键字」；⛔ 不含 `}`/`)`/`]`/赋值 —— 它们可以是块内续行。
_RPY_STMT = re.compile(
    r"^\s*(?:label|scene|show|hide|play|stop|queue|pause|jump|call|return|menu|if|elif|else|"
    r"while|for|python|init|define|default|image|transform|style|screen|layeredimage|"
    r"translate|testcase|window|voice|nvl|centered|extend)\b")


_RPY_CONT = re.compile(r"^\s*(?:[}\]\)]|[,:;]|[-+*/%&|^]=?|\\)")


def _is_rpy_continuation(line):
    """顶格但属于**上一行未闭合结构**的续行（`}`／`]`／`)`／运算符结尾）。

    Ren'Py 允许 `init python:` 块内出现顶格续行（实测 `data/b_family_cards.rpy`
    的 `B_FAMILIES = { ... }` 前三层缩进正常，最后那个 `}` 顶格）。
    ⛔ 与 `_is_rpy_stmt_head` 互斥：先判「是不是语句头」，不是才可能是续行。
    """
    return bool(_RPY_CONT.match(line))


def _is_rpy_stmt_head(line):
    """这一行是不是 Ren'Py 语句头（⇒ python 块在此结束）。"""
    s = line.strip()
    if not s:
        return False
    if s.startswith("#"):
        # 顶格注释：可能是块外注释，也可能是块内注释 ⇒ 保守当作块外（块内注释少见且不影响判据）
        return True
    return bool(_RPY_STMT.match(line))


def extract_python_blocks(src):
    """从 .rpy 抽 Python 块体 → [(起始行号, 代码文本)]。

    Ren'Py 的 Python 代码只在三种块里：
        `init python:`（可带 priority）／`python:`／`python early:`
    其余是 Ren'Py 语句（label/scene/show/if/...），⛔ 不是 Python，整文件 ast.parse 必炸。

    切块规则：块头行之后，收集**缩进更深**的连续行（空行算块内），去公共缩进。
    ⛔ 不做的一点：不认 `$ xxx` 单行语句 —— 它语法上就是一行 Python，但**备份轮转不会写成一行**，
       且 `$` 形式里无法出现 try/except（一行内写不了）⇒ 若有裸轮转反而该报；
       实测全仓 `$ os.remove(` / `$ os.replace(` **0 处**，故不处理（判据 35lb：加字符类前先量现仓命中）。

    `## ` 行（Ren'Py 风格注释）替换为空行再返回：Python 不认 `##`，但行号要保持对齐
    （否则报出来的行号指向错处）。实测 `data/b_family_cards.rpy` 正是因此解析失败。
    """
    lines = src.split("\n")
    out = []
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        s = raw.strip()
        is_head = (s == "python:" or s == "python early:"
                   or s.startswith("init python:"))
        if not is_head:
            i += 1
            continue
        base = len(raw) - len(raw.lstrip())
        j = i + 1
        body = []
        while j < n:
            ln = lines[j]
            # 块尾：**顶格**且**不是**续行/注释类字符 ⇒ 已出块。
            # ⚠️ 只认「顶格」这一种终端：实测 b_family_cards.rpy 全文只有 1 个
            #    `init python:`（L26），块体一路到文件尾（3710 行），中间**没有任何**
            #    Ren'Py 语句头；若按「缩进回落到 base」判，会在 L276 顶格 `}` 处截断。
            if ln and not ln.startswith((" ", "\t")):
                # 顶格：只有续行符号/注释才可能仍属块内（见无法闭合的 `}` 情形）
                if not ln.lstrip().startswith(("#", "}", "]", ")")):
                    break
            else:
                # 有缩进但不是「块体缩进 base+4」⇒ 同级 Ren'Py 语句（如 `$ xxx`）⇒ 出块。
                # 实测 `_corridor_probe.rpy`：`python:` 在 `if` 分支内缩进 4，
                # 其后 `$` 行同为 4 ⇒ 必须在此出块，否则 `$` 被吸进 python ⇒ invalid syntax（45 处）。
                ind = len(ln) - len(ln.lstrip())
                if ln.strip() and ind < base + 4:
                    break
            body.append(ln)
            j += 1
        if body:
            # 🔴 切缩进＝**块头缩进 + 4**，⛔ 不是「块内最小缩进」。
            #    实测 b_family_cards.rpy：块内有顶格 `}`（缩进 0）⇒ min 会算出 0，
            #    等于不切 ⇒ `B_FAMILIES = {` 保留 4 空格缩进 ⇒ `unexpected indent`。
            #    缩进不足 cut 的行（那些顶格 `}`）⇒ `lstrip()` 后保留，正好补上闭合。
            cut = base + 4
            code = "\n".join(
                (b[cut:] if (b.strip() and (len(b) - len(b.lstrip())) >= cut)
                 else (b.lstrip() if b.strip() else ""))
                for b in body)
            # `##` → 空行（保行号）
            code = "\n".join(
                ("" if ln.lstrip().startswith("##") else ln)
                for ln in code.split("\n"))
            out.append((i + 2, code))   # +2：块头是 i(0基)，块体首行是 i+2(1基)
        i = j
    return out


def scan_rpy(rel, src, problems):
    """扫一个 .rpy：抽 python 块 → 复用 scan_text 判据。

    返回 (violations, bak_calls)。解析失败的块**记进 problems**（⛔ 不静默跳过）。
    `problems` 里存 **三元组** `(rel, 起止行号, 原因)`（判据 35wl·补2：探针在途要按文件分类）。
    """
    out, allbak = [], 0
    for start_lineno, code in extract_python_blocks(src):
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            problems.append((rel, start_lineno, e.msg))
            continue
        # ⚡ 2026-10-25：树只建一次（原先这里 parse 一遍、scan_text 内部再 parse 一遍）
        res = scan_text(rel, code, tree)
        if res is None:
            continue
        bad, n_all = res
        allbak += n_all
        for lineno, meth, expr, fname in bad:
            out.append((start_lineno + lineno - 1, meth, expr, fname))
    return out, allbak


def _in_try(node, fn):
    """node 是否被 fn 内的某个 try 块包住（保守：只看同一函数体内）。"""
    for t in ast.walk(fn):
        if isinstance(t, ast.Try):
            for c in ast.walk(t):
                if c is node:
                    return True
    return False


def scan_text(rel, src, tree=None):
    """返回 (violations, bak_calls)。

    `tree` 可选：调用方已 parse 过就传进来，省一次解析（判据 35ss）。

    `bak_calls` ＝ 命中的**备份源调用总数**（含已 try 的）；
    `violations` ＝ 其中**没有** try 包裹的。
    🔴 两个数分开返回是必须的（判据 35ny 的自伤教训）：
       本轮首版只返回 violations，汇总行却把「违规数」当「扫到的备份调用数」打印 ⇒
       真实仓库显示「备份源调用 0 处」，看着像「射程里没东西」，其实射程内**有 3 处**、
       只是全合规 ⇒ **射程读数被自己的口径骗了**。⇒ 计数必须分型（同族 35mw）。
    """
    # 超集预筛（判据 35ss·补5）：无 `os.remove|unlink|replace(` 文本 ⇒ 不可能命中，连解析都省。
    if not _CALL_PRE.search(src):
        return [], 0
    if tree is None:
        try:
            tree = ast.parse(src)
        except SyntaxError:
            # ⚠️ .py 的语法错由 35bp 专门门禁管，这里不重复报（返回 None）
            return None
    out, allbak = [], 0
    for fn in [n for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        for n in ast.walk(fn):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            if not (isinstance(f, ast.Attribute) and f.attr in CALLS
                    and isinstance(f.value, ast.Name) and f.value.id == "os"):
                continue
            if not n.args:
                continue
            first = ast.get_source_segment(src, n.args[0]) or ""
            if not BAK_RE.search(first):
                continue
            allbak += 1
            if _in_try(n, fn):
                continue
            out.append((n.lineno, f.attr, first.strip()[:60], fn.name))
    return out, allbak


def check(root=None):
    """返回 (violations, files_scanned, bak_calls_total, problems, mtimes)。

    problems ＝ 解析失败等「射程自身有问题」的项 `(rel, lineno, msg)`
              （⛔ 不静默跳过，判据 35ny；探针在途分类见 35wl·补2）。
    mtimes   ＝ `{rel: mtime 或 None}`，供 `partition_problems()` 判在途窗口。
    """
    base = root or ROOT
    violations, files, total, problems = [], 0, 0, []
    mtimes = {}
    pats = [os.path.join(base, "tools", "*.py"), os.path.join(base, "*.py")]
    # 🔴 射程扩展（2026-10-24）：游戏侧 .py 与 .rpy（递归）
    game = os.path.join(base, RpyRoot.replace("/", os.sep))
    if os.path.isdir(game):
        pats.append(os.path.join(game, "**", "*.py"))
        pats.append(os.path.join(game, "**", "*.rpy"))
    for pat in pats:
        for p in sorted(glob.glob(pat, recursive=True)):
            rp = os.path.relpath(p, base).replace("\\", "/")
            if rp in ALLOW:
                continue
            try:
                src = io.open(p, "r", encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            try:
                mtimes[rp] = os.path.getmtime(p)
            except OSError:
                mtimes[rp] = None      # ⛔ 取不到时间 ≠ 可以静默豁免（partition 会判 unknown）
            files += 1
            if rp.endswith(".rpy"):
                bad, n_all = scan_rpy(rp, src, problems)
            else:
                res = scan_text(rp, src)
                if res is None:
                    continue
                bad, n_all = res
            total += n_all
            for lineno, meth, expr, fname in bad:
                violations.append((rp, lineno, meth, expr, fname))
    return violations, files, total, problems, mtimes


# ─────────────────────────── 自证（阳阴对照）───────────────────────────
POSITIVE = '''
import os
def _rotate_tag_backup(bak):
    if os.path.exists(bak):
        os.remove(bak)                 # ← 必须报（备份源裸删除）
    return bak

def _rotate2(bak, tgt):
    os.replace(bak, tgt)               # ← 必须报（备份源裸改名）
'''

NEGATIVE = '''
import os
def _rotate_tag_backup(bak):
    try:
        os.remove(bak)                 # ← 合规：已降级
    except OSError:
        pass
    return bak

def _rotate2(bak, tgt):
    try:
        os.replace(bak, tgt)
        return tgt
    except OSError:
        return bak

def write_atomic(path, text):
    tmp = path + ".tmp_wb"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)              # ← 合规：原子写，源不是备份（本来就该抛）
'''

SELFTEST_EXPECT = 2

# 🔴 2026-10-29 修：阳性样本原来写的是 `remove_safe(bak)` —— 而判据只认
#    `os.remove/unlink/replace(` 这一**属性调用**形态，`remove_safe()` 是普通函数调用
#    ⇒ 阳性命中常年只有 1 处（本器 `--selftest` 一直是 FAIL，只是没人跑它）。
#    阳性样本必须用**判据认的形态**；`remove_safe` 是合规写法（判据 35tw），不该当阳性。
#    教训：门禁自带的自证若没人跑，样本漂移了也看不出来 ⇒ 收尾必须跑一次 `--selftest`。


def selftest():
    """沙箱自证：阳性必须恰好报 2 处，阴性必须 0 处。⛔ 不碰真实仓库。"""
    d = tempfile.mkdtemp(prefix="bakrot_")
    os.makedirs(os.path.join(d, "tools"))
    io.open(os.path.join(d, "tools", "pos.py"), "w", encoding="utf-8").write(POSITIVE)
    io.open(os.path.join(d, "tools", "neg.py"), "w", encoding="utf-8").write(NEGATIVE)

    ok = True
    v, files, total, _probs, _mt = check(root=d)
    pos_hits = [x for x in v if x[0].endswith("pos.py")]
    neg_hits = [x for x in v if x[0].endswith("neg.py")]
    print("沙箱：文件 %d ｜ 违规 %d ｜ 阳性命中 %d ｜ 阴性误伤 %d"
          % (files, len(v), len(pos_hits), len(neg_hits)))
    for x in pos_hits:
        print("   ✅ 抓到 pos.py:%d os.%s(%s)" % (x[1], x[2], x[3]))
    if len(pos_hits) != SELFTEST_EXPECT:
        print("   ❌ 阳性应命中 %d 处，实得 %d" % (SELFTEST_EXPECT, len(pos_hits)))
        ok = False
    if neg_hits:
        print("   ❌ 阴性被误伤 %d 处（原子写/已 try 的都被报＝判据过宽）" % len(neg_hits))
        for x in neg_hits:
            print("      %s:%d os.%s(%s)" % (x[0], x[1], x[2], x[3]))
        ok = False
    # 清理（走原生 unlink，OS tmp 在 shim 白名单内）
    for p in (os.path.join(d, "tools", "pos.py"), os.path.join(d, "tools", "neg.py")):
        try:
            os.unlink(p)
        except OSError:
            pass
    try:
        os.rmdir(os.path.join(d, "tools"))
        os.rmdir(d)
    except OSError:
        pass

    ok = _selftest_probe() and ok
    print("SELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


BROKEN_RPY = "init python:\n    def broken(:\n        pass\n"


def _selftest_probe():
    """探针在途的双向自证（判据 35wl·补2）：在途 ⇒ ⏳ 不判红；过窗 ⇒ 必判红。

    ⛔ 不碰真仓库（临时目录里自建 `YYZA/game/` 与一个非探针对照）。
    """
    d = tempfile.mkdtemp(prefix="bakrot_probe_")
    ok = True
    try:
        os.makedirs(os.path.join(d, "tools"))
        os.makedirs(os.path.join(d, "YYZA", "game"))
        probe = os.path.join(d, "YYZA", "game", "_selftest_probe.rpy")
        plain = os.path.join(d, "YYZA", "game", "selftest_broken.rpy")
        # ⚠️ 必须带 `newline="\n"`：Windows 文本模式会把 `\n` 翻成 `\r\n`
        #    ⇒ 体积自证会差 3 字节（首跑就栽在这：46 ≠ 43），⛔ 别用默认 newline。
        io.open(probe, "w", encoding="utf-8", newline="\n").write(BROKEN_RPY)
        io.open(plain, "w", encoding="utf-8", newline="\n").write(BROKEN_RPY)
        # 🔴 写后自证（判据 35hz／35ia，形态必须让 check_write_guard 认得出：
        #    `getsize(...)` 紧跟比较运算符）。夹具写歪了 ⇒ 后面的分档断言全是假绿。
        _want = len(BROKEN_RPY.encode("utf-8"))
        for _p in (probe, plain):
            if os.path.getsize(_p) != _want:
                print("   ❌ 夹具写出失败（%s 体积 %d ≠ %d）⇒ 自证不成立"
                      % (_p, os.path.getsize(_p), _want))
                return False

        _v, files, _t, problems, mtimes = check(root=d)
        inflight, hard = partition_problems(problems, mtimes)
        got_i = [x for x in inflight if x[0].endswith("_selftest_probe.rpy")]
        got_h = [x for x in hard if x[0].endswith("_selftest_probe.rpy")]
        got_plain = [x for x in hard if x[0].endswith("selftest_broken.rpy")]
        print("探针沙箱：文件 %d ｜ 在途 %d ｜ 硬红 %d" % (files, len(inflight), len(hard)))
        if len(got_i) != 1 or got_h:
            print("   ❌ 刚写的探针应恰好判 1 项在途、0 项硬红（⛔ 在途降级坏了）")
            ok = False
        if len(got_plain) != 1:
            print("   ❌ 非探针的解析失败必须硬红（⛔ 降级漏到了非探针）")
            ok = False

        # 🔴 反向钉：把 mtime 拨到 45 分钟前 ⇒ 过窗必判红（⛔ 降级不是豁免）
        old = time.time() - 45 * 60.0
        os.utime(probe, (old, old))
        _v, _f, _t, problems2, mtimes2 = check(root=d)
        inflight2, hard2 = partition_problems(problems2, mtimes2)
        stale = [x for x in hard2
                 if x[0].endswith("_selftest_probe.rpy") and x[3] == "stale"]
        still_i = [x for x in inflight2 if x[0].endswith("_selftest_probe.rpy")]
        if len(stale) != 1 or still_i:
            print("   ❌ 45 分钟的探针必须转硬红并标 stale（⛔「在途」不许变豁免）")
            ok = False
        else:
            print("   ✅ 探针在途双向成立（0 分钟 ⏳／45 分钟 ❌ 标 stale）")
    finally:
        for root_dir, dirs, fs in os.walk(d, topdown=False):
            for fn in fs:
                try:
                    os.unlink(os.path.join(root_dir, fn))
                except OSError:
                    pass
            for dn in dirs:
                try:
                    os.rmdir(os.path.join(root_dir, dn))
                except OSError:
                    pass
        try:
            os.rmdir(d)
        except OSError:
            pass
    return ok


def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:   # 判据 35nq：探测不得触发写盘
        print(__doc__)
        return 0
    if "--selftest" in args:
        return selftest()

    violations, files, total, problems, mtimes = check()

    print("=" * 92)
    print("备份轮转不可抛门禁（判据 35rd）  射程 %d 个文件（.py ＋ .rpy）｜ 备份源调用 %d 处"
          % (files, total))
    print("=" * 92)

    # 解析失败分两堆（判据 35wl·补2）：探针在途 ⇒ ⏳ 降级；其余／过窗／时间不可信 ⇒ 硬判红
    inflight, hard = partition_problems(problems, mtimes)
    if inflight:
        print("⏳ 探针在途（⛔ 非豁免：过 %d 分钟仍存在即判红 ⇒ %s）："
              % (int(PROBE_INFLIGHT_MINUTES), PROBE_HINT))
        for rel, lineno, msg, _st, age in inflight[:8]:
            print("   · %s（%.0f 分钟前刚写）python 块（起 L%d）解析失败 ⇒ %s"
                  % (rel, age, lineno, msg))
        if len(inflight) > 8:
            print("   …另有 %d 项" % (len(inflight) - 8))

    # 射程自身的问题（解析失败等）⇒ 直接判红，⛔ 不给「跳过」留后门
    if hard:
        print("❌ 射程内的文件无法解析（⛔ 不代表它安全，只代表本器瞎了）：")
        for rel, lineno, msg, st, age in hard[:10]:
            if st == "stale":
                tail = "；探针已 %.0f 分钟未动 ⇒ %s" % (age, PROBE_HINT)
            elif st == "unknown":
                tail = "；mtime 不可信（取不到或是未来时间）⇒ %s" % PROBE_HINT
            else:
                tail = ""
            print("   · %s：python 块（起 L%d）解析失败 ⇒ %s%s" % (rel, lineno, msg, tail))
        if len(hard) > 10:
            print("   …另有 %d 项" % (len(hard) - 10))
        return 1

    # 射程自检（判据 35ny）
    if files < MIN_FILES:
        print("❌ 射程自检 FAIL：只扫到 %d 个文件（下限 %d）⇒ glob 可能坏了" % (files, MIN_FILES))
        return 1

    if violations:
        print("❌ 以下**备份轮转**调用未降级（占用时会击穿整个生成器）：")
        for rp, lineno, meth, expr, fname in violations:
            print("   %s:%d  os.%s(%s)   在 %s()" % (rp, lineno, meth, expr, fname))
        print()
        print("⇒ 修复：把该调用包进 try/except OSError 并降级为 best-effort")
        print("  （判据 35rd：归档/清理失败 ⛔ 不该让写盘失败；删不掉就留着，rename 失败就原地不动）")
        return 1

    print("✅ 零违规：%d 处备份源调用均已 try 包裹（或不在射程）" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
