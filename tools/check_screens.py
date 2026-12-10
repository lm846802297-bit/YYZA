# -*- coding: utf-8 -*-
"""核对 Show/call_screen/ShowMenu/renpy.show_screen/renpy.call_screen 引用的 screen 是否都有定义。"""
import os, re, sys, io
from collections import defaultdict
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = os.environ.get("YYZA_GAME_DIR") or r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"

# 1. 收集所有定义的 screen 名
defined_screens = set()
screen_def_re = re.compile(r'^\s*screen\s+([A-Za-z_][A-Za-z0-9_]*)')
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in ('cache','saves','__pycache__','tl')]
    for fn in filenames:
        if not fn.endswith('.rpy') or '.bak' in fn: continue
        fp = os.path.join(dirpath, fn)
        try:
            for line in open(fp, encoding='utf-8'):
                m = screen_def_re.match(line)
                if m: defined_screens.add(m.group(1))
        except: pass

print("Defined screens:", len(defined_screens))

# 2. 收集引用
# Show("name") / ShowMenu("name") / call screen name / show screen name /
# renpy.show_screen("name") / renpy.call_screen("name") / Use("name") / use name
refs = defaultdict(list)
pat_string = re.compile(r'(?:ShowMenu|Show|call_screen|show_screen|CallScreen|ShowScreen|Use)\s*\(\s*["\']([A-Za-z_][A-Za-z0-9_]*)["\']')
pat_callscr = re.compile(r'^\s*call\s+screen\s+([A-Za-z_][A-Za-z0-9_]*)')
pat_use = re.compile(r'^\s*use\s+([A-Za-z_][A-Za-z0-9_]*)')

for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in ('cache','saves','__pycache__','tl')]
    for fn in filenames:
        if not fn.endswith('.rpy') or '.bak' in fn: continue
        fp = os.path.join(dirpath, fn)
        rel = os.path.relpath(fp, ROOT)
        is_probe = fn.startswith('_')
        try:
            lines = open(fp, encoding='utf-8').read().splitlines()
        except: continue
        for ln, line in enumerate(lines, 1):
            if line.lstrip().startswith('#'):
                continue  # skip comment lines
            for m in pat_string.finditer(line):
                refs[m.group(1)].append((rel, ln, is_probe))
            for m in pat_callscr.finditer(line):
                refs[m.group(1)].append((rel, ln, is_probe))
            for m in pat_use.finditer(line):
                refs[m.group(1)].append((rel, ln, is_probe))

# 3. 找未定义的
# 内建/常见 screen 名白名单（Ren'Py 自带）
builtin = {'main_menu','navigation','save','load','preferences','history','help',
           'file_slots','file_slot','quick_menu','say','choice','nvl','notify',
           'confirm','input','skip_indicator','button_prompt','main_menu_buttons'}

missing = defaultdict(list)
for name, locs in refs.items():
    if name in defined_screens or name in builtin: continue
    missing[name] = locs

print("\n=== Referenced screens with NO definition ===")
if not missing:
    print("(none)")
for name, locs in sorted(missing.items()):
    nonprobe = [l for l in locs if not l[2]]
    tag = "PROBE-ONLY" if not nonprobe else "!! ACTIVE CODE"
    print("\n  [%s] %s" % (tag, name))
    for rel, ln, isp in locs[:5]:
        print("      %s:%d%s" % (rel, ln, " (probe)" if isp else ""))

# ⭐ 2026-10-17 补退出码（原恒 rc=0）：只把「!! ACTIVE CODE」缺屏算候选，
#    PROBE-ONLY（仅探针文件引用）不算 ⇒ rc=1 → review_rc=[1] 判 REVIEW；rc=0 → PASS。
_active = [n for n, locs in missing.items() if any(not isp for _, _, isp in locs)]
sys.exit(1 if _active else 0)
