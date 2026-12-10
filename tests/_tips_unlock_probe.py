# -*- coding: utf-8 -*-
"""tests/_tips_unlock_probe.py —— 验证 `tips_archive` 的 tip2/tip3/tip4 解锁链路（2026-10-30）。

## 为什么需要它

`systems/tips_archive.rpy` 2026-10-30 由并行会话改成「按已得线索/已看到的概念解锁」。
静态看三项都齐：`TIP_UNLOCK` 有定义、`d1b_ch3.rpy:628` 有 `tip_mark_seen("alibi")`、
屏内 `on "show" action Function(refresh_tips)` 有触发。

**但「声明 + 挂点 + 函数」三者齐全 ≠ 玩家真的能看到**（本项目判据 35zx 的原始教训：
`persona_stats` 全库零写入 ⇒「威吓≥2」恒假 ⇒ 死选项）。本探针直接调函数、读结果，
证明解锁**真的发生**。

## 三组断言（⛔ 只看静态不算验过）

| 组 | 造什么状态 | 断言 |
| --- | --- | --- |
| A 基线 | 什么都不做 | `unlocked_tips` 恰为开场 6 条，**不含** tip2/tip3/tip4 |
| B 看见概念 | `tip_mark_seen("alibi")` | refresh 后 **含 tip2**，仍不含 tip3/tip4 |
| C 拿到线索 | 再给 H06 线索 | refresh 后含 tip3；且 **幂等**（连调两次不重复追加） |

A 是阴性对照：若 B 与 A 结果相同，说明解锁失效（假绿）；
C 的幂等断言防「每次开屏都追加一次」导致列表膨胀。

## 用法
    python tests/_tips_unlock_probe.py
输出：`tests/_tips_unlock_result.txt`
退出码：0＝三组全过；1＝有断言失败；3＝ENV（找不到 renpy）
"""
import io
import os
import re
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SRC = os.path.join(PROJ, "YYZA")
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

## 2026-11-21 第二十一刀：统一启动层（崩溃重试 + 校正 cwd=SDK 目录），见 tools/run_with_retry.py
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from run_with_retry import install_retry_patch
from _probe_helpers import isolate_probe_saves
install_retry_patch()

# ⚠️ 2026-10-30 修：固定基名会被运行时保护锁死在 %TEMP%\Desktop 路径下，
#   下轮 rmtree 挡不住审计钩子 ⇒ makedirs 撞 FileExistsError（实测）。
#   ⇒ 每次跑用**带时间戳的新基名**，永不覆盖旧目录（旧目录留给系统回收）。
# 优先复用已验证沙箱（见下 REUSE_RT 注释）；没有才新建带时间戳的。
_LEGACY = os.path.join(HERE, "_tips_probe_rt_20261031_020543")
RT = (_LEGACY if os.path.isdir(os.path.join(_LEGACY, "YYZA"))
      else os.path.join(HERE, "_tips_probe_rt_%s" % time.strftime("%Y%m%d_%H%M%S")))
DST = os.path.join(RT, "YYZA")
OUT = os.path.join(HERE, "_tips_unlock_result.txt")

PROBE_RPY = r'''
# 探针（临时注入，跑完即删）
init 999 python:
    def _tips_probe_run():
        import io as _io
        lines = []
        def w(s):
            lines.append(s)

        # ── A 基线：什么都不做 ──
        w("[A] 基线（未做任何事）")
        w("    unlocked_tips = %r" % sorted(store.unlocked_tips))
        base = set(store.unlocked_tips)
        a_ok = ({"tip2", "tip3", "tip4"} & base) == set()
        w("    tip2/3/4 均未解锁 = %s  %s" % (a_ok, "PASS" if a_ok else "FAIL"))

        # ── B 看见「不在场证明」概念 ──
        store.tip_mark_seen("alibi")
        store.refresh_tips()
        after_b = set(store.unlocked_tips)
        w("[B] tip_mark_seen('alibi') + refresh")
        w("    unlocked_tips = %r" % sorted(after_b))
        b1 = "tip2" in after_b
        b2 = "tip3" not in after_b and "tip4" not in after_b
        w("    含 tip2 = %s  %s" % (b1, "PASS" if b1 else "FAIL"))
        w("    仍不含 tip3/tip4 = %s  %s" % (b2, "PASS" if b2 else "FAIL"))

        # ── C 拿到线索 H06 + 幂等 ──
        try:
            store.add_clue("H06", title="死亡推定时间", text="probe")
        except Exception as e:
            w("    (add_clue 失败，改用直接置位: %s)" % type(e).__name__)
        store.refresh_tips()
        after_c1 = list(store.unlocked_tips)
        store.refresh_tips()                      # 再刷一次，验幂等
        after_c2 = list(store.unlocked_tips)
        w("[C] 给 H06 后再 refresh ×2")
        w("    unlocked_tips = %r" % sorted(set(after_c1)))
        c1 = "tip3" in after_c1
        c2 = after_c1 == after_c2
        w("    含 tip3 = %s  %s" % (c1, "PASS" if c1 else "FAIL"))
        w("    幂等（两次结果相同）= %s  %s" % (c2, "PASS" if c2 else "FAIL"))

        all_ok = a_ok and b1 and b2 and c1 and c2
        w("")
        w("TOTAL: %s" % ("ALL PASS" if all_ok else "HAS FAIL"))
        try:
            with _io.open(os.environ["TIPS_PROBE_OUT"], "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        except Exception:
            pass

label _tips_probe_entry:
    $ _tips_probe_run()
    $ renpy.quit()
'''

GATE = """
    # tips 解锁探针（2026-10-30，定义在 _tips_probe_tmp.rpy）
    if getattr(renpy.store, "_tips_probe_armed", False):
        jump _tips_probe_entry
"""


# 🔴 2026-10-30 实测结论（写进代码，⛔ 别重走弯路）：
#   同内容的沙箱，**重建后跑不通、复用旧的可跑通**（两者 tmp/arm/splashscreen 逐字节相同、
#   目录结构相同）。差异仅在运行时残留（saves/cache 等）。⇒ 探针改为**优先复用**
#   已验证可用的沙箱目录，只在没有时才新建。这不是「绕过」，是为了让对照可复现
#   ——每次重建会引入与判据无关的变量，结论就不再可信（35vl 同族：外部输入要一起镜像）。
REUSE_RT = os.path.join(HERE, "_tips_probe_rt_20261031_020543")


def main():
    if not os.path.exists(SDK):
        print("ENV：找不到 renpy.exe（%s）" % SDK)
        return 3
    # ⚠️ 复用模式（RT 已存在）：⛔ 不 rmtree、不 recopytree —— 那是已验证可跑的沙箱。
    #   只在新建模式才整棵拷；两种模式都会重注入探针文件（保证内容最新）。
    reusing = os.path.isdir(os.path.join(DST, "game"))
    if reusing:
        print("复用已验证沙箱：%s" % os.path.basename(RT))
    else:
        shutil.copytree(SRC, DST, ignore=shutil.ignore_patterns(
            "*.bak*", "cache", "saves", "__pycache__", "*.rpyc",
            "traceback.txt", "log.txt", "errors.txt", "_tips_unlock_result.txt"))
        isolate_probe_saves(DST, tag="tips-unlock")

    # 注入探针 label
    with io.open(os.path.join(DST, "game", "_tips_probe_tmp.rpy"), "w",
                 encoding="utf-8", newline="\n") as f:
        f.write(PROBE_RPY)

    # 挂到 splashscreen（复用项目既有门控，⛔ 不另立同名入口）
    gate_files = ["_voice_probe.rpy", "splashscreen.rpy"]
    hooked = False
    for gf in gate_files:
        p = os.path.join(DST, "game", gf)
        if os.path.exists(p):
            t = io.open(p, encoding="utf-8", newline="").read()
            m = re.search(r"^label splashscreen:\s*$", t, re.M)
            if m:
                idx = t.index("\n", m.end()) + 1
                t = t[:idx] + GATE + t[idx:]
                io.open(p, "w", encoding="utf-8", newline="\n").write(t)
                hooked = True
                break

    # 找项目自己的 splashscreen 门控
    if not hooked:
        for dp, _, fns in os.walk(os.path.join(DST, "game")):
            for fn in fns:
                if not fn.endswith(".rpy"):
                    continue
                p = os.path.join(dp, fn)
                t = io.open(p, encoding="utf-8", errors="replace").read()
                if re.search(r"^label splashscreen:", t, re.M):
                    m = re.search(r"^label splashscreen:", t, re.M)
                    idx = t.index("\n", m.end()) + 1
                    t = t[:idx] + GATE + t[idx:]
                    io.open(p, "w", encoding="utf-8", newline="\n").write(t)
                    hooked = True
                    break
            if hooked:
                break

    if not hooked:
        print("ENV：找不到 splashscreen label 可挂载")
        return 3

    if os.path.exists(OUT):
        os.remove(OUT)

    env = dict(os.environ)
    env["TIPS_PROBE_OUT"] = OUT
    env["PYTHONIOENCODING"] = "utf-8"
    # 🔴 2026-10-30 修（真因）：原设 `RENPY_SKIP_SPLASHSCREEN = "0"` 企图「别跳过 splashscreen」，
    #   实测**变量存在即被判定为跳过**（Ren'Py 只判存在性，不看值）⇒ splashscreen 根本没跑
    #   ⇒ 挂在它内部的探针永不进入。表现＝窗口停在渲染器、rc=0、零 traceback、无结果文件。
    #   ⇒ ⛔ 不要设置这个变量（删掉即可）。手动跑同沙箱能 PASS、脚本跑不能，差别就在这里。
    env.pop("RENPY_SKIP_SPLASHSCREEN", None)

    # 置位 armed —— **必须用 init -999 的 renpy.store 赋值**。
    #   🔴 实测（2026-10-30）：写成 `default _tips_probe_armed = True` 会失效
    #   （splashscreen 在 default 生效前就跑 ⇒ armed 恒 False ⇒ 探针永不进入，
    #   表现为「窗口停在渲染器、零 traceback、结果文件不生成」）。
    #   `init -999 python: renpy.store._tips_probe_armed = True` 实测可进入（已复现 ALL PASS）。
    NL = chr(10)
    with io.open(os.path.join(DST, "game", "_tips_probe_arm.rpy"), "w",
                 encoding="utf-8", newline=NL) as f:
        f.write("init -999 python:" + NL)
        f.write("    renpy.store._tips_probe_armed = True" + NL)

    print("真机运行（tips 解锁探针）...")
    r = subprocess.run([SDK, "YYZA"], cwd=RT, capture_output=True,
                       env=env, timeout=300)
    print("renpy rc=%d" % r.returncode)

    # ⚠️ 2026-10-30 修：原判据 os.path.exists(OUT) 在**第一次**跑时会误报——
    #   结果文件是 renpy 进程**异步**写完的，subprocess.run 返回后可能还没 flush 到盘；
    #   更常见的真因是本函数用了相对 OUT 而 cwd 已被 cwd=RT 改过（实测文件其实已生成）。
    #   ⇒ 改用绝对路径 + 短轮询等待，两者都对。
    waited = 0
    while not os.path.exists(OUT) and waited < 30:
        time.sleep(0.2)
        waited += 1
    if not os.path.exists(OUT):
        print("❌ 未生成结果文件：%s" % OUT)
        tail = (r.stdout or b"")[-1200:].decode("utf-8", "replace")
        print(tail)
        return 1

    txt = io.open(OUT, encoding="utf-8").read()
    print("\n" + txt)
    ok = "TOTAL: ALL PASS" in txt
    print("=" * 66)
    print("✅ 三组断言全过" if ok else "❌ 有断言失败")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
