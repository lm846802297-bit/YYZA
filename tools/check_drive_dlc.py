#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_drive_dlc.py —— P4 乙案·鸦卡 drive 读袋与主线隔离门禁（8 断言）。

背景（2026-10-17 裁定链）：主人 m05999–m06066 乙案三决策（读源切换／hs_submit 不写鸦袋／
thought 兜底不改）＋ m05438「鸦DLC不要接主线手账」＋ m05454「鸦可以接入自己的手账」。
鸦卡（case=C1，8 张）线索在独立袋 store.nohu_clues（nohu_has），⛔ 不读主线 store.collected
（has）；驱动经【实装】行 `驱动=` 显式声明（生成器仅对 C1 域覆盖，⛔ 全局正则不加 N——
否则主线卡会串鸦袋、has(N##) 恒 False 打断主线驳回）。

断言（rc＝不通过数）：
    A hs_drive_state：C1 驱动读源＝nohu_has（三元分支），非 C1 仍 has（向后兼容）
    B hs_visible：C1 主线手账面直接 return False（假设页／线索墙／hs_stats／hs_case_heat
       等聚合一处关死＝全线隔离；⛔ 不做 AP 式 drive 门控——放行＝主线早手帐直见村中内容）
    C hs_cases：案别筛选不返 C1（主线假设页无「村中所见」按钮）
    D hs_check_resonance：C1 跳过共振（G 防线：⛔ 不发主线 C_推理共振、toast 不漏内部编号）
    E 生成器：drive_explicit 抽取 ＋ alias∈(C1[,AP]) 显式覆盖分支在场（in-元组形态＝主人 10-25 裁定 B；2026-11-01 随生成器同步）
    F hs_submit：⛔ 无 nohu_gain 调用（决策②）＋ "thought" 兜底在场（决策③）
    G 数据侧：C1 卡 drive 全为 N 形态且 ⊆ NOHU_CLUES 注册键；非 C1 卡 drive ⛔ 零 N##
    H 发放路径：C1 卡每一个挂上的 N 驱动都必须真的拿得到（site 表 clue_id 或任一 .rpy 里
       nohu_gain —— ⛔ 防「挂到永远拿不到的线索 ⇒ 驱动恒 partial 的死驱动」，判据 35ba 可达性）

阳性对照 tools/ctrl_drive_dlc.py（差分式：8 注入逐一 Δ=+1）。
退出码：0＝全绿；N＝不通过断言数（门禁口径）。
"""
import io
import os
import re
import sys

# 🔴 35hk：非 GBK 字符（⇒ ⛔）在 GBK 管道下会 UnicodeEncodeError ⇒ 假红
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYS_REL = os.path.join("YYZA", "game", "systems", "hypothesis_system.rpy")
CARDS_REL = os.path.join("YYZA", "game", "data", "solution_cards.rpy")
CLUES_REL = os.path.join("YYZA", "game", "data", "nohu_clues.rpy")
GEN_REL = os.path.join("tools", "gen_solution_cards_rpy.py")
SITES_REL = os.path.join("YYZA", "game", "data", "nohu_sites.rpy")


def _read(rel):
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        return None
    return io.open(p, encoding="utf-8").read()


def _body(text, name):
    """取 `    def name(` 函数体（init python 内 4 空格 def；到同级 def／块外为止）。"""
    if text is None:
        return None
    lines = text.splitlines()
    start = None
    for i, l in enumerate(lines):
        if l.startswith("    def %s(" % name):
            start = i
            break
    if start is None:
        return None
    end = start + 1
    while end < len(lines):
        l = lines[end]
        if l.startswith("    def ") or (l.strip() and not l.startswith(" ")):
            break
        end += 1
    return "\n".join(lines[start:end])


def _grant_tokens():
    """收集「有发放路径」的 N 号（H 断言用）。

    两条合法路径：① 探索面 site 表 `"clue_id": "Nxx"`（经 nohu_explore 的 nohu_gain 发放）；
    ② 任一 .rpy 里直接 `nohu_gain("Nxx")`（章段／结局段发放）。
    ⛔ 只扫 YYZA/game 下的 .rpy（含 systems/data/script）；跳过 saves/cache/__pycache__。
    🔴 2026-10-18 补（§五 门控批实证）：跳过 `_` 前缀一次性探针件（`.gitignore:63
    YYZA/game/_*.rpy`）——探针里的 `nohu_gain("N10")` 不是玩家可达的发放路径，
    算进来会吃掉 H 断言的阳性对照（实测：删 site 行后 Δ=0 ⇒ ctrl_drive_dlc H 打不红）。
    """
    got = set()
    sites = _read(SITES_REL)
    if sites:
        got |= set(re.findall(r'"clue_id"\s*:\s*"(N\d{2})"', sites))
    base = os.path.join(ROOT, "YYZA", "game")
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs
                   if not d.startswith(".") and d not in ("saves", "cache", "__pycache__")]
        for f in sorted(files):
            if not f.endswith(".rpy") or f.startswith("_"):
                continue
            t = _read(os.path.relpath(os.path.join(root, f), ROOT))
            if t:
                got |= set(re.findall(r'nohu_gain\(\s*"(N\d{2})"', t))
    return got


def run_checks(sys_t, cards_t, clues_t, gen_t, granted=None):
    """返回失败断言行列表（空＝全绿）。"""
    fails = []

    # A 读源三元分支
    b = _body(sys_t, "hs_drive_state")
    if b is None or 'nohu_has(_f) if card.get("case") == "C1" else has(_f)' not in b:
        fails.append("A hs_drive_state 读源分支缺失（C1 ⇒ nohu_has 三元式；⛔ 整体改读会断主线向后兼容）")

    # B hs_visible C1 隔离
    b = _body(sys_t, "hs_visible")
    if b is None or 'if str(card.get("case", "")) == "C1":\n            return False' not in b:
        fails.append("B hs_visible C1 隔离缺失（直接 return False；主线假设页/线索墙/聚合会泄鸦卡）")

    # C hs_cases 排除
    b = _body(sys_t, "hs_cases")
    if b is None or 'and _c != "C1"' not in b:
        fails.append("C hs_cases 未排除 C1（主线筛选泄「村中所见」按钮 ⇒ 违 m05438）")

    # D 共振 G 防线
    b = _body(sys_t, "hs_check_resonance")
    if b is None or 'if _case == "C1":\n                continue' not in b:
        fails.append("D hs_check_resonance C1 跳过缺失（G 防线：共振会发主线 C_推理共振线索）")

    # E 生成器 C1 显式覆盖
    if gen_t is None:
        fails.append("E 生成器文件缺失")
    elif 'card["drive_explicit"]' not in gen_t or not re.search(
            r'if alias\s*(?:==\s*"C1"|in\s*\([^()]*"C1"[^()]*\))\s*and\s*_exp\s*:', gen_t):
        fails.append("E 生成器显式驱动覆盖分支缺失（drive_explicit 抽取 或 alias→_exp 覆盖分支）")

    # F hs_submit 决策②③
    b = _body(sys_t, "hs_submit")
    if b is None:
        fails.append("F hs_submit 函数缺失")
    else:
        if "nohu_gain" in b:
            fails.append("F hs_submit 含 nohu_gain（决策②：⛔ 提交只记录结果，不写鸦袋）")
        if '"thought"' not in b:
            fails.append("F hs_submit 缺 \"thought\" 兜底（决策③：drive 空 → thought 正确）")

    # G 数据侧 N 只进 C1 且必须已注册
    if cards_t is None or clues_t is None:
        fails.append("G 产物或鸦线索袋文件缺失：%s / %s" % (CARDS_REL, CLUES_REL))
    else:
        registered = set(re.findall(r'"(N\d{2})"\s*:', clues_t))
        if not registered:
            fails.append("G NOHU_CLUES 未解析出任何 N 注册键 —— ⛔ 这不是合规，是没查到")
        else:
            vios = []
            for m in re.finditer(r'"([^"]+)": dict\(case="([^"]*)"[^\n]*?drive=\[([^\]]*)\]', cards_t):
                sid, case, dv = m.group(1), m.group(2), m.group(3)
                toks = re.findall(r'"([^"]+)"', dv)
                if case == "C1":
                    for t in toks:
                        if not re.fullmatch(r"N\d{2}", t):
                            vios.append("%s drive 非 N 形态：%s（鸦袋专线）" % (sid, t))
                        elif t not in registered:
                            vios.append("%s drive=%s 未注册 NOHU_CLUES（占位驱动⇒恒 partial 源）" % (sid, t))
                else:
                    for t in toks:
                        if re.fullmatch(r"N\d{2}", t):
                            vios.append("主线卡 %s 串鸦袋 N：%s（全局正则不得加 N）" % (sid, t))
            fails.extend("G 数据侧：" + v for v in vios)

    # H 发放路径可达（⛔ 死驱动防线）
    if cards_t is None:
        fails.append("H 产物文件缺失：%s" % CARDS_REL)
    else:
        gh = _grant_tokens() if granted is None else granted
        if not gh:
            fails.append("H 未解析出任何 N 发放路径 —— ⛔ 这不是合规，是没查到")
        else:
            for m in re.finditer(r'"([^"]+)": dict\(case="C1"[^\n]*?drive=\[([^\]]*)\]', cards_t):
                sid, dv = m.group(1), m.group(2)
                for t in re.findall(r'"(N\d{2})"', dv):
                    if t not in gh:
                        fails.append("H %s drive=%s 无发放路径（site 表无 clue_id、全库无 nohu_gain）"
                                     " ⇒ 玩家永远拿不到 ⇒ 驱动恒 partial" % (sid, t))

    return fails


def main():
    sys_t = _read(SYS_REL)
    cards_t = _read(CARDS_REL)
    clues_t = _read(CLUES_REL)
    gen_t = _read(GEN_REL)
    if sys_t is None or gen_t is None:
        print("❌ 目标文件缺失：%s / %s" % (SYS_REL, GEN_REL))
        return 2

    fails = run_checks(sys_t, cards_t, clues_t, gen_t)
    print("=" * 70)
    print("P4 乙案·鸦卡 drive 读袋与主线隔离（check_drive_dlc）")
    print("=" * 70)
    if fails:
        for f in fails:
            print("❌ " + f)
        print("-" * 70)
        print("❌ 不通过 %d 条 —— 阳性对照 ctrl_drive_dlc.py 应能逐条打红" % len(fails))
        return len(fails)
    print("✅ 8 断言全绿：读源/隔离/筛选/共振/生成器/提交/数据/发放路径 侧一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
