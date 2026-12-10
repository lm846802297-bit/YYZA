#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照（沙箱）：tools/check_spawn_env_wide.py（判据 35ek／35fq）。

注入＝往沙箱副本塞一个「非 `_` 前缀脚本，spawn python 无模块级 env 且调用缺 env=」
⇒ 筛查器必须转红（rc=0→1）且点名该文件。
⛔ 只改沙箱副本（镜像 tools/ 全量 .py 太重 ⇒ 本器判定只依赖「被扫文件本身」，
镜像门禁＋被扫文件＋其 import 依赖即可——本器 import check_encoding_guard，
沙箱里必须带上）。
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import remove_safe  # 判据 35tw：os.remove 同样触发 audit hook

# 🔴 35nn/35hk（筛查器外扩批实证）：本件 spawn 子进程（对照里跑门禁）⇒ 必须给
# 子进程 UTF-8 环境——否则被自己立的筛查器点 FATAL（2026-10-19 实测自吞）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

VICTIM = "zz_ctrl_injected_bare_spawner.py"
# A 场景：spawn python、无模块级 guard、**调用也不带 encoding=** ⇒ 必须 FATAL。
VICTIM_SRC = '''# -*- coding: utf-8 -*-
import subprocess, sys, os
r = subprocess.run([sys.executable, "-c", "print(1)"],
                   capture_output=True, text=True)
print(r.returncode)
'''

# D 场景（判据 35ek·补 · 2026-11-02 · 主人 m05351①）：与 A 同型，但父端**逐调用显式
# `encoding="utf-8"`** ⇒ 必须**不**报 FATAL（降级到 INFO「已证无崩面」）。
VICTIM_UTF8_SRC = '''# -*- coding: utf-8 -*-
import subprocess, sys, os
r = subprocess.run([sys.executable, "-c", "print(1)"],
                   capture_output=True, text=True, encoding="utf-8")
print(r.returncode)
'''

# E 场景（判据 35ek·补 · 2026-11-02 · 主人 m06048①）：与 D 同型，但 `encoding=` 指向
# **变量**而非字符串常量 ⇒ `utf8_encoding_lines()` 只认常量 ⇒ 必须**仍**报 FATAL。
#   钉的是「解不清不判」这条口径：将来若有人把判据放宽成「有 encoding= 就算安全」，
#   本场景会立刻翻红。
VICTIM_ENCVAR_SRC = '''# -*- coding: utf-8 -*-
import subprocess, sys, os
ENC = "utf-8"
r = subprocess.run([sys.executable, "-c", "print(1)"],
                   capture_output=True, text=True, encoding=ENC)
print(r.returncode)
'''

# B 场景（判据 35ss·补9）：模块级 guard **在位**，但 spawn 传裸字典 ⇒ guard 被整个替换掉。
# ⛔ 这一档正是核 D／FATAL 档（只看「有没有传 env=」）抓不到的同型假红。
VICTIM_ENVDICT_SRC = '''# -*- coding: utf-8 -*-
import os, subprocess, sys
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
env = {"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
r = subprocess.run([sys.executable, "-c", "print(1)"],
                   capture_output=True, text=True, encoding="utf-8", env=env)
print(r.returncode)
'''

# C 场景（阴性对照）：`{**os.environ, UTF-8 键}` ⇒ 必须**不**被点名（防误报）。
VICTIM_ENVOK_SRC = '''# -*- coding: utf-8 -*-
import os, subprocess, sys
env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
r = subprocess.run([sys.executable, "-c", "print(1)"],
                   capture_output=True, text=True, encoding="utf-8", env=env)
print(r.returncode)
'''

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="ctrl_spawn_wide_") as tmp:
        # 沙箱：门禁＋其 import 依赖＋被扫注入件
        for fn in ("check_spawn_env_wide.py", "check_encoding_guard.py"):
            dst = os.path.join(tmp, fn)
            io.open(dst, "wb").write(io.open(os.path.join(HERE, fn), "rb").read())
        # 🔴 基线：门禁源码在真实 tools/ 里跑（--root 不被本器支持 ⇒ 用 import 面隔离：
        #    门禁以 __file__ 定位 TOOLS ⇒ 沙箱里放它即扫沙箱）
        p = subprocess.run([sys.executable, os.path.join(tmp, "check_spawn_env_wide.py")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        base_rc = p.returncode
        # 注入
        io.open(os.path.join(tmp, VICTIM), "w", encoding="utf-8", newline="").write(VICTIM_SRC)
        p2 = subprocess.run([sys.executable, os.path.join(tmp, "check_spawn_env_wide.py")],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
        mut_rc = p2.returncode
        named = VICTIM in (p2.stdout or "")

    ok = (base_rc == 0 and mut_rc == 1 and named)
    print("base_rc=%s → mut_rc=%s（Δ=%+d）点名=%s"
          % (base_rc, mut_rc, mut_rc - base_rc, named))
    # ── 判据 35ss·补9（2026-10-25）：新增「env= 已给但不可证 UTF-8」两场景 ──
    # B：模块级 guard 在位，但 spawn 传**裸字典**（guard 被整个替换掉）⇒ 必须点名且走 ENV 档
    # C：`{**os.environ, "PYTHONIOENCODING": "utf-8"}` ⇒ **必须不点名**（阴性对照，防误报）
    envb = envc = None
    try:
        with tempfile.TemporaryDirectory(prefix="ctrl_spawn_wide_env_") as tmp2:
            for fn in ("check_spawn_env_wide.py", "check_encoding_guard.py"):
                io.open(os.path.join(tmp2, fn), "wb").write(
                    io.open(os.path.join(HERE, fn), "rb").read())
            p0 = subprocess.run([sys.executable, os.path.join(tmp2, "check_spawn_env_wide.py")],
                                capture_output=True, text=True, encoding="utf-8",
                                errors="replace")
            for tag, src in (("B", VICTIM_ENVDICT_SRC), ("C", VICTIM_ENVOK_SRC)):
                vp = os.path.join(tmp2, "zz_ctrl_injected_%s.py" % tag.lower())
                io.open(vp, "w", encoding="utf-8", newline="").write(src)
                pv = subprocess.run([sys.executable, os.path.join(tmp2, "check_spawn_env_wide.py")],
                                    capture_output=True, text=True, encoding="utf-8",
                                    errors="replace")
                out = pv.stdout or ""
                named_v = os.path.basename(vp) in out
                got = {"rc": pv.returncode, "named": named_v,
                       "env_class": "ENV 不可证候选" in out}
                remove_safe(vp)
                if tag == "B":
                    envb = got
                else:
                    envc = got
            base2 = p0.returncode
    except OSError as e:
        print("!! 沙箱异常：%s" % e)
        base2 = None
    print("base2_rc=%s ｜ B 裸字典 rc=%s 点名=%s ENV档=%s"
          % (base2, envb and envb["rc"], envb and envb["named"], envb and envb["env_class"]))
    print("         C os.environ+UTF-8 rc=%s 点名=%s（必须 False）"
          % (envc and envc["rc"], envc and envc["named"]))
    ok_env = (base2 == 0 and envb is not None and envb["rc"] == 1 and envb["named"]
              and envb["env_class"] and envc is not None and not envc["named"])

    # ── 判据 35ek·补（2026-11-02 · 主人 m05351①）：D 场景 ──
    # 与 A 同型（spawn python／无模块级 guard／调用缺 env=），但父端**逐调用显式
    # `encoding="utf-8"`** ⇒ 必须**不**报 FATAL（降级 INFO），且该文件要出现在 INFO 档里。
    envd = None
    try:
        with tempfile.TemporaryDirectory(prefix="ctrl_spawn_wide_utf8_") as tmp3:
            for fn in ("check_spawn_env_wide.py", "check_encoding_guard.py"):
                io.open(os.path.join(tmp3, fn), "wb").write(
                    io.open(os.path.join(HERE, fn), "rb").read())
            vp = os.path.join(tmp3, "zz_ctrl_injected_utf8.py")
            io.open(vp, "w", encoding="utf-8", newline="").write(VICTIM_UTF8_SRC)
            pd = subprocess.run([sys.executable, os.path.join(tmp3, "check_spawn_env_wide.py")],
                                capture_output=True, text=True, encoding="utf-8",
                                errors="replace")
            outd = pd.stdout or ""
            envd = {"rc": pd.returncode,
                    "fatal": "FATAL 候选" in outd and os.path.basename(vp) in outd,
                    "info": "INFO（已证无崩面）" in outd and os.path.basename(vp) in outd}
            remove_safe(vp)
    except OSError as e:
        print("!! 沙箱异常：%s" % e)
        envd = None
    print("         D encoding=utf-8 无 env rc=%s FATAL=%s INFO=%s（FATAL 必须 False）"
          % (envd and envd["rc"], envd and envd["fatal"], envd and envd["info"]))
    ok_utf8 = (envd is not None and not envd["fatal"] and envd["info"])

    # ── 判据 35ek·补（2026-11-02 · 主人 m06048①）：E 场景（反向钉）──
    # `encoding=` 指向变量 ⇒ 必须**仍**报 FATAL（`utf8_encoding_lines` 只认字符串常量）。
    enve = None
    try:
        with tempfile.TemporaryDirectory(prefix="ctrl_spawn_wide_encvar_") as tmp4:
            for fn in ("check_spawn_env_wide.py", "check_encoding_guard.py"):
                io.open(os.path.join(tmp4, fn), "wb").write(
                    io.open(os.path.join(HERE, fn), "rb").read())
            vp = os.path.join(tmp4, "zz_ctrl_injected_encvar.py")
            io.open(vp, "w", encoding="utf-8", newline="").write(VICTIM_ENCVAR_SRC)
            pe = subprocess.run([sys.executable, os.path.join(tmp4, "check_spawn_env_wide.py")],
                                capture_output=True, text=True, encoding="utf-8",
                                errors="replace")
            oute = pe.stdout or ""
            enve = {"rc": pe.returncode,
                    "fatal": "FATAL 候选" in oute and os.path.basename(vp) in oute}
            remove_safe(vp)
    except OSError as e:
        print("!! 沙箱异常：%s" % e)
        enve = None
    print("         E encoding=变量 无 env rc=%s FATAL=%s（FATAL 必须 True）"
          % (enve and enve["rc"], enve and enve["fatal"]))
    ok_encvar = (enve is not None and enve["fatal"])

    if ok and ok_env and ok_utf8 and ok_encvar:
        print("✅ 对照成立：裸 spawn / 裸字典 env 均被当场打红并点名；os.environ+UTF-8 不误报；"
              "逐调用 encoding=utf-8 不报 FATAL（降级 INFO）；encoding=变量仍报 FATAL（反向钉）")
        sys.exit(0)
    print("❌ 对照失效（基线 %s／inject %s／点名 %s／新增：base2 %s，B %s，C %s，D %s，E %s）"
          % (base_rc, mut_rc, named, base2, envb, envc, envd, enve))
    sys.exit(1)
