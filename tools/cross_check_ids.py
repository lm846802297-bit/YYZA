# -*- coding: utf-8 -*-
"""交叉核对：solution_cards / retrial_units / reasoning_chains 等数据里
   drive / requires_clues / rebuttals 引用的 Hxx/Rxx/Uxx ID 是否都在 CLUES_* 字典里。"""
import os, re, sys, io, ast
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"

# 先收集所有已定义的 clue ID（从 clues.rpy 字典）
def extract_dict_keys(text, dict_name):
    m = re.search(r'define\s+' + dict_name + r'\s*=\s*\{', text)
    if not m: return set()
    start = m.end(); depth = 1; i = start
    while i < len(text) and depth > 0:
        if text[i] == '{': depth += 1
        elif text[i] == '}': depth -= 1
        i += 1
    body = text[start:i-1]
    return set(re.findall(r'^\s*"([^"]+)"\s*:', body, re.M))

with open(os.path.join(ROOT,"data","clues.rpy"), encoding='utf-8') as f:
    clues_src = f.read()

defined = set()
for d in ["CLUES_R","CLUES_H","CLUES_U","CLUES_ACHIEVE"]:
    defined |= extract_dict_keys(clues_src, d)

print("Defined clue IDs:", len(defined))

# 扫描所有数据 rpy 里 ["H12","R03",...] 形式的列表
# 模式：drive=[...], requires_clues=[...], gates/flags=[...]
id_re = re.compile(r'"([HRUA]\d{2,3}[A-Z_]*)"')

# 关注哪些字段名
interesting_files = ["solution_cards.rpy","retrial_units.rpy","reasoning_chains.rpy",
                     "evidence_chains.rpy","clue_combinations.rpy","quant_constraints.rpy",
                     "unit_2d_matrices.rpy","unit_combinations.rpy","co_conspiracy.rpy",
                     "hidden_contradictions.rpy","contradiction_pairs.rpy","w_series_cells.rpy",
                     "dual_opposition_data.rpy","timeline_events.rpy","layer_gates.rpy",
                     "data\\investigation_sites.rpy","data\\trigger_lines.rpy"]

bad = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in ('cache','saves','__pycache__','tl')]
    for fn in filenames:
        if not fn.endswith('.rpy') or '.bak' in fn: continue
        fp = os.path.join(dirpath, fn)
        rel = os.path.relpath(fp, ROOT)
        try:
            with open(fp, encoding='utf-8') as f:
                lines = f.readlines()
        except: continue
        for ln, line in enumerate(lines, 1):
            # 只看含 drive/requires/flags/gates 等字段的行
            if not re.search(r'(drive|requires_clues|requires_flags|flags|gates|needs|prereq|gating)', line):
                continue
            for m in id_re.finditer(line):
                tok = m.group(1)
                # 只关心 H/R/U/A 开头的
                if not re.match(r'^[HRUA]\d', tok): continue
                if tok not in defined:
                    bad.append((rel, ln, tok, line.strip()[:120]))

print("\n=== Referenced-but-undefined clue IDs in data files ===")
if not bad:
    print("(none)")
for rel, ln, tok, ctx in bad:
    print("\n  %s:%d  UNDEF: %s" % (rel, ln, tok))
    print("     ", ctx)
