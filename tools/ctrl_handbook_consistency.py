#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_handbook_consistency.py —— check_handbook_consistency.py 的阳性对照（2026-12-15）

三段：
  ① 基线：真仓库 ⇒ 期望 rc=0（「✅ 三表一致」）。
  ② 注入：把 .rpy 树复制到 %TEMP%，注入两处错漏
       · flags.rpy 的 unlock_achievement("first_clue") 改拼错 ⇒ 期望 [A]；
       · solution_cards.rpy 加一张 drive=["H99"] 的假卡 ⇒ 期望 [B]；
     以 YYZA_CHECK_ROOT 指过去 ⇒ 期望 rc=1 且两类都点名。
  ③ 还原：临时树删除；真仓库四个关键文件 md5 不变。

⛔ 只读真仓库；注入只写 %TEMP%。退出码 0=全过｜1=对照失败。
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
CHECKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_handbook_consistency.py")
KEY_FILES = [
    os.path.join(GAME, "data", "solution_cards.rpy"),
    os.path.join(GAME, "data", "clues.rpy"),
    os.path.join(GAME, "systems", "achievement_system.rpy"),
    os.path.join(GAME, "systems", "hypothesis_system.rpy"),
]


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run(root=None):
    env = dict(os.environ)
    env.pop("YYZA_CHECK_ROOT", None)
    if root:
        env["YYZA_CHECK_ROOT"] = root
    p = subprocess.run([sys.executable, "-X", "utf8", CHECKER],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def copy_tree(dst):
    for dp, _, fs in os.walk(GAME):
        for f in fs:
            if not f.endswith(".rpy"):
                continue
            src = os.path.join(dp, f)
            rel = os.path.relpath(src, GAME)
            out = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copyfile(src, out)


def main():
    before = {p: md5(p) for p in KEY_FILES}

    rc0, out0 = run()
    ok0 = rc0 == 0 and "三表一致" in out0 and "卡 400" in out0
    print("① 基线    rc=%d  三表一致=%s  卡400=%s  %s" % (rc0, "三表一致" in out0, "卡 400" in out0, "PASS" if ok0 else "FAIL"))

    tmp = tempfile.mkdtemp(prefix="yyza_hb_")
    game = os.path.join(tmp, "game")
    copy_tree(game)

    flags = os.path.join(game, "systems", "flags.rpy")
    txt = open(flags, encoding="utf-8").read()
    if 'unlock_achievement("first_clue")' not in txt:
        print("⛔ 注入点缺失（flags.rpy 找不到 first_clue 解锁）")
        shutil.rmtree(tmp, ignore_errors=True)
        return 1
    open(flags, "w", encoding="utf-8", newline="").write(
        txt.replace('unlock_achievement("first_clue")', 'unlock_achievement("first_clueZZ")', 1))

    cards = os.path.join(game, "data", "solution_cards.rpy")
    ctxt = open(cards, encoding="utf-8").read()
    idx = ctxt.rfind("}")
    fake = ('    "U9-X1（变体）": dict(case="U9", fam="X", title="注入卡", nature="⭕ 伪解答", '
            'summary="注入", rebuttals=["注入"], drive=["H99"], layer=0, status="已实装"),\n')
    open(cards, "w", encoding="utf-8", newline="").write(ctxt[:idx] + fake + ctxt[idx:])

    rc1, out1 = run(game)
    hit_a = "[A]" in out1 and "first_clue" in out1
    hit_b = "[B]" in out1 and "H99" in out1
    ok1 = rc1 == 1 and hit_a and hit_b
    print("② 注入    rc=%d  [A]=%s  [B]=%s  %s" % (rc1, hit_a, hit_b, "PASS" if ok1 else "FAIL"))

    shutil.rmtree(tmp, ignore_errors=True)

    after = {p: md5(p) for p in KEY_FILES}
    ok2 = before == after
    print("③ 还原    真仓库 md5 %s  %s" % ("不变" if ok2 else "变了！", "PASS" if ok2 else "FAIL"))
    return 0 if (ok0 and ok1 and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())