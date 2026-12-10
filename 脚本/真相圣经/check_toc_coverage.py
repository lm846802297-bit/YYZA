#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A5 检查：新增/改名的子节是否已登记进 📒 节目录
用法：python3 check_toc_coverage.py <文档路径>
通过标准：输出「合计漏登记：0 处」
"""
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "有翼之暗_真相圣经_开发版.md"
with open(path, encoding="utf-8") as f:
    lines = f.read().split("\n")

# 1) 收集节目录块（表格行，含 § 号）
toc_text_parts = []
in_toc = False
for ln in lines:
    if re.match(r"^\|\s*\*\*§ 号\*\*", ln):
        in_toc = True
        continue
    if in_toc:
        if ln.startswith("| **§") or ln.startswith("| §"):
            toc_text_parts.append(ln)
        elif ln.strip() == "" or not ln.startswith("|"):
            if toc_text_parts and not ln.startswith("|"):
                # 允许表格内的空行/分隔符，遇非表格行且已收集则继续（多段目录）
                if ln.strip() == "":
                    continue
toc_blob = "\n".join(toc_text_parts)

# 2) 收集所有标题里的子节编号（形如 H.3.4b / C.1c / 4.2b / 13.1 / 23.5 / B.1.2 ...）
sub_ids = {}
for i, ln in enumerate(lines, 1):
    m = re.match(r"^#{3,5}\s+([A-Z]?\d*\.[0-9A-Za-z\.]+)", ln)
    if not m:
        continue
    sid = m.group(1).rstrip(".")
    # 只看"本体编号"样式：含点号且以数字/字母段组成
    if "." not in sid:
        continue
    sub_ids.setdefault(sid, i)

# 3) 逐个查是否在节目录里出现
missing = []
for sid, lineno in sorted(sub_ids.items()):
    # 目录里可能写作 `H.3.4b` 或 H.3.4（父级登记即可视为覆盖）
    # 逐级放宽：H.3.4b -> H.3.4 -> H.3
    parts = sid.split(".")
    probes = []
    for k in range(len(parts), 0, -1):
        probes.append(".".join(parts[:k]))
    hit = any(p in toc_blob for p in probes)
    if not hit:
        missing.append((sid, lineno))

print(f"扫描到子节编号：{len(sub_ids)} 个")
if missing:
    print(f"合计漏登记：{len(missing)} 处")
    for sid, lineno in missing:
        print(f"  - {sid}  (L{lineno})")
else:
    print("合计漏登记：0 处")
