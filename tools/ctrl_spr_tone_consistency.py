#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_spr_tone_consistency.py —— `tools/check_spr_tone_consistency.py` 的**沙箱阳性对照**
（判据 35pe「升 gate 前先跑元门禁：约定 check_x.py → ctrl_x.py」／35fw「检查器必须证明自己能红」）

⭐ 为什么需要：亮度一致性门禁原本是 screen 级（阈值 3 有人工判断空间，怕恒红）。
   2026-10-24 把全库 20 组对齐到 0 超阈值、并清空 MEDIAN_GROUPS 之后，具备了升 gate 的条件。
   按 35pe，升 gate 前必须有对照件证明它**能红**，否则可能是个恒绿的摆设（35pd）。

注入方式（沙箱内，⛔ 不碰真实工程文件）：
   把某个组的一张表情差分**整体提亮**（L 通道 +25），模拟「AI 生成漂移」的典型形态。
   ⇒ 该组相对 01 的最大偏离从 ~0 跳到 ~25 ⇒ 远大于阈值 3 ⇒ 门禁必须判红（rc 1）。

预期命中（按输出文本子串判定，判据 35es②）：
    "超阈值"（汇总行）＋ 被注入组的目录名

用法：python tools/ctrl_spr_tone_consistency.py
      退出码：0＝对照成立（门禁被注入后判红且基线判绿）／1＝抓不到
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import cv2
import numpy as np
from PIL import Image
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(WS, "tools", "check_spr_tone_consistency.py")
# 选一个已一致的组作注入靶（静马 33/33 全组 0.0 偏离，最干净）
TARGET_GROUP = os.path.join(WS, "美术", "透明底人物立绘", "本轮成果_静马_堀井", "今镜静马", "表情差分")
TARGET_FILE = "02_嗤笑_去背.png"


def brighten(path, delta=25):
    a = np.array(Image.open(path).convert("RGBA"))
    lab = cv2.cvtColor(a[:, :, :3][:, :, ::-1], cv2.COLOR_BGR2LAB)
    L = lab[:, :, 0].astype(np.float32)
    m = a[:, :, 3] >= 250
    L[m] = np.clip(L[m] + delta, 0, 255)
    lab[:, :, 0] = L.astype(np.uint8)
    out = a.copy()
    out[:, :, :3] = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)[:, :, ::-1]
    Image.fromarray(out, "RGBA").save(path, "PNG")


def run_gate(gate_path):
    """spawn 门禁子进程。🔴 必须显式给 UTF-8 环境（check_encoding_guard 核 D）：
    否则子进程 stdout 落 GBK，它自己 print 非 GBK 字符就 UnicodeEncodeError。"""
    import subprocess
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    r = subprocess.run([sys.executable, gate_path], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900, env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    if not os.path.exists(TARGET_GROUP):
        print("❌ 对照靶组不存在：%s" % TARGET_GROUP)
        return 1
    src = os.path.join(TARGET_GROUP, TARGET_FILE)
    if not os.path.exists(src):
        print("❌ 对照靶文件不存在：%s" % src)
        return 1

    tmp = tempfile.mkdtemp(prefix="ctrl_tone_")
    ok = False
    try:
        # 1) 基线：沙箱副本未注入 ⇒ 必须 rc=0
        base_dir = os.path.join(tmp, "base")
        os.makedirs(base_dir)
        for fn in os.listdir(TARGET_GROUP):
            if fn.endswith(".png") and ".bak" not in fn:
                shutil.copy2(os.path.join(TARGET_GROUP, fn), os.path.join(base_dir, fn))

        # 2) 注入：把靶文件提亮
        mut_dir = os.path.join(tmp, "mut")
        shutil.copytree(base_dir, mut_dir)
        brighten(os.path.join(mut_dir, TARGET_FILE), 25)

        # 3) 跑门禁：把门禁的 ART 指到沙箱（复制门禁并改写 ART 常量）
        gate_copy = os.path.join(tmp, "gate.py")
        src_txt = open(GATE, encoding="utf-8").read()
        # 让门禁把沙箱目录当作「全库」：ART 指向 tmp，并把组目录放成 expected 结构
        #   简化：直接把 ART 换成 base_dir 的父级，并让 find_groups 找它自己的子目录
        for tag, sub in (("BASE", base_dir), ("MUT", mut_dir)):
            d = os.path.join(tmp, tag + "_root")
            os.makedirs(d, exist_ok=True)
            # 造出「角色/表情差分」两层结构，与 find_groups 的 os.walk 兼容
            dst = os.path.join(d, "Grp", "表情差分")
            if os.path.isdir(dst):
                cleanup_safe(dst)
            shutil.copytree(sub, dst)
        for tag in ("BASE", "MUT"):
            g = os.path.join(tmp, "gate_%s.py" % tag)
            txt = src_txt.replace(
                'ART = os.path.join(WS, "美术", "透明底人物立绘")',
                'ART = %r' % os.path.join(tmp, tag + "_root"))
            open(g, "w", encoding="utf-8", newline="\n").write(txt)

        rc_base, out_base = run_gate(os.path.join(tmp, "gate_BASE.py"))
        rc_mut, out_mut = run_gate(os.path.join(tmp, "gate_MUT.py"))

        print("=" * 80)
        print("基线（未注入）：rc=%d" % rc_base)
        print(out_base.strip().split("\n")[-1] if out_base.strip() else "(空)")
        print("-" * 80)
        print("注入（%s 提亮 +25）：rc=%d" % (TARGET_FILE, rc_mut))
        tail = [l for l in out_mut.strip().split("\n") if "超阈值" in l or "❌" in l]
        for l in tail[-4:]:
            print(l)
        print("=" * 80)

        ok = (rc_base == 0) and (rc_mut == 1) and ("超阈值 1" in out_mut or "❌" in out_mut)
        if ok:
            print("✅ 对照成立：基线 rc=0（绿）／注入后 rc=1（红）⇒ 门禁有牙")
            return 0
        print("❌ 对照不成立：基线 rc=%d 注入 rc=%d ⇒ 门禁可能恒绿或恒红" % (rc_base, rc_mut))
        return 1
    finally:
        cleanup_safe(tmp)


if __name__ == "__main__":
    sys.exit(main())
