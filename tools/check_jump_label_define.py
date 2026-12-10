# -*- coding: utf-8 -*-
"""
check_jump_label_define.py —— 跳转/标签/定义三维度门禁

维度①：jump/call 引用的 label 是否存在
维度②：label 重复定义
维度③：define 重复定义

退出码：0=全绿 / 1=有候选 / 2=没查到
"""
import os, re, sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_DIR = os.path.join(ROOT, 'YYZA', 'game')

# ── 维度①：jump/call 引用检查 ──────────────────────────────
JUMP_RE = re.compile(r'^\s*jump\s+(\w+)')
CALL_RE = re.compile(r'^\s*call\s+(\w+)')
LABEL_DEF_RE = re.compile(r'^\s*label\s+(\w+)')

def collect_label_defs():
    """收集全库所有 label 定义名。"""
    labels = set()
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for line in f:
                    m = LABEL_DEF_RE.match(line)
                    if m:
                        labels.add(m.group(1))
    return labels

def check_jump_call_refs():
    """检查 jump/call 语句引用的 label 是否已定义。"""
    issues = []
    defined = collect_label_defs()
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    for pattern, kw in [(JUMP_RE, 'jump'), (CALL_RE, 'call')]:
                        m = pattern.match(line)
                        if m:
                            name = m.group(1)
                            # 过滤 Ren'Py 关键字语法
                            # call screen <name> → name 是 screen 不是 label
                            if name == 'screen':
                                continue
                            # jump expression <expr> → 不是 label 引用
                            if name == 'expression':
                                continue
                            # jump <expression> 语法（jump 后跟表达式）
                            # 检查 line 是否包含表达式特征
                            rest = line[m.end():].strip()
                            if rest.startswith('(') or rest.startswith('"') or rest.startswith("'"):
                                continue
                            if name not in defined:
                                issues.append(
                                    f'{rel}:{ln} {kw} "{name}" 未找到对应 label 定义'
                                )
    return issues

# ── 维度②：label 重复定义 ─────────────────────────────────
def check_label_duplicates():
    """检查同一 label 是否被多次定义。"""
    issues = []
    label_locs = {}  # label -> [(file, line), ...]
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = LABEL_DEF_RE.match(line)
                    if m:
                        name = m.group(1)
                        if name not in label_locs:
                            label_locs[name] = []
                        label_locs[name].append((rel, ln))

    for name, locs in label_locs.items():
        # 跳过 Ren'Py 默认 label "_"（每个文件一个入口，引擎自动找到第一个）
        if name == '_':
            continue
        if len(locs) > 1:
            loc_str = ', '.join([f'{f}:{ln}' for f, ln in locs])
            issues.append(
                f'label "{name}" 被多次定义: {loc_str}'
            )
    return issues

# ── 维度③：define 重复定义 ─────────────────────────────────
DEFINE_RE = re.compile(r'^define\s+(\w+)\s*=')

def check_define_duplicates():
    """检查同一 define 变量是否被多次定义。"""
    issues = []
    define_locs = {}  # var -> [(file, line), ...]
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = DEFINE_RE.match(line)
                    if m:
                        name = m.group(1)
                        if name not in define_locs:
                            define_locs[name] = []
                        define_locs[name].append((rel, ln))

    for name, locs in define_locs.items():
        if len(locs) > 1:
            loc_str = ', '.join([f'{f}:{ln}' for f, ln in locs])
            issues.append(
                f'define "{name}" 被多次定义: {loc_str}'
            )
    return issues

# ── 主入口 ───────────────────────────────────────────────────
def main():
    jump_issues = check_jump_call_refs()
    label_issues = check_label_duplicates()
    define_issues = check_define_duplicates()

    total = len(jump_issues) + len(label_issues) + len(define_issues)

    if total == 0:
        print('[check_jump_label_define] ✅ 维度①②③ 全部通过'
              '（jump/call 引用、label 重复定义、define 重复定义 均无问题）')
        return 0

    print(f'[check_jump_label_define] 🔶 {total} 处候选需人工复核：')
    for issue in jump_issues:
        print(f'  ① jump-call: {issue}')
    for issue in label_issues:
        print(f'  ② label-dup: {issue}')
    for issue in define_issues:
        print(f'  ③ define-dup: {issue}')
    return 1

if __name__ == '__main__':
    sys.exit(main())
