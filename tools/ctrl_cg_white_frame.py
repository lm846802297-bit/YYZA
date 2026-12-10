#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_cg_white_frame.py —— `check_cg_white_frame.py` 的**沙箱对照**
（判据 35pe「升 gate 前先跑元门禁」／35fw「检查器必须证明自己能红」）

做法（沙箱内，⛔ 不碰真实工程文件）：
   门禁的 `cg_dir()` 被替换成指向沙箱目录。造两个独立沙箱：
   · cg_good/：只放 1 张正常场景 CG（四边场景色，非白框）⇒ 门禁须 rc=0（绿）
   · cg_bad/ ：只放 1 张「四周纯白框」CG（外圈 12% 纯白边）⇒ 门禁须 rc=1（红）
   另测「单边近白但非 4 边」的合法场景（两侧白墙）⇒ 须 rc=0（不误判）。
   三者成立 ⇒ 判据有牙且无假阳。
"""
import os
import shutil
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import numpy as np
from PIL import Image

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE_SRC = os.path.join(WS, "tools", "check_cg_white_frame.py")


def run_gate(path):
    import subprocess
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    r = subprocess.run([sys.executable, path, "--bare"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300, env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def make_gate(tmp, cg_root, name):
    txt = open(GATE_SRC, encoding="utf-8").read()
    anchor = 'def cg_dir():\n    return os.path.join(WS, "YYZA", "game", "images", "cg")'
    if anchor not in txt:
        raise RuntimeError("在 %s 定位不到 cg_dir()，对照无法建立" % GATE_SRC)
    txt = txt.replace(anchor, "def cg_dir():\n    return %r" % cg_root)
    p = os.path.join(tmp, name)
    open(p, "w", encoding="utf-8", newline="\n").write(txt)
    return p


def save(cg_root, name, arr):
    os.makedirs(cg_root, exist_ok=True)
    Image.fromarray(arr, "RGB").save(os.path.join(cg_root, name), "JPEG",
                                     quality=95)


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_cgwf_")
    results = []
    try:
        # ① 正常场景：四边场景色
        cg_good = os.path.join(tmp, "cg_good")
        good = np.full((1080, 1920, 3), 60, dtype="uint8")
        good[300:780, 400:1500] = 200
        save(cg_good, "cg_good_scene.jpg", good)

        # ② 四周纯白框：外圈 12% 纯白(255)
        cg_bad = os.path.join(tmp, "cg_bad")
        bad = np.full((1080, 1920, 3), 255, dtype="uint8")
        bw = int(round(min(1080, 1920) * 0.12))
        bad[bw:1080 - bw, bw:1920 - bw] = 120
        save(cg_bad, "cg_bad_frame.jpg", bad)

        # ③ 合法单边：两侧白墙(left/right 255)、上下场景色(非白)
        cg_side = os.path.join(tmp, "cg_side")
        side = np.full((1080, 1920, 3), 80, dtype="uint8")
        side[:, 0:300] = 255
        side[:, -300:] = 255
        save(cg_side, "cg_side_wall.jpg", side)

        g1 = make_gate(tmp, cg_good, "gate_good.py")
        g2 = make_gate(tmp, cg_bad, "gate_bad.py")
        g3 = make_gate(tmp, cg_side, "gate_side.py")

        rc1, out1 = run_gate(g1)
        rc2, out2 = run_gate(g2)
        rc3, out3 = run_gate(g3)

        print("=" * 74)
        print("① 正常场景      rc=%d（期望 0）" % rc1)
        print("② 四周白框      rc=%d（期望 1）  %s" % (rc2, out2.strip().split("\n")[-1]))
        print("③ 两侧白墙(合法) rc=%d（期望 0，不误判）" % rc3)
        print("=" * 74)

        ok = (rc1 == 0) and (rc2 == 1) and (rc3 == 0)
        if ok:
            print("✅ 对照成立：正常绿／白框红／单边白不判 ⇒ 判据有牙且 0 假阳")
            return 0
        print("❌ 对照不成立：rc=(%d,%d,%d) 期望 (0,1,0)" % (rc1, rc2, rc3))
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
