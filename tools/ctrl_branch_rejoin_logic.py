#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""✅ 阳性对照：`tools/check_branch_rejoin_logic.py`（判据 35dv）

⭐ 立项理由（判据 35dp 的强制要求）：
  「机器判据**必须有阳性对照**」——一个全绿的检查器**不能自证有效**。
  本项目已踩过 7 次「断言恒真／恒假」的坑（35dp 判别器连修 7 版）。

🔴 本脚本对**真实文件**注入 4 类违规（覆盖 4 条断言），跑检查器，
   断言 4 条预期 FAIL **全部出现**，然后 **try/finally 还原**。

  ① 死回响：把 `call d3_deadlock_point` 挪到文件末（⇒ 读点全在其之前）
  ② 时间倒退：在 `call d5_sunset_point` 之后插「（那是上午的事。）」
  ③ 未登记现象：把「船板上落了薄薄一层雪」换回原假线索「船帮上有一道痕」
     （⚠️ 2026-10-12 m06246 修锚点：原文锚在旧句「船身上落了…」，该句已由
      m04769 冰链撤除改为「船板上落了…」⇒ 锚点失配会让本对照**静默失效**）
  ④ 登记表漂移：给分支文件加一个没有 call 的 `d9_fake_point` label

⚠️ 安全：先 `.bak`，`try/finally` 保证还原；还原后再跑一次检查器，须回到
   `FAIL=0`（⇒ 证明注入是唯一变量）。

🔴 2026-10-25 第三次泄漏（三次：10-12／10-24／10-25）后加固：本对照对**真实**
   剧本注入，进程被 kill 时 `finally` 不跑 ⇒ 残留会污染真实文件（症状＝分支点
   不可达＋死回响＋假线索未登记＋多出 `d9_fake_point` 假 label）。现在注入前写
   **磁盘旁路快照** `<文件>.bak_ctrlrejoin`，脚本启动时若发现快照就先自愈再跑基线。
"""
import io
import os
import shutil
import signal
import subprocess
import sys
from safe_rmtree import remove_safe, rmdir_safe  # 判据 35tw：os.remove/rmdir 同样触发 audit hook
# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game", "script")
CHECKER = os.path.join(ROOT, "tools", "check_branch_rejoin_logic.py")

F_D3 = os.path.join(G, "d3_amine.rpy")
F_D5M = os.path.join(ROOT, "YYZA", "game", "script", "d5_makkato.rpy")
F_D5B = os.path.join(ROOT, "YYZA", "game", "script", "d5_branch_makkato.rpy")
F_D5_SUNSET = os.path.join(ROOT, "YYZA", "game", "script", "d5_branch_sunset.rpy")

TARGETS = [F_D3, F_D5M, F_D5B, F_D5_SUNSET]

# 🔴 磁盘旁路快照后缀：注入前写入、还原后删除。进程被 kill 时它留在盘上，
#    下次启动据此**自愈**（内存里的 BAKS 活不过一次 kill）。
SIDE = ".bak_ctrlrejoin"


def side_of(p):
    return p + SIDE


def heal_leftover():
    """启动自愈：上次若被 kill，磁盘快照还在 ⇒ 先还原真实文件，再跑基线。"""
    healed = []
    for p in TARGETS:
        s = side_of(p)
        if os.path.exists(s):
            wr(p, rd(s))
            remove_safe(s)
            healed.append(os.path.basename(p))
    if healed:
        print("⚠ 上次运行未收尾（进程被 kill？）⇒ 已从磁盘旁路快照自愈：%s"
              % "／".join(healed))
    return healed


# kill 走 SIGTERM/SIGBREAK 时也给 finally 一次机会（SIGKILL 无能为力，靠上面的快照）
for _sig in ("SIGTERM", "SIGBREAK"):
    _h = getattr(signal, _sig, None)
    if _h is not None:
        try:
            signal.signal(_h, lambda *a: sys.exit(143))
        except Exception:
            pass




def rd(p):
    return io.open(p, encoding="utf-8", newline="").read()


def wr(p, s):
    io.open(p, "w", encoding="utf-8", newline="").write(s)


def run_checker():
    r = subprocess.run([sys.executable, CHECKER], capture_output=True)
    out = r.stdout.decode("utf-8", "replace")
    return out, r.returncode


heal_leftover()      # 启动自愈（⚠️ 必须在 rd/wr 定义之后调用）

# ── 0. 基线 ──────────────────────────────────────────────────────────────
print("=" * 96)
print("⓪ 基线（注入前）")
print("=" * 96)
base_out, base_rc = run_checker()
base_fail = [l for l in base_out.split("\n") if l.startswith("FAIL")]
print("  基线 FAIL 数＝%d（须为 0）" % len(base_fail))
for l in base_fail:
    print("    " + l)


def eol_of(s):
    """文件主行尾：CRLF 或 LF（本项目 .rpy 两种都存在，注入锚点必须与行尾无关）。"""
    return "\r\n" if s.count("\r\n") > s.count("\n") - s.count("\r\n") else "\n"


def sub_line(s, old, new, label=""):
    """按「行尾无关」替换 old → new，并**断言真的改到了**。

    ⚠️ 为什么不能直接 s.replace(old, new)：
    锚点里带 "\n"，而目标文件可能是 CRLF ⇒ 命中 0 次；若注入 lambda 同时还有
    「追加语句」这类动作，s2 != s 依然成立 ⇒ 脚本以为注入成功、实际没动目标行
    ⇒ 检查器不报对应 FAIL ⇒ **阳性对照静默假绿**（2026-10-21 实测：d3_amine.rpy
    被并行会话改成 CRLF 后，① 死回响 从 6/6 掉到 5/6，而文件内容毫无变化）。
    """
    eol = eol_of(s)
    norm = s.replace("\r\n", "\n")
    old_n = old.replace("\r\n", "\n")
    new_n = new.replace("\r\n", "\n")
    assert old_n in norm, (
        "对照注入锚点失配（%s）：在文件里找不到 %r —— 目标文件可能被改过（行尾/措辞），"
        "⛔ 不许靠追加语句凑出 s2 != s 蒙混过关" % (label, old_n[:60])
    )
    out = norm.replace(old_n, new_n, 1)
    assert out != norm, "对照注入未产生任何变化（%s）：%r" % (label, old_n[:60])
    if eol == "\r\n":
        out = out.replace("\n", "\r\n")
    return out


def has(out, needle):
    return any(needle in l for l in out.split("\n") if l.startswith("FAIL"))


INJECTIONS = [
    ("① 死回响（call 挪到文件末）", F_D3, "回响在分支点之后",
     lambda s: sub_line(s, "    call d3_deadlock_point\n",
                        "    # [PC] call 已挪走\n", "①死回响")
                + "\n\nlabel _pc_dummy_d3:\n    call d3_deadlock_point\n"),
    ("② 时间倒退（分支入夜＋上午插在 call 之后）", F_D5M, "②[D5 日落]",
     lambda s: sub_line(s, "    call d5_sunset_point\n",
                        "    call d5_sunset_point\n    \"（那是上午的事。）\"\n", "②时间倒退"),
     {F_D5_SUNSET: lambda s: sub_line(
         s,
         "    \"（太阳还没落，山影已经伸到了脚边。）\"\n",
         "    \"（太阳还没落，山影已经伸到了脚边。）\"\n"
         "    \"（天已经暗了。）\"\n",
         "②分支晚时间词")}),
    # ③ 同时还原**观察句与紧邻否认句**（⇒ 同时触发 ③ 与 ③b 两条断言）
    #   ⚠️ 2026-10-12 m04769 冰链撤除 + 35dk 修复后，「船板上落了薄薄一层雪」
    #      「我看了很久。」两句已不存在 ⇒ 旧锚点失配会让本对照静默失效（rc=3）。
    #      改为在现存句「几艘小船系在木桩上。」后注入完整假线索对，仍触发 ③＋③b。
    ("③ 未登记现象＋提了又否认（还原 P3 假线索）", F_D5B, "③[D5 半天]",
     lambda s: sub_line(
         s,
         "    \"（几艘小船系在木桩上。）\"\n",
         "    \"（几艘小船系在木桩上。）\"\n"
         "    \"（船帮上有一道痕。像是被什么东西磕过。）\"\n"
         "    pause 1.5\n"
         "    \"（我看了很久。没看出什么。）\"\n", "③假线索对")),
    ("④ 登记表漂移（加无 call 的 *_point）", F_D5B, "④每个 *_point label",
     lambda s: s + "\n\nlabel d9_fake_point:\n    return\n"),
]

print()
print("=" * 96)
print("①–④ 注入 4 类违规 ⇒ 跑检查器 ⇒ 断言全部命中")
print("=" * 96)

BAKS = {}
try:
    for p in TARGETS:
        BAKS[p] = rd(p)
        wr(side_of(p), BAKS[p])     # 磁盘快照：进程被 kill 时靠它自愈
    # 逐条注入（累积）后统一断言——每条可改主文件及必要的跨文件前置条件。
    for injection in INJECTIONS:
        label, path, expect, fn = injection[:4]
        extras = injection[4] if len(injection) > 4 else {}
        s = rd(path)
        s2 = fn(s)
        if s2 == s:
            print("🔴 注入「%s」**未改变文件** ⇒ 锚点失配（须修对照脚本）" % label)
            raise SystemExit(3)
        wr(path, s2)
        print("  · 已注入 %s（%s）" % (label, os.path.basename(path)))
        for extra_path, extra_fn in extras.items():
            es = rd(extra_path)
            es2 = extra_fn(es)
            if es2 == es:
                print("🔴 注入「%s」的跨文件前置条件未改变（%s）" % (label, os.path.basename(extra_path)))
                raise SystemExit(3)
            wr(extra_path, es2)
            print("    ↳ 前置注入（%s）" % os.path.basename(extra_path))

    out, rc = run_checker()
    fails = [l for l in out.split("\n") if l.startswith("FAIL")]
    print()
    print("  检查器 rc=%d，FAIL 数＝%d" % (rc, len(fails)))
    for l in fails:
        print("    " + l)

    ok_n = 0
    print()
    for injection in INJECTIONS:
        label, path, expect, fn = injection[:4]
        hit = has(out, expect)
        ok_n += hit
        print("%s 阳性对照 %s ⇒ %s" % ("PASS" if hit else "FAIL", label,
                                       "命中预期断言行" if hit
                                       else "🔴 **未命中**（断言可能是恒真／恒假）"))
    # ③ 的两条断言（现象未登记 ＋ 提了又否认）都须命中
    for extra, lbl in [("③[D5 半天] 现象", "③-1 现象未登记"),
                       ("③b[D5 半天]", "③-2 提了又否认")]:
        hit = has(out, extra)
        ok_n += hit
        print("%s 阳性对照 %s ⇒ %s" % ("PASS" if hit else "FAIL", lbl,
                                       "命中" if hit else "🔴 **未命中**"))
    print()
    print("  阳性命中 %d/%d" % (ok_n, len(INJECTIONS) + 2))
finally:
    for p, s in BAKS.items():
        wr(p, s)
        if os.path.exists(side_of(p)):
            remove_safe(side_of(p))
    print()
    print("=" * 96)
    print("⑤ 还原后复跑（须回到 FAIL=0 ⇒ 证明注入是唯一变量）")
    print("=" * 96)
    out2, rc2 = run_checker()
    f2 = [l for l in out2.split("\n") if l.startswith("FAIL")]
    print("  还原后 FAIL 数＝%d，rc=%d" % (len(f2), rc2))
    for l in f2:
        print("    " + l)

print()
print("=" * 96)
_allok = (len(base_fail) == 0 and len(f2) == 0 and ok_n == len(INJECTIONS) + 2)
print("%s 阳性对照总结：基线 FAIL=%d ／ 注入命中=%d/%d ／ 还原 FAIL=%d"
      % ("PASS" if _allok else "FAIL", len(base_fail), ok_n,
         len(INJECTIONS) + 2, len(f2)))
sys.exit(0 if _allok else 1)
