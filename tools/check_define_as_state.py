# -*- coding: utf-8 -*-
"""check_define_as_state.py —— 找出「用 define 声明、但运行期被赋值」的 store 变量。

为什么这是真 bug（Ren'Py 语义）：
  - `define X = v` 声明的是**常量**，不进入存档；
  - 若剧本里再 `$ X = v2`，运行期值变了，但**存档不保存它**；
  - 读档/回滚后 X 回到 define 的初始值 ⇒ 状态静默丢失、分支条件错判。
正确的写法是 `default X = v`（进存档）。

扫描口径：
  D1  define 声明的裸 store 变量（排除 a.b 点号、排除 callable/class/screen/transform/image 等语句）
  D2  同一名字在剧本层被赋值（`$ X =` / `$ X +=` / `python:` 块内 `X =` / `X +=`）
  ⇒ 同时命中 D1 与 D2 即候选（报文件:行）
"""
import io, os, re, sys, json

# 编码护栏（2026-11-08 登记进 checkers.json 时补）：输出含「⇒」「⚠️」等非 GBK 字符，
# GBK 管道下 print 会自崩；同族早期扫描器同款写法（相关脚本已归档至 tools/_archive_scripts_20261118/checks/）。
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

# define 语句：define NAME = ...（NAME 允许裸名，不含 '.'）
RE_DEFINE = re.compile(r"^\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\s*=")
# default 语句
RE_DEFAULT = re.compile(r"^\s*default\s+([A-Za-z_][A-Za-z0-9_]*)\s*=")
# 赋值：$ X = / $ X += / $ X -= ...（行首 $ 或 python 块内的缩进赋值）
RE_DOLLAR_ASSIGN = re.compile(r"^\s*\$\s*([A-Za-z_][A-Za-z0-9_]*)\s*(=|\+=|-=|\*=|\|=)(?!=)")
RE_PY_ASSIGN = re.compile(r"^\s+([A-Za-z_][A-Za-z0-9_]*)\s*(=|\+=|-=|\*=|/=)(?!=)")

# define 后面如果是这些关键字，说明不是变量声明
NON_VAR = ("Character", "DynamicCharacter", "Screen", "Transform", "Animation",
           "Movie", "Text", "Image", "Composite", "LiveComposite", "Solid",
           "Frame", "Null", "Fixed", "VBox", "HBox", "Grid", "Side", "Window",
           "ConditionSwitch", "ShowingSwitch", "At", "Curry", "Function",
           "Layer", "AlphaMask", "Crop", "im", "imatrix", "Matrix", "Rotozoom",
           "AlphaBlend", "Flatten", "Zoom", "pan", "audio", "gui", "config",
           "build", "renpy", "persistent", "store")


def strip_comment(line):
    # 粗略去注释（不处理字符串内的 #，本扫描只做候选筛查，允许少量误报）
    i = line.find("#")
    return line if i < 0 else line[:i]


def main():
    defines = {}   # name -> [(file, line, 原文)]
    defaults = set()
    assigns = {}   # name -> [(file, line, 原文)]

    py_files = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        for fn in filenames:
            if fn.endswith(".rpy"):
                py_files.append(os.path.join(dirpath, fn))
    py_files.sort()

    for path in py_files:
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        try:
            with io.open(path, encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except Exception as e:
            print("READ FAIL %s: %r" % (rel, e))
            continue

        in_python = False
        py_indent = 0
        for idx, raw in enumerate(lines, 1):
            line = raw
            code = strip_comment(line)

            m = RE_DEFINE.match(code)
            if m:
                name = m.group(1)
                rest = code[m.end():].strip()
                head = rest.split("(")[0].strip() if "(" in rest else rest
                ok = True
                if head and head[0].isupper() and "(" in rest:
                    # 形如 define x = Character(...) / Screen(...)
                    for kw in NON_VAR:
                        if rest.lstrip().startswith(kw + "("):
                            ok = False
                            break
                if ok and name not in ("config", "gui", "build"):
                    defines.setdefault(name, []).append((rel, idx, line.strip()))

            m = RE_DEFAULT.match(code)
            if m:
                defaults.add(m.group(1))

            # python: 块跟踪
            st = code.strip()
            if st.startswith("python:") or st == "python":
                in_python = True
                py_indent = None
                continue
            if in_python:
                if not st:
                    continue
                indent = len(line) - len(line.lstrip())
                if py_indent is None:
                    py_indent = indent
                if indent <= py_indent and not st.startswith("$"):
                    in_python = False

            m = RE_DOLLAR_ASSIGN.match(code)
            if m:
                assigns.setdefault(m.group(1), []).append((rel, idx, line.strip()))
                continue
            if in_python:
                m = RE_PY_ASSIGN.match(code)
                if m:
                    assigns.setdefault(m.group(1), []).append((rel, idx, line.strip()))

    print("扫描 .rpy 文件: %d" % len(py_files))
    print("define 裸变量: %d 个" % len(defines))
    print("default 变量: %d 个" % len(defaults))
    print("被赋值的名字: %d 个" % len(assigns))
    print()

    both = []
    for name, ds in defines.items():
        if name in assigns:
            both.append((name, ds, assigns[name]))

    if not both:
        print("=== 违规: 0（无「define 又被赋值」的变量） ===")
        return 0

    print("=== 候选 %d 个：define 声明 + 运行期赋值（存档不保存 ⇒ 读档回滚）===" % len(both))
    for name, ds, asg in sorted(both, key=lambda x: x[0]):
        also_default = name in defaults
        print("\n[%s]%s" % (name, "  ⚠️ 同时有 default（同名重复声明）" if also_default else ""))
        for f, l, s in ds:
            print("   define  %s:%d  %s" % (f, l, s))
        for f, l, s in asg[:4]:
            print("   assign  %s:%d  %s" % (f, l, s))
        if len(asg) > 4:
            print("   ... 共 %d 处赋值" % len(asg))
    return len(both)


if __name__ == "__main__":
    sys.exit(min(main(), 250))
