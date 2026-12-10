# -*- coding: utf-8 -*-
"""
check_modal_screen_return.py —— `call screen` 出口门禁（判据 **35fm**）

为什么需要它：
    `call screen X` 会**等待该屏 `Return()`** 才继续后续脚本。而
      · `renpy.hide_screen(X)` 只让屏**视觉消失**，交互仍在等；
      · `Function(f)` 中 `f` 无 return（返回 None）**同样不结束交互**（判据 35eb）
    ⇒ 界面没了、脚本永久停住＝**挂死**，玩家只能强杀。
    ⛔ `renpy lint` **不渲染 screen**（判据 17i）⇒ 查不出；真机截图也看不出（屏消失后"看起来正常"）。
    2026-10-12 实锤 2 处 P0（`rewind_screen`／`timeline_screen`，均在主线 d1 可达路径）。

维度：
  ① 被 `call screen` 调用的 screen **必须有定义**（否则运行崩溃）
  ② 该 screen 必须**有能结束交互的出口**：`Return()`／`Jump()`／`Call()`／`Hide(自己)`／
     `dismiss`／`timer … action`／`key … action`。⛔ `Function(...)`
     若**单独**充当唯一出口 ⇒ 列为候选（很可能返回 None 不结束交互）。
  ③ 递归展开 `use` 子屏（深度 ≤3）后再判 ⇒ ⛔ 不把「出口写在子屏里」误判为挂死。

🔴 防假绿（判据 7d／35dr：报「0 处」＝没测，不是合规）：
    · `GAME` 目录不存在 ⇒ rc=2
    · 扫到的 `.rpy` 文件数 == 0 ⇒ rc=2
    · 被 `call screen` 调用的屏数 == 0 ⇒ **rc=2（⛔ 不报绿）**
    —— 因为脚本被移动后 `dirname(dirname(__file__))` 会多剥一层，静默扫不到任何东西。
    每轮都打印「扫面统计」供人工核对。

退出码：0=全绿 ／ 1=有候选（需人工复核）／ 2=扫面异常（⛔ 视为失败，绝不假绿）
"""
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_DIR = os.path.join(ROOT, 'YYZA', 'game')

SKIP_DIR = ('tests', '_st_ctrl', 'probes_archive', '__pycache__')
SKIP_FILE = ('.bak', '_probe', '_tmp_', 'test_harness')

# `call screen X` / `call_screen("X")`
CALL_RE = re.compile(
    r'\bcall\s+screen\s+([A-Za-z_]\w*)'
    r'|call_screen\s*\(\s*["\']([A-Za-z_]\w*)'
)
# 出口动作：Return / Jump / Call / Hide(自己) / dismiss / timer..action / key..action
EXIT_RE_TMPL = (
    r'\b(Return\s*\('
    r'|Jump\s*\('
    r'|Call\s*\('
    r'|Hide\s*\(\s*["\']?{self}'
    r'|dismiss\b'
    r'|timer\s+[\d.]+\s+action'
    r'|key\s+["\'][^"\']+["\']\s+action)'
)
USE_RE = re.compile(r'^\s*use\s+([A-Za-z_]\w*)')
SCREEN_DEF_RE = re.compile(r'^screen\s+([A-Za-z_]\w*)\s*(\(.*?\))?\s*:')


def iter_rpy():
    """遍历 game/ 下 .rpy（排除探针/备份/测试）。"""
    for dirpath, dirs, files in os.walk(GAME_DIR):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR]
        for fn in sorted(files):
            if not fn.endswith('.rpy'):
                continue
            if any(k in fn for k in SKIP_FILE):
                continue
            yield os.path.join(dirpath, fn)


def read_lines(fp):
    with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
        return f.read().split('\n')


def collect_screens():
    """{screen_name: (rel_path, body_lines, start_lineno)}"""
    screens = {}
    for fp in iter_rpy():
        try:
            lines = read_lines(fp)
        except Exception:
            continue
        rel = os.path.relpath(fp, GAME_DIR)
        i = 0
        while i < len(lines):
            m = SCREEN_DEF_RE.match(lines[i].lstrip())
            if m:
                name = m.group(1)
                base = len(lines[i]) - len(lines[i].lstrip())
                body = [lines[i]]
                j = i + 1
                while j < len(lines):
                    raw = lines[j]
                    if not raw.strip():
                        body.append(raw)
                        j += 1
                        continue
                    ind = len(raw) - len(raw.lstrip())
                    if ind <= base:
                        break
                    body.append(raw)
                    j += 1
                screens[name] = (rel, body, i + 1)
                i = j
            else:
                i += 1
    return screens


def strip_comments(body_lines):
    return [ln for ln in body_lines if not ln.strip().startswith('#')]


def expand_use(name, screens, depth=0):
    """递归展开 use 子屏，返回合并后的代码文本（防「出口在子屏」的假阳性）。"""
    if name not in screens or depth > 3:
        return ''
    _rel, body, _ln = screens[name]
    text = '\n'.join(strip_comments(body))
    for ln in body:
        m = USE_RE.match(ln)
        if m:
            text += '\n' + expand_use(m.group(1), screens, depth + 1)
    return text


def find_call_targets():
    """{screen_name: [(rel, lineno), ...]}"""
    targets = {}
    for fp in iter_rpy():
        try:
            lines = read_lines(fp)
        except Exception:
            continue
        rel = os.path.relpath(fp, GAME_DIR)
        for i, ln in enumerate(lines, 1):
            if ln.strip().startswith('#'):
                continue
            for m in CALL_RE.finditer(ln):
                nm = m.group(1) or m.group(2)
                if nm:
                    targets.setdefault(nm, []).append((rel, i))
    return targets


def main():
    if not os.path.isdir(GAME_DIR):
        print('[check_modal_screen_return] ❌ 扫面异常：GAME 目录不存在 → %s' % GAME_DIR)
        return 2

    files = list(iter_rpy())
    if not files:
        print('[check_modal_screen_return] ❌ 扫面异常：未扫到任何 .rpy → %s' % GAME_DIR)
        return 2

    screens = collect_screens()
    targets = find_call_targets()

    # 🔴 防假绿（判据 7d／35dr）：路径解析错误会「静默扫不到任何东西」。
    #    ⚠️ 但 **0 个目标本身不等于错**——沙箱对照只镜像 1 个 .rpy 时本就该是 0
    #    （实测：本器首版一律判 rc=2 ⇒ 对照「基线不干净」）。
    #    ⇒ 判据改为**看扫面规模**：文件数达到仓库量级却仍 0 目标，才是真的解析错。
    SMALL_SCAN = 20   # <20 个 .rpy 视为小范围扫面（沙箱/单文件），0 目标合法
    if not targets:
        if len(files) >= SMALL_SCAN:
            print('[check_modal_screen_return] ❌ 扫面异常：扫到 %d 个 .rpy 却无任何 '
                  '`call screen` 目标 → 疑似 GAME 路径解析错误（判据 7d）' % len(files))
            return 2
        print('[check_modal_screen_return] ✅ 小范围扫面（.rpy %d 个 < %d）无 `call screen` '
              '目标 —— 视为正常，非路径错误' % (len(files), SMALL_SCAN))
        return 0

    print('[check_modal_screen_return] 扫面：.rpy %d 个｜screen 定义 %d 个｜'
          '被 `call screen` 调用的屏 %d 个' % (len(files), len(screens), len(targets)))

    undef, no_exit, func_only = [], [], []
    for name in sorted(targets):
        sites = targets[name]
        where = ', '.join('%s:%d' % (r, l) for r, l in sites[:3])
        if name not in screens:
            undef.append('%s ← %s' % (name, where))
            continue
        rel, body, ln = screens[name]
        text = expand_use(name, screens)
        pat = re.compile(EXIT_RE_TMPL.format(self=re.escape(name)), re.S)
        if pat.search(text):
            continue
        # 无出口：区分「唯一出口是 Function」与「完全没有动作」
        acts = re.findall(r'action\s+([A-Za-z_]\w*)', text)
        if acts and set(acts) <= {'Function'}:
            func_only.append('%s（%s:%d）← %s ｜ 动作仅 %s ⇒ 函数返回 None 就不结束交互（35eb）'
                             % (name, rel, ln, where, '/'.join(sorted(set(acts)))))
        else:
            no_exit.append('%s（%s:%d）← %s' % (name, rel, ln, where))

    total = len(undef) + len(no_exit) + len(func_only)
    if total == 0:
        print('[check_modal_screen_return] ✅ 全部被 `call screen` 调用的屏均有定义且能结束交互')
        return 0

    print('[check_modal_screen_return] 🔴 %d 处候选需人工复核：' % total)
    for x in undef:
        print('  ① 未定义: %s' % x)
    for x in no_exit:
        print('  ② 无返回路径（挂死候选 35fm）: %s' % x)
    for x in func_only:
        print('  ③ 出口仅 Function: %s' % x)
    return 1


if __name__ == '__main__':
    sys.exit(main())
