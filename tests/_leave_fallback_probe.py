# -*- coding: utf-8 -*-
"""勘验屏「提前离开→静默补齐」真机探针（2026-11-16 · 乙方案）

验的是运行时行为，不是静态字符串：
  ① 离开路径：`investigation_collected` 只有 H18 时走 start_investigation 的返回后兜底
     ⇒ H16/H18/H19 全齐；**不播** investigate_done、**不弹** acquired_toast、
     **不置** investigation_finishing、**不推进** P2-A 仪式 step。
  ② 读档迁移：旧档无 `investigation_left_ready` ⇒ 兼容全补；已离开标记 True ⇒ 补齐；
     中途存档标记 False ⇒ 不补（保留剩余搜证）。两者都零音效/零 toast/仪式 step 不动。
  ③ 地图卡口径：所有有 required 的卡都改用 `investigation_required_all('<site>')`；
     只有 H18 时该函数为 False，三条齐才 True；free_mode 现场恒 False。
  ④ 旧表达式 fail-open 防线：`_eval_investigation_condition` 的命名空间里
     `investigation_required_all` 可用，不会被当成未知名而返回 True。
  ⑤ skip/auto 分支：自动收集同样走 silent/defer_finish/record_ritual=False，
     不播完成音、不弹 toast、不记仪式，且离开标记置 True。

⛔ 只在链接副本里跑（assets 硬链接、代码真拷贝），跑完 clean()。
用法：python tests/_leave_fallback_probe.py ｜ 或经门禁器 python tools/check_leave_fallback_probe.py
结果：tools/_leavefallback_probe_result.txt（脚手架自清）
退出码：0＝硬断言全过；1＝有断言不过；3＝环境不满足（缺 Ren'Py SDK / 副本建链失败）。
"""
import ast
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
sys.path.insert(0, TOOLS)
from probe_scaffold import ProbeSandbox  # noqa: E402

RESULT_PATH = os.path.join(TOOLS, "_leavefallback_probe_result.txt")
RESULT = RESULT_PATH.replace("\\", "\\\\")
LOAD_RESULT_PATH = os.path.join(TOOLS, "_leavefallback_load_result.txt")
LOAD_RESULT = LOAD_RESULT_PATH.replace("\\", "\\\\")
SAVE_MARKER_DIR = TOOLS.replace("\\", "\\\\")

PROBE_RPY = r'''
default probe_sfx = []
default probe_screens = []
default probe_trans = []

init 1900 python:
    def _leave_load_probe_check():
        """真实 save→load 后由 after_load 钩子调用：断言标记在回滚语义下保留。"""
        out = []
        def P(k, v):
            out.append("%s=%r" % (k, v))
        case = os.environ.get("YYZA_LOAD_CASE", "left")
        P("LOAD_CASE", case)
        P("LOAD_READY", store.investigation_left_ready)
        P("LOAD_HELLGATE_LEFT", store.investigation_left.get("hellgate"))
        P("LOAD_HELLGATE_COLLECTED", sorted(store.investigation_collected.get("hellgate", set())))
        P("LOAD_ITO_LEFT", store.investigation_left.get("ito_room"))
        P("LOAD_ITO_COLLECTED", sorted(store.investigation_collected.get("ito_room", set())))
        P("LOAD_SFX", list(store.probe_sfx))
        P("LOAD_TOAST", [s for s in store.probe_screens if s == "acquired_toast"])
        P("LOAD_TRANS", list(store.probe_trans))
        P("LOAD_RITUAL_STEP", store.hellgate_ritual_step)
        with open(r"__LOAD_RESULT_PATH__", "w", encoding="utf-8") as _f:
            _f.write("\n".join(out))
        renpy.jump("_leave_load_probe_done")

    def _leave_load_probe_pre():
        """真读档后、补齐前挂捕获钩子（此时不能把假函数写进存档）。"""
        def _fs(*a, **k):
            store.probe_sfx.append(list(a))
        def _fsh(name, *a, **k):
            store.probe_screens.append(name)
        def _ftr(*a, **k):
            store.probe_trans.append(list(a))
        store.play_ui_sfx = _fs
        renpy.show_screen = _fsh
        renpy.transition = _ftr

    def _leave_fallback_probe():
        out = []
        def P(k, v):
            out.append("%s=%r" % (k, v))

        # ---------- 环境快照（跑完恢复） ----------
        _orig = {
            "sfx": store.play_ui_sfx,
            "show": renpy.show_screen,
            "trans": renpy.transition,
            "call": renpy.call_screen,
            "reset": store.reset_investigation,
            "cfg_skip": getattr(config, "skipping", None),
            "pref_skip": getattr(preferences, "skip_unseen", None),
        }
        _sfx = store.probe_sfx = []
        _screens = store.probe_screens = []
        _trans = store.probe_trans = []

        def _fake_sfx(*a, **k):
            _sfx.append(list(a))

        def _fake_show(name, *a, **k):
            _screens.append(name)

        def _fake_trans(*a, **k):
            _trans.append(list(a))

        store.play_ui_sfx = _fake_sfx
        renpy.show_screen = _fake_show
        renpy.transition = _fake_trans
        renpy.call_screen = lambda *a, **k: None
        # ⚠️ 探针环境可能带着 skipping；若真，start_investigation 会走 skip/auto 的
        #    全自动收集分支（不经 call_screen），测不到「离开后兜底」。显式关掉。
        config.skipping = None
        preferences.skip_unseen = False

        try:
            # ---------- ① 离开路径 ----------
            store.investigation_collected = {"hellgate": set(["H18"])}
            store.investigation_finishing = {}
            store.collected = []
            store.clue_order = []
            store.clue_meta = {}
            store.hellgate_ritual_step = 0
            store.hellgate_ritual_done = False
            _sfx[:] = []
            _screens[:] = []
            _trans[:] = []
            # reset 会清空 collected；探针要模拟「进场后点了 H18、然后点离开」
            store.reset_investigation = lambda site_id: None
            start_investigation("hellgate")
            P("LEAVE_COLLECTED", sorted(store.investigation_collected.get("hellgate", set())))
            P("LEAVE_SFX", list(_sfx))
            P("LEAVE_TOAST", [s for s in _screens if s == "acquired_toast"])
            P("LEAVE_TRANS", list(_trans))
            P("LEAVE_FINISHING", store.investigation_finishing.get("hellgate"))
            P("LEAVE_RITUAL_STEP", store.hellgate_ritual_step)

            # ---------- ② 读档迁移（三种标记态） ----------
            def _reset_collect():
                store.collected = []
                store.clue_order = []
                store.clue_meta = {}
                store.hellgate_ritual_step = 0
                store.hellgate_ritual_done = False
                _sfx[:] = []
                _screens[:] = []
                _trans[:] = []

            # ②a 旧档：无 investigation_left_ready ⇒ 兼容旧行为，全补并回写标记
            store.investigation_collected = {"hellgate": set(["H18"])}
            store.investigation_left = {}
            store.investigation_left_ready = False
            _reset_collect()
            _backfill_visited_required()
            P("BACKFILL_COLLECTED", sorted(store.investigation_collected.get("hellgate", set())))
            P("BACKFILL_SFX", list(_sfx))
            P("BACKFILL_TOAST", [s for s in _screens if s == "acquired_toast"])
            P("BACKFILL_TRANS", list(_trans))
            P("BACKFILL_RITUAL_STEP", store.hellgate_ritual_step)
            P("BACKFILL_READY", store.investigation_left_ready)
            P("BACKFILL_LEFT", store.investigation_left.get("hellgate"))

            # ②b 已离开：标记 True ⇒ 补齐
            store.investigation_collected = {"hellgate": set(["H18"])}
            store.investigation_left = {"hellgate": True}
            store.investigation_left_ready = True
            _reset_collect()
            _backfill_visited_required()
            P("LEFT_COLLECTED", sorted(store.investigation_collected.get("hellgate", set())))
            P("LEFT_SFX", list(_sfx))
            P("LEFT_TOAST", [s for s in _screens if s == "acquired_toast"])
            P("LEFT_TRANS", list(_trans))
            P("LEFT_RITUAL_STEP", store.hellgate_ritual_step)

            # ②c 中途存档：标记 False ⇒ 不补，保留剩余搜证
            store.investigation_collected = {"hellgate": set(["H18"])}
            store.investigation_left = {"hellgate": False}
            store.investigation_left_ready = True
            _reset_collect()
            _backfill_visited_required()
            P("MID_COLLECTED", sorted(store.investigation_collected.get("hellgate", set())))
            P("MID_SFX", list(_sfx))
            P("MID_TOAST", [s for s in _screens if s == "acquired_toast"])
            P("MID_TRANS", list(_trans))

            # ---------- ③ 地图卡口径 ----------
            _expect = {"hellgate": "hellgate", "ito_room": "ito_room",
                       "hisae_room": "hisae_room", "storage_room": "storage"}
            _bad = []
            for _day, _cards in INVESTIGATION_MAP.items():
                for _c in _cards:
                    _sid = _c.get("id")
                    if _sid in _expect:
                        _want = "investigation_required_all('%s')" % _expect[_sid]
                        if _want not in (_c.get("complete_check") or ""):
                            _bad.append([_day, _sid, _c.get("complete_check")])
            P("MAP_BAD", _bad)

            # ---------- ④ 判定函数 + eval 命名空间 ----------
            store.investigation_collected = {"hellgate": set(["H18"])}
            P("REQ18", investigation_required_all("hellgate"))
            P("EVAL18", _eval_investigation_condition("investigation_required_all('hellgate')"))
            store.investigation_collected = {"hellgate": set(["H16", "H18", "H19"])}
            P("REQALL", investigation_required_all("hellgate"))
            P("EVALALL", _eval_investigation_condition("investigation_required_all('hellgate')"))
            P("REQ_FREE", investigation_required_all("ossuary"))

            # ---------- ⑤ free_mode 现场不动 ----------
            store.investigation_collected = {"ossuary": set()}
            _collect_missing_required("ossuary")
            P("FREE_STILL_EMPTY", not store.investigation_collected["ossuary"])

            # ---------- ⑥ skip/auto 分支静默（与正常离开同口径） ----------
            store.reset_investigation = _orig["reset"]
            store.investigation_collected = {}
            store.investigation_left = {}
            store.investigation_left_ready = False
            _reset_collect()
            config.skipping = "fast"
            start_investigation("hellgate")
            config.skipping = None
            P("SKIP_COLLECTED", sorted(store.investigation_collected.get("hellgate", set())))
            P("SKIP_SFX", list(_sfx))
            P("SKIP_TOAST", [s for s in _screens if s == "acquired_toast"])
            P("SKIP_TRANS", list(_trans))
            P("SKIP_RITUAL_STEP", store.hellgate_ritual_step)
            P("SKIP_LEFT", store.investigation_left.get("hellgate"))
        finally:
            store.play_ui_sfx = _orig["sfx"]
            renpy.show_screen = _orig["show"]
            renpy.transition = _orig["trans"]
            renpy.call_screen = _orig["call"]
            store.reset_investigation = _orig["reset"]
            config.skipping = _orig["cfg_skip"]
            preferences.skip_unseen = _orig["pref_skip"]

        return out

label _leavefallback_probe_entry:
    $ _bc = open(os.path.join(renpy.config.basedir, "_leavefallback_breadcrumb.txt"), "w", encoding="utf-8"); _bc.write("ENTERED"); _bc.close()
    python:
        _res = _leave_fallback_probe()
        with open(r"__RESULT_PATH__", "w", encoding="utf-8") as _f:
            _f.write("\n".join(_res) if _res else "NO_OUT")
    $ renpy.quit()

label _leave_load_probe_done:
    $ renpy.quit()
'''.replace("__RESULT_PATH__", RESULT).replace("__LOAD_RESULT_PATH__", LOAD_RESULT)


def inject_splash_gate(sb):
    """挂进 `label splashscreen`（本仓唯一 boot 期确定执行的入口，同 _hc_click_probe）。"""
    cand = [os.path.join(sb.copy, "game", "_voice_probe.rpy")]
    cand += [os.path.join(sb.copy, "game", f) for f in os.listdir(os.path.join(sb.copy, "game"))
             if f.endswith(".rpy")]
    target = None
    for c in cand:
        if os.path.exists(c) and "label splashscreen:" in open(c, encoding="utf-8", errors="replace").read():
            target = c
            break
    if not target:
        raise RuntimeError("副本里找不到 label splashscreen")
    raw = open(target, "rb").read()
    t = raw.decode("utf-8")
    if "YYZA_LEAVE_FALLBACK_PROBE" in t:
        sb.log("splashscreen 门控已存在")
        return target
    NL = chr(10)
    gate = '    if os.environ.get("YYZA_LEAVE_FALLBACK_PROBE") == "1":' + NL + '        jump _leavefallback_probe_entry' + NL
    t = t.replace('label splashscreen:' + NL, 'label splashscreen:' + NL + gate, 1)
    open(target, "wb").write(t.encode("utf-8"))
    pc = os.path.splitext(target)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("已在 %s 的 label splashscreen 注入门控" % os.path.basename(target))
    return target


def inject_after_load_hook(sb):
    """在 `label after_load` 的补齐行后挂探针钩子（只在 env=1 时执行）。"""
    target = os.path.join(sb.copy, "game", "systems", "player_behavior.rpy")
    raw = open(target, "rb").read()
    t = raw.decode("utf-8")
    if "YYZA_LOAD_PROBE_HOOK" in t:
        sb.log("after_load 钩子已存在")
        return target
    anchor = "    $ _backfill_visited_required()"
    if t.count(anchor) != 1:
        raise RuntimeError("after_load 锚点命中 %d 次（应为 1）" % t.count(anchor))
    NL = "\r\n" if b"\r\n" in raw else "\n"
    pre = (NL + "    # YYZA_LOAD_PROBE_HOOK_PRE" + NL +
           '    if os.environ.get("YYZA_LOAD_PROBE") == "1":' + NL +
           "        $ _leave_load_probe_pre()")
    post = (NL + "    # YYZA_LOAD_PROBE_HOOK" + NL +
            '    if os.environ.get("YYZA_LOAD_PROBE") == "1":' + NL +
            "        $ _leave_load_probe_check()")
    t = t.replace(anchor, pre + NL + anchor + post, 1)
    open(target, "wb").write(t.encode("utf-8"))
    pc = os.path.splitext(target)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("已在 after_load 补行后注入真实读档钩子")
    return target


def inject_start_load_hook(sb):
    """在副本 `label start:` 首行挂存档/读档钩子；⛔ 只改沙箱，⛔ 不碰真项目。"""
    target = os.path.join(sb.copy, "game", "main.rpy")
    raw = open(target, "rb").read()
    t = raw.decode("utf-8")
    if "YYZA_START_PROBE_HOOK" in t:
        sb.log("start 存档/读档钩子已存在")
        return target
    anchor = "label start:"
    if t.count(anchor) != 1:
        raise RuntimeError("main.rpy 的 label start 命中 %d 次" % t.count(anchor))
    NL = "\r\n" if b"\r\n" in raw else "\n"
    hook = (NL + "    # YYZA_START_PROBE_HOOK" + NL +
            '    if os.environ.get("YYZA_SAVE_ONLY") == "1":' + NL +
            '        $ store.investigation_collected = {}' + NL +
            '        $ store.investigation_left = {}' + NL +
            '        $ store.investigation_left_ready = False' + NL +
            '        $ store.investigation_finishing = {}' + NL +
            '        $ store.collected = []' + NL +
            '        $ store.clue_order = []' + NL +
            '        $ store.clue_meta = {}' + NL +
            '        $ store.hellgate_ritual_step = 0' + NL +
            '        $ store.hellgate_ritual_done = False' + NL +
            '        $ store.probe_sfx = []' + NL +
            '        $ store.probe_screens = []' + NL +
            '        $ store.probe_trans = []' + NL +
            '        if os.environ.get("YYZA_SAVE_CASE", "left") == "left":' + NL +
            '            $ store.investigation_collected = {"hellgate": set(["H18"])}' + NL +
            '            $ store.investigation_left = {"hellgate": True}' + NL +
            '            $ store.investigation_left_ready = True' + NL +
            '        elif os.environ.get("YYZA_SAVE_CASE", "left") == "mid":' + NL +
            '            $ store.investigation_collected = {"hellgate": set(["H18"])}' + NL +
            '            $ store.investigation_left = {"hellgate": False}' + NL +
            '            $ store.investigation_left_ready = True' + NL +
            '        elif os.environ.get("YYZA_SAVE_CASE", "left") == "legacy":' + NL +
            '            $ store.investigation_collected = {"hellgate": set(["H18"])}' + NL +
            '            $ store.investigation_left = {}' + NL +
            '            $ store.investigation_left_ready = False' + NL +
            '        elif os.environ.get("YYZA_SAVE_CASE", "left") == "multi":' + NL +
            '            $ store.investigation_collected = {"hellgate": set(["H18"]), "ito_room": set()}' + NL +
            '            $ store.investigation_left = {"hellgate": False, "ito_room": True}' + NL +
            '            $ store.investigation_left_ready = True' + NL +
            '        $ renpy.checkpoint()' + NL +
            '        $ renpy.save("leave_probe_slot_" + os.environ.get("YYZA_SAVE_CASE", "left"))' + NL +
            '        $ open(os.path.join(r"' + SAVE_MARKER_DIR + '", "_leavefallback_save_marker_" + os.environ.get("YYZA_SAVE_CASE", "left") + ".txt"), "w", encoding="utf-8").write("OK")' + NL +
            '        $ renpy.quit()' + NL +
            '    if os.environ.get("YYZA_LOAD_ONLY") == "1":' + NL +
            '        $ renpy.load("leave_probe_slot_" + os.environ.get("YYZA_LOAD_CASE", "left"))')
    t = t.replace(anchor, anchor + hook, 1)
    open(target, "wb").write(t.encode("utf-8"))
    pc = os.path.splitext(target)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("已在 start 首行注入存档/读档钩子（仅沙箱）")
    return target


def _kv(lines):
    kv = {}
    for ln in lines or []:
        if "=" not in ln:
            continue
        k, _, v = ln.partition("=")
        kv[k.strip()] = v.strip()
        try:
            kv[k.strip()] = ast.literal_eval(v.strip())
        except Exception:
            pass
    return kv


def run_probe():
    sb = ProbeSandbox("leavefallback", keep=bool(os.environ.get("YYZA_KEEP_PROBE")))
    lines = None
    fp_diff = None
    try:
        try:
            # 🔴 硬链接模式安全网（判据 35is）：跑前/跑后各取一次资产指纹
            sb.fp_snapshot("before")
            sb.link_copy()
        except Exception as e:
            print("ENV: 副本建链失败：%r" % (e,))
            return 3
        # 🔴 沙箱把仓库里的 .rpyc 也真拷贝；本仓 lint 生成的 .rpyc 比源码新，
        #   Ren'Py 会直接加载旧字节码（实测：silent/defer_finish 全走默认值）。
        #   ⇒ 删掉受验文件的 .rpyc，强制按当前源码重编译。
        for _rel in ("game/systems/flags.rpyc", "game/systems/player_behavior.rpyc",
                     "game/data/investigation_map.rpyc"):
            _p = os.path.join(sb.copy, _rel.replace("/", os.sep))
            if os.path.exists(_p):
                os.remove(_p)
        sb.inject_probe(PROBE_RPY)
        inject_splash_gate(sb)
        inject_after_load_hook(sb)
        inject_start_load_hook(sb)
        sb.lint()
        _cases = ("left", "mid", "legacy", "multi")

        def _run_until(result_path, env, attempts=2):
            """0xC0000005 偶发在沙箱已知；以结果文件为准重试，⛔ 不把单次崩溃当 PASS。"""
            for _ in range(attempts):
                if os.path.exists(result_path):
                    os.remove(result_path)
                sb.run(env=env, timeout=90)
                if os.path.exists(result_path):
                    return True
                # 0xC0000005 常发生在 GPU 初始化；留 1s 让上一进程释放再重试
                time.sleep(1)
            return False

        # 第一次：主探针 → 落盘 → 退出（不存档）
        _run_until(RESULT_PATH, {"YYZA_LEAVE_FALLBACK_PROBE": "1"}, 4)
        # 第二次起：逐场景写槽位（每个进程只在 start 首行造一种态，避免 checkpoint 丢状态）
        for _case in _cases:
            _run_until(os.path.join(TOOLS, "_leavefallback_save_marker_%s.txt" % _case),
                       {"YYZA_SAVE_ONLY": "1", "YYZA_SAVE_CASE": _case,
                        "RENPY_SKIP_MAIN_MENU": "1"}, 4)
        # 第三次起：逐槽位真读档；每次先删结果文件，避免读回上一次的旧输出
        load_kvs = {}
        for _case in _cases:
            _run_until(LOAD_RESULT_PATH, {"YYZA_LOAD_ONLY": "1", "YYZA_LOAD_PROBE": "1",
                                          "YYZA_LOAD_CASE": _case,
                                          "RENPY_SKIP_MAIN_MENU": "1"}, 4)
            _lines = []
            if os.path.exists(LOAD_RESULT_PATH):
                _lines = open(LOAD_RESULT_PATH, encoding="utf-8").read().splitlines()
            load_kvs[_case] = _kv(_lines)
        for _case in _cases:
            _v = load_kvs.get(_case, {})
            print("LOAD[%s] READY=%r HELL_LEFT=%r HELL_COLLECTED=%r ITO_LEFT=%r ITO_COLLECTED=%r SFX=%r TOAST=%r TRANS=%r RITUAL=%r" % (
                _case, _v.get("LOAD_READY"), _v.get("LOAD_HELLGATE_LEFT"),
                _v.get("LOAD_HELLGATE_COLLECTED"), _v.get("LOAD_ITO_LEFT"),
                _v.get("LOAD_ITO_COLLECTED"), _v.get("LOAD_SFX"),
                _v.get("LOAD_TOAST"), _v.get("LOAD_TRANS"), _v.get("LOAD_RITUAL_STEP")))
        sb.fp_snapshot("after")
        fp_diff = sb.fp_compare()
    finally:
        print("---- 探针输出 ----")
        lines = sb.read_result(max_lines=60)
        print("\n".join(lines) if lines else "!! 无结果")
        print("---- 脚手架报告 ----")
        try:
            print(sb.report())
        except Exception as e:
            print("report 失败:", repr(e))
        if not os.environ.get("YYZA_KEEP_PROBE"):
            sb.clean()

    if not lines:
        print("RESULT: FAIL（无结果文件：探针没跑到写出点，先看脚手架报告）")
        return 1

    kv = _kv(lines)
    problems = []
    checks = [0]

    def need(cond, msg):
        checks[0] += 1
        if not cond:
            problems.append(msg)

    _all3 = ["H16", "H18", "H19"]
    need(kv.get("LEAVE_COLLECTED") == _all3, "①离开未补齐：%r" % (kv.get("LEAVE_COLLECTED"),))
    need(kv.get("LEAVE_SFX") == [], "①离开补播放了音效：%r" % (kv.get("LEAVE_SFX"),))
    need(kv.get("LEAVE_TOAST") == [], "①离开补弹了「＋手帐」：%r" % (kv.get("LEAVE_TOAST"),))
    need(kv.get("LEAVE_TRANS") == [], "①离开补触发了过渡：%r" % (kv.get("LEAVE_TRANS"),))
    need(kv.get("LEAVE_FINISHING") in (None, False), "①离开后置了 finishing：%r" % (kv.get("LEAVE_FINISHING"),))
    need(kv.get("LEAVE_RITUAL_STEP") == 0, "①离开改写了仪式 step：%r" % (kv.get("LEAVE_RITUAL_STEP"),))

    need(kv.get("BACKFILL_COLLECTED") == _all3, "②旧档未补齐：%r" % (kv.get("BACKFILL_COLLECTED"),))
    need(kv.get("BACKFILL_SFX") == [], "②旧档补播放了音效：%r" % (kv.get("BACKFILL_SFX"),))
    need(kv.get("BACKFILL_TOAST") == [], "②旧档补弹了「＋手帐」：%r" % (kv.get("BACKFILL_TOAST"),))
    need(kv.get("BACKFILL_TRANS") == [], "②旧档补触发了过渡：%r" % (kv.get("BACKFILL_TRANS"),))
    need(kv.get("BACKFILL_RITUAL_STEP") == 0, "②旧档改写了仪式 step：%r" % (kv.get("BACKFILL_RITUAL_STEP"),))
    need(kv.get("BACKFILL_READY") is True, "②旧档未回写 left_ready：%r" % (kv.get("BACKFILL_READY"),))
    need(kv.get("BACKFILL_LEFT") is True, "②旧档未回写 left=True：%r" % (kv.get("BACKFILL_LEFT"),))

    need(kv.get("LEFT_COLLECTED") == _all3, "②已离开现场未补齐：%r" % (kv.get("LEFT_COLLECTED"),))
    need(kv.get("LEFT_SFX") == [], "②已离开补播放了音效：%r" % (kv.get("LEFT_SFX"),))
    need(kv.get("LEFT_TOAST") == [], "②已离开补弹了「＋手帐」：%r" % (kv.get("LEFT_TOAST"),))
    need(kv.get("LEFT_TRANS") == [], "②已离开补触发了过渡：%r" % (kv.get("LEFT_TRANS"),))
    need(kv.get("LEFT_RITUAL_STEP") == 0, "②已离开改写了仪式 step：%r" % (kv.get("LEFT_RITUAL_STEP"),))

    need(kv.get("MID_COLLECTED") == ["H18"], "②中途存档被补满（吞掉剩余搜证）：%r" % (kv.get("MID_COLLECTED"),))
    need(kv.get("MID_SFX") == [], "②中途存档补播放了音效：%r" % (kv.get("MID_SFX"),))
    need(kv.get("MID_TOAST") == [], "②中途存档补弹了「＋手帐」：%r" % (kv.get("MID_TOAST"),))
    need(kv.get("MID_TRANS") == [], "②中途存档补触发了过渡：%r" % (kv.get("MID_TRANS"),))

    need(kv.get("MAP_BAD") == [], "③仍有卡用单线索判定：%r" % (kv.get("MAP_BAD"),))
    need(kv.get("REQ18") is False, "④只有 H18 时不应判全收：%r" % (kv.get("REQ18"),))
    need(kv.get("EVAL18") is False, "④eval 对只有 H18 应 False（防 fail-open）：%r" % (kv.get("EVAL18"),))
    need(kv.get("REQALL") is True, "④三条齐应判全收：%r" % (kv.get("REQALL"),))
    need(kv.get("EVALALL") is True, "④eval 对三条齐应 True：%r" % (kv.get("EVALALL"),))
    need(kv.get("REQ_FREE") is False, "④free_mode 现场不应判已调查：%r" % (kv.get("REQ_FREE"),))
    need(kv.get("FREE_STILL_EMPTY") is True, "⑤free_mode 现场被补收了：%r" % (kv.get("FREE_STILL_EMPTY"),))

    need(kv.get("SKIP_COLLECTED") == _all3, "⑥skip/auto 未收集全：%r" % (kv.get("SKIP_COLLECTED"),))
    need(kv.get("SKIP_SFX") == [], "⑥skip/auto 播放了完成音：%r" % (kv.get("SKIP_SFX"),))
    need(kv.get("SKIP_TOAST") == [], "⑥skip/auto 弹了「＋手帐」：%r" % (kv.get("SKIP_TOAST"),))
    need(kv.get("SKIP_TRANS") == [], "⑥skip/auto 触发了过渡：%r" % (kv.get("SKIP_TRANS"),))
    need(kv.get("SKIP_RITUAL_STEP") == 0, "⑥skip/auto 改写了仪式 step：%r" % (kv.get("SKIP_RITUAL_STEP"),))
    need(kv.get("SKIP_LEFT") is True, "⑥skip/auto 未置离开标记：%r" % (kv.get("SKIP_LEFT"),))

    _lv = load_kvs.get("left", {})
    need(_lv.get("LOAD_CASE") == "left", "⑦真实读档[已离开] 场景标记错：%r" % (_lv.get("LOAD_CASE"),))
    need(_lv.get("LOAD_HELLGATE_LEFT") is True, "⑦真实读档[已离开] left 标记丢失：%r" % (_lv.get("LOAD_HELLGATE_LEFT"),))
    need(_lv.get("LOAD_HELLGATE_COLLECTED") == _all3, "⑦真实读档[已离开] 未补齐：%r" % (_lv.get("LOAD_HELLGATE_COLLECTED"),))
    need(_lv.get("LOAD_READY") is True, "⑦真实读档[已离开] left_ready 丢失：%r" % (_lv.get("LOAD_READY"),))
    need(_lv.get("LOAD_SFX") == [], "⑦真实读档[已离开] 播放了音效：%r" % (_lv.get("LOAD_SFX"),))
    need(_lv.get("LOAD_TOAST") == [], "⑦真实读档[已离开] 弹了「＋手帐」：%r" % (_lv.get("LOAD_TOAST"),))
    need(_lv.get("LOAD_TRANS") == [], "⑦真实读档[已离开] 触发了过渡：%r" % (_lv.get("LOAD_TRANS"),))
    need(_lv.get("LOAD_RITUAL_STEP") == 0, "⑦真实读档[已离开] 改写了仪式 step：%r" % (_lv.get("LOAD_RITUAL_STEP"),))

    _mid = load_kvs.get("mid", {})
    need(_mid.get("LOAD_CASE") == "mid", "⑦真实读档[中途] 场景标记错：%r" % (_mid.get("LOAD_CASE"),))
    need(_mid.get("LOAD_HELLGATE_LEFT") is False, "⑦真实读档[中途] left 被改成 True：%r" % (_mid.get("LOAD_HELLGATE_LEFT"),))
    need(_mid.get("LOAD_HELLGATE_COLLECTED") == ["H18"], "⑦真实读档[中途] 被补满（吞掉剩余搜证）：%r" % (_mid.get("LOAD_HELLGATE_COLLECTED"),))
    need(_mid.get("LOAD_READY") is True, "⑦真实读档[中途] left_ready 丢失：%r" % (_mid.get("LOAD_READY"),))
    need(_mid.get("LOAD_SFX") == [], "⑦真实读档[中途] 播放了音效：%r" % (_mid.get("LOAD_SFX"),))
    need(_mid.get("LOAD_TOAST") == [], "⑦真实读档[中途] 弹了「＋手帐」：%r" % (_mid.get("LOAD_TOAST"),))
    need(_mid.get("LOAD_TRANS") == [], "⑦真实读档[中途] 触发了过渡：%r" % (_mid.get("LOAD_TRANS"),))
    need(_mid.get("LOAD_RITUAL_STEP") == 0, "⑦真实读档[中途] 改写了仪式 step：%r" % (_mid.get("LOAD_RITUAL_STEP"),))

    _leg = load_kvs.get("legacy", {})
    need(_leg.get("LOAD_CASE") == "legacy", "⑦真实读档[旧档] 场景标记错：%r" % (_leg.get("LOAD_CASE"),))
    need(_leg.get("LOAD_HELLGATE_LEFT") is True, "⑦真实读档[旧档] 未回写 left=True：%r" % (_leg.get("LOAD_HELLGATE_LEFT"),))
    need(_leg.get("LOAD_HELLGATE_COLLECTED") == _all3, "⑦真实读档[旧档] 未补齐：%r" % (_leg.get("LOAD_HELLGATE_COLLECTED"),))
    need(_leg.get("LOAD_READY") is True, "⑦真实读档[旧档] 未回写 left_ready：%r" % (_leg.get("LOAD_READY"),))
    need(_leg.get("LOAD_SFX") == [], "⑦真实读档[旧档] 播放了音效：%r" % (_leg.get("LOAD_SFX"),))
    need(_leg.get("LOAD_TOAST") == [], "⑦真实读档[旧档] 弹了「＋手帐」：%r" % (_leg.get("LOAD_TOAST"),))
    need(_leg.get("LOAD_TRANS") == [], "⑦真实读档[旧档] 触发了过渡：%r" % (_leg.get("LOAD_TRANS"),))
    need(_leg.get("LOAD_RITUAL_STEP") == 0, "⑦真实读档[旧档] 改写了仪式 step：%r" % (_leg.get("LOAD_RITUAL_STEP"),))

    _multi = load_kvs.get("multi", {})
    need(_multi.get("LOAD_CASE") == "multi", "⑦真实读档[跨现场] 场景标记错：%r" % (_multi.get("LOAD_CASE"),))
    need(_multi.get("LOAD_HELLGATE_LEFT") is False, "⑦真实读档[跨现场] 未离开现场被改成 True：%r" % (_multi.get("LOAD_HELLGATE_LEFT"),))
    need(_multi.get("LOAD_HELLGATE_COLLECTED") == ["H18"], "⑦真实读档[跨现场] 未离开现场被补满：%r" % (_multi.get("LOAD_HELLGATE_COLLECTED"),))
    need(_multi.get("LOAD_ITO_LEFT") is True, "⑦真实读档[跨现场] 已离开现场标记丢失：%r" % (_multi.get("LOAD_ITO_LEFT"),))
    need(_multi.get("LOAD_ITO_COLLECTED") == ["H29"], "⑦真实读档[跨现场] 已离开现场未补齐：%r" % (_multi.get("LOAD_ITO_COLLECTED"),))
    need(_multi.get("LOAD_SFX") == [], "⑦真实读档[跨现场] 播放了音效：%r" % (_multi.get("LOAD_SFX"),))
    need(_multi.get("LOAD_TOAST") == [], "⑦真实读档[跨现场] 弹了「＋手帐」：%r" % (_multi.get("LOAD_TOAST"),))
    need(_multi.get("LOAD_TRANS") == [], "⑦真实读档[跨现场] 触发了过渡：%r" % (_multi.get("LOAD_TRANS"),))
    need(_multi.get("LOAD_RITUAL_STEP") == 0, "⑦真实读档[跨现场] 改写了仪式 step：%r" % (_multi.get("LOAD_RITUAL_STEP"),))

    need(fp_diff == [], "⑧硬链接资产指纹变了（副本写过真实资产）：%r" % (fp_diff,))

    print("---- 判定 ----")
    if problems:
        for m in problems:
            print("FAIL " + m)
        print("RESULT: FAIL（%d 条）" % len(problems))
        return 1
    print("RESULT: PASS（%d 条硬断言：离开补齐/零音效/零toast/零过渡/仪式不动/旧档兼容/已离开补齐/中途不补/地图卡口径/eval 命名空间/free_mode 不动/skip 静默/真实存档往返四场景/资产指纹不变）" % checks[0])
    return 0


if __name__ == "__main__":
    sys.exit(run_probe())
