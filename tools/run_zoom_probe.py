# -*- coding: utf-8 -*-
"""方案A风险探针运行器：真机验证共用 zoom 容器下节点按钮可点区是否跟随缩放。
沿用 run_nohu_map_shot.py 范式：输出落 RT 绝对路径 + env 传参 + init 1900 python 武装，
不依赖删除/重建沙箱 game/（会被运行时保护锁死）。
"""
import os, sys, shutil, subprocess, time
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
PROBE = os.path.join(HERE, "_probe_zoom_anchor.rpy")

def main():
    if not os.path.exists(SDK):
        print("ENV：缺 Ren'Py SDK")
        return 3
    os.makedirs(RT, exist_ok=True)
    # 拷贝（复用沙箱，dirs_exist_ok 覆盖探针相关文件；引擎自重编 .rpy）
    shutil.copytree(SRC, DST,
                    ignore=shutil.ignore_patterns("*.rpyc", "cache", "saves",
                                                  "*.log", "traceback.txt", "errors.txt",
                                                  "*.bak*"),
                    dirs_exist_ok=True)
    # 注入探针（覆盖写，引擎按 .rpy 时间重编）
    shutil.copy(PROBE, os.path.join(DST, "game", "_probe_zoom_anchor.rpy"))
    # 清掉旧地图截图探针（本探针不复用其 screen；残留会在门控期崩）
    old = os.path.join(DST, "game", "_nohu_map_shot_probe.rpy")
    if os.path.exists(old):
        os.remove(old)
        print("[clean] removed stale _nohu_map_shot_probe.rpy from sandbox")

    # splashscreen 门控（复用项目自带挂载点）
    vp = os.path.join(DST, "game", "_voice_probe.rpy")
    src = open(vp, encoding="utf-8").read()
    if "_zp_armed" not in src:
        gate = ('\n    # zoom 锚定探针（定义在 _probe_zoom_anchor.rpy）。\n'
                '    if getattr(renpy.store, "_zp_armed", False):\n'
                '        jump _zp_zoom_entry\n')
        if "label splashscreen:" not in src:
            print("❌ 挂载点缺失")
            return 1
        before_lines = src.count("\n")
        src = src.replace("label splashscreen:\n",
                          "label splashscreen:\n" + gate, 1)
        # 安全写盘＋写后自检（判据 35wl）：门控注入必为 +3 行，行数不符即回滚
        wb_io.write_checked(vp, src, "\n", expect_delta=3,
                            must_contain=("_zp_armed",))
        after = open(vp, encoding="utf-8").read()
        assert "_zp_armed" in after and after.count("\n") == before_lines + 3, \
            "写后自检失败：门控未落盘或行数不符"
        print("[gate] armed branch injected")
    else:
        print("[gate] already present")

    # 清理上轮产物
    for f in ["zz_log.txt"]:
        p = os.path.join(RT, f)
        if os.path.exists(p): os.remove(p)

    env = dict(os.environ)
    env.update({
        "ZP_SHOT": "1",
        "ZP_SHOT_DIR": RT,
        "PYTHONIOENCODING": "utf-8",
    })
    print("真机启动 zoom 锚定探针 ...")
    t0 = time.time()
    rc = None
    _outp = os.path.join(RT, "_run_stdout.log")
    _errp = os.path.join(RT, "_run_stderr.log")
    try:
        with open(_outp, "wb") as _of, open(_errp, "wb") as _ef:
            r = subprocess.run([SDK, DST, "run"], stdout=_of, stderr=_ef,
                               timeout=180, env=env)
        rc = r.returncode
        _out = open(_outp, "rb").read().decode("utf-8", "replace")
        _err = open(_errp, "rb").read().decode("utf-8", "replace")
        if rc != 0 or not os.path.exists(os.path.join(RT, "zz_log.txt")):
            print("---- renpy stdout tail ----")
            print(_out[-1500:] if _out.strip() else "[空]")
            print("---- renpy stderr tail ----")
            print(_err[-1500:] if _err.strip() else "[空]")
            for tb in ("traceback.txt", "errors.txt"):
                tbp = os.path.join(DST, tb)
                if os.path.exists(tbp):
                    print("---- %s (tail) ----" % tb)
                    print(open(tbp, encoding="utf-8", errors="replace").read()[-2000:])
    except subprocess.TimeoutExpired:
        rc = -9
    print("renpy rc=%s 用时 %.1fs" % (rc, time.time() - t0))

    logp = os.path.join(RT, "zz_log.txt")
    if os.path.exists(logp):
        print("---- zz_log.txt ----")
        print(open(logp, encoding="utf-8").read())
    else:
        print("❌ zz_log.txt 未生成")
        return 1
    # 截图
    for f in ["zz_z10.png", "zz_z106.png"]:
        p = os.path.join(RT, f)
        if os.path.exists(p):
            print("✅ %s %d KB" % (f, os.path.getsize(p)//1024))
        else:
            print("❌ %s 缺" % f)
    return 0

if __name__ == "__main__":
    sys.exit(main())
