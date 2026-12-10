# -*- coding: utf-8 -*-
"""run_firstweek_probe.py —— 一周目收束链·真机连拍

跑的是 epilogue.rpy:557 label first_week_l4_outro：
    scene black → （苍鸦城恢复了沉默。）→ （那个秘密，我没有对任何人提起。）
    → ——闭幕。→ pause 2.0 → record_ending → show_ending → ending_screen（金字＋灰字＋三按钮）

要眼睛看的是：黑场留白够不够、闭幕句落点、结算菜单淡入的节奏、金字与旁白并置的观感。
"""
from __future__ import print_function

import io
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from probe_scaffold import ProbeSandbox  # noqa: E402

RENPY = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
SHOTDIR = os.path.join(HERE, "_fw_shots")
MAX_SHOTS = 40
INTERVAL = 0.4
TIMEOUT = 45


def inject_bench(sb):
    p = os.path.join(sb.copy, "game", "main.rpy")
    raw = io.open(p, "rb").read()
    eol = "\r\n" if raw.count(b"\r\n") > 0 else "\n"
    text = raw.decode("utf-8")
    if "label _fw_bench:" in text:
        line = [i + 1 for i, s in enumerate(text.split(eol)) if s.strip() == "label _fw_bench:"][0]
        return "main.rpy:%d" % line
    if not text.endswith(eol):
        text += eol
    text += eol
    text += "# fw bench：探针副本专用入口（真实项目不加，additive-only）" + eol
    text += "label _fw_bench:" + eol
    text += "    $ _window_auto = True   # warp 不走 _init_window，补上 auto 窗口模式（真实流程由引擎在开局设）" + eol
    text += "    jump first_week_l4_outro" + eol
    with io.open(p, "wb") as f:
        f.write(text.encode("utf-8"))
    _wback = io.open(p, "rb").read()   # 写后自检：读回必须与预期一致（check_write_guard 判据）
    if _wback != text.encode("utf-8"):
        raise SystemExit("写后自检失败：%s 内容与预期不一致" % p)
    pc = os.path.join(sb.copy, "game", "main.rpyc")
    if os.path.exists(pc):
        os.remove(pc)
    line = [i + 1 for i, s in enumerate(text.split(eol)) if s.strip() == "label _fw_bench:"][0]
    sb.log("已追加 bench 入口：main.rpy:%d" % line)
    return "main.rpy:%d" % line


def build_probe(shotdir, warp):
    return '''# -*- coding: utf-8 -*-
init python:
    import os
    import time

    _fw_dir = r"__SHOTDIR__"
    _fw_log = os.path.join(_fw_dir, "fw_log.txt")
    _fw = {"t0": None, "last": 0.0, "n": 0}

    def _fw_write(msg):
        try:
            with open(_fw_log, "a", encoding="utf-8") as f:
                f.write(msg + chr(10))
                f.flush()
        except Exception:
            pass

    def _fw_enter():
        # 模拟玩家按 Enter 推进一句。afm 快进会把台词框藏起来，
        # 而这段要验的正是「黑场里念白」的观感 ⇒ 必须让对话框出现。
        try:
            try:
                import pygame_sdl2 as pg
            except ImportError:
                import pygame as pg
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, unicode="\\r",
                                          mod=0, scancode=40, repeat=False))
            pg.event.post(pg.event.Event(pg.KEYUP, key=pg.K_RETURN,
                                          mod=0, scancode=40, repeat=False))
            return True
        except Exception as e:
            _fw_write("enter EXC %r" % (e,))
            return False

    def _fw_tick():
        if renpy.game.interface is None:
            return
        now = time.time()
        if _fw["t0"] is None:
            _fw["t0"] = now
            _fw["tick"] = now
            return
        if _fw.get("done"):
            return
        try:
            if renpy.get_screen("ending_screen") is not None:
                _fw["done"] = True
                _fw_write("STOP enter: ending_screen 已上屏")
                return
        except Exception:
            pass
        if now - _fw.get("tick", now) > 1.1:
            _fw["tick"] = now
            _fw_enter()

    def _fw_cb():
        if renpy.game.interface is None:
            return
        _fw_tick()
        now = time.time()
        if _fw["t0"] is None:
            _fw["t0"] = now
            return
        t = now - _fw["t0"]
        if t < 0.2 or _fw["n"] >= __MAX__:
            return
        if now - _fw["last"] < __INTERVAL__:
            return
        _fw["last"] = now
        n = _fw["n"]
        _fw["n"] = n + 1
        p = os.path.join(_fw_dir, "fw_%03d.png" % n)
        try:
            renpy.screenshot(p)
        except Exception as e:
            _fw_write("shot EXC %r" % (e,))
        try:
            said = getattr(renpy.store, "_last_say_what", None)
        except Exception:
            said = None
        try:
            scr = str(renpy.display.screen.current_screen())
        except Exception:
            scr = "?"
        try:
            _win = getattr(renpy.store, "_window", "NA")
            _scr_obj = renpy.get_screen("say")
            _say = _scr_obj is not None
            _glitch = getattr(renpy.store, "text_glitch_text", "NA")
            _disp = apply_metamorphosis(said or "")
            try:
                _scope = dict(_scr_obj.scope) if _scr_obj is not None else {}
                _what_in = _scope.get("what", "<no-what>")
            except Exception as e2:
                _what_in = "SCOPE-EXC %r" % (e2,)
            _cps = preferences.text_cps
        except Exception as e:
            _win = "EXC %r" % (e,)
            _say = "?"
            _glitch = "?"
            _disp = "?"
            _what_in = "?"
            _cps = "?"
        _fw_write("%03d t=%5.1f said=%r window=%r say=%r what_in=%r cps=%r glitch=%r"
                  % (n, t, said, _win, _say, _what_in, _cps, _glitch))

    config.periodic_callbacks.append(_fw_cb)
    _preferences.afm_enable = False
    _fw_write("### FW PROBE start warp=__WARP__")
'''.replace("__SHOTDIR__", shotdir).replace("__MAX__", str(MAX_SHOTS)) \
   .replace("__INTERVAL__", str(INTERVAL)).replace("__WARP__", warp)


def start_screen_grab(shotdir, interval=0.55):
    """另起一线程抓真实屏幕：renpy.screenshot() 出的图不含台词框，
    而这段要验的正是「黑场里念白」，必须拿到玩家真实所见。"""
    import threading
    from PIL import ImageGrab

    stop = {"v": False}

    def run():
        n = 0
        while not stop["v"]:
            try:
                ImageGrab.grab().save(os.path.join(shotdir, "scr_%03d.png" % n))
            except Exception:
                pass
            n += 1
            time.sleep(interval)

    th = threading.Thread(target=run)
    th.daemon = True
    th.start()
    return stop


def main():
    if os.path.isdir(SHOTDIR):
        shutil.rmtree(SHOTDIR, ignore_errors=True)
    os.makedirs(SHOTDIR)

    sb = ProbeSandbox("fw", timeout=TIMEOUT)
    sb.reset()
    sb.link_copy()
    warp = inject_bench(sb)
    sb.inject_probe(build_probe(SHOTDIR, warp))
    sb.lint()
    if not sb.lint_ok:
        print("lint 首跑异常（rc=%s），原样重试一次…" % (sb.lint_rc,))
        sb.lint()
    if not sb.lint_ok:
        print(sb.report())
        sb.clean()
        return 1

    env = dict(os.environ)
    log = os.path.join(HERE, "_fw_run.log")
    f = io.open(log, "wb")
    t0 = time.time()
    proc = subprocess.Popen([RENPY, sb.copy, "--warp", warp],
                            stdout=f, stderr=subprocess.STDOUT, env=env,
                            cwd=sb.copy)
    try:
        rc = proc.wait(timeout=TIMEOUT)
        timed_out = False
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
        rc = -1
        timed_out = True
    f.close()
    print("真机 rc=%s 用时 %.1fs 超时=%s" % (rc, time.time() - t0, timed_out))
    sb.clean()

    pngs = sorted(p for p in os.listdir(SHOTDIR) if p.endswith(".png"))
    print("截帧 %d 张" % len(pngs))
    lp = os.path.join(SHOTDIR, "fw_log.txt")
    if os.path.exists(lp):
        print(io.open(lp, encoding="utf-8").read()[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
