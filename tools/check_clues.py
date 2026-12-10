# -*- coding: utf-8 -*-
"""核对 clues.rpy 里 CLUES_R / CLUES_H / CLUES_U 字典的编号完整性，
   并扫描代码里 has()/set()/CLUES_xxx[] 引用是否都有对应 key。"""
import os, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 2026-10-12 m06545：原为硬编码绝对路径（换机即废，且沙箱对照无法改写）
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "YYZA", "game")

# 1. 解析 clues.rpy，提取三个字典的 key
clues_path = os.path.join(ROOT, "data", "clues.rpy")
with open(clues_path, encoding='utf-8') as f:
    src = f.read()

def extract_dict_keys(text, dict_name):
    """粗略提取 define NAME = { ... } 里的顶层 key（"XXX": 形式）。"""
    # 找到 define NAME = { 起始
    m = re.search(r'define\s+' + dict_name + r'\s*=\s*\{', text)
    if not m:
        return None, -1
    start = m.end()
    depth = 1
    i = start
    while i < len(text) and depth > 0:
        c = text[i]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
        i += 1
    body = text[start:i-1]
    # 提取顶层 key：行首缩进 + 引号
    keys = re.findall(r'^\s*"([^"]+)"\s*:', body, re.M)
    return keys, m.start()

# ⚠️ 2026-10-10：移除 `CLUES_W`——W 系列（真相圣经文件 22.5）走
#   `YYZA/game/data/w_series.rpy` 的生成常量 + 函数（w_series_chain 等），
#   **不使用 CLUES_* 字典**；原检查恒报 NOT FOUND，属期望过时（非游戏缺陷）。
for d in ["CLUES_R", "CLUES_H", "CLUES_U", "CLUES_ACHIEVE"]:
    keys, pos = extract_dict_keys(src, d)
    if keys is None:
        print("%s: NOT FOUND" % d)
        continue
    print("\n=== %s: %d keys ===" % (d, len(keys)))
    # 按前缀分组
    if d == "CLUES_R":
        nums = sorted(int(k[1:]) for k in keys if re.match(r'^R\d+$', k))
        print("  R numbers:", nums)
        expected = set(range(1, max(nums)+1)) if nums else set()
        missing = sorted(expected - set(nums))
        print("  Missing numbers in 1..%d: %s" % (max(nums) if nums else 0, missing))
        dup = [n for n in set(nums) if nums.count(n) > 1]
        if dup:
            print("  !! DUPLICATE:", dup)
        # 非标准 key
        weird = [k for k in keys if not re.match(r'^R\d+$', k)]
        if weird:
            print("  Non-standard keys:", weird)
    elif d == "CLUES_H":
        nums = sorted(int(k[1:]) for k in keys if re.match(r'^H\d+$', k))
        print("  H count:", len(nums), "range:", (min(nums), max(nums)) if nums else None)
    elif d == "CLUES_U":
        nums = sorted(int(k[1:]) for k in keys if re.match(r'^U\d+$', k))
        print("  U count:", len(nums), "range:", (min(nums), max(nums)) if nums else None)

# 2. 扫描所有 .rpy 里 has("Rxx") / set_flag("Rxx") / grant_flag("Rxx") 引用
print("\n\n=== 扫描代码里 R/H/U/A flag 引用 ===")
ref_re = re.compile(r'(?:has|set_flag|grant_flag|unlock_flag|clear_flag|is_flag|CLUES_R|CLUES_H|CLUES_U|CLUES_ACHIEVE)\s*[\(\[.][\s]*["\']([RHUAW]\d+[A-Z_]*)["\']')

referenced = set()
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in ('cache','saves','__pycache__','tl')]
    for fn in filenames:
        if not fn.endswith('.rpy') or '.bak' in fn:
            continue
        fp = os.path.join(dirpath, fn)
        try:
            with open(fp, encoding='utf-8') as f:
                for ln, line in enumerate(f, 1):
                    for m in ref_re.finditer(line):
                        referenced.add(m.group(1))
        except Exception:
            pass

# 收集所有定义过的 key
defined = set()
for d in ["CLUES_R","CLUES_H","CLUES_U","CLUES_ACHIEVE"]:
    keys, _ = extract_dict_keys(src, d)
    if keys:
        defined.update(keys)

# 引用了但没定义的
undefined_refs = sorted(r for r in referenced if r not in defined)
print("Referenced flag-like tokens:", len(referenced))
print("Referenced but NOT defined in clues.rpy CLUES_*:")
for r in undefined_refs:
    print("   MISSING DEF:", r)

# 退出码（2026-10-12 m06545 补）：本器此前**没有 sys.exit(...)**，脚本跑完就正常结束
# ⇒ rc 恒 0，红旗只印在 stdout ⇒ 在 `tools/run_checks.py` 汇总里**永远不可见**
# （判据 35fg「门禁会静默失效」的一类；由阳性对照体检发现）。
_passed = not undefined_refs
print("\nRESULT: %s（未定义引用 %d 个）" % ("PASS" if _passed else "FAIL", len(undefined_refs)))
sys.exit(0 if _passed else 1)
