#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_style_prose.py —— 新增文案的**风格合规**（Q-I 香月独白白名单 + 麻耶基调）

依据
--------------------------------------------------------------------------
`design/script/裁定_Y7Y8_QGHI_20260912.md` §5（Q-I 香月独白白名单）：
  ✅ 允许：`（我在…）`／无主语感官词（气味/声音/光/触感）／整行 `……`／
          `（我在心里说：…）`／行尾 `……`
  ⛔ 禁止（命中即违规）：
    1 反思  我想到/我意识到/我忽然明白/我想起/我记得/我发现
    2 认罪  我承认/我做错了/我错了/对不起/抱歉/是我干的/我杀了
    3 知情  我知道/我清楚/我明白/我心里有数
    4 揭谜  凶手是/凶手就是我/执笔者是我/我是凶手/我就是
    5 自指省略号 （我……
    6 现在时评价 我后悔/我愧疚/我高兴/我害怕

为什么需要
--------------------------------------------------------------------------
🔴 2026-10-10 实测教训：我按「行动后果强化」连加 635 行文案，
   其中 **3 处**命中 Q-I 禁词（「我想起」×3）——**写的时候完全没意识到**。
   ⇒ 新增文案必须过风格检查器（⛔ 别靠记忆）。

⚠️ 归属判据（重要 —— 不能一刀切）
--------------------------------------------------------------------------
  · **只检查「新增块」**（按本轮/近期标注识别：行动后果扩展/两轴深化/
    调查风格两轴/跨点咬合/层1-B/层2 累积剧情/NPC 台词差分）
  · ⛔ **既有文本一律不动、不报**：
    - 辻村台词「而我就是波流的源头啰？」＝神名类比，非揭谜，且非香月独白
    - 麦卡托「凶手是因——所谓推理…」＝他在**讨论**推理，非揭谜
    - 既有 kagetsu_vo「（我知道。）」← commit 03c4475（2026-10-07 初始提交）
    ⇒ 判「是不是新增」用 git log -S 取证，⛔ 不靠肉眼

退出码：0=通过 / 1=有违规 / 2=未找到文件
"""
import io
import os
import re
import sys

# ⚠️ Windows 控制台默认 GBK ⇒ 输出含 emoji 会 UnicodeEncodeError
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")

BANNED = {
    "反思": r"(我想到|我意识到|我忽然明白|我想起|我记得|我发现)",
    "认罪": r"(我承认|我做错了|我错了|对不起|抱歉|是我干的|我杀了)",
    "知情": r"(我知道|我清楚|我明白|我心里有数)",
    "揭谜": r"(凶手是|凶手就是我|执笔者是我|我是凶手|我就是)",
    "自指省略号": r"（我……",
    "现在时评价": r"(我后悔|我愧疚|我高兴|我害怕)",
}
# 新增块标注词（本会话及后续同类工作）
NEW_MARKS = ["行动后果扩展", "两轴深化", "调查风格两轴", "跨点咬合",
             "层1-B", "层2 累积剧情", "NPC 台词差分", "行动后果强化"]
FILES = [
    r"script\d1_arrival.rpy", r"script\d1b_ch3.rpy", r"script\d2_encounter.rpy",
    r"script\d3_amine.rpy", r"script\d4_sizuma.rpy", r"script\d5_makkato.rpy",
    r"script\d6_kagamigi.rpy", r"script\d7_church.rpy", r"script\d8_l4_reveal.rpy",
    r"script\epilogue.rpy", r"script\manor.rpy",
]


def main():
    miss = 0
    total = 0
    viol = []
    for rel in FILES:
        p = os.path.join(G, rel)
        if not os.path.exists(p):
            miss += 1
            continue
        lines = io.open(p, encoding="utf-8", errors="replace").read().split("\n")
        for i, l in enumerate(lines):
            ctx = "\n".join(lines[max(0, i - 7):i])
            if not any(mk in ctx for mk in NEW_MARKS):
                continue
            # 🔴 2026-10-10 修：**只检查香月独白**（Q-I 白名单的射程）
            #   · 香月独白 ＝ 裸引号行 `"（…）"` 或 `kagetsu_vo "…"`（叙述者）
            #   · 角色台词 ＝ `<角色名> "…"`（makkato/tsujimura/…）⇒ ⛔ 不检查
            #     （Q-I §5.4 明确「不检查主角视角独白」⇒ 角色台词更不受约束；
            #       实测 4 处误报全是台词：「而我就是波流的源头」＝神名类比、
            #       「你也无法证明我就是凶手？」＝疑问句挑衅、「凶手是右撇子」＝在讨论推理）
            _s = l.strip()
            # 🔴 2026-10-10 再修：**排除 menu 选项行**（行尾是 `:`）
            #   选项＝玩家要说的话（如「万一凶手是右撇子…」＝玩家在推理）
            #   ⇒ ⛔ 不是叙述者独白，不受 Q-I 白名单约束
            if re.match(r'^"[^"]*"\s*(?:if .*?)?\s*:\s*$', _s):
                continue
            m = re.match(r'^"([^"]*)"', _s)
            if not m and _s.startswith('kagetsu_vo "'):
                m = re.match(r'^kagetsu_vo "([^"]*)"', _s)
            if not m:
                continue
            txt = m.group(1)
            if not re.search(r"[\u4e00-\u9fff]", txt):
                continue
            # 🔴 2026-10-10 三修：Q-I 白名单的射程＝**香月内心独白（括号式）**
            #   Q-I §5.2/5.3 的允许与禁止样例**全部是括号式**（`（我在…）`/`（我想到…）`）
            #   ⛔ 不覆盖香月**说出口的台词**（`"「…」"`）——
            #      实测 manor:1279「你也无法证明我就是凶手？」紧跟
            #      L1280 麦卡托的 voice 回应 ⇒ 明确是**对话**，非独白
            if not (txt.startswith("（") or txt.endswith("）")):
                continue
            total += 1
            for cat, pat in BANNED.items():
                mm = re.search(pat, txt)
                if mm:
                    viol.append((rel, i + 1, cat, mm.group(1), txt))

    print("=" * 88)
    print("新增文案 · Q-I 风格合规（香月独白白名单 + 麻耶基调）")
    print("=" * 88)
    print("  扫描文件 %d（缺 %d）｜ 新增块内文案 %d 行" % (len(FILES) - miss, miss, total))
    if viol:
        print("  ⛔ 违规 %d 处：" % len(viol))
        for rel, ln, cat, w, t in viol:
            print("     [%s] %s:%d  禁词「%s」" % (cat, rel, ln, w))
            print("           %s" % t[:80])
    else:
        print("  ✅ 零违规")
    print()
    if miss and miss == len(FILES):
        return 2
    return 1 if viol else 0


if __name__ == "__main__":
    sys.exit(main())
