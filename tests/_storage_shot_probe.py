# -*- coding: utf-8 -*-
"""tests/_storage_shot_probe.py —— `storage` 勘验屏实机截图（2026-10-29 · 主人点名「实机看一眼」）。

## 为什么必须做这一步

本轮 `storage.amb_pool` 补了血泊，但**我的验收全部来自像素统计 + 视觉代理**
（代理 3/5），而会话内原生图像通道全程 `persistence_failed` ⇒ **我从未真正目视过成品**。
「像素密度达标」不等于「玩家看到的是血泊」——这一步补的就是这个缺口。

## 验什么

1. 真机进 `storage` 勘验屏（与 `flags.rpy:774` 同路径）
2. `renpy.screenshot()` 落盘 → 由**人**看（⛔ 不用代理分数当结论）
3. 同时打印可复算的像素指标（地面血色 / 亮度分位），供与目视对照

## 用法
    python tests/_storage_shot_probe.py
输出：`tests/_storage_shot_fixed/shot.png`（+ 控制台打印指标）
退出码：0＝已截图；3＝ENV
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

RT = os.path.join(HERE, "_storage_shot_fixed")
DST = os.path.join(RT, "YYZA")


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
    shutil.copytree(SRC, DST,
                    ignore=shutil.ignore_patterns("*.rpyc", "cache", "saves",
                                                  "*.log", "traceback.txt", "errors.txt",
                                                  "*.bak*"),
                    dirs_exist_ok=True)
    isolate_probe_saves(DST, tag="storage-shot")

    shot = os.path.join(RT, "shot.png")
    if os.path.exists(shot):
        os.remove(shot)

    probe = '''# -*- coding: utf-8 -*-
init 1900 python:
    import os
    if os.environ.get("STORAGE_SHOT") == "1":
        store._storage_shot_armed = True

label _storage_shot_entry:
    python:
        import os
        renpy.show_screen("investigation", site_id="storage")
        try:
            renpy.pause(0.6, hard=False)
        except Exception:
            pass
        # 截图（不带 --warp 的常规启动，画面已完整初始化）
        try:
            renpy.screenshot(os.environ["STORAGE_SHOT_OUT"])
        except Exception as e:
            open(os.environ["STORAGE_SHOT_ERR"], "w", encoding="utf-8").write(repr(e))
        open(os.environ["STORAGE_SHOT_MARK"], "w", encoding="utf-8").write("OK")
    $ renpy.quit()
'''
    with open(os.path.join(DST, "game", "_storage_shot_probe.rpy"), "w", encoding="utf-8") as f:
        f.write(probe)

    # 往项目自带 splashscreen 加门控（⛔ 不新建同名 label）
    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    src = open(vp, encoding="utf-8").read()
    gate = ('\n    # storage 勘验屏截图探针（2026-10-29，定义在 _storage_shot_probe.rpy）。\n'
            '    if getattr(renpy.store, "_storage_shot_armed", False):\n'
            '        jump _storage_shot_entry\n')
    if "label splashscreen:" not in src:
        print("❌ 挂载点缺失：_voice_probe.rpy 无 label splashscreen")
        return 1
    src = src.replace("label splashscreen:\n", "label splashscreen:\n" + gate, 1)
    open(vp, "w", encoding="utf-8").write(src)

    env = dict(os.environ)
    env.update({
        "STORAGE_SHOT": "1",
        "STORAGE_SHOT_OUT": shot,
        "STORAGE_SHOT_MARK": os.path.join(RT, "MARK.txt"),
        "STORAGE_SHOT_ERR": os.path.join(RT, "ERR.txt"),
        "PYTHONIOENCODING": "utf-8",
    })

    print("真机启动并截图（storage 勘验屏）...")
    t0 = time.time()
    try:
        r = subprocess.run([SDK, DST, "run"], capture_output=True, timeout=150, env=env)
        rc = r.returncode
    except subprocess.TimeoutExpired:
        rc = -9
    print("renpy rc=%s 用时 %.1fs" % (rc, time.time() - t0))

    if os.path.exists(env["STORAGE_SHOT_ERR"]):
        print("截图异常：%s" % open(env["STORAGE_SHOT_ERR"], encoding="utf-8").read()[:200])
    if not os.path.exists(shot):
        print("❌ 未生成截图：%s" % shot)
        return 1
    print("✅ 截图已生成：%s（%d KB）" % (shot, os.path.getsize(shot) // 1024))

    # 附带可复算指标（供与目视对照，⛔ 不作结论）
    try:
        import numpy as np
        from PIL import Image
        a = np.asarray(Image.open(shot).convert("RGB")).astype(int)
        H, W, _ = a.shape
        r_, g_, b_ = a[..., 0], a[..., 1], a[..., 2]
        mx = a.max(2)
        mn = a.min(2)
        sat = (mx - mn) / np.maximum(mx, 1)
        blood = (mx < 165) & (sat > 0.35) & (r_ - g_ > 40) & (r_ - b_ > 32)
        y0 = int(0.62 * H)
        print("截图 %dx%d ｜ 地面带血色 %.2f%% ｜ 全图亮度 p50=%.0f p95=%.0f"
              % (W, H, blood[y0:].mean() * 100, np.percentile(mx, 50), np.percentile(mx, 95)))
    except Exception as e:
        print("（指标计算跳过：%s）" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
