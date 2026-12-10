#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""check_doc_status.py —— 排查「已落地但文档未标状态」的报告（防误导后人）

━━ 为什么需要它（2026-10-10 主人问「这份文档做完了吗？已引入游戏了吗」引出）━━
🔴 实测：`docs/03_质检与审计/零分母剩余10处调查报告_20261010.md` 是**调查报告**，
   但调查结论**早已执行完毕**（7 修＋2 豁免＋1 断入口），文档却仍写
   「本轮未改任何代码」「10 处」⇒ **后人读了会以为还没做**。
⭐ 依据 MEMORY 写入规范**第 6 条退役条款**：
   **「写了但已被推翻」比「没写」更危险** —— 它会误导后人照做。
   本器把该条款**机械化**：找出「含未完成信号 ＋ 点名代码 ＋ 开头无完成标记」的文档。

用法：
    python tools/check_doc_status.py            # 全部候选
    python tools/check_doc_status.py --strict   # 只看「我本轮产出」的高危项
    python tools/check_doc_status.py --list     # 只看判据说明

⛔ 退出码：0＝无候选 ｜ 1＝有候选（须人工核实，⛔ 本器不做结论）｜ 2＝没扫到文档
"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
# 🔴 2026-10-10 扩展：**handover 也要扫** —— 它同样是"结论型文档"，
#   且是**下会话首要读物**（开场必读「一句话状态」）⇒ 过时误导风险更高。
#   实测漏网案例：`handover/latest.md` 曾留「⏳ 剩余 10 处零分母待主人点名」，
#   而该 10 处**早已全部处置**（现 0 处）。
HANDOVER = os.path.join(ROOT, ".workbuddy", "handover")

# 「未完成」信号（文档自称还没做）
# 🔴 2026-10-10 修正（**首版 strict 模式误报 8/8**）：
#   ① `⏳` 太宽 —— 字形覆盖报告里的 `⏳` 是**被扫描的字符本身**（U+23F3），
#      ⛔ 不是"未完成信号" ⇒ 已移除该词。
#   ② `待主人/待裁定` 若是**真实的待裁定项**（如"改名建议等主人裁定"），
#      ⛔ 不算过时 —— 它本来就该保留。
#   ⭐ 教训：**判"文档过时"不能只看"有没有待办字样"** ——
#      须看**它点名的东西是否已落地**（同 35t/35af：形态不全＝结论必错）。
#   ⚠️ 因此本器**只做弱筛查**：宁可少报（漏报由人复核补），⛔ 不制造 8/8 的噪声。
# 🔴 2026-10-10 Round 3 收窄（**修"提到≠存在"误报**）：
#   实测 `TODO`（出现在「零 TODO/占位」**否定句**）、`未处理`（出现在「从未处理」**叙述句**）
#   都会误报 ⇒ ⛔ 去掉这两个歧义词。
#   ⭐ 与 35t/35af 同族：**"提到某个状态" ≠ "处于那个状态"**。
PENDING = ("本轮未改", "建议改法", "尚未实施", "待实施", "待补做")
# 「已完成」标记（若出现在**开头**，说明已标过状态 ⇒ 不算候选）
DONE = ("已落地", "已完成", "已实施", "已修复", "已执行", "已结案", "已全部执行",
        "SUPERSEDED", "已过时", "已断", "已加横幅")

# 「活文档」类型（文件名含这些词 ⇒ 「待裁定/待拍板」是**合法开放项**，⛔ 不算过时）
# 🔴 2026-10-10 加（**首版误报 8/8 的教训**）：核实发现 6 个候选全是活文档 ——
#   设计规格／裁定／开发要求／扫描报告，它们的"待裁定"**本来就该保留**。
#   ⭐ 判据：**只有「结论型文档」（调查报告/建议）才谈得上"过时"**；
#      活文档的开放项是**设计的一部分**，⛔ 不该标"已落地"。
LIVING_DOC = ("设计规格", "裁定", "开发要求", "扫描报告", "评估报告",
              "借鉴设计", "开发产物总览", "文档地图", "架构文档", "启动清单",
              "演出标注表", "CG缺口清单", "借鉴分析", "待办清单")

HEAD = 1500          # 只看开头这些字符判断"是否已标状态"
MIN_LEN = 800        # 太短的文档不查


def scan_handover():
    """扫 `.workbuddy/handover/`（2026-10-10 扩展）。

    🔴 为什么加：handover 是**结论型文档**且是**下会话首要读物**（开场必读「一句话状态」）
    ⇒ 过时误导风险更高。实测漏网案例：`handover/latest.md` 曾留
    「⏳ 剩余 10 处零分母待主人点名」，而该 10 处**早已全部处置**（现 0 处）。
    ⚠️ handover **必然含"下一步/待主人"**（那是它的职责）⇒ 只查**同时点名具体文件**的硬信号。
    """
    out = []
    if not os.path.isdir(HANDOVER):
        return out
    for fn in os.listdir(HANDOVER):
        if not fn.endswith(".md"):
            continue
        # ⛔ 排除**历史交接**（带日期后缀，如 `handover-20260915-004x.md`）——
        #    它们是**历史快照**，⛔ 不是"当前状态文档"；只有 `latest.md` 才谈得上"过时"。
        if fn != "latest.md":
            continue
        p = os.path.join(HANDOVER, fn)
        try:
            tt = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        pend = [w for w in PENDING if w in tt]
        codes = sorted(set(re.findall(r"`(YYZA/game/[\w/\.]+\.rpy)`", tt))
                       | set(re.findall(r"`(tools/[\w\.]+\.py)`", tt)))
        if pend and codes:
            out.append((os.path.relpath(p, ROOT), len(tt), pend[:3], codes[:4]))
    return out


def scan(strict=False):
    cands = []
    n = 0
    for dirpath, _, files in os.walk(DOCS):
        for fn in files:
            if not fn.endswith(".md"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                t = open(p, encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            if len(t) < MIN_LEN:
                continue
            n += 1
            # 历史归档/看板本身必然含「待裁定」⇒ 排除（它们是**记录**不是**报告**）
            rel = os.path.relpath(p, ROOT)
            if "归档" in rel or "开发进度.md" in rel or "文档地图" in rel:
                continue
            if strict and "20261010" not in rel:
                continue
            # 🔴 活文档排除（2026-10-10 加 · 修 8/8 误报）
            if any(k in rel for k in LIVING_DOC):
                continue
            pend = [w for w in PENDING if w in t]
            if not pend:
                continue
            if any(w in t[:HEAD] for w in DONE):
                continue          # 开头已标状态 ⇒ 非候选
            codes = sorted(set(re.findall(r"`(YYZA/game/[\w/\.]+\.rpy)`", t))
                           | set(re.findall(r"`(tools/[\w\.]+\.py)`", t)))
            if codes:
                cands.append((rel, len(t), pend[:3], codes[:4]))
    return n, cands


def main():
    if "--list" in sys.argv:
        print("判据：文档「含未完成信号 ＋ 点名代码位置 ＋ 开头无完成标记」⇒ 候选")
        print("  未完成信号：%s" % "、".join(PENDING[:8]))
        print("  完成标记  ：%s" % "、".join(DONE[:8]))
        print("  ⛔ 只做筛查，逐条须人工核实（同 35u：不做结论）")
        return 0

    strict = "--strict" in sys.argv
    n, cands = scan(strict)
    cands = list(cands) + scan_handover()
    if n == 0:
        print("❌ 没扫到任何 .md —— 这不是「合规」，是「没查」")
        return 2

    print("=" * 96)
    print("文档状态排查（已落地但未标状态的报告）%s" % ("· strict 模式" if strict else ""))
    print("=" * 96)
    print("  扫过 %d 个 .md（已排除归档/看板/文档地图）" % n)
    print("  候选 **%d 个**：" % len(cands))
    for rel, size, pend, codes in sorted(cands, key=lambda x: -x[1]):
        print()
        print("  📄 %s  (%d 字符)" % (rel, size))
        print("     未完成信号: %s" % "、".join(pend))
        print("     点名代码  : %s" % "、".join(codes))
    print()
    if cands:
        print("─" * 96)
        print("⛔ 以上为**候选**，须逐个核实「是否真的已落地」")
        print("   · 已落地 ⇒ 在文档**开头**加状态横幅（形如 `> ## ✅ 已落地（日期）`）")
        print("   · 未落地 ⇒ 无需处理")
        print("⭐ 依据 MEMORY 写入规范第 6 条：**「写了但已被推翻」比「没写」更危险**")
        return 1
    print("  ✅ 无候选")
    return 0


if __name__ == "__main__":
    sys.exit(main())
