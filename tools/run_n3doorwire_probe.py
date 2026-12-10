# -*- coding: utf-8 -*-
"""
run_n3_door_wire_probe.py —— N3 暗门 CG 接线真机探针（复用官方 probe_scaffold）
目标：证明 image 别名 cg_n3_portrait_door_ajar 在运行时注册表里存在、资源 loadable、可渲染。
依据 MEMORY：别名类改动静态 lint 只证源码写了注册语句，不能证运行时 image 表真有该别名。
跑完由 ProbeSandbox.clean() 连副本一起删（⛔ 不在真实项目留 .rpy/.rpyc）。
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from probe_scaffold import ProbeSandbox  # noqa: E402

NAME = "n3doorwire"
ALIAS = "cg_n3_portrait_door_ajar"
REL_JPG = "images/cg/cg_n3_portrait_door_ajar.jpg"   # 相对 game/ 的 POSIX 路径

# 探针 .rpy：读 image 注册表断言别名 + loadable + 渲染尺寸
PROBE = '''# -*- coding: utf-8 -*-
# _{name}_probe.rpy —— 由 run_{name}_probe.py 生成 · N3 暗门 CG 接线真机探针
init python:
    import os
    import time
    _p_result = r"__RESULT__"
    _p_flag   = r"__FLAG__"
    _p_alias  = "__ALIAS__"
    _p_jpg    = "__JPG__"

    def _w(msg):
        try:
            with open(_p_result, "a", encoding="utf-8") as f:
                f.write(msg + "\\n")
                f.flush()
        except Exception:
            pass

    def _go():
        ok = True
        _w("# PROBE_{name} 真机结果 %s" % time.strftime("%H:%M:%S"))
        _w("basedir = %s" % renpy.config.basedir)
        # ① 别名是否在运行时注册表
        try:
            keys = list(renpy.display.image.images.keys())
            names = set(str(k[0]) for k in keys if isinstance(k, tuple))
            has = _p_alias in names
            _w("registry_total = %d" % len(keys))
            _w("has_image %s = %s" % (_p_alias, has))
            if not has:
                ok = False
        except Exception as e:
            ok = False
            _w("registry EXC %r" % (e,))
        # ② jpg 文件是否 loadable
        try:
            r = renpy.loadable(_p_jpg)
            _w("loadable %s = %s" % (_p_jpg, r))
            if r is not True:
                ok = False
        except Exception as e:
            ok = False
            _w("loadable EXC %r" % (e,))
        # ③ 别名能否显示并渲染出非空尺寸
        try:
            d = renpy.displayable(_p_alias)
            rend = renpy.render(d, 1920, 1080, 0.0, 0.0)
            sz = rend.get_size()
            _w("render %s = %s" % (_p_alias, sz))
            if not (sz and sz[0] > 0 and sz[1] > 0):
                ok = False
        except Exception as e:
            ok = False
            _w("render EXC %r" % (e,))
        _w("=== VERDICT: %s ===" % ("PASS" if ok else "FAIL"))
        try:
            renpy.quit()
            renpy.quit()
        except Exception:
            pass

label _{name}_probe_entry:
    $ _go()
    return
'''.format(name=NAME, ALIAS=ALIAS, JPG=REL_JPG)

ENV_VAR = "YYZA_%s_PROBE" % NAME.upper()


def main():
    sb = ProbeSandbox(NAME)
    sb.reset()
    sb.link_copy()
    sb.fp_before = sb.fingerprint()
    sb.inject_probe(PROBE.replace("__RESULT__", sb.result)
                         .replace("__FLAG__", sb.flag)
                         .replace("__ALIAS__", ALIAS)
                         .replace("__JPG__", REL_JPG))
    sb.inject_gate(ProbeSandbox.make_gate(NAME, ENV_VAR, sb.flag))
    sb.lint()
    if not sb.lint_ok:
        print(sb.report())
        sb.save_report(sb.report())
        return 1
    sb.run(env={ENV_VAR: "1"})
    sb.fp_after = sb.fingerprint()
    sb.fp_diff = sorted(set(sb.fp_before[0]) ^ set(sb.fp_after[0]))
    sb.clean()
    rep = sb.report()
    print(rep)
    sb.save_report(rep)
    print("\nVERDICT:", "PASS" if sb.verdict() else "FAIL")
    return 0 if sb.verdict() else 1


if __name__ == "__main__":
    sys.exit(main())
