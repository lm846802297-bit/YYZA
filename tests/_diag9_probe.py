#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性诊断探针（2026-10-08）——查 ending_variant_name / _p 未定义的**真实可达性**。

复用 tests/_screen_sweep_probe.py 的同一套跑法（copytree 副本 + splashscreen 注入 + 落盘）。
⛔ 本脚本只读 persistent、只写 _diag9.txt；不改 game/、不改任何存档。
"""
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import run_renpy_for, KIND_WINDOW  # noqa: E402  统一定时观察层

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(HERE, "_diag9")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

PROBE = r'''# 一次性诊断（副本专用）
init python:
    def _diag9():
        import io as _io
        import os as _os
        _out = []
        _out.append("=== persistent 实况 ===")
        _out.append("ending_variant_seen = %r" % (getattr(persistent, "ending_variant_seen", "<absent>"),))
        _out.append("week_ever_reached = %r" % (getattr(persistent, "week_ever_reached", "<absent>"),))
        _out.append("achieved_endings = %r" % (getattr(persistent, "achieved_endings", "<absent>"),))
        _out.append("ending_weeks = %r" % (getattr(persistent, "ending_weeks", "<absent>"),))
        _out.append("")
        _out.append("=== 名字是否可见 ===")
        for _nm in ("ending_variant_name", "_p", "ending_variant_seen_list", "l5_collection_index"):
            _out.append("  %-26s in store: %s" % (_nm, hasattr(store, _nm)))
        _out.append("")
        _out.append("=== :331 表达式拆解 ===")
        _vs = getattr(persistent, "ending_variant_seen", None)
        _out.append("  type=%r repr=%r" % (type(_vs), _vs))
        _out.append("  keys=%r" % (list(_vs.keys()) if hasattr(_vs, "keys") else "<nokeys>",))
        for _L in (0, 5, 2, 1, 7):
            try:
                _g = (_vs or {}).get(int(_L), {}) or {}
                _out.append("  L=%d -> len=%d  items=%r" % (_L, len(_g), list(_g.items())[:6]))
            except Exception as _e:
                _out.append("  L=%d -> RAISE %s: %s" % (_L, type(_e).__name__, _e))
        _out.append("")
        _out.append("=== 逐函数实调 ===")
        _tests = [
            ("ending_variant_seen_list(0)", lambda: ending_variant_seen_list(0)),
            ("ending_variant_seen_list(5)", lambda: ending_variant_seen_list(5)),
            ("ending_variant_seen_list(7)", lambda: ending_variant_seen_list(7)),
            ("l5_collection_index()", lambda: l5_collection_index()),
            ("_p('x')", lambda: _p("x")),
            ("ending_variant_name('trust')", lambda: ending_variant_name("trust")),
            ("ending_variant_label(5)", lambda: ending_variant_label(5)),
        ]
        import traceback as _tb
        for _n, _f in _tests:
            try:
                _out.append("  %-30s -> OK  %r" % (_n, _f()))
            except Exception as _e:
                _out.append("  %-30s -> %s: %s" % (_n, type(_e).__name__, _e))
                _out.append("      TB: %s" % " | ".join(
                    _l.strip() for _l in _tb.format_exc().splitlines()[-5:]))
        _out.append("")
        _out.append("=== 就地复刻同一表达式 ===")

        def _impl(layer):
            _seen2 = (getattr(persistent, "ending_variant_seen", None) or {}).get(int(layer), {}) or {}
            return [(k, int(w)) for k, w in _seen2.items()]

        for _L in (0, 5, 2):
            try:
                _out.append("  _impl(%d) -> OK %r" % (_L, _impl(_L)))
            except Exception as _e:
                _out.append("  _impl(%d) -> %s: %s" % (_L, type(_e).__name__, _e))

        _out.append("")
        _out.append("=== 异常回溯里的 code 对象真身 ===")
        try:
            ending_variant_seen_list(0)
        except Exception:
            import sys as _sys
            _tb = _sys.exc_info()[2]
            while _tb is not None:
                _c2 = _tb.tb_frame.f_code
                _out.append("  frame %-28s %s:%d  consts=%r" % (
                    _c2.co_name, _c2.co_filename, _c2.co_firstlineno,
                    tuple(_c2.co_consts)[:6]))
                if _c2.co_name == "ending_variant_seen_list":
                    _out.append("      co_names=%r" % (_c2.co_names,))
                    _out.append("      co_varnames=%r" % (_c2.co_varnames,))
                    _out.append("      co_freevars=%r co_cellvars=%r" % (
                        _c2.co_freevars, _c2.co_cellvars))
                _tb = _tb.tb_next

        _out.append("")
        _out.append("=== 函数本体 ===")
        _out.append("  repr=%r" % (_fn,))
        _out.append("  module=%s  qualname=%s" % (
            getattr(_fn, "__module__", None), getattr(_fn, "__qualname__", None)))
        _out.append("  defaults=%r  code.names=%r" % (
            getattr(_fn, "__defaults__", None),
            getattr(getattr(_fn, "__code__", None), "co_names", None)))
        _c = getattr(_fn, "__code__", None)
        _out.append("  co_filename=%r  co_firstlineno=%r" % (
            getattr(_c, "co_filename", None), getattr(_c, "co_firstlineno", None)))
        _out.append("  co_consts=%r" % (getattr(_c, "co_consts", None),))
        _out.append("  globals is store: %r  __name__=%r" % (
            getattr(_fn, "__globals__", None) is getattr(store, "__dict__", None),
            getattr(_fn, "__globals__", {}).get("__name__")))
        _p2 = _os.path.join(config.basedir, "_diag9.txt")
        _io.open(_p2, "w", encoding="utf-8").write("\n".join(_out))

label splashscreen:
    $ _diag9()
    return
'''


def main():
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    os.makedirs(RT, exist_ok=True)

    from _probe_helpers import probe_ignore, isolate_probe_saves
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    isolate_probe_saves(DST, tag="diag9")

    with open(os.path.join(DST, "game", "zz_diag9.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)

    # 定时观察型（旧写法 Popen+sleep+poll+kill）→ 统一层：崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=20, attempts=3, verbose=True)

    for cand in (os.path.join(RT, "_diag9.txt"), os.path.join(DST, "_diag9.txt")):
        if os.path.exists(cand):
            print(open(cand, encoding="utf-8", errors="replace").read())
            return 0

    print("!! 未生成 _diag9.txt")
    for f in (os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")):
        if os.path.exists(f):
            print("---- %s ----" % os.path.basename(f))
            print(open(f, encoding="utf-8", errors="replace").read()[:2000])
    return 1


if __name__ == "__main__":
    sys.exit(main())