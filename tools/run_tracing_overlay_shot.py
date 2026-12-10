# -*- coding: utf-8 -*-
"""tools/run_tracing_overlay_shot.py —— 追记浮层真机观感截图探针（P0-3 收尾验收）。

背景（2026-11-17 实测结论）：
  · `ui_tracing_overlay.png` 已接入（screens.rpy:241-245 `use tracing_overlay(_la)`）；
  · 但 `tracing_overlay.rpy` 的 fixed 高度写死 120，而字号随 preferences.text_size_scale
    缩放（设置面板五档 0.75/1.0/1.25/1.5/1.75）。实测「特大 1.5」「最大 1.75」下
    正文行下半截掉出羊皮纸框、压在暗底上不可读。
  · 本探针既能截现状，也能截「自适应高度 frame」候选稿，供主人目检后再决定是否实装。

用法（可组合）：
    python tools/run_tracing_overlay_shot.py                       # 现状 @1.75
    python tools/run_tracing_overlay_shot.py --scale 1.0           # 现状 @1.0（对照）
    python tools/run_tracing_overlay_shot.py --variant proposed --scale 1.75
输出：tools/_tracing_overlay_shot/<variant>_<scale>.png + debug.txt
退出码：0＝截图产生；1＝失败；3＝ENV（缺 SDK）
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
RT = os.path.join(HERE, "_tracing_overlay_shot")
DST = os.path.join(RT, "YYZA")

ANN = ('("H09", "白色的委托信", '
       '"他为何偏偏约在十二月二日上午十点？")')
SAY_WHO = "香月"
SAY_WHAT = "那封信上的字迹，我到现在还记得清清楚楚。"


PROBE = '''# -*- coding: utf-8 -*-
init 1900 python:
    import os
    if os.environ.get("TOS_SHOT") == "1":
        store._tos_armed = True
        store._tos_dir = os.environ["TOS_SHOT_DIR"]
        store._tos_out = os.environ["TOS_OUT"]

    def _tos_finish():
        """截图后写 MARK 并退出（在 say 交互中由 timer 触发）。"""
        _d = os.environ.get("TOS_SHOT_DIR", "")
        try:
            with open(os.path.join(_d, "MARK.txt"), "w", encoding="utf-8") as _f:
                _f.write("DONE")
        except Exception:
            pass
        renpy.quit()


## 候选稿：自适应高度
## ⚠ 坑：外层 fixed 若 fit-content（无 ysize），`ypos 1.0` 会被吞 → 贴屏幕顶
##   （screens.rpy:125-129 已记同一坑）。故外层给全屏固定尺寸，内层 frame 用 yalign 1.0。
screen _tos_proposed():
    zorder 100
    $ _ann = store._tos_ann
    fixed:
        xsize 1920
        ysize 1080

        frame:
            xpos gui.dialogue_xpos
            xsize 900
            yalign 1.0
            yoffset -64
            background (Frame("images/ui/ui_tracing_overlay.png", 8, 8) if renpy.loadable("images/ui/ui_tracing_overlay.png") else Solid("#e8dcc0"))
            padding (16, 14)
            vbox:
                spacing 8
                text "▪ 追记 · [_ann[1]]":
                    font serif_font("tracing", preferences.text_size_scale)
                    size int(22 * preferences.text_size_scale)
                    color "#8a7a50"
                    kerning 1
                text "[_ann[2]]":
                    font serif_font("tracing", preferences.text_size_scale)
                    size int(26 * preferences.text_size_scale)
                    color "#3a3226"
                    line_spacing 4


screen _tos_shot_timer():
    zorder 250
    timer 1.9 action [Function(renpy.screenshot, os.path.join(store._tos_dir, store._tos_out)), Function(_tos_finish)]


label _tos_entry:
    $ preferences.text_size_scale = {scale}
    ## 字号由 Character 的 size 标签承载；只改字段不重算会沿用启动档
    $ apply_text_scale()
    ## ⚠ 别指望 set_physical_size 把窗口拉回基准：8.5.3 实测 rc 正常但 physical 仍是 1739×978。
    ##   真正决定可比性的是下面的 persistent 重置（见 main() 注释）。
    $ store._tos_ann = {ann}
    $ renpy.preferences.transitions = 0
    $ renpy.preferences.text_cps = 0
    python:
        try:
            _phys = renpy.get_physical_size()
        except Exception as _e:
            _phys = "err:%s" % _e
        try:
            _scr = renpy.get_screen_size()
        except Exception as _e2:
            _scr = "err:%s" % _e2
        _dbg = "variant={variant} scale=%s physical=%s screen=%s\\n" % (
            preferences.text_size_scale, _phys, _scr)
        with open(os.path.join(store._tos_dir, "debug.txt"), "w", encoding="utf-8") as _f:
            _f.write(_dbg)
    {variant_setup}
    scene bg_scene
    show screen _tos_shot_timer
    "{who}" "{what}"
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=["current", "proposed"], default="current")
    ap.add_argument("--scale", type=float, default=1.75)
    ap.add_argument("--keep-sandbox", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(SDK):
        print("ENV：缺 Ren'Py SDK")
        return 3
    os.makedirs(RT, exist_ok=True)
    if os.path.isdir(DST) and not args.keep_sandbox:
        shutil.rmtree(DST)
    if not os.path.isdir(DST):
        print("[1/4] 复制工程到沙箱...")
        t0 = time.time()
        shutil.copytree(SRC, DST,
                        ignore=shutil.ignore_patterns("*.rpyc", "cache", "saves",
                                                      "*.log", "traceback.txt", "errors.txt",
                                                      "*.bak*"),
                        dirs_exist_ok=True)
        print("      完成 %.1fs" % (time.time() - t0))
        # 🔴 沙箱隔离存档：真工程 save_directory=WingedDarkness-1788970333（存 APPDATA），
        #    副本若沿用会写同一份 persistent（实测会读到主人 text_size_scale=1.75）。
        #    这里只改沙箱副本，探针永不污染主人存档。
        opt = os.path.join(DST, "game", "options.rpy")
        s = open(opt, encoding="utf-8").read()
        s2 = s.replace('define config.save_directory = "WingedDarkness-1788970333"',
                       'define config.save_directory = "WingedDarkness-probe-tos"', 1)
        if s2 != s:
            with open(opt, "w", encoding="utf-8", newline="\n") as f:
                f.write(s2)
            print("      [隔离] save_directory → WingedDarkness-probe-tos")
    else:
        print("[1/4] 复用沙箱")

    # 🔴 每次重置探针专用 persistent：persistent 存在 APPDATA（不在 game/saves 里，
    #    复制时排除不掉）。若上一次跑的是 1.75，本次 1.0 会在「1.75 档」上起步，
    #    实测 apply_text_scale 归零后正文位置/字号仍有 ~9px 偏差，截图不可比。
    try:
        _pd = os.path.join(os.environ.get("APPDATA", ""), "RenPy",
                           "WingedDarkness-probe-tos", "persistent")
        if os.path.exists(_pd):
            os.remove(_pd)
            print("      [重置] 探针 persistent")
    except Exception as _e:
        print("      [warn] persistent 重置失败：%s" % _e)

    out_name = "%s_%s.png" % (args.variant, str(args.scale).replace(".", "_"))
    shot = os.path.join(RT, out_name)
    for p in (shot, os.path.join(RT, "MARK.txt")):
        if os.path.exists(p):
            os.remove(p)

    if args.variant == "proposed":
        setup = ("$ store.latest_annotation = None\n"
                 "    show screen _tos_proposed")
    else:
        setup = "$ store.latest_annotation = store._tos_ann"

    probe = PROBE.format(scale=args.scale, ann=ANN, who=SAY_WHO, what=SAY_WHAT,
                         variant=args.variant, variant_setup=setup)
    probe_path = os.path.join(DST, "game", "_tos_probe.rpy")
    with open(probe_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(probe)
    # 写后读回再比对：探针模板里的 {size}/{ann} 一旦被 .format 吃掉，rpy 会静默缺内容
    back = open(probe_path, encoding="utf-8").read()
    assert back == probe, "探针 rpy 写盘校验失败：%s" % probe_path
    print("[2/4] 探针已写入（variant=%s scale=%s）" % (args.variant, args.scale))

    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    if not os.path.exists(vp):
        print("❌ 挂载点缺失：_voice_probe.rpy")
        return 1
    src = open(vp, encoding="utf-8").read()
    if "label splashscreen:" not in src:
        print("❌ _voice_probe.rpy 无 label splashscreen")
        return 1
    if "_tos_armed" not in src:
        gate = ('\n    # 追记浮层截图探针（定义在 _tos_probe.rpy）。\n'
                '    if getattr(renpy.store, "_tos_armed", False):\n'
                '        jump _tos_entry\n')
        src = src.replace("label splashscreen:\n", "label splashscreen:\n" + gate, 1)
        with open(vp, "w", encoding="utf-8", newline="\n") as f:
            f.write(src)
        print("[3/4] 门控已注入")
    else:
        print("[3/4] 门控已存在")

    print("[4/4] 真机启动并截图...")
    env = dict(os.environ)
    env.update({"TOS_SHOT": "1", "TOS_SHOT_DIR": RT, "TOS_OUT": out_name,
                "PYTHONIOENCODING": "utf-8"})
    t0 = time.time()
    _runlog = os.path.join(RT, "_run_stdout.log")
    try:
        with open(_runlog, "wb") as _lf:
            r = subprocess.run([SDK, DST, "run"], stdout=_lf, stderr=subprocess.STDOUT,
                               timeout=180, env=env)
        rc = r.returncode
        if rc != 0 or not os.path.exists(os.path.join(RT, "MARK.txt")):
            print("---- renpy stdout (tail 1200) ----")
            with open(_runlog, "rb") as _lf:
                print(_lf.read()[-1200:].decode("utf-8", "replace"))
            for tb in ("traceback.txt", "errors.txt"):
                tbp = os.path.join(DST, tb)
                if os.path.exists(tbp):
                    print("---- %s ----" % tb)
                    print(open(tbp, encoding="utf-8", errors="replace").read()[-1200:])
    except subprocess.TimeoutExpired:
        rc = -9
    print("renpy rc=%s 用时 %.1fs" % (rc, time.time() - t0))

    if not os.path.exists(shot):
        print("❌ 未产生截图：%s" % out_name)
        return 1
    print("✅ %s（%d KB）" % (shot, os.path.getsize(shot) // 1024))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
