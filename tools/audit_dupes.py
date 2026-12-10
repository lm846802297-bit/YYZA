
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os, re, collections

base = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"

scr = collections.defaultdict(list)
sty = collections.defaultdict(list)
tr = collections.defaultdict(list)

for root, d, fs in os.walk(base):
    for f in sorted(fs):
        if not f.endswith('.rpy'):
            continue
        p = os.path.join(root, f)
        rel = os.path.relpath(p, base).replace(os.sep, '/')
        for i, line in enumerate(open(p, encoding='utf-8-sig', errors='replace'), 1):
            m = re.match(r'screen\s+([A-Za-z_]\w*)\s*\(', line)
            if m:
                scr[m.group(1)].append((rel, i))
            m = re.match(r'style\s+([A-Za-z_]\w*)\s*:', line)
            if m:
                sty[m.group(1)].append((rel, i))
            m = re.match(r'transform\s+([A-Za-z_]\w*)\s*:', line)
            if m:
                tr[m.group(1)].append((rel, i))

print('=== 重复 screen 定义 ===')
for k, v in sorted(scr.items()):
    if len(v) > 1:
        print(' ', k, v)
print('=== 重复 style 定义 ===')
for k, v in sorted(sty.items()):
    if len(v) > 1:
        print(' ', k, v)
print('=== 重复 transform 定义 ===')
for k, v in sorted(tr.items()):
    if len(v) > 1:
        print(' ', k, v)
print('--- 全部 screen 归属 ---')
for k, v in sorted(scr.items()):
    print(' ', k, '->', [x[0] for x in v])
