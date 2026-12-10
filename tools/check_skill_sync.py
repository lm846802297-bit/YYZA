#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill 双库漂移雷达 —— 比对 DSH 项目级与 WorkBuddy 用户级的同名 skill 是否同步。

🔴 背景（2026-10-25 主人裁定 · 判据 35sk 双库并存）：
    同一 skill 常同时存在于两库：
      ① DSH  项目级 `.dsh/skills/<name>/SKILL.md`（工作区根目录内）
      ② WB   用户级 `~/.workbuddy/skills/<name>/SKILL.md`（跨出工作区）
    「移植」是**快照**不是一次性动作——两库会被并行会话/后续增补各自改动，
    于是出现**漂移**（同名不同内容）。本项目 8/9 同名 skill 漂移是**预期**
    （DSH 侧常是主人增补后的新版、WB 侧是旧快照）。

⭐ 定位（判据 35km「判据不可达先证伪」＋ 35co「门禁只认项目面」）：
    本器＝**只读漂移雷达（screen 类）**，⛔ 不是门禁：
      · **默认 rc=0**——漂移是常态，只把「哪些同名 skill 漂移、哪侧更新」
        报给主人审阅，⛔ 不阻断回归（若默认把漂移判红 ⇒ 恒红 ⇒ 判据不可达，违反 35km）。
      · **`--expect-sync`**＝仅当主人明确要求「此刻两库应当一致」时才启用：
        漂移 ⇒ rc=1（review，需人工裁定哪侧为准），一致 ⇒ rc=0。
      · **`--name <n>`** 只看单个 skill；**`--list`** 列出全部同名交集。

判据（全部可机械化、纯只读，⛔ 不写盘）：
    ① 同名交集＝两库都有的 skill 名
    ② 内容漂移＝两侧 SKILL.md 去注释空行后的**归一化文本**不同（⛔ 别用裸 md5——
       会因换行符/编码差异假漂，判据 35sp「让门禁变绿≠对」的精神）
    ③ 更新方向＝两侧 mtime 比较，报「DSH 较新 / WB 较新 / 同刻」
    ④ 单侧缺失＝只在某库出现（候选新迁移 / 已退役），⛔ 不判红只提示

用法：
    python tools/check_skill_sync.py              # 漂移雷达（默认 rc=0，审阅用）
    python tools/check_skill_sync.py --expect-sync  # 要求两库一致，漂移判 rc=1
    python tools/check_skill_sync.py --list       # 列同名交集
    python tools/check_skill_sync.py --name renpy-multi-system-vn-workflow

退出码：0 = 无漂移（或默认审阅模式）｜1 = --expect-sync 下存在漂移｜2 = 环境/找不到库
"""
import glob
import hashlib
import os
import re
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

DSH_SKILL_GLOB = ".dsh/skills/*/SKILL.md"
WB_SKILL_DIR = os.path.expanduser("~/.workbuddy/skills")


def norm_text(txt):
    """归一化：统一换行、去每行首尾空白、丢空行、丢纯注释/标题边界无意义差异。
    ⛔ 不丢实质内容（正文/代码块都留）——只为消除 CRLF/尾空格假漂。"""
    lines = txt.replace("\r\n", "\n").split("\n")
    out = []
    for l in lines:
        s = l.rstrip()
        if s:
            out.append(s)
    return "\n".join(out)


def norm_key(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return hashlib.md5(norm_text(f.read()).encode("utf-8")).hexdigest()


def collect():
    dsh = {}
    for p in glob.glob(DSH_SKILL_GLOB):
        dsh[os.path.basename(os.path.dirname(p))] = p
    wb = {}
    if os.path.isdir(WB_SKILL_DIR):
        for d in os.listdir(WB_SKILL_DIR):
            cand = os.path.join(WB_SKILL_DIR, d, "SKILL.md")
            if os.path.isfile(cand):
                wb[d] = cand
    return dsh, wb


def direction(ds, ws):
    tm, tw = os.path.getmtime(ds), os.path.getmtime(ws)
    if abs(tm - tw) < 2:
        return "同刻"
    newer = "DSH" if tm > tw else "WB"
    delta = abs(tm - tw)
    return "%s 较新（差 %.1f 分）" % (newer, delta / 60.0)


def main():
    args = sys.argv[1:]
    expect = "--expect-sync" in args
    only = None
    if "--name" in args:
        only = args[args.index("--name") + 1]
    dsh, wb = collect()
    if not dsh and not wb:
        print(f"!! 两库都找不到 skill（DSH:{DSH_SKILL_GLOB} / WB:{WB_SKILL_DIR}）")
        return 2

    inter = sorted(set(dsh) & set(wb))
    if only:
        inter = [n for n in inter if n == only]

    print("=" * 96)
    print("skill 双库漂移雷达（DSH 项目级 × WB 用户级）")
    print("=" * 96)
    print(f"  DSH 项目级 skill 数: {len(dsh)}")
    print(f"  WB  用户级 skill 数: {len(wb)}")
    print(f"  同名交集: {len(inter)}" + (f"（--name 过滤后 {len(inter)}）" if only else ""))
    print()

    drift, only_dsh, only_wb = [], [], []
    for n in inter:
        a, b = dsh[n], wb[n]
        same = norm_key(a) == norm_key(b)
        ka, kb = os.path.getsize(a), os.path.getsize(b)
        if same:
            print(f"  ✅ {n:34} 一致   DSH {ka}B / WB {kb}B")
        else:
            drift.append(n)
            print(f"  ⚠  {n:34} 漂移   DSH {ka}B / WB {kb}B   → {direction(a, b)}")

    only_dsh = sorted(set(dsh) - set(wb))
    only_wb = sorted(set(wb) - set(dsh))
    if only_dsh:
        print(f"\n  [仅 DSH 有] {len(only_dsh)} 个: {', '.join(only_dsh)}")
    if only_wb:
        print(f"\n  [仅 WB 有·候选新迁移/已退役] {len(only_wb)} 个: {', '.join(only_wb)}")

    print()
    if drift:
        print(f"⛔ 漂移 {len(drift)} 个" + ("（--expect-sync：需裁定哪侧为准）" if expect else ""))
    else:
        print("✅ 同名 skill 全部一致（无漂移）")

    # 默认审阅模式：漂移是常态，rc=0；--expect-sync：漂移判 rc=1
    return 1 if (expect and drift) else 0


if __name__ == "__main__":
    sys.exit(main())
