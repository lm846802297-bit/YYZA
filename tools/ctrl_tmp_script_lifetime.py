#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_tmp_script_lifetime.py —— `check_tmp_script_lifetime.py` 的阳性对照（判据 35vy／35wn）

为什么必须成对：这个器**在真仓库里当前是 rc=1（超量）**，红着不能证明它「该红的时候红」——
一旦有人把护栏调大、或把分档比较写成 `round()` 先行，它就会**静默变绿**。
所以把口径拆成纯函数逐层钉死：

  层 A  classify_tmp 分档口径（含 30 天 1 小时不被 round 拉回观察期）
  层 B  cap_state 总量护栏边界（49／50 不报、51 报）＋ 三个护栏常量自洽
  层 C  端到端 `--selftest` ⇒ rc=0 且含 `SELFTEST PASS`
  层 D  真仓库 `--json`：键齐／三档数量守恒／**弃项全 >STALE_DAYS**／rc 与内容一致
  层 E  射程与目录聚合：夹具 tools/ 里只挑 `_tmp_*`、跳过归档树、目录取最新 mtime

用法：python tools/ctrl_tmp_script_lifetime.py
退出码：0＝全部层通过；1＝有层不过（打印 ❌ 明细）
"""
import json
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")            # check_encoding_guard 核 B（判据 35ld）
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # check_encoding_guard 核 D（判据 35ld）
os.environ.setdefault("PYTHONUTF8", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHECKER = os.path.join(HERE, "check_tmp_script_lifetime.py")

sys.path.insert(0, HERE)
import check_tmp_script_lifetime as main_checker   # noqa: E402

_day = 86400.0
_now = 1_800_000_000.0

PASS = 0
FAIL = 0


def ok(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✅ %s" % name)
    else:
        FAIL += 1
        print("  ❌ %s%s" % (name, ("  | " + detail) if detail else ""))


def run(*args):
    return subprocess.run([sys.executable, CHECKER] + list(args),
                          cwd=ROOT, capture_output=True,
                          env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))


def layer_a():
    print("\n── 层 A：classify_tmp 分档口径（纯函数注入）")
    rows = [
        ("tools/_tmp_a.py", _now - 1 * _day),
        ("tools/_tmp_b7.py", _now - 7 * _day),
        ("tools/_tmp_c8.py", _now - 8 * _day),
        ("tools/_tmp_d30.py", _now - 30 * _day),
        ("tools/_tmp_e31.py", _now - 31 * _day),
        ("tools/_tmp_f_trap.py", _now - (30 * _day + 3600)),
        ("tools/_tmp_g_future.py", _now + 3 * _day),
        ("tools/_tmp_h_none", None),
        ("tools/_tmp_i_old.py", _now - 400 * _day),
    ]
    got = main_checker.classify_tmp(rows, now=_now)
    fresh = [r for r, _ in got["fresh"]]
    watch = [r for r, _ in got["watching"]]
    stale = [r for r, _ in got["stale"]]
    ok("A1 恰 7 天仍属新鲜、8 天进观察期", fresh == ["tools/_tmp_a.py", "tools/_tmp_b7.py"]
       and "tools/_tmp_c8.py" in watch, "fresh=%r watch=%r" % (fresh, watch))
    ok("A2 恰 30 天仍属观察期（尚未到期）", "tools/_tmp_d30.py" in watch, "watch=%r" % (watch,))
    ok("A3 31 天 ⇒ 弃项", "tools/_tmp_e31.py" in stale, "stale=%r" % (stale,))
    ok("A4 🔴 30 天 1 小时不被 round 拉回观察期（35ws 取整陷阱）",
       "tools/_tmp_f_trap.py" in stale, "stale=%r" % (stale,))
    ok("A5 未来 mtime／缺 mtime ⇒ 观察期（时间不可信 ⛔ 判弃项）",
       "tools/_tmp_g_future.py" in watch and "tools/_tmp_h_none" in watch, "watch=%r" % (watch,))
    ok("A6 弃项按天数降序（400 天最前）",
       bool(stale) and stale[0] == "tools/_tmp_i_old.py", "stale=%r" % (stale,))


def layer_b():
    print("\n── 层 B：cap_state 总量护栏（纯函数注入）")
    ok("B1 49 个 ⇒ 不报", main_checker.cap_state(49)[0] is False)
    ok("B2 恰 50 个 ⇒ 不报（闭区间）", main_checker.cap_state(50)[0] is False)
    ok("B3 51 个 ⇒ 报超量", main_checker.cap_state(51)[0] is True)
    over, msg = main_checker.cap_state(51)
    ok("B4 超量的消息里带实际数量与护栏值", ("51" in msg and "50" in msg), msg)
    ok("B5 护栏常量自洽 (7.0, 30.0, 50)",
       (main_checker.WATCH_DAYS, main_checker.STALE_DAYS, main_checker.CAP_ITEMS) == (7.0, 30.0, 50),
       "%r" % ((main_checker.WATCH_DAYS, main_checker.STALE_DAYS, main_checker.CAP_ITEMS),))
    # 判据 35vy·补（2026-10-29 主人 m01785 ⑤）：护栏可覆盖 ＋ 提醒带，⛔ 别让它只在「超了」那天说话
    print("\n── 层 B2：YYZA_TMP_CAP 覆盖 ＋ 提醒带（判据 35vy·补）")
    ok("B6 无环境变量 ⇒ 50", main_checker.resolve_cap(None) == 50)
    ok("B7 显式 80 ⇒ 80", main_checker.resolve_cap({"YYZA_TMP_CAP": "80"}) == 80)
    for bad in ("", "abc", "0", "-3", "  "):
        ok("B8 非法值 %r ⇒ 回落 50（⛔ 静默用 0 会变假绿）" % (bad,),
           main_checker.resolve_cap({"YYZA_TMP_CAP": bad}) == 50)
    ok("B9 余量 11（39/50）⇒ ok", main_checker.cap_headroom(39, 50) == (11, "ok"))
    ok("B10 余量 10（40/50）⇒ near（恰好 20% 进提醒带）",
       main_checker.cap_headroom(40, 50) == (10, "near"))
    ok("B11 余量 0（50/50）⇒ near", main_checker.cap_headroom(50, 50) == (0, "near"))
    ok("B12 超了（51/50）⇒ over 且余量为负", main_checker.cap_headroom(51, 50) == (-1, "over"))
    ok("B13 空仓 0/50 ⇒ ok", main_checker.cap_headroom(0, 50) == (50, "ok"))
    ok("B14 提醒带比例为 0.20", main_checker.CAP_WARN_RATIO == 0.20,
       repr(main_checker.CAP_WARN_RATIO))


def layer_c():
    print("\n── 层 C：端到端 `--selftest`")
    r = run("--selftest")
    out = (r.stdout or b"").decode("utf-8", "replace")
    ok("C1 rc=0", r.returncode == 0, "rc=%d" % r.returncode)
    ok("C2 输出含 SELFTEST PASS", "SELFTEST PASS" in out)


def layer_d():
    print("\n── 层 D：真仓库 `--json` 读数与 rc 一致性")
    r = run("--json")
    out = (r.stdout or b"").decode("utf-8", "replace")
    try:
        d = json.loads(out)
    except ValueError:
        ok("D1 --json 可解析", False, out[:200])
        return
    ok("D1 --json 可解析", isinstance(d, dict))
    need = ("fresh", "watching", "stale", "n_total", "watch_days", "stale_days",
            "cap_items", "over_cap", "cap_message", "rc")
    miss = [k for k in need if k not in d]
    ok("D2 关键键齐全", not miss, "缺 %r" % (miss,))
    n_sum = len(d.get("fresh", [])) + len(d.get("watching", [])) + len(d.get("stale", []))
    ok("D3 三档数量守恒＝n_total", n_sum == d.get("n_total"), "%d vs %r" % (n_sum, d.get("n_total")))
    bad = [rel for rel, days in d.get("stale", []) if (days or 0) <= main_checker.STALE_DAYS]
    ok("D4 🔴 反向断言：弃项里的天数必须全部 > STALE_DAYS", not bad, "越界 %r" % (bad,))
    want_rc = 1 if (d.get("stale") or d.get("over_cap")) else 0
    ok("D5 rc 与内容一致", d.get("rc") == want_rc and r.returncode == want_rc,
       "json rc=%r 进程 rc=%d 期望 %d" % (d.get("rc"), r.returncode, want_rc))


def layer_e():
    print("\n── 层 E：射程（只挑 _tmp_*）与目录聚合（取最新 mtime）")
    import time as _time
    now_real = _time.time()                  # 🔴 夹具用**真实现在**：文件 mtime 是真实时间戳，
    tmp = tempfile.mkdtemp(prefix="ctrltmp_")  #    拿假 now 去比会整体偏移成「几十天前」
    try:
        tools = os.path.join(tmp, "tools")
        os.makedirs(tools)
        # ① 顶层普通 _tmp_ 文件；② 非 _tmp_ 文件（必须被排除）；③ 归档树里的 _tmp_（必须排除）
        keep = os.path.join(tools, "_tmp_keep.py")
        with open(keep, "w", encoding="utf-8", newline="") as f:
            f.write("x = 1\n")
        keep_ts = now_real - 1 * _day
        os.utime(keep, (keep_ts, keep_ts))
        with open(os.path.join(tools, "normal.py"), "w", encoding="utf-8", newline="") as f:
            f.write("y = 2\n")
        arch = os.path.join(tools, "_archive_bak_20260101")
        os.makedirs(arch)
        with open(os.path.join(arch, "_tmp_ignored.py"), "w", encoding="utf-8", newline="") as f:
            f.write("z = 3\n")
        # ④ 目录：本身很旧、里面放个新文件 ⇒ 聚合后应是「新」
        d = os.path.join(tools, "_tmp_dir")
        os.makedirs(d)
        old = os.path.join(d, "old.txt")
        with open(old, "w", encoding="utf-8", newline="") as f:
            f.write("old\n")
        old_ts = now_real - 200 * _day
        os.utime(old, (old_ts, old_ts))
        new = os.path.join(d, "new.txt")
        with open(new, "w", encoding="utf-8", newline="") as f:
            f.write("new\n")
        new_ts = now_real - 2 * _day
        os.utime(new, (new_ts, new_ts))
        os.utime(d, (old_ts, old_ts))            # 目录自身 mtime 也做旧

        entries = main_checker.tmp_entries(root=tmp)
        rels = sorted(rel for rel, _mt, _sz, _dd in entries)
        ok("E1 只挑顶层 _tmp_*（含目录），排除普通文件与归档树",
           rels == ["tools/_tmp_dir", "tools/_tmp_keep.py"], "实得 %r" % (rels,))
        dir_rel = [e for e in entries if e[0] == "tools/_tmp_dir"]
        if dir_rel:
            _rel, mt, size, is_dir = dir_rel[0]
            ok("E2 目录按最新文件 mtime 计（不被目录自身 mtime 骗）",
               is_dir and abs(mt - new_ts) < 2, "mt=%r 期望≈%r" % (mt, new_ts))
            want_size = os.path.getsize(old) + os.path.getsize(new)
            ok("E3 目录体积＝内部文件合计", size == want_size, "size=%r 期望 %r" % (size, want_size))
        else:
            ok("E2 目录按最新文件 mtime 计", False, "目录条目不在了")
            ok("E3 目录体积＝内部文件合计", False, "目录条目不在了")
        got = main_checker.classify_tmp([(rel, mt) for rel, mt, _s, _d in entries], now=now_real)
        ok("E4 夹具分档：keep（1 天前）与 dir（内部最新 2 天前）都＝新鲜",
           sorted(r for r, _ in got["fresh"]) == ["tools/_tmp_dir", "tools/_tmp_keep.py"],
           "fresh=%r" % ([r for r, _ in got["fresh"]],))
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))


def layer_f():
    # 判据 35vy·补2（2026-11-03 主人 m06202⑤）：`_tmp_*` 按 mtime 就近归属会话。
    # ⛔ 全部注入式：`session_labels()` 的 root 是参数 ⇒ 临时目录即可定死结果。
    print("\n── 层 F：按 mtime 归属会话（判据 35vy·补2 · 主人 m06202⑤）")
    _sess = [(100.0, "aaaa0001"), (900.0, "bbbb0002")]
    ok("F1a 400 ⇒ 就近 aaaa0001",
       main_checker.attribute_session(400.0, _sess) == "aaaa0001",
       "%r" % (main_checker.attribute_session(400.0, _sess),))
    ok("F1b 800 ⇒ 就近 bbbb0002（非对称取值 ⇒ 排除等距假通过）",
       main_checker.attribute_session(800.0, _sess) == "bbbb0002",
       "%r" % (main_checker.attribute_session(800.0, _sess),))
    ok("F2a mtime 不可信 ⇒ None（⛔ 不猜）", main_checker.attribute_session(None, _sess) is None)
    ok("F2b 会话目录扫不到 ⇒ None（⛔ 不猜）", main_checker.attribute_session(400.0, []) is None)
    _lab = main_checker.session_label("--ws-~dead~beef~0000~1111~--")
    ok("F3a 目录名 hex 段全拼上（前瞻 ⇒ 相邻段不丢）",
       _lab == "dead-beef-0000-1111", "%r" % (_lab,))
    _lab2 = main_checker.session_label("--C-Users-84680-.dsh-bot-workspace--")
    ok("F3b 无 hex 段 ⇒ 退回前 12 字符（⛔ 不猜）", _lab2 == "--c-users-84", "%r" % (_lab2,))
    import tempfile
    _st = tempfile.mkdtemp(prefix="_pt_sess_")
    _sd = os.path.join(_st, "--ws-~dead~beef~0000~1111~--")
    os.makedirs(_sd)
    _sp = os.path.join(_sd, "session.v4.jsonl.zstd")
    try:
        _mt = 1_600_000_000.0
        with open(_sp, "wb") as _f:
            _f.write(b"x")
        os.utime(_sp, (_mt, _mt))
        _out = main_checker.session_labels(_st)
        ok("F4a 顶层目录 ⇒ [(最新 transcript mtime, 短名)]",
           len(_out) == 1 and _out[0][1] == "dead-beef-0000-1111" and abs(_out[0][0] - _mt) < 1e-6,
           "%r" % (_out,))
        ok("F4b 目录不存在 ⇒ []（⛔ 不猜）",
           main_checker.session_labels(os.path.join(_st, "nope")) == [])
    finally:
        try:
            os.remove(_sp)
        except OSError:
            pass
        os.rmdir(_sd)
        os.rmdir(_st)


def main():
    print("=" * 88)
    print("ctrl_tmp_script_lifetime.py —— 阳性对照（判据 35vy／对照命名 35wn）")
    print("=" * 88)
    layer_a()
    layer_b()
    layer_c()
    layer_d()
    layer_e()
    layer_f()
    print("\n" + "=" * 88)
    print("PASS %d ｜ FAIL %d" % (PASS, FAIL))
    if FAIL:
        print("❌ 对照未通过")
        return 1
    print("✅ 阳性对照成立：分档边界／取整陷阱／总量护栏／射程与目录聚合／会话归属均被打中，"
          "真仓库的超量红不是噪声")
    return 0


if __name__ == "__main__":
    sys.exit(main())
