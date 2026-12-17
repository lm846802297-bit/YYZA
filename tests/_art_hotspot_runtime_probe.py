# -*- coding: utf-8 -*-
"""真机验：案发现场 CG 可点触发区的运行时命中几何（2026-11-16）。

口径（只验「玩家点得到」，不改设计）：
  ① 对 §八 覆盖的 5 个现场、10 个 H/R 热点，在真机 `investigation` 屏渲染后，
     用运行时 `hotspot_pos()` 取 120×120 命中区；
  ② 命中区必须完整落在当前渲染分辨率内（中心点由 x/y 比例换算，误差 0 px）；
  ③ 同一现场内 H/R 命中区不得互相压住（≤ 1 px 边界重叠按不重叠处理）；
  ④ 5 个现场屏均能在真机中 show/pause 且无 traceback；
  ⑤ `ossuary.obs_bloodstain` 单独一段：二周目 + H16/H10/H06 才可见，
     用真 `testmouse` 点其命中区中心；一周目/缺 H06 必须不可见且不路由。

⛔ 这不是 §八 静态对照的替代：静态器管「执行单 ↔ 数据表」，本探针管「数据表 → 真机屏」。
✅ 2026-11-16 主人裁定：已登记 `closeout`（不再只是 `slow` 候选）。用法：
    python tests/_art_hotspot_runtime_probe.py
    python tests/_art_hotspot_runtime_probe.py --mutate-offset
        # 阴性命中对照：只在沙箱里把 hotspot_pos 的 x 加 12px，
        # 期望 GEOM_OK=0 / RESULT=FAIL（证明本探针不是恒绿）。
结果：tools/_art_hotspot_runtime_probe_result.txt
退出码：0=PASS｜1= FAIL｜3=环境不满足（缺 SDK/副本建链失败）
QA 第十七批（2026-12-17）：正点点击由单次 pause(0.05) 改为轮询等待路由（上限 0.6s），
  负门控 pause 0.05→0.15；修复系统繁忙时 6/10 漏路由假红（独立复跑 10/10 PASS）。
"""
import importlib.util
import io
import os
import re
import sys
import time

import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
sys.path.insert(0, TOOLS)

from probe_scaffold import ProbeSandbox  # noqa: E402
from check_art_hotspot_coords import extract_dict as _extract_sites  # noqa: E402

ROOT = os.path.dirname(HERE)
GAMEDIR = os.path.join(ROOT, "YYZA", "game")
SITES_FP = os.path.join(GAMEDIR, "data", "investigation_sites.rpy")
SDK = os.environ.get("RENPY_SDK") or r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

# §八 当前覆盖的 5 个现场；探针按数据表抓全部 H/R 热点（当前应为 10 个）
SITES = ["ito_room", "hellgate", "hisae_room", "storage", "makkato_room"]
EXPECT_HS = {
    "ito_room": ["hs_h29"],
    "hellgate": ["hs_h16", "hs_h18", "hs_h19"],
    "hisae_room": ["hs_h12", "hs_h30", "hs_h48", "hs_h49"],
    "storage": ["hs_h36"],
    "makkato_room": ["mk_jpbook"],
}
HC_SITE = "ossuary"
HC_ID = "obs_bloodstain"
HC_LABEL = "l4_contradiction_bloodstain"

PROBE_RPY = r'''# -*- coding: utf-8 -*-
# 由 _voice_probe.rpy 的 splashscreen 门控跳入；只读，不改状态。
init 1900 python:
    import os

    def _art_hotspot_runtime_probe():
        out = []
        def P(k, v):
            out.append("%s=%s" % (k, v))

        W, H = config.screen_width, config.screen_height
        P("W", W)
        P("H", H)
        SITES = ["ito_room", "hellgate", "hisae_room", "storage", "makkato_room"]
        total = geom = center = box = screens = 0
        overlaps = []
        errors = []

        for _sid in SITES:
            _site = store.INVESTIGATION_SITES.get(_sid) or {}
            _hs = [h for h in (_site.get("hotspots") or [])
                   if str(h.get("type", "H")).strip().upper() in ("H", "R")]
            P("SITE_%s_HS" % _sid, len(_hs))

            # 真机屏：show + pause 逼一次渲染；只记录屏树是否活着，不把懒构建当失败
            _screen_ok = False
            try:
                renpy.hide_screen("investigation")
                renpy.show_screen("investigation", site_id=_sid)
                renpy.pause(0.01)
                _sd = renpy.get_screen("investigation")
                _screen_ok = _sd is not None
                screens += 1 if _screen_ok else 0
                P("SITE_%s_SCREEN" % _sid, _screen_ok)
                # 诊断：屏树里的 action 数（懒构建时可为 0，不作判据）
                _n = 0
                if _sd is not None:
                    try:
                        for _d in _sd.visit():
                            _a = getattr(_d, "action", None)
                            for _aa in (_a if isinstance(_a, (list, tuple)) else [_a]):
                                _fn = getattr(_aa, "function", None)
                                if _fn is not None and getattr(_fn, "__name__", "") == "investigation_hotspot_action":
                                    _n += 1
                    except Exception:
                        pass
                P("SITE_%s_ACTIONS" % _sid, _n)
            except Exception as _e:
                errors.append("%s:screen=%r" % (_sid, _e))
                P("SITE_%s_SCREEN" % _sid, False)

            for _h in _hs:
                total += 1
                try:
                    _x, _y = store.hotspot_pos(_h)
                    _cx, _cy = _x + 60, _y + 60
                    _ex = int(round(float(_h["x"]) * W))
                    _ey = int(round(float(_h["y"]) * H))
                    if 0 <= _x <= W - 120 and 0 <= _y <= H - 120:
                        box += 1
                    if _x == _ex - 60 and _y == _ey - 60:
                        geom += 1
                    if _cx == _ex and _cy == _ey:
                        center += 1
                    P("HS_%s" % _h.get("id"), "%s,%s,%s,%s" % (_x, _y, _cx, _cy))
                except Exception as _e:
                    errors.append("%s:%s=%r" % (_sid, _h.get("id"), _e))

            for _i in range(len(_hs)):
                for _j in range(_i + 1, len(_hs)):
                    try:
                        _a, _b = _hs[_i], _hs[_j]
                        _dx = abs(float(_a["x"]) - float(_b["x"])) * W
                        _dy = abs(float(_a["y"]) - float(_b["y"])) * H
                        if _dx < 120 and _dy < 120:
                            overlaps.append("%s:%s/%s" % (_sid, _a.get("id"), _b.get("id")))
                    except Exception as _e:
                        errors.append("%s:overlap=%r" % (_sid, _e))

        P("HS_TOTAL", total)
        P("GEOM_OK", geom)
        P("CENTER_OK", center)
        P("BOX_OK", box)
        P("SCREEN_OK", screens)
        P("OVERLAPS", "|".join(overlaps) if overlaps else "-")
        P("ERRORS", "|".join(errors) if errors else "-")

        # ---------- 真鼠标事件：在命中区中心发 MOUSEMOTION/DOWN/UP ----------
        # 只替换动作入口为记录器（⛔ 不执行真实剧情动作），验证「点在该坐标上，
        # 屏幕确实把这次点击路由到了这个 hotpot」。
        _clicked = []
        _click_errors = []
        store.investigation_collected = {}
        store.investigation_finishing = {}
        _orig_action = store.investigation_hotspot_action
        def _record_action(_sid, _hs):
            _clicked.append("%s:%s" % (_sid, _hs.get("id")))
        store.investigation_hotspot_action = _record_action
        try:
            import renpy.test.testmouse as _tm
            for _sid in SITES:
                _site = store.INVESTIGATION_SITES.get(_sid) or {}
                _hs = [h for h in (_site.get("hotspots") or [])
                       if str(h.get("type", "H")).strip().upper() in ("H", "R")]
                try:
                    renpy.hide_screen("investigation")
                    renpy.show_screen("investigation", site_id=_sid)
                    renpy.pause(0.05)
                    for _h in _hs:
                        _x, _y = store.hotspot_pos(_h)
                        _cx, _cy = _x + 60, _y + 60
                        _n0 = len(_clicked)
                        _tm.click_mouse(1, _cx, _cy)
                        # QA 第十七批：单次 pause 在系统繁忙时会假红（04:10 closeout 实测 6/10 漏路由，
                        # 独立复跑 10/10 PASS）。改为轮询等待路由（上限 0.6s），仍不路由才记失败。
                        try:
                            for _w in range(20):
                                renpy.pause(0.03)
                                if len(_clicked) > _n0:
                                    break
                        except Exception as _e:
                            _click_errors.append("%s:%s=pause=%r" % (_sid, _h.get("id"), _e))
                        if len(_clicked) == _n0:
                            _click_errors.append("%s:%s=未路由" % (_sid, _h.get("id")))
                        elif _clicked[-1] != "%s:%s" % (_sid, _h.get("id")):
                            _click_errors.append("%s:%s=错路由=%s" % (_sid, _h.get("id"), _clicked[-1]))
                except Exception as _e:
                    _click_errors.append("%s=screen=%r" % (_sid, _e))
        except Exception as _e:
            _click_errors.append("testmouse=%r" % (_e,))
        finally:
            store.investigation_hotspot_action = _orig_action
        P("CLICK_TOTAL", len(_clicked))
        P("CLICK_ERRORS", "|".join(_click_errors) if _click_errors else "-")
        P("CLICKED", "|".join(_clicked) if _clicked else "-")

        P("RESULT", "PASS" if (total == 10 and geom == 10 and center == 10
                               and box == 10 and screens == 5 and not overlaps and not errors
                               and len(_clicked) == total and not _click_errors)
          else "FAIL")

        # ---------- ossuary.obs_bloodstain：二周目门控 + 真鼠标点击 ----------
        # 与 §八 的 10 个 H/R 分开计；几何口径相同，但门控必须先成立。
        # 语义层已由 tests/_hc_click_probe.py 覆盖（进上下文/已捕捉/一周目零剧透），
        # 本段只补「屏幕真的长出按钮 + 真 testmouse 点击路由 + 命中区几何」。
        _hc_site = store.INVESTIGATION_SITES.get("ossuary") or {}
        _hc_list = [h for h in (_hc_site.get("hotspots") or [])
                    if str(h.get("type", "")).strip().lower() == "hidden_contradiction"]
        _hc = next((h for h in _hc_list if h.get("id") == "obs_bloodstain"), None)
        P("HC_TOTAL", len(_hc_list))
        if _hc is None:
            P("HC_RESULT", "FAIL")
            P("HC_ERROR", "missing ossuary.obs_bloodstain")
        else:
            P("HC_ID", _hc.get("id"))
            P("HC_WEEK_LOCK", _hc.get("week_lock"))
            P("HC_ONCLICK", _hc.get("on_click"))
            _hc_geom = _hc_center = _hc_box = _hc_vis = _hc_clicked = _hc_click_errors = 0
            _hc_w1_vis = _hc_w1_clicked = _hc_nc_vis = _hc_nc_clicked = 0
            _hc_new = []
            _hc_err = []
            _save_collected = list(getattr(store, "collected", []) or [])
            _save_order = list(getattr(store, "clue_order", []) or [])
            _save_meta = dict(getattr(store, "clue_meta", {}) or {})
            _save_week = getattr(store, "week_count", 1)
            _save_caught = set(getattr(store, "hidden_contradictions_caught", set()) or set())
            try:
                # 正门控：二周目 + H16/H10/H06 + 未捕捉
                store.collected = list(_save_collected)
                store.clue_order = list(_save_order)
                store.clue_meta = dict(_save_meta)
                for _c in ("H16", "H10", "H06"):
                    if _c not in store.collected:
                        store.collected.append(_c)
                        store.clue_order.append(_c)
                    store.clue_meta.setdefault(_c, {"title": _c})
                store.week_count = 2
                store.hidden_contradictions_caught = set()
                _hc_vis, _hc_caught = store.hidden_contradiction_hotspot_state(_hc)
                P("HC_VISIBLE_W2", int(bool(_hc_vis)))
                P("HC_CAUGHT_W2", int(bool(_hc_caught)))
                P("HC_DIAG_MISSING", [c for c in ["H16", "H10", "H06"] if not store.has(c)])
                try:
                    _x, _y = store.hotspot_pos(_hc)
                    _cx, _cy = _x + 60, _y + 60
                    _ex = int(round(float(_hc["x"]) * W))
                    _ey = int(round(float(_hc["y"]) * H))
                    if 0 <= _x <= W - 120 and 0 <= _y <= H - 120:
                        _hc_box = 1
                    if _x == _ex - 60 and _y == _ey - 60:
                        _hc_geom = 1
                    if _cx == _ex and _cy == _ey:
                        _hc_center = 1
                    P("HC_LEFT", "%s,%s" % (_x, _y))
                    P("HC_CENTER", "%s,%s" % (_cx, _cy))
                except Exception as _e:
                    _hc_err.append("geom=%r" % (_e,))
                P("HC_GEOM_OK", _hc_geom)
                P("HC_CENTER_OK", _hc_center)
                P("HC_BOX_OK", _hc_box)

                # 真鼠标：屏幕层必须真的渲染出这个 hidden_contradiction 按钮
                if _hc_vis:
                    try:
                        import renpy.test.testmouse as _tm2
                        renpy.hide_screen("investigation")
                        renpy.show_screen("investigation", site_id="ossuary")
                        renpy.pause(0.05)
                        store.investigation_hotspot_action = _record_action
                        _n0 = len(_clicked)
                        _tm2.click_mouse(1, _cx, _cy)
                        # QA 第十七批：轮询等待路由（上限 0.6s），消掉系统繁忙时的假红
                        for _w in range(20):
                            renpy.pause(0.03)
                            _hc_new = _clicked[_n0:]
                            if _hc_new:
                                break
                        _hc_clicked = 1 if _hc_new == ["ossuary:obs_bloodstain"] else 0
                        if not _hc_clicked:
                            _hc_err.append("w2_click=%r" % (_hc_new,))
                    except Exception as _e:
                        _hc_err.append("w2_exc=%r" % (_e,))
                    finally:
                        store.investigation_hotspot_action = _orig_action
                P("HC_CLICKED", "|".join(_hc_new) if _hc_new else "-")
                P("HC_CLICK_TOTAL", _hc_clicked)

                # 负门控①：一周目不可见、点击不路由
                store.week_count = 1
                store.hidden_contradictions_caught = set()
                _hc_w1_vis, _ = store.hidden_contradiction_hotspot_state(_hc)
                P("HC_W1_VISIBLE", int(bool(_hc_w1_vis)))
                if not _hc_w1_vis:
                    try:
                        import renpy.test.testmouse as _tm3
                        renpy.hide_screen("investigation")
                        renpy.show_screen("investigation", site_id="ossuary")
                        renpy.pause(0.05)
                        store.investigation_hotspot_action = _record_action
                        _n1 = len(_clicked)
                        _tm3.click_mouse(1, _cx, _cy)
                        renpy.pause(0.15)
                        _hc_w1_clicked = len(_clicked) - _n1
                        if _hc_w1_clicked:
                            _hc_err.append("w1_click=%r" % (_clicked[_n1:],))
                    except Exception as _e:
                        _hc_err.append("w1_exc=%r" % (_e,))
                    finally:
                        store.investigation_hotspot_action = _orig_action
                P("HC_W1_CLICK_TOTAL", _hc_w1_clicked)

                # 负门控②：二周目但缺 H06，不可见、不路由
                store.week_count = 2
                store.collected = ["H16", "H10"]
                store.hidden_contradictions_caught = set()
                _hc_nc_vis, _ = store.hidden_contradiction_hotspot_state(_hc)
                P("HC_NO_CLUE_VISIBLE", int(bool(_hc_nc_vis)))
                if not _hc_nc_vis:
                    try:
                        import renpy.test.testmouse as _tm4
                        renpy.hide_screen("investigation")
                        renpy.show_screen("investigation", site_id="ossuary")
                        renpy.pause(0.05)
                        store.investigation_hotspot_action = _record_action
                        _n2 = len(_clicked)
                        _tm4.click_mouse(1, _cx, _cy)
                        renpy.pause(0.15)
                        _hc_nc_clicked = len(_clicked) - _n2
                        if _hc_nc_clicked:
                            _hc_err.append("nc_click=%r" % (_clicked[_n2:],))
                    except Exception as _e:
                        _hc_err.append("nc_exc=%r" % (_e,))
                    finally:
                        store.investigation_hotspot_action = _orig_action
                P("HC_NO_CLUE_CLICK_TOTAL", _hc_nc_clicked)
                P("HC_CLICK_ERRORS", "|".join(_hc_err) if _hc_err else "-")
                _hc_ok = (_hc_vis and _hc_geom == 1 and _hc_center == 1 and _hc_box == 1
                          and _hc_clicked == 1 and not _hc_err
                          and not _hc_w1_vis and _hc_w1_clicked == 0
                          and not _hc_nc_vis and _hc_nc_clicked == 0)
                P("HC_RESULT", "PASS" if _hc_ok else "FAIL")
            finally:
                store.collected = _save_collected
                store.clue_order = _save_order
                store.clue_meta = _save_meta
                store.week_count = _save_week
                store.hidden_contradictions_caught = _save_caught
                try:
                    renpy.hide_screen("investigation")
                except Exception:
                    pass

        return out


label _art_hotspot_runtime_entry:
    $ _bc = open(os.environ["ART_HS_BREADCRUMB"], "w", encoding="utf-8"); _bc.write("ENTERED"); _bc.close()
    python:
        import os, io
        _res = _art_hotspot_runtime_probe()
        with io.open(os.environ["ART_HS_OUT"], "w", encoding="utf-8") as _f:
            _f.write("\n".join(_res))
    $ renpy.quit()
'''


def inject_splash_gate(sb):
    """把探针挂进 splashscreen（⛔ 不新建同名 label；与既有探针同款）。"""
    vp = os.path.join(sb.copy, "game", "_voice_probe.rpy")
    if not os.path.exists(vp):
        raise RuntimeError("沙箱缺少 _voice_probe.rpy，无法挂 splashscreen")
    src = io.open(vp, encoding="utf-8", newline="").read()
    anchor = "label splashscreen:"
    if anchor not in src:
        raise RuntimeError("_voice_probe.rpy 无 label splashscreen")
    gate = ('    # 2026-11-16 真机热点命中探针（定义在 _art_hotspot_runtime_probe.rpy）。\n'
            '    if os.environ.get("ART_HS_PROBE") == "1":\n'
            '        jump _art_hotspot_runtime_entry\n')
    if 'ART_HS_PROBE' in src:
        return
    src = src.replace(anchor, anchor + "\n" + gate, 1)
    io.open(vp, "w", encoding="utf-8", newline="").write(src)


def audit_coverage(sites):
    """静态覆盖审计：探针清单必须等于数据表全部 H/R + 全部隐性矛盾热点。

    这防的是「数据表新增交互热点、探针硬编码没跟上」——静态坐标器管 §八，
    本探针管真机；两者都不许对新增交互热点静默漏测。
    """
    if not isinstance(sites, dict) or not sites:
        return False, "INVESTIGATION_SITES 读取失败"
    hr = []
    hc = []
    for sid, site in sites.items():
        if not isinstance(site, dict):
            continue
        for h in (site.get("hotspots") or []):
            if not isinstance(h, dict):
                continue
            typ = str(h.get("type", "")).strip().upper()
            hid = str(h.get("id") or "")
            if typ in ("H", "R"):
                hr.append((sid, hid))
            elif typ == "HIDDEN_CONTRADICTION":
                hc.append((sid, hid))
    expected_hr = {(sid, hid) for sid, ids in EXPECT_HS.items() for hid in ids}
    expected_hc = {(HC_SITE, HC_ID)}
    if not hr:
        return False, "数据表没有 H/R 热点"
    if set(hr) != expected_hr:
        return False, "H/R 覆盖漂移：数据表=%r 探针=%r" % (sorted(hr), sorted(expected_hr))
    if set(hc) != expected_hc:
        return False, "隐性矛盾覆盖漂移：数据表=%r 探针=%r" % (sorted(hc), sorted(expected_hc))
    return True, "H/R=%d（清单一致）｜隐性矛盾=%d（清单一致）" % (len(hr), len(hc))


def read_result(path):
    if not os.path.exists(path):
        return None
    return io.open(path, encoding="utf-8", errors="replace").read().splitlines()


def main():
    ap = argparse.ArgumentParser(description="案发现场 CG 真机热点命中几何探针")
    ap.add_argument("--mutate-offset", action="store_true",
                    help="阴性命中对照：沙箱内把 hotspot_pos 的 x 加 12px，期望 FAIL")
    args = ap.parse_args()
    print("=" * 78)
    print("真机：案发现场 CG 可点触发区运行时命中几何")
    print("=" * 78)
    print("  数据表：%s" % SITES_FP)
    print("  现场：%s" % ", ".join(SITES))
    print("  附加：%s:%s（二周目门控）" % (HC_SITE, HC_ID))

    if not os.path.exists(SITES_FP):
        print("FAIL 数据表不存在：%s" % SITES_FP)
        return 1
    if not os.path.exists(SDK):
        print("ENV 找不到 Ren'Py SDK：%s" % SDK)
        return 3

    # 静态「现场→热点 id」只做射程校验；几何以真机为准
    src = io.open(SITES_FP, encoding="utf-8", errors="replace").read()
    try:
        _sites = _extract_sites(src, "INVESTIGATION_SITES")
        coverage_ok, coverage_detail = audit_coverage(_sites)
    except Exception as _e:
        coverage_ok, coverage_detail = False, "覆盖审计异常：%r" % (_e,)
    print("  覆盖审计：%s" % coverage_detail)
    ok_scope = True
    for sid, ids in EXPECT_HS.items():
        for hid in ids:
            if ('"%s"' % hid) not in src:
                print("FAIL 数据表缺热点 id：%s/%s" % (sid, hid))
                ok_scope = False
    for _tok in (HC_ID, HC_LABEL):
        if _tok not in src:
            print("FAIL 数据表缺 token：%s" % _tok)
            ok_scope = False

    sb = ProbeSandbox("art_hotspot_runtime")
    try:
        sb.link_copy()
        if args.mutate_offset:
            screens = os.path.join(sb.copy, "game", "screens.rpy")
            src = io.open(screens, encoding="utf-8", newline="").read()
            old = "_x = int(round(hs['x'] * _w))"
            new = "_x = int(round(hs['x'] * _w)) + 12"
            if old not in src:
                print("FAIL 阴性对照注入点未命中：%s" % screens)
                return 1
            src = src.replace(old, new, 1)
            io.open(screens, "w", encoding="utf-8", newline="").write(src)
            print("  阴性对照：沙箱 screens.rpy hotspot_pos.x += 12px")
        sb.inject_probe(PROBE_RPY, "_art_hotspot_runtime_probe.rpy")
        inject_splash_gate(sb)
        _lint_ok = sb.lint()
        if not _lint_ok and sb.lint_rc == 3221225477:
            print("  lint 命中已知 0xC0000005，重试一次…")
            _lint_ok = sb.lint()
        if not _lint_ok:
            print("FAIL 沙箱 lint 未通过（rc=%s）" % (sb.lint_rc,))
            return 1
        env = {"ART_HS_PROBE": "1", "ART_HS_OUT": sb.result,
               "ART_HS_BREADCRUMB": os.path.join(TOOLS, "_art_hotspot_runtime_breadcrumb.txt"),
               "PYTHONIOENCODING": "utf-8"}
        # 本机已实测：多探针并行/新沙箱时 Ren'Py 偶发 0xC0000005（1.1s 退出、入口未进）。
        # 只按「无产物且未进入」重试，最多 3 次；⛔ 有结果后的断言失败绝不重试。
        rc = 0
        _entered = False
        lines = None
        _run_attempts = 0
        for _attempt in range(3):
            _run_attempts = _attempt + 1
            for _p in (sb.result, env["ART_HS_BREADCRUMB"],
                       os.path.join(sb.copy, "traceback.txt")):
                if os.path.exists(_p):
                    os.remove(_p)
            rc = sb.run(env=env, timeout=220)
            _entered = os.path.exists(env["ART_HS_BREADCRUMB"])
            lines = read_result(sb.result)
            print("  真机尝试%d rc=%s 用时=%s ｜ 入口=%s"
                  % (_run_attempts, rc, sb.run_seconds, "已进入" if _entered else "未进入"))
            if lines and _entered:
                break
            if _attempt < 2:
                print("  Ren'Py 沙箱抽风/未进入，重试第%d次…" % (_attempt + 2))
        tb = os.path.join(sb.copy, "traceback.txt")
        if not lines:
            if os.path.exists(tb) and os.path.getsize(tb) > 0:
                print("FAIL 真机 traceback：%s" % io.open(tb, encoding="utf-8", errors="replace").read()[:300].replace("\n", " "))
            print("FAIL 真机无结果文件（%d 次尝试均未进入）" % _run_attempts)
            return 1
        kv = {}
        for line in lines:
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k] = v
        print("  " + " ｜ ".join("%s=%s" % (k, kv[k]) for k in (
            "W", "H", "HS_TOTAL", "GEOM_OK", "CENTER_OK", "BOX_OK", "SCREEN_OK", "OVERLAPS",
            "CLICK_TOTAL", "CLICK_ERRORS", "RESULT",
            "HC_TOTAL", "HC_VISIBLE_W2", "HC_CLICK_TOTAL",
            "HC_W1_VISIBLE", "HC_NO_CLUE_VISIBLE", "HC_RESULT"
        ) if k in kv))
        if kv.get("HC_CLICKED") not in (None, "-"):
            print("    HC_CLICKED=%s" % kv.get("HC_CLICKED"))
        for line in lines:
            if line.startswith("SITE_"):
                print("    " + line)
        if kv.get("ERRORS") not in (None, "-"):
            print("  ERRORS=%s" % kv["ERRORS"])
        if kv.get("HC_CLICK_ERRORS") not in (None, "-"):
            print("  HC_CLICK_ERRORS=%s" % kv["HC_CLICK_ERRORS"])

        checks = [
            ("数据表射程：5 现场/10 热点 id 齐备", ok_scope),
            ("静态覆盖审计：探针清单=数据表全部交互热点", coverage_ok),
            ("真机热点总数=10", kv.get("HS_TOTAL") == "10"),
            ("命中区几何=10（左上角=中心-60px）", kv.get("GEOM_OK") == "10"),
            ("中心点=比例×分辨率=10（0px 误差）", kv.get("CENTER_OK") == "10"),
            ("120×120 命中区完整在屏=10", kv.get("BOX_OK") == "10"),
            ("5 个现场屏真机构建=5", kv.get("SCREEN_OK") == "5"),
            ("同现场 H/R 命中区零重叠", kv.get("OVERLAPS") == "-"),
            ("真鼠标事件命中=10", kv.get("CLICK_TOTAL") == "10"),
            ("10 次点击全部路由到本热点", kv.get("CLICK_ERRORS") == "-"),
            ("运行时无异常", kv.get("ERRORS") == "-"),
            ("§八 探针结论 PASS", kv.get("RESULT") == "PASS"),
            ("ossuary 隐性矛盾热点恰 1 条", kv.get("HC_TOTAL") == "1"),
            ("on_click 指向 l4_contradiction_bloodstain",
             kv.get("HC_ONCLICK") == "call l4_contradiction_bloodstain"),
            ("二周目+三线索可见", kv.get("HC_VISIBLE_W2") == "1"),
            ("HC 命中区几何=1（左上角=中心-60px）", kv.get("HC_GEOM_OK") == "1"),
            ("HC 中心点=比例×分辨率（0px 误差）", kv.get("HC_CENTER_OK") == "1"),
            ("HC 120×120 命中区完整在屏=1", kv.get("HC_BOX_OK") == "1"),
            ("HC 真鼠标点击路由=1", kv.get("HC_CLICK_TOTAL") == "1"),
            ("HC 点击落在 ossuary:obs_bloodstain",
             kv.get("HC_CLICKED") == "ossuary:obs_bloodstain"),
            ("一周目不可见且不路由",
             kv.get("HC_W1_VISIBLE") == "0" and kv.get("HC_W1_CLICK_TOTAL") == "0"),
            ("二周目缺 H06 不可见且不路由",
             kv.get("HC_NO_CLUE_VISIBLE") == "0" and kv.get("HC_NO_CLUE_CLICK_TOTAL") == "0"),
            ("HC 结论 PASS", kv.get("HC_RESULT") == "PASS"),
        ]
        failed = [name for name, ok in checks if not ok]
        if failed:
            print("FAIL 断言未过：%s" % "；".join(failed))
            return 1
        print("✅ PASS 真机 5 现场/10 热点命中几何全部成立；ossuary 隐性矛盾二周目门控+点击成立")
        return 0
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("FAIL 探针执行异常：%r" % (e,))
        return 1
    finally:
        sb.clean()


if __name__ == "__main__":
    sys.exit(main())
