#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_encoding_guard.py —— `check_encoding_guard.py` 的**阳性对照**（判据 35dh④）

要证明的事：`check_encoding_guard.py` 不是「恒绿门禁」，它**在真的违例上会红**。

做法（沙箱式，⛔ 不碰真实仓库）：
  1. 造一个临时目录 `<tmp>/tools/`，注入 8 个**真人踩过的**违例 ＋ 6 个合规件：
       bad_order.py   护栏块排在 `import sys` **之前**（＝2026-10-13 实测 31 个工具报废的形态）
       bad_print.py   print 里含 `✅`（GBK 编不出）**无护栏**
       late_guard.py  有护栏，但在**首个非 GBK print 之后** ⇒ 护栏没生效
       fake_guard_comment.py   护栏只写在**注释**里 ⇒ 仍须点名（2026-10-14 审计反例）
       fake_guard_docstring.py 护栏只写在 **docstring** 里 ⇒ 仍须点名（同上）
       bad_child_env.py   spawn python 却**没给子进程 UTF-8 环境** ⇒ 核 D 须点名（2026-10-14 加）
       bad_parent_decode.py  子进程已 UTF-8 但父端 `text=True` 无 `encoding=` ⇒ 核 E 须点名
                             （2026-10-14 加：核 D 判它合规，核 E 才是补这一刀的那一核）
       bad_dir.py（**目录**，不是文件）⇒ 验证 `open()` 的 OSError 兜底：⛔ 不得抛 traceback
       good.py        `import sys` → 护栏 → print `✅`（合规，⛔ 不得被点名）
       safe_file_write.py   `open(..., encoding="utf-8")` 后 write `✅`（合规，⛔ 不得被点名）
       local_import_ok.py   函数内 `import sys` ＋ 函数内护栏（合规，⛔ 不得被点名）
       ok_child_env.py      模块级 `os.environ.setdefault("PYTHONIOENCODING", …)` 后再 spawn（合规）
       ok_env_kwarg.py      spawn 时逐调用传 `env=dict(os.environ, PYTHONIOENCODING=…)`（合规）
       ok_parent_decode.py  父端显式 `encoding="utf-8", errors="replace"`（合规）
  2. `python tools/check_encoding_guard.py --root <tmp>` ⇒ 期望 **rc≠0**，且 8 个违例
     **逐一被点名**、6 个合规件 **不被点名**（防「一红就把整目录全点名」的假对照），
     且输出里 ⛔ **不得出现 `Traceback`**（OSError 兜底生效的反证）。
  3. `python tools/check_encoding_guard.py`（真实仓库）⇒ 期望 **rc=0**（回归基线）。

退出码：0＝对照成立 ｜ 1＝对照失败
"""
import os
import shutil
import subprocess
import sys
import tempfile
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

# ⚠️ 护栏必须先于任何非 GBK print（本文件会 print ✅ ⇒ 自己也要合规）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, "tools", "check_encoding_guard.py")

_BAD_ORDER = (
    "# 护栏块排在 import sys 之前 ⇒ 一 import 就 NameError\n"
    'if hasattr(sys.stdout, "reconfigure"):\n'
    '    sys.stdout.reconfigure(encoding="utf-8")\n'
    "\n"
    "import sys\n"
    "print('ok')\n"
)
_BAD_PRINT = (
    "import sys\n"
    "print('\\u2705 该字符 GBK 编不出，且本文件无护栏')\n"
)
_LATE_GUARD = (
    "import sys\n"
    "print('\\u274c 首个非 GBK print（护栏还在此行之后）')\n"
    'if hasattr(sys.stdout, "reconfigure"):\n'
    '    sys.stdout.reconfigure(encoding="utf-8")\n'
)
_GOOD = (
    "import sys\n"
    'if hasattr(sys.stdout, "reconfigure"):\n'
    '    sys.stdout.reconfigure(encoding="utf-8")\n'
    "print('\\u2705 合规件')\n"
)
# ⚠️ 2026-10-14 审计反例 1：护栏只写在**注释**里 ⇒ 仍须点名（旧实现会被骗绿）
_FAKE_COMMENT = (
    "import sys\n"
    '# sys.stdout.reconfigure(encoding="utf-8")  # 只是注释里提一句\n'
    "print('\\u2705 假护栏：注释里写了一行，实际没生效')\n"
)
# ⚠️ 反例 2：护栏只写在 **docstring** 里 ⇒ 仍须点名
_FAKE_DOCSTRING = (
    '"""须写 sys.stdout.reconfigure(encoding=\\"utf-8\\") 才能打 emoji"""\n'
    "print('\\u274c 假护栏：docstring 里提了一句')\n"
)
# ⚠️ 反例 3（防假阳性）：写「显式 encoding 的文件」⛔ 不是 stdout 违例
_SAFE_WRITE = (
    "import sys\n"
    'f = open("out.txt", "w", encoding="utf-8")\n'
    "f.write('\\u2705 写进显式 utf-8 的文件，与 locale 无关')\n"
    "print('plain ascii')\n"
)
# ⚠️ 反例 4（防假阳性）：函数内 `import sys` ＋ 函数内护栏 ＝ 合法
_LOCAL_IMPORT = (
    "def main():\n"
    "    import sys\n"
    '    sys.stdout.reconfigure(encoding="utf-8")\n'
    "    print('\\u2705 函数内护栏')\n"
    "\n"
    "main()\n"
)
_BAD_LIST = ("bad_order.py", "bad_print.py", "late_guard.py",
             "fake_guard_comment.py", "fake_guard_docstring.py",
             "bad_child_env.py", "bad_parent_decode.py", "bad_dir.py")
_OK_LIST = ("good.py", "safe_file_write.py", "local_import_ok.py",
            "ok_child_env.py", "ok_env_kwarg.py", "ok_parent_decode.py")

# ⚠️ 2026-10-14 核 D 反例：spawn python 却**没给子进程 UTF-8 环境**
#    （父进程的 encoding= 只影响父端解码，⛔ 不改子进程 stdout 编码 ⇒ 子进程仍会 GBK 自崩）
_BAD_CHILD_ENV = (
    "import os\n"
    "import subprocess\n"
    "import sys\n"
    "print('plain ascii')\n"
    "subprocess.run([sys.executable, 'x.py'], capture_output=True)\n"
)
# ✅ 核 D 正例 1：模块级给整个进程立环境（`os.environ` 改动会被子进程继承）
_OK_CHILD_ENV = (
    "import os\n"
    "import subprocess\n"
    "import sys\n"
    "os.environ.setdefault('PYTHONIOENCODING', 'utf-8')\n"
    "print('plain ascii')\n"
    "subprocess.run([sys.executable, 'x.py'], capture_output=True)\n"
)
# ✅ 核 D 正例 2：逐调用传 `env=`（只对这一次 spawn 生效）
_OK_ENV_KWARG = (
    "import os\n"
    "import subprocess\n"
    "import sys\n"
    "print('plain ascii')\n"
    "subprocess.run([sys.executable, 'x.py'], capture_output=True,\n"
    "               env=dict(os.environ, PYTHONIOENCODING='utf-8'))\n"
)
# ⚠️ 2026-10-14 核 E 反例：模块级已把**子进程**设为 UTF-8，但父端 `text=True` 不给
#    `encoding=` ⇒ 父进程按 locale(cp936) 解码子进程的 UTF-8 输出 ⇒ mojibake／解码崩。
#    （核 D 判它「子进程环境已合规」，核 E 必须补上这一刀）
_BAD_PARENT_DECODE = (
    "import os\n"
    "import subprocess\n"
    "import sys\n"
    "os.environ.setdefault('PYTHONIOENCODING', 'utf-8')\n"
    "r = subprocess.run([sys.executable, 'x.py'], capture_output=True, text=True)\n"
    "print('plain ascii')\n"
)
# ✅ 核 E 正例：父端显式 `encoding=`（合规，⛔ 不得被点名）
_OK_PARENT_DECODE = (
    "import os\n"
    "import subprocess\n"
    "import sys\n"
    "os.environ.setdefault('PYTHONIOENCODING', 'utf-8')\n"
    "r = subprocess.run([sys.executable, 'x.py'], capture_output=True, text=True,\n"
    "                   encoding='utf-8', errors='replace')\n"
    "print('plain ascii')\n"
)


def build_sandbox(root):
    tools = os.path.join(root, "tools")
    os.makedirs(tools)
    for name, body in (("bad_order.py", _BAD_ORDER),
                       ("bad_print.py", _BAD_PRINT),
                       ("late_guard.py", _LATE_GUARD),
                       ("good.py", _GOOD),
                       ("fake_guard_comment.py", _FAKE_COMMENT),
                       ("fake_guard_docstring.py", _FAKE_DOCSTRING),
                       ("safe_file_write.py", _SAFE_WRITE),
                       ("local_import_ok.py", _LOCAL_IMPORT),
                       ("bad_child_env.py", _BAD_CHILD_ENV),
                       ("ok_child_env.py", _OK_CHILD_ENV),
                       ("ok_env_kwarg.py", _OK_ENV_KWARG),
                       ("bad_parent_decode.py", _BAD_PARENT_DECODE),
                       ("ok_parent_decode.py", _OK_PARENT_DECODE)):
        with open(os.path.join(tools, name), "w", encoding="utf-8") as f:
            f.write(body)
    # 🔴 OSError 兜底用例：造一个**名字以 .py 结尾的目录** ⇒ 门禁 `open()` 必抛
    #    IsADirectoryError。旧实现没兜 ⇒ traceback（被 run_checks.py 判 CRASH ＝假红）；
    #    新实现须把它当**违例**点名，且输出里 ⛔ 不得出现 `Traceback`。
    bad_dir = os.path.join(tools, "bad_dir.py")
    os.makedirs(bad_dir)
    with open(os.path.join(bad_dir, "inner.py"), "w", encoding="utf-8") as f:
        f.write("import sys\n")
    with open(os.path.join(tools, "checkers.json"), "w", encoding="utf-8") as f:
        f.write('{"checkers": [{"file": "bad_print.py"},'
                ' {"file": "late_guard.py"}, {"file": "good.py"},'
                ' {"file": "fake_guard_comment.py"},'
                ' {"file": "fake_guard_docstring.py"},'
                ' {"file": "safe_file_write.py"},'
                ' {"file": "local_import_ok.py"},'
                ' {"file": "bad_child_env.py"},'
                ' {"file": "ok_child_env.py"},'
                ' {"file": "ok_env_kwarg.py"},'
                ' {"file": "bad_parent_decode.py"},'
                ' {"file": "ok_parent_decode.py"}]}')
    return tools


def run_gate(*extra):
    r = subprocess.run([sys.executable, GATE] + list(extra),
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    fails = []
    tmp = tempfile.mkdtemp(prefix="ctrl_encguard_")
    try:
        build_sandbox(tmp)
        rc_bad, out_bad = run_gate("--root", tmp)

        # ① 沙箱必须红
        if rc_bad == 0:
            fails.append("沙箱含 %d 个注入违例，但 check_encoding_guard.py rc=0 ⇒ 门禁恒绿（无效）"
                         % len(_BAD_LIST))
        # ② 违例必须逐一被点名
        for name in _BAD_LIST:
            if name not in out_bad:
                fails.append("注入违例 %s 未被点名 ⇒ 该核形同虚设" % name)
        # ③ 合规件不得被点名（防「一红全红」的假对照 ＋ 防假阳性）
        for name in _OK_LIST:
            if name in out_bad:
                fails.append("合规件 %s 被误点名 ⇒ 门禁误报" % name)
        # ④ 🔴 OSError 兜底反证：`bad_dir.py/`（目录）不得把门禁打成 traceback
        if "Traceback" in out_bad:
            fails.append("沙箱含「名为 *.py 的目录」，门禁抛 traceback ⇒ OSError 兜底失效")

        # ④ 真实仓库基线必须绿
        rc_ok, out_ok = run_gate()
        if rc_ok != 0:
            fails.append("真实仓库 rc=%d（基线应为 0）" % rc_ok)

        print("=" * 92)
        print("阳性对照 ctrl_encoding_guard.py → check_encoding_guard.py")
        print("=" * 92)
        print("  ① 沙箱（%d 个注入违例）      rc=%d  （期望 ≠0）" % (len(_BAD_LIST), rc_bad))
        print("  ② 违例逐一被点名            %s" % "、".join(
            n for n in _BAD_LIST if n in out_bad))
        for nm in _OK_LIST:
            print("  ③ 合规件 %-20s %s" % (nm, "未被点名（正确）" if nm not in out_bad else "🔴被误点名"))
        print("  ④ 真实仓库基线              rc=%d  （期望 0）" % rc_ok)
        print()
        print("  —— 沙箱实跑输出（证据）——")
        for line in out_bad.strip().splitlines():
            print("    | " + line)
        if rc_ok != 0:
            print("  —— 真实仓库输出 ——")
            for line in out_ok.strip().splitlines():
                print("    | " + line)
        print()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if fails:
        print("🔴 阳性对照失败：")
        for f in fails:
            print("     - %s" % f)
        print("阳性对照总结：FAIL（%d 项）" % len(fails))
        return 1
    print("✅ 阳性对照成立：门禁在注入违例上红（且逐一点名）、在合规件与真实仓库上绿。")
    print("阳性对照总结：PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
