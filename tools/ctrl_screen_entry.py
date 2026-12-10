# -*- coding: utf-8 -*-
"""tools/ctrl_screen_entry.py —— `tools/check_screen_entry.py` 的阳性对照（2026-10-29 新建）

判据 35dh④／35ek／35jg（一枪一条、互不遮蔽、正负同证）＋ 35cc（gate 必须有对照）。

═══ 它看守什么 ═══
`check_screen_entry.py` 把「屏是怎么被打开的」做成形态表（`ENTRY_FORMS`），
声称能抓到两类真 bug：
  · SE-2 `Function(open_xxx)` 里的函数没定义
  · SE-3 开屏引用的屏没定义
以及一条射程护栏：
  · 扫描面为空 ⇒ rc=2（⛔ 不是「没违规」）

⚠️ 这条器最容易死的两种方式：
  ① **形态表漏一路**（历史教训：初版只认 `ShowTransient`，连补 5 轮才凑齐）
     ⇒ 漏掉的那一路引用的屏**静默不计**，于是 SE-3 恒绿。本对照特意覆盖
     表里的**多种形态**（Show／ShowTransient／ShowMenu／show screen／call screen），
     每种各造一条「引用未定义屏」的枪 ⇒ 少覆盖哪一路，对应那枪就会假绿。
  ② **扫描面为空仍报 PASS** ⇒ 这份对照的 Z 枪专打这个。

═══ 三枪（⛔ 不碰真实工程）═══
往 OS 临时沙箱造最小工程（`--root` 注入，判据 35je）：
  A 基线：`screen foo` 已定义 ＋ `Show("foo")` 引用它 ⇒ rc=0（证明不恒红）
  B SE-3：五种开屏形态**各**引用一个未定义的屏 ⇒ 必须 rc=1 且**逐条点名**
  C SE-2：`Function(open_ghost_fn)` 而 `open_ghost_fn` 未定义 ⇒ 必须 rc=1 且点名
  Z 射程：删掉 `YYZA/game` ⇒ 必须 rc=2（⛔ 不许当 PASS）

用法：python tools/ctrl_screen_entry.py
退出码：0 ＝ 全部枪成立。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE = "check_screen_entry.py"

OK, FAIL = 0, 1
FAILS = []


def chk(no, name, cond, detail=""):
    print(("  ✅ %s %s" if cond else "  🔴 %s %s") % (no, name)
          + (("  " + detail) if detail else ""))
    if not cond:
        FAILS.append("%s %s" % (no, name))


def mkroot(tmp):
    """最小工程：一个已定义的屏 ＋ 一个已定义的函数。"""
    r = tmp / "proj"
    g = r / "YYZA" / "game"
    (g / "screens").mkdir(parents=True, exist_ok=True)
    (g / "systems").mkdir(parents=True, exist_ok=True)
    (g / "screens" / "base.rpy").write_text(
        "screen foo():\n    pass\n"
        "screen bar():\n    pass\n", encoding="utf-8")
    (g / "systems" / "ops.rpy").write_text(
        "def open_baz():\n    pass\n", encoding="utf-8")
    return r, g


def run_gate(root):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"   # 判据 35hk：spawn 子进程必须显式 UTF-8
    env["PYTHONUTF8"] = "1"
    p = subprocess.run([sys.executable, str(ROOT / "tools" / GATE), "--root", str(root)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=180, env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    tmp = Path(tempfile.mkdtemp(prefix="ctrl_screen_entry_"))
    try:
        root, game = mkroot(tmp)
        print("=" * 88)
        print("阳性对照（自建沙箱）：%s" % GATE)
        print("=" * 88)

        # ── A 基线：已定义的屏被正常打开 ⇒ rc=0 ─────────────
        (game / "script_a.rpy").write_text(
            'init python:\n    pass\nlabel start:\n    $ renpy.show_screen("foo")\n    return\n',
            encoding="utf-8")
        rc, out = run_gate(root)
        chk("A", "基线（foo 已定义并 Show）⇒ rc=0", rc == 0, "rc=%d" % rc)

        # ── B SE-3：五种开屏形态各引用一个未定义屏 ─────────
        #    🔴 每种形态单独一行、各自一个假屏名 —— 少覆盖哪一路，对应点名就缺
        forms = [
            ('Show("ghost_show")', "ghost_show"),
            ('ShowTransient("ghost_transient")', "ghost_transient"),
            ('ShowMenu("ghost_menu")', "ghost_menu"),
            ('renpy.call_screen("ghost_callscreen")', "ghost_callscreen"),
            ('renpy.show_screen("ghost_showscreen")', "ghost_showscreen"),
        ]
        body = "\n".join("    $ %s" % f for f, _ in forms)
        (game / "script_b.rpy").write_text(
            "label start:\n%s\n    return\n" % body, encoding="utf-8")
        rc, out = run_gate(root)
        named = [n for _, n in forms if n in out]
        chk("B", "五种开屏形态各引用未定义屏 ⇒ rc=1 且逐条点名",
            rc == 1 and len(named) == len(forms),
            "rc=%d ｜ 点名 %d/%d：%s" % (rc, len(named), len(forms),
                                       ",".join(n for _, n in forms if n not in out) or "全中"))

        # ── C SE-2：Function(open_ghost_fn) 而函数未定义 ────
        (game / "script_b.rpy").unlink()
        (game / "script_c.rpy").write_text(
            'screen foo():\n    textbutton "x" action Function(open_ghost_fn)\n',
            encoding="utf-8")
        rc, out = run_gate(root)
        chk("C", "Function(open_ghost_fn) 未定义 ⇒ rc=1 且点名",
            rc == 1 and "open_ghost_fn" in out, "rc=%d" % rc)

        # ── Z 射程：删掉 YYZA/game ⇒ rc=2（⛔ 不许当 PASS）────
        #    ⚠️ 桌面端 audit hook 会拦目录删除 ⇒ 改用「改名」也不行（同样被拦），
        #       故这里把 GAME 指到一个**不存在的 root**（纯路径参数，零文件系统操作）。
        ghost_root = tmp / "nonexistent_project"
        rc, out = run_gate(ghost_root)
        chk("Z", "扫描面不存在 ⇒ rc=2（⛔ 不是 PASS）", rc == 2, "rc=%d" % rc)

        print("-" * 88)
        print("对照%s（A 基线绿 ／ B 形态全覆盖 ／ C 函数点名 ／ Z 射程塌陷）"
              % ("成立" if not FAILS else "不成立"))
        print("CTRL-FINAL screen_entry ok=%s" % (not FAILS))
        return OK if not FAILS else FAIL
    finally:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
            if tmp.is_dir() and any(tmp.iterdir()):
                print("ℹ️ 沙箱未完全清空（guard 拦截，允许残留）：%s" % tmp)
        except Exception as _e:      # noqa: BLE001
            print("ℹ️ 沙箱清理被拦（%s）⇒ 残留 %s（⛔ 不影响对照结论）"
                  % (type(_e).__name__, tmp))


if __name__ == "__main__":
    sys.exit(main())
