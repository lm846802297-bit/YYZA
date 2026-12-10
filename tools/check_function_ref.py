# -*- coding: utf-8 -*-
"""check_function_ref.py —— `Function(NAME, ...)` 的回调名是否存在。

为什么是真崩溃：`Function(x)` 是 screen action，`x` 在该 action 求值时被求值；
x 不存在 ⇒ `NameError: name 'x' is not defined`，点击按钮即报错/该屏失效。
lint 对 `Function(...)` 的裸名**不做**存在性检查（它只当成表达式）。

口径：
  F1  收集 `Function(NAME` / `Function(NAME,` 的第一个参数（裸标识符，不带点）
  D1  已定义名复用 check_cond_undefined 的口径
  ⇒ NAME 不在 defined ⇒ 候选（真 NameError）

⛔ 跳过：`Function(renpy.xxx, ...)` / `Function(变量, ...)` 里的属性访问、
         `Function(expression...)`、`Function(("a" if b else "c"))` 等表达式。
      只认「单裸标识符」形态。

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_cond_undefined as base

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

# Function(NAME  或  Function(NAME,  —— 只认紧跟逗号/右括号的裸名
RE_FUNC = re.compile(r"\bFunction\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*[,)]")


def main():
    files = {}
    for dp, dn, fns in os.walk(ROOT):
        for fn in fns:
            if fn.endswith(".rpy"):
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, ROOT).replace("\\", "/")
                try:
                    with io.open(p, encoding="utf-8", errors="replace") as f:
                        files[rel] = f.read().splitlines()
                except Exception:
                    pass

    defined = base.collect_defined(files)

    cands = []
    n_ref = 0
    for rel, lines in files.items():
        for idx, raw in enumerate(lines, 1):
            if raw.lstrip().startswith("#"):
                continue
            code = raw.split("#")[0]
            for m in RE_FUNC.finditer(code):
                name = m.group(1)
                n_ref += 1
                if name not in defined:
                    cands.append((rel, idx, name, raw.strip()[:110]))

    print("扫描 .rpy: %d 个文件（已定义名 %d）" % (len(files), len(defined)))
    print("Function(裸名) 引用: %d 处" % n_ref)
    if not cands:
        print("\n=== 候选: 0（Function 回调名均已定义） ===")
        return 0
    print("\n=== 候选 %d 处 ===" % len(cands))
    for rel, idx, name, src in cands:
        print("  %s:%d  Function(%s)  ← 未定义" % (rel, idx, name))
        print("        %s" % src)
    return 1


if __name__ == "__main__":
    sys.exit(main())
