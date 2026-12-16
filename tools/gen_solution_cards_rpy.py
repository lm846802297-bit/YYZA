#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_solution_cards_rpy.py —— 解答卡库 → Ren'Py 游戏数据（v2 配套）

用途：解析 8 个卡库 md 的四段+【实装】卡，生成
  YYZA/game/data/solution_cards.rpy
    define SOLUTION_CARDS = { "<案>-<ID>": dict(...) }
供 systems/hypothesis_system.rpy（假设提交系统）消费。

字段提取规则：
  id       = 案别名-卡ID（如 U1-A4 / U2-W6 / P-P8）
  nature   = 性质栏原文（✅/⭕/⚠️/⛔/🔵）
  layer    = 真解卡关联层（从性质提取 L1-L5，伪解=0）
  status   = 已实装 / 预设⏸ / ⛔不投放 / 背景— / ⛔已回退（【实装】状态列）
  drive    = 驳回所需驱动。默认＝「反证+概要中出现的 Flag」正则推断（H\\d+/R\\d+/U\\d+）；
             🆕 C1 域（鸦 DLC 谱）例外：【实装】行的 `驱动=` 字段**显式覆盖**
             （鸦侧无 H/R/U flag 袋、正则恒空；驱动改用鸦线索袋 `N\\d+`）。
             ⚠️ 实测 399 张卡中 341 张「正则推断 ≠ 驱动=字段」——两者语义本就不同
             （前者＝卡文提及的 Flag，后者＝真正的驳回驱动）⇒ 显式字段
             ⛔ 只能对 C1 域生效；全局优先会静默改掉 337 张既有卡。
  gate     = 提交门控（＝drive 同源：有证据才想得到；真解卡=层钥匙，此处留空由系统按 layer 门控）
⛔ 只读卡库生成数据，不改卡库。
"""
import json
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
LIBS = [
    ("U1", ROOT / "脚本/真相圣经/有翼之暗_伪解答库.md"),
    ("U2", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-2.md"),
    ("U3", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-3.md"),
    ("U4", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-4.md"),
    ("U5", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-5.md"),
    ("U6", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-6.md"),
    ("U7", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-7.md"),
    ("P",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_P系列.md"),
    ("AP", ROOT / "脚本/真相圣经/有翼之暗_伪解答库_A系列.md"),  # 🆕 2026-10-09 外部《解答总集》谱
    # 🆕 2026-10-16 · 鸦 DLC 谱（整合方案 §2.2 B 档／§2.3 编号口径）：
    #   case 域 `C1`，⛔ 不复用主线 U 域。卡库内 ID 写裸 `A1`…`A8`
    #   （CARD_TITLE 不认 `C1-A1` 形态），生成后 _sid ＝ `C1-A1`…`C1-A8`。
    ("C1", ROOT / "脚本/真相圣经/鸦_伪解答库.md"),
]
OUT = ROOT / "YYZA/game/data/solution_cards.rpy"

# ==============================================================================
# 🆕 2026-10-09 · AP（外部《解答总集》谱）卡的**案件归属**（主人裁定「方案 B」）
# -----------------------------------------------------------------------------
# 依据：A 的 §16 各族对应的**案件**（A 的第 1 章「事件骨架」＋ 9.2 逐案表）。
#  ⛔ 只改 UI 归案（case），⛔ 不改 _sid、不改卡内容。
#  📌 全书性的 A（单主体）／B（结构类型）／G（共犯）／X（创作层）保留 "AP"。
# ==============================================================================
AP_CASE_MAP = {
    # 手法轴 F —— 按案
    "AP-F1": "U1",  "AP-F2": "U1",  "AP-F3": "U1",  "AP-F4": "U1",
    "AP-F5": "U1",  "AP-F6": "U1",  "AP-F9": "U1",  "AP-F10": "U1",
    "AP-F12": "U1", "AP-F13": "U1",                     # 密室／毒杀伪装／一人扮两人 → 第一案
    "AP-F7": "U5",  "AP-F11": "U5",                     # 双胞胎假死／心灵感应 → 双胞胎案
    "AP-F8": "U3",                                      # 静马假死 → 静马案
    # 比拟轴 C —— 比拟系统自第一案起
    "AP-C1": "U1",  "AP-C2": "U1",
    # 死亡性质 D —— 雾绘
    "AP-D1": "U7",
    # 身份轴 E —— 「日纱」身份（第六案）
    "AP-E1": "U6",  "AP-E2": "U6",  "AP-E3": "U6",
}

# ==============================================================================
# PATTERN 编号映射（演出层资产）——2026-09-29 v2 定稿
# -----------------------------------------------------------------------------
# 来源：docs/02_系统设计/PATTERN演出集成设计_20260929.md §三「演出全集 11 条」
# 消费方：觉醒结局 PATTERN 剧场演出（pattern_theatre.rpy）
# 归属：随 P 卡走（决策 3-A：pattern_line 归 solution_cards.rpy 每张 P 卡）
#
# ⛔ 只有 13 张 P 卡（P-P1~P-P13）有 pattern_id；其他 U 卡不带此字段
# ⛔ pattern_line 空字符串（""）＝不入演出（元层纹章／已回退）
#    · P-P12 (F-03 家族协助者)：2026-09-29 已回退，不入演出
#    · P-P13 (M-02 料及者)     ：元层纹章，不属于「读者可排除」的假设
#
# 语域：玩家侦探手帐口吻（第二人称「你」为主、第一人称「我」承担手帐作者身份，
#       与 hypothesis_system.rpy _ECHO_VERSED 现有 6 条完全同口吻）
# 长度：60-90 字/条，能读完不烦、能表演完不拖
# 句式：「{PATTERN 编号}，{假设名}——{支撑}。因此矛盾：{反证要点}。」
# ==============================================================================
PATTERN_MAP = {
    "P-P1":  ("F-01", "F-01，双胞胎共谋——他们共占一部《暹罗连体人》。因此矛盾：麦卡托第五天才登场，U-1 到 U-4 他根本不在场。他不能是共犯——他只能是最后一根封口。"),
    "P-P2":  ("F-02", "F-02，夕颜共谋——她是最干净的那一个。因此矛盾：两条血脉在她身上交叉，镇魂曲的作者之血，与镇魂的对象。太干净了，干净得可疑。她不是幸存者，是共犯。"),
    "P-P3":  ("T-01", "T-01，椎月执行解——日纱的戒指，是凶手放的。因此矛盾：这不是解答，是陷阱。凶手用「日纱＝椎月」这句话，把我从他身上引开。戒指是钥匙，不是证据。"),
    "P-P4":  ("K-01", "K-01，多侍摩遗见——他死前启动了这一切。因此矛盾：死人的手只能挥第一刀，不能挥后续六刀。起点是他，执行不是我猜的那个。也不是香月一个人。"),
    "P-P5":  ("M-01", "M-01，木更津代言——他是作者笔下的主人公。因此矛盾：如果书是香月写的，木更津的「预知」只是作者的便利设定。预知不是侦探能力，是廉价的话术。"),
    "P-P5（P5-b）": ("K-02", "K-02，掩护者解——「靠的根本不是推理」。因此矛盾：他提前知道，却处处指错人。不是判断错，是被引导。知道不是护身符——知道反而让他成了靶子。"),
    "P-P7":  ("X-01", "X-01，无人解——没有主谋，比拟是累积的。因此矛盾：委托信与恐吓信，同时送到。必有一个知情者在协调。「无人」两个字，站不住。"),
    "P-P8":  ("D-01", "D-01，第三次错置——斩首让身份可替换。因此矛盾：「可能还有人是假的」永远可以说。可证伪的假设才叫解答——泛化的「可能」，⛔ 不入我的手帐。"),
    "P-P9":  ("D-02", "D-02，未拆之信——伊都察觉了危险。因此矛盾：委托信与恐吓信同时送到。一封求助被截获，一封冒名顶替——有人在替凶手协调叙事。这不是偶然。"),
    "P-P10": ("D-03", ""),  # 待核，不进推理剧场
    "P-P11": ("X-02", "X-02，香月无辜反解——L5 的证据全部可以反解读。因此矛盾：如果证据全部可反解，第五层就不是答案，是疑问。但疑问不会让十一个人死。"),
    # ⛔ 不入演出的 2 张 P 卡（保留 pattern_id 作编号锚，pattern_line 留空）
    "P-P12": ("F-03", ""),   # 2026-09-29 已回退
    "P-P13": ("M-02", ""),   # 元层纹章
}

HEADER = '''# ============================================================================
# data/solution_cards.rpy —— 解答假设卡注册表（假设提交系统数据源）
# ----------------------------------------------------------------------------
# ★ 生成器：tools/gen_solution_cards_rpy.py（从 脚本/真相圣经/伪解答库*.md 自动生成）
#   ⛔ 手改无效——改卡片请改卡库 md 后重跑生成器。
#   ⛔ PATTERN 编号（pattern_id/pattern_line）随 P 卡走，见生成器 PATTERN_MAP。
# ★ 消费方：systems/hypothesis_system.rpy ＋ screens/hypothesis_ui.rpy（手帐「假设」页）
#         ＋ game/systems/pattern_theatre.rpy（觉醒结局 PATTERN 剧场演出，v2 待实装）
# ★ 字段：
#   case/fam  案别与族（U1-A4 = 第一案 A 族 4 号）
#   title/nature/proposer/summary  卡面（手帐详情页展示）
#   rebuttals 反证要点列表（编号文本；提交伪解时逐条展示＝现象层驳回）
#   drive     驳回展示所需 Flag（全部持有时提交→完整驳回；否则→「线索不足」）
#   layer     真解卡关联层（1-5；伪解=0）——真解卡在该层解锁前不显示
#   status    已实装 / 预设⏸ / ⛔不投放 / 背景— / ⛔已回退（⛔ 卡在 UI 中标「已封存」）
#   pattern_id  PATTERN 编号（仅 P 卡有）——六字母分类 F/T/K/D/M/X + 序号
#   pattern_line 「因此矛盾」手帐独白（仅 P 卡有）——演出层资产，玩家侦探手帐口吻
# ============================================================================

define SOLUTION_CARDS = {
'''


def parse_lib(path, alias):
    src = path.read_text(encoding="utf-8")
    lines = src.splitlines()
    cards = []
    i = 0
    card_re = re.compile(r"^####\s+(.+?)\s*｜\s*(.+)$")
    while i < len(lines):
        m = card_re.match(lines[i])
        if m:
            title_full, nature = m.group(1).strip(), m.group(2).strip()
            j = i + 1
            body = []
            while j < len(lines) and not lines[j].startswith("####") and not lines[j].startswith("### ") and not lines[j].startswith("## "):
                body.append(lines[j])
                j += 1
            card = parse_body(title_full, nature, body)
            card["_sid"] = f"{alias}-{next_id(title_full, card)}"
            # 🆕 C1 域（鸦 DLC 谱）专用：【实装】`驱动=` 显式覆盖正则推断。
            #   ⛔ 仅 C1：实测 399 卡中 341 张的「正则推断」与「驱动=字段」不同
            #      （语义不同：前者＝卡文提及的 Flag，后者＝真正的驳回驱动）
            #      ⇒ 全局优先会静默改掉 337 张既有卡。
            _exp = card.pop("drive_explicit", None)
            # 🆕 2026-10-25（主人裁定 B）：AP 域也允许【实装】`驱动=` 显式覆盖。
            #   依据：AP 域 43 张卡实测「正则推断 == 源文档驱动=」**43/43 全一致**
            #   ⇒ 启用显式覆盖是**零副作用**的（不会静默改掉任何既有卡）。
            #   动机：AP-X6「麦卡托知道自己是椎月之子」须加门槛（C1 不剧透，
            #   该事实 d7_church.rpy:1345 第 7 天才揭）。⛔ 只此一处，其余 X 卡不变。
            if alias in ("C1", "AP") and _exp:
                card["drive"] = sorted(set(_exp))
            # 🔴 2026-10-27（判据 35vk · 主人 m02106 授权裁定）：**丙型卡 ⛔ 不得带驳回驱动**。
            #   宪法「丙型永不裁定」⇒ drive 非空会让 hs_submit 判 rejected（＝裁定）。
            #   但 AP-X6 需要「持 R16 才出现」的不剧透门槛（d7_church.rpy:1345 第 7 天才揭）
            #   ⇒ 把显式 `驱动=` 改挂在**可见性门槛** `gate`，drive 归空（两职分开）。
            if "不可证伪" in card["nature"]:
                _g = sorted(set(_exp or card["drive"]))
                if _g:
                    card["gate"] = _g
                card["drive"] = []
            if card["_sid"] == "P-P10":
                card.update({
                    "title": "P10 apparatus pending",
                    "nature": "pending hypothesis",
                    "proposer": "not in runtime",
                    "summary": "Candidate apparatus hypothesis; mechanism and physical feasibility are unverified. U11 is timeline evidence only.",
                    "rebuttals": ["Pending only; no ending variant, annotation, or runtime gate."],
                    "drive": ["H22", "H23", "R02"],
                    "layer": 0,
                    "status": "pending_not_implemented",
                })
            cards.append(card)
            i = j
            continue
        i += 1
    return cards


def next_id(title_full, card):
    cid = title_full.split("·")[0].strip()
    cid = re.sub(r"^U\d-", "", cid)
    sm = re.search(r"（(P5-b)）", title_full)   # P5-b 消歧（与 P5 键冲突）
    if sm:
        cid += "（" + sm.group(1) + "）"
    return cid


def parse_body(title_full, nature, body):
    text = "\n".join(body)
    card = {
        "title": title_full.split("·", 1)[1].strip() if "·" in title_full else title_full,
        "nature": nature,
        "proposer": "",
        "summary": "",
        "rebuttals": [],
        "drive": [],            # 正则推断（H/R/U）
        "drive_explicit": [],   # 🆕 【实装】`驱动=` 显式声明（仅 C1 域生效）
        "layer": 0,
        "status": "预设⏸",
    }
    sec = None
    for ln in body:
        s = ln.strip()
        if s.startswith("【提出者】"):
            sec = "proposer"; card["proposer"] = s[len("【提出者】"):].strip(); continue
        if s.startswith("【假设的概要】"):
            if card["summary"]:
                raise ValueError(f"{title_full} 出现第二段假设概要，请检查是否漏写下一张卡的标题")
            sec = "summary"
            card["summary"] = s[len("【假设的概要】"):].strip()
            continue
        if s.startswith("【反证（要点）】"):
            sec = "rebut"; continue
        if s.startswith("【投放】"):
            sec = "deploy"; card["deploy"] = s[len("【投放】"):].strip(); continue
        if s.startswith("【实装】"):
            sec = "impl"
            sm = re.search(r"状态=([^｜]+)", s)
            if sm:
                card["status"] = sm.group(1).strip()
            # 🆕 驱动列：显式声明（例 `驱动=H21/H20`／`驱动=H18/H19 展示`／`驱动=N10`）
            #    ⚠️ 允许中文后缀（「展示」等）⇒ 只留 `[A-Z]\d{2}` 记号
            dm = re.search(r"驱动=([^｜]+)", s)
            if dm:
                card["drive_explicit"] = sorted(set(re.findall(r"[A-Z]\d{2}", dm.group(1))))
            continue
        if sec == "summary" and s and not s.startswith("【"):
            card["summary"] += s
        elif sec == "proposer" and s and not s.startswith("【"):
            card["proposer"] += s
        elif sec == "rebut":
            rm = re.match(r"^[①②③④⑤⑥⑦⑧⑨⑩]\s*(.*)$", s)
            if rm:
                card["rebuttals"].append(rm.group(1).strip())
    # drive：反证+概要中出现的 Flag
    flags = set()
    for pat in (text, card["summary"]):
        flags.update(re.findall(r"\b(?:H|R|U)\d{2}\b", pat))
    card["drive"] = sorted(flags)
    # layer：真解卡
    lm = re.search(r"L([1-5])", nature)
    if lm and ("✅" in nature or "L4/L5" in nature or "各层默认" in nature):
        card["layer"] = int(lm.group(1))
    return card


def esc(s):
    return s.replace('\\', '\\\\').replace('"', '\\"').replace("\n", " ").replace("​", "")


def gen():
    all_cards = []
    for alias, path in LIBS:
        if not path.exists():
            print(f"⛔ 缺 {path.name}"); continue
        for c in parse_lib(path, alias):
            c["case"] = alias
            # 🆕 2026-10-09（主人裁定「方案 B」）：AP 卡**按案件并入**对应 U 案，
            #    与同案的 U 卡并列（玩家看到的是"本案还有这些猜想"），
            #    ⛔ 不改 _sid（仍是 AP-xx，避免与 U1-A1 等撞号）。
            #    全书性的 A/B/G/X 保留 "AP"（由 UI 侧映射为可读名）。
            if alias == "AP":
                c["case"] = AP_CASE_MAP.get(c["_sid"], "AP")
            c["fam"] = c["_sid"].split("-", 1)[1][:1]   # 卡 ID 首字母＝族（A/B/C/W/M/S/P）
            all_cards.append(c)
    out = [HEADER]
    for c in all_cards:
        rid = c["_sid"]
        rb = ", ".join(f'"{esc(r)}"' for r in c["rebuttals"]) or ''
        dv = ", ".join(f'"{f}"' for f in c["drive"])
        gv = ", ".join(f'"{f}"' for f in (c.get("gate") or []))
        gt = f", gate=[{gv}]" if gv else ""
        # PATTERN 编号与独白（仅 P 卡带，见 PATTERN_MAP）
        # ⛔ 不写行内注释——Ren'Py 注释会吞掉行尾 `)` 造成括号不平衡（2026-09-29 踩坑）
        pm = PATTERN_MAP.get(rid)
        if pm:
            pid, ptext = pm
            tail = f', pattern_id="{pid}", pattern_line="{esc(ptext)}"'
        else:
            tail = ""
        out.append(
            f'    "{rid}": dict(case="{c["case"]}", fam="{c["fam"]}", title="{esc(c["title"])}", '
            f'nature="{esc(c["nature"])}", proposer="{esc(c["proposer"])}", summary="{esc(c["summary"])}", '
            f'rebuttals=[{rb}], drive=[{dv}]{gt}, layer={c["layer"]}, status="{esc(c["status"])}"{tail}),'
        )
    out.append("}\n")
    OUT.write_text("\n".join(out), encoding="utf-8", newline="")
    return len(all_cards)


if __name__ == "__main__":
    # fam 提取：从标题 ID 前字母
    import sys
    guard()   # 🔴 判据 36as
    n = gen()
    print(f"✅ {OUT.relative_to(ROOT)} 生成（{n} 卡）")
