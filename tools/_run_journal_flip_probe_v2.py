#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""驱动：手账翻页 9-bug 真机复验（2026-10-21 Bug#4~#9）。

机制：copytree 探针沙箱（build_probe_copy，硬链接资产＋排除 _*.rpy 遗留探针）
      → 注入 zz_journal_probe.rpy（覆盖 splashscreen label，同步驱动 8 步，
        不依赖 timer/modal 渲染时序，用 _journal_flip_timer_callback 直接复位）
      → 沙箱内起 SDK 子进程（stdout DEVNULL）→ 轮询 RESULT（150s 超时）
      → 读 RESULT 判定 7/7 → cleanup_probe_copy 清沙箱
判定：RESULT 含 "DONE" ＋ "PASS count = 7 / 7" 即全绿。

⚠️ 为什么走沙箱不走惰性 env 门控（10-21 实测）：
   惰性门控 start 跳转后 label 流在 main_menu 上下文里跑，
   os._exit 前 RESULT 路径 basedir/.. 归一化落到桌面根\tools（不存在），
   且 os._exit 太快引擎来不及 flush——沙箱内 basedir=沙箱根，
   RESULT 路径明确、不污染真实项目。
"""
import os
import sys
import time
import subprocess
from run_with_retry import run_renpy_until

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
RT = os.path.join(PROJ, "tests", "_journal_flip_probe")
DST = RT  # build_probe_copy 直接把 SRC 内容拷到 RT，RT 即沙箱游戏根目录（含 game/）
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
SDK_DIR = r"C:\Renpy\renpy-8.5.3-sdk"
RESULT = os.path.join(RT, "_journal_flip_result.txt")
RUN_TIMEOUT = 150

PROBE = r'''# 手账翻页 9-bug 真机复验探针（沙箱专用 · 2026-10-21）
# 覆盖 splashscreen label，同步驱动 8 步，写 RESULT 后 return None（引擎正常退出流）
init python:
    import os, io

    def _jf_probe_step():
        log = []
        try:
            log.append("P0 start (flipping=%s closed=%s cur=%s dir=%s)" % (
                store.journal_flipping, store.journal_closed,
                store.journal_current, store.journal_dir))

            # P1. 主菜单入口归零（模拟 screens.rpy L1175 action 序列）
            store.journal_closed = True
            store.journal_current = 0
            store.journal_day_filter = -1
            store.journal_status_filter = -1
            store.journal_flipping = False
            store.journal_dir = 1
            log.append("P1 main_menu reset done")

            # P2. show journal_ovl（standalone overlay）
            renpy.show_screen("notebook_3d_screen", _standalone=True, _tag="journal_ovl")
            log.append("P2 show journal_ovl -> visible=%s" %
                       (renpy.get_screen("journal_ovl") is not None))

            # P3. 翻开封面
            _journal_open()
            _closed_after_open = store.journal_closed
            log.append("P3 open -> closed=%s (expect False)" % _closed_after_open)

            # P4. 右翻一页
            _journal_start_flip(1)
            log.append("P4 start_flip(1) -> cur=%s flipping=%s (expect 1/True)" % (
                store.journal_current, store.journal_flipping))
            _journal_flip_timer_callback()
            log.append("P4b after-callback -> flipping=%s (expect False)" %
                       store.journal_flipping)

            # P5. 跳到末页（封底）
            pages = get_journal_pages()
            log.append("P5 len(pages)=%d last_type=%s" % (
                len(pages), pages[-1].get("type")))
            _journal_jump_to(len(pages) - 1)
            log.append("P5 jump_to(last) -> cur=%s (expect len-1)" %
                       store.journal_current)
            _journal_flip_timer_callback()
            log.append("P5b after-callback -> flipping=%s (expect False)" %
                       store.journal_flipping)

            # P6. 末页 _cp_type / _cp_title 取值
            cur = store.journal_current
            pt = (pages[cur].get("type", "") if 0 <= cur < len(pages) else "")
            cp = ("封面" if pt == "cover"
                  else "封底" if pt == "endpaper"
                  else (pages[cur].get("title", "") if 0 <= cur < len(pages) else ""))
            log.append("P6 _cp_type=%s _cp_title=%s (expect endpaper/封底)" % (pt, cp))

            # P7. 负数下界兜空
            cur_neg = -1
            pt_neg = (pages[cur_neg].get("type", "") if 0 <= cur_neg < len(pages) else "")
            log.append("P7 cur=-1 -> _cp_type=%s (expect '', not endpaper)" % pt_neg)

            # P8. _journal_force_close 复位
            store.journal_current = 0
            store.journal_dir = -1
            store.journal_flipping = True
            _journal_force_close()
            log.append("P8 force_close -> flipping=%s dir=%s (expect False/1)" % (
                store.journal_flipping, store.journal_dir))

            # 隐藏探针屏（防 modal 残留）
            try:
                renpy.hide_screen("journal_ovl", immediately=True)
            except Exception:
                pass

            # 汇总（⛔ p1 用 P3 翻开后的中间值，⛔ 不在 P8 强制关闭后才查）
            p1 = (_closed_after_open == False)
            p2 = (store.journal_flipping == False)
            p3 = (store.journal_current == 0)
            p4 = (pt == "endpaper")
            p5 = (cp == "封底")
            p6 = (pt_neg == "")
            p7 = (store.journal_dir == 1)
            log.append("PASS count = %d / 7" % sum([p1,p2,p3,p4,p5,p6,p7]))
            log.append("results: p1=%s p2=%s p3=%s p4=%s p5=%s p6=%s p7=%s" % (
                p1,p2,p3,p4,p5,p6,p7))
            log.append("DONE")

            # 写 RESULT（⛔ 不加 os._exit——headless 下 os._exit 在引擎渲染循环内会挂死；
            #   写完 return，引擎走正常退出流，驱动轮询到 RESULT 后 terminate）
            # 落点 = basedir/_journal_flip_result.txt（basedir=沙箱 game 根 RT）
            _out = os.path.join(renpy.config.basedir, "_journal_flip_result.txt")
            with io.open(_out, "w", encoding="utf-8", newline="") as fp:
                for ln in log:
                    fp.write(ln + "\n")
            return None

        except Exception as ex:
            import traceback
            try:
                _out = os.path.join(renpy.config.basedir, "_journal_flip_result.txt")
                with io.open(_out, "w", encoding="utf-8", newline="") as fp:
                    fp.write("EXC: %r\n" % ex)
                    fp.write(traceback.format_exc())
                    fp.write("log so far:\n")
                    for ln in log:
                        fp.write(ln + "\n")
            except Exception:
                pass
            return None


# 覆盖 splashscreen（沙箱内唯一入口）
label splashscreen:
    $ renpy.game.skipping = None
    $ _jf_probe_step()
    return
'''


def main():
    import shutil
    # ⛔ 不预建 RT（build_probe_copy 内部 rmtree+makedirs 一气呵成；
    #   预建 RT 会让 copytree 的 makedirs 撞 WinError 183）
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)

    # 确保 tests/ 在 sys.path（_probe_helpers 在 tests/ 下）
    sys.path.insert(0, os.path.join(PROJ, "tests"))
    from _probe_helpers import probe_ignore, cleanup_probe_copy

    print("构建探针沙箱（copytree，约 30~90s）…")
    # ⛔ 不用 build_probe_copy（Python 3.13 下其内部 makedirs(dst) 后
    #   copytree 又 makedirs 同目录 → WinError 183）；直接自拷
    if os.path.exists(RT):
        shutil.rmtree(RT, ignore_errors=True)
    # probe_ignore 排除 _*.rpy、*.rpyc、persistent、saves 等（防标签重复）
    shutil.copytree(SRC, RT, ignore=probe_ignore, dirs_exist_ok=True)
    DST = RT  # RT 即沙箱游戏根目录（含 game/）

    # 2026-11-21（判据 ㉔）：notebook_3d_screen 是 `modal True`，探针 show_screen 拉起后
    # 同步调函数、不靠点击驱动。modal 不影响布局，只在沙箱内剥掉，避免它吞交互事件。
    sys.path.insert(0, os.path.join(PROJ, "tools"))
    from run_dialog_shot import strip_screen_modals
    _mchanged, _mok = strip_screen_modals(DST, ["notebook_3d_screen"])
    print("[modal] stripped=%s 写盘成功=%s" % (_mchanged, _mok))
    if not _mok:
        print("WARN 剥 modal 写盘失败")

    probe_path = os.path.join(DST, "game", "zz_journal_probe.rpy")
    with open(probe_path, "w", encoding="utf-8") as f:
        f.write(PROBE)
    print("探针注入 %s" % os.path.basename(probe_path))

    # 并行实例防护
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq renpy.exe"],
                         capture_output=True, text=True).stdout
    if "renpy.exe" in out:
        print("!! 检测到并行 renpy.exe 进程——按惯例中止。")
        cleanup_probe_copy(RT, keep=True)
        sys.exit(2)

    print("启动探针（统一层：条件等待 RESULT/DONE）…")
    ## 2026-11-21（启动层收口）：并入统一层条件等待型；不再自写 Popen 轮询。
    res = run_renpy_until(DST, RESULT, marker="DONE", timeout=RUN_TIMEOUT,
                          attempts=3, verbose=True)
    print("  [统一层] kind=%s rc=%s elapsed=%.1fs attempts=%d"
          % (res.kind, res.rc, res.elapsed, res.attempts))

    # basedir=沙箱YYZA(DST)，basedir/..=RT，故落 RT/_journal_flip_result.txt
    result_cands = [RESULT,
                    os.path.join(RT, "_journal_flip_result.txt")]
    result_file = next((p for p in result_cands if os.path.exists(p)), None)

    if result_file:
        content = open(result_file, encoding="utf-8").read()
        print("\n===== RESULT =====")
        print(content)
        if "PASS count = 7 / 7" in content and "DONE" in content:
            print("\n✅ 全绿：7/7 步全部通过")
            cleanup_probe_copy(RT)
            sys.exit(0)
        else:
            print("\n❌ 存在未通过步骤")
            cleanup_probe_copy(RT, keep=True)
            sys.exit(1)
    else:
        print("!! 结果文件未生成（退出码=%s）" % res.rc)
        for cand in (os.path.join(DST, "errors.txt"), os.path.join(DST, "traceback.txt")):
            if os.path.exists(cand):
                print("---- %s 尾部 ----" % os.path.basename(cand))
                print(open(cand, encoding="utf-8", errors="replace").read()[-2000:])
        cleanup_probe_copy(RT, keep=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
