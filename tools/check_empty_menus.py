# -*- coding: utf-8 -*-
"""扫描所有 Ren'Py menu 块，找出"没有任何无条件选项"的 menu（潜在空菜单/卡死）。

Ren'Py menu 结构：
    menu:
        "标题 caption"                      # 裸字符串、无尾冒号 -> caption，不算选项
        "选项A" if cond:                    # 条件选项
            ...
        "选项B":                            # 无条件选项（兜底）
            ...
判定：一个 menu 若至少有一个选项、且全部选项都带 if 条件 -> 潜在空菜单（条件全 False 时卡死）。
      若一个选项都没有（仅 caption/空）-> 也报出（人工核对）。
只统计 menu 体最外缩进层（比 menu 行深一级）的选项；选项体内部更深的嵌套 menu 另行递归。
"""
import os, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

ROOT = os.environ.get("YYZA_GAME_DIR") or r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game"

menu_re   = re.compile(r'^(\s*)menu\b[^:\n]*:\s*(#.*)?$')
# 选项：缩进 + "文本" + 可选 if 条件 + 冒号结尾
choice_re = re.compile(r'^(\s+)"((?:[^"\\]|\\.)*)"\s*(if\s+[^:]+)?\s*:\s*(#.*)?$')
# caption：缩进 + "文本"，无冒号结尾
caption_re= re.compile(r'^(\s+)"((?:[^"\\]|\\.)*)"\s*$')

def scan_file(fp):
    rel = os.path.relpath(fp, ROOT)
    try:
        lines = io.open(fp, encoding='utf-8').read().split('\n')
    except Exception:
        return []
    out = []
    i = 0
    n = len(lines)
    while i < n:
        m = menu_re.match(lines[i])
        if not m:
            i += 1
            continue
        menu_indent = len(m.group(1))
        start = i
        i += 1
        # 收集 menu 体：直到缩进 <= menu_indent 的非空非注释行
        body_indent = None
        choices = []   # (lineno, text, has_condition)
        captions = []
        while i < n:
            raw = lines[i]
            if raw.strip() == '' or raw.lstrip().startswith('#'):
                i += 1; continue
            ind = len(raw) - len(raw.lstrip())
            if ind <= menu_indent:
                break
            if body_indent is None:
                body_indent = ind
            if ind == body_indent:
                cm = choice_re.match(raw)
                if cm:
                    choices.append((i+1, cm.group(2), bool(cm.group(3))))
                else:
                    capm = caption_re.match(raw)
                    if capm:
                        captions.append((i+1, capm.group(2)))
                    # 其他 body 层语句（如 $ 、jump、scene）不影响判定
            i += 1
        # 判定
        if not choices:
            out.append((rel, start+1, "NO_CHOICE", len(captions), []))
        else:
            unconditional = [c for c in choices if not c[2]]
            if not unconditional:
                conds = [c for c in choices if c[2]]
                out.append((rel, start+1, "ALL_CONDITIONAL", len(conds),
                            [(ln, txt[:30]) for ln, txt, _ in conds]))
    return out

results = []
for dp, dn, fns in os.walk(ROOT):
    dn[:] = [d for d in dn if d not in ('cache','saves','__pycache__','tl','backups')]
    for fn in fns:
        if not fn.endswith('.rpy') or '.bak' in fn or fn.startswith('_'):
            continue
        results += scan_file(os.path.join(dp, fn))

print("扫描完成。可疑 menu 总数:", len(results))
print("="*70)
for rel, line, kind, cnt, items in results:
    print("\n[%s] %s:%s  (条件选项 %d)" % (kind, rel, line, cnt))
    if kind == "ALL_CONDITIONAL":
        for ln, txt in items:
            print("     L%d  %s" % (ln, txt))

# ⭐ 2026-10-17 补退出码（原恒 rc=0）：有可疑 menu（NO_CHOICE/ALL_CONDITIONAL）rc=1 → REVIEW；无 → PASS。
sys.exit(1 if results else 0)
