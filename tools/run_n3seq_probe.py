# -*- coding: utf-8 -*-
"""run_n3seq_probe.py —— N3 反对后整段走位·真机连拍（auto-forward + periodic 连拍）

为什么要这套写法：
    splashscreen 探针只能摆静态画面，渲染不了「台词＋pause＋scene 交替」的连续节奏。
    本脚本用 `--warp script/n3_vote.rpy:115` 直接进真实剧本（L115 = play_bg("n3_oppose_continue")，
    心跳在这里起），再开 Auto Forward 让每句台词自动前进，
    并由 config.periodic_callbacks 每 0.9 秒真机截一帧，
    同时把该帧的 music/sound/ambience/voice 通道写进日志 —— 用来回答「心跳起没起、起在哪个拍子」。

⛔ 只在临时副本里跑；真实项目零改动。
"""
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
ROOT = os.path.dirname(HERE)
SHOTDIR = os.path.join(HERE, "_n3seq_shots")
MAX_SHOTS = 260
INTERVAL = 0.9
TIMEOUT = 230


def inject_bench(sb, target="n3_oppose_continue"):
    """在副本 main.rpy 末尾追加一个顶层 bench label（直达 target label）。

    warp 只认「从 namemap 顶层 label 可达」的语句；n3_oppose_continue 要玩家先选「反对」
    才进得去，直接 warp 会报 Could not find a statement to warp to。
    main.rpy 顶层 label 可达（cg_bench_gold 的既有结论），故借它做入口。

    2026-11-07：参数化 target，让同一套截帧/音频监听逻辑能验任意段落
    （如一周目收束链 first_week_l4_outro）。默认值保持原行为（N3 反对后整段）。
    """
    p = os.path.join(sb.copy, "game", "main.rpy")
    raw = io.open(p, "rb").read()
    eol = "\r\n" if raw.count(b"\r\n") > 0 else "\n"
    text = raw.decode("utf-8")
    if "label _n3seq_bench:" in text:
        line = [i + 1 for i, s in enumerate(text.split(eol)) if s.strip() == "label _n3seq_bench:"][0]
        return "main.rpy:%d" % line
    if not text.endswith(eol):
        text += eol
    text += eol
    text += "# n3seq bench：探针副本专用入口（真实项目不加，additive-only）" + eol
    text += "label _n3seq_bench:" + eol
    text += "    $ _window_auto = True   # warp 不走 _init_window，补上 auto 窗口模式（否则整段没有对话框）" + eol
    if target == "n3_oppose_continue":
        text += '    $ add_clue("R08", title="译名破绽", text="她看不懂日语——不识日语者，不可能利用国名系列构思比拟。", category="R")' + eol
    text += "    jump %s" % target + eol
    with io.open(p, "wb") as f:
        f.write(text.encode("utf-8"))
    _wback = io.open(p, "rb").read()   # 写后自检：读回必须与预期一致（check_write_guard 判据）
    if _wback != text.encode("utf-8"):
        raise SystemExit("写后自检失败：%s 内容与预期不一致" % p)
    pc = os.path.join(sb.copy, "game", "main.rpyc")
    if os.path.exists(pc):
        os.remove(pc)
    line = [i + 1 for i, s in enumerate(text.split(eol)) if s.strip() == "label _n3seq_bench:"][0]
    sb.log("已追加 bench 入口：main.rpy:%d" % line)
    return "main.rpy:%d" % line


ROUTE_LABELS = {"look": "n3_errand_look",
                "police": "n3_errand_police",
                "go": "n3_errand_go"}


def inject_route(sb, route):
    """副本里把回响菜单换成「预设选路」，让三条分支各自能被自动推进验到。

    `call n3_errand_point`（n3_branch_errand.rpy:43）里的 menu 会卡住 Auto Forward，
    而 menu 本身给不出「指定选第几项」的接口。故只把 menu 那一段换成
    `$ n3_errand_path = "<route>"` + `jump n3_errand_<route>`：
    label 里的前两拍（pause 1.2 /「上楼之前——我可以停一下，也可以不停。」）原样保留，
    验的是三条分支的正文、背景与节拍；真实项目零改动。
    """
    p = os.path.join(sb.copy, "game", "script", "n3_branch_errand.rpy")
    text = io.open(p, encoding="utf-8").read()
    start_marker = '    menu:\n        "（先看一眼这间礼拜堂。）"'
    end_marker = "            jump n3_errand_go\n"
    start = text.find(start_marker)
    if start < 0:
        sb.log("⚠️ 未找到回响菜单，跳过选路注入")
        return False
    end = text.find(end_marker, start)
    if end < 0:
        sb.log("⚠️ 回响菜单结尾未匹配，跳过选路注入")
        return False
    new_block = ('    $ n3_errand_path = "%s"   # n3seq 探针：预设选路（副本专用，跳过菜单）\n'
                 '    jump %s\n') % (route, ROUTE_LABELS[route])
    text = text[:start] + new_block + text[end + len(end_marker):]
    with io.open(p, "wb") as f:
        f.write(text.encode("utf-8"))
    _wback = io.open(p, "rb").read()   # 写后自检：读回必须与预期一致（check_write_guard 判据）
    if _wback != text.encode("utf-8"):
        raise SystemExit("写后自检失败：%s 内容与预期不一致" % p)
    pc = p + "c"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("回响选路已预设为 %s（副本内跳过菜单）" % route)
    return True


def build_probe(shotdir, warp, max_shots=None, interval=None, afm=2.0, auto_retry=False):
    # 关 afm 时句子不会被自动推走，全靠定时 ENTER：门槛与强推间隔都要放宽，
    # 否则首句（黑场后的第一句）会在 t<3 的静默期里被推掉、只留下第二句。
    _t0_skip = 3.0 if afm > 0 else 1.2
    _kick_gap = 2.5 if afm > 0 else 4.5
    max_shots = MAX_SHOTS if max_shots is None else max_shots
    interval = INTERVAL if interval is None else interval
    return '''# -*- coding: utf-8 -*-
# _n3seq_probe.rpy —— 由 run_n3seq_probe.py 生成 · N3 走位连拍
init python:
    import os
    import time

    _seq_dir = r"__SHOTDIR__"
    _seq_log = os.path.join(_seq_dir, "seq_log.txt")
    _seq = {"t0": None, "last": 0.0, "n": 0, "said": None,
            "change": 0.0, "entert": 0.0}

    def _seq_write(msg):
        try:
            with open(_seq_log, "a", encoding="utf-8") as f:
                f.write(msg + chr(10))
                f.flush()
        except Exception:
            pass

    def _seq_audio():
        try:
            return "music=%s sound=%s amb=%s voice=%s" % (
                renpy.music.get_playing(channel="music"),
                renpy.sound.get_playing(),
                renpy.music.get_playing(channel="ambience"),
                renpy.music.get_playing(channel="voice"))
        except Exception as e:
            return "audio EXC %r" % (e,)

    def _seq_qm():
        # 底栏状态：qm=当前 quick_menu（应在本段为 False）、qmp=_qm_prev（进段前的原值，应为 True）。
        # 用于验 retry 二次进入时 _qm_prev 是否仍拿到「未被压过」的原值。
        try:
            return "qm=%r qmp=%r" % (
                getattr(renpy.store, "quick_menu", None),
                getattr(renpy.store, "_qm_prev", None))
        except Exception as e:
            return "qm EXC %r" % (e,)

    def _seq_panel_up():
        # 手账屏 notebook_3d_screen 是 modal True，只绑了 K_ESCAPE（call 场景走
        # Return()），Enter 在它上面没有任何绑定 ⇒ 只发 Enter 会永久卡在那一屏。
        # 故先判它在不在屏上，再决定发哪个键。
        try:
            return renpy.get_screen("notebook_3d_screen") is not None
        except Exception:
            return False

    def _seq_kick():
        # 只在卡住时补一次按键：手账在屏 → ESC 合上；其余 → Enter（过 menu 选项）。
        # 这是模拟玩家按键，不改剧本逻辑。
        try:
            try:
                import pygame_sdl2 as pg
            except ImportError:
                import pygame as pg
        except Exception as e:
            _seq_write("kick import EXC %r" % (e,))
            return False
        panel = _seq_panel_up()
        k = pg.K_ESCAPE if panel else pg.K_RETURN
        uni = "" if panel else "\\r"
        sc = 41 if panel else 40
        try:
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=k, unicode=uni,
                                        mod=0, scancode=sc, repeat=False))
            pg.event.post(pg.event.Event(pg.KEYUP, key=k,
                                        mod=0, scancode=sc, repeat=False))
            _seq_write("kick %s panel=%s" % ("ESC" if panel else "ENTER", panel))
            return True
        except Exception as e:
            _seq_write("kick EXC %r" % (e,))
            return False

    def _seq_cb():
        if renpy.game.interface is None:
            return
        now = time.time()
        if _seq["t0"] is None:
            _seq["t0"] = now
            return
        t = now - _seq["t0"]
        try:
            said = getattr(renpy.store, "_last_say_what", None)
        except Exception:
            said = None
        if said != _seq.get("said"):
            _seq["said"] = said
            _seq["change"] = now
        elif now - _seq.get("change", now) > __KICK_GAP__ and now - _seq.get("entert", 0) > __KICK_GAP__:
            _seq["entert"] = now
            _seq_kick()
        if t < __T0_SKIP__ or _seq["n"] >= __MAX__:
            return
        if now - _seq["last"] < __INTERVAL__:
            return
        _seq["last"] = now
        n = _seq["n"]
        _seq["n"] = n + 1
        p = os.path.join(_seq_dir, "seq_%03d.png" % n)
        try:
            renpy.screenshot(p)
        except Exception as e:
            _seq_write("shot EXC %r" % (e,))
        _seq_write("%03d t=%5.1f said=%r %s %s" % (n, t, said, _seq_audio(), _seq_qm()))

    config.periodic_callbacks.append(_seq_cb)

    # --auto-retry：探针不点 menu，所以「返回选择点」的二次进入以前验不了。
    # 这里只在副本里替换 renpy.call_screen（⛔ 不改正式脚本）：
    #   第 1 次 ending_screen → 返回 "retry"（等价玩家点「返回选择点」）
    #   第 2 次 ending_screen → 记录状态后返回 "hold"（走 full_restart，让进程自然收尾）
    # 两次的 qm/qmp 都会进 seq_log.txt，据此核对二次进入时底栏仍被压住、_qm_prev 未被污染。
    if __AUTO_RETRY__:
        _cs_orig = renpy.call_screen
        _cs_n = [0]

        def _cs_auto(name, *a, **kw):
            if name == "ending_screen":
                _cs_n[0] += 1
                _seq_write("AUTORETRY #%d call_screen(%s) %s" % (_cs_n[0], name, _seq_qm()))
                if _cs_n[0] == 1:
                    return "retry"
                _seq_write("AUTORETRY #%d -> hold (走 full_restart) %s" % (_cs_n[0], _seq_qm()))
                return "hold"
            return _cs_orig(name, *a, **kw)

        renpy.call_screen = _cs_auto

    # Auto Forward：台词显示完 2.0 秒自动前进（pause 语句本身的时长照常生效）
    # 2026-11-06：原 0.8s 太快，截帧几乎总落在「已推走、下一句未到」的空窗，对话框里看不到正文。
    # 2026-11-07：--afm 0 可关掉自动前进，用于验「黑场三句→闭幕」这类靠 pause 撑呼吸的段；
    #            关掉后靠 _seq_kick 的定时 ENTER 逐句推进（每句约停 2.5 秒）。
    _preferences.afm_enable = __AFM_ENABLE__
    _preferences.afm_time = __AFM_TIME__

    _seq_write("### SEQ PROBE start basedir=%s warp=__WARP__" % renpy.config.basedir)
'''.replace("__SHOTDIR__", shotdir).replace("__MAX__", str(MAX_SHOTS)) \
   .replace("__INTERVAL__", str(interval)).replace("__WARP__", warp) \
   .replace("__AFM_ENABLE__", "True" if afm > 0 else "False") \
   .replace("__AFM_TIME__", str(afm if afm > 0 else 2.0)) \
   .replace("__T0_SKIP__", str(_t0_skip)).replace("__KICK_GAP__", str(_kick_gap)) \
   .replace("__AUTO_RETRY__", "True" if auto_retry else "False")


def parse_args():
    import argparse
    ap = argparse.ArgumentParser(description="N3 反对后整段走位真机连拍")
    ap.add_argument("--route", choices=["look", "police", "go"], default="go",
                    help="回响分支选路（默认 go=不再停直接走）")
    ap.add_argument("--label", default="n3_oppose_continue",
                    help="起始 label（默认 n3_oppose_continue=反对后整段；传别的 label 即从该段起跑）")
    ap.add_argument("--shots-dir", default=None, help="截帧目录（默认 tools/_n3seq_shots）")
    ap.add_argument("--timeout", type=int, default=TIMEOUT, help="真机超时秒数")
    ap.add_argument("--max-shots", type=int, default=MAX_SHOTS, help="最大截帧数")
    ap.add_argument("--interval", type=float, default=INTERVAL, help="截帧间隔秒")
    ap.add_argument("--afm", type=float, default=2.0,
                    help="自动前进秒数；传 0 关闭（靠定时 ENTER 逐句推进，用于验 pause 撑出的呼吸）")
    ap.add_argument("--auto-retry", action="store_true",
                    help="验收束链 retry 二次进入：第 1 次返回选择点、第 2 次走 full_restart（只动副本）")
    return ap.parse_args()


def main():
    args = parse_args()
    shotdir = os.path.abspath(args.shots_dir) if args.shots_dir else SHOTDIR
    # ⛔ 必须绝对化：注入进 _n3seq_probe.rpy 的是这个字符串，而 Ren'Py 的工作目录是副本根，
    #   相对路径会被解析到副本里 ⇒ 截帧全部静默失败（实测「--shots-dir tools/_n3seq_look」得到 0 张）。
    if os.path.isdir(shotdir):
        shutil.rmtree(shotdir, ignore_errors=True)
    os.makedirs(shotdir)

    sb = ProbeSandbox("n3seq", timeout=args.timeout)
    sb.reset()
    sb.link_copy()
    sb.inject_probe(build_probe(shotdir, "main.rpy:0", args.max_shots, args.interval, args.afm, args.auto_retry))
    if ":" in args.label:
        # 直接 warp 到 file:line（该语句须在顶层 label 之下，Ren'Py warp 自会定位所属 label）。
        # 2026-11-07：经 bench label `jump` 进 epilogue 的收束链会 0xC0000005（连崩 3 次，
        # 同环境同参数的 n3_oppose_continue 入口正常 ⇒ 与环境无关），改用行号直达绕开。
        warp = args.label
        sb.log("直接 warp：%s" % warp)
    else:
        warp = inject_bench(sb, args.label)
        if args.label == "n3_oppose_continue":
            inject_route(sb, args.route)   # 只有 N3 段需要跳过回响菜单
    sb.inject_probe(build_probe(shotdir, warp, args.max_shots, args.interval, args.afm, args.auto_retry))
    sb.lint()
    if not sb.lint_ok:
        # 已知环境层偶发：起步阶段 0xC0000005、报告 0 字符（同 tools/check_lint.py 改动点 D 的处置）
        print("lint 首跑异常（rc=%s ok=%s），原样重试一次…" % (sb.lint_rc, sb.lint_ok))
        sb.lint()
    if not sb.lint_ok:
        print(sb.report())
        return 1

    env = dict(os.environ)
    env["RENPY_SKIP_SPLASHSCREEN"] = "1"
    # label 可能形如 script/xxx.rpy:557，⛔ 不能直接拼进文件名（含 / 与 : 会写不出日志）
    safe = args.label.replace("\\", "_").replace("/", "_").replace(":", "_")
    log = os.path.join(HERE, "_n3seq_run_%s.log" % safe)
    f = io.open(log, "wb")
    t0 = time.time()
    proc = subprocess.Popen([RENPY, sb.copy, "--warp", warp],
                            stdout=f, stderr=subprocess.STDOUT, env=env,
                            cwd=sb.copy)
    try:
        rc = proc.wait(timeout=args.timeout)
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
    shots = sorted(os.listdir(shotdir)) if os.path.isdir(shotdir) else []
    pngs = [s for s in shots if s.endswith(".png")]
    print("截帧 %d 张；日志 %s" % (len(pngs), os.path.join(shotdir, "seq_log.txt")))
    lpath = os.path.join(shotdir, "seq_log.txt")
    if os.path.exists(lpath):
        txt = io.open(lpath, encoding="utf-8").read()
        print(txt[:4000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
