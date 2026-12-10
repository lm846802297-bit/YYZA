# -*- coding: utf-8 -*-
"""flag/clue 授予 vs 检查 双向一致性。
   被检查但从不授予 = 玩家永远凑不齐（潜在死锁）。
   被授予但从不检查 = 死内容。"""
import os, re, sys, io
from collections import defaultdict
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"

# ---------- 1. 收集"已定义/可获得"的 ID ----------
defined_ids = set()   # 字典里注册过的
granted = defaultdict(list)   # 运行时显式授予点
checked = defaultdict(list)   # 运行时/数据检查点

def read(fp):
    with open(fp, encoding='utf-8') as f:
        return f.read()

# 1a. 从数据字典收集所有 key（CLUES_R/H/U/ACHIEVE, CLUES_H_NEW, CLUE_COMBINATIONS, CLUES）
def dict_keys(text, name):
    out = set()
    for m in re.finditer(r'define\s+' + name + r'\s*=\s*\{', text):
        start = m.end(); depth=1; i=start
        while i < len(text) and depth>0:
            if text[i]=='{': depth+=1
            elif text[i]=='}': depth-=1
            i+=1
        body = text[start:i-1]
        out |= set(re.findall(r'^\s*"([^"]+)"\s*:', body, re.M))
    return out

data_files = {}
for rel in ["data/clues.rpy","data/clue_combinations.rpy"]:
    fp = os.path.join(ROOT, rel.replace('/', os.sep))
    if os.path.exists(fp):
        data_files[rel] = read(fp)

for rel, txt in data_files.items():
    for d in ["CLUES_R","CLUES_H","CLUES_U","CLUES_ACHIEVE","CLUES","CLUES_H_NEW","CLUE_COMBINATIONS"]:
        ks = dict_keys(txt, d)
        defined_ids |= ks

# 1b. 遍历所有 rpy，找授予调用和检查调用
grant_re = re.compile(r'\b(?:add_flag|add_clue|unlock_clue|grant_flag|award_flag)\s*\(\s*["\']([^"\']+)["\']')
check_re = re.compile(r'\b(?:has|has_alias|has_clue|is_flag)\s*\(\s*["\']([^"\']+)["\']')
# 数据字段里的 flag 列表
listfield_re = re.compile(r'(?:requires_clues|prerequisite_h|"flags"|flags|drive|gating_flags|required_flags)\s*[=:]\s*\[([^\]]*)\]')
strtok_re = re.compile(r'["\']([^"\']+)["\']')

rpy_files = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in ('cache','saves','__pycache__','tl')]
    for fn in filenames:
        if fn.endswith('.rpy') and '.bak' not in fn:
            rpy_files.append(os.path.join(dirpath, fn))

for fp in rpy_files:
    rel = os.path.relpath(fp, ROOT)
    is_probe = os.path.basename(fp).startswith('_')
    try:
        lines = read(fp).splitlines()
    except:
        continue
    for ln, line in enumerate(lines, 1):
        for m in grant_re.finditer(line):
            granted[m.group(1)].append("%s:%d" % (rel, ln))
        for m in check_re.finditer(line):
            checked[m.group(1)].append("%s:%d" % (rel, ln))
        for lm in listfield_re.finditer(line):
            for sm in strtok_re.finditer(lm.group(1)):
                tok = sm.group(1)
                # 只收 clue-like token
                if re.match(r'^[HRUAC][_\d]', tok) or tok.startswith(('H_','C_','R_','f_')):
                    checked[tok].append("%s:%d(list)" % (rel, ln))

# trigger_met({"flags": ["X",...]}) 多行情况：粗略扫整个文件里 "flags": [...] 跨行
for fp in rpy_files:
    rel = os.path.relpath(fp, ROOT)
    try:
        txt = read(fp)
    except:
        continue
    for m in re.finditer(r'"flags"\s*:\s*\[([^\]]*)\]', txt, re.S):
        for sm in strtok_re.finditer(m.group(1)):
            tok = sm.group(1)
            if re.match(r'^[HRUACf][_\d]', tok):
                ln = txt[:m.start()].count('\n')+1
                checked[tok].append("%s:%d(flags)" % (rel, ln))

# ---------- 2. 分析 ----------
# 可获得集合 = 字典定义 + 显式授予
obtainable = defined_ids | set(granted.keys())
# 检查集合
checked_set = set(checked.keys())

# 被检查但不可获得（排除 probe 文件里的测试 token）
def from_probe(locs):
    return all(('\\_' in l or '/_' in l or l.split(':')[0].split('\\')[-1].startswith('_')) for l in locs)

deadlock = []
for tok in sorted(checked_set):
    if tok in obtainable:
        continue
    locs = checked[tok]
    if from_probe(locs):
        continue
    deadlock.append((tok, locs))

# 被授予/定义但从不检查（死内容）——只看正式剧本/系统授予的
dead_content = []
for tok in sorted(obtainable):
    if tok in checked_set:
        continue
    locs = granted.get(tok, [])
    # 字典里定义但从没授予也没检查的，单独标注
    dead_content.append((tok, locs))

print("="*70)
print("【A】被检查但全代码库找不到授予/定义的 ID（潜在死锁）")
print("="*70)
if not deadlock:
    print("(none)")
for tok, locs in deadlock:
    print("\n  ⚠ %s" % tok)
    for l in locs[:6]:
        print("      checked @", l)

print("\n" + "="*70)
print("【B】被授予/定义但从不被检查的 ID（死内容，共 %d）" % len(dead_content))
print("="*70)
# 只打印显式 add 过但没检查的（更可能是 bug），纯字典定义的太多，折叠
explicit_dead = [(t,l) for t,l in dead_content if l]
dict_only = [t for t,l in dead_content if not l]
print("\n-- 显式 add_clue/add_flag 授予但从不检查（%d）--" % len(explicit_dead))
for tok, locs in explicit_dead:
    print("  ⚠ %s" % tok)
    for l in locs[:3]:
        print("      granted @", l)
print("\n-- 仅在字典定义、既不授予也不检查（%d，前 40）--" % len(dict_only))
for t in dict_only[:40]:
    print("   ", t)
if len(dict_only) > 40:
    print("    ... +%d more" % (len(dict_only)-40))
