#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_argv_help_guard.py —— 「写盘开关必须给 `--help` 只读出口」门禁（判据 35nq 机制化）

🔴 为什么需要它（2026-10-19 实测）：
  本仓有十几个「生成器／追加器」用**裸 argv 语义**：
      check = "--check" in argv        # 非 --check ⇒ 写盘
  没有 argparse、没有 `--help` 分支 ⇒ **`--help` 是被静默忽略的写入指令**。
  2026-10-17 与 2026-10-19 **同一坑踩了两次**（都是本 AI）：`python tools/gen_metrics_snapshot.py --help`
  没打印帮助，当场重建并改写了 `AGENTS.md` 的体量快照块 ⇒ 每轮都进系统提示前缀的文件被改 ⇒ 前缀缓存整段断裂。
  判据 35nq 已写明「查用法⛔ 别试探，只跑 `--check`」，但**判据挡不住手滑**——
  ⇒ 本条把「写盘开关必须有只读出口」变成**每次回归可见的红灯**，⛔ 不再靠记性。

判定（射程＝`<root>/tools/*.py`，⛔ 不含 `_archive_*` 归档子目录／`tests/`）：
  ① **只读开关族**（默认写盘、给只读开关才不写 —— 本器射程）：
     `In` 比较且左操作数是常量之一 ∈ `READ_SWITCHES`
     ＝ `{"--check", "--dry", "--dry-run", "--verify"}`。
     🔴 v3 扩射程（2026-10-19 · 主人 m02141）：v2 只认 `"--check"`，同族的
     `--dry`/`--dry-run`/`--verify`（同样「非它即写」）全在射程外 ⇒ 洞。
     没有只读开关 ⇒ 见 ①b。
  ①b **默认只读族**（显式写开关才写）：命中 `SAFE_WRITE_SWITCHES`
     ＝ `{"--write", "--apply", "--exec", "--fix"}` 而无只读开关 ⇒ 判 `➖ 默认只读族`
     （`--help` 被忽略也不写盘 ⇒ 无害）。⚠️ 这是**形式判定**：本器不证明写动作真被该开关包住。
     ⛔ `--force` **不算**写开关（本仓它控制「已存在是否覆盖」，不门控写盘；`synth_audio.py:405`
     `force = "--force" in os.sys.argv` 默认仍会写盘）⇒ 含 `--force` 的脚本仍属「无门控」射程外。
  ② **写盘动作**：`wb_io.write_checked(...)` / `write_checked(...)` / `os.replace(...)` /
     `open(..., "w…")` / `open(..., "a…")`（含 `io.open`、含 `wave.open(..., "wb")`）。
  ③ **只读出口**：存在 `If` 且其 test 含 `"--help" in …` 或 `"-h" in …`。
  ④ 🔴 **排序必须是「作用域内」的**（v2 修正，见下）：
       取「出口所在函数」（出口在模块级则取模块级）为 F：
         · F 自有写盘：任一写盘行号 < 出口行号 ⇒ ❌「出口晚于写盘」
         · F 无自有写盘 ⇒ 看 F 内对「会写盘的函数」的调用：任一调用行号 < 出口行号 ⇒ ❌
         · F 既无写盘也无对写盘函数的调用 ⇒ ✅（写盘在其他分支／死代码，构成下界）
       完全没有 ③ ⇒ ❌「无 `--help`/`-h` 出口」（`--help` 直接落到写盘）
       有 ① 但全文件无 ② ⇒ ➖「纯只读器」豁免（`--help` 被忽略也无害）

  🔴 v1 的假阳教训（2026-10-19 首跑报 9 个违规、8 个是假阳）：v1 用 `ast.walk` 全文件扫，
  把 `def _write(...)` 这类**辅助函数定义处的写盘行号**（往往在文件前部）与 `main()` 里的出口行号
  直接比大小 ⇒ 只要写盘逻辑被抽成函数就必然误报。⇒ v2 改为「作用域 + 一层调用图」比较。

🔴 ⑤ **射程自检**（v4，2026-10-19 · 主人 m02625 授权）：
  本器 rc=0 只说明「射程内 0 违规」，⛔ **不说明「射程里还有东西」**。若某次重构把
  40 个门控脚本改成 3 个（改名／挪目录／换开关名），本器**仍然是 rc=0 全绿** ——
  这正是判据 35jm「恒绿不可信」的经典形态。⇒ 三道闸（只在**真实仓库**侧生效）：
    · 射程文件数 ≥ `MIN_FILES`（防目录／glob 坏掉 ⇒ 扫到 0 个）
    · 带写盘开关脚本数 ≥ `MIN_SWITCHED`（防「整类消失」）
    · `ANCHOR_SCRIPTS` 锚点名单逐个在位（防「具体某个生成器丢了」）
  ⚠️ 锚点名单⛔ 不用「总数阈值」代替：实测 40 个带开关脚本里 **19 个是未跟踪的一次性
  `_*.py`**（被 `.gitignore:195` 忽略、随用随删）⇒ 任何纯总数阈值都会被临时件增删吹红。
  两道闸**必须同时存在**：锚点抓「具体丢了谁」，总数抓「整类没了」。
  ⚠️ 射程自检本身也有阳性对照：`ctrl_argv_help_guard.py` 的白盒 `check_self_check_logic()`
  喂退化数据（文件数 3／带开关 0／锚点丢 1／沙箱模式）断言它必须红（判据 35fw）。

⚠️ 已知盲区（如实披露 · 判据 35jm 同族）：
  · 只认**白名单里的常量开关名**字面量；`"--" + "check"`／开关名存进变量再比较
    （`SW = "--check"` ⇒ `in SW`）／argparse 定义 ⇒ 扫不到。
    📎 普查取证（2026-10-19）：`tools/` 下**当前 0 个**「常量别名开关」实例
    （56 处 `X = "-…"` 命中全是落盘脚本文案常量）⇒ 此盲区是**防未来**，非当下缺口。
  · 写盘动作只认上列调用形态；`Path.write_text()`／`shutil.copyfile`／`shutil.copy2`
    ⇒ **扫不到**（`shutil.copyfile` 在 `gen_memory_index.py:192` 确有，但同函数另有 `os.replace` 兜住）。
  · 调用图只解析**同文件内按函数名**的调用，且只认一层传递闭包；`getattr` 动态调用抓不到。
  · 不做控制流分析 ⇒ 「出口放在永不成立的分支里」这类形式合规、语义失效的写法抓不到。
  ⇒ 本器是**下界**，不是完备证明；判据 35nq 仍须人读源码。

阳性对照（判据 35fw：检查器必须证明自己能红）：
  `tools/ctrl_argv_help_guard.py` 造沙箱注入 **10 例**，要求本器 rc=1 且**逐例正确点名或放过**：
  ❌ 无出口（`--check` 族）／❌ 出口在写盘后／❌ 写盘抽成函数但出口在调用之前／
  ❌ `--dry` 族无出口（v3 扩射程回归样本）／
  ✅ 出口在写盘前／✅ 写盘函数定义在前、出口在调用前（v1 假阳回归样本）／✅ 模块级出口／
  ➖ 纯只读器（`--check` 但从不写盘）／➖ `--apply` 默认只读族（显式写开关，⛔ 不许误伤）／
  ⛔ 射程外（完全无开关，本器不得提及）。

用法：
  python tools/check_argv_help_guard.py            # 检查真实仓库
  python tools/check_argv_help_guard.py --root DIR # 检查沙箱（阳性对照用）
  python tools/check_argv_help_guard.py --list     # 列出全部「写盘开关」脚本及其判定

在途窗口（判据 35ws 同族 · 主人 m04021 ③）：
  违规件若是 **未跟踪**（`git status` 的 `??`）且 mtime < `INFLIGHT_HOURS`=48 小时
  ⇒ ⏳ 降级并点名（一次性 `_patch_*`／`_tmp_*` 补丁脚本是别人手里的在途件，
  当场打死只会逼人「为了过门禁」乱加出口）。🔴 降级是延迟不是豁免：
  已跟踪（无论脏净）／过窗／mtime 不可信／git 取不到 ⇒ 一律硬判（严的方向）。
  ⛔ 刻意**不复用** `gate_inflight` 的 30 分钟窗：那套面向「被编辑的工程文件」，
  本器面向「用完即弃的一次性脚本」，窗口取 35ws 的 48h 弃项线。

退出码：0＝通过（违规全落在在途一次性脚本上时亦为 0，但会显式打 ⏳ 逐件点名）
        ｜ 1＝有违规 ｜ 2＝环境缺失／根目录不存在
"""
import ast
import io
import os
import subprocess
import sys
import time

# 🔴 35hk：本器会 print ✅⛔ 等 GBK 编不出的字符 ⇒ 编码护栏必须**先于**任何此类 print，
#    且排在 `import sys` 之后（判据 35hk 实测：护栏早于 import sys ⇒ 一运行即 NameError）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT_DEFAULT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# ① 只读开关族：默认写盘、给这些开关才不写 ⇒ 本器射程（`--help` 会被当成写入指令）
READ_SWITCHES = {"--check", "--dry", "--dry-run", "--verify"}
# ①b 显式写开关族：默认只读、显式给了才写 ⇒ 反面语义，`--help` 无害
#     ⚠️ 刻意不含 `--force`：本仓 `--force` 只控制「已存在是否覆盖」，不门控写盘
#     （`tools/synth_audio.py:405 force = "--force" in os.sys.argv`，默认仍写）⇒ 它不算安全语义。
SAFE_WRITE_SWITCHES = {"--write", "--apply", "--exec", "--fix"}
HELP_NAMES = {"--help", "-h"}
WRITE_CALLS = {"write_checked", "replace", "copyfile", "copy2", "copy"}
WRITE_OPEN = {"open"}
WRITE_MODES = ("w", "a", "x", "+")

# 🔴 射程自检（2026-10-19 · 主人 m02625 授权）：把「射程被悄悄削掉」变红灯。
#
# 为什么需要：本器 rc=0 只说明「射程内 0 违规」，⛔ 不说明「射程里还有东西」。
#   若某次重构把 40 个门控脚本改成 3 个（改名／挪目录／开关名换掉），本器
#   **仍然是 rc=0 全绿** —— 这是「恒绿不可信」的经典形态（判据 35jm／35ga④）。
#
# 为什么用**锚点名单**而不是「带开关数 ≥ N」：
#   实测（2026-10-19）40 个带开关脚本里 **19 个是未跟踪的一次性 `_*.py`**
#   （`_apply_art35mz*.py`／`_sink_*.py` 等，被 `.gitignore:195` 忽略、随用随删）
#   ⇒ 任何「总数阈值」都会被这些临时件的增删吹红／吹绿。
#   锚点名单只锁**已跟踪的长期生成器**，它们的消失一定是真事故。
#   📎 当前实测：带开关 40 个（tracked 21／untracked 19）中非下划线 tracked 14 个；
#     本名单取 12 个（剔掉 `slim_memory.py`／`gen_u_index_table.py` 两个纯工具，
#     它们不是「每轮都在用的生成器」也不该成为硬约束）。⚠️ 数字会漂，⛔ 别当固定值引用。
# 🔴 v5（2026-10-19 · 主人 m02982 授权）：锚点带**类别标签**。
#   理由：锚点丢失时只报文件名，读报告的人还得自己猜「这是个生成器还是门禁」——
#   把它变成「生成器: gen_clue_days.py」就只需读，不需猜（判据 35ny 的可用性面）。
#   字典的 key 仍是文件名 ⇒ `sorted(ANCHOR_SCRIPTS)`／`for a in ANCHOR_SCRIPTS`／`len(...)`
#   与原来的 set 用法**完全兼容**（迭代 dict 给 key），阳性对照无需改喂法。
ANCHOR_SCRIPTS = {
    "gen_metrics_snapshot.py":     "生成器",   # AGENTS.md 体量快照（35nq 事故原型）
    "gen_memory_index.py":         "生成器",   # MEMORY_DETAIL AUTO-INDEX
    "gen_art_counts.py":           "生成器",
    "gen_clue_days.py":            "生成器",
    "gen_supplement_counts.py":    "生成器",
    "gen_sfx_variants.py":         "生成器",   # --dry 族（v3 扩射程后修的 2 个真违规之一）
    "attribution_matrix_qmap.py":  "生成器",
    "build_audio_panel.py":        "生成器",
    "gen_kanban_index.py":         "生成器",   # 默认只读族（--write 才写）
    "check_gen_drift.py":          "门禁",     # 默认只读族（--fix 才写）
    "verify_audio.py":             "工具",     # 默认只读族（--write 才写）
    "link_docs.py":                "工具",     # 默认只读族（--exec 才写，NotIn 形态）
}
# 未分类兜底标签（锚点表是 dict 但缺某个 key 时用；也用于调用方传 set/list 的兼容路径）
_ANCHOR_UNLABELED = "未分类"
# 射程下限：带写盘开关的脚本数。当前 40（含 19 个 untracked 一次性件）
#   ⇒ 门槛取 25（留足一次性件被清掉的余量，同时「掉了大半」仍会红）。
MIN_SWITCHED = 25
# 射程文件总数下限（当前 907 ⇒ 取 500；防「目录换了／glob 坏了 ⇒ 扫描到 0 个」）
MIN_FILES = 500
# 判据 35ws 同族（主人 m04021 ③）：未跟踪一次性脚本的在途窗口（小时）
INFLIGHT_HOURS = 48.0


# ---------------------------------------------------------------- AST 小工具
def _const_str(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _in_literals(node, names, any_op=False):
    """返回 test 子树里 `"<name>" in …` 形态的 (行号) 列表。

    any_op=True 时把 `not in` 也算命中（「显式写开关」族的两种写法都表示同一件事：
      `"--apply" in argv` / `"--apply" not in argv`）。
    """
    hits = []
    for sub in ast.walk(node):
        if not isinstance(sub, ast.Compare):
            continue
        s = _const_str(sub.left)
        if s is None or s not in names:
            continue
        if any(isinstance(op, ast.In) for op in sub.ops):
            hits.append(getattr(sub, "lineno", None))
        elif any_op and any(isinstance(op, ast.NotIn) for op in sub.ops):
            hits.append(getattr(sub, "lineno", None))
    return [h for h in hits if h]


def _which_switch(tree, names, any_op=False):
    """返回 test 里命中的**开关名集合**（报告用；判定口径与 `_in_literals` 一致）。"""
    found = set()
    for sub in ast.walk(tree):
        if not isinstance(sub, ast.Compare):
            continue
        s = _const_str(sub.left)
        if s is None or s not in names:
            continue
        if any(isinstance(op, ast.In) for op in sub.ops):
            found.add(s)
        elif any_op and any(isinstance(op, ast.NotIn) for op in sub.ops):
            found.add(s)
    return found


def _call_name(node):
    f = node.func
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return None


def _is_write_call(node):
    name = _call_name(node)
    if name in WRITE_CALLS:
        return True
    if name in WRITE_OPEN:
        for arg in list(node.args[1:]) + [kw.value for kw in node.keywords
                                          if kw.arg == "mode"]:
            s = _const_str(arg)
            if s and s[0] in WRITE_MODES and "r" not in s:
                return True
    return False


# ------------------------------------------------- 作用域收集（不进嵌套 def）
class Scope(ast.NodeVisitor):
    """收集**单个作用域**内的写盘行号、调用名、以及嵌套函数定义。"""

    def __init__(self):
        self.writes = []
        self.calls = []          # [(lineno, name)]
        self.guards = []         # [lineno] 本作用域内的 `--help`/`-h` 出口
        self.nested = []         # [FunctionDef]

    def visit_FunctionDef(self, node):
        self.nested.append(node)          # 不下潜，单独收

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node):
        return                            # lambda 体不算本作用域

    def visit_If(self, node):
        self.guards.extend(_in_literals(node.test, HELP_NAMES))
        self.generic_visit(node)

    def visit_Call(self, node):
        self.calls.append((node.lineno, _call_name(node)))
        if _is_write_call(node):
            self.writes.append(node.lineno)
        self.generic_visit(node)


def _collect_scope(nodes):
    s = Scope()
    for n in nodes:
        s.visit(n)
    return s


def _all_funcs(tree):
    """递归收全部 FunctionDef（含嵌套），返回 [(qualname, node)]。"""
    out = []

    def rec(node, prefix):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = prefix + ch.name
                out.append((q, ch))
                rec(ch, q + ".")
            else:
                rec(ch, prefix)

    rec(tree, "")
    return out


def analyse(path):
    """返回 dict：has_switch / guard(lineno|None) / verdict / detail / err。"""
    try:
        src = io.open(path, encoding="utf-8", errors="replace").read()
        tree = ast.parse(src, filename=path)
    except (OSError, SyntaxError) as exc:
        return {"err": "%s: %s" % (type(exc).__name__, exc)}

    reads = _in_literals(tree, READ_SWITCHES)
    if not reads:
        safe = _in_literals(tree, SAFE_WRITE_SWITCHES, any_op=True)
        if safe:
            sw = sorted(_which_switch(tree, SAFE_WRITE_SWITCHES, any_op=True))
            return {"has_switch": True, "verdict": "safe_writer",
                    "switches": sw,
                    "detail": "默认只读族（写盘由 %s 门控，⛔ 非「非它即写」）"
                              % "/".join(sw)}
        return {"has_switch": False}
    rd_sw = sorted(_which_switch(tree, READ_SWITCHES))

    funcs = _all_funcs(tree)
    # 每个函数的作用域 + 模块级作用域
    scopes = {}
    for q, fn in funcs:
        scopes[q] = _collect_scope(fn.body)
    mod_scope = _collect_scope(tree.body)

    # 函数名 → 是否（传递地）具有写盘能力
    name_writes = {}
    name_calls = {}
    for q, fn in funcs:
        s = scopes[q]
        name_writes.setdefault(fn.name, False)
        if s.writes:
            name_writes[fn.name] = True
        name_calls.setdefault(fn.name, set())
        for _ln, cn in s.calls:
            if cn:
                name_calls[fn.name].add(cn)
    # 传递闭包（不动点，几轮足够）
    for _ in range(len(name_writes) + 2):
        changed = False
        for nm, calls in name_calls.items():
            if name_writes.get(nm):
                continue
            if any(name_writes.get(c) for c in calls):
                name_writes[nm] = True
                changed = True
        if not changed:
            break

    # 找出口：作用域内（⛔ 不下潜嵌套 def）的 `--help`/`-h` 判定
    guards = []
    for q, fn in funcs:
        for h in scopes[q].guards:
            guards.append((q, h))
    for h in mod_scope.guards:
        guards.append((None, h))

    # 是否有任何写盘（决定「纯只读器」豁免）
    any_write = bool(mod_scope.writes) or any(scopes[q].writes for q, _ in funcs) \
        or any(name_writes.get(nm) for nm in name_writes)
    if not any_write:
        return {"has_switch": True, "verdict": "reader", "detail": "纯只读器"}

    if not guards:
        w = (mod_scope.writes or [0])[0]
        return {"has_switch": True, "verdict": "bad", "guard": None,
                "detail": "无 `--help`/`-h` 出口 ⇒ `--help` 直接落到写盘"}

    # 取行号最小的那个出口（最靠前的出口定义「保护边界」）
    gq, gl = sorted(guards, key=lambda x: x[1])[0]
    scope = mod_scope if gq is None else scopes[gq]
    label = "模块级" if gq is None else gq + "()"

    if gq is None:
        # 模块级出口：只能保护「出口行之后」的模块级动作
        if mod_scope.writes and min(mod_scope.writes) < gl:
            return {"has_switch": True, "verdict": "bad", "guard": gl,
                    "detail": "出口在模块级第 %d 行，但模块级写盘在第 %d 行"
                              % (gl, min(mod_scope.writes))}
        # 模块级出口 + 在出口之前调用「会写盘的函数」⇒ 挡不住
        cand = [(ln, cn) for ln, cn in mod_scope.calls
                if cn and name_writes.get(cn) and ln < gl]
        if cand:
            return {"has_switch": True, "verdict": "bad", "guard": gl,
                    "detail": "出口在模块级第 %d 行，但第 %d 行已调用写盘函数 %s()（早于出口）"
                              % (gl, min(ln for ln, _ in cand), cand[0][1])}
        nxt = [(ln, cn) for ln, cn in mod_scope.calls
               if cn and name_writes.get(cn) and ln > gl]
        if nxt:
            return {"has_switch": True, "verdict": "ok", "guard": gl,
                    "detail": "模块级出口第 %d 行 < 写盘函数调用第 %d 行（%s）"
                              % (gl, min(ln for ln, _ in nxt), nxt[0][1])}
        if mod_scope.writes:
            return {"has_switch": True, "verdict": "ok", "guard": gl,
                    "detail": "模块级出口第 %d 行 < 模块级写盘第 %d 行"
                              % (gl, min(mod_scope.writes))}
        return {"has_switch": True, "verdict": "ok", "guard": gl,
                "detail": "模块级出口第 %d 行（写盘在未被其后的调用触达的函数里）" % gl}

    # 出口在函数 F 内
    own = scope.writes
    if own:
        early = [w for w in own if w < gl]
        if early:
            return {"has_switch": True, "verdict": "bad", "guard": gl,
                    "detail": "出口在 %s 第 %d 行，但同作用域写盘在第 %d 行（早于出口）"
                              % (label, gl, min(early))}
        return {"has_switch": True, "verdict": "ok", "guard": gl,
                "detail": "出口第 %d 行 < 写盘第 %d 行（%s 内）" % (gl, min(own), label)}
    # F 无自有写盘 ⇒ 看它调用的写盘函数
    called = [(ln, cn) for ln, cn in scope.calls if cn and name_writes.get(cn)]
    if called:
        early = [ln for ln, cn in called if ln < gl]
        if early:
            return {"has_switch": True, "verdict": "bad", "guard": gl,
                    "detail": "出口在 %s 第 %d 行，但写盘函数被更早调用（第 %d 行）"
                              % (label, gl, min(early))}
        return {"has_switch": True, "verdict": "ok", "guard": gl,
                "detail": "出口第 %d 行 < 写盘函数调用第 %d 行（%s 内）"
                          % (gl, min(ln for ln, _ in called), label)}
    return {"has_switch": True, "verdict": "ok", "guard": gl,
            "detail": "出口第 %d 行（%s 内；写盘在未被其调用的函数里）" % (gl, label)}


def _label_of(anchors, name):
    """取锚点的类别标签（v5）。

    兼容三种喂法：dict（本模块默认，value＝标签）／set／list（阳性对照与未来调用方）。
    非 dict 时统一返回「未分类」——**不假装知道**，⛔ 别猜一个标签安上去。
    """
    if isinstance(anchors, dict):
        return anchors.get(name, _ANCHOR_UNLABELED)
    return _ANCHOR_UNLABELED


def self_check(n_files, switched, is_real_repo, anchors=None,
               min_files=None, min_switched=None):
    """射程自检的**纯函数**核（无 I/O、无 argv 依赖 ⇒ 可被阳性对照直接白盒调用）。

    为什么抽成函数（2026-10-19 · 判据 35jm／35fw）：
      射程自检本身也是「判定逻辑」，若只在 `main()` 里内联，阳性对照就只能靠
      「造 907 个文件骗过下限」这种又慢又脆的招来验证它能红 ⇒ 抽成纯函数后，
      对照直接喂退化数据（文件数 3／带开关 0／锚点全丢）断言它必须报红。

    返回 (fails, line)：
      fails＝失败原因列表（空＝通过）｜line＝给人看的读数行（跳过时为 None）。
    """
    anchors = ANCHOR_SCRIPTS if anchors is None else anchors
    min_files = MIN_FILES if min_files is None else min_files
    min_switched = MIN_SWITCHED if min_switched is None else min_switched
    if not is_real_repo:
        return [], None
    fails = []
    if n_files < min_files:
        fails.append("射程文件数 %d < 下限 %d（目录／glob 可能坏了）"
                     % (n_files, min_files))
    if len(switched) < min_switched:
        fails.append("带写盘开关脚本 %d < 下限 %d（射程被削掉？）"
                     % (len(switched), min_switched))
    _sw = set(switched)
    _lost = sorted(a for a in anchors if a not in _sw)
    if _lost:
        # v5：丢失项带类别标签（锚点表是 dict ⇒ 取 value；传 set/list 时兜底「未分类」）
        _tagged = ["%s: %s" % (_label_of(anchors, a), a) for a in _lost]
        fails.append("锚点脚本不在射程内 %d 个：%s" % (len(_lost), "、".join(_tagged)))
    line = ("射程自检（判据 35jm 恒绿不可信）：文件 %d（≥%d）｜带开关 %d（≥%d）｜锚点 %d/%d"
            % (n_files, min_files, len(switched), min_switched,
               len(anchors) - len(_lost), len(anchors)))
    return fails, line


def _git_states(root):
    """一次 `git status --porcelain -uall -- tools/` ⇒ {tools 顶层文件名: 状态码}。

    · root 不在 git 工作树内（沙箱／临时目录）⇒ None ⇒ 调用侧一律硬判（严的方向）。
    · 先 `rev-parse --show-toplevel` 探明「真是工作树」，防 %TEMP% 撞上层仓库的假 `??`。
    """
    try:
        r0 = subprocess.run(["git", "-C", root, "rev-parse", "--show-toplevel"],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=60)
        if r0.returncode != 0:
            return None
        r = subprocess.run(["git", "-C", root, "status", "--porcelain", "-uall",
                            "--", "tools/"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
    except Exception:                     # noqa: BLE001
        return None
    if r.returncode != 0:
        return None
    out = {}
    for line in (r.stdout or "").splitlines():
        if len(line) < 4:
            continue
        code, path = line[:2], line[3:].strip().strip('"')
        path = path.replace("\\", "/")
        if path.startswith("tools/") and "/" not in path[len("tools/"):]:
            out[os.path.basename(path)] = code
    return out


def split_inflight(bad, states, root=None, now=None, hours=INFLIGHT_HOURS):
    """bad=[(文件名, 明细)] ⇒ (inflight=[(fn, 明细, 实龄小时)], hard=[(fn, 明细)])。

    口径（判据 35ws 同族 · 主人 m04021 ③）：**未跟踪**（`??`）＋ mtime < `hours` 小时
    ⇒ inflight；已跟踪（` M`／`A `／干净＝不在表里）／过窗／mtime 不可信／
    `states is None`（git 取不到，沙箱常态）⇒ 一律 hard。
    ⛔ 降级是延迟不是豁免——对照必须双向钉（fresh ⇒ ⏳／过窗 ⇒ ❌）。
    """
    now = time.time() if now is None else float(now)
    infl, hard = [], []
    for row in bad or []:
        fn = row[0]
        if not states or states.get(fn) != "??":
            hard.append(row)              # 已跟踪（脏/净）或 git 不可用 ⇒ 硬判
            continue
        try:
            age_h = (now - os.path.getmtime(
                os.path.join(root or ".", "tools", fn))) / 3600.0
        except OSError:
            hard.append(row)              # mtime 不可信 ⇒ 硬判
            continue
        if age_h < 0 or age_h >= float(hours):
            hard.append(row)              # 未来时间／过窗 ⇒ 硬判
            continue
        infl.append((fn, row[1], age_h))
    infl.sort(key=lambda r: -r[2])
    return infl, hard


def main():
    args = sys.argv[1:]
    root = ROOT_DEFAULT
    if "--root" in args:
        i = args.index("--root")
        if i + 1 >= len(args):
            print("!! --root 缺少参数")
            return 2
        root = os.path.abspath(args[i + 1])
    tools = os.path.join(root, "tools")
    if not os.path.isdir(tools):
        print("!! 目录不存在：%s" % tools)
        return 2

    files = sorted(f for f in os.listdir(tools)
                   if f.endswith(".py") and os.path.isfile(os.path.join(tools, f)))
    print("=" * 74)
    print("写盘开关 `--help` 只读出口门禁（check_argv_help_guard · 判据 35nq）")
    print("=" * 74)
    print("射程：%s 下 *.py 共 %d 个（⛔ 不含 _archive_* 归档子目录／tests）"
          % (tools, len(files)))

    switched, readers, ok, bad, errs, safe = [], [], [], [], [], []
    for fn in files:
        info = analyse(os.path.join(tools, fn))
        if info.get("err"):
            errs.append((fn, info["err"]))
            continue
        if not info.get("has_switch"):
            continue
        switched.append(fn)
        v = info["verdict"]
        if v == "reader":
            readers.append(fn)
        elif v == "safe_writer":
            safe.append((fn, info["detail"]))
        elif v == "bad":
            bad.append((fn, info["detail"]))
        else:
            ok.append((fn, info["detail"]))

    # ── 判据 35ws 同族（主人 m04021 ③）：先按在途窗口分流再展示，⛔ 别把在途件打成 ❌ ──
    _states = _git_states(root)
    _infl, _hard_bad = split_inflight(bad, _states, root=root)

    print("\n带写盘开关的脚本 %d 个（只读族 %s ＋ 默认只读族）"
          % (len(switched), "/".join(sorted(READ_SWITCHES))))
    print("  ✅ 有只读出口且先于写盘   %d" % len(ok))
    print("  ➖ 纯只读器（无写盘动作） %d" % len(readers))
    print("  ➖ 默认只读族（显式写才写） %d" % len(safe))
    print("  ❌ 违规                   %d" % len(_hard_bad))
    if _infl:
        print("  ⏳ 在途一次性脚本       %d（未跟踪＋<%.0f 小时 ⇒ 降级，🔴 过窗即红）"
              % (len(_infl), INFLIGHT_HOURS))
    if errs:
        print("  ⚠️ 解析失败 %d（判 CRASH，⛔ 不静默放过）" % len(errs))

    for fn, d in ok:
        print("  ✅ %s —— %s" % (fn, d))
    for fn in readers:
        print("  ➖ %s —— 只读器，不适用" % fn)
    for fn, d in safe:
        print("  ➖ %s —— %s" % (fn, d))
    for fn, d in _hard_bad:
        print("  ❌ %s —— %s" % (fn, d))
    for fn, d, _age in _infl:
        print("  ⏳ %s（%.1f 小时前刚写；🔴 非豁免：过 %.0f 小时仍存在即判红）—— %s"
              % (fn, _age, INFLIGHT_HOURS, d))
    for fn, e in errs:
        print("  ⚠️ %s —— %s" % (fn, e))

    if "--list" in args:
        print("\n--- 全部带写盘开关的脚本 ---")
        for fn in switched:
            print("   %s" % fn)

    if errs:
        print("\n结论：❌ 有 %d 个文件解析失败（⛔ 不静默算通过）" % len(errs))
        return 1
    if _hard_bad:
        print("\n结论：❌ 违规 %d 个 —— `--help` 会静默写盘（判据 35nq）" % len(_hard_bad))
        print("  ⇒ 修法：在归一化 argv 之后、任何写盘动作之前加")
        print('       if "--help" in argv or "-h" in argv:')
        print("           print(__doc__); return 0")
        print("  ⚠️ 该守卫必须排在 `sys.stdout.reconfigure(...)` 之后（否则 print 撞 GBK 崩）")
        return 1
    if _infl:
        print("\n结论：⏳ 违规全落在在途一次性脚本上（%d 个已降级；🔴 降级是延迟不是豁免，"
              "过 %.0f 小时仍存在即判红）—— ⛔ 不计入本次判红" % (len(_infl), INFLIGHT_HOURS))

    # ── 射程自检（2026-10-19 · 主人 m02625 授权）──────────────────────────
    #    🔴 必须排在「0 违规」之后、「结论 ✅」之前：射程被削掉时，
    #    「射程内 0 违规」是**真话但无意义**（判据 35jm 恒绿不可信）。
    #    ⚠️ 只在**真实仓库**侧做：`--root DIR` 是阳性对照的 10 样本沙箱，
    #       拿 907／40／12 这些真仓库下限去卡它 ⇒ 必然假红。
    _is_real_repo = (os.path.abspath(tools)
                     == os.path.join(os.path.abspath(ROOT_DEFAULT), "tools"))
    sc_fail, sc_line = self_check(len(files), switched, _is_real_repo)
    if sc_line is None:
        print("\n射程自检：跳过（--root 沙箱模式，只判样本）")
    else:
        print("\n" + sc_line)
    if sc_fail:
        for f in sc_fail:
            print("  ❌ " + f)
        print("\n结论：❌ 射程自检不通过 %d 项 —— 「0 违规」不可信（本器可能已空转）"
              % len(sc_fail))
        return 1

    print("\n结论：✅ 全部写盘开关都有只读出口（%d 个合规 / %d 个只读器 ＋ %d 个默认只读族不适用）"
          % (len(ok), len(readers), len(safe)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
