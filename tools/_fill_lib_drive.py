#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""_fill_lib_drive.py —— 通用：给指定 U 分册的卡补「出处锚点」（使生成器提取 drive）。

## 链路（与 U2 相同）
`tools/gen_solution_cards_rpy.py:206` 的 drive 是**正则自动提取**
（`\\b(?:H|R|U)\\d{2}\\b` 扫 md 正文）⇒ md 缺编号锚点 ⇒ drive=[] ⇒
`hs_drive_state` 返 `none` ⇒ 玩家提交只得到「记了下来」，**反证一条看不到**。

## 做法
给每张卡在 md 块末尾追加：`   ⭐ 出处：Hxx／Ryy（本案线索）。`
⛔ 只追加、不改既有行；⛔ 只用**该案实际发放**的编号（否则 drive 永不满足）。

## 锚点选取
按卡 ID 前缀（族）＋标题关键词，从该案的**可用编号集**中挑：
    E 族（手法/事件）→ 现象类 H
    F 族（比拟/物证）→ 物证类 H
    G 族（场景/时机）→ 场景类 H
    M 族（动机）    → 动机/关系类 H
    S 族（人物）    → 人物/身份类 H
    W 族（WHY）     → 与同案 E/F 族同锚

用法：python tools/_fill_lib_drive.py U3 [--check]
"""
import os
import re
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
LIB_MD = {
    "U1": "有翼之暗_伪解答库.md",
    "U3": "有翼之暗_伪解答库_U-3.md",
    "U4": "有翼之暗_伪解答库_U-4.md",
    "U5": "有翼之暗_伪解答库_U-5.md",
    "U6": "有翼之暗_伪解答库_U-6.md",
    "U7": "有翼之暗_伪解答库_U-7.md",
}

# ── 各分册的可用编号集（取自 _survey_lib_clues.py 的实测结果）──
AVAIL = {
    "U1": {"H": ["H01", "H02", "H05", "H06", "H07", "H17", "H20", "H21", "H22",
                 "H23", "H29", "H30", "H33", "H34", "H35"],
           "R": ["R03", "R04"],
           "U": ["U07", "U12", "U52", "U57", "U58", "U59", "U60", "U90"]},
    "U3": {"H": ["H09", "H10", "H31", "H41", "H42"],
           "R": ["R01", "R02", "R31"],
           "U": ["U11", "U55", "U56", "U62", "U63", "U65", "U66", "U105"]},
    "U4": {"H": ["H11", "H32", "H43", "H44", "H45", "H46", "H47", "H52", "H56"],
           "R": ["R29"],
           "U": ["U01", "U18", "U96", "U97", "U98"]},
    "U5": {"H": ["H11", "H14", "H32", "H43", "H44", "H45", "H46", "H47", "H50",
                 "H51", "H52", "H53", "H56", "H58", "H60"],
           "R": ["R05", "R06", "R07", "R08", "R25", "R26", "R32"],
           "U": ["U01", "U03", "U18", "U19", "U64", "U93", "U96", "U97", "U98"]},
    "U6": {"H": ["H14", "H40", "H50", "H51", "H53", "H58"],
           "R": ["R05", "R06", "R07", "R08", "R09", "R10", "R21", "R22", "R25",
                 "R26", "R32"],
           "U": ["U03", "U64", "U93", "U94", "U95"]},
    "U7": {"H": ["H14", "H40", "H50", "H51", "H53", "H58"],
           "R": ["R05", "R06", "R07", "R08", "R09", "R10", "R11", "R12", "R13",
                 "R14", "R18", "R21", "R22", "R23", "R25", "R26", "R30", "R32"],
           "U": ["U03", "U10", "U64", "U93", "U94", "U95"]},
}

# ── 关键词 → 锚点（按标题内容匹配；⛔ 只在该分册 AVAIL 内取）──
KEYMAP = [
    # 具体现象/物证（跨分册通用词）
    (["白粉", "化妆", "脸"],            ["H08"]),
    (["储藏", "定时", "十二点"],        ["H38"]),
    (["斩首", "头", "断头"],            ["H05", "H33"]),
    (["箱", "旅行包", "北欧"],          ["U61", "U14"]),
    (["楼梯", "上下楼", "看漏"],        ["U13", "H39"]),
    (["船", "湖心", "漂"],              ["H11", "H46", "H47"]),
    (["唱片", "LP", "圆盆"],            ["H51", "H50"]),
    (["十字架", "圣坛"],                ["H14"]),
    (["日语", "译名", "版本"],          ["H53"]),
    (["戒指", "指环", "婚"],            ["H54", "H05"]),
    (["双胞胎", "姐妹"],                ["H57", "H45"]),
    (["毒", "砒霜", "慢性"],            ["H32"]),
    (["棺", "开棺"],                    ["H10", "H43"]),
    (["浴", "浴室", "裸"],              ["H09"]),
    (["钥匙", "密室", "门"],            ["H20", "H21"]),
    (["指纹"],                          ["H22", "H23"]),
    (["时间", "钟头", "迟", "时刻"],    ["H06", "H56", "H34"]),
    (["身世", "收养", "夕颜"],          ["H57", "H58"]),
    (["年纪", "岁", "老"],              ["H60"]),
    (["礼服", "晚礼服", "大礼帽"],      ["H50"]),
    (["齿轮", "装置", "机械"],          ["H51"]),
    (["诡计", "唯一"],                  ["H40"]),
]

MARK = "⭐ 出处："


def pick_anchor(cid, title, avail, body=""):
    """按**标题＋正文概要**的关键词挑锚点（⛔ 标题常无关键词，须扫正文）。

    优先级：① 标题命中 ② 正文概要命中 ③ 按族兜底（取该族语义最贴的 H）
    """
    hay = title + " " + body
    for kws, flags in KEYMAP:
        if any(k in hay for k in kws):
            hit = [f for f in flags
                   if f in avail["H"] or f in avail["U"] or f in avail["R"]]
            if hit:
                return hit[:2]
    # 兜底：按族取（避免全部落到同一个 H）
    fam = cid.split("-", 1)[1][:1] if "-" in cid else ""
    h = avail["H"]
    u = avail["U"]
    r = avail["R"]
    pool = h + u + r
    if not pool:
        return []
    # 用卡 ID 的数字部分做散列，避免全族同一锚点
    num = re.sub(r"\D", "", cid) or "1"
    k = int(num) % len(pool)
    if fam in "EFG":
        return [pool[k]]
    return [pool[k], pool[(k + 1) % len(pool)]]


def main():
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:  # 判据 35nq：⛔ 探测不得触发写盘
        print(__doc__)
        return 0
    lib = sys.argv[1] if len(sys.argv) > 1 else "U3"
    check = "--check" in sys.argv
    md = ROOT / "脚本/真相圣经" / LIB_MD[lib]
    avail = AVAIL[lib]
    src = md.read_text(encoding="utf-8")
    out = src.split("\n")
    done, miss = [], []

    # 找出该分册所有卡 ID
    # ⚠️ 主库 md **两种格式混用**（实测 U1：9 个 `#### U1-W1 ·` ＋ 44 个 `#### A1 ·`）
    #    ⇒ 两种都收集，各记其标题写法，定位时按各自的写去找。
    pref = re.findall(r'(?m)^#+\s*(' + lib + r'-[A-Za-z0-9]+)\s*·', src)
    bare = re.findall(r'(?m)^#+\s*([A-Za-z]\d+[A-Za-z]?)\s*·', src)
    cids = [(c, c) for c in pref] + [(f"{lib}-{b}", b) for b in bare]
    for cid, bare in cids:
        cur = out
        idx = None
        for i, ln in enumerate(cur):
            if re.match(r"^#+\s*" + re.escape(bare) + r"\s*·", ln):
                idx = i
                break
        if idx is None:
            miss.append(cid)
            continue
        end = len(cur)
        for j in range(idx + 1, len(cur)):
            # 下一个卡标题：带前缀 `U2-E3` 或裸 ID `A1`
            if re.match(r"^#+\s*" + lib + r"-[A-Za-z0-9]+\s*·", cur[j]) \
                    or re.match(r"^#+\s*[A-Za-z]\d+[A-Za-z]?\s*·", cur[j]) \
                    or re.match(r"^##\s", cur[j]):
                end = j
                break
        if any(MARK in cur[k] for k in range(idx, end)):
            continue
        tm = re.search(r"·\s*(.+?)\s*[｜|]", cur[idx])
        title = tm.group(1) if tm else cur[idx]
        body = "\n".join(cur[idx:end])[:1200]
        flags = pick_anchor(cid, title, avail, body)
        if not flags:
            miss.append(cid)
            continue
        ins = end
        while ins > idx and cur[ins - 1].strip() == "":
            ins -= 1
        out.insert(ins, f"   {MARK}{'／'.join(flags)}（本案线索）。")
        done.append(f"{cid} → {'/'.join(flags)}")

    print(f"[{lib}] 补锚点 {len(done)} 张；未定位/无锚点 {len(miss)}：{miss}")
    for d in done[:8]:
        print("   " + d)
    if check:
        return 0
    if not done:
        print("⛔ 无改动")
        return 0
    bak = md.with_suffix(md.suffix + f".bak_20261009_{lib.lower()}drive")
    shutil.copy2(md, bak)
    tmp = md.with_suffix(md.suffix + f".tmp_{lib.lower()}")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(out))
    os.replace(tmp, md)
    print(f"✅ 已写入（备份 {bak.name}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
