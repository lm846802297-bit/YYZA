#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：check_nohu_map_icons.py 门禁（《鸦》地图屏节点图标 ↔ 地点表）。

差分式（判据 35ft）：每一注入＝独立沙箱，基线在沙箱内即时取，⛔ 不写死 base_rc=0。
6 注入（每断言各一）逐一执行，要求 Δ＝mut_rc−base_rc ≥ 1：
    A 抠黑手段      → 删屏内 `blend="add",`（黑底线稿会盖黑方块）
    B 地点表解析    → `NOHU_PLACES = {` 改名（解析退化 ⇒ 必须红，⛔ 不许「没查到＝合规」）
    C 地点缺图标    → 插一个无图标的新地点（美术漏交形态）
    D 孤儿图标      → 沙箱里放一张 `icon_nohu_ghost.png`（有图无地点＝改名残留）
    E 尺寸过小      → 已去过图标 72 → 40（实测不可见档）
    F 底部条压卡片  → ypos 950 → 630（原缺陷值）

退出码：0＝6/6 对照成立；1＝有注入打不红（门禁恒绿摆设）；2＝锚点不唯一（对照空转）。
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

# 🔴 35hk：本文件 spawn 的 python 子进程统一 UTF-8（⛔ 不设则 GBK 控制台下门禁 ✅/⛔ 假红）
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GATE = "check_nohu_map_icons.py"
SCREEN_REL = os.path.join("YYZA", "game", "screens", "nohu_map_screen.rpy")
PLACES_REL = os.path.join("YYZA", "game", "data", "nohu_places.rpy")
ICON_DIR_REL = os.path.join("YYZA", "game", "images", "ui")
ICON_PREFIX = "icon_nohu_"

# (标签, 目标相对路径, 锚点, 注入后文本)
MUTS = [
    ("A 抠黑手段 blend=add",
     SCREEN_REL,
     '            blend="add",\n',
     ''),
    ("B 地点表解析退化",
     PLACES_REL,
     "NOHU_PLACES = {",
     "NOHU_PLACES_RENAMED = {"),
    ("C 地点缺图标",
     PLACES_REL,
     '        "road_end": {',
     '        "ghost_spot": {\n'
     '            "name": "幽灵点",\n'
     '            "bg": "bg_nohu_ghost",\n'
     '            "x": 0.5, "y": 0.5, "act": 1,\n'
     '            "desc": "ctrl 注入。",\n'
     '        },\n'
     '        "road_end": {'),
    ("E 图标尺寸过小",
     SCREEN_REL,
     "nohu_map_icon(_pid, 72, dim=0.30)",
     "nohu_map_icon(_pid, 40, dim=0.30)"),
    ("F 底部条压卡片",
     SCREEN_REL,
     "xalign 0.5 ypos 950 spacing 40",
     "xalign 0.5 ypos 630 spacing 40"),
]

# 需在沙箱里**新建**的文件（孤儿图标形态）——单独一条注入
CREATE_MUT = ("D 孤儿图标", os.path.join(ICON_DIR_REL, ICON_PREFIX + "ghost.png"))


def _build_sandbox(dst):
    """按相对路径复制目标文件＋图标＋门禁（门禁按 __file__ 上溯 ROOT ⇒ 沙箱即真根）。"""
    for rel in (SCREEN_REL, PLACES_REL):
        src = os.path.join(ROOT, rel)
        out = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        io.open(out, "wb").write(io.open(src, "rb").read())

    src_icons = os.path.join(ROOT, ICON_DIR_REL)
    dst_icons = os.path.join(dst, ICON_DIR_REL)
    os.makedirs(dst_icons, exist_ok=True)
    for n in os.listdir(src_icons):
        if n.startswith(ICON_PREFIX) and n.endswith(".png"):
            shutil.copy2(os.path.join(src_icons, n), os.path.join(dst_icons, n))

    os.makedirs(os.path.join(dst, "tools"), exist_ok=True)
    io.open(os.path.join(dst, "tools", GATE), "wb").write(
        io.open(os.path.join(HERE, GATE), "rb").read())


def _run(dst):
    p = subprocess.run([sys.executable, os.path.join(dst, "tools", GATE)],
                       cwd=dst, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    anchor_bad = []
    regress = []
    results = []

    with tempfile.TemporaryDirectory(prefix="ctrl_nohu_map_icons_") as tmp:
        idx = 0
        # ---- 文本注入 ----
        for label, rel, old, new in MUTS:
            dst = os.path.join(tmp, "repo%d" % idx)
            idx += 1
            os.makedirs(dst)
            _build_sandbox(dst)

            base_rc, _ = _run(dst)

            target = os.path.join(dst, rel)
            text = io.open(target, encoding="utf-8").read()
            n = len(re.findall(re.escape(old), text))
            if n != 1:
                anchor_bad.append("%s（count=%d）" % (label, n))
                continue
            io.open(target, "w", encoding="utf-8", newline="").write(
                text.replace(old, new))

            mut_rc, mut_out = _run(dst)
            results.append((label, base_rc, mut_rc, mut_out))

        # ---- 新建文件注入（孤儿图标）----
        label, rel = CREATE_MUT
        dst = os.path.join(tmp, "repo%d" % idx)
        os.makedirs(dst)
        _build_sandbox(dst)
        base_rc, _ = _run(dst)
        ghost = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(ghost), exist_ok=True)
        io.open(ghost, "wb").write(b"\x89PNG\r\n\x1a\n")   # 只需存在，本器不读像素
        mut_rc, mut_out = _run(dst)
        results.append((label, base_rc, mut_rc, mut_out))

    for label, base_rc, mut_rc, mut_out in results:
        delta = mut_rc - base_rc
        mark = "✅" if delta >= 1 else "❌"
        print("%s [%s] base_rc=%s → mut_rc=%s（Δ=%+d）"
              % (mark, label, base_rc, mut_rc, delta))
        if delta < 1:
            regress.append(label)
            for line in mut_out.splitlines():
                if line.startswith("❌"):
                    print("   " + line)

    print("-" * 70)
    if anchor_bad:
        print("❌ 锚点不唯一/不存在：%s ⇒ 对照空转，⛔ 这不是通过" % "；".join(anchor_bad))
        return 2
    if regress:
        print("❌ 对照失效（打不红）：%s —— ⛔ 门禁恒绿摆设" % "；".join(regress))
        return 1
    print("✅ 对照成立：6/6 注入逐一 Δ≥+1，门禁逐条能红")
    return 0


if __name__ == "__main__":
    sys.exit(main())
