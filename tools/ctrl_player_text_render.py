#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_player_text_render.py —— check_player_text_render.py 的阳性对照（2026-12-14）

三段：
  ① 基线：真卡库 ⇒ 期望 rc=0（零候选）。
  ② 注入：临时卡库里塞一条 `（的残句）` ⇒ 期望 rc=1 且输出含「括号残句」。
  ③ 还原：临时文件删除，真卡库 md5 不变。

⛔ 只读真卡库；注入只写 %TEMP%。退出码 0=全过｜1=对照失败。
"""
import hashlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CHECKER = Path(__file__).with_name("check_player_text_render.py")
CARDS = ROOT / "YYZA" / "game" / "data" / "solution_cards.rpy"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cards_path=None):
    env = dict(os.environ)
    if cards_path:
        env["PTR_CARDS"] = str(cards_path)
    p = subprocess.run([sys.executable, "-X", "utf8", str(CHECKER)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    before = md5(CARDS)
    rc0, out0 = run()
    ok0 = (rc0 == 0 and "零候选" in out0)
    print("① 基线    rc=%d  零候选=%s  %s" % (rc0, "零候选" in out0, "PASS" if ok0 else "FAIL"))

    src = io.open(CARDS, encoding="utf-8").read()
    marker = "SOLUTION_CARDS = {"
    if marker not in src:
        print("⛔ 注入点缺失（找不到 %r）" % marker)
        return 1
    bad = '    "ZZ-X1": dict(case="U1", title="。残句测试", summary="TODO 占位测试", rebuttals=["。残句"], drive=[], layer=0, status="已实装"),\n'
    injected = src.replace(marker, marker + "\n" + bad, 1)

    tmp = Path(tempfile.mkdtemp(prefix="yyza_ptr_")) / "solution_cards.rpy"
    tmp.write_text(injected, encoding="utf-8")
    rc1, out1 = run(tmp)
    ok1 = (rc1 == 1 and ("行首标点" in out1 or "英文占位" in out1) and "ZZ-X1" in out1)
    print("② 注入    rc=%d  命中残句/占位=%s  命中卡号=%s  %s"
          % (rc1, ("行首标点" in out1 or "英文占位" in out1), "ZZ-X1" in out1, "PASS" if ok1 else "FAIL"))
    try:
        tmp.unlink()
        tmp.parent.rmdir()
    except OSError:
        pass

    after = md5(CARDS)
    ok2 = before == after
    print("③ 还原    真卡库 md5 %s  %s" % ("不变" if ok2 else "变了！", "PASS" if ok2 else "FAIL"))
    return 0 if (ok0 and ok1 and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())