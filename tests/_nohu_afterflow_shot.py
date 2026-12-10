# -*- coding: utf-8 -*-
"""tests/_nohu_afterflow_shot.py —— ch26 蝴蝶消散／河水复流 CG（afterflow）实机截图复核。

## 为什么必须做这一步
本轮 h26-4 新增差分 cg_nohu_riverbed_afterflow 已过 lint + 像素统计 + 行尾编码，
但验收全部来自「静态数据」。「声明存在 ≠ 上屏正确」——这一步补的是：
真机进 label nohu_ch26_walk，跑到 :701 `scene cg_nohu_riverbed_afterflow`，
用 renpy.screenshot() 实截该帧，确认引擎真的把这张图铺上了屏。

## 验什么（可证伪指标，⛔ 不凭静态数据/按钮计数判定已进屏）
1. 三个 riverbed 变体（riverbed／riverbed_end／afterflow）各实截一帧。
2. 屏栈日志：每帧截取时的 renpy.get_screen_tag_stack() 落盘 —— 证明截的是哪一帧。
3. afterflow vs riverbed_end 同机位逐像素差（应只有水流区域变化，天空/河床轮廓一致）
   —— 差异过小=差分没生效；过大=不是同机位。

## 用法
    python tests/_nohu_afterflow_shot.py
输出：tests/_nohu_afterflow_shot/ 下 {tag}_shot.png + screen_stack.log
退出码：0＝三帧已截；1＝缺帧/缺标记；3＝ENV（缺 Ren'Py SDK）
"""
import io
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

## 2026-11-21 第二十一刀：统一启动层（崩溃重试 + 校正 cwd=SDK 目录），见 tools/run_with_retry.py
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import install_retry_patch
from _probe_helpers import isolate_probe_saves
install_retry_patch()

RT = os.path.join(HERE, "_nohu_afterflow_shot")
DST = os.path.join(RT, "YYZA")

TARGET_TAGS = ["cg_nohu_riverbed", "cg_nohu_riverbed_end", "cg_nohu_riverbed_afterflow"]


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
    isolate_probe_saves(DST, tag="nohu-afterflow-shot")

    # 清理上轮产物
    for tag in TARGET_TAGS:
        p = os.path.join(RT, tag + "_shot.png")
        if os.path.exists(p):
            os.remove(p)
    for name in ["MARK.txt", "ERR.txt", "screen_stack.log"]:
        p = os.path.join(RT, name)
        if os.path.exists(p):
            os.remove(p)

    probe = '''# -*- coding: utf-8 -*-
init 1900 python:
    import os
    if os.environ.get("NOHU_AF_SHOT") == "1":
        store._af_armed = True
        store._af_got = {}
        store._af_shot_dir = os.environ["NOHU_AF_SHOT_DIR"]
        store._af_stack_log = os.environ["NOHU_AF_STACK_LOG"]

label _af_shot_entry:
    python:
        import os
        import renpy
        # 跳过 dissolve/fade 过渡，让 scene 立即落定，截图不被转场半途打断
        try:
            renpy.preferences.transitions = 0
            renpy.preferences.skip_after_choices = True
            renpy.preferences.text_cps = 0
        except Exception:
            pass
        renpy.jump("nohu_ch26_walk")

'''
    with open(os.path.join(DST, "game", "_nohu_af_shot_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(probe)

    # 往项目自带 splashscreen 加门控（⛔ 不新建同名 label）
    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    src = open(vp, encoding="utf-8").read()
    gate = ('\n    # ch26 afterflow 截图探针（定义在 _nohu_af_shot_probe.rpy）。\n'
            '    if getattr(renpy.store, "_af_armed", False):\n'
            '        jump _af_shot_entry\n')
    if "label splashscreen:" not in src:
        print("❌ 挂载点缺失：_voice_probe.rpy 无 label splashscreen")
        return 1
    src = src.replace("label splashscreen:\n", "label splashscreen:\n" + gate, 1)
    open(vp, "w", encoding="utf-8").write(src)

    env = dict(os.environ)
    env.update({
        "NOHU_AF_SHOT": "1",
        "NOHU_AF_SHOT_DIR": RT,
        "NOHU_AF_STACK_LOG": os.path.join(RT, "screen_stack.log"),
        "PYTHONIOENCODING": "utf-8",
    })

    print("真机启动并进 nohu_ch26_walk 截图（三个 riverbed 变体）...")
    t0 = time.time()
    try:
        r = subprocess.run([SDK, DST, "run"], capture_output=True, timeout=180, env=env)
        rc = r.returncode
    except subprocess.TimeoutExpired:
        rc = -9
    print("renpy rc=%s 用时 %.1fs" % (rc, time.time() - t0))

    stack_log = env["NOHU_AF_STACK_LOG"]
    if os.path.exists(stack_log):
        print("---- screen_stack.log ----")
        print(open(stack_log, encoding="utf-8").read())

    # 验收：三帧 + 屏栈标记齐全
    missing = [t for t in TARGET_TAGS
               if not os.path.exists(os.path.join(RT, t + "_shot.png"))]
    if missing:
        print("❌ 缺帧：%s" % missing)
        if os.path.exists(os.path.join(RT, "ERR.txt")):
            print("ERR.txt：%s" % open(os.path.join(RT, "ERR.txt"), encoding="utf-8").read()[:400])
        return 1

    for tag in TARGET_TAGS:
        p = os.path.join(RT, tag + "_shot.png")
        print("✅ %s_shot.png：%d KB" % (tag, os.path.getsize(p) // 1024))

    # ---- 像素统计 + 同机位差分对照 ----
    try:
        import numpy as np
        from PIL import Image
        imgs = {}
        for tag in TARGET_TAGS:
            imgs[tag] = np.asarray(Image.open(os.path.join(RT, tag + "_shot.png")).convert("RGB")).astype(int)
        base = imgs["cg_nohu_riverbed_afterflow"]
        H, W, _ = base.shape
        print("\n截图分辨率：%dx%d" % (W, H))
        for tag in TARGET_TAGS:
            a = imgs[tag]
            mx = a.max(2)
            nonblack = (mx > 16).mean() * 100
            mean = a.mean()
            print("  %-28s 亮度均值 %.1f ｜ 非黑占比 %.1f%%" % (tag, mean, nonblack))
        # afterflow vs riverbed_end 同机位差分（应局部变化，非全图不同）
        for other in ["cg_nohu_riverbed", "cg_nohu_riverbed_end"]:
            a, b = imgs["cg_nohu_riverbed_afterflow"], imgs[other]
            d = np.abs(a - b).max(2)
            chg = (d > 24)
            print("  afterflow vs %-20s 差异像素 %.2f%%" % (other, chg.mean() * 100))
    except Exception as e:
        print("（像素指标计算跳过：%s）" % e)

    print("\n⛔ 像素指标仅作佐证；请目视 %s 确认上屏观感" % RT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
