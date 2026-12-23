# -*- coding: utf-8 -*-
"""
gen_truth_bible_json.py —— 真相圣经形式化规范 md → truth_bible_ontology.json 单向生成器

设计（接入设计 P0-1 · 2026-10-09）：
  · **md 是唯一事实源**，本脚本只读 md、只写 JSON——JSON 永不手改（meta.note 已声明）；
  · 覆盖 §3.5 三池：
      池 A（37 计数单位）＝ 7 纵轴 ＋ 13 横轴 ＋ 11 组合（含 Q10 作废） ＋ 手法 3/反解 3 双属单元
        → JSON 存 **31 个去重实例**（双属以 dual_tags 标注），counts 里同时给出 37 计数口径；
      池 B 63 ＝ H20 ＋ A-P37 ＋ A-X6（逐条表格直读）；
      池 C ＝ §3.5.3 游戏运行时键映射（entities.runtime_key_map，非 solution 实例）。
  · proof_kind 从 YYZA/game/data/solution_proofs.rpy 交叉读入（供 verify 比对）；
  · 重跑即同步：md 更新后 `python tools/gen_truth_bible_json.py` 重建。

用法：python tools/gen_truth_bible_json.py   （退出码 0=成功；解析缺口会报错退出）
"""
import json
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

guard()   # 🔴 判据 36as：⛔ 未知参数不得静默落进写盘路径
SPEC = ROOT / "脚本" / "真相圣经" / "真相圣经_形式化规范.md"
PROOFS = ROOT / "YYZA" / "game" / "data" / "solution_proofs.rpy"
OUT = ROOT / "脚本" / "真相圣经" / "truth_bible_ontology.json"

text = SPEC.read_text(encoding="utf-8")
lines = text.splitlines()
errors = []
solutions = []


def split_row(line):
    cells = re.split(r"(?<!\\)\|", line)
    return [c.strip().replace("\\|", "|") for c in cells[1:-1]]


def add(ident, title, pool, status, classified, eliminated, **kw):
    # 同 id 去重合并（如 Q5 同属横轴与组合两族）——实例只登记一次
    for exist in solutions:
        if exist["id"] == ident:
            for k in ("dual_tags", "note", "void", "never_adjudicated"):
                if k in kw and k not in exist:
                    exist[k] = kw[k]
            if title and not exist.get("title"):
                exist["title"] = title
            return exist
    entry = {"id": ident, "title": title, "pool": pool, "status": status,
             "classified": classified, "eliminated": eliminated,
             "proof_kind": None, "reasoning": kw.get("reasoning"),
             "refutation": kw.get("refutation")}
    for k in ("solution", "never_adjudicated", "dual_tags", "void", "note"):
        if k in kw:
            entry[k] = kw[k]
    solutions.append(entry)
    return entry


# ════════ 池 A：§3.5.1（37 计数单位 → 31 去重实例；手法/反解双属用 dual_tags 标注）════════
axis_cell = combo_cell = method_cell = anti_cell = None
for ln in lines:
    m = re.match(r"^\| 横轴 \d+ \| (.+?) \| (.+?) \|$", ln)
    if m:
        axis_cell = m.group(1)
        continue
    m = re.match(r"^\| 组合 \d+（[^）]*） \| (.+?) \| (.+?) \|$", ln)
    if m:
        combo_cell = m.group(1)
        continue
    m = re.match(r"^\| 手法 \d+（[^）]*） \| (.+?) \| (.+?) \|$", ln)
    if m:
        method_cell = m.group(1)
        continue
    m = re.match(r"^\| 反解 \d+ \| (.+?) \| (.+?) \|$", ln)
    if m:
        anti_cell = m.group(1)
        continue

if None in (axis_cell, combo_cell, method_cell, anti_cell):
    errors.append(f"§3.5.1 分族行解析缺口：axis={axis_cell is not None} "
                  f"combo={combo_cell is not None} method={method_cell is not None} "
                  f"anti={anti_cell is not None}")

vertical_markers = {
    "L1": ("L1/L3＝`qualified` 但 `is_step`", "qualified", ["is_step"]),
    "L3": ("L1/L3＝`qualified` 但 `is_step`", "qualified", ["is_step"]),
    "L2": ("L2＝`qualified`＋`is_step`＋`classified(falsification_pending)`",
           "qualified", ["is_step", "falsification_pending"]),
    "L4": ("L4＝`qualified`＋`classified(falsification_pending)`",
           "qualified", ["falsification_pending"]),
    "L4.5": ("L4.5＝`qualified`", "qualified", []),
    "L5": ("L5＝`qualified`＋留白", "qualified", []),
    "L6": ("L6＝留白公理", "qualified", []),
}
for lid, (marker, status, cls) in vertical_markers.items():
    if marker not in text:
        errors.append(f"§3.5.1 缺少标记串：{marker}")
    add(lid, None, "A", status, cls, False)

axis_ids = [x.strip() for x in axis_cell.split(",")] if axis_cell else []
if len(axis_ids) != 13:
    errors.append(f"横轴实例数={len(axis_ids)}（期望 13）")
method_ids = {"P8", "P9", "P10"}
anti_ids = {"P7", "P11", "L6"}
for aid in axis_ids:
    tags = [t for t, s in (("method", method_ids), ("anti", anti_ids)) if aid in s]
    if aid == "P3":
        add(aid, None, "A", "trap", [], False, solution=False,
            note="D-20 外植型陷阱；呈现＝C.3b 手帐批注，非解非终点")
    elif aid == "P10":
        add(aid, None, "A", "qualified", ["pending_verification"], False,
            dual_tags=tags, note="待核——不得据其开发")
    elif aid == "P12":
        add(aid, None, "A", "qualified", ["retired"], False,
            note="回退（2026-09-29）——A-25 禁复活，卡片仅存档")
    else:
        add(aid, None, "A", "qualified", [], False, dual_tags=tags or None)

combo_ids = ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10", "Q11"]
if "Q1–Q9" not in (combo_cell or ""):
    errors.append("组合行未含 Q1–Q9 记法")
for q in combo_ids:
    if q == "Q10":
        add(q, None, "A", "eliminated", [], True, void=True,
            note="D-20 连带作废——登记留痕，禁作任何叠加/竞争解；主线下毒者＝Q11")
    elif q == "Q9":
        add(q, "夕颜独谋（＝E7 镇魂曲）", "A", "qualified", [], False,
            note="游戏 e7_yugao_mastermind 对应键")
    else:
        add(q, None, "A", "qualified", [], False)

# L6 也是反解双属（反解 3：P7, P11, L6）
for s in solutions:
    if s["id"] == "L6":
        s["dual_tags"] = ["anti"]

# ════════ 池 B：§3.5.2（H20 / A-P37 / A-X6）════════
def parse_status(cell, ident):
    classified = re.findall(r"classified\((\w+)\)", cell)
    eliminated = ("eliminated" in cell) and ("∉ eliminated" not in cell)
    is_solution = "`Trap`" not in cell
    if "is_step" in cell:
        classified.append("is_step")
    return eliminated, classified, is_solution

h_pat = re.compile(r"^\| (H\d{1,2}) \| (.+?) \| (.+?) \| (.+?) \|$")
ap_pat = re.compile(r"^\| (A-P-[A-G]\d{1,2}) \| (.+?) \| (.+?) \| (.+?) \| (.+?) \|$")
ax_pat = re.compile(r"^\| (A-X\d) \| (.+?) \| (.+?) \|$")
h_count = ap_count = ax_count = 0
for ln in lines:
    m = h_pat.match(ln)
    if m and m.group(1) != "ID":
        ident, title, reasoning, status_cell = m.groups()
        elim, cls, sol = parse_status(status_cell, ident)
        add(ident, title, "B", "eliminated" if elim else "qualified", cls, elim,
            solution=sol, reasoning=reasoning, refutation=status_cell)
        h_count += 1
        continue
    m = ap_pat.match(ln)
    if m:
        ident, title, reasoning, refutation, status_cell = m.groups()
        elim, cls, _ = parse_status(status_cell, ident)
        add(ident, title, "B", "eliminated" if elim else "qualified", cls, elim,
            reasoning=reasoning, refutation=refutation)
        ap_count += 1
        continue
    m = ax_pat.match(ln)
    if m and m.group(1) != "ID":
        ident, title, refute = m.groups()
        add(ident, title, "B", "qualified", ["unfalsifiable"], False,
            never_adjudicated=True, refutation=refute)
        ax_count += 1

if h_count != 20:
    errors.append(f"H 行数={h_count}（期望 20）")
if ap_count != 37:
    errors.append(f"A-P 行数={ap_count}（期望 37）")
if ax_count != 6:
    errors.append(f"A-X 行数={ax_count}（期望 6）")

# ════════ proof_kind 交叉读入 ════════
kind_map = {}
cur = None
for ln in PROOFS.read_text(encoding="utf-8").splitlines():
    # QA216：proof 键统一全键捕获，⛔ 窄正则静默漏非 ASCII 变体
    km = re.match(r'^    "([^"]+)": dict\($', ln)
    if km:
        cur = km.group(1)
        continue
    zm = re.search(r'kind="(\w+)"', ln)
    if zm and cur:
        kind_map[cur] = zm.group(1)
        cur = None
if len(kind_map) != 67:
    errors.append(f"proof 键数={len(kind_map)}（期望 67）")
for s in solutions:
    s["proof_kind"] = kind_map.get(s["id"])

# ════════ 池 C：§3.5.3 游戏运行时键映射 ════════
runtime_key_map = []
in_pool_c = False
for i, ln in enumerate(lines):
    if "3.5.3" in ln and "池 C" in ln:
        in_pool_c = True
        continue
    if in_pool_c and ln.startswith("#### 3.5.4"):
        break
    if in_pool_c and ln.startswith("|") and not ln.startswith("|---") and "运行时键" not in ln:
        cells = split_row(ln)
        if len(cells) == 3:
            keys = re.findall(r"`([\w]+)`", cells[0])
            if keys:
                runtime_key_map.append({"keys": keys, "maps_to": cells[1],
                                        "note": cells[2]})
if len(runtime_key_map) < 8:
    errors.append(f"池 C 行数={len(runtime_key_map)}（期望 ≥8）")

# ════════ gates：§7.2 ════════
gates = {}
for ln in lines:
    m = re.match(r"^\| L(\d) \| \{(.+?)\} \|", ln)
    if m:
        gates[f"L{m.group(1)}"] = [r.strip() for r in m.group(2).split(",")]
if len(gates) != 5:
    errors.append(f"层门行数={len(gates)}（期望 5）")

# ════════ rules：§9 公理框 ════════
rules = []
cur_rule = None
in_box = False
for ln in lines:
    if ln.startswith("╔"):
        in_box = True
        continue
    if ln.startswith("╚"):
        in_box = False
        continue
    if not in_box:
        continue
    m = re.match(r"^║  (A-\d+′?)\s+(.+?)\s*║$", ln)
    if m:
        cur_rule = {"id": m.group(1), "text": m.group(2).strip()}
        rules.append(cur_rule)
        continue
    m2 = re.match(r"^║\s{20,}(.+?)\s*║$", ln)
    if m2 and cur_rule:
        cur_rule["text"] += " " + m2.group(1).strip()
if len(rules) != 26:
    errors.append(f"公理数={len(rules)}（期望 26，含 A-19′）")

# ════════ constitution：§2.2 禁区 ════════
constraints = []
for ln in lines:
    m = re.match(r"^\| \*\*(C-\d)\*\* \| (.+?) \| (.+?) \|$", ln)
    if m:
        constraints.append({"id": m.group(1), "formal": m.group(2).strip("`"),
                            "natural": m.group(3)})
if len(constraints) != 5:
    errors.append(f"禁区数={len(constraints)}（期望 5）")

# ════════ persons（圣经文件 11.0：编号 12 ＋ 死者 5 组 ＝ 17）════════
persons = ["香月实朝", "木更津", "麦卡托鲇", "多侍摩", "御诸", "夕颜", "雾绘",
           "日纱（身份位）", "椎月", "中野欣子", "菅彦", "宫古",
           "伊都", "有马", "畝傍", "静马", "双胞胎（加奈绘·万里绘）"]
if len(persons) != 17:
    errors.append("persons 数不为 17")

if errors:
    for e in errors:
        print("ERROR:", e, file=sys.stderr)
    sys.exit(1)

pool_a_units = 7 + 13 + 11 + 3 + 3   # 纵＋横＋组＋手法双属＋反解双属 = 37 计数单位
pool_a_distinct = sum(1 for s in solutions if s["pool"] == "A")
doc = {
    "meta": {
        "version": "1.2",
        "generated_by": "tools/gen_truth_bible_json.py",
        "source": "脚本/真相圣经/真相圣经_形式化规范.md",
        "authority": "脚本/真相圣经/有翼之暗_真相圣经_开发版.md",
        "note": "单向生成：md→JSON。⛔ 勿手改本文件；md 更新后重跑生成器。",
        "date": "2026-10-09",
    },
    "signature": {
        "sorts": ["Person", "Unit", "Solution", "Layer", "Ending", "Flag",
                  "Fact", "Role", "Motive", "Relation"],
        "predicates_source": "规范 §1.3（谓词表）＋ v1.1 新增谓词表",
    },
    "constitution": {
        "constraints": constraints,
        "facts_source": "脚本/真相圣经/有翼之暗_解答总索引_全编号体系.md（H 族 60；本 JSON 不复制事实体）",
    },
    "entities": {
        "persons": persons,
        "units": ["U-1", "U-2", "U-3", "U-4", "U-5", "U-6", "U-7"],
        "solutions": solutions,
        "runtime_key_map": runtime_key_map,
    },
    "rules": rules,
    "gates": gates,
    "counts": {
        "solutions_distinct": len(solutions),
        "pool_a_registered_units": pool_a_units,
        "pool_a_distinct": pool_a_distinct,
        "pool_a_convention": "37 计数单位（规范 §3.5.1 口径）＝ 30 去重实例（含 Q5 横轴/组合双列）＋ 6 双属单元（手法 P8/P9/P10、反解 P7/P11/L6，以 dual_tags 标注）＋ 1 计数差（Q5 双列）；对应「解 35＋Trap 1＋作废 1」同口径",
        "pool_b": sum(1 for s in solutions if s["pool"] == "B"),
        "eliminated": sum(1 for s in solutions if s["eliminated"]),
        "proofs": len(kind_map),
        "rules": len(rules),
        "gates": len(gates),
        "runtime_keys": len(runtime_key_map),
    },
}

OUT.parent.mkdir(parents=True, exist_ok=True)
# 判据 35ug/35wc：显式 LF —— Path.write_text 默认按 os.linesep 翻译（Windows ⇒ CRLF），
# 会让产物与仓库 LF 基线永久漂移（check_gen_drift 恒红）
OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
print(f"OK -> {OUT}")
print(f"  solutions_distinct={len(solutions)}  pool_b={doc['counts']['pool_b']}  "
      f"eliminated={doc['counts']['eliminated']}  proofs={len(kind_map)}  "
      f"rules={len(rules)}  gates={len(gates)}  runtime_key_rows={len(runtime_key_map)}")
