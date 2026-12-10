#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_fill_ap_drive.py —— 为 F1–F12／G1–G3 补 drive（只改【实装】行，不动正文）。

背景：hs_visible 对 AP 卡有「drive 门槛」——drive 非空且一条都没持有时该卡
      **不出现在假设列表**（主人裁定 P3「想得到才出现」）。
      F／G 系列正文只写 L 行号、不写 Flag 编号，故生成器提出 drive=[]，
      这 15 张卡会**一直可见**，削弱该纪律。

纪律：drive 只取「运行时可获得」的 Flag（H54–H60／R29–R32 全书零写入点，
      写进去会让卡片永久隐藏）——由 _scan_reachable_flags.py 校验。
      X 系列（丙型）保持 drive=空，A-6 永不裁定。
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
MD = ROOT / "脚本/真相圣经/有翼之暗_伪解答库_A系列.md"

# 卡号 → drive（每条都对应「拿到它就会想到这张卡」的那把钥匙）
DRIVE = {
    # 密室族 M1–M6：第一案的构造类线索
    "F1":  ["H18"],           # 门扉上的小孔 → 想到装置
    "F2":  ["H18"],           # 门扉上的小孔 → 想到箭眼操作
    "F3":  ["H19"],           # 箭眼无暗道 → 想到密道
    "F4":  ["H20"],           # 左手攥着的钥匙 → 想到钥匙调包
    "F5":  ["H01"],           # 伊都的无头尸 → 想到凶手藏在室内
    "F6":  ["H20"],           # 钥匙是谁发现的 → 想到被害人自己锁门
    # 假死族 G1–G2
    "F7":  ["H11"],           # 湖心小船（双胞胎案）→ 想到假死替身
    "F8":  ["H09"],           # 静马之死 → 想到静马假死
    # 不在场证明族 G3／G10
    "F9":  ["H13", "R14"],    # 麦卡托的大礼帽＋「正好就在」→ 想到延时装置
    "F10": ["H06"],           # 死亡推定时间 → 想到时间错觉
    # 架空规则族 G7
    "F11": ["H46"],           # 三艘船（双胞胎案）→ 想到共感
    # 断头台族 G4
    "F12": ["H05"],           # 皆活体斩首 → 想到毒杀伪装
    # 共犯轴
    "G1":  ["R17"],           # 痛哭过度 → 想到日纱位＋X
    "G2":  ["R06"],           # 十部比拟 → 想到 k≥3
    "G3":  ["H08"],           # 畝傍的白粉 → 想到共犯摧毁排除法
}


def reachable():
    out = subprocess.run(
        [sys.executable, str(ROOT / "tools/_scan_reachable_flags.py")],
        capture_output=True, text=True, encoding="utf-8", errors="ignore")
    txt = out.stdout or ""
    unreachable = set(re.findall(r"^\s{2}(H\d{2}|R\d{2}):\s*（无任何写入点）", txt, re.M))
    # 可达 = 注册 − 不可达
    reg = set(re.findall(r'"([HR]\d{2})":', (ROOT / "YYZA/game/data/clues.rpy").read_text(
        encoding="utf-8", errors="ignore")))
    return reg - unreachable, unreachable


def main():
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    check = "--check" in sys.argv
    reach, unreachable = reachable()
    bad = [f"{k}: {f} 不可达" for k, fs in DRIVE.items() for f in fs if f not in reach]
    if bad:
        print("⛔ 校验失败：")
        for b in bad:
            print("   " + b)
        return 1

    src = MD.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^(?=#### )", src)
    changed = []
    out = [parts[0]]
    for blk in parts[1:]:
        first = blk.split("\n", 1)[0]
        tok = first[5:].split(" · ", 1)[0].strip()
        if tok in DRIVE:
            drv = "、".join(DRIVE[tok])
            new = re.sub(r"驱动=无(?=\s*｜)", f"驱动={drv}", blk, count=1)
            if new == blk:
                print(f"⚠ {tok}: 未找到「驱动=无」——跳过")
            else:
                changed.append(tok)
            blk = new
        out.append(blk)

    dst = "".join(out)
    if check:
        print(f"[check] 待补 drive {len(changed)} 张：{' '.join(changed)}")
        return 0
    bak = MD.with_suffix(MD.suffix + ".bak_20261009_p0_1b")
    shutil.copy2(MD, bak)
    tmp = MD.with_suffix(MD.suffix + ".tmp_p0_1b")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(dst)
    os.replace(tmp, MD)
    print(f"✅ 已补 drive {len(changed)} 张：{' '.join(changed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
