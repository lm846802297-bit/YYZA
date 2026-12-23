# -*- coding: utf-8 -*-
"""
verify_formal_spec.py —— 形式化规范 × 游戏数据 一致性校验（接入设计 §3.2 断言集）

三重交叉核对：
  ① 规范 md 自身结构（三池行数 / §7.2 层门 / §9 公理数 / §2.2 禁区数）
  ② solution_proofs.rpy（67 键 + kind 分布硬基线）↔ 规范状态逐条映射
  ③ truth_bible_ontology.json（生成器产物）↔ md 计数一致（防 md 更新后 JSON 过期）
  ④ 游戏侧：层门=clue_combinations 现值、卡库命名空间(A-26)、丙型永不裁定(A-6/27.5)、
     陷阱非解(A-23)、P12 禁复活(A-25)、结局槽位不扩(A-9)

用法：python tools/verify_formal_spec.py   （全过退出码 0；任一 FAIL 退出码 1）
基线：2026-10-09 · 占位卡 WARN 项待 P0-1 完成后归零
"""
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "脚本" / "真相圣经" / "真相圣经_形式化规范.md"
PROOFS = ROOT / "YYZA" / "game" / "data" / "solution_proofs.rpy"
CARDS = ROOT / "YYZA" / "game" / "data" / "solution_cards.rpy"
CLUES = ROOT / "YYZA" / "game" / "data" / "clue_combinations.rpy"
EVARIANTS = ROOT / "YYZA" / "game" / "data" / "ending_variants.rpy"
JSN = ROOT / "脚本" / "真相圣经" / "truth_bible_ontology.json"

lines = SPEC.read_text(encoding="utf-8").splitlines()
text = "\n".join(lines)
fails, warns = [], []


def check(cond, name, detail=""):
    if cond:
        print("PASS", name)
    else:
        print("FAIL", name, detail)
        fails.append(name)


# ════════ ① 规范 md 结构 ════════
h_rows = [l for l in lines if re.match(r"^\| H\d{1,2} \| ", l)]
ap_rows = [l for l in lines if re.match(r"^\| A-P-[A-G]\d{1,2} \| ", l)]
ax_rows = [l for l in lines if re.match(r"^\| A-X\d \| ", l) and not l.startswith("| ID")]
check(len(h_rows) == 20, "规范 H 逐条行=20", len(h_rows))
check(len(ap_rows) == 37, "规范 A-P 逐条行=37", len(ap_rows))
check(len(ax_rows) == 6, "规范 A-X 逐条行=6", len(ax_rows))

spec_gates = {}
for l in lines:
    m = re.match(r"^\| L(\d) \| \{(.+?)\} \|", l)
    if m:
        spec_gates[f"L{m.group(1)}"] = tuple(x.strip() for x in m.group(2).split(","))
check(spec_gates == {"L1": ("R01", "R02"), "L2": ("R05", "R26"),
                "L3": ("R06", "R07", "R25"),
                "L4": ("R08", "R09", "R10"), "L5": ("R11", "R12", "R13")},
          "规范 §7.2 层门＝圣经 A.3/D.2/C.4.1 现值（L1 含 R02／2026-10-10 卷 4 审计）", spec_gates)

rules = re.findall(r"^║  (A-\d+′?)\s", text, re.M)
check(len(rules) == 26 and rules[0] == "A-1" and "A-26" in rules,
      "规范 §9 公理 A-1~A-26 齐（26）", f"{len(rules)} 条")

cons = re.findall(r"^\| \*\*(C-\d)\*\* \|", text, re.M)
check(len(cons) == 5, "规范 §2.2 禁区 C-1~C-5 齐", len(cons))

# ════════ ② solution_proofs.rpy：键与 kind 硬基线 ════════
rp = PROOFS.read_text(encoding="utf-8").splitlines()
kinds, cur = {}, None
for l in rp:
    # QA216：proof 键与卡号键统一全键捕获（⛔ 窄正则静默漏非 ASCII 变体）
    m = re.match(r'^    "([^"]+)": dict\($', l)
    if m:
        cur = m.group(1)
        continue
    m = re.search(r'kind="(\w+)"', l)
    if m and cur:
        kinds[cur] = m.group(1)
        cur = None

_g = lambda fmt, rng: {fmt % i for i in rng}
EXPECTED = {}
EXPECTED |= {k: "refuted" for k in
             ["L1", "L3", "H1", "H2", "H3", "H5", "H9", "H11", "H14", "H15",
              "H17", "H18", "H19", "H20"]}
EXPECTED |= {k: "refuted" for k in
             _g("A-P-A%d", range(1, 10)) | _g("A-P-B%d", range(1, 5)) |
             {"A-P-C2"} | _g("A-P-E%d", range(1, 4)) |
             _g("A-P-F%d", range(1, 6)) | _g("A-P-F%d", range(7, 14)) |
             _g("A-P-G%d", range(1, 4))}
EXPECTED |= {k: "open" for k in ["L2", "L4", "H10", "H12",
                                  "A-P-B5", "A-P-D1", "A-P-F6"]}
EXPECTED |= {k: "unfalsifiable" for k in {"H7", "H8", "H16"} | _g("A-X%d", range(1, 7))}
EXPECTED |= {"H13": "pending", "A-P-C1": "pending",
             "H6": "trap", "H4": "fact", "A-P-A10": "boundary"}

check(len(kinds) == 67, "proof 键=67", len(kinds))
check(set(kinds) == set(EXPECTED), "proof 键集合与期望完全一致",
      f"缺={sorted(set(EXPECTED)-set(kinds))} 多={sorted(set(kinds)-set(EXPECTED))}")
mismatch = {k: (kinds.get(k), v) for k, v in EXPECTED.items() if kinds.get(k) != v}
check(not mismatch, "proof kind 分布硬基线（46/7/9/2/1/1/1）", mismatch)

# proof kind ↔ 规范状态逐条映射
L_MARK = {
    "L1": ("L1/L3＝`qualified` 但 `is_step`", "refuted"),
    "L3": ("L1/L3＝`qualified` 但 `is_step`", "refuted"),
    "L2": ("L2＝`qualified`＋`is_step`＋`classified(falsification_pending)`", "open"),
    "L4": ("L4＝`qualified`＋`classified(falsification_pending)`", "open"),
}


def spec_status_cell(ident):
    for l in lines:
        if re.match(rf"^\| {re.escape(ident)} \| ", l):
            cells = re.split(r"(?<!\\)\|", l)
            return cells[-2].strip()
    return None


kind_ok = True
bad = []
for sid, kd in kinds.items():
    if sid in L_MARK:
        marker, want = L_MARK[sid]
        if kd != want or marker not in text:
            kind_ok = False
            bad.append((sid, kd, "纵轴标记缺失或 kind 不符"))
        continue
    cell = spec_status_cell(sid) if not sid.startswith("A-X") else "unfalsifiable"
    if cell is None:
        kind_ok = False
        bad.append((sid, "规范无此行"))
        continue
    eliminated = ("eliminated" in cell) and ("∉ eliminated" not in cell)
    cls = set(re.findall(r"classified\((\w+)\)", cell))
    if kd == "refuted":
        ok = eliminated or sid in ("L1", "L3")
    elif kd == "open":
        ok = "falsification_pending" in cls
    elif kd == "pending":
        ok = "pending_attribution" in cls
    elif kd == "boundary":
        ok = "boundary" in cls
    elif kd == "unfalsifiable":
        ok = "unfalsifiable" in cls or sid.startswith("A-X")
    elif kd == "trap":
        ok = "`Trap`" in cell
    elif kd == "fact":
        ok = "fact_claim" in cls
    else:
        ok = False
    if not ok:
        kind_ok = False
        bad.append((sid, kd, cell))
check(kind_ok, "proof kind ↔ 规范状态逐条一致", bad[:5])

# ════════ ③ JSON ↔ md 计数 ════════
js = {"entities": {"runtime_key_map": []}, "counts": {}, "gates": {}}
if not JSN.exists():
    check(False, "truth_bible_ontology.json 存在", "缺文件——先跑 gen_truth_bible_json.py")
else:
    js = json.loads(JSN.read_text(encoding="utf-8"))
    c = js["counts"]
    check(c["solutions_distinct"] == 93 and c["pool_b"] == 63,
          "JSON 实例数 93＝池A30＋池B63", c.get("solutions_distinct"))
    check(c["proofs"] == 67 and c["rules"] == 26 and c["gates"] == 5,
          "JSON proofs/rules/gates = 67/26/5", c)
    check(c["eliminated"] == 45, "JSON eliminated=45（池B 44＋Q10 作废 1）",
          c.get("eliminated"))
    jgates = {k: tuple(v) for k, v in js["gates"].items()}
    check(jgates == spec_gates, "JSON gates ↔ 规范 §7.2")
    jpk = {s["id"]: s.get("proof_kind") for s in js["entities"]["solutions"]
           if s["pool"] == "B"}
    check(all(jpk.get(k) == v for k, v in kinds.items() if k in jpk)
          and len([k for k in jpk if jpk[k]]) == 63,
          "JSON proof_kind ↔ rpy 交叉一致（池 B 63 条）")
    check(len(js["entities"]["runtime_key_map"]) >= 8, "JSON 池 C 键映射行 ≥8")

# ════════ ④ 游戏侧断言 ════════
# 层门：规范 ↔ 游戏 clue_combinations
clue_txt = CLUES.read_text(encoding="utf-8")
m = re.search(r"define LAYER_CONFIRMATION_GROUPS = \{(.*?)\n\}", clue_txt, re.S)
game_gates = {}
if m:
    for gid, body in re.findall(r"(\d):\s*\[([^\]]*)\]", m.group(1)):
        game_gates[f"L{gid}"] = tuple(
            x.strip().strip('"') for x in body.split(",") if x.strip())
check(game_gates == spec_gates, "游戏 LAYER_CONFIRMATION_GROUPS ↔ 规范 §7.2", game_gates)

# 卡库
cards_txt = CARDS.read_text(encoding="utf-8")
# QA215：卡号键允许全角括号变体（如 P-P5（P5-b））；⛔ 用 [\w\-]+ 会静默漏掉它
card_keys = re.findall(r'^    "([^"]+)": dict\(', cards_txt, re.M)
# 🆕 2026-10-16 · `C1-` ＝ 鸦 DLC 谱独立 case 域（整合方案 §2.3：⛔ 不复用主线 U 域）。
#     A-26 射程＝主线规范（AP-/P-P/U- 三域）；鸦卡为新增独立域，在此显式开洞。
bad_ns = [k for k in card_keys if not re.match(
    r"^(AP-[A-G]\d{1,2}|AP-X\d|P-P\d{1,2}(?:（P5-b）)?|U\d+-[A-Za-z0-9\-]+|C1-[A-Za-z0-9\-]+)$", k)]
check(not bad_ns, "A-26 卡库命名空间（AP-/P-P/U- 前缀）", bad_ns)
check("P-P6" not in card_keys, "P6 空号不成卡")
_cards_all_keys = set(re.findall(r'(?m)^    "([^"]+)": dict\(case=', cards_txt))
check(set(card_keys) == _cards_all_keys and "P-P5（P5-b）" in card_keys,
      "卡库键解析完整（含全角括号 P-P5（P5-b））", sorted(_cards_all_keys - set(card_keys))[:5])

def card_field(kid, field):
    m = re.search(rf'"{kid}": dict\((.*?)\),?\n', cards_txt, re.S)
    if not m:
        return None
    mm = re.search(rf'{field}=(.*?)(?=, [a-z_]+=|$)', m.group(1), re.S)
    return mm.group(1) if mm else None

# 2026-10-27（判据 35vk 推广）：射程由「硬编码 AP-X1..X6」改为**全库按 nature 判定** ——
#   丙型卡（nature 含「不可证伪」）的可见性门槛一律走 `gate` 字段，⛔ 不得借 `drive`
#   （drive 空 ⇒ hs_submit 永为 thought ⇒ 永不裁定）；新增丙型卡（任何 case 域）自动纳入。
proto_ids = re.findall(
    r'^    "([^"]+)": dict\(.*?nature="[^"]*不可证伪[^"]*"', cards_txt, re.M)
proto_bad = [(k, card_field(k, "drive")) for k in proto_ids
             if card_field(k, "drive") != "[]"]
check(not proto_bad, "丙型卡 drive=[]（全库 %d 张·永不 rejected）" % len(proto_ids), proto_bad)
check(len(proto_ids) >= 6, "丙型卡在册（AP-X 六张为基线·新增自动纳入）", len(proto_ids))
x_no_refute = [k for k in proto_ids
               if "不可证伪" not in (card_field(k, "rebuttals") or "")]
check(not x_no_refute, "丙型卡反证须保留「不可证伪」语义", x_no_refute)
# 判据 35vk·补（2026-10-27）：`gate` 只属于**丙型卡** —— 普通卡的可见性由 `layer`/`status` 决定，
#   若有人在普通卡上加 `gate`，等于又把「可见性门槛」塞回了一个本该管裁定的位置（同一个坑的第二形态）。
gate_ids = re.findall(r'^    "([^"]+)": dict\(.*?, gate=\[', cards_txt, re.M)
gate_non_proto = [k for k in gate_ids if k not in set(proto_ids)]
check(not gate_non_proto, "gate 字段只用于丙型卡（非丙型卡带 gate）", gate_non_proto)

# A-23：P3 陷阱卡——nature 标陷阱且 drive 空（只作批注呈现，永不驳回）
p3_line = cards_txt.split('"P-P3": dict(')[1].split("\n", 1)[0]
check("陷阱" in p3_line and 'drive=[]' in p3_line,
      "A-23 P-P3＝🔺陷阱且 drive=[]")

# A-25：P12 回退卡带 ⛔（hs_visible 隐藏，无入口）
p12_line = cards_txt.split('"P-P12": dict(')[1].split("\n", 1)[0]
check("⛔已回退" in p12_line, "A-25 P-P12 状态含 ⛔已回退")

# 已知债务（WARN 不判失败）：22 张占位卡待 P0-1 补齐
placeholder = len(re.findall(r'summary="", rebuttals=\["未被文本支持"\]', cards_txt))
if placeholder:
    warns.append(f"占位卡 {placeholder} 张（summary 空＋通用反证）——待 P0-1 补齐")
    print("WARN 占位卡 =", placeholder)

# A-9：结局标题不扩槽（E1–E6 槽位 + E7 槽位外）
ev = EVARIANTS.read_text(encoding="utf-8")
titles = re.search(r"define ENDING_TITLES = \{(.*?)\n\}", ev, re.S)
tkeys = set(re.findall(r"(\d+):", titles.group(1))) if titles else set()
check(tkeys == {"1", "2", "3", "4", "5", "6", "7"},
      "A-9 ENDING_TITLES 键恰为 1–7（六槽＋E7，无 E8+）", sorted(tkeys))

# 池 C 核心键在场
rkm = " ".join(k for row in js["entities"]["runtime_key_map"] for k in row["keys"])
for key in ("l5_p1_twin", "e7_yugao_mastermind", "l5_p14_deep_diver",
            "l6_p17_complicit"):
    check(key in rkm, f"池 C 含核心键 {key}")

# ════════ ⑨ P2 准备：无卡条目（通道 F 消费②）════════
#   卡库键 AP-A1 ↔ proof 键 A-P-A1（前缀不同！）——桥必须存在，
#   否则卡面「证」视图对全部 43 张 AP 卡静默失效（2026-10-09 实测踩过）。
proofs_txt = (ROOT / "YYZA/game/data/solution_proofs.rpy").read_text(encoding="utf-8")
pkeys = set(re.findall(r'(?m)^    "([^"]+)": dict\(\s*\n?\s*(?:title=|kind=|\w+=)', proofs_txt))
ckeys = set(re.findall(r'(?m)^    "([^"]+)": dict\(case=', cards_txt))


def _card_to_proof(cid):
    if cid.startswith("AP-X"):
        return "A-" + cid[3:]
    if cid.startswith("AP-"):
        return "A-P-" + cid[3:]
    return cid


check("_ap_card_to_proof" in proofs_txt,
      "命名空间桥 _ap_card_to_proof 在场（AP-A1 ↔ A-P-A1）")
ap_cards = [k for k in ckeys if k.startswith("AP-")]
bridge_miss = [k for k in ap_cards if _card_to_proof(k) not in pkeys]
check(not bridge_miss and len(ap_cards) == 43,
      "AP 43 卡经桥全部命中 proof（卡面「证」可用）", bridge_miss[:5])
_mapped = {_card_to_proof(k) for k in ap_cards}
no_card = sorted(k for k in pkeys if k not in _mapped)
h_no = [k for k in no_card if k.startswith("H")]
check(len(no_card) == 24 and len(h_no) == 20,
      "P2 无卡条目 = L 系 4 ＋ H 系 20 ＝ 24（通道 F 内联区）",
      f"L={len(no_card) - len(h_no)} H={len(h_no)}")
check("solution_proofs_without_card" in proofs_txt and "solution_proofs_by_kind" in proofs_txt,
      "solution_proofs.rpy 暴露档案页查询函数（without_card／by_kind）")

# ════════ ⑩ 卡面 nature ↔ proof kind 语义对齐（2026-12-23 QA212 · 防 AP-G3 误标边界条款）════════
def _card_nature(cid):
    return card_field(cid, "nature") or ""

ap_proto_cards = [k for k in ap_cards if "不可证伪" in _card_nature(k)]
ap_proto_bad = [(k, kinds.get(_card_to_proof(k))) for k in ap_proto_cards
                if kinds.get(_card_to_proof(k)) != "unfalsifiable"]
check(not ap_proto_bad and len(ap_proto_cards) == 6,
      "AP 卡 nature「不可证伪」↔ proof kind=unfalsifiable（6 张）", ap_proto_bad)
ap_boundary_cards = [k for k in ap_cards if "边界条款" in _card_nature(k)]
ap_boundary_bad = [(k, _card_nature(k), kinds.get(_card_to_proof(k)))
                   for k in ap_boundary_cards
                   if kinds.get(_card_to_proof(k)) != "boundary"]
check(not ap_boundary_bad and len(ap_boundary_cards) == 1,
      "AP 卡 nature「边界条款」↔ proof kind=boundary（仅 AP-A10）", ap_boundary_bad)

# ════════ ⑪ 状态隐藏只认分类标记（2026-12-23 QA213/214 · 防 U1-M8／U5-E2 再被备注 ⛔ 误隐藏）════════
#   hs_visible 只看 status 的⛔ 分类（行首或完整的「⛔不投放／⛔已回退」）；
#   ⛔ 不扫备注里的 ⛔——U1-M8／U5-E2 的 status 备注含「⛔ 自造台词／时序纪律」，
#   QA214 顺手把两个检查器的旧口径一并收编（本地忽略探针 _drive_gap_probe.rpy
#   已同步但不入库，⛔ 不列为必检文件——干净 clone 里它不存在）。
#   Ren'Py 行为回归见 tests/renpy_card_gate_regression.rpy ㉓。
STALE_STATUS_FILES = (
    "YYZA/game/systems/hypothesis_system.rpy",
    "tools/check_player_text_render.py",
    "tools/check_handbook_consistency.py",
)
STALE_STATUS_PATTERNS = ('"⛔" in _st', '"⛔" in _status', '"⛔" in st')
_stale_status_bad = []
for _rel in STALE_STATUS_FILES:
    _sp = ROOT / _rel
    _stxt = _sp.read_text(encoding="utf-8") if _sp.exists() else ""
    _hits = [pat for pat in STALE_STATUS_PATTERNS if pat in _stxt]
    if not _sp.exists() or _hits:
        _stale_status_bad.append((_rel, _hits))
check(not _stale_status_bad,
      "hs_visible 隐藏判定只认 status 分类标记（⛔ 不扫备注）", _stale_status_bad)

# ════════ §8.3 结局规格约束（2026-10-10 补 · 规范自称「机器可校验」但此前零实现）════════
# 规范 §8.3：ValidEnding(e) ⟹ ¬ContainsDenominator(text(e)) ∧ HasButton(e,「就这样结束」)
#                              ∧ Text(e) ∉ 本文档
ENDINGS = ROOT / "YYZA" / "game" / "script" / "endings.rpy"
GAME = ROOT / "YYZA" / "game"

# 约束 1：零分母 —— ⛔ 不重复实现（check_rpy.py C-05 ＋ check_zero_denominator.py 已覆盖）
#   本条只断言「那两个覆盖器仍在场」，防有人删了它们却以为本约束还受保护。
_denom_tools = [ROOT / "tools" / "check_rpy.py", ROOT / "tools" / "check_zero_denominator.py"]
check(all(p.exists() for p in _denom_tools),
      "§8.3-1 零分母约束有覆盖器（check_rpy C-05 ＋ check_zero_denominator）",
      [p.name for p in _denom_tools if not p.exists()])

# 约束 2：HasButton(e,「就这样结束」) —— 结局必须走 ending_screen（按钮集中渲染）
_e_txt = ENDINGS.read_text(encoding="utf-8") if ENDINGS.exists() else ""
check("ENDING_BASE" in _e_txt and "ENDING_LINE" in _e_txt,
      "§8.3-2 结局正文常量在 endings.rpy（ENDING_BASE／ENDING_LINE）")
# 结局必走 ending_screen：查调用点存在
_screen_callers = []
for _p in GAME.rglob("*.rpy"):
    if _p.name.startswith("_") or "_archived_bak" in str(_p):
        continue
    _c = _p.read_text(encoding="utf-8", errors="replace")
    if re.search(r'call_screen\(\s*"ending_screen"', _c):
        _screen_callers.append(_p.name)
check(len(_screen_callers) >= 3,
      "§8.3-2 结局走 ending_screen（按钮集中渲染 ⇒ 必有「就这样结束」）",
      f"调用点 {len(_screen_callers)} 个: {_screen_callers[:5]}")

# 约束 3：Text(e) ∉ 本文档 —— 结局**正文**常量只在 endings.rpy 定义
#   ⛔ 白名单：ending_variants.rpy 的变体追记（ENDING_LINE_7／ENDING_TITLES／ENDING_VARIANTS）
_VARIANT_OK = {"ending_variants.rpy", "ending_replay.rpy"}
_stray = []
for _p in GAME.rglob("*.rpy"):
    if _p.name.startswith("_") or "_archived_bak" in str(_p):
        continue
    if _p.name in _VARIANT_OK or _p.name == "endings.rpy":
        continue
    _c = _p.read_text(encoding="utf-8", errors="replace")
    for _m in re.finditer(r"^(?:define\s+)?(ENDING_[A-Z0-9_]*(?:BODY|BASE|LINE|SECRET)[A-Z0-9_]*)\s*=",
                          _c, re.M):
        _stray.append(f"{_p.name}:{_m.group(1)}")
check(not _stray,
      "§8.3-3 结局正文常量只在 endings.rpy 定义（⛔ 不散落）",
      _stray[:5])

# ════════ 汇总 ════════
print("-" * 46)
if warns:
    for w in warns:
        print("WARN", w)
if fails:
    print(f"VERIFY_FORMAL_SPEC FAIL ({len(fails)})")
    sys.exit(1)
print("VERIFY_FORMAL_SPEC PASS")
