#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ctrl_env_doctor.py —— env_doctor.py 射程自检（判据 35ny）的阳性对照

为什么存在（判据 35jm「恒绿不可信」）
----------------------------------------------------------------------------
`env_doctor.py` 已登记为 screen，其 `self_check()` 保证【5】段硬编码 aux 清单没被削。
但「打了勾不等于器有效」——若 self_check 的逻辑写错（比如把塌下限误判成合规），
它就会恒绿而清单已坏。本器用白盒喂参数直接测 `self_check()`，验证它在该红时真的红。

⛔ 本器只 import 模块、⛔ 不 spawn 真进程、⛔ 不改仓库、⛔ 不写任何文件。
✅ 退出码 0 = 全部对照命中（阳性对照成立）；1 = 有对照未命中。

用法：python tools/ctrl_env_doctor.py
"""
import importlib.util
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

_TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_TOOLS)
CHECK = os.path.join(_TOOLS, "env_doctor.py")


def _load():
    """把 env_doctor.py 作为模块加载（⛔ 不执行 `if __name__ == "__main__"`）"""
    spec = importlib.util.spec_from_file_location("env_doctor", CHECK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_self_check_logic():
    """白盒：直接喂参数测 env_doctor.self_check 的五个关键行为。

    返回 (n_pass, n_fail, details)
    """
    mod = _load()
    sc = mod.self_check
    label = mod._label_of if hasattr(mod, "_label_of") else None
    anchors = mod.ANCHOR_AUX
    n = 0
    fail = 0
    d = []

    def ck(name, ok, detail=""):
        nonlocal n, fail
        n += 1
        if not ok:
            fail += 1
        d.append(("PASS " if ok else "FAIL ") + name + (" " + detail if detail else ""))

    # ① 正常世界不红：aux 5 条、probe 5 个全在
    good_aux = [
        r"C:\Users\84680\.workbuddy\binaries\python\envs\wm\Scripts\python.exe",
        r"C:\Users\84680\.workbuddy\binaries\python\envs\imgproc\Scripts\python.exe",
        r"C:\Users\84680\.workbuddy\binaries\python\envs\ocr\Scripts\python.exe",
        r"C:\Users\84680\.workbuddy\binaries\python\envs\default\Scripts\python.exe",
        r"C:\yyza_tts\.venv\Scripts\python.exe",
    ]
    good_probe = ("numpy", "cv2", "PIL", "scipy", "reportlab")
    f, _ = sc(good_aux, good_probe, True)
    ck("① 正常世界不红", not f, "fails=%d" % len(f))

    # ② 塌下限必红：只给 1 条 aux、1 个 probe
    f, _ = sc(good_aux[:1], good_probe[:1], True)
    ck("② 塌下限必红", len(f) >= 2,
       "塌下限命中=%s" % any("塌到" in x for x in f))

    # ③ 锚点丢 1 个必红且点名类别（35ny 核心：⛔ 不能只报"有缺"不报"缺了啥"）
    lost = good_aux[0]
    f, _ = sc(good_aux[1:], good_probe, True)
    cat_hit = any(lost in x and ("去水印" in x or "未分类" in x) for x in f)
    ck("③ 锚点丢 1 个必红且点名", cat_hit, "命中=%s" % cat_hit)

    # ④ 传 set（旧喂法）兜底「未分类」且不崩
    if label:
        ck("④ 非 dict 锚点兜底未分类", label(set(), "任意") == "未分类"
           and label(None, "任意") == "未分类")
    else:
        ck("④ _label_of 存在", False, "模块缺 _label_of")

    # ⑤ 沙箱侧跳过（判据 35je：sandbox_base 放临时目录 ⇒ 不卡下限）
    f, line = sc([], (), False)
    ck("⑤ 沙箱侧跳过", not f and line is None,
       "line=%r" % (line,))

    # ⑥ 现役 TTS 锚点（2026-12-23 QA228）：删掉 TTS env 行 ⇒ 必红且点名 TTS 现役 env
    tts = r"C:\yyza_tts\.venv\Scripts\python.exe"
    no_tts = [p for p in good_aux if p != tts]
    f, _ = sc(no_tts, good_probe, True)
    tts_hit = any(tts in x and "TTS" in x for x in f)
    ck("⑥ TTS 现役锚点丢失必红且点名", tts_hit, "命中=%s" % tts_hit)

    return n, fail, d


def main():
    print("=" * 78)
    print("ctrl_env_doctor.py —— env_doctor.py 射程自检（判据 35ny）阳性对照")
    print("=" * 78)
    n, fail, d = check_self_check_logic()
    for row in d:
        print("  " + row)
    print("-" * 78)
    print("对照总结：%s（%d 项）" % ("PASS" if fail == 0 else "FAIL", n))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())