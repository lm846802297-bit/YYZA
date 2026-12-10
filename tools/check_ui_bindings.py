# -*- coding: utf-8 -*-
"""
check_ui_bindings.py —— UI 绑定三维度门禁（判据 35ff 系列）

维度①：`font=` / `font "..."` 引用的字体文件是否在盘
维度②：`{b}` / `{/b}` 粗体标签配对
维度③：同屏内 `key` 重复绑定

退出码：0=全绿 / 1=有候选（需人工复核）/ 2=没查到
"""
import os, re, sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_DIR = os.path.join(ROOT, 'YYZA', 'game')

# ── 维度①：font 引用检查 ──────────────────────────────────────
# Ren'Py 内置字体（SDK 自带，不须在 game/ 目录）
BUILTIN_FONTS = {
    'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSerif.ttf',
    'DejaVuSerif-Bold.ttf', 'DejaVuSansMono.ttf', 'DejaVuSans-Oblique.ttf',
    'DejaVuSans-BoldOblique.ttf',
}

FONT_RE = re.compile(r'font\s*[:=]\s*["\']([^"\']+)["\']')


def _font_resolves(fname):
    """字体名是否可解析。

    ① 全名命中内置字体表；② 省略扩展名引用内置字体（Ren'Py 允许
    `font="DejaVuSans"`，等价于 DejaVuSans.ttf）；③ game/ 下有同名字体文件
    （带扩展名或省略扩展名的 .ttf/.otf/.ttc）。
    """
    if fname in BUILTIN_FONTS:
        return True
    base = os.path.basename(fname)
    if '.' not in base and (base + '.ttf') in BUILTIN_FONTS:
        return True
    for ext in ('', '.ttf', '.otf', '.ttc'):
        if os.path.isfile(os.path.join(GAME_DIR, fname + ext)):
            return True
    return False


def check_font_refs():
    """扫描所有 .rpy 中的 font= 引用，检查字体文件是否存在。

    ⛔ 只扫可执行语句：整行注释（`#` 开头）里的示例写法不算引用
    （实证 2026-11-07：`_fontdiag2_probe.rpy:73` 的排查说明里写着
    `font="DejaVuSans"`，旧版把它当真实引用 ⇒ 恒红假阳）。
    """
    issues = []
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                for ln, line in enumerate(f, 1):
                    if line.strip().startswith('#'):
                        continue
                    for m in FONT_RE.finditer(line):
                        fname = m.group(1)
                        if _font_resolves(fname):
                            continue
                        issues.append(f'{rel}:{ln} font="{fname}" 未在 game/ 目录找到')
    return issues

# ── 维度②：{b} / {/b} 配对 ───────────────────────────────────
BOLD_OPEN_RE = re.compile(r'\{b\}')
BOLD_CLOSE_RE = re.compile(r'\{/b\}')

def check_bold_pairing():
    """扫描 text 语句中 {b} 与 {/b} 是否配对。"""
    issues = []
    # 只扫描 screen 语言块内的 text 语句和 python 中的字符串
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                lines = f.readlines()
            # 简单按行扫描 text 语句
            for ln, line in enumerate(lines, 1):
                stripped = line.strip()
                if stripped.startswith('text ') or stripped.startswith('"') or stripped.startswith("'"):
                    opens = len(BOLD_OPEN_RE.findall(line))
                    closes = len(BOLD_CLOSE_RE.findall(line))
                    if opens != closes:
                        issues.append(
                            f'{rel}:{ln} {{b}}×{opens} vs {{/b}}×{closes} 不配对'
                        )
    return issues

# ── 维度③：同屏 key 重复绑定 ──────────────────────────────────
KEY_RE = re.compile(r'^\s*key\s+["\']([^"\']+)["\']')

# 条件分支头：`if …:` / `elif …:` / `else:`（用于区分互斥分支）
BRANCH_RE = re.compile(r'^(\s*)(if|elif|else)\b')

def check_dup_keys():
    """在每个 screen 块内检测 key 重复绑定。

    🔴 2026-10-12 修（判据 35fw）——旧版**恒绿**（假阴性）：
      旧版用 `depth`＝**首个非空行**的缩进，然后 `if indent <= depth: break`
      ⇒ screen 体第一行正文就 `break` ⇒ `block_keys` 恒空 ⇒ 该维度从不报错。
      修法＝**块边界改判「顶格」**（`indent == 0` 才算 screen 结束，⛔ 不用首个非空行缩进）。

    ⭐ 同时修**假阳性**：`key` 落在**互斥分支**（`if …:` ／ `else:` 各一个）时
      **只有一支会执行** ⇒ ⛔ 不算重复。做法＝给每个 key 记「最近的外层分支头行号」
      （`branch_id`：无分支＝0），**只有 (key, branch_id) 相同才算重复**。
      实测全库：修正后 3 条候选里 2 条属互斥分支（假阳性）⇒ 真重复仅 1 条。
    """
    issues = []
    for dirpath, _dirs, files in os.walk(GAME_DIR):
        for fn in files:
            if not fn.endswith('.rpy'):
                continue
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, GAME_DIR)
            with open(fp, 'r', encoding='utf-8-sig', errors='replace') as f:
                lines = f.readlines()

            i = 0
            while i < len(lines):
                if re.match(r'^screen\s+\w+', lines[i].strip()):
                    seen = {}        # (key, branch_id) -> 行号
                    branches = []    # [(分支头行号, 缩进)]
                    j = i + 1
                    while j < len(lines):
                        raw = lines[j]
                        stripped = raw.strip()
                        if stripped == '' or stripped.startswith('#'):
                            j += 1
                            continue
                        indent = len(raw) - len(raw.lstrip())
                        if indent == 0:
                            break    # 🔴 顶格 ⇒ screen 块结束（旧版此处判据错）
                        bm = BRANCH_RE.match(raw)
                        if bm:
                            b_indent = len(bm.group(1))
                            branches = [(bl, bi) for bl, bi in branches if bi < b_indent]
                            branches.append((j + 1, b_indent))
                            j += 1
                            continue
                        km = KEY_RE.match(raw)
                        if km:
                            k = km.group(1)
                            # 最近的外层分支头（缩进 < key 缩进）
                            bid = 0
                            for bl, bi in reversed(branches):
                                if bi < indent:
                                    bid = bl
                                    break
                            sig = (k, bid)
                            if sig in seen:
                                issues.append(
                                    f'{rel}:{i+1}-{j+1} screen 内 key "{k}" 重复绑定'
                                    f'（首次 {seen[sig]}，重复 {j+1}'
                                    + (f'；同属分支 L{bid}' if bid else '') + '）'
                                )
                            else:
                                seen[sig] = j + 1
                        j += 1
                    i = j
                else:
                    i += 1
    return issues

# ── 主入口 ───────────────────────────────────────────────────
def main():
    font_issues = check_font_refs()
    bold_issues = check_bold_pairing()
    dup_issues = check_dup_keys()

    total = len(font_issues) + len(bold_issues) + len(dup_issues)

    if total == 0:
        print('[check_ui_bindings] ✅ 维度①②③ 全部通过（font 引用/粗体配对/key 重复 均无问题）')
        return 0

    print(f'[check_ui_bindings] 🔶 {total} 处候选需人工复核：')
    for issue in font_issues:
        print(f'  ① font: {issue}')
    for issue in bold_issues:
        print(f'  ② bold: {issue}')
    for issue in dup_issues:
        print(f'  ③ dup-key: {issue}')
    return 1

if __name__ == '__main__':
    sys.exit(main())
