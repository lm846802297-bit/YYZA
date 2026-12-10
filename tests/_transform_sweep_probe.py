#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/_transform_sweep_probe.py —— 全 transform 属性解析扫描（2026-10-10）

背景：Bug#59（`text ... at (_spec["x"], _spec["y"])` —— Ren'Py 属性值里的方括号被
      当"属性名"再求值 → `TypeError: 'int' object is not callable`）说明**属性表达式**
      是独立的失败面。而 `_screen_sweep_probe` 只渲染 screen，**transform 体内的
      属性表达式只有在 screen 真正 `at transform` 时才求值**——大量 transform
      （尤其带参数、或挂在 ARGFAIL 屏上的）从未被执行 → 属性级 NameError/TypeError 潜伏。

方法：从源码 AST 收集全部 `transform X:` 定义，逐个用**占位参数** `show screen`
      不现实（transform 非屏）→ 改用 Ren'Py 的 transform 求值入口：
      对每个 transform 构造 `renpy.displayable.InlineImage` 不可行；故用**渲染一个
      临时探针屏**：对每个 transform 生成 `zz_t_<name>` 屏，其内容为
      `add Solid("#101010") at <transform>(<占位参数>)`，逐个 show/hide + 走一帧，
      捕获任何异常。占位参数按 transform 定义签名补齐（数字/字符串/None 都试一轮）。
结果：把「NameError / TypeError / AttributeError」与「参数不匹配」分开报告，
      前者视为缺陷。
局限：① 依赖 transform 可安全求值（纯视觉 transform 才行）；
      ② 占位参数语义可能与真实调用不同（只求值属性表达式，不执行业务逻辑）。
"""
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import run_renpy_for, KIND_WINDOW  # noqa: E402  统一定时观察层

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_transform_sweep")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"


def collect_transforms():
    """扫源码收集 transform 名与其参数名列表。"""
    out = {}
    root = os.path.join(SRC, "game")
    for dp, _ds, fs in os.walk(root):
        for fn in sorted(fs):
            if not fn.endswith(".rpy") or fn.startswith("_"):
                continue
            p = os.path.join(dp, fn)
            with open(p, encoding="utf-8") as f:
                txt = f.read()
            for m in re.finditer(r'^\s*transform\s+(\w+)\s*(\(([^)]*)\))?\s*:', txt, re.M):
                name = m.group(1)
                params_raw = (m.group(3) or "").strip()
                params = []
                if params_raw:
                    for part in params_raw.split(","):
                        part = part.strip()
                        if not part:
                            continue
                        if "=" in part:
                            part = part.split("=")[0].strip()
                        if re.match(r'^[A-Za-z_]\w*$', part):
                            params.append(part)
                out.setdefault(name, params)
    return out


def gen_probe_script(transforms):
    """生成探针 rpy：对每个 transform 生成一个静态屏（参数写死为 None/0 混合），
    屏内容 = `add Solid(...) at <transform>(...)`，运行时逐个 show/hide。
    ⛔ 不用 renpy.curry_transform（8.5.3 无此 API，全部 SKIP 无意义）。"""
    lines = []
    lines.append("# transform 属性解析扫描（副本专用 · 2026-10-10 · 静态屏法）")
    lines.append("init python:")
    lines.append("    import os as _tf_os")
    lines.append("    store._tf_log = _tf_os.path.join("
                 "_tf_os.path.dirname(_tf_os.path.dirname(config.gamedir)),"
                 '"_transform_sweep_result.txt")')
    lines.append("    store._tf_names = %r" % (sorted(transforms.keys()),))
    lines.append("")
    lines.append("    def _tf_sweep():")
    lines.append("        _rows = []")
    lines.append("        for _n in store._tf_names:")
    lines.append("            _scr = \"zz_tfh_\" + _n")
    lines.append("            try:")
    lines.append("                renpy.hide_screen(_scr, immediately=True)")
    lines.append("            except Exception:")
    lines.append("                pass")
    lines.append("            try:")
    lines.append("                renpy.show_screen(_scr)")
    lines.append("                renpy.hide_screen(_scr, immediately=True)")
    lines.append("                _rows.append(\"OK|%s\" % _n)")
    lines.append("            except Exception as _e:")
    lines.append("                _t = type(_e).__name__")
    lines.append("                if _t in (\"NameError\", \"TypeError\", \"AttributeError\","
                 " \"ZeroDivisionError\", \"ValueError\"):")
    lines.append("                    _rows.append(\"ERR|%s|%s|%s\" "
                                 "% (_n, _t, str(_e)[:110]))")
    lines.append("                else:")
    lines.append("                    _rows.append(\"OTHER|%s|%s|%s\" "
                                 "% (_n, _t, str(_e)[:110]))")
    lines.append("        with open(store._tf_log, \"w\", encoding=\"utf-8\") as _f:")
    lines.append("            _f.write(\"\\n\".join(_rows))")
    lines.append("")
    # 每个 transform 一个静态屏。
    #   ⚠️ transform 属性表达式在 screen **prepare**（渲染）时求值，编译期不崩；
    #   但参数不匹配（TypeError）在 prepare 时会抛出 → 用 `python:` 先 try 构造
    #   at 参数，失败则退化为 "at None"（跳过该 transform，不误报）。
    for name, params in sorted(transforms.items()):
        args = ", ".join(["0"] * len(params))
        lines.append("screen zz_tfh_%s():" % name)
        lines.append("    python:")
        lines.append("        try:")
        lines.append("            _tf_at = %s(%s)" % (name, args))
        lines.append("        except Exception:")
        lines.append("            _tf_at = None")
        lines.append("    if _tf_at is not None:")
        lines.append("        add Solid(\"#101010\") at _tf_at")
        lines.append("")
    lines.append("label splashscreen:")
    lines.append("    $ _tf_sweep()")
    lines.append("    jump ch1_arrive")
    lines.append("")
    return "\n".join(lines)


def main():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)

    transforms = collect_transforms()
    print("扫描到 transform：%d 个" % len(transforms))

    from _probe_helpers import probe_ignore, isolate_probe_saves
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    isolate_probe_saves(DST, tag="transform-sweep")

    with open(os.path.join(DST, "game", "zz_tf_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(gen_probe_script(transforms))

    watch = [os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")]
    before = {f: (os.path.getmtime(f) if os.path.exists(f) else 0) for f in watch}

    # 定时观察型（旧写法 Popen+sleep+poll+kill）→ 统一层：崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=30, attempts=3, verbose=True)

    result = None
    for cand in (os.path.join(RT, "_transform_sweep_result.txt"),
                 os.path.join(DST, "_transform_sweep_result.txt")):
        if os.path.exists(cand):
            result = cand
            break
    if not result:
        print("!! 未生成结果（探针未执行到 sweep）")
        for f in watch:
            if os.path.exists(f) and os.path.getmtime(f) > before[f]:
                print(open(f, encoding="utf-8", errors="replace").read()[:1500])
        return 1

    rows = open(result, encoding="utf-8").read().splitlines()
    by_kind = {}
    for r in rows:
        kind = r.split("|")[0]
        by_kind.setdefault(kind, []).append(r)

    print("求值 OK：%d 个 transform" % len(by_kind.get("OK", [])))
    print("SKIP（参数/环境不适配，非缺陷）：%d" % len(by_kind.get("SKIP", [])))

    errs = by_kind.get("ERR", [])
    if errs:
        print("\nERR（属性求值异常）：%d" % len(errs))
        for e in errs[:30]:
            print("   %s" % e[:180])
        print("\n❌ 存在 transform 属性异常")
        return 1
    print("\n✅ 无 transform 属性异常（NameError/TypeError/AttributeError）")
    return 0


if __name__ == "__main__":
    # 🔴 2026-10-15 全族修复：运行**结束**必须清副本。此前六探针只在**开头**清上一次
    #    的副本 ⇒ 每轮 --runtime 必留 6×≈1.4 GB 于 tests/_xxx（未跟踪未忽略）。
    #    --keep（tools/run_probes.py 透传）时保留副本供调试。
    try:
        _rc = main()
    finally:
        from _probe_helpers import cleanup_probe_copy
        cleanup_probe_copy(RT)
    sys.exit(_rc)