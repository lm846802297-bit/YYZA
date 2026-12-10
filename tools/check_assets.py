# -*- coding: utf-8 -*-
"""扫描 game/ 下所有 .rpy 文件里引用的素材路径，按 basename 核对文件是否存在。"""
import os, re, sys, io
from collections import defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = os.environ.get("YYZA_GAME_DIR") or r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"
EXTS = ('.png', '.jpg', '.jpeg', '.webp', '.webm', '.ogg', '.mp3', '.wav', '.m4a', '.flac')

# 建立 basename -> 存在标记 的索引（递归扫描整个 game/）
basename_index = defaultdict(list)
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in ('cache', 'saves', '__pycache__', 'tl')]
    for fn in filenames:
        basename_index[fn.lower()].append(os.path.join(dirpath, fn))

print("Indexed files:", sum(len(v) for v in basename_index.values()))

str_re = re.compile(r'"([^"\\]*(?:\\.[^"\\]*)*)"|\'([^\'\\]*(?:\\.[^\'\\]*)*)\'')

missing = defaultdict(list)
total_refs = 0

for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in ('cache', 'saves', '__pycache__', 'tl')]
    for fn in filenames:
        if not fn.endswith('.rpy'):
            continue
        if '.bak' in fn:
            continue
        if fn.startswith('_'):
            continue  # skip probe files
        fp = os.path.join(dirpath, fn)
        rel_fp = os.path.relpath(fp, ROOT)
        try:
            with open(fp, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        except Exception:
            continue
        for ln, line in enumerate(lines, 1):
            if line.lstrip().startswith('#'):
                continue  # skip comment lines
            for m in str_re.finditer(line):
                s = m.group(1) or m.group(2) or ''
                if not s:
                    continue
                sl = s.lower()
                if not sl.endswith(EXTS):
                    continue
                # 跳过明显是模板/格式串的
                if '%' in s or '{' in s or s.startswith('.') or s.endswith('/'):
                    continue
                if s.startswith('http') or s.startswith('//'):
                    continue
                # 跳过运行时截图产物
                if 'shot' in s.lower() and s.startswith('_'):
                    continue
                # 设计内豁免：占位 token / 通配符 / 模板占位
                if any(tok in s for tok in ('xxx', '[prefix_]', '**', '真实图', '<id>', 'diag_')):
                    continue
                # 设计内豁免：quick_icon_btn 缺图回退文字（注释明载）
                if 'quick_icon_btn' in line and os.path.basename(s).startswith('icon_'):
                    continue
                # 设计内豁免：Frame([...]) 回退列表首图可缺（回退到第二张）
                if 'Frame(' in line:
                    continue
                total_refs += 1
                base = os.path.basename(s.replace('/', os.sep)).lower()
                if base not in basename_index:
                    missing[s].append("%s:%d" % (rel_fp, ln))

print("Total asset refs:", total_refs)
print("Missing basenames:", len(missing))
print("=" * 60)
for path, locs in sorted(missing.items()):
    print("\nMISSING:", path)
    for l in locs[:4]:
        print("   ", l)
    if len(locs) > 4:
        print("    ... +%d more" % (len(locs) - 4))

# ⭐ 2026-10-17 补退出码（原脚本无 sys.exit ⇒ 恒 rc=0，run_checks 判据里是"装饰品"）：
#    有缺图候选 rc=1 → checkers.json review_rc=[1] 判 REVIEW（⛔ 不阻断）；全在盘 rc=0 → PASS。
sys.exit(1 if missing else 0)
