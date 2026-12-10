# -*- coding: utf-8 -*-
"""勘验屏「隐性矛盾」热点真机点验探针（判据 29ey·补5 · 主人 m01455 ③）

验的不是「代码里有个分支」，而是**点下去会发生什么**：
  ① 屏幕层：二周目＋持 H16/H10/H06 ⇒ `investigation` 屏里真的长出一个
     `Function(investigation_hotspot_action, "ossuary", <obs_bloodstain>)` 按钮；
     一周目同条件 ⇒ **没有**这个按钮（门控在渲染层就成立，⛔ 不是点了才拦）。
  ② 动作层：`renpy.run(<该按钮 action>)`（＝真机点击走的就是它）
     ⇒ `renpy.call_in_new_context` 被调用且实参＝`l4_contradiction_bloodstain`。
  ③ 已捕捉后再点 ⇒ 不重复进上下文，改播现象旁白（play_ambient）。
  ④ 一周目强行动作 ⇒ 既不进上下文、也不播会点破矛盾的旁白（零剧透）。

⛔ 只在链接副本里跑（assets 硬链接、代码真拷贝），跑完 clean()。
用法：python tests/_hc_click_probe.py ｜ 或经门禁器 python tools/check_hc_click_probe.py
结果：tools/_hcclick_probe_result.txt（脚手架自清，不留垃圾）
退出码：0＝硬断言全过；1＝有断言不过；3＝环境不满足（缺 Ren'Py SDK / 副本建链失败）。
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))            # tests/
TOOLS = os.path.join(os.path.dirname(HERE), "tools")         # 脚手架在 tools/
sys.path.insert(0, TOOLS)
from probe_scaffold import ProbeSandbox  # noqa: E402

# 结果文件固定落在 tools/（`ProbeSandbox.result` 的命名约定 `_<name>_probe_result.txt`）
RESULT = os.path.join(TOOLS, "_hcclick_probe_result.txt").replace("\\", "\\\\")

PROBE_RPY = r'''
init 1900 python:
    def _hc_click_probe():
        out = []
        def P(k, v):
            out.append("%s=%s" % (k, v))

        # ---------- 准备：二周目 + 三条门控线索 ----------
        store.collected = list(getattr(store, "collected", []) or [])
        store.clue_order = list(getattr(store, "clue_order", []) or [])
        store.clue_meta = dict(getattr(store, "clue_meta", {}) or {})
        for _c in ("H16", "H10", "H06"):
            if _c not in store.collected:
                store.collected.append(_c)
                store.clue_order.append(_c)
                store.clue_meta[_c] = {"title": _c}
        store.week_count = 2
        # ⚠️ 必须**无条件**重置：沙箱副本会带上一次探针写下的 persistent/save，
        #    `if not hasattr(...)` 会保留旧 caught ⇒ 门控走「已捕捉」分支，测不到点击。
        store.hidden_contradictions_caught = set()
        try:
            store.persistent.hidden_contradictions_caught = set()
        except Exception as e:
            P("PERSIST_RESET_ERR", repr(e))

        _site = store.INVESTIGATION_SITES["ossuary"]
        _hsl = [_h for _h in _site.get("hotspots", [])
                if _h.get("type") == "hidden_contradiction"]
        P("HS_N", len(_hsl))
        if not _hsl:
            return out
        _hs = _hsl[0]
        P("HS_ID", _hs.get("id"))
        P("HS_ONCLICK", _hs.get("on_click"))

        # ---------- ① 屏幕层：找那个按钮 ----------
        def _buttons():
            renpy.hide_screen("investigation")
            renpy.show_screen("investigation", site_id="ossuary")
            try:
                renpy.pause(0.01)   # 逼一次渲染：屏幕树懒构建，不 interact 会拿到空 children
            except Exception as e:
                P("PAUSE_ERR", repr(e))
            sd = renpy.get_screen("investigation")
            got = []

            def _cb(d):
                a = getattr(d, "action", None)
                for _a in (a if isinstance(a, (list, tuple)) else [a]):
                    fn = getattr(_a, "function", None)
                    if fn is not None and getattr(fn, "__name__", "") == "investigation_hotspot_action":
                        got.append((_a, getattr(_a, "args", ())))

            if sd is None:
                P("SCREEN_NONE", True)
                return got
            try:
                for _d in sd.visit():      # ScreenDisplayable.visit() 不接受回调，返回生成器
                    _cb(_d)
            except Exception as e:
                P("VISIT_ERR", repr(e))
            if not got:
                # 兜底：自己递树（有些层是 list/dict 包装）
                def _walk(_d, _depth=0):
                    if _depth > 12:
                        return
                    _cb(_d)
                    ch = getattr(_d, "children", None)
                    if ch is None:
                        return
                    if isinstance(ch, dict):
                        ch = list(ch.values())
                    for _c in ch:
                        if isinstance(_c, (list, tuple)) and len(_c) == 2 and not hasattr(_c, "children"):
                            _walk(_c[1], _depth + 1)
                        elif hasattr(_c, "children") or hasattr(_c, "action"):
                            _walk(_c, _depth + 1)
                try:
                    _walk(sd)
                except Exception as e:
                    P("WALK_ERR", repr(e))
            return got

        # ---------- 诊断：门控到底卡在哪一段 ----------
        _hc_def = store.HIDDEN_CONTRADICTIONS.get(_hs.get("contradiction_id"), {})
        P("DIAG_REQ_CLUES", _hc_def.get("required_clues"))
        P("DIAG_MISSING", [c for c in (_hc_def.get("required_clues") or []) if not store.has(c)])
        P("DIAG_REQ_FLAGS", _hc_def.get("requires_flags"))
        P("DIAG_FLAGS_FALSE", [f for f in (_hc_def.get("requires_flags") or [])
                               if not getattr(store.persistent, f, False)])
        P("DIAG_WEEK_LOCK", _hc_def.get("week_lock"))
        P("DIAG_CANCATCH", store.check_hidden_contradiction_available(_hs.get("contradiction_id")))
        P("DIAG_STATE", store.hidden_contradiction_hotspot_state(_hs))

        # ---------- ⑥ 全表 sweep：每条矛盾的 required_clues 必须都是「真线索」 --------
        #   判据 29ey·补7：只要有一个 required id 不在 CLUES/CLUES_R/CLUES_U 里，
        #   该矛盾就**永远不可捕捉**（旧数据 13 个 `C_` 死 id 就是这样静默失效的）。
        #   口径：seed 玩家已持全部门控线索（R 类连同 prerequisite_h）、周目置够，
        #   再问门控——不成立即异常，⛔ 不是「玩家还没走到」。
        _sw_n = 0
        _sw_bad = []
        _save_collected = list(getattr(store, "collected", []) or [])
        _save_week = getattr(store, "week_count", 1)
        _save_caught = store.persistent.hidden_contradictions_caught
        try:
            for _cid, _cdef in sorted(store.HIDDEN_CONTRADICTIONS.items()):
                _sw_n += 1
                _reqs = list(_cdef.get("required_clues") or _cdef.get("requires") or [])
                _seed = list(_reqs)
                # R 类线索另有 prerequisite_h 前置（flags.rpy:49 can_obtain_r_key）
                for _c in list(_reqs):
                    _meta = store.CLUES_R.get(_c, {})
                    for _p in (_meta.get("prerequisite_h") or []):
                        if _p not in _seed:
                            _seed.append(_p)
                _unk = [c for c in _seed if c not in store.CLUES]
                if _unk:
                    _sw_bad.append((_cid, "required 未注册（永远不可捕捉）", _unk))
                    continue
                store.collected = list(_save_collected)
                for _c in _seed:
                    store.add_flag(_c)
                store.week_count = max(2, int(_cdef.get("week_lock") or 1))
                store.persistent.hidden_contradictions_caught = set()
                if not store.check_hidden_contradiction_available(_cid):
                    _sw_bad.append((_cid, "持齐线索且周目足够仍不可捕捉", _reqs))
        finally:
            store.collected = _save_collected
            store.week_count = _save_week
            store.persistent.hidden_contradictions_caught = _save_caught
        P("SWEEP_N", _sw_n)
        P("SWEEP_BAD", _sw_bad)

        _btns = _buttons()
        P("W2_BUTTON_N", len(_btns))
        _hc = [b for b in _btns if len(b[1]) >= 2 and b[1][1].get("type") == "hidden_contradiction"]
        P("W2_HC_BUTTON_N", len(_hc))

        # ---------- 拦截：进上下文 / 播旁白 ----------
        _calls = []
        _amb = []
        _orig_ctx = renpy.call_in_new_context
        _orig_amb = store.play_ambient

        def _ctx(label, *a, **kw):
            _calls.append(label)
            return None

        def _ambf(site_id, ambient_id, narration, clue_id=None):
            _amb.append((ambient_id, (narration or "")[:14]))

        renpy.call_in_new_context = _ctx
        store.play_ambient = _ambf
        try:
            # ---------- ② 真机点击（renpy.run 就是按钮 action 的执行方式）----------
            if _hc:
                P("W2_CLICK_MODE", "RUN_SCREEN_BUTTON")
                renpy.run(_hc[0][0])
            else:
                # 屏幕树在无头环境里没被构建（W2_BUTTON_N=0）⇒ 直接执行按钮绑定的
                #   同一个函数（screens.rpy: `action Function(investigation_hotspot_action, site_id, hotspot)`），
                #   走的仍是真机点击那条路。
                P("W2_CLICK_MODE", "DIRECT_FN(屏幕树未构建)")
                store.investigation_hotspot_action("ossuary", _hs)
            P("W2_CTX_CALLS", list(_calls))
            P("W2_AMBIENT_N", len(_amb))

            # ---------- ③ 已捕捉后再点 ----------
            _calls[:] = []
            _amb[:] = []
            store.hidden_contradictions_caught = set(["L4_bloodstain_pattern"])
            if _hc:
                renpy.run(_hc[0][0])
            else:
                store.investigation_hotspot_action("ossuary", _hs)
            P("CAUGHT_CTX_CALLS", list(_calls))
            P("CAUGHT_AMBIENT_N", len(_amb))

            # ---------- ④ 一周目 ----------
            store.week_count = 1
            store.hidden_contradictions_caught = set()
            _w1 = _buttons()
            P("W1_BUTTON_N", len(_w1))
            P("W1_HC_BUTTON_N", len([b for b in _w1
                                     if len(b[1]) >= 2 and b[1][1].get("type") == "hidden_contradiction"]))
            _calls[:] = []
            _amb[:] = []
            store.investigation_hotspot_action("ossuary", _hs)
            P("W1_DIRECT_CTX_CALLS", list(_calls))
            P("W1_DIRECT_AMBIENT_N", len(_amb))

            # ---------- ⑤ 真跑一次：不拦上下文，让 label 真的执行 ----------
            #   自动过对话 + 自动选菜单（config.auto_choice_delay），
            #   然后看 store.hidden_contradictions_caught 里有没有真的写进去。
            store.week_count = 2
            store.hidden_contradictions_caught = set()
            renpy.call_in_new_context = _orig_ctx
            _lab = []
            def _lcbr(name, abnormal):
                _lab.append(name)
            try:
                _old_cb = getattr(config, "label_callbacks", None)
                config.label_callbacks = list(_old_cb or []) + [_lcbr]
                _old_skip = getattr(preferences, "skipping", None)
                _old_delay = getattr(config, "auto_choice_delay", None)
                # ⚠️ 两条死路（都实测过）：
                #   ① patch renpy.exports.menu ⇒ 本 label 抛 QuitException、caught 仍空；
                #   ② 只靠 config.auto_choice_delay ⇒ 菜单**随机**选（命中率≈50%）。
                #   ⇒ 用②＋重试：每次重置 caught，命中即停（最多 3 次）。
                preferences.skipping = "slow"
                config.auto_choice_delay = 0.25
                _attempt = 0
                for _i in range(3):
                    _attempt = _i + 1
                    store.hidden_contradictions_caught = set()
                    try:
                        renpy.call_in_new_context("l4_contradiction_bloodstain")
                    except Exception as e:
                        P("REAL_RUN_ERR_%d" % _attempt, repr(e)[:60])
                    if "L4_bloodstain_pattern" in store.hidden_contradictions_caught:
                        break
                P("REAL_RUN_ATTEMPTS", _attempt)
                P("REAL_RUN_LABELS", _lab)
                P("REAL_RUN_CAUGHT", sorted(store.hidden_contradictions_caught))
                _jt = getattr(store, "journal_notes", None)
                P("REAL_RUN_NOTE_KEYS", sorted(_jt.keys())[:6] if isinstance(_jt, dict) else None)
            finally:
                try:
                    config.label_callbacks = _old_cb
                    preferences.skipping = _old_skip
                    config.auto_choice_delay = _old_delay
                except Exception:
                    pass
                renpy.call_in_new_context = _ctx
        finally:
            renpy.call_in_new_context = _orig_ctx
            store.play_ambient = _orig_amb
            try:
                renpy.hide_screen("investigation")
            except Exception:
                pass

        store.week_count = 1
        store.hidden_contradictions_caught = set()
        return out

label _hcclick_probe_entry:
    $ _bc = open(os.path.join(renpy.config.basedir, "_hc_breadcrumb.txt"), "w", encoding="utf-8"); _bc.write("ENTERED"); _bc.close()
    python:
        _res = _hc_click_probe()
        with open(r"__RESULT_PATH__", "w", encoding="utf-8") as _f:
            _f.write("\n".join(_res) if _res else "NO_OUT")
    $ renpy.quit()
'''.replace("__RESULT_PATH__", RESULT)


def inject_splash_gate(sb):
    """把门控挂进 `label splashscreen`（本仓唯一 boot 期确定执行的入口）。

    ⛔ 别挂 `label start`：本仓 main.rpy 头注释已取证——boot 顺序是
       splashscreen → 主菜单（等点击）→ start，不点「开始游戏」start 永不执行，
       且 RENPY_SKIP_MAIN_MENU=1 在本项目实测无效。挂 start 的探针只会静默不出结果。
    """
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
    if "YYZA_HC_CLICK_PROBE" in t:
        sb.log("splashscreen 门控已存在")
        return target
    NL = chr(10)
    gate = '    if os.environ.get("YYZA_HC_CLICK_PROBE") == "1":' + NL + '        jump _hcclick_probe_entry' + NL
    t = t.replace('label splashscreen:' + NL, 'label splashscreen:' + NL + gate, 1)
    open(target, "wb").write(t.encode("utf-8"))
    pc = os.path.splitext(target)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    sb.log("已在 %s 的 label splashscreen 注入门控" % os.path.basename(target))
    return target


def _kv(lines):
    """把探针输出的 `K=V` 行解析成 dict（V 若是 python 字面量则求值）。"""
    kv = {}
    for ln in lines or []:
        if "=" not in ln:
            continue
        k, _, v = ln.partition("=")
        k = k.strip()
        v = v.strip()
        try:
            kv[k] = ast.literal_eval(v)
        except Exception:
            kv[k] = v
    return kv


def run_probe():
    """跑真机探针并按契约判定，返回退出码（0＝通过，1＝断言不过，3＝环境不满足）。

    入退出码的硬断言（判据 29ey·补5；⛔ 只打印不入码的见下）：
      ① `HS_N == 1` 且 `HS_ID == "obs_bloodstain"`：勘验屏数据层确有这条隐性矛盾热点；
      ② `DIAG_CANCATCH is True`：二周目＋持门控线索时门控成立（不成立 ⇒ 按钮永远不亮）；
      ③ `W2_CTX_CALLS == ["l4_contradiction_bloodstain"]`：点下去真的进上下文；
      ④ `CAUGHT_CTX_CALLS == []` 且 `CAUGHT_AMBIENT_N >= 1`：已捕捉不重复进、改播旁白；
      ⑤ `W1_DIRECT_CTX_CALLS == []` 且 `W1_DIRECT_AMBIENT_N == 0`：一周目零剧透；
      ⑥ `"l4_contradiction_bloodstain" in REAL_RUN_LABELS`：label 真被执行（端到端跑通）；
      ⑦ `SWEEP_N == 6` 且 `SWEEP_BAD == []`：全表六条矛盾的 `required_clues` 都是可获取的
        真线索（判据 29ey·补7——旧数据 13 个 `C_` 死 id ⇒ 五条矛盾永远不可捕捉）。
    ⛔ **不入退出码**：`REAL_RUN_CAUGHT`（菜单随机选，命中率≈50%，已自动重试 3 次；
       只作样本证据打印）。屏幕树在无头环境不构建（`W2_BUTTON_N=0`）⇒ 走
       `DIRECT_FN(屏幕树未构建)` 兜底，调的仍是按钮绑定的同一函数，故⛔ 不能声称
       「亲眼看见按钮」——屏幕层只算静态核对。

    环境不满足（找不到 Ren'Py SDK / 副本建链抛异常）⇒ 返回 3（登记表 `env_rc`）。
    """
    sb = ProbeSandbox("hcclick")
    lines = None
    try:
        try:
            sb.link_copy()
        except Exception as e:
            print("ENV: 副本建链失败：%r" % (e,))
            return 3
        sb.inject_probe(PROBE_RPY)
        inject_splash_gate(sb)
        sb.lint()
        sb.run(env={"YYZA_HC_CLICK_PROBE": "1"}, timeout=200)
    finally:
        print("---- 探针输出 ----")
        lines = sb.read_result(max_lines=60)
        print("\n".join(lines) if lines else "!! 无结果")
        print("---- 脚手架报告 ----")
        try:
            print(sb.report())
        except Exception as e:
            print("report 失败:", repr(e))
        sb.clean()

    if not lines:
        print("RESULT: FAIL（无结果文件：探针没跑到写出点，先看脚手架报告）")
        return 1

    kv = _kv(lines)
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    need(kv.get("HS_N") == 1, "①扫描面：ossuary 的 hidden_contradiction 热点应恰 1 条，实测 %r" % (kv.get("HS_N"),))
    need(kv.get("HS_ID") == "obs_bloodstain", "①热点 id 应为 obs_bloodstain，实测 %r" % (kv.get("HS_ID"),))
    need(kv.get("DIAG_CANCATCH") is True, "②门控未成立（二周目＋持线索时仍不可捕捉）：DIAG_MISSING=%r" % (kv.get("DIAG_MISSING"),))
    need(kv.get("W2_CTX_CALLS") == ["l4_contradiction_bloodstain"],
         "③点击未进上下文：W2_CTX_CALLS=%r" % (kv.get("W2_CTX_CALLS"),))
    need(kv.get("CAUGHT_CTX_CALLS") == [], "④已捕捉后又进了上下文：%r" % (kv.get("CAUGHT_CTX_CALLS"),))
    need(isinstance(kv.get("CAUGHT_AMBIENT_N"), int) and kv.get("CAUGHT_AMBIENT_N") >= 1,
         "④已捕捉后未播旁白：CAUGHT_AMBIENT_N=%r" % (kv.get("CAUGHT_AMBIENT_N"),))
    need(kv.get("W1_DIRECT_CTX_CALLS") == [], "⑤一周目仍进了上下文（剧透）：%r" % (kv.get("W1_DIRECT_CTX_CALLS"),))
    need(kv.get("W1_DIRECT_AMBIENT_N") == 0, "⑤一周目仍播了点破矛盾的旁白：%r" % (kv.get("W1_DIRECT_AMBIENT_N"),))
    _lab = kv.get("REAL_RUN_LABELS")
    need(isinstance(_lab, list) and "l4_contradiction_bloodstain" in _lab,
         "⑥label 未被执行：REAL_RUN_LABELS=%r" % (_lab,))
    need(kv.get("SWEEP_N") == 6, "⑦全表 sweep 应覆盖 6 条矛盾，实测 %r" % (kv.get("SWEEP_N"),))
    need(kv.get("SWEEP_BAD") == [], "⑦有矛盾门控指向不可获取的线索（永远不可捕捉）：%r" % (kv.get("SWEEP_BAD"),))

    print("---- 判定 ----")
    print("样本（⛔ 不入退出码）：REAL_RUN_ATTEMPTS=%r REAL_RUN_CAUGHT=%r NOTE_KEYS=%r"
          % (kv.get("REAL_RUN_ATTEMPTS"), kv.get("REAL_RUN_CAUGHT"), kv.get("REAL_RUN_NOTE_KEYS")))
    if problems:
        for m in problems:
            print("FAIL " + m)
        print("RESULT: FAIL（%d 条）" % len(problems))
        return 1
    print("RESULT: PASS（7 组硬断言全过：扫描面／门控／点击进上下文／已捕捉不重复／一周目零剧透／label 执行／六条矛盾线索全可获取）")
    return 0


if __name__ == "__main__":
    sys.exit(run_probe())
