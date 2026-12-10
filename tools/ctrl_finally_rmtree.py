# -*- coding: utf-8 -*-
"""tools/ctrl_finally_rmtree.py —— `tools/check_finally_rmtree.py` 的阳性对照（2026-10-31）

判据 35dh④／35ek／35jg（一枪一条、正负同证）＋ 35cc（gate 必须有对照）。

## 它看守什么
`check_finally_rmtree.py` 是**静态 AST 门禁**：找 `try` 的 `finalbody` 里裸 `rmtree`。
它最容易死的两种方式：
  ① **误报**：把自定义安全封装（`_rmtree()`，自带重试）也当成裸用法 ⇒ 恒红 → 被无视
     （2026-10-31 首版实测就是这个：`ctrl_my_text_style.py:370`）
  ② **漏报**：只认 `ignore_errors=True` 的字面形态 ⇒ 换个写法就抓不到

⇒ 本对照用**纯函数直调**（`scan_file`），不依赖扫描面，逐形态断言。

## 六枪
| 枪 | 形态 | 期望 |
|---|---|---|
| A | `finally:` 里 `shutil.rmtree(x, ignore_errors=True)` | **报** |
| B | `finally:` 里 `shutil.rmtree(x)`（无 ignore_errors） | **报**（抛异常一样作废结果） |
| C | `finally:` 里内层 `try: rmtree() except: pass` | 放过（已兜住） |
| D | `finally:` 里 `cleanup_safe(x)` | 放过（推荐写法） |
| E | `finally:` 里自定义 `_rmtree(x)`（带重试） | 放过（⛔ 不是裸用法） |
| F | 普通流程尾部的 `shutil.rmtree(x)`（**不在** `finally`） | 放过（抛了只是提前退出） |

外加一条射程断言：真仓库 `tools/*.py` 扫描数 ≥ MIN_FILES（防「扫了 0 个」假绿）。

## 退出码
0 ＝ 六枪全成立；1 ＝ 有枪不成立。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import glob
import shutil
import tempfile

import check_finally_rmtree as GATE_MOD

OK, FAIL = 0, 1
FAILS = []


def chk(no, name, cond, detail=""):
    print(("  ✅ %s %s" if cond else "  🔴 %s %s") % (no, name)
          + (("  " + detail) if detail else ""))
    if not cond:
        FAILS.append("%s %s" % (no, name))


CASES = [
    ("A", "finally 内 shutil.rmtree(..., ignore_errors=True)",
     '''import shutil
def f(tmp):
    try:
        pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
''', True),
    ("B", "finally 内 shutil.rmtree(tmp)（无 ignore_errors）",
     '''import shutil
def f(tmp):
    try:
        pass
    finally:
        shutil.rmtree(tmp)
''', True),
    ("C", "finally 内层 try 兜住",
     '''import shutil
def f(tmp):
    try:
        pass
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass
''', False),
    ("D", "finally 内 cleanup_safe（推荐）",
     '''from safe_rmtree import cleanup_safe
def f(tmp):
    try:
        pass
    finally:
        cleanup_safe(tmp)
''', False),
    ("E", "finally 内自定义 _rmtree 封装（带重试）",
     '''def _rmtree(p):
    return True
def f(tmp):
    try:
        pass
    finally:
        _rmtree(tmp)
''', False),
    ("F", "普通流程尾部 rmtree（不在 finally）",
     '''import shutil
def f(tmp):
    shutil.rmtree(tmp, ignore_errors=True)
''', False),
]


def main():
    print("=" * 88)
    print("阳性对照（纯函数直调）：check_finally_rmtree.py")
    print("=" * 88)

    tmp = tempfile.mkdtemp(prefix="ctrl_finally_rmtree_")
    try:
        for no, name, code, want in CASES:
            p = os.path.join(tmp, "case_%s.py" % no)
            with open(p, "w", encoding="utf-8") as f:
                f.write(code)
            hits = GATE_MOD.scan_file(p)
            got = bool(hits)
            chk(no, name + ("  ⇒ 应报" if want else "  ⇒ 应放过"),
                got == want,
                "实得=%s%s" % ("报" if got else "过",
                              ("（行 %s）" % hits[0][0]) if hits else ""))
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass

    # 射程断言：真仓库扫描面不能塌
    n = len(glob.glob(os.path.join(GATE_MOD.TOOLS, "*.py")))
    chk("Z", "真仓库扫描面 ≥ %d（防扫 0 个假绿）" % GATE_MOD.MIN_FILES,
        n >= GATE_MOD.MIN_FILES, "n=%d" % n)

    print("-" * 88)
    print("对照%s（A/B 必报 ／ C/D/E/F 必放过 ／ Z 射程）"
          % ("成立" if not FAILS else "不成立"))
    print("CTRL-FINAL finally_rmtree ok=%s" % (not FAILS))
    return OK if not FAILS else FAIL


if __name__ == "__main__":
    sys.exit(main())
