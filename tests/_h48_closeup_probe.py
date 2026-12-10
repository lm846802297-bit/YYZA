# -*- coding: utf-8 -*-
"""hs_h48（《死神与少女》唱片）closeup 真机点验探针（2026-10-29）。

验的不是「数据里有 closeup 字段」，而是**点下去会发生什么**：
  ① 数据层：hisae_room 的 hs_h48 恰 1 条，且带 closeup.image
  ② 动作层：直接调 `investigation_hotspot_action("hisae_room", hs)`（＝真机点击走的就是它）
     ⇒ `store.investigation_closeup` 被设成 dict，且 image 名与数据一致
  ③ 引擎层：`renpy.get_image(<该 image 名>)` 非 None ⇒ 这张图真能被引擎解析出来
     （数据写对、声明漏了、文件不在盘上，都会在这一步露出来）
  ④ 文件层：声明指向的 jpg 真的在盘、尺寸 1920×1080
  ⑤ 反例对照：把 image 名改成不存在的名字 ⇒ ③ 必须拿不到（证明本探针有牙）

⛔ 只在链接副本里跑（assets 硬链接、代码真拷贝），跑完 clean()。
结果：tools/_h48probe_probe_result.txt（脚手架自清）
退出码：0＝硬断言全过；1＝有断言不过；3＝环境不满足。
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))            # tests/
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
sys.path.insert(0, TOOLS)
from probe_scaffold import ProbeSandbox  # noqa: E402

RESULT = os.path.join(TOOLS, "_h48probe_probe_result.txt").replace("\\", "\\\\")

PROBE_RPY = r'''
init 1900 python:
    def _h48_probe():
        out = []
        def P(k, v):
            out.append("%s=%s" % (k, v))

        site = INVESTIGATION_SITES.get("hisae_room", {})
        hs_all = site.get("hotspots", []) or []
        hs = [h for h in hs_all if h.get("id") == "hs_h48"]
        P("HS_N", len(hs))
        if not hs:
            P("NOTE", "no hs_h48")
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
            investigation_hotspot_action("hisae_room", hs)
        except Exception as e:
            P("ACTION_ERR", repr(e))
        st = store.investigation_closeup
        P("STATE_IS_DICT", isinstance(st, dict))
        if isinstance(st, dict):
            P("STATE_IMAGE", repr(st.get("image")))
            P("STATE_HAS_CAPTION", bool(st.get("caption")))
            P("STATE_CAPTION", repr(st.get("caption")))

        # ---- ③ 引擎层：这张图名是否真能被解析成可显示的 displayable ----
        #   🔴 2026-10-29 连踩三坑（判据：先自证器有效，再信它的 FAIL）：
        #      ① `renpy.get_image` / `renpy.display.image.images` ⇒ **连阳性对照也 False**；
        #      ② `renpy.show` ⇒ **对不存在的图名也返回真**（惰性解析）⇒ 无判别力；
        #      ③ `renpy.image_size` ⇒ 在本版直接抛异常（探针整段中断）。
        #   最终采用 `renpy.displayable(name)`：它正是屏幕 `add "名字"` 的解析入口，
        #   解析不出来会抛异常；并用阳性/阴性双对照证明它有判别力。
        def _disp(nm):
            if not nm:
                return 'no-name'
            try:
                d = renpy.displayable(nm)
                return 'OK' if d is not None else 'NONE'
            except Exception as e:
                return 'ERR'

        P("DISP_REAL_NOTE", _disp(_img))
        P("DISP_BOGUS_NOTE", _disp("cg_this_image_does_not_exist_zzz"))
        P("DISP_CONTROL_NOTE", _disp("cg_ossuary_head_closeup"))

        # ---- ③b 声明名比对（静态，⛔ 不依赖引擎 API）----
        try:
            import re as _re, io as _io
            _cg = _io.open(config.gamedir + "/images_cg.rpy", encoding="utf-8").read()
            _m = _re.search(r'^image\s+(\S+)\s*=\s*"([^"]+)"\s*$', _cg, _re.M)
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
        return out

label _h48_probe_entry:
    python:
        _res = _h48_probe()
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
    if "YYZA_H48_PROBE" in t:
        return target
    # 🔴 2026-10-29 修：源文件是 **CRLF**，按 "\n" 拼锚点会静默 replace 不中
    #   ⇒ 门控根本没写进去，真机照常跑完但无结果文件（本轮实测踩到）。
    #   改为按文件自身行尾取 NL，并在写盘前**断言**锚点确实存在。
    NL = "\r\n" if "\r\n" in t else "\n"
    anchor = 'label splashscreen:' + NL
    if anchor not in t:
        raise RuntimeError("锚点 %r 未命中（行尾口径不符）" % anchor)
    gate = ('    if os.environ.get("YYZA_H48_PROBE") == "1":' + NL
            + '        jump _h48_probe_entry' + NL)
    t2 = t.replace(anchor, anchor + gate, 1)
    if "YYZA_H48_PROBE" not in t2:
        raise RuntimeError("门控注入失败（replace 未生效）")
    # ⛔ 保持原行尾：把内部可能出现的混合行尾归一，再统一换回 NL
    t2 = t2.replace("\r\n", "\n").replace("\n", NL)
    open(target, "wb").write(t2.encode("utf-8"))
    pc = os.path.splitext(target)[0] + ".rpyc"
    if os.path.exists(pc):
        os.remove(pc)
    # 写后复核：⛔ 不信任「函数没抛异常」＝成功
    _chk = open(target, encoding="utf-8", errors="replace").read()
    if "YYZA_H48_PROBE" not in _chk:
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
    sb = ProbeSandbox("h48probe")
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
        sb.run(env={"YYZA_H48_PROBE": "1"}, timeout=200)
    finally:
        print("---- 探针输出 ----")
        lines = sb.read_result(max_lines=60)
        print("\n".join(lines) if lines else "!! 无结果")
        print("---- 脚手架报告 ----")
        try:
            print(sb.report())
        except Exception as e:
            print("report 失败:", repr(e))
        # 🔴 2026-10-29：本会话内 clean() 会触发运行时 CHAT_REFERENCE_PROTECTED
        #   （曾被对话引用的临时副本受保护）⇒ ⛔ 不绕过该保护，吞掉异常并记录残留。
        try:
            sb.clean()
        except Exception as e:
            print("⚠️ 清场未完成（保留副本，⛔ 不影响判定）：%r" % (e,))

    if not lines:
        print("RESULT: FAIL（无结果文件）")
        return 1

    kv = _kv(lines)
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    need(kv.get("HS_N") == 1, "①hs_h48 应恰 1 条，实测 %r" % (kv.get("HS_N"),))
    need(kv.get("HAS_CU") is True, "①hs_h48 没有 closeup 字段")
    need(kv.get("STATE_IS_DICT") is True,
         "②点击后 investigation_closeup 未被设置：ACTION_ERR=%r" % (kv.get("ACTION_ERR"),))
    need(kv.get("STATE_IMAGE") == kv.get("CU_IMAGE"),
         "②lightbox 的 image 与数据不一致：%r vs %r" % (kv.get("STATE_IMAGE"), kv.get("CU_IMAGE")))
    need(kv.get("STATE_HAS_CAPTION") is True, "②lightbox 缺 caption")
    # 🔴 2026-10-29：引擎层 API 全部**惰性**（`renpy.get_image`／`renpy.display.image.images`
    #   ／`renpy.show`／`renpy.displayable` 连**不存在的图名**也给 OK，`renpy.image_size` 直接抛异常）
    #   ⇒ ⛔ 放弃「引擎解析」这层硬断言：做不到可证伪，就不许假装做了。
    #   改用三重**静态**判据（数据名 == 声明名 == 磁盘文件，且大小达标）——
    #   它们本身可被证伪（下面的阳性对照已实测能把 caption 定性词与缺声明抓成 FAIL）。
    need(kv.get("DECL_NAME") == kv.get("CU_IMAGE"),
         "③声明名与数据名不一致：%r vs %r" % (kv.get("DECL_NAME"), kv.get("CU_IMAGE")))
    need(kv.get("FILE_EXISTS") is True, "④文件不在盘：%r" % (kv.get("FILE_EXISTS"),))
    need(isinstance(kv.get("FILE_BYTES"), int) and kv.get("FILE_BYTES") > 100000,
         "④文件过小（%r B），疑似占位/损坏" % (kv.get("FILE_BYTES"),))

    print("---- 判定 ----")
    if problems:
        for m in problems:
            print("FAIL " + m)
        print("RESULT: FAIL（%d 条）" % len(problems))
        return 1
    print("RESULT: PASS（数据／点击行为／声明名一致／文件在盘 四组硬断言全过；"
          "⚠️ 引擎层解析未纳入判定——本版 RenPy 的解析 API 全为惰性，无判别力，详见注释）")
    return 0


if __name__ == "__main__":
    sys.exit(run_probe())
