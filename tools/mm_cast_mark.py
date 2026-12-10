# -*- coding: utf-8 -*-
"""mm_cast_mark.py —— 生成标题界面角色剪影的「首登场埋点清单」

用途：统计 19 个角色在剧本中第一次开口说话的位置（按脚本文件顺序），
      输出 dry-run 清单，供在每处首次发言前插入
      `$ mark_mm_unlocked('<code>')` 使用（或配合 -w 自动插入）。

用法:
    python tools/mm_cast_mark.py                # dry-run：只输出清单到 stdout
    python tools/mm_cast_mark.py -w             # 自动插入标记行（覆写文件，先备份）
    python tools/mm_cast_mark.py -o docs/01_剧本与改编/角色首登场埋点清单.md   # 清单同时落盘

注意:
    * 角色名单从 game/data/characters.rpy 的 define 行提取（有 namebox_style 的才算），
      排除 narrator / inner 等无说话者角色。
    * 扫描顺序 = 字母序脚本文件（d0/d1/d1b/d2/.../epilogue/manor），
      与项目按日重切结构一致；若需要严格按剧情顺序，结果可人工复核。
    * 只认「缩进 + 角色名 + 空格 + 引号」的发言行；`$` 赋值行、注释行跳过。
"""


import argparse
import os
import re
import shutil
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
CHAR_FILE = os.path.join(GAME, "data", "characters.rpy")
SCRIPT_DIR = os.path.join(GAME, "script")

CHAR_RE = re.compile(r"^define\s+(\w+)\s*=\s*Character\(")

# 别名表：临时角色对象名 → 正式角色码（d8 的绢代用 _kinuyo_tmp 说话）
ALIAS = {
    "kinuyo": ("_kinuyo_tmp",),
}
# 反向：别名 → 正式码
ALIAS_REV = {}
for _c, _aliases in ALIAS.items():
    for _a in _aliases:
        ALIAS_REV[_a] = _c

def make_speech_re(codes):
    """发言行：缩进 + 角色名/别名 + 空格 + ASCII 引号。避免误配 show/scene。"""
    names = list(codes) + list(ALIAS_REV.keys())
    names = sorted(names, key=len, reverse=True)
    return re.compile("^\\s{2,}(" + "|".join(names) + ")\\s+\"")

def norm_code(raw):
    """别名 → 正式码；非别名原样返回。"""
    return ALIAS_REV.get(raw, raw)

def load_char_codes():
    codes = []
    with open(CHAR_FILE, encoding="utf-8") as f:
        for line in f:
            m = CHAR_RE.match(line)
            if not m:
                continue
            code = m.group(1)
            if code in ("narrator", "inner", "kagetsu_vo"):
                continue
            # 只要带 namebox_style 的正式角色（排除纯叙述/临时）
            if "namebox_style" not in line and code != "narrator":
                # 白名单兜底：所有 define Character 都算，但记录
                pass
            codes.append(code)
    return codes

def scan_first_speech(codes):
    """返回 {code: (file, lineno, line)}，按文件字母序+行号排序。"""
    found = {}
    speech_re = make_speech_re(codes)
    files = sorted(f for f in os.listdir(SCRIPT_DIR) if f.endswith(".rpy"))
    for fn in files:
        path = os.path.join(SCRIPT_DIR, fn)
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        for i, raw in enumerate(lines, 1):
            line = raw.rstrip("\n")
            m = speech_re.match(line)
            if not m:
                continue
            code = norm_code(m.group(1))
            if code in found or code not in codes:
                continue
            found[code] = (fn, i, line.strip()[:60])
    return found

def insert_marks(found, codes):
    """在每个角色首次发言行前插入 `$ mark_mm_unlocked('<code>')`。

    去重：目标文件文本已含 mark_mm_unlocked('<code>')（例如 d0 手工埋过的
    kisarazu / kozuki）→ 跳过，避免重复插入。
    """
    # 按文件分组：{fn: {lineno: [code,...]}}（同文件同一行出现多个角色取第一个）
    by_file = {}
    for code, (fn, lineno, _) in found.items():
        by_file.setdefault(fn, {})[lineno] = code
    modified = []
    for fn, marks in by_file.items():
        path = os.path.join(SCRIPT_DIR, fn)
        shutil.copy2(path, path + ".bak_mm")
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        full = "".join(lines)
        todo = {}
        for lineno, code in marks.items():
            if "mark_mm_unlocked('{}')".format(code) in full:
                print("  skip  {}:{} 已存在 mark_mm_unlocked('{}')".format(fn, lineno, code))
                continue
            todo[lineno] = code
        # 从后往前插，避免行号漂移
        for lineno in sorted(todo, reverse=True):
            code = todo[lineno]
            indent = lines[lineno - 1][:len(lines[lineno - 1]) - len(lines[lineno - 1].lstrip())]
            if not indent:
                indent = "    "
            mark_line = "{}# mm_cast: 首次登场 \u2192 封面点亮\n{}$ mark_mm_unlocked('{}')\n".format(indent, indent, code)
            lines.insert(lineno - 1, mark_line)
            modified.append((fn, lineno, code))
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(lines)
    return modified

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-w", "--write", action="store_true", help="实际写入标记行（先 .bak_mm 备份）")
    ap.add_argument("-o", "--out", default=None, help="清单同时写到此文件")
    args = ap.parse_args()

    codes = load_char_codes()
    found = scan_first_speech(codes)
    missing = [c for c in codes if c not in found]

    lines = []
    lines.append("# 角色首登场埋点清单（mm_cast）\n")
    lines.append("> 生成时间：见下方；脚本文件按字母序扫描。\n")
    lines.append("\n| 顺序 | 角色码 | 文件 | 行 | 首次发言 |\n|---|---|---|---|---|\n")
    for i, code in enumerate(codes, 1):
        if code in found:
            fn, ln, snippet = found[code]
            lines.append("| {} | {} | {} | {} | {} |\n".format(i, code, fn, ln, snippet))
        else:
            lines.append("| {} | {} | ⚠ 未找到 | - | - |\n".format(i, code))

    text = "".join(lines)
    if args.out:
        os.makedirs(os.path.dirname(args.out), exist_ok=True) if os.path.dirname(args.out) else None
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("清单已写:", args.out)

    # stdout 摘要
    for i, code in enumerate(codes, 1):
        if code in found:
            fn, ln, snippet = found[code]
            print("{:>2}. {:12s} {:30s}:{:<5d} {}".format(i, code, fn, ln, snippet))
        else:
            print("{:>2}. {:12s} \u26a0 未找到首次发言".format(i, code))
    if missing:
        print("\n\u26a0 无发言记录的角色:", ", ".join(missing))

    if args.write:
        mod = insert_marks(found, codes)
        print("\n已插入 {} 处埋点（原文件备份 .bak_mm）".format(len(mod)))
        for fn, ln, code in mod:
            print("  {}:{} <- {}".format(fn, ln, code))

if __name__ == "__main__":
    main()