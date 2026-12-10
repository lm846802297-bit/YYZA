# -*- coding: utf-8 -*-
"""滚动读数登记门禁（判据 35lu·补3）。

## 病

门禁的汇总读数（`汇总: PASS=86 FAIL=0` 这类）会随「主器新增一条断言」而变。
对照器却常把它**抄成字面量**写进 `NEG_EXPECT` / `expect=[...]`：

    NEG_EXPECT = ["汇总: PASS=86 FAIL=0"]        # ← 主器一加断言，这里当天变红

2026-10-29 实测代价（`check_estate_map.py` 新增 ⑧ 后 `PASS 150 → 151`）：
`ctrl_estate_map.py` 假红 ⇒ `check_gate_controls.py` 元门禁跟着红，两层红灯都长得像
「门禁坏了」，实际是**一个读数的抄写**。

## 口径（判据 35lu·补2 的机器化）

⇒ 这类读数**只允许出现在一处**：`tools/ctrl_gate_common.py` 的 `NEEDLES` 登记表。
对照器改用 `needle("键")` 取值（未登记 ⇒ KeyError，⛔ 不许静默默认值）。

本器扫 `tools/ctrl_*.py` 的**字符串常量**（含 f-string 常量段），命中
`PASS=<数字>` 或 `FAIL=<数字>` 且**不在 `NEEDLES` 登记表文件里** ⇒ 报候选。

⛔ **不算候选**（判据 35jg：假阳性必须收窄）：
  · 文档字符串（模块／类／函数的 docstring）——它是**说明**，不是断言；
  · 纯注释行——同上；
  · `%d` 占位（`"PASS=%d"`）——动态读数，本来就不会过期；
  · `ALLOW` 点名豁免的 `(文件, 字面量)` ——仅限「沙箱夹具条数恒定、与主器无关」的语料。

## CLI

    python tools/check_needle_registry.py            # 扫全仓（rc=0 无候选／1 有候选）
    python tools/check_needle_registry.py --json     # 机器读数
    python tools/check_needle_registry.py --selftest # 沙箱自证（阳性必报＋四类阴性零误伤）
"""
from __future__ import annotations

import ast
import glob
import io
import json
import os
import re
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 射程（判据 35lu·补3·扩，2026-10-29 主人 m02679 ⑤／m02779 ③）：
#   ① 对照器 `ctrl_*.py`（原射程：读数的**消费端**）
#   ② 主检查器 `check_*.py`（新增：读数的**生产端**，改一条断言就动这里的期望值）
#   ③ `tools/` 根下其它小写开头的脚本（新增）
# ⛔ **跳过 `_` 开头的一次性脚本**：那是垃圾填埋区（写完跑完就不再被执行），
#    读数写死在里面不会漂；它们的体检归 35vy（存活期）／35ws（弃项）。
#    实测 2026-10-29：扩到 `tools/*.py` 得 17 条候选，其中 15 条是 9 个 `_`-前缀脚本
#    里的**记忆正文**（不是断言）⇒ 把 `_` 前缀算进来只是噪声。
SCOPE_PATS = ("tools/ctrl_*.py", "tools/check_*.py", "tools/[0-9a-z]*.py")
# 兼容旧名（有些对照器 import 本模块后读这个常量）
SCOPE_PAT = os.path.join(ROOT, SCOPE_PATS[0])

# 登记表文件本身持有点名读数，⛔ 不能自我举报
REGISTRY_REL = "tools/ctrl_gate_common.py"

# 自身夹具豁免：对照器的样本里**必然**写着读数（那正是它的被测对象）。
# ⛔ 只放自己；别拿它给别的文件开后门（要用就写 ALLOW 并给理由）。
SELF_EXEMPT = {
    "tools/ctrl_needle_registry.py": "本对照的夹具样本就是读数（被测对象本身）",
    # 扩射程后本器自己也在射程里（`tools/check_*.py`）：
    # 它的夹具 POSITIVE/NEGATIVE 与 ALLOW 理由串里**必然**写着读数（正是被测对象）。
    "tools/check_needle_registry.py": "本门禁的夹具／豁免理由里写着读数（被测对象本身）",
}

# 滚动读数形态：**只认 `PASS=<数字>`**。
# ⛔ 不认裸 `FAIL=0`（判据 35jg 收窄）：实测 `'…（须回到 FAIL=0）'`、`'✅ FAIL=0'` 这类
#   全是**打印给谁看的提示语**，不是断言；把它们算进来会一次喷 6 条假阳性。
# ⛔ 也不匹配 `PASS=%d`（要有**数字**才是抄死的读数）。
NEEDLE_PAT = re.compile(r"\bPASS\s*=\s*\d+")

# 射程下限（判据 35ny：rc=0 ≠ 射程里还有东西）。实测 2026-10-29：扩射程后 ≈250 个
MIN_FILES = 150

# 点名豁免：`(相对路径, 字符串常量)` → 理由。⛔ 不按文件名通配。
ALLOW = {
    # 打印模板：`PASS=0` 是「期望 0 条通过」的**输出格式**，随注入内容动态变化，
    # 不是「上次跑出来的读数」。⛔ 别照着它去 needle()，那反而会把它钉死。
    ("tools/check_redlines_r257.py", "  汇总: PASS=0 FAIL=%d"): "打印模板（FAIL 侧是 %d 动态值）",
}


def _docstring_ids(tree):
    """收集所有 docstring 常量节点的 `id()`（模块／类／函数的第一条字符串）。"""
    ids = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if not isinstance(body, list) or not body:
            continue
        first = body[0]
        if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)):
            ids.add(id(first.value))
    return ids


def scan_source(rel, src):
    """返回 `[(lineno, literal)]`；语法错返回 `None`（⛔ 不静默当干净）。"""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    doc_ids = _docstring_ids(tree)
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant):
            continue
        if not isinstance(node.value, str):
            continue
        if id(node) in doc_ids:
            continue          # 说明性文档，不是断言
        if NEEDLE_PAT.search(node.value):
            out.append((node.lineno, node.value))
    return out


def classify(rel, hits):
    """把命中分成 `(candidates, allowed)`，按 `ALLOW` 点名分流。"""
    cands, allowed = [], []
    for lineno, text in hits:
        if (rel, text) in ALLOW:
            allowed.append((lineno, text, ALLOW[(rel, text)]))
        else:
            cands.append((lineno, text))
    return cands, allowed


def check(root=None):
    """返回 `(cands, allowed, files, problems)`。

    `cands` ＝ `[(rel, lineno, literal)]`；`problems` ＝ `[(rel, 原因)]`（解析失败）。
    """
    base = root or ROOT
    pats = [os.path.join(base, p.replace("/", os.sep)) for p in SCOPE_PATS]
    cands, allowed, problems = [], [], []
    files = 0
    seen = set()
    for pat in pats:
        for p in sorted(glob.glob(pat)):
            rel = os.path.relpath(p, base).replace("\\", "/")
            if rel in seen:
                continue          # 多个模式会重叠（ctrl_*/check_* 也匹配 [0-9a-z]*）
            seen.add(rel)
            if rel == REGISTRY_REL:
                continue          # 登记表是这套读数唯一的家
            if rel in SELF_EXEMPT:
                continue          # 本对照的夹具（见 SELF_EXEMPT 说明）
            try:
                src = io.open(p, "r", encoding="utf-8", errors="replace").read()
            except OSError as e:
                problems.append((rel, "读不到：%s" % e))
                continue
            files += 1
            hits = scan_source(rel, src)
            if hits is None:
                problems.append((rel, "ast.parse 失败（⛔ 不代表它干净，只代表本器瞎了）"))
                continue
            c, a = classify(rel, hits)
            cands.extend([(rel, ln, tx) for ln, tx in c])
            allowed.extend([(rel, ln, tx, why) for ln, tx, why in a])
    return cands, allowed, files, problems


# ─────────────────────────── 自证（阳阴对照）───────────────────────────
POSITIVE = '''# -*- coding: utf-8 -*-
"""模块 docstring 里写 PASS=999 不算候选。"""
BAD1 = "汇总: PASS=86 FAIL=0"
def f():
    return ["PASS=4 FAIL=1"]
'''

NEGATIVE = '''# -*- coding: utf-8 -*-
"""docstring PASS=999 是说明。"""
GOOD1 = "汇总: PASS=%d FAIL=%d"
GOOD2 = needle("estate_map.summary")
GOOD3 = "PASS=%s" % 3
# 注释里写 PASS=86 FAIL=0 也不算（纯注释行）
GOOD4 = "⑪ 还原后复跑（须回到 FAIL=0 ⇒ 证明注入是唯一变量）"
GOOD5 = "✅ FAIL=0"
'''

SELFTEST_EXPECT = 2      # BAD1 ＋ f() 里那条


def selftest():
    """沙箱自证：阳性必须恰好 2 项，阴性必须 0 项（docstring／%d／needle()／注释）。"""
    d = tempfile.mkdtemp(prefix="needlereg_")
    os.makedirs(os.path.join(d, "tools"))
    ok = True
    try:
        io.open(os.path.join(d, "tools", "ctrl_pos.py"), "w", encoding="utf-8").write(POSITIVE)
        io.open(os.path.join(d, "tools", "ctrl_neg.py"), "w", encoding="utf-8").write(NEGATIVE)
        cands, allowed, files, problems = check(root=d)
        pos = [x for x in cands if x[0].endswith("ctrl_pos.py")]
        neg = [x for x in cands if x[0].endswith("ctrl_neg.py")]
        print("沙箱：文件 %d ｜ 候选 %d ｜ 阳性命中 %d ｜ 阴性误伤 %d"
              % (files, len(cands), len(pos), len(neg)))
        for x in pos:
            print("   ✅ 抓到 %s:%d %s" % (x[0], x[1], x[2]))
        if problems:
            print("   ❌ 射程自身有问题：%s" % problems)
            ok = False
        if len(pos) != SELFTEST_EXPECT:
            print("   ❌ 阳性应命中 %d 项，实得 %d" % (SELFTEST_EXPECT, len(pos)))
            ok = False
        if neg:
            print("   ❌ 阴性被误伤 %d 项（docstring／%d 占位／needle()／注释 都该放过）"
                  % (len(neg), 0))
            for x in neg:
                print("      %s:%d %s" % (x[0], x[1], x[2]))
            ok = False
    finally:
        for name in ("ctrl_pos.py", "ctrl_neg.py"):
            try:
                os.unlink(os.path.join(d, "tools", name))
            except OSError:
                pass
        try:
            os.rmdir(os.path.join(d, "tools"))
            os.rmdir(d)
        except OSError:
            pass
    print("SELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:      # 判据 35nq：探测不得触发写盘
        print(__doc__)
        return 0
    if "--selftest" in args:
        return selftest()

    cands, allowed, files, problems = check()
    as_json = "--json" in args
    quiet = "--quiet" in args

    if as_json:
        print(json.dumps({"files": files,
                          "candidates": [{"file": r, "line": l, "literal": t}
                                         for r, l, t in cands],
                          "allowed": [{"file": r, "line": l, "literal": t, "why": w}
                                      for r, l, t, w in allowed],
                          "problems": [{"file": r, "why": w} for r, w in problems],
                          "rc": 1 if (cands or problems or files < MIN_FILES) else 0},
                         ensure_ascii=False))
        return 1 if (cands or problems or files < MIN_FILES) else 0

    if not quiet:
        print("=" * 92)
        print("滚动读数登记门禁（判据 35lu·补3）  射程 %d 个脚本（ctrl_* ／ check_* ／ "
              "tools 根其它小写脚本；⛔ 不含 `_` 前缀一次性脚本）" % files)
        print("=" * 92)

    if problems:
        print("❌ 射程内的文件无法解析（⛔ 不代表它安全，只代表本器瞎了）：")
        for rel, why in problems[:10]:
            print("   · %s：%s" % (rel, why))
        return 1

    if files < MIN_FILES:
        print("❌ 射程自检 FAIL：只扫到 %d 个 ctrl（下限 %d）⇒ glob 可能坏了" % (files, MIN_FILES))
        return 1

    if cands:
        print("❌ %d 处滚动读数被抄成字面量（主器一加断言就集体假红）：" % len(cands))
        for rel, ln, tx in cands[:20]:
            print("   %s:%d   %r" % (rel, ln, tx))
        if len(cands) > 20:
            print("   …另有 %d 处" % (len(cands) - 20))
        print()
        print("⇒ 修法：在 tools/ctrl_gate_common.py 的 NEEDLES 登记一行")
        print("   {\"<key>\": (\"<归口主器>\", \"<读数>\")}，对照器改 needle(\"<key>\")")
        return 1

    extra = ("（%d 处已点名豁免）" % len(allowed)) if allowed else ""
    print("✅ 无候选：%d 个脚本里没有抄死的滚动读数%s" % (files, extra))
    return 0


if __name__ == "__main__":
    sys.exit(main())
