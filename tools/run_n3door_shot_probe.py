# -*- coding: utf-8 -*-
"""run_n3door_shot_probe.py —— N3 暗门 CG 真机取帧（挂 splashscreen · timer 模式）

为什么不用 pause：
    项目实测 splashscreen 阶段调 renpy.pause() 会永不返回；既有可用探针
    （_bird_probe_shot.rpy 等）统一走 `call screen` ＋ `timer action Function(shot)`。
    本脚本照同一套写法。

目的（主人核心验收「画框真的转开」得眼睛看）：
    在真机 1920×1080 全屏下依次拍三帧：
      A  cg_yugao_grandfather_portrait   （近景·摁画框的上一镜）
      B  cg_n3_portrait_door_ajar        （画框半开·墙缝这一镜）
      C  black                           （黑场·墙缝台词那一拍）
⛔ 只验证这一镜在游戏里长什么样，不改任何剧本/资产（副本跑完即清）。
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from probe_scaffold import ProbeSandbox  # noqa: E402

NAME = "n3doorshot"
ENV_VAR = "YYZA_N3DOORSHOT_PROBE"
VOICE_PROBE = "game/_voice_probe.rpy"   # 项目规定：探针唯一挂载点 = label splashscreen

PROBE = '''# -*- coding: utf-8 -*-
# _n3doorshot_probe.rpy —— 由 run_n3door_shot_probe.py 生成 · N3 暗门取帧
init python:
    import os
    import time

    _p_result = r"__RESULT__"
    _p_a = r"__SHOT_A__"
    _p_b = r"__SHOT_B__"
    _p_c = r"__SHOT_C__"

    def _n3ds_log(msg):
        try:
            with open(_p_result, "a", encoding="utf-8") as f:
                f.write(msg + chr(10))
                f.flush()
        except Exception:
            pass

    def _n3ds_shot(path, tag):
        try:
            renpy.screenshot(path)
            _n3ds_log("shot %s exists=%s size=%s" % (
                tag, os.path.exists(path),
                os.path.getsize(path) if os.path.exists(path) else 0))
        except Exception as e:
            _n3ds_log("shot %s EXC %r" % (tag, e))


screen _n3ds_shot_a():
    add "cg_yugao_grandfather_portrait"
    timer 0.7 action [Function(_n3ds_shot, _p_a, "A"), Return()]


screen _n3ds_shot_b():
    add "cg_n3_portrait_door_ajar"
    timer 0.7 action [Function(_n3ds_shot, _p_b, "B"), Return()]


screen _n3ds_shot_c():
    add "black"
    timer 0.5 action [Function(_n3ds_shot, _p_c, "C"), Return()]


label _n3doorshot_probe_entry:
    $ _n3ds_log("### PROBE n3doorshot %s" % time.strftime("%H:%M:%S"))
    $ _n3ds_log("basedir = %s" % renpy.config.basedir)
    $ _n3ds_log("start A: cg_yugao_grandfather_portrait")
    call screen _n3ds_shot_a
    $ _n3ds_log("start B: cg_n3_portrait_door_ajar")
    call screen _n3ds_shot_b
    $ _n3ds_log("start C: black")
    call screen _n3ds_shot_c
    $ _n3ds_log("=== DONE ===")
    $ renpy.quit()
    return
'''

GATE = ('    # N3 暗门取帧探针（挂载点遵循 main.rpy 注释：探针只进 splashscreen）\n'
        '    if os.environ.get("%s") == "1":\n'
        '        jump _%s_probe_entry\n') % (ENV_VAR, NAME)


def inject_splash_gate(sb):
    """把门控插到 _voice_probe.rpy 的 `label splashscreen:` 之后第一行。"""
    p = os.path.join(sb.copy, VOICE_PROBE)
    raw = io.open(p, "rb").read()
    eol = "\r\n" if raw.count(b"\r\n") >= raw.count(b"\n") - raw.count(b"\r\n") else "\n"
    text = raw.decode("utf-8")
    marker = "jump _%s_probe_entry" % NAME
    if marker in text:
        sb.log("splashscreen 门控已存在，跳过")
        return p
    anchor = "label splashscreen:" + eol
    if anchor not in text:
        raise RuntimeError("_voice_probe.rpy 找不到 label splashscreen:")
    text = text.replace(anchor, anchor + GATE.replace("\n", eol), 1)
    with io.open(p, "wb") as f:
        f.write(text.encode("utf-8"))
    _wback = io.open(p, "rb").read()   # 写后自检：读回必须与预期一致（check_write_guard 判据）
    if _wback != text.encode("utf-8"):
        raise SystemExit("写后自检失败：%s 内容与预期不一致" % p)
    pc = os.path.splitext(p)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("已在 _voice_probe.rpy 的 splashscreen 注入门控")
    return p


def main():
    sb = ProbeSandbox(NAME)
    sb.reset()
    sb.link_copy()
    sb.fp_before = sb.fingerprint()

    stem = os.path.splitext(sb.result)[0]
    shot_a = stem + "_A_portrait.png"
    shot_b = stem + "_B_door_ajar.png"
    shot_c = stem + "_C_black.png"

    text = (PROBE.replace("__RESULT__", sb.result)
                  .replace("__SHOT_A__", shot_a)
                  .replace("__SHOT_B__", shot_b)
                  .replace("__SHOT_C__", shot_c)
                  .replace("_n3doorshot_probe_entry", "_%s_probe_entry" % NAME))
    sb.inject_probe(text)
    inject_splash_gate(sb)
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
    print(chr(10) + "VERDICT:", "PASS" if sb.verdict() else "FAIL")
    return 0 if sb.verdict() else 1


if __name__ == "__main__":
    sys.exit(main())
