#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：check_drive_dlc.py 门禁（P4 乙案·鸦卡 drive 读袋与主线隔离）。

差分式（判据 35ft）：每一注入＝独立沙箱，基线在沙箱内即时取，⛔ 不写死 base_rc=0。
8 注入（每断言各一）逐一执行，要求 Δ＝mut_rc−base_rc ≥ 1：
    A 读源三元分支   → 改回整体 has(_f)（乙案核心回归形态）
    B hs_visible 隔离 → 删 C1 return False（主线泄鸦卡）
    C hs_cases 排除   → 删 and _c != "C1"（泄「村中所见」按钮）
    D 共振 G 防线     → 删 C1 continue（共振发主线 C_线索）
    E 生成器覆盖分支  → alias∈(C1,AP) 分支改 if False…（显式驱动失效；in-元组形态随 10-25 裁定同步）
    F hs_submit 纪律  → 注入 nohu_gain 调用（违决策②）
    G 数据侧          → C1-A1 drive=N10 改 N99（未注册占位驱动）
    H 发放路径        → 删 site 表 "clue_id": "N10"（驱动挂到拿不到的线索＝死驱动）

退出码：0＝8/8 对照成立；1＝有注入打不红（门禁恒绿摆设）；2＝锚点不唯一（对照空转）。
"""
import io
import os
import re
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
GATE = "check_drive_dlc.py"
SYS_REL = os.path.join("YYZA", "game", "systems", "hypothesis_system.rpy")
CARDS_REL = os.path.join("YYZA", "game", "data", "solution_cards.rpy")
CLUES_REL = os.path.join("YYZA", "game", "data", "nohu_clues.rpy")
GEN_REL = os.path.join("tools", "gen_solution_cards_rpy.py")
SITES_REL = os.path.join("YYZA", "game", "data", "nohu_sites.rpy")

# (标签, 目标相对路径, 锚点, 注入后文本)
MUTS = [
    ("A 读源三元分支",
     SYS_REL,
     'nohu_has(_f) if card.get("case") == "C1" else has(_f)',
     'has(_f)'),
    ("B hs_visible C1 隔离",
     SYS_REL,
     '        if str(card.get("case", "")) == "C1":\n            return False\n',
     ''),
    ("C hs_cases 排除 C1",
     SYS_REL,
     'and _c != "C1"',
     ''),
    ("D 共振 C1 跳过",
     SYS_REL,
     '            if _case == "C1":\n                continue\n',
     ''),
    ("E 生成器覆盖分支",
     GEN_REL,
     'if alias in ("C1", "AP") and _exp:',
     'if False and _exp:'),
    ("F hs_submit 决策②",
     SYS_REL,
     '        _state = hs_drive_state(sid)',
     '        _state = hs_drive_state(sid)\n        nohu_gain("N01")  # [ctrl 注入]'),
    ("G 数据侧未注册驱动",
     CARDS_REL,
     'drive=["N04"]',
     'drive=["N99"]'),
    ("H 发放路径",
     SITES_REL,
     '"clue_id": "N10", ',
     ''),
]

COPY_RELS = (SYS_REL, CARDS_REL, CLUES_REL, GEN_REL)


def _build_sandbox(dst):
    """按相对路径复制目标文件＋门禁（门禁按 __file__ 上溯 ROOT ⇒ 沙箱即真根）。

    ⚠️ H 断言要扫「发放路径」（data/nohu_sites.rpy 的 clue_id ＋ 全库 .rpy 的 nohu_gain）
    ⇒ 沙箱必须带上 YYZA/game 下**全部 .rpy**，否则基线就因「一条路径都查不到」而变红，
    对照 Δ 会被基线红吃掉（假阴性）。
    """
    for rel in COPY_RELS:
        src = os.path.join(ROOT, rel)
        out = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        io.open(out, "wb").write(io.open(src, "rb").read())
    base = os.path.join(ROOT, "YYZA", "game")
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs
                   if not d.startswith(".") and d not in ("saves", "cache", "__pycache__")]
        for f in sorted(files):
            if not f.endswith(".rpy"):
                continue
            rel = os.path.relpath(os.path.join(root, f), ROOT)
            out = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            io.open(out, "wb").write(io.open(os.path.join(ROOT, rel), "rb").read())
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
    with tempfile.TemporaryDirectory(prefix="ctrl_drive_dlc_") as tmp:
        for i, (label, rel, old, new) in enumerate(MUTS):
            dst = os.path.join(tmp, "repo%d" % i)
            os.makedirs(os.path.join(dst, "tools"))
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
            delta = mut_rc - base_rc
            mark = "✅" if delta >= 1 else "❌"
            print("%s [%s] base_rc=%s → mut_rc=%s（Δ=%+d）" % (mark, label, base_rc, mut_rc, delta))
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
    print("✅ 对照成立：8/8 注入逐一 Δ≥+1，门禁逐条能红")
    return 0


if __name__ == "__main__":
    sys.exit(main())
