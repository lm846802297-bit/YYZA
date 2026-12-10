# -*- coding: utf-8 -*-
"""校验 brain_knowledge.rpy 的 KG_KNOWLEDGE 数据：
   id 唯一性、必需字段齐全、gate 合法、state 合法、keys 非空。"""
import os, re, sys, io
from collections import Counter
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"
fp = os.environ.get("YYZA_BRAIN_KG") or os.path.join(ROOT, "systems", "ai_brain", "brain_knowledge.rpy")
src = open(fp, encoding='utf-8').read()

# 提取所有条目 dict（粗略：匹配 {"id": ...} 到匹配的 }）
# 用 id 字段切分
ids = re.findall(r'"id"\s*:\s*"([^"]+)"', src)
print("Total KG entries:", len(ids))

dup = [k for k,v in Counter(ids).items() if v > 1]
print("Duplicate ids:", dup if dup else "(none)")

# 按角色分组统计
chars = re.findall(r'KG_KNOWLEDGE\["([^"]+)"\]\s*=', src)
print("Character blocks:", chars)

# 每条目检查必需字段
required = ["id","keys","content","gate","state"]
valid_states = {"constant","normal","selective","disabled"}
problems = []

# ⭐ 2026-10-26 补（普查 §三 对 `id` 的复核）：`dup` 原本**只打印、不进 problems**
#   ⇒ 重复 id 静默放过 —— 而本文件 docstring 第 3 行宣称「id 唯一性」⇒ 宣称的判据没牙。
for _k in dup:
    problems.append("%s DUPLICATE id" % _k)

# 逐个条目定位
for m in re.finditer(r'\{[^{}]*?"id"\s*:\s*"([^"]+)"', src, re.S):
    pass

# 更稳：按 "id": "KG_xxx" 切块，每块取到下一个 id 前
blocks = re.split(r'(?=\{[^{}]*?"id"\s*:\s*"KG_)', src)
n_blocks = 0
for b in blocks:
    mid = re.search(r'"id"\s*:\s*"(KG_[^"]+)"', b)
    if not mid: continue
    n_blocks += 1
    eid = mid.group(1)
    for fld in required:
        if not re.search(r'"%s"\s*:' % fld, b):
            problems.append("%s MISSING field %s" % (eid, fld))
    st = re.search(r'"state"\s*:\s*"([^"]+)"', b)
    if st and st.group(1) not in valid_states:
        problems.append("%s BAD state %s" % (eid, st.group(1)))
    keys = re.search(r'"keys"\s*:\s*\[([^\]]*)\]', b)
    if keys and not keys.group(1).strip():
        problems.append("%s EMPTY keys" % eid)
    gate = re.search(r'"gate"\s*:\s*(\{[^}]*\})', b)
    if gate:
        g = gate.group(1)
        if not re.search(r'"day"', g):
            problems.append("%s gate without day" % eid)
    audit = re.search(r'"audit"\s*:\s*"([^"]*)"', b)
    if audit and audit.group(1) not in ("OK","PENDING","REVIEW",""):
        problems.append("%s audit=%s" % (eid, audit.group(1)))

# ⭐ 2026-10-26 补（普查 §三 对 `id` 的复核）：上面的块切分只认 `"id": "KG_…"`，
#   所以 id 为空 / 非 KG_ 前缀的条目会被**整条跳过**（一个字段都不查、rc 也不变）
#   ⇒ 属「扫描面异常」，⛔ 不许静默（与上面各项问题一样进退出码）。
_all_ids = re.findall(r'"id"\s*:\s*"([^"]*)"', src)
if len(_all_ids) != n_blocks:
    problems.append('SCAN: "id" 出现 %d 处但只捕获 %d 条 KG 条目（%d 条被跳过全部分项检查：id 空/非 KG_ 前缀）'
                    % (len(_all_ids), n_blocks, len(_all_ids) - n_blocks))

print("\n=== Problems ===")
if not problems:
    print("(none)")
for p in problems:
    print("  ", p)

# state 分布
states = re.findall(r'"state"\s*:\s*"([^"]+)"', src)
print("\nState distribution:", dict(Counter(states)))
audits = re.findall(r'"audit"\s*:\s*"([^"]*)"', src)
print("Audit distribution:", dict(Counter(audits)))

# ⭐ 2026-10-17 补退出码（原恒 rc=0）：有 problems（缺字段/坏state/空keys/缺day/坏audit）rc=1 → REVIEW；无 → PASS。
sys.exit(1 if problems else 0)
