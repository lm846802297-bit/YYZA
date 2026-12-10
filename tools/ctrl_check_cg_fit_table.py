#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_check_cg_fit_table.py —— `check_cg_fit_table.py` 的阳性对照（2026-10-27）

判据（AGENTS 35gb / game-bug-hunt）：**新检查器必须自带阳性对照**——
否则「跑出 0 违规」只证明它没崩，不证明它会报警。

本对照在临时目录里造一套最小夹具（真 `images/cg/*.png` ＋ 真 `declare_cg_frame`
语句），逐条断言「该报的报、不该报的不报、量不到就 rc=2」。

跑法：`python tools/ctrl_check_cg_fit_table.py`
"""
import os
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_cg_fit_table.py")
PY = sys.executable


def make_img(path, size):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGB", size, (30, 20, 15)).save(path)


def build(tmp, images, decls):
    """images: {cid: (w, h)}；decls: [(cid, slot_w or None)] ⇒ 返回 game 根。"""
    game = os.path.join(tmp, "game")
    for cid, size in images.items():
        make_img(os.path.join(game, "images", "cg", cid + ".jpg"), size)
    os.makedirs(os.path.join(game, "script"), exist_ok=True)
    lines = ["# fixture", "init python:"]
    for cid, sw in decls:
        extra = ", slot_w=%d" % sw if sw else ""
        lines.append('    declare_cg_frame("%s", "frame_%s", variant="crimson"%s)'
                     % (cid, cid, extra))
    with open(os.path.join(game, "script", "fixture.rpy"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return game


def run(game):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([PY, CHECKER, "--root", game], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    ok = 0
    fail = []
    tmp = tempfile.mkdtemp(prefix="ctrl_cgfit_")
    try:
        # ① 快照一致 ⇒ 通过
        g = build(os.path.join(tmp, "a"), {"cg_makkato_chapel": (933, 1400), "cg_nohu_kiss": (1328, 1776)},
                  [("cg_makkato_chapel", None), ("cg_nohu_kiss", None)])
        rc, out = run(g)
        if rc == 0 and "✅" in out:
            ok += 1
        else:
            fail.append("① 快照一致未通过 rc=%s out=%r" % (rc, out[-300:]))

        # ② 快照漂移 ⇒ rc=1 且点名「源图尺寸变了」
        g = build(os.path.join(tmp, "b"), {"cg_makkato_chapel": (800, 1400)}, [("cg_makkato_chapel", None)])
        rc, out = run(g)
        if rc == 1 and "源图尺寸变了" in out:
            ok += 1
        else:
            fail.append("② 快照漂移未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ③ 整槽压扁 > 2%（方图 1080×1080 → fit_w 1080 挤进 810）⇒ rc=1
        g = build(os.path.join(tmp, "c"), {"cg_square_test": (1080, 1080)}, [("cg_square_test", None)])
        rc, out = run(g)
        if rc == 1 and "整槽压到 810" in out:
            ok += 1
        else:
            fail.append("③ 整槽压扁未抓到 rc=%s out=%r" % (rc, out[-300:]))

        # ④ slot_w<810 且 fit_w>slot_w ⇒ 等比缩成小画，**不报**（很容易误报的一条）
        g = build(os.path.join(tmp, "d"), {"cg_wide_test": (1080, 1080)}, [("cg_wide_test", 700)])
        rc, out = run(g)
        if rc == 0 and "违规：" not in out and "❌" not in out:
            ok += 1
        else:
            fail.append("④ slot_w 等比缩被误报 rc=%s out=%r" % (rc, out[-300:]))

        # ⑤ 冗余声明 ⇒ rc=0 但必须给出「声明冗余」警告
        g = build(os.path.join(tmp, "e"), {"cg_narrow_test": (933, 1400)}, [("cg_narrow_test", 800)])
        rc, out = run(g)
        if rc == 0 and "声明冗余" in out:
            ok += 1
        else:
            fail.append("⑤ 冗余声明未提示 rc=%s out=%r" % (rc, out[-300:]))

        # ⑥ 占位 id（cg_xxx）必须被跳过，不能变成盲区
        g = build(os.path.join(tmp, "f"), {"cg_xxx": (100, 100)}, [("cg_xxx", None)])
        rc, out = run(g)
        if "cg_xxx" not in out:
            ok += 1
        else:
            fail.append("⑥ 占位 id 未被跳过 out=%r" % (out[-300:],))

        # ⑦ 真 id 缺源图 ⇒ rc=2 盲区（⛔ 不许假装通过）
        g = build(os.path.join(tmp, "g"), {"cg_present": (933, 1400)},
                  [("cg_present", None), ("cg_missing_src", None)])
        rc, out = run(g)
        if rc == 2 and "cg_missing_src" in out:
            ok += 1
        else:
            fail.append("⑦ 缺源图未报盲区 rc=%s out=%r" % (rc, out[-300:]))

        # ⑧ 一个 declare 都没有 ⇒ rc=2（防止路径错时静默通过）
        game = os.path.join(tmp, "h", "game")
        os.makedirs(os.path.join(game, "script"), exist_ok=True)
        with open(os.path.join(game, "script", "empty.rpy"), "w", encoding="utf-8") as f:
            f.write("# nothing\n")
        rc, out = run(game)
        if rc == 2:
            ok += 1
        else:
            fail.append("⑧ 空声明未报盲区 rc=%s out=%r" % (rc, out[-300:]))
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    total = 8
    for f in fail:
        print("❌ " + f)
    print("=" * 60)
    if ok == total:
        print("✅ 阳性对照全部通过（%d/%d）" % (ok, total))
        return 0
    print("❌ 阳性对照未通过 %d/%d" % (ok, total))
    return 1


if __name__ == "__main__":
    sys.exit(main())
