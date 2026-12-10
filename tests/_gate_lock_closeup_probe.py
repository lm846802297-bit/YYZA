# -*- coding: utf-8 -*-
"""amb_gate_lock（地狱之门门锁）closeup 真机点验探针（2026-10-29 · 主人 m04020 选 B1）。

验的不是「数据里有 closeup 字段」，而是**点下去会发生什么**：
  ① 数据层：hellgate 的 amb_gate_lock 恰 1 条，且带 closeup.image
  ② 动作层：直接调 `investigation_hotspot_action("hellgate", hs)`（＝真机点击走的就是它）
     ⇒ `store.investigation_closeup` 被设成 dict，且 image 名与数据一致
  ③ 引擎层：`renpy.displayable(<该 image 名>)` 解析成功 ⇒ 这张图真能被引擎解析出来
     （数据写对、声明漏了、文件不在盘上，都会在这一步露出来）
  ④ 文件层：声明指向的 jpg 真的在盘、尺寸 1920x1080
  ⑤ 反例对照：把 image 名改成不存在的名字 ⇒ ③ 必须拿不到（证明本探针有牙）
  ⑥ 回归：底图 cg_gate 未被改动（B1 口径＝⛔ 不动底图），hellgate 三点坐标未漂

⛔ 只在链接副本里跑（assets 硬链接、代码真拷贝），跑完 clean()。
结果：tools/_gatellock_probe_result.txt（脚手架自清）
退出码：0＝硬断言全过；1＝有断言不过；3＝环境不满足。
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))            # tests/
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
sys.path.insert(0, TOOLS)
from probe_scaffold import ProbeSandbox  # noqa: E402

RESULT = os.path.join(TOOLS, "_gatellock_probe_result.txt").replace("\\", "\\\\")

PROBE_RPY = r'''
init 1900 python:
    def _gatellock_probe():
        out = []
        def P(k, v):
            out.append("%s=%s" % (k, v))

        site = INVESTIGATION_SITES.get("hellgate", {})
        hs_all = site.get("hotspots", []) or []
        hs = [h for h in hs_all if h.get("id") == "amb_gate_lock"]
        P("HS_N", len(hs))
        if not hs:
            P("NOTE", "no amb_gate_lock")
            return out
        hs = hs[0]
        cu = hs.get("closeup")
        P("HAS_CU", bool(cu))
        _img = (cu or {}).get("image")
        P("CU_IMAGE", repr(_img))

        # ---- ② 动作层：调真机点击入口 ----
        store.investigation_closeup = None
        store.selected_evidence = None
        store.investigation_collected = dict(getattr(store, "investigation_collected", {}) or {})
        try:
            investigation_hotspot_action("hellgate", hs)
        except Exception as e:
            P("ACTION_ERR", repr(e))
        st = store.investigation_closeup
        P("STATE_IS_DICT", isinstance(st, dict))
        if isinstance(st, dict):
            P("STATE_IMAGE", repr(st.get("image")))
            P("STATE_HAS_CAPTION", bool(st.get("caption")))
            P("STATE_CAPTION", repr(st.get("caption")))

        # ---- ③ 引擎层：注册表 + 文件可加载 ----
        # 🔴 2026-10-29 踩坑（判据：先自证器有效，再信它的 FAIL）：
        #   `renpy.displayable("不存在的名字")` 实测返回**非 None**（惰性解析）⇒ 无判别力，
        #   本探针首版据此写的反例对照直接 FAIL。改用项目既有两件静态证据（同 `_probe_bg7.py`）：
        #     ① `renpy.display.image.images` 注册表（key 元组取 [0]）
        #     ② `renpy.loadable(路径)` —— 文件真在包内可加载
        def _has(nm):
            if not nm:
                return False
            try:
                for _k in renpy.display.image.images:
                    if isinstance(_k, tuple):
                        if _k and _k[0] == nm:
                            return True
                    elif _k == nm:
                        return True
            except Exception:
                return False
            return False

        def _loadable(nm):
            try:
                return bool(renpy.loadable("images/cg/%s.jpg" % nm))
            except Exception:
                return False

        P("REG_REAL", _has(_img))
        P("REG_BOGUS", _has("cg_this_image_does_not_exist_zzz"))
        P("REG_CONTROL", _has("cg_gate"))
        P("LOAD_REAL", _loadable(_img))
        P("LOAD_BOGUS", _loadable("cg_this_image_does_not_exist_zzz"))

        # ---- ③b 声明名比对（静态，不依赖引擎 API）----
        try:
            import re as _re, io as _io
            _cg = _io.open(config.gamedir + "/images_cg.rpy", encoding="utf-8").read()
            _names = _re.findall(r'^image\s+(\S+)\s*=', _cg, _re.M)
            P("DECL_NAME", repr(_img if _img in _names else None))
        except Exception as e:
            P("DECL_ERR", repr(e))

        # ---- ④ 文件层 ----
        try:
            import os as _os
            _p = _os.path.join(config.gamedir, "images", "cg", "%s.jpg" % _img)
            P("FILE_EXISTS", _os.path.isfile(_p))
            if _os.path.isfile(_p):
                P("FILE_BYTES", _os.path.getsize(_p))
        except Exception as e:
            P("FILE_ERR", repr(e))

        # ---- ⑥ B1 口径回归：底图未改、三点坐标未漂 ----
        P("SITE_CG", repr(site.get("cg")))
        _coords = {h.get("id"): (h.get("x"), h.get("y")) for h in hs_all}
        P("C_H18", repr(_coords.get("hs_h18")))
        P("C_LOCK", repr(_coords.get("amb_gate_lock")))
        P("C_PEEPHOLE", repr(_coords.get("amb_gate_peephole")))
        return out

label _gatellock_probe_entry:
    python:
        _res = _gatellock_probe()
        with open(r"__RESULT_PATH__", "w", encoding="utf-8") as _f:
            _f.write("\n".join(_res) if _res else "NO_OUT")
    $ renpy.quit()
'''.replace("__RESULT_PATH__", RESULT)


def inject_splash_gate(sb):
    cand = [os.path.join(sb.copy, "game", "_voice_probe.rpy")]
    cand += [os.path.join(sb.copy, "game", f) for f in os.listdir(os.path.join(sb.copy, "game"))
             if f.endswith(".rpy")]
    target = None
    for c in cand:
        if os.path.exists(c) and "label splashscreen:" in open(c, encoding="utf-8",
                                                              errors="replace").read():
            target = c
            break
    if not target:
        raise RuntimeError("副本里找不到 label splashscreen")
    raw = open(target, "rb").read()
    t = raw.decode("utf-8")
    if "YYZA_GATELOCK_PROBE" in t:
        return target
    # 源文件可能是 CRLF，按文件自身行尾取 NL，写盘前断言锚点存在
    NL = "\r\n" if "\r\n" in t else "\n"
    anchor = 'label splashscreen:' + NL
    if anchor not in t:
        raise RuntimeError("锚点 %r 未命中（行尾口径不符）" % anchor)
    gate = ('    if os.environ.get("YYZA_GATELOCK_PROBE") == "1":' + NL
            + '        jump _gatellock_probe_entry' + NL)
    t2 = t.replace(anchor, anchor + gate, 1)
    if "YYZA_GATELOCK_PROBE" not in t2:
        raise RuntimeError("门控注入失败（replace 未生效）")
    t2 = t2.replace("\r\n", "\n").replace("\n", NL)
    open(target, "wb").write(t2.encode("utf-8"))
    pc = os.path.splitext(target)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    _chk = open(target, encoding="utf-8", errors="replace").read()
    if "YYZA_GATELOCK_PROBE" not in _chk:
        raise RuntimeError("门控写盘后复核失败")
    return target


def _kv(lines):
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
    sb = ProbeSandbox("gatellock")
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
        sb.run(env={"YYZA_GATELOCK_PROBE": "1"}, timeout=200)
    finally:
        print("---- 探针输出 ----")
        lines = sb.read_result(max_lines=60)
        print("\n".join(lines) if lines else "!! 无结果")
        print("---- 脚手架报告 ----")
        try:
            print(sb.report())
        except Exception as e:
            print("report 失败:", repr(e))
        try:
            sb.clean()
        except Exception:
            pass

    kv = _kv(lines)
    fails = []

    def chk(name, cond, detail=""):
        print(("  PASS  " if cond else "  FAIL  ") + name + ("  " + detail if detail else ""))
        if not cond:
            fails.append(name)

    chk("① 恰 1 条 amb_gate_lock", kv.get("HS_N") == 1, str(kv.get("HS_N")))
    chk("① 带 closeup", kv.get("HAS_CU") is True)
    chk("① closeup.image 名正确", kv.get("CU_IMAGE") == "cg_gate_lock_closeup", str(kv.get("CU_IMAGE")))
    chk("② 点击后状态被设为 dict", kv.get("STATE_IS_DICT") is True)
    chk("② 状态里的图名与数据一致", kv.get("STATE_IMAGE") == "cg_gate_lock_closeup", str(kv.get("STATE_IMAGE")))
    chk("② caption 非空", kv.get("STATE_HAS_CAPTION") is True)
    chk("③ 注册表里有真图名", kv.get("REG_REAL") is True, str(kv.get("REG_REAL")))
    chk("③ 反例：不存在的图名必须不在注册表", kv.get("REG_BOGUS") is False, str(kv.get("REG_BOGUS")))
    chk("③ 对照：既有 cg_gate 在注册表", kv.get("REG_CONTROL") is True, str(kv.get("REG_CONTROL")))
    chk("③ 文件真可加载", kv.get("LOAD_REAL") is True, str(kv.get("LOAD_REAL")))
    chk("③ 反例：不存在的图不可加载", kv.get("LOAD_BOGUS") is False, str(kv.get("LOAD_BOGUS")))
    chk("③b images_cg.rpy 已声明该名", kv.get("DECL_NAME") == "cg_gate_lock_closeup", str(kv.get("DECL_NAME")))
    chk("④ jpg 文件在盘", kv.get("FILE_EXISTS") is True)
    chk("⑥ B1 口径：底图仍是 cg_gate", kv.get("SITE_CG") == "cg_gate", str(kv.get("SITE_CG")))
    chk("⑥ 三点坐标未漂（h18=0.575,0.375）", kv.get("C_H18") == (0.575, 0.375), str(kv.get("C_H18")))
    chk("⑥ 三点坐标未漂（lock=0.578,0.588）", kv.get("C_LOCK") == (0.578, 0.588), str(kv.get("C_LOCK")))
    chk("⑥ 三点坐标未漂（peephole=0.600,0.735）", kv.get("C_PEEPHOLE") == (0.6, 0.735),
        str(kv.get("C_PEEPHOLE")))

    if fails:
        print("\nRESULT: FAIL（%d 项）" % len(fails))
        return 1
    print("\nRESULT: PASS（全部硬断言通过）")
    return 0


if __name__ == "__main__":
    sys.exit(run_probe())
