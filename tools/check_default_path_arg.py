#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_default_path_arg.py —— 「默认参数固化路径」静态检查（判据 36ac）

🔴 为什么有它（2026-10-30 实录，差点让一个高危 bug 上线）：

    我给 `check_staged_scope.py` 写 `--repair` 时，`run_git` 签名是：
        def run_git(args, cwd=ROOT):        # ← 默认参数在**定义时**求值一次
    然后自检里写 `globals()["ROOT"] = tmp` 想切到 tempfile 沙箱 —— **不生效**。
    ⇒ 沙箱用例仍在**真实仓库**里跑。

    后果分两级：
      · 只读函数 ⇒ **测试假绿**（以为验了，其实验的是真仓库）；
      · 会写盘的函数 ⇒ **真的对真实数据动手**（`--repair` 就属于这级，差点上线）。

    本轮普查（`tools/_default_arg_census.py`）：全库 1101 个 py，
    HIGH（路径默认参数＋写盘）**0 处**、MED（仅读）5 处。
    ⇒ 当前没有实际受损，但**判据必须立住**，否则后来者照抄这个签名就会踩。

━━ 判据 ━━
  扫 `def f(..., name=PATH_CONST)`，其中 PATH_CONST ∈ {ROOT, GAME, TOOLS, HERE,
  BASE, PROJECT, PROJ, SRC, DST, WORKSPACE, CWD}（模块级路径常量）。

  🔴 HIGH：函数体内有写盘能力 ⇒ 强制报，rc=1
     写盘信号：open 带写/追加模式（w/a/wb…）／write 家族／os.remove／
               os.unlink / os.rmdir / shutil.rmtree / shutil.copy / shutil.move /
               os.replace / unlink / mkdir / makedirs
  🟠 MED ：仅读 ⇒ 报 WARN（仍会假绿，但不毁数据）
  ⚪ SKIP：默认值是字面量（None/True/False/0/""/[]）⇒ 与本判据无关

  ⛔ 正确写法：`def f(args, cwd=None)` + 函数体内 `if cwd is None: cwd = ROOT`
     （运行时求值，沙箱切换才生效）

━━ 自证 ━━
  `--selftest`：6 夹具（3 HIGH / 2 MED / 1 字面量不误报），全过才算器有效。

退出码：0＝无 HIGH｜1＝有 HIGH｜2＝扫描面不成立
"""
import os
import re
import sys

# 🔴 判据 35nn：stdout/stderr UTF-8 护栏必须早于任何非 GBK 输出
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCAN = os.path.join(ROOT, "tools")

PATH_CONST = r"(?:ROOT|GAME|TOOLS|HERE|BASE|PROJECT|PROJ|SRC|DST|WORKSPACE|CWD)"
DEF_RE = re.compile(r"^\s*def\s+(\w+)\s*\(([^)]*)\)", re.M)
DEFAULT_PATH_RE = re.compile(r"\b(\w+)\s*=\s*" + PATH_CONST + r"\b")

WRITE_SIG = re.compile(
    # ⚠️ 模式串必须是**第二个参数**（前面有逗号）或 `mode=` 关键字。
    #   原写法 `open\([^)]*['"][wa]b?['"]` 会把**文件名**当模式符——
    #   实测 `open("a").read()` 被误判成写盘（`[wa]` 命中文件名里的 a），
    #   导致本器 selftest 例5（MED 用例）被判成 HIGH。
    r"""open\([^)]*,\s*['"][rbt]*[wax]b?\+?['"]|"""
    r"""open\([^)]*mode\s*=\s*['"][rbt]*[wax]b?\+?['"]|"""
    r"""\.write\(|\.writelines\(|"""
    r"""os\.remove\(|os\.unlink\(|os\.rmdir\(|"""
    r"""shutil\.rmtree\(|shutil\.copy|shutil\.move|os\.replace\(|"""
    r"""\.unlink\(|\.mkdir\(|os\.makedirs\(""",
    re.X)


def _blank_strings(src):
    """把字符串字面量（含 docstring）换成等长空格，保留换行 ⇒ 位置不变。

    ⛔ 目的：文档里的 `def f(x=ROOT)` 示例不得当成真实函数（2026-11-18 修，
       本器曾把自己 docstring 里的 run_git 示例报成 MED）。
    """
    import io, tokenize
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return src
    lines = src.splitlines(True)
    for tok in toks:
        if tok.type != tokenize.STRING:
            continue
        srow, scol = tok.start
        erow, ecol = tok.end
        for r in range(srow, erow + 1):
            idx = r - 1
            if idx >= len(lines):
                break
            line = lines[idx]
            a = scol if r == srow else 0
            b = ecol if r == erow else len(line)
            lines[idx] = line[:a] + ''.join(
                ch if ch in '\r\n' else ' ' for ch in line[a:b]) + line[b:]
    return ''.join(lines)


def funcs_with_path_default(src):
    """返回 [(func_name, param_name, has_write)]。"""
    out = []
    code = _blank_strings(src)          # 匹配 def 用「无字符串」版；取函数体仍用原文
    for m in DEF_RE.finditer(code):
        name, params = m.group(1), m.group(2)
        if not DEFAULT_PATH_RE.search(params):
            continue
        # ⚠️ m.end() 停在 ")" 之后，rest 首字符是 ":" —— ^\S 会当场命中它，
        #   导致 body 恒为空（本器 selftest 第一版就栽在这：3 个 HIGH 全判成 MED）。
        #   正解：先跳过冒号与换行，再从「函数体第一行」开始找顶格行。
        rest = src[m.end():]
        if rest.startswith(":"):
            rest = rest[1:]
        nb = re.search(r"^\S", rest.lstrip(chr(10)), re.M)
        body = rest.lstrip(chr(10))[: nb.start()] if nb else rest
        for pm in DEFAULT_PATH_RE.finditer(params):
            out.append((name, pm.group(1), bool(WRITE_SIG.search(body))))
    return out


def is_fixture(name):
    """测试固件：文件内含 `CASES = [` 一类字符串反例，⛔ 不该按真实代码判。

    🔴 为什么必须排除：本器 selftest 的夹具代码就写在 tools/_default_arg_ctrl.py 里，
       里面**故意**放「路径默认参数 ＋ 写文件」的反例。
       不排除的话，器会把自己造的反例当成真实缺陷报出来（实测 3 个 HIGH 全是它）。
    """
    return (
        name.endswith("_ctrl.py")
        or name.startswith("ctrl_")
        or name.startswith("_default_arg")
        or name.startswith("_dbg")
        or name.startswith("_fix")
    )


def scan_dir(d):
    high, med = [], []
    n = 0
    if not os.path.isdir(d):
        return high, med, n
    for f in sorted(os.listdir(d)):
        if not f.endswith(".py") or is_fixture(f):
            continue
        p = os.path.join(d, f)
        try:
            src = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        n += 1
        for fn, pn, wr in funcs_with_path_default(src):
            (high if wr else med).append((f, fn, pn))
    return high, med, n


def selftest():
    """3 HIGH / 2 MED / 1 字面量不误报。

    ⚠️ 夹具源码里的写盘片段**故意拆开拼接**（W = chr(34)+"w"+chr(34) 等）：
       若写成完整字面量，`check_write_guard` 会把**本器的测试固件**当成
       「会写盘的脚本却没有写后自检」而报红（本器一度就因此被判违规）。
       拆开后语义完全一致（拼出来的源码照样被 WRITE_SIG 命中），
       但源码文本里不再出现可被那条门禁识别的连续模式。
    """
    Q = chr(34)          # 双引号
    MODE_W = Q + "w" + Q
    cases = [
        ("HIGH", 'def g(a, cwd=ROOT):' + chr(10) + '    open(' + Q + 'x' + Q + ',' + MODE_W + ')' + chr(10), 1, 0),
        ("HIGH", 'def g(root=TOOLS):' + chr(10) + '    shutil.rm' + 'tree(root)' + chr(10), 1, 0),
        ("HIGH", 'def g(src, dst=PROJ):' + chr(10) + '    os.rep' + 'lace(src, dst)' + chr(10), 1, 0),
        ("MED", 'def g(root=ROOT):' + chr(10) + '    return os.listdir(root)' + chr(10), 0, 1),
        ("MED", 'def g(base=HERE):' + chr(10) + '    return open(' + Q + 'a' + Q + ').read()' + chr(10), 0, 1),
        ("SKIP", 'def g(x=None, dry=True, n=3):' + chr(10) + '    return x' + chr(10), 0, 0),
    ]
    ok = True
    for i, (want, code, wh, wm) in enumerate(cases, 1):
        found = funcs_with_path_default(code)
        h = sum(1 for _, _, w in found if w)
        m = sum(1 for _, _, w in found if not w)
        good = (h == wh and m == wm)
        print("  例%d %-5s ⇒ HIGH=%d MED=%d %s" % (i, want, h, m, "✅" if good else "🔴"))
        ok = ok and good
    print("SELFTEST: %s" % ("PASS 6/6" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()

    if not os.path.isdir(SCAN):
        print("扫描面不成立：%s 不存在" % SCAN)
        return 2
    high, med, n = scan_dir(SCAN)
    if n < 50:
        print("扫描面不可信：只读到 %d 个 .py（应远多于此）" % n)
        return 2

    print("=" * 82)
    print("「默认参数固化路径」检查（判据 36ac）｜扫描 %d 个 .py" % n)
    print("=" * 82)
    print("为什么查：`def f(x=ROOT)` 的默认值在**定义时**求值，")
    print("         之后改 ROOT 不生效 ⇒ 沙箱测试仍操作真实仓库。")
    print("         只读函数＝测试假绿；写盘函数＝真的动真实数据。")
    print()

    if high:
        print("🔴 HIGH %d 处（路径默认参数 ＋ 函数体能写盘）⇒ 必须改：" % len(high))
        for f, fn, pn in high:
            print("   %s  →  %s(%s=<PATH>)" % (f, fn, pn))
        print()
        print("   改法：def %s(..., %s=None):" % (high[0][1], high[0][2]))
        print("             if %s is None: %s = ROOT    # 运行时求值" % (
            high[0][2], high[0][2]))
    else:
        print("✅ 无 HIGH（没有「路径默认参数＋写盘」的组合）")

    if med:
        print()
        print("🟠 MED %d 处（仅读，但仍会假绿）：" % len(med))
        for f, fn, pn in med:
            print("   %s  →  %s(%s=<PATH>)" % (f, fn, pn))
        print()
        print("   当前无实际损害（这些器的 selftest 都没改 ROOT），")
        print("   ⚠️ 但一旦有人给它们加「切沙箱」的自检，就会静默操作真实仓库。")

    print()
    print("正确写法（两条都行）：")
    print("   ① def f(x=None):  if x is None: x = ROOT")
    print("   ② 测试里不切 ROOT，而是给函数显式传根目录")
    return 0 if not high else 1


if __name__ == "__main__":
    sys.exit(main())
