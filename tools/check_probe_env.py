# -*- coding: utf-8 -*-
"""tools/check_probe_env.py —— 探针环境变量「存在即生效」守卫（判据 35jx · 2026-10-30）。

## 为什么有这个器

2026-10-30 我为一个真机探针空转了 **8 轮**，真因只有一行：

```python
env["RENPY_SKIP_SPLASHSCREEN"] = "0"    # 我以为「0 = 别跳过」
```

Ren'Py 的实现是**只判存在性**，不看值（SDK 实证）：

```python
# renpy/common/00start.rpy:258
if renpy.has_label("splashscreen") and (not _restart) \\
        and (not renpy.os.environ.get("RENPY_SKIP_SPLASHSCREEN", None)):
# renpy/common/00start.rpy:300
elif not renpy.os.environ.get("RENPY_SKIP_MAIN_MENU", False):
```

`os.environ.get(...)` 返回 `"0"` —— 非空字符串，真值为真 ⇒ **照样跳过**。
而本项目的所有真机探针都挂在 `label splashscreen` 内部
（`_voice_probe.rpy:202` 是全项目唯一在 boot 期确定执行的入口）
⇒ 探针 label 一次都没进去。症状极具误导性：
`rc=0`、零 traceback、结果文件不生成、日志停在渲染器。

## 判据（两条）

**① 存在即生效的变量，值必须是「真值语义」**
对 `RENPY_SKIP_*` 系列，值必须**不能**是 `"0"`／`"false"`／`"no"`／`""` 这类
「看起来是关闭」的写法——因为它根本不会被当作开关值判断。
⇒ 命中即 FAIL（这是真 bug，不是风格问题）。

**② 同一变量在同一脚本里既赋值又 pop**
若写 `env["X"] = ...` 之后又 `env.pop("X", ...)`，说明作者自己也没想清楚语义
⇒ 报 WARN（可能是有意清理，也可能是自相矛盾）。

## 射程与已知边界（⚠️ 照实写，不夸大）

### 覆盖
- 扫 `tools/`、`tests/` 下的 **`.py`**，排除归档区与探针沙箱目录。

### ⛔ 不覆盖（已实测确认当前无实例，但边界要说清）
- **`.rpy` 文件**：探针也可能把 env 写在 `.rpy` 里。2026-10-30 实测全库 `.rpy` 中
  `RENPY_SKIP_*` **只出现在注释／文档字符串**（`main.rpy:11`、`_corridor_probe.rpy:49`、
  `_search_probe.rpy:33,98` 等），无任何真实赋值 ⇒ 当前无漏网。
  ⚠️ 若将来有人在 `.rpy` 里写 `os.environ["RENPY_SKIP_X"] = "0"`，本器**抓不到**，
  须另加 `.rpy` 支持（`.rpy` 不是合法 Python，得先剥 rpy 语法或用正则近似）。
- **非 `RENPY_` 的「存在即生效」变量**：同理存在风险，本器只认 `RENPY_` 前缀。

## 判据设计（⛔ 别改成 grep 文本）

原始写法必走 **AST**。实测依据：`RENPY_SKIP_SPLASHSCREEN` 这个词在本仓库
**43 处**出现在注释/字符串里（判据说明本身就要反复引用它），
文本匹配会把它们全部误报。对照件第 ⑥ 枪专守这条——若实现退化成 grep，⑥ 立刻变红。

## 射程（⚠️ 必须说清楚，否则会误报）

- 只扫 `tools/`、`tests/` 下的 `.py`，**排除归档区**（`_archive_*`）与探针沙箱目录
  （`_*_rt_*`）——那些是历史产物，改它没意义。
- 只认**真实赋值语句**形态（走 AST，⛔ 不 grep 源码文本）：
  因为 `RENPY_SKIP_SPLASHSCREEN` 这个词在**注释里**大量出现（判据说明本身就要引用它），
  文本匹配会把注释全部误报（本轮实测：43 处 RENPY_ 出现在注释/字符串里）。
- 认两种写法：`env["X"] = v`／`os.environ["X"] = v`（含 `.setdefault`）。

## 用法
    python tools/check_probe_env.py            # 扫描
    python tools/check_probe_env.py --list     # 列出全部赋值点（诊断）
退出码：0＝无问题｜1＝有 FAIL（存在即生效但值写成假）｜2＝有 WARN｜3＝ENV
"""
import argparse
import ast
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_DEF_ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
ROOT = os.environ.get("YYZA_ROOT") or _DEF_ROOT
SCAN_DIRS = ("tools", "tests")

# 归档区 / 沙箱目录：⛔ 不扫（历史产物，改了也没人重跑）
SKIP_PREFIX = ("_archive_bak_", "_archive_products_", "_tips_probe_rt", "__pycache__")

# 「存在即生效」的变量族：值不会被当作开关判断
EXISTENCE_ONLY = ("RENPY_SKIP_",)

# 写成这些值 = 作者以为自己在「关闭」，实际仍生效 ⇒ FAIL
FALSY_VALUES = {"0", "false", "False", "no", "No", "off", "OFF", ""}

# 例外：确实需要「存在即生效」但值为空串的特殊情形（目前无，保留扩展位）
ALLOW = set()


def _skip_name(name):
    return any(name.startswith(p) for p in SKIP_PREFIX)


def _iter_py():
    for d in SCAN_DIRS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for dp, dns, fns in os.walk(base):
            dns[:] = [x for x in dns if not _skip_name(x)]
            for fn in fns:
                if fn.endswith(".py") and not _skip_name(fn):
                    yield os.path.join(dp, fn)


def _subscript_key(node):
    """从 `env["X"]` 取出 X；不是该形态返回 None。"""
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
        v = node.slice.value
        return v if isinstance(v, str) else None
    return None


def scan_file(path):
    """返回 (assigns, pops)。assigns=[(var, value_repr, lineno)]，pops={var: lineno}。"""
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
        tree = ast.parse(src)
    except (OSError, SyntaxError):
        return [], {}

    assigns, pops = [], {}
    for node in ast.walk(tree):
        # ── 赋值：env["X"] = v  /  os.environ["X"] = v ──
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                key = _subscript_key(tgt)
                if not key:
                    continue
                val = node.value
                if isinstance(val, ast.Constant):
                    rep = repr(val.value)
                    raw = val.value if isinstance(val.value, str) else None
                else:
                    rep = ast.dump(val)[:40]
                    raw = None
                assigns.append((key, rep, raw, node.lineno))
        # ── setdefault ──
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "setdefault" and node.args:
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                k = node.args[0]
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    assigns.append((k.value, repr(node.args[1].value),
                                    node.args[1].value if isinstance(node.args[1].value, str) else None,
                                    node.lineno))
        # ── pop：env.pop("X", ...) ──
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "pop" and node.args:
            k = node.args[0]
            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                pops.setdefault(k.value, node.lineno)
    return assigns, pops


def main():
    ap = argparse.ArgumentParser(description="探针环境变量「存在即生效」守卫")
    ap.add_argument("--list", action="store_true", help="列出全部 RENPY_ 赋值点（诊断）")
    args = ap.parse_args()

    if not any(os.path.isdir(os.path.join(ROOT, d)) for d in SCAN_DIRS):
        print("ENV：找不到 tools/ 或 tests/")
        return 3

    fails, warns, listing = [], [], []
    n_files = n_assign = 0

    for p in _iter_py():
        n_files += 1
        assigns, pops = scan_file(p)
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        for var, rep, raw, ln in assigns:
            if not var.startswith("RENPY_"):
                continue
            n_assign += 1
            listing.append("%s:%d  %s = %s" % (rel, ln, var, rep))
            # ① 存在即生效族 + 假值 ⇒ FAIL
            if any(var.startswith(x) for x in EXISTENCE_ONLY):
                if var in ALLOW:
                    continue
                if raw is not None and raw.strip() in FALSY_VALUES:
                    fails.append(
                        "%s:%d  %s = %r ⇒ 该变量**存在即生效**（Ren'Py 只判存在性、"
                        "不看值）⇒ 写入假值等于**照样生效**，与本意相反"
                        % (rel, ln, var, raw))
        # ② 同文件既赋值又 pop
        for var, ln in pops.items():
            if not var.startswith("RENPY_"):
                continue
            hit = [a for a in assigns if a[0] == var]
            if hit:
                warns.append("%s:%d  既赋值 %r（:L%d）又 pop ⇒ 语义自相矛盾，须择一"
                             % (rel, ln, hit[0][1], hit[0][3]))

    print("=" * 76)
    print("探针环境变量守卫（判据 35jx：RENPY_SKIP_* 存在即生效，不看值）")
    print("=" * 76)
    print("射程：%s ｜ 扫 %d 个 .py ｜ RENPY_ 赋值 %d 处"
          % ("/".join(SCAN_DIRS), n_files, n_assign))

    if args.list:
        print("\n全部赋值点：")
        for s in listing:
            print("   " + s)

    if fails:
        print("\n❌ FAIL（%d）—— 写成假值但仍会生效：" % len(fails))
        for s in fails:
            print("   · " + s)
    if warns:
        print("\n⚠️ WARN（%d）—— 赋值与 pop 并存：" % len(warns))
        for s in warns:
            print("   · " + s)

    if fails:
        print("\n判据：`RENPY_SKIP_*` 的值**不会**被当作开关判断 ⇒ 想「不跳过」就 ⛔ 别设这个变量，"
              "用 `env.pop(\"X\", None)` 或不赋值。")
        return 1
    if warns:
        print("\n⚠️ 有 WARN，须人工确认")
        return 2
    print("\n✅ 无问题：无「假值仍生效」写法，无赋值/pop 冲突")
    return 0


if __name__ == "__main__":
    sys.exit(main())
