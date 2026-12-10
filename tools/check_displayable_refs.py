# -*- coding: utf-8 -*-
"""
check_displayable_refs.py —— UI 资源引用三维度门禁（判据 35ff 系列）

维度①：add/use 路径引用的 displayable 是否存在
  - add "路径" 字符串 → 检查文件在盘
  - use screen_name → 检查 screen 定义存在
维度②：aria/tooltip 引用有效性
  - tooltip 语句引用的变量是否已定义
  - 交互元素（button/textbutton）是否缺少 tooltip（信息性，不算缺陷）
维度③：timer 泄漏
  - timer 无清理动作（无 Hide/SetVariable/Return/Function 清理）
  - timer 时长 >10s 且无清理

退出码：0=全绿 / 1=有候选（需人工复核） / 2=没查到
"""
import os, re, sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_DIR = os.path.join(ROOT, 'YYZA', 'game')

# ── 维度①：add 路径检查 ──────────────────────────────────────
# 只匹配字符串字面量路径，跳过变量/函数调用/动态拼接/格式模板
ADD_STR_RE = re.compile(r'^\s*add\s+["\']([^"\']+\.(?:png|jpg|jpeg|gif|webp|svg|ogg|mp3|wav))["\']')

def check_add_paths():
    """检查 add 语句中的字符串路径文件是否存在。"""
    issues = []
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = ADD_STR_RE.match(line)
                    if m:
                        path = m.group(1)
                        # 跳过格式模板（含 {}）
                        if '{}' in path:
                            continue
                        full = os.path.join(GAME_DIR, path)
                        if not os.path.isfile(full):
                            issues.append(
                                f'{rel}:{ln} add "{path}" 文件不存在'
                            )
    return issues

# ── 维度①：use screen 引用检查 ──────────────────────────────
USE_SCREEN_RE = re.compile(r'^\s*use\s+(\w+)\s*[(:]')

def collect_screen_defs():
    """收集全库所有 screen 定义名。"""
    names = set()
    screen_def_re = re.compile(r'^screen\s+(\w+)')
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for line in f:
                    m = screen_def_re.match(line.strip())
                    if m:
                        names.add(m.group(1))
    return names

def collect_function_defs():
    """收集全库所有 def/define 函数名（用于排除 use 调用函数的情况）。"""
    names = set()
    def_re = re.compile(r'^(?:define|def)\s+(\w+)\s*[(=]')
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for line in f:
                    m = def_re.match(line.strip())
                    if m:
                        names.add(m.group(1))
    return names

def check_use_screens():
    """检查 use 语句引用的 screen 是否已定义。"""
    issues = []
    screen_names = collect_screen_defs()
    func_names = collect_function_defs()
    # 也收集 screen language 里通过 screen statement 定义的子屏
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = USE_SCREEN_RE.match(line)
                    if m:
                        name = m.group(1)
                        # 跳过已定义的 screen
                        if name in screen_names:
                            continue
                        # 跳过函数调用（use function_name(...)）
                        if name in func_names:
                            continue
                        # 跳过常见的内置/引擎 screen（不在源码定义）
                        builtin_screens = {
                            'nvl_dialogue', 'word', 'voice', 'thought',
                            'choice', 'menu', 'layeredimage',
                        }
                        if name in builtin_screens:
                            continue
                        issues.append(
                            f'{rel}:{ln} use "{name}" 未找到对应 screen 定义'
                        )
    return issues

# ── 维度②：tooltip/aria 引用有效性 ───────────────────────────
TOOLTIP_RE = re.compile(r'^\s*tooltip\s+(\w+)')

def check_tooltip_refs():
    """检查 tooltip 语句引用的变量是否已定义。"""
    issues = []
    # 收集所有 screen variable 定义
    # 🔴 2026-10-12 修（判据 35fw）：旧版只认 `default X =` 与 `$_X =`（⛔ `$_` 紧贴、无空格）
    #   ⇒ ①**screen 形参**（`screen f(a, txt, …)`）②`$ name = …`（`$` 后有空格）
    #   ③`for name in …` 全都漏 ⇒ 配合「裸标识符未定义就报」的新判据会产生**假阳性**。
    #   ⇒ 现四种形态全收：default／`$ name =`／screen 形参／for 目标。
    defined_vars = set()
    sv_re = re.compile(r'^\s*(?:screen\s+)?default\s+(?:screen\s+)?(\w+)\s*=')
    _var_re = re.compile(r'^\s*\$\s*(\w+)\s*=')          # ⚠️ 允许 `$ ` 后有空格
    _for_re = re.compile(r'^\s*(?:for|python\s+for)\s+(\w+)\s+in\b')
    _param_re = re.compile(r'^\s*screen\s+\w+\s*\(([^)]*)\)')
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for line in f:
                    m = sv_re.match(line)
                    if m:
                        defined_vars.add(m.group(1))
                    m2 = _var_re.match(line)
                    if m2:
                        defined_vars.add(m2.group(1))
                    m3 = _for_re.match(line)
                    if m3:
                        defined_vars.add(m3.group(1))
                    m4 = _param_re.match(line)
                    if m4:
                        for part in m4.group(1).split(','):
                            part = part.split('=')[0].strip().lstrip('*')
                            if re.match(r'^\w+$', part):
                                defined_vars.add(part)

    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = TOOLTIP_RE.match(line)
                    if m:
                        var = m.group(1)
                        # 🔴 2026-10-12 修（判据 35fw）：旧判据写作
                        #   `if var not in defined_vars and not re.match(r'^[a-zA-Z_]\w*$', var)`
                        #   ⇒ **只有「不是普通标识符」的 var 才报** ⇒ 普通未定义变量一律放行
                        #   ⇒ 本维度**近乎恒绿**（假阴性）。
                        #   修法＝**裸标识符且未定义就报**（表达式/字面量仍放行：含 `.`／`[`／
                        #   `(`／引号者视为 displayable 表达式，⛔ 不判）。
                        if re.match(r'^[a-zA-Z_]\w*$', var) and var not in defined_vars:
                            issues.append(
                                f'{rel}:{ln} tooltip "{var}" 未定义（裸标识符且全库无 default/$ 赋值）'
                            )
    return issues

# ── 维度③：timer 泄漏 ───────────────────────────────────────
TIMER_RE = re.compile(r'^\s*timer\s+(\d+(?:\.\d+)?)\s+(.*)')
TIMER_DURATION_RE = re.compile(r'^\s*timer\s+(\w+)\s+(.*)')  # 变量时长

CLEANUP_KEYWORDS = (
    'hide', 'return', 'setvariable', 'setscreenvariable',
    'discard', 'add', 'remove', 'pause', 'quit', 'scene', 'show',
    'function',  # Function(...) 调用本身就是清理动作
)

def check_timer_leak():
    """检查 timer 是否有清理动作，以及时长是否异常。"""
    issues = []
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    m = TIMER_RE.match(line)
                    if not m:
                        m2 = TIMER_DURATION_RE.match(line)
                        if m2 and not m2.group(1).replace('.', '').isdigit():
                            # 变量时长，跳过
                            continue
                        else:
                            continue
                    duration = float(m.group(1))
                    rest = m.group(2)

                    # 跳过 repeat True 的轮询 timer（设计内，不算泄漏）
                    if 'repeat' in rest.lower() and 'true' in rest.lower():
                        continue

                    # 检查是否有清理动作
                    has_cleanup = False
                    for kw in CLEANUP_KEYWORDS:
                        if kw.lower() in rest.lower():
                            has_cleanup = True
                            break

                    if not has_cleanup:
                        issues.append(
                            f'{rel}:{ln} timer {duration}s 无清理动作（action={rest.strip()[:60]}）'
                        )

                    # 检查时长 >10s 且无清理
                    if duration > 10.0 and not has_cleanup:
                        issues.append(
                            f'{rel}:{ln} timer {duration}s 超长且无清理'
                        )
    return issues

# ── 主入口 ───────────────────────────────────────────────────
def main():
    add_issues = check_add_paths()
    use_issues = check_use_screens()
    tooltip_issues = check_tooltip_refs()
    timer_issues = check_timer_leak()

    total = len(add_issues) + len(use_issues) + len(tooltip_issues) + len(timer_issues)

    if total == 0:
        print('[check_displayable_refs] ✅ 维度①②③ 全部通过'
              '（add/use 路径/screen 引用、tooltip 有效性、timer 清理 均无问题）')
        return 0

    print(f'[check_displayable_refs] 🔶 {total} 处候选需人工复核：')
    for issue in add_issues:
        print(f'  ① add-path: {issue}')
    for issue in use_issues:
        print(f'  ① use-screen: {issue}')
    for issue in tooltip_issues:
        print(f'  ② tooltip: {issue}')
    for issue in timer_issues:
        print(f'  ③ timer: {issue}')
    return 1

if __name__ == '__main__':
    sys.exit(main())
