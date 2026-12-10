#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""✅ 阳性对照：`tools/check_bad_end_handling.py`（判据 35ea）

⭐ 立项理由（判据 35dp 的强制要求）：
  「机器判据**必须有阳性对照**」——一个全绿的检查器**不能自证有效**。
  ⚠️ 本器尤其需要：它的断言大多是「**⛔ 某写法不存在**」型
     ⇒ 一旦正则写错／变量取错，**恒真**（永远 PASS）而毫无提示。
     本项目已踩过 7 次「断言恒真／恒假」的坑（35dp 判别器连修 7 版）。

🔴 本脚本对**真实文件**注入 10 类违规（覆盖 12 组断言中的 12 条），跑检查器，
   断言每条预期 FAIL **全部出现**，然后 **try/finally 还原**。

  ① 层号污染复辟：d1_gate_wrong 重新加回 `record_ending(1)` ＋ `show_ending(layer=1)`
  ② 登记 id 漂移：`d4_snow_killed` → `d4_snow_killed_x`（同时打 ③ 与 ⑧ 双向相等）
  ③ 删掉当场收尾屏：d7_cost_skip 的 `call_screen("bad_end_screen")` 拿掉
  ④ 剧本侧直接写键：加一个 `persistent.e_bad_ends = list(set(...))` 的 label
  ⑤ 回主线足迹混进 e_bad_ends：d5_sunset_alone 改直写（打 ⑥ 两条）
  ⑥ 删掉 e_rejoin_traces 兜底初始化
  ⑦ 文案违规：把 `d4_snow_death` 的收尾文案改成「第 4 层：…」（打 ⑨ 无层号）
  ⑧ 陈列馆不读 e_bad_ends
  ⑨ 登记函数体写被切断的键（`persistent.max_layer_ever = 1`）
  ⑩ 收尾屏越界：渲染 A.5 真相之问 ＋ 写 persistent

⚠️ 安全：`try/finally` 保证还原；还原后**先逐文件比 md5**（须与注入前字节一致），
   再跑一次检查器（须回到 `FAIL=0`）⇒ 两条都过才证明「注入是唯一变量」。
   🔴 md5 那条不是多余的（2026-10-21 加）：`wr()` 会把 MIXED 行尾整篇转 CRLF，
   那种改动的 FAIL 数仍是 0 ⇒ 只比 FAIL 数会漏掉「字节被改但看起来一样」。
"""
import atexit
import io
import json
import os
import shutil
import signal
import subprocess
import sys
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
CHECKER = os.path.join(ROOT, "tools", "check_bad_end_handling.py")

F_D1B = os.path.join(G, "script", "d1b_ch3.rpy")
F_D4 = os.path.join(G, "script", "d4_branch_snow.rpy")
F_D5S = os.path.join(G, "script", "d5_branch_sunset.rpy")
F_D7C = os.path.join(G, "script", "d7_branch_cost.rpy")
F_VAR = os.path.join(G, "data", "variables.rpy")
F_END = os.path.join(G, "script", "endings.rpy")
F_MEM = os.path.join(G, "systems", "memory_chamber.rpy")
F_FLG = os.path.join(G, "systems", "flags.rpy")
F_NB = os.path.join(G, "systems", "notebook.rpy")

TARGETS = [F_D1B, F_D4, F_D5S, F_D7C, F_VAR, F_END, F_MEM, F_FLG, F_NB]


def rd(p):
    """读为 **LF 归一** 文本（⚠️ 项目 .rpy 是 CRLF ⇒ 直接在原文上 replace 会锚点失配）。"""
    return io.open(p, encoding="utf-8", newline="").read().replace("\r\n", "\n")


def eol_of(p):
    raw = open(p, "rb").read()
    return "\r\n" if raw.count(b"\r\n") > 0 else "\n"


def _md5(p):
    """文件字节级 md5 —— 还原保真的唯一证据（判据 35oe 同族）。

    ⚠️ 为什么必须有（2026-10-21 修）：`wr()` 只要文件里有 1 个 CRLF 就把整篇转 CRLF，
    若原文件是 **MIXED** 行尾，还原后就变成纯 CRLF —— **字节变了但内容看起来一样**。
    只比「FAIL 数回到 0」抓不到这类改动，必须逐文件比 md5。
    """
    import hashlib
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def wr(p, s):
    """按原行尾回写（LF 归一文本 ⇒ 恢复原 EOL）。"""
    e = eol_of(p)
    io.open(p, "w", encoding="utf-8", newline="").write(
        s.replace("\n", e) if e == "\r\n" else s)


# 🔴 35uq（2026-10-25）：**被杀也要能还原**——实测泄漏事故：
#     `tools/run_checks.py:87` 用 `subprocess.run(..., timeout=TIMEOUT)` 跑每个检查器，
#     超时 ⇒ `TimeoutExpired` ⇒ **子进程被 kill** ⇒ 本文件 `try/finally` 的还原**根本来不及执行**
#     ⇒ 脚本内注入的 10 类违规**笔字节留在真实剧本里**（2026-10-25 18:06:53 事故：9 个文件同时中招，
#     而后每次跑对照又在新基线（已被污染）上重新注入，于是永不自愈）。
#     对策＝**写盘前先落盘一份 journal＋原字节副本**；下次启动**先自愈**。
#     （SIGKILL 无法拦，所以自愈必须在「下一次运行」而不是「本次退出」。）
JOURNAL = os.path.join(ROOT, "tools", "_st_badend_journal.json")
BAK_SUFFIX = ".bak_ctrlbadend"
_RESTORED = [False]


def _heal_if_needed():
    """若上次被 kill 留下 journal ⇒ 先用原字节副本还原，返回修复文件数。"""
    if not os.path.exists(JOURNAL):
        return 0
    try:
        j = json.load(io.open(JOURNAL, encoding="utf-8"))
    except Exception as e:
        print("🔴 journal 损坏（%r）——请手工核对 %s" % (e, JOURNAL))
        return 0
    n = 0
    for rel, bak in j.get("files", {}).items():
        dst = os.path.join(ROOT, rel)
        if not (os.path.exists(bak) and os.path.exists(dst)):
            continue
        if _md5(dst) != j.get("md5", {}).get(rel):
            shutil.copy2(bak, dst)
            n += 1
    for bak in j.get("files", {}).values():
        try:
            os.remove(bak)
        except OSError:
            pass
    try:
        os.remove(JOURNAL)
    except OSError:
        pass
    print("🩺 自愈：上次运行被中断，已按 journal 还原 %d 个文件（含行尾字节）" % n)
    return n


def _journal_begin():
    """注入前落盘：原字节副本 ＋ md5。**必须先落盘再改文件**。"""
    data = {"when": __import__("time").strftime("%Y-%m-%d %H:%M:%S"), "files": {}, "md5": {}}
    for p in TARGETS:
        bak = p + BAK_SUFFIX
        shutil.copy2(p, bak)
        rel = os.path.relpath(p, ROOT)
        data["files"][rel] = bak
        data["md5"][rel] = _md5(p)
    io.open(JOURNAL, "w", encoding="utf-8", newline="").write(
        json.dumps(data, ensure_ascii=False, indent=1))
    return data


def _journal_end():
    """还原成功后清 journal ＋ 副本。"""
    try:
        j = json.load(io.open(JOURNAL, encoding="utf-8"))
        for bak in j.get("files", {}).values():
            try:
                os.remove(bak)
            except OSError:
                pass
    except Exception:
        pass
    try:
        os.remove(JOURNAL)
    except OSError:
        pass


def run_checker():
    r = subprocess.run([sys.executable, CHECKER], capture_output=True)
    return r.stdout.decode("utf-8", "replace"), r.returncode


INJECTIONS = [
    # ① 层号污染复辟（打 ① ②）
    ("① 层号污染复辟（record_ending ＋ show_ending）", F_D1B,
     ["①d1_gate_wrong_outro ⛔ 不调 record_ending",
      "②d1_gate_wrong_outro ⛔ 不调 show_ending"],
     lambda s: s.replace(
         '    $ register_bad_end("d1_gate_wrong")\n',
         '    $ register_bad_end("d1_gate_wrong")\n'
         '    $ record_ending(1)\n'
         '    call show_ending(layer=1)\n', 1)),

    # ② 登记 id 漂移（打 ③ ⑧ ⑧自证）
    ("② 登记 id 漂移（d4_snow_killed_x）", F_D4,
     ["③d4_snow_ending_killed 登记 register_bad_end(d4_snow_killed)",
      "⑧键集 ↔ 剧本实际登记 id 集 双向相等",
      "⑧事实表 BAD 与剧本实际登记一致"],
     lambda s: s.replace('register_bad_end("d4_snow_killed")',
                         'register_bad_end("d4_snow_killed_x")', 1)),

    # ③ 删掉当场收尾屏（打 ④）
    ("③ 删掉当场收尾屏（d7_cost_skip）", F_D7C,
     ["④d7_cost_skip 有当场收尾屏"],
     lambda s: s.replace(
         '    $ _bad_ret = renpy.call_screen("bad_end_screen", bad_id="d7_cost_skip")\n',
         '    $ _bad_ret = "accept"\n', 1)),

    # ④ 剧本侧直接写键（打 ⑤ 两条）
    ("④ 剧本侧直接写两键（绕过登记函数）", F_D1B,
     ["⑤剧本侧⛔ 不直接写两键（入口唯一）",
      "⑤⛔ 无「list(set(...)) 追加登记键」旧写法"],
     lambda s: s + ('\n\nlabel _pc_direct_write:\n'
                    '    $ persistent.e_bad_ends = list(set('
                    'getattr(persistent, "e_bad_ends", []) + ["x"]))\n'
                    '    return\n')),

    # ⑤ 回主线足迹混进 e_bad_ends（打 ⑥ 两条）
    #    ⚠️ 2026-11-16：门禁的 REJOIN 已于 2026-11-12 改到 `d5_sunset_lake_back`
    #    （湖边路拆出回城子 label），对照期望名仍写旧 `lake_end` ⇒ 注入命中但预期名不匹配。
    ("⑤ 回主线足迹混进 e_bad_ends", F_D5S,
     ["⑥d5_sunset_lake_back 走 register_rejoin_trace",
      "⑥d5_sunset_lake_back ⛔ 不混进 e_bad_ends"],
     lambda s: s.replace(
         '    $ register_rejoin_trace("d5_sunset_alone")\n',
         '    $ persistent.e_bad_ends = list(set('
         'getattr(persistent, "e_bad_ends", []) + ["d5_sunset_alone"]))\n', 1)),

    # ⑥ 删掉兜底初始化（打 ⑦）
    ("⑥ 删掉 e_rejoin_traces 兜底", F_VAR,
     ["⑦e_rejoin_traces 有兜底初始化"],
     lambda s: s.replace(
         "    if persistent.e_rejoin_traces is None:       persistent.e_rejoin_traces = []\n",
         "    # [PC] 兜底已删\n", 1)),

    # ⑦ 文案违规（打 ⑨ 无层号 / 无机制词）
    ("⑦ 文案违规（第 4 层：…）", F_END,
     ["⑨文案⛔ 无层号", "⑨文案⛔ 无机制词"],
     lambda s: s.replace('"""雪替你收了起来。"""',
                         '"""第 4 层：雪替你收了起来。"""', 1)),

    # ⑧ 陈列馆不读 e_bad_ends（打 ⑩）
    ("⑧ 陈列馆不读 e_bad_ends", F_MEM,
     ["⑩陈列馆读 e_bad_ends"],
     lambda s: s.replace('getattr(persistent, "e_bad_ends", []) or []',
                         '[]', 1)),

    # ⑨ 登记函数体写被切断的键（打 ⑪）
    ("⑨ 登记函数体写 max_layer_ever", F_FLG,
     ["⑪register_bad_end 函数体⛔ 不写被切断的 5 类键"],
     lambda s: s.replace('        if bad_id not in _lst:\n',
                         '        persistent.max_layer_ever = 1\n'
                         '        if bad_id not in _lst:\n', 1)),

    # ⑩ 收尾屏越界（打 ⑫ 两条）
    ("⑩ 收尾屏渲染真相之问 ＋ 写 persistent", F_NB,
     ["⑫收尾屏⛔ 不渲染 A.5 真相之问", "⑫收尾屏⛔ 不写 persistent"],
     # ⚠️ 2026-12-10：剧本已改签名 `(bad_id=None, allow_retry=True)` ⇒ 锚点同步。
     lambda s: s.replace("screen bad_end_screen(bad_id=None, allow_retry=True):\n",
                         "screen bad_end_screen(bad_id=None, allow_retry=True):\n"
                         "    $ persistent._pc_probe = 1\n"
                         "    text ENDING_TRUTH_QUESTION\n", 1)),
]

# ── 0. 基线 ──
print("=" * 96)
print("⓪ 基线（注入前）")
print("=" * 96)
base_out, base_rc = run_checker()
base_fail = [l for l in base_out.split("\n") if l.startswith("FAIL")]
print("  基线 FAIL 数＝%d（须为 0）｜rc=%d" % (len(base_fail), base_rc))
for l in base_fail:
    print("    " + l)

_heal_if_needed()
BAKS = {}
BASE_MD5 = {p: _md5(p) for p in TARGETS}
ok_n = 0
total_n = 0
out = ""
try:
    for p in TARGETS:
        BAKS[p] = rd(p)
    _journal_begin()
    # 尽力而为：SIGTERM/正常退出时也还原（SIGKILL/Windows TerminateProcess 拦不住，靠 journal 自愈）
    def _emergency(*_a):
        if not os.path.exists(JOURNAL):
            return
        try:
            for p_, s_ in BAKS.items():
                wr(p_, s_)
        except Exception:
            pass
        _journal_end()

    atexit.register(_emergency)
    try:
        signal.signal(signal.SIGTERM, lambda *_: (_emergency(), sys.exit(1)))
    except (ValueError, OSError):
        pass

    print()
    print("=" * 96)
    print("①–⑩ 注入 10 类违规 ⇒ 跑检查器 ⇒ 断言全部命中")
    print("=" * 96)
    for label, path, expects, fn in INJECTIONS:
        s = rd(path)
        s2 = fn(s)
        if s2 == s:
            print("🔴 注入「%s」**未改变文件** ⇒ 锚点失配（须修对照脚本）" % label)
            raise SystemExit(3)
        wr(path, s2)
        print("  · 已注入 %s（%s）" % (label, os.path.basename(path)))

    out, rc = run_checker()
    fails = [l for l in out.split("\n") if l.startswith("FAIL")]
    print()
    print("  检查器 rc=%d，FAIL 数＝%d" % (rc, len(fails)))
    for l in fails:
        print("    " + l)

    print()
    for label, path, expects, fn in INJECTIONS:
        for e in expects:
            hit = any(e in l for l in fails)
            ok_n += hit
            total_n += 1
            print("%s 阳性对照 %s ⇒ %s"
                  % ("PASS" if hit else "FAIL", e,
                     "命中预期 FAIL" if hit
                     else "🔴 **未命中**（断言可能是恒真／恒假）"))
finally:
    for p, s in BAKS.items():
        wr(p, s)
    # 🔴 还原保真校验：字节级 md5 必须与注入前完全一致。
    #    只判「FAIL 回到 0」不够——wr() 会把 MIXED 行尾整篇转 CRLF，那种改动 FAIL 数是 0。
    changed = [os.path.basename(p) for p in TARGETS
               if os.path.exists(p) and _md5(p) != BASE_MD5[p]]
    print()
    print("=" * 96)
    print("⑩b 还原保真（逐文件 md5 比对）")
    print("=" * 96)
    if changed:
        print("  🔴 还原不保真！以下文件字节发生变化（行尾/内容被改动）：%s" % changed)
        for p in TARGETS:
            if os.path.basename(p) in changed:
                print("     %s  期望 md5=%s  实得 md5=%s"
                      % (os.path.basename(p), BASE_MD5[p], _md5(p)))
    else:
        print("  ✅ %d 个目标文件全部 md5 一致（还原保真）" % len(TARGETS))
    if not changed:
        _journal_end()
    print()
    print("=" * 96)
    print("⑪ 还原后复跑（须回到 FAIL=0 ⇒ 证明注入是唯一变量）")
    print("=" * 96)
    out2, rc2 = run_checker()
    f2 = [l for l in out2.split("\n") if l.startswith("FAIL")]
    print("  还原后 FAIL 数＝%d，rc=%d" % (len(f2), rc2))
    for l in f2:
        print("    " + l)

print()
print("=" * 96)
_restore_ok = (not changed)
_allok = (len(base_fail) == 0 and len(f2) == 0 and ok_n == total_n and _restore_ok)
print("%s 阳性对照总结：基线 FAIL=%d ／ 注入命中=%d/%d ／ 还原 FAIL=%d ／ 还原 md5 一致=%s"
      % ("PASS" if _allok else "FAIL", len(base_fail), ok_n, total_n, len(f2),
         "是" if _restore_ok else "🔴 否（%s）" % changed))
sys.exit(0 if _allok else 1)
