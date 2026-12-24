# -*- coding: utf-8 -*-
"""
check_jump_label_define.py —— 跳转/标签/定义四维度门禁

维度①：jump/call 引用的 label 是否存在
维度②：label 重复定义
维度③：define 重复定义
维度④：tracked 脚本的静态 jump/call 是否指向「仅由未跟踪（含被 .gitignore 忽略）的 .rpy 文件定义」的 label
       —— 干净克隆缺少这些文件，Ren'Py lint 会报 nonexistent label；本机探针跳转应改用 jump expression。

退出码：0=全绿 / 1=有候选 / 2=没查到
"""
import os, re, shutil, subprocess, sys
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

def _iter_static_refs(fp, rel):
    """产出 (rel, ln, kw, name)：静态 jump/call 引用（跳过 Ren'Py 关键字/表达式跳转）。"""
    with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
        for ln, line in enumerate(f, 1):
            for pattern, kw in [(JUMP_RE, 'jump'), (CALL_RE, 'call')]:
                m = pattern.match(line)
                if not m:
                    continue
                name = m.group(1)
                # 过滤 Ren'Py 关键字语法
                # call screen <name> → name 是 screen 不是 label
                if name == 'screen':
                    continue
                # jump expression <expr> / call expression <expr> → 不是 label 引用
                if name == 'expression':
                    continue
                # jump <expression> 语法（jump 后跟表达式）
                rest = line[m.end():].strip()
                if rest.startswith('(') or rest.startswith('"') or rest.startswith("'"):
                    continue
                yield rel, ln, kw, name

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
            for _rel, ln, kw, name in _iter_static_refs(fp, rel):
                if name not in defined:
                    issues.append(
                        f'{rel}:{ln} {kw} "{name}" 未找到对应 label 定义'
                    )
    return issues

# ── 维度④：tracked 脚本不得静态依赖仅未跟踪文件定义的 label ──
def _find_git():
    exe = shutil.which('git')
    if exe:
        return exe
    for cand in (r'C:\Program Files\Git\cmd\git.exe', r'C:\Program Files\Git\bin\git.exe'):
        if os.path.isfile(cand):
            return cand
    return None

def collect_tracked_game_files():
    """返回 YYZA/game 下已跟踪文件的仓库相对 posix 路径集合；无法判断时返回 None。"""
    git = _find_git()
    if not git:
        return None
    try:
        top = subprocess.run([git, '-C', ROOT, 'rev-parse', '--show-toplevel'],
                             capture_output=True, timeout=20)
        if top.returncode != 0:
            return None
        top_dir = top.stdout.decode('utf-8', errors='replace').strip()
        if os.path.normcase(os.path.realpath(top_dir)) != os.path.normcase(os.path.realpath(ROOT)):
            return None
        res = subprocess.run([git, '-C', ROOT, 'ls-files', '-z', '--', 'YYZA/game'],
                             capture_output=True, timeout=30)
        if res.returncode != 0:
            return None
        raw = res.stdout.decode('utf-8', errors='replace')
        return {p.replace('\\', '/') for p in raw.split('\0') if p}
    except Exception:
        return None

def check_untracked_only_label_refs(tracked_files):
    """tracked 脚本的静态 jump/call 指向仅由未跟踪文件定义（远端干净克隆没有它）的 label。"""
    issues = []
    label_files = {}
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, ROOT).replace(os.sep, '/')
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for line in f:
                    m = LABEL_DEF_RE.match(line)
                    if m:
                        label_files.setdefault(m.group(1), set()).add(rel)
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, ROOT).replace(os.sep, '/')
            if rel not in tracked_files:
                continue
            for _rel, ln, kw, name in _iter_static_refs(fp, rel):
                defs = label_files.get(name)
                if not defs:
                    continue  # 完全缺失由维度①负责
                if not any(d in tracked_files for d in defs):
                    where = ', '.join(sorted(defs))
                    issues.append(
                        f'{rel}:{ln} {kw} "{name}" 仅定义在未跟踪/被忽略文件: {where}'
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
    tracked_files = collect_tracked_game_files()
    untracked_issues = (check_untracked_only_label_refs(tracked_files)
                        if tracked_files is not None else [])

    total = len(jump_issues) + len(label_issues) + len(define_issues) + len(untracked_issues)

    if total == 0:
        dim4_state = '已检查 0 处' if tracked_files is not None else '跳过（未检测到 git 工作树/命令）'
        print('[check_jump_label_define] ✅ 维度①②③④ 全部通过'
              '（jump/call 引用、label 重复定义、define 重复定义、未跟踪定义 均无问题'
              f'；维度④{dim4_state}）')
        return 0

    print(f'[check_jump_label_define] 🔶 {total} 处候选需人工复核：')
    for issue in jump_issues:
        print(f'  ① jump-call: {issue}')
    for issue in label_issues:
        print(f'  ② label-dup: {issue}')
    for issue in define_issues:
        print(f'  ③ define-dup: {issue}')
    for issue in untracked_issues:
        print(f'  ④ untracked-def: {issue}')
    return 1

if __name__ == '__main__':
    sys.exit(main())
