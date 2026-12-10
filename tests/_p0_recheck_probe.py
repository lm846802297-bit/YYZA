#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P0 复核探针（2026-10-08 二次）——在**当前**工作区状态下验证 ending_variant_name 是否真的未定义。

只读 persistent；落盘 _p0recheck.txt；⛔ 不改 game/、不改存档。
含 md5 守卫：证明 copytree 抓到的副本与源一致（防并行编辑中间态造成的假红，见 MEMORY 17d）。
"""
import hashlib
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
RT = os.path.join(HERE, "_p0_recheck")
DST = os.path.join(RT, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
TGT = os.path.join("game", "systems", "ending_profile.rpy")


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()[:8]


PROBE = r'''# 一次性复核探针（副本专用）
init python:
    def _p0recheck():
        import io as _io
        import os as _os
        import traceback as _tb
        _out = []
        _out.append("=== A. 名字可见性 ===")
        for _nm in ("ending_variant_name", "_p", "ending_variant_seen_list", "l5_collection_index"):
            _out.append("  %-26s in store: %s" % (_nm, hasattr(store, _nm)))
        _out.append("")
        _out.append("=== B. 逐函数实调 ===")
        _tests = [
            ("ending_variant_seen_list(0)", lambda: ending_variant_seen_list(0)),
            ("ending_variant_seen_list(5)", lambda: ending_variant_seen_list(5)),
            ("ending_variant_seen_list(7)", lambda: ending_variant_seen_list(7)),
            ("l5_collection_index()", lambda: l5_collection_index()),
            ("ending_variant_name('trust')", lambda: ending_variant_name("trust")),
            ("ending_variant_label(5)", lambda: ending_variant_label(5)),
        ]
        for _n, _f in _tests:
            try:
                _out.append("  %-30s -> OK  %r" % (_n, _f()))
            except Exception as _e:
                _out.append("  %-30s -> %s: %s" % (_n, type(_e).__name__, _e))
                _out.append("      TB: %s" % " | ".join(_l.strip() for _l in _tb.format_exc().splitlines()[-4:]))
        _out.append("")
        _out.append("=== C. 函数本体真身 ===")
        _fn = getattr(store, "ending_variant_name", None)
        _out.append("  repr=%r" % (_fn,))
        _out.append("  qualname=%r" % (getattr(_fn, "__qualname__", None),))
        _c = getattr(_fn, "__code__", None)
        _out.append("  co_filename=%r co_firstlineno=%r" % (
            getattr(_c, "co_filename", None), getattr(_c, "co_firstlineno", None)))
        _out.append("  __globals__ is store.__dict__: %r" % (
            getattr(_fn, "__globals__", None) is getattr(store, "__dict__", None),))
        _out.append("")
        _out.append("=== D. persistent 实况 ===")
        _out.append("  ending_variant_seen = %r" % (getattr(persistent, "ending_variant_seen", "<absent>"),))
        _p2 = _os.path.join(config.basedir, "_p0recheck.txt")
        _io.open(_p2, "w", encoding="utf-8").write("\n".join(_out))

label splashscreen:
    $ _p0recheck()
    return
'''


def main():
    if os.path.exists(RT):
        os.replace(RT, RT + "_stale_" + time.strftime("%H%M%S"))

    from _probe_helpers import probe_ignore, isolate_probe_saves

    src_before = md5(os.path.join(SRC, TGT))
    shutil.copytree(SRC, DST, ignore=probe_ignore)
    isolate_probe_saves(DST, tag="p0-recheck")
    dst_after = md5(os.path.join(DST, TGT))
    print("md5 guard: SRC(before)=%s  DST(copy)=%s  %s" % (
        src_before, dst_after, "MATCH" if src_before == dst_after else "!!! MISMATCH -> 副本是中间态，结论不可用"))

    with open(os.path.join(DST, "game", "zz_p0recheck.rpy"), "w", encoding="utf-8") as f:
        f.write(PROBE)

    # 定时观察型（旧写法 Popen+sleep+poll+kill）→ 统一层：崩溃自动重试，跑满窗口＝稳
    _rr = run_renpy_for(DST, seconds=22, attempts=3, verbose=True)

    src_after = md5(os.path.join(SRC, TGT))
    print("md5 guard: SRC(after run)=%s  %s" % (
        src_after, "稳定" if src_before == src_after else "!!! 运行期间源被并行改动"))

    for cand in (os.path.join(RT, "_p0recheck.txt"), os.path.join(DST, "_p0recheck.txt")):
        if os.path.exists(cand):
            print("---- _p0recheck.txt ----")
            print(open(cand, encoding="utf-8", errors="replace").read())
            return 0

    print("!! 未生成 _p0recheck.txt")
    for f in (os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt"),
              os.path.join(PROJ, "YYZA", "log.txt")):
        if os.path.exists(f):
            print("---- %s (tail) ----" % f)
            print(open(f, encoding="utf-8", errors="replace").read()[-1500:])
    return 1


if __name__ == "__main__":
    sys.exit(main())