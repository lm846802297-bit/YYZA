#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_hypothesis_cards.py —— 假设卡四段式质检钩子（P0-1 配套）

用途：扫描《伪解答库》中的假设卡条目，校验其是否符合
《docs/02_系统设计/假设卡四段式格式规范_20260929.md》定义的四段式：
    【提出者】【假设的概要】【反证（要点）①②③④】【投放】

校验项（每张卡）：
  1. 四段标记齐全（缺任一段记 1 违规）
  2. 反证段每条要点以编号圈（①-⑳）开头（无编号记 1 违规）
  3. 每条要点内至少一个回指：Flag（H/R/U/P/A/B/M 系列·L 行号·D-20·§x.x）
     —— 显式豁免行「设计内豁免」不受此限

退出码＝违规总数（0＝全绿）。只读，不修改任何文件。

用法：
    python tools/check_hypothesis_cards.py                 # 默认扫伪解答库
    python tools/check_hypothesis_cards.py <其他md路径>     # 扫任意文档
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ---- 配置 ----
DEFAULT_TARGET = Path(__file__).resolve().parent.parent / "脚本" / "真相圣经" / "有翼之暗_伪解答库.md"

CARD_TITLE = re.compile(
    r"^####\s+((?:[A-Z]-?\d+)|(?:U\d+-[A-Z]\d+)|(?:U1-M\d+)|(?:P-[A-Z]\d+))\s*(?:·|\u3000)"
)   # #### A4 · / #### U2-E11 · / #### M3 · / #### P-01 ·
    # 🔴 2026-10-10 修：原正则只认「·」分隔且 ID 不含「P-A1」形式 ⇒
    #    `有翼之暗_伪解答库_AP-P系列.md`（用 `#### P-A1　标题`·全角空格）
    #    的 **37 张卡被静默跳过**，检查器报「全部 0 张卡合规」＝**假通过**。
    #    ⇒ 补 `P-[A-Z]\d+` ID 形式 ＋ 接受全角空格 `\u3000` 作分隔符。
SECTION_MARKS = ["【提出者】", "【假设的概要】", "【反证（要点）】", "【投放】", "【实装】"]

# ---- 🆕 格式档案（2026-10-10）：两种卡型按各自规格检查 ----
# ① 标准伪解答卡（A/U/P/Q 系列）——ID 不含「P-字母数字」
# ② AP-P 登记格式（外部《解答总集》§16 → tools/gen_ap_series_cards.py 生成）
#    ID 形如 `P-A1`，段名与实装字段集均不同 ⇒ 用独立档案检查（⛔ 不是豁免）
AP_P_ID = re.compile(r"^P-[A-Z]\d+$")
SECTION_MARKS_AP = ["【构造】", "【推理链】", "【否证】", "【留档价值】", "【实装】"]
CIRCLED = re.compile(r"^[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]\s*")
EXEMPT_PAT = re.compile(r"设计内豁免")

# 【实装】五元组校验（v2）：载体=xxx ｜ 挂点=xxx ｜ 门控=xxx ｜ 驱动=xxx ｜ 状态=xxx
IMPL_CARRIER = {"menu", "台词", "内心", "RC", "背景", "勘验", "—",
                "演出", "追记", "演出＋追记", "演出独白", "反结局独白",
                "C.3b 手帐批注", "C.3b 批注", "前史段追加",
                "手帐假设卡",
                "档案页「解答」（只读）"}  # AP-P 登记格式的只读载体（2026-10-10 加）
IMPL_STATUS_OK = re.compile(r"已实装|预设⏸|⛔不投放|⛔已回退|背景—|已登记|⏸待鸦DLC独立手账接线")
IMPL_FIELDS = ["载体=", "挂点=", "门控=", "驱动=", "状态="]
# AP-P 的实装只 4 字段（⛔ 无「挂点」——载体是只读档案页，无挂点概念）
IMPL_FIELDS_AP = ["载体=", "门控=", "驱动=", "状态="]

# 回指模式：Flag / 原作行号 / 裁定引用 / 系列内互引
BACKREF = re.compile(
    r"(?:\b[HRU]\d{2}\b)"          # H05 / R08 / U1-M5(含 U\d) — 宽松匹配
    r"|\bP\d{1,2}\b"               # P1..P15 现象编号（含 U2-P07 中的 P07）
    r"|\bU\d-[A-Z]\d{1,2}\b"       # U2-E11 / U3-G5 等跨案条目互引
    r"|\b[ABC]\d{1,2}\b"           # A4 / B3 / C7 系列内互引
    r"|\bW\d\b"                    # W1–W9 WHY-密室类型互引（⛔ 不写 D1-D9，撞裁定号）
    r"|\bU1-M\d+\b"
    r"|\bL\d{3,5}\b"               # 原作行号 L8398
    r"|\bL\d{3,5}[-–]\d{3,5}\b"
    r"|\bD-20\b"
    r"|§[\d.]+"                    # §5.3 / §二 —— ⛔ 不能加 \b：§ 是非词字符，\b§ 永远失配
    r"|F\.6|H\.0\.\d"
)
# U1-M5 的 U\d{2} 匹配不到（U1-M5），单独补
BACKREF_U1M = re.compile(r"\bU1-M\d+\b")
# 「事实层」豁免：原作事实层陈述（0.3 禁区）不做行号回指
EXEMPT_FACT = re.compile(r"事实层")


def check_cards(text: str):
    """返回 (违规数, 明细行列表, 卡片总数)"""
    lines = text.splitlines()
    violations = 0
    details = []
    n_cards = 0

    # 定位每张卡的行区间
    card_starts = [i for i, ln in enumerate(lines) if CARD_TITLE.match(ln)]
    for idx, start in enumerate(card_starts):
        n_cards += 1
        end = card_starts[idx + 1] if idx + 1 < len(card_starts) else len(lines)
        title = lines[start].lstrip("# ").strip()
        body = lines[start:end]

        # ---- 🆕 选定格式档案 ----
        _m = CARD_TITLE.match(lines[start])
        _cid = _m.group(1) if _m else ""
        is_ap = bool(AP_P_ID.match(_cid))
        marks = SECTION_MARKS_AP if is_ap else SECTION_MARKS
        fields = IMPL_FIELDS_AP if is_ap else IMPL_FIELDS

        # 1) 五段齐全（按档案：标准卡／AP-P 登记格式）
        joined = "\n".join(body)
        for mark in marks:
            if mark not in joined:
                violations += 1
                details.append(f"[缺段] {title} → 缺 {mark}")

        # 1b) 【实装】五元组合法性
        impl_line = next((ln for ln in body if ln.strip().startswith("【实装】")), "")
        if impl_line:
            for f in fields:
                if f not in impl_line:
                    violations += 1
                    details.append(f"[实装缺字段] {title} → 缺 {f}")
            cm = re.search(r"载体=([^｜]*)", impl_line)
            if cm:
                # 组合载体合法（menu＋RC／台词＋内心 等）：按 ＋ 拆分逐一校验
                parts = [x.strip() for x in cm.group(1).split("＋")]
                bad = [x for x in parts if x not in IMPL_CARRIER]
                if bad:
                    violations += 1
                    details.append(f"[实装载体非法] {title} → 「{cm.group(1).strip()}」")
            sm = re.search(r"状态=([^｜]*)", impl_line)
            if sm and not IMPL_STATUS_OK.search(sm.group(1)):
                violations += 1
                details.append(f"[实装状态非法] {title} → 「{sm.group(1).strip()}」")

        # 2) 反证段编号 + 3) 回指
        in_proof = False
        proof_lines = []
        for ln in body:
            if "【反证（要点）】" in ln:
                in_proof = True
                continue
            if in_proof and (ln.strip().startswith("【") or ln.strip() == "---" or ln.startswith("#")):
                in_proof = False  # 进入下一段 / 卡片结束（分隔线或新标题）
            if in_proof:
                proof_lines.append(ln)

        for ln in proof_lines:
            s = ln.strip()
            if not s or s.startswith(">") or s.startswith("|"):
                continue  # 引用块/表格行不强制编号
            if not CIRCLED.match(s):
                violations += 1
                details.append(f"[未编号] {title} → 「{s[:40]}…」" if len(s) > 40 else f"[未编号] {title} → 「{s}」")
                continue
            if EXEMPT_PAT.search(s) or EXEMPT_FACT.search(s):
                continue  # 豁免行（设计内豁免／原作事实层）允许无回指
            if not (BACKREF.search(s) or BACKREF_U1M.search(s)):
                violations += 1
                disp = s[:40] + "…" if len(s) > 40 else s
                details.append(f"[无回指] {title} → 「{disp}」")

    return violations, details, n_cards


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TARGET
    if not target.exists():
        print(f"⛔ 目标不存在: {target}")
        return 1
    text = target.read_text(encoding="utf-8")
    violations, details, n_cards = check_cards(text)

    print("=" * 66)
    print("假设卡四段式质检（check_hypothesis_cards）")
    print("=" * 66)
    print(f"目标: {target.name}")
    print(f"卡片总数: {n_cards}")
    # ---- 🆕 安全网（2026-10-10）：0 张卡 ⇒ ⛔ 不是「合规」，是「没查」----
    # 踩坑：`AP-P系列.md` 因标题格式不匹配被静默跳过，旧版报
    #       「✅ 全部 0 张卡合规」＝**假通过**（真实情况是 37 张卡从未被检查）。
    if n_cards == 0:
        print("⚠️ 未匹配到任何卡 —— ⛔ 这**不是**「合规」，而是**没查**！")
        print("   请核对标题格式：标准卡 `#### <ID> · 标题`｜AP-P `#### P-A1　标题`")
        print("=" * 66)
        return 2
    if violations == 0:
        print(f"✅ 全部 {n_cards} 张卡合规：四段齐全 / 反证编号化 / 回指到位")
    else:
        print(f"⛔ 违规 {violations} 处：")
        for d in details:
            print(f"  - {d}")
    print("=" * 66)
    return violations


if __name__ == "__main__":
    sys.exit(main())
