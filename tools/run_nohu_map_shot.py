# -*- coding: utf-8 -*-
"""tools/run_nohu_map_shot.py —— 野户村地图屏四时段真机截图探针（P2 目视验收）。

为什么：门禁只验语法/逻辑，色罩观感须目视。真机进地图屏，分别设
早/昼/黄昏/夜四个 nohu_time，各截一帧，确认色罩不刺眼、观感符合时段。

## 验什么（可证伪指标）
1. 四帧全截到（缺帧即 FAIL）。
2. 各帧亮度均值/非黑占比落盘，供目视参考；截图分辨率非纯黑。

## 用法
    python tools/run_nohu_map_shot.py
输出：tools/_nohu_map_shot/{早,昼,黄昏,夜}_map_shot.png + screen_stack.log
退出码：0＝四帧已截；1＝缺帧/异常；3＝ENV（缺 Ren'Py SDK）
"""
import os
import shutil
import subprocess
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wb_io  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
RT = os.path.join(HERE, "_nohu_map_shot")
DST = os.path.join(RT, "YYZA")

TIMES = ["早", "昼", "黄昏", "夜"]


def main():
    if not os.path.exists(SDK):
        print("ENV：缺 Ren'Py SDK")
        return 3
    os.makedirs(RT, exist_ok=True)
    try:
        if os.path.isdir(DST):
            shutil.rmtree(DST)
    except Exception:
        pass
    # 拷贝真实工程（排除编译缓存/存档/日志/备份），复用项目自带 splashscreen 门控
    shutil.copytree(SRC, DST,
                    ignore=shutil.ignore_patterns("*.rpyc", "cache", "saves",
                                                  "*.log", "traceback.txt", "errors.txt",
                                                  "*.bak*"),
                    dirs_exist_ok=True)

    # 清理上轮产物
    for t in TIMES:
        p = os.path.join(RT, "%s_map_shot.png" % t)
        if os.path.exists(p):
            os.remove(p)
    for name in ["MARK.txt", "ERR.txt", "screen_stack.log"]:
        p = os.path.join(RT, name)
        if os.path.exists(p):
            os.remove(p)

    # 探针：init 时武装；label 语句式驱动截图
    # 根因：splashscreen 早期裸 python 块里 renpy.show_screen 会连带 sideimage 初始化崩溃。
    # 正解＝label 语句式 show screen / pause / hide screen（项目里 scenes/*.rpy 均此范式）。
    # ⚠️ nohu_map_screen() 无参数，靠 getattr(store,"nohu_time","早") 读 store.nohu_time；
    #    截图前用 $ store.nohu_time = "X" 直接改 store，不依赖屏参数。
    # ⚠️ renpy.screenshot(filename) 是同步函数（exports/displayexports.py:620），语句式里
    #    用 $ 一行 python 调用即可。
    probe = '''# -*- coding: utf-8 -*-
init 1900 python:
    import os
    if os.environ.get("NOHU_MAP_SHOT") == "1":
        store._nms_armed = True
        store._nms_dir = os.environ["NOHU_MAP_SHOT_DIR"]
        store._nms_stack_log = os.environ["NOHU_MAP_SHOT_STACK_LOG"]
        store._nms_png = ""


label _nms_shot_entry:
    $ store.nohu_chapter = 0
    $ store.nohu_visited = ["senbon_gate"]
    $ store.nohu_cur_place = "senbon_gate"
    $ renpy.preferences.transitions = 0
    $ renpy.preferences.text_cps = 0

    # 四段顺序展开（每段独立 call screen 语句，不用 python 循环——循环会卡死）
    # 截图在 timer action 的 Function 里完成（屏还在时），Return 仅退栈
    $ store.nohu_time = "早"
    $ store._nms_png = os.path.join(store._nms_dir, "早_map_shot.png")
    call screen _nms_map_shot

    $ store.nohu_time = "昼"
    $ store._nms_png = os.path.join(store._nms_dir, "昼_map_shot.png")
    call screen _nms_map_shot

    $ store.nohu_time = "黄昏"
    $ store._nms_png = os.path.join(store._nms_dir, "黄昏_map_shot.png")
    call screen _nms_map_shot

    $ store.nohu_time = "夜"
    $ store._nms_png = os.path.join(store._nms_dir, "夜_map_shot.png")
    call screen _nms_map_shot

    python:
        with open(os.path.join(store._nms_dir, "MARK.txt"), "w", encoding="utf-8") as _f:
            _f.write("DONE")
        renpy.quit()


## 探针副本屏：复制 nohu_map_screen 底图＋色罩两行（P2 的核心呈现），
## timer action 用 Function(renpy.screenshot, path) 在屏仍在时截屏，再 Return 退栈。
## ⛔ 不复制节点层（P2 只验色罩观感，节点是 P1/P2 之前已有内容）
screen _nms_map_shot():
    modal True
    zorder 240
    $ _map_bg, _map_tint = nohu_map_ambience()
    add _map_bg
    add Solid(_map_tint)
    timer 0.6 action [Function(renpy.screenshot, store._nms_png), Return("shot")]

'''
    probe_path = os.path.join(DST, "game", "_nohu_map_shot_probe.rpy")
    wb_io.write_checked(probe_path, probe, "\n",
                        must_contain=("_nms_map_shot",))
    written = open(probe_path, encoding="utf-8").read()
    assert "_nms_map_shot" in written, "写后自检失败：探针内容未落盘"
    print("[probe] _nohu_map_shot_probe.rpy 已写入")

    # 往项目自带 splashscreen 加门控（⛔ 不新建同名 label）
    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    if not os.path.exists(vp):
        print("❌ 挂载点缺失：_voice_probe.rpy 不存在")
        return 1
    src = open(vp, encoding="utf-8").read()
    gate = ('\n    # 地图屏四时段截图探针（定义在 _nohu_map_shot_probe.rpy）。\n'
            '    if getattr(renpy.store, "_nms_armed", False):\n'
            '        jump _nms_shot_entry\n')
    if "label splashscreen:" not in src:
        print("❌ 挂载点缺失：_voice_probe.rpy 无 label splashscreen")
        return 1
    before_lines = src.count("\n")
    src = src.replace("label splashscreen:\n", "label splashscreen:\n" + gate, 1)
    wb_io.write_checked(vp, src, "\n", expect_delta=3,
                        must_contain=("_nms_armed",))
    after = open(vp, encoding="utf-8").read()
    assert "_nms_armed" in after and after.count("\n") == before_lines + 3, \
        "写后自检失败：门控未落盘或行数不符"
    print("[gate] armed branch injected")

    env = dict(os.environ)
    env.update({
        "NOHU_MAP_SHOT": "1",
        "NOHU_MAP_SHOT_DIR": RT,
        "NOHU_MAP_SHOT_STACK_LOG": os.path.join(RT, "screen_stack.log"),
        "PYTHONIOENCODING": "utf-8",
    })

    print("真机启动并进地图屏截图（早/昼/黄昏/夜）...")
    t0 = time.time()
    _outp = os.path.join(RT, "_run_stdout.log")
    _errp = os.path.join(RT, "_run_stderr.log")
    try:
        with open(_outp, "wb") as _of, open(_errp, "wb") as _ef:
            r = subprocess.run([SDK, DST, "run"], stdout=_of, stderr=_ef,
                               timeout=180, env=env)
        rc = r.returncode
        _out = open(_outp, "rb").read().decode("utf-8", "replace")
        _err = open(_errp, "rb").read().decode("utf-8", "replace")
        if rc != 0 or not os.path.exists(os.path.join(RT, "MARK.txt")):
            # 诊断：真机探针失败时打印引擎输出（含 traceback 摘要）
            print("---- renpy stdout (tail 1500) ----")
            print(_out[-1500:] if _out.strip() else "[空]")
            print("---- renpy stderr (tail 1500) ----")
            print(_err[-1500:] if _err.strip() else "[空]")
            # 引擎可能把 traceback 写进目标盘
            for tb in ("traceback.txt", "errors.txt"):
                tbp = os.path.join(DST, tb)
                if os.path.exists(tbp):
                    print("---- %s (tail 2000) ----" % tb)
                    print(open(tbp, encoding="utf-8", errors="replace").read()[-2000:])
    except subprocess.TimeoutExpired:
        rc = -9
    print("renpy rc=%s 用时 %.1fs" % (rc, time.time() - t0))

    stack_log = env["NOHU_MAP_SHOT_STACK_LOG"]
    if os.path.exists(stack_log):
        print("---- screen_stack.log ----")
        print(open(stack_log, encoding="utf-8").read())
    mark = os.path.join(RT, "MARK.txt")
    if os.path.exists(mark):
        print("---- MARK.txt ----")
        print(open(mark, encoding="utf-8").read())
    if os.path.exists(os.path.join(RT, "ERR.txt")):
        print("---- ERR.txt ----")
        print(open(os.path.join(RT, "ERR.txt"), encoding="utf-8").read()[:800])

    # 验收：四帧齐全
    missing = [t for t in TIMES
               if not os.path.exists(os.path.join(RT, "%s_map_shot.png" % t))]
    if missing:
        print("❌ 缺帧：%s" % missing)
        return 1

    for t in TIMES:
        p = os.path.join(RT, "%s_map_shot.png" % t)
        print("✅ %s_map_shot.png：%d KB" % (t, os.path.getsize(p) // 1024))

    # 像素统计（供目视参考；⛔ 不替代目视）
    try:
        import numpy as np
        from PIL import Image
        print("\n截图分辨率与亮度统计：")
        for t in TIMES:
            a = np.asarray(Image.open(os.path.join(RT, "%s_map_shot.png" % t)).convert("RGB")).astype(int)
            H, W, _ = a.shape
            mx = a.max(2)
            nonblack = (mx > 16).mean() * 100
            mean = a.mean()
            p95 = np.percentile(a.mean(2), 95)
            print("  %s  %dx%d  均值 %.1f  非黑 %.1f%%  p95 %.1f" % (t, W, H, mean, nonblack, p95))
    except Exception as e:
        print("（像素指标计算跳过：%s）" % e)

    print("\n⛔ 像素指标仅作佐证；请目视 %s 确认四时段色罩观感" % RT)
    return 0


if __name__ == "__main__":
    sys.exit(main())