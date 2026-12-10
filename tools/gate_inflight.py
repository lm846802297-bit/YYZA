#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在途窗口通用件（判据 35wl·补3）——「文件正被别的会话改」时，门禁降级 REVIEW 而不是判红。

为什么要有这个件（⛔ 别让每个门禁各写一套阈值）
--------------------------------------------
2026-10-29 第十四轮：`check_bak_rotate_safe.py` 已内建「探针在途」窗口（35wl·补2），
可同一天 closeout 里还有两条红灯来自**完全相同的机制**——并行会话正在写
`YYZA/game/script/manor.rpy`（` M`、mtime 02:37），于是
  · `_verify_progress_doc.py` 报「行数 3512 → 实测 3542 漂移」
  · `check_my_text_style.py` 报「③旁白 ⛔ 假线索」
两条都长得像「门禁坏了」，其实门禁是对的、文件是半成品。
⇒ 口径必须**收敛到一处**（同 35tu 的教训：两套周期必然漂移）。

四态（与 35wl·补2 的探针口径一致）
--------------------------------
    clean      文件既不在 git 脏区、也不是探针 ⇒ 正常判
    inflight   脏/探针 且 mtime ≤ 窗口   ⇒ ⏳ 降级 REVIEW（🔴 非豁免：过窗必转硬判）
    stale      脏/探针 但已超过窗口      ⇒ 硬判（附「已 N 分钟未动」）
    unknown    mtime 不可信（缺失/未来） ⇒ 归硬判侧（⛔ 不猜成「安全」）

两种「在途」来源
---------------
1. **git 脏区**（`git status --porcelain -uall` 里的 ` M`／` M`／`A ` 等）——已跟踪但工作区
   与索引/HEAD 不一致。这是「别人正在改这个文件」的最强信号。
2. **探针**（`.gitignore` 命中的 `*_probe.rpy`／`_pt_*.rpy`）——它们**根本不在 git 视野里**
   （`-uall` 也看不到），只能按「命名约定 + mtime」判。 ⚠️ 实测踩过：只查 git 脏区的话，
   真机探针永远判不了「在途」。

用法
----
    import gate_inflight as gi
    inflight, hard = gi.partition(rows, lambda r: r[0], minutes=30)
    for row, age in inflight:
        print(gi.describe(row[0], age))

命令行自检
--------
    python tools/gate_inflight.py --selftest
    python tools/gate_inflight.py <rel> [<rel> ...]
退出码：0 = 全部 clean/stale（不阻断） ｜ 1 = 存在 inflight ｜ 2 = 用法错 ｜ 3 = git 不可用
"""
import fnmatch
import os
import subprocess
import sys
import time

# 🔴 2026-10-31 收尾清理由 cleanup_safe 兜底（判据 35xo）：
#    `shutil.rmtree(p, ignore_errors=True)` 在本机 audit hook 拦截时**仍会抛**
#    （异常在 sys.audit 里，早于 ignore_errors 处理）⇒ 写在 finally 里会把
#    已算好的结果整个作废。⚠️ 空目录常侥幸通过，有内容才稳定复现。
try:
    from safe_rmtree import cleanup_safe  # noqa: E402
except Exception:                       # noqa: BLE001
    def cleanup_safe(p, on_fail="silent", tries=4):
        import shutil as _sh
        try:
            _sh.rmtree(p, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(p)


try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 窗口长度：与 `check_bak_rotate_safe.PROBE_INFLIGHT_MINUTES`／35wl 的 30 分钟同口径。
INFLIGHT_MINUTES = 30.0
# 探针命名约定：`.gitignore` 的 `YYZA/game/**/*_probe.rpy` 与各会话自用的 `_pt_*.rpy`。
PROBE_PATTERNS = ("*_probe.rpy", "_pt_*.rpy")
# ⭐ 可调窗口（2026-10-29 加）：跑长任务/长真机探针的会话可以把窗口放大，
#    ⛔ 但**默认仍是 30 分钟**——否则「改一半就去睡觉」会永久免检。
ENV_MINUTES = "YYZA_INFLIGHT_MINUTES"

_DIRTY_CACHE = {}


def resolve_minutes(env=None, baseline=INFLIGHT_MINUTES):
    """窗口分钟数：环境变量 `YYZA_INFLIGHT_MINUTES` 优先。

    🔴 三个取值语义（2026-10-29 由阳性对照逼出来的，⛔ 别简化）：
      · 未设 / 非法 / 负数  ⇒ 回落基线（默认 30 分钟）
      · **正数**            ⇒ 窗口长度
      · **0**               ⇒ **关闭窗口**（一律硬判）——阳性对照沙箱里注入的违规天然是
                              「刚写的脏文件」，不关窗口就永远测不到它们（＝对照假绿）。
    """
    raw = (os.environ if env is None else env).get(ENV_MINUTES)
    if raw is None or str(raw).strip() == "":
        return float(baseline)
    try:
        v = float(str(raw).strip())
    except (TypeError, ValueError):
        return float(baseline)
    if v == 0:
        return 0.0
    return v if v > 0 else float(baseline)



def is_probe(rel):
    """是否「探针 .rpy」（按 basename 匹配命名约定；`.rpy.bak_x` 之类的备份⛔ 不算活探针）。"""
    name = os.path.basename((rel or "").replace("\\", "/"))
    if not name.endswith(".rpy"):
        return False
    return any(fnmatch.fnmatch(name, pat) for pat in PROBE_PATTERNS)


def git_dirty(root=None, refresh=False):
    """返回 {rel: 状态码}（`git status --porcelain -uall`）；取不到 ⇒ None（= 不可判）。

    只取一次并缓存：门禁里可能要对几十行调用，别每行 spawn 一个 git。
    ⚠️ 返回 None 与「空字典」含义不同：None＝git 挂了（⛔ 别当成「全干净」）。
    """
    key = root or ROOT
    if not refresh and key in _DIRTY_CACHE:
        return _DIRTY_CACHE[key]
    try:
        r = subprocess.run(["git", "-C", key, "status", "--porcelain", "-uall"],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
    except Exception:
        _DIRTY_CACHE[key] = None
        return None
    if r.returncode != 0:
        _DIRTY_CACHE[key] = None
        return None
    out = {}
    for line in (r.stdout or "").split("\n"):
        if len(line) < 4:
            continue
        code, rel = line[:2], line[3:].strip()
        if " -> " in rel:                    # 改名：取新名
            rel = rel.split(" -> ", 1)[1]
        out[rel.replace("\\", "/")] = code
    _DIRTY_CACHE[key] = out
    return out


def _abs(rel, root=None):
    return os.path.join(root or ROOT, (rel or "").replace("/", os.sep))


def age_minutes(rel, root=None, now=None):
    """文件 mtime 距今多少分钟；不可信（不存在/未来/异常）⇒ None。"""
    try:
        mt = os.path.getmtime(_abs(rel, root))
    except Exception:
        return None
    now = time.time() if now is None else float(now)
    age = (now - mt) / 60.0
    # 🔴 2026-10-29 修（自试偶发 `unknown` 的真根因）：
    #   `now - mtime` 会出现**微秒级负数**（实测 -0.2 µs / -0.1 µs）——写文件与取时间
    #   在两条独立路径上，文件系统时间戳精度与调用顺序会让它略微"未来"。
    #   原实现只按 `age < 0` 判「未来时间戳 ⇒ 不可信」，把这种**亚毫秒抖动**也当成了
    #   伪造时间戳 ⇒ 返回 None ⇒ state=unknown ⇒ 自试里 `新鲜=unknown` 偶发判红。
    #   ⇒ 给一个远小于任何真实时钟偏移的容差（1 秒）：真正的"未来时间戳"
    #     （诸如 2099 年、跨时区错置）仍会被判 None，亚秒抖动不再误杀。
    _FUTURE_TOL_S = 1.0
    if age < -(_FUTURE_TOL_S / 60.0):
        return None
    return max(age, 0.0)


def inflight_state(rel, root=None, minutes=None, now=None, dirty=None):
    """返回 (state, age_min)。state ∈ {"clean","inflight","stale","unknown"}。

    🔴 判据顺序：先判「是否值得怀疑」（探针或 git 脏）——不脏的文件哪怕刚被写也是干净的；
    再判 mtime。⛔ 别反过来（会让「刚写完并已提交」的文件被当在途）。
    """
    d = git_dirty(root) if dirty is None else dirty
    rel_n = (rel or "").replace("\\", "/")
    active = is_probe(rel_n) or bool(d and rel_n in d)
    if not active:
        return ("clean", None)
    age = age_minutes(rel_n, root=root, now=now)
    if age is None:
        return ("unknown", None)
    win = resolve_minutes() if minutes is None else float(minutes)
    # 🔴 2026-10-29 修（语义 bug·自试偶发红）：`win == 0` 的语义是「**关闭窗口、一律硬判**」
    #   （见 resolve_minutes docstring 的三取值）。原实现走统一 `age <= win`，而刚写好的
    #   夹具 age 是极小正数 ⇒ `age <= 0` 恰为真 ⇒ 误返 inflight；age 恰为 0 或为负时
    #   还会落到 inflight/unknown —— 结果**同一器同一码两次跑给出不同读数**。
    #   ⇒ 窗口关闭时直接判 stale（硬判），不参与 age 比较。
    if win <= 0:
        return ("stale", age)
    if age <= win:
        return ("inflight", age)
    return ("stale", age)


def describe(rel, age_min, minutes=None):
    win = resolve_minutes() if minutes is None else float(minutes)
    if age_min is None:
        return "⏳ 在途 %s（mtime 不可信）" % rel
    return "⏳ 在途 %s（%.0f 分钟前刚写；🔴 非豁免：过 %.0f 分钟仍存在即判红）" % (
        rel, age_min, win)


def partition(rows, get_rel, root=None, minutes=None, now=None, dirty=None):
    """把 rows 按「落在在途文件上」分成 (inflight, hard)。

    inflight 元素 = (row, age_min)（age_min 可能为 None ＝ mtime 不可信，仍算在途但会点名说
    不可信）；hard 元素 = row 原样。⚠️ `clean` 与 `stale` 都进 hard——窗口只是延迟，不是豁免。
    """
    inflight, hard = [], []
    for row in rows:
        rel = get_rel(row)
        state, age = inflight_state(rel, root=root, minutes=minutes, now=now, dirty=dirty)
        if state in ("inflight", "unknown"):
            inflight.append((row, age))
        else:
            hard.append(row)
    return inflight, hard


def _selftest():
    """自证：四态各一例＋「过窗必判红」反向钉。临时沙箱里造文件（真 mtime）。"""
    import tempfile
    ok = True
    tmp = tempfile.mkdtemp(prefix="ginflight_")
    try:
        os.makedirs(os.path.join(tmp, "game", "script"))
        fresh = "game/script/_pt_fresh.rpy"
        old = "game/script/_pt_old.rpy"
        clean = "game/script/manor.rpy"
        for rel in (fresh, old, clean):
            p = os.path.join(tmp, rel.replace("/", os.sep))
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write("label x:\n    return\n")
        # 写后自证（判据 35hz·补：写盘特征必须自带体积证据——本器因此能过 check_write_guard）
        _want = len("label x:\n    return\n".encode("utf-8"))
        for rel in (fresh, old, clean):
            _p = os.path.join(tmp, rel.replace("/", os.sep))
            if os.path.getsize(_p) != _want:
                raise RuntimeError("自证夹具写盘不符：%s" % os.path.basename(_p))
        # 45 分钟前
        past = time.time() - 45 * 60
        os.utime(os.path.join(tmp, old.replace("/", os.sep)), (past, past))
        # 假 dirty 表：只有 manor.rpy 脏
        dirty = {"game/script/manor.rpy": " M"}
        cases = [
            ("探针＋刚写 ⇒ inflight", inflight_state(fresh, root=tmp, dirty=dirty, minutes=30)[0], "inflight"),
            ("探针＋45 分钟 ⇒ stale（反向钉）", inflight_state(old, root=tmp, dirty=dirty, minutes=30)[0], "stale"),
            ("git 脏＋新鲜 ⇒ inflight", inflight_state(clean, root=tmp, dirty=dirty, minutes=30)[0], "inflight"),
            ("既不脏也非探针 ⇒ clean", inflight_state("game/script/other.rpy", root=tmp, dirty=dirty, minutes=30)[0], "clean"),
            # ⚠️ 用「探针名但文件不存在」造 unknown —— 普通名不存在的文件本来就该判 clean
            #    （它不在任何门禁的判据面上，⛔ 别把它算成「可疑」）。
            ("探针名但读不到 mtime ⇒ unknown（⛔ 不猜安全）",
             inflight_state("game/script/_pt_missing.rpy", root=tmp, dirty=dirty, minutes=30)[0], "unknown"),
            # 🔴 窗口关掉（0）⇒ 连刚写的也算 stale：阳性对照沙箱靠这个才测得到注入的违规。
            ("窗口=0（关闭）⇒ 刚写的也硬判", inflight_state(fresh, root=tmp, dirty=dirty, minutes=0)[0], "stale"),
        ]
        for name, got, want in cases:
            good = (got == want)
            ok = ok and good
            print("  %s %-38s got=%-8s want=%s" % ("✅" if good else "❌", name, got, want))
        infl, hard = partition([(fresh, 1), (old, 2), ("game/script/other.rpy", 3)],
                               lambda r: r[0], root=tmp, minutes=30, dirty=dirty)
        got_i = sorted(r[0] for r, _a in infl)
        got_h = sorted(r[0] for r in hard)
        good = (got_i == [fresh] and got_h == [old, "game/script/other.rpy"])
        ok = ok and good
        print("  %s %-38s inflight=%s hard=%s" % ("✅" if good else "❌", "partition 分流", got_i, got_h))
        good = is_probe("a/b_thing_probe.rpy") and is_probe("x/_pt_y.rpy") \
            and not is_probe("a/b_thing_probe.rpy.bak_1") and not is_probe("a/probe.rpy") \
            and not is_probe("a/_pt_y.rpyc")
        ok = ok and good
        print("  %s %-38s" % ("✅" if good else "❌", "is_probe 命名约定 5 例"))
    finally:
        import shutil
        cleanup_safe(tmp)
    print("SELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return _selftest()
    rels = [a for a in args if not a.startswith("-")]
    if not rels:
        print("用法：python tools/gate_inflight.py [--selftest] <rel> [<rel> ...]")
        return 2
    d = git_dirty()
    if d is None:
        print("!! git status 取不到（⛔ 不能把「取不到」当成「全干净」）")
        return 3
    n_inf = 0
    for rel in rels:
        state, age = inflight_state(rel, dirty=d)
        n_inf += 1 if state in ("inflight", "unknown") else 0
        print("%-9s %s" % (state, describe(rel, age) if state != "clean" else "✅ clean %s" % rel))
    return 1 if n_inf else 0


if __name__ == "__main__":
    sys.exit(main())
