# -*- coding: utf-8 -*-
"""check_finally_rmtree.py —— 「`finally:` 里裸 `rmtree`」静态门禁（2026-10-31 · 判据 35xo）

## 为什么需要它

`shutil.rmtree(p, ignore_errors=True)` 在本机**仍会抛** `PermissionError`
（桌面端 `sys.addaudithook` 在 `sys.audit` 阶段就抛，**早于** `ignore_errors` 的处理）。
若它写在 `finally:` 里，异常会把**已经算好的结果整个作废** —— 外部只看到 traceback，
表现为「门禁假红」，而真因是「清理」。2026-10-30 实测：`mem_sink --selftest`
从「崩溃」修到「7/7 通过」，只改了清理方式。

⚠️ 空目录常侥幸通过，**有内容才稳定复现** —— 所以「我试过没问题」不构成证据。

## 已经有 `check_safe_rmtree.py`，为什么还要这个

那个器验的是 **`safe_rmtree` 模块本身**（删除/幂等/不假装成功……），
**不看调用方有没有用它**。⇒ 新代码里再写一处 `finally: rmtree(...)`，
它照样全绿 —— 本仓实测就有 15 处历史遗留（2026-10-31 已全部收口）。
「模块好用」≠「大家都在用」，这是两件事。

## 查什么（AST，⛔ 不 grep）

对 `tools/*.py`（含直接子项）逐个 parse，找 **`try` 的 `finalbody`**
里出现的 `*.rmtree(...)` 调用，且满足：
- 带 `ignore_errors=True`（裸写法的典型形态），**或**
- 任何 `rmtree` 调用 —— 因为 `finally` 里抛异常都会作废结果（`cleanup_safe` 才安全）

判红口径：`finally` 体里直接出现 `rmtree(` 且**不在内层 `try` 里** ⇒ FAIL 并点名。

## 两种合法写法（⛔ 不要误报）

1. `cleanup_safe(x)` —— 推荐
2. `try: rmtree(...) except Exception: pass` —— 内层已兜住，**放过**

## 退出码

0 ＝ 无裸用法｜1 ＝ 有裸用法（逐条点名 文件:行号）｜2 ＝ 扫描面异常（一个 .py 都没读到）

用法：
    python tools/check_finally_rmtree.py
    python tools/check_finally_rmtree.py --json
"""
from __future__ import annotations

import ast
import glob
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")

# 扫描面下限（判据 35ny：0 违规 ≠ 扫了 0 个文件）
MIN_FILES = 100


def _guarded_by_inner_try(finalbody, target_lineno):
    """该调用是否被 finalbody 内的**内层 try** 包住（那样就合法）。"""
    for stmt in finalbody:
        for node in ast.walk(stmt):
            if isinstance(node, ast.Try):
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call) and getattr(sub, "lineno", None) == target_lineno:
                        return True
    return False


def scan_file(path):
    """返回该文件里「finally 内未受保护的 rmtree」的 [(行号, 代码片段)]。"""
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
        tree = ast.parse(src)
    except Exception:
        return None                     # 解析失败 ⇒ 由调用方计为「读不到」
    lines = src.split("\n")
    hits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        for stmt in node.finalbody:
            for sub in ast.walk(stmt):
                if not isinstance(sub, ast.Call):
                    continue
                fn = ast.unparse(sub.func) if hasattr(ast, "unparse") else ""
                # 🔴 只认**裸** rmtree：`shutil.rmtree(` / `sh.rmtree(` / `rmtree(`
                #    ⛔ 不认自定义安全封装（如 `_rmtree(sb)`，它自带 5 次重试＋清只读位，
                #       是**正确**写法）—— 首版按 `endswith("rmtree")` 判 ⇒ 把
                #       `ctrl_my_text_style.py:370` 误报成裸用法（实测抓出）。
                base = fn.rsplit(".", 1)[-1]
                parent = fn.rsplit(".", 1)[0] if "." in fn else ""
                if base != "rmtree":
                    continue
                # 带下划线前缀的自定义封装（`_rmtree` / `safe_rmtree` 等）不算裸用法
                if parent and parent not in ("shutil", "sh", "_sh"):
                    continue
                if _guarded_by_inner_try(node.finalbody, sub.lineno):
                    continue
                snippet = lines[sub.lineno - 1].strip() if sub.lineno <= len(lines) else ""
                hits.append((sub.lineno, snippet[:80]))
    return hits


def main():
    as_json = "--json" in sys.argv
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return 0

    files = sorted(glob.glob(os.path.join(TOOLS, "*.py")))
    if len(files) < MIN_FILES:
        print("❌ 扫描面异常：只读到 %d 个 .py（<%d）⇒ 结论不可信" % (len(files), MIN_FILES))
        return 2

    bad, unreadable = [], []
    for p in files:
        hits = scan_file(p)
        if hits is None:
            unreadable.append(os.path.basename(p))
            continue
        for ln, snip in hits:
            bad.append((os.path.basename(p), ln, snip))

    if as_json:
        print(json.dumps({
            "scanned": len(files),
            "violations": [{"file": f, "line": l, "code": c} for f, l, c in bad],
            "unreadable": unreadable,
        }, ensure_ascii=False))
        return 0 if not bad else 1

    print("=" * 84)
    print("finally 内裸 rmtree 门禁（判据 35xo：清理失败⛔ 作废已算好的结果）")
    print("=" * 84)
    print("扫描 tools/*.py 共 %d 个文件" % len(files))
    if unreadable:
        print("  ⚠️ 无法解析 %d 个（跳过）：%s" % (len(unreadable), ", ".join(unreadable[:5])))
    print("")

    if bad:
        print("🔴 有 %d 处 finally 内裸 rmtree（跑起来若 guard 抛异常 ⇒ 结果被判失败）：" % len(bad))
        for f, l, c in bad:
            print("   %s:%d  %s" % (f, l, c))
        print("")
        print("   修法：改用 `from safe_rmtree import cleanup_safe` → `cleanup_safe(x)`")
        print("   （或内层 `try: rmtree(...) except Exception: pass` —— 本器会放过）")
        print("")
        print("RESULT: FAIL（%d 处）" % len(bad))
        return 1

    print("✅ 无裸用法（扫描面 %d 个文件）" % len(files))
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
