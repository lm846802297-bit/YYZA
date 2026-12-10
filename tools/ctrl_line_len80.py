#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/ctrl_line_len80.py —— check_line_len80.py 的阳性对照（判据 35u／35dh④）

## 干什么

在临时沙箱里造三件事，证明 check_line_len80.py **红得起来、也绿得下去**：

    ① 恰好 80 字的台词           ⇒ 期望 rc=0（边界不误伤）
    ② 81 字的台词                ⇒ 期望 rc=1（越过 1 字即红）
    ③ 90 字但带 `# L80-OK: 理由` ⇒ 期望 rc=0（例外机制生效）

另外核一件事：`text "…"` 这类 screen 文本（哪怕 100 字）**不得**被判违规
（否则每个界面的长文案都会被假红——判据 35gw 的反向自检）。

## 用法

    python tools/ctrl_line_len80.py

输出：`✅/❌` 逐项，末行 `RESULT: PASS|FAIL`；退出码 0 通过 / 1 对照失败。
⛔ 只写临时目录，绝不碰工作区。
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import os
import subprocess
import tempfile
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
CHECKER = HERE / "check_line_len80.py"

C80 = "这" * 80
C81 = "这" * 81
C90 = "这" * 90


def build(root):
    """造两棵互不嵌套的树：clean（应绿）／dirty（应红）。"""
    clean = root / "clean"
    script = clean / "script"
    script.mkdir(parents=True, exist_ok=True)
    (script / "a_clean.rpy").write_text(
        "label start:\n"
        f'    narrator "{C80}"\n'
        f'    kisarazu "{C90}"  # L80-OK: 对照用豁免\n'
        '    screen demo():\n'
        f'        text "{C90}"\n',
        encoding="utf-8", newline="\n",
    )
    dirty = root / "dirty"
    dscript = dirty / "script"
    dscript.mkdir(parents=True, exist_ok=True)
    (dscript / "b_bad.rpy").write_text(
        "label start:\n"
        f'    narrator "{C81}"\n',
        encoding="utf-8", newline="\n",
    )
    return clean, dirty


def run(root):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    return proc.returncode, proc.stdout


def main():
    print("=" * 68)
    print("ctrl_line_len80.py ｜ check_line_len80 阳性对照")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="ctrl_l80_"))
    clean, dirty = build(tmp)
    ok = True

    rc, out = run(clean)
    if rc == 0:
        print("  ✅ ① 80 字边界 + 90 字豁免 + screen 长文本 ⇒ rc=0")
    else:
        ok = False
        print(f"  ❌ ① 期望 rc=0，实得 rc={rc}")
        print(out)

    rc, out = run(dirty)
    if rc == 1 and "b_bad.rpy" in out:
        print("  ✅ ② 81 字 ⇒ rc=1 且点名 b_bad.rpy")
    else:
        ok = False
        print(f"  ❌ ② 期望 rc=1 且点名，实得 rc={rc}")
        print(out)

    rc, out = run(clean)
    if "豁免 1 条" in out:
        print("  ✅ ③ 豁免计数被显式披露（判据 35gw）")
    else:
        ok = False
        print("  ❌ ③ 豁免未在汇总里计数")
        print(out)

    print("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
