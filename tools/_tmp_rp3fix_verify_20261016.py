# -*- coding: utf-8 -*-
"""临时验证 harness：run_probes 三修（2026-10-16）验收。

用法（自动跑完全部案）：
    python tools/_tmp_rp3fix_verify_20261016.py

案设计（每案＝捕获 run_probes.main() 真实双流 → 重放给**真实** run_checks.run_one）：
  A 崩溃案·6 探针全挂    → run_one 判 CRASH（读 stderr 末行 [:70]）→ 点名行须送达
  B 干净案·6 探针全挂    → run_one 判 FAIL （读 stdout 末2行 [:90]）→ 6/6 台名须存活
  C 崩溃案·最坏 7 项     → CRASH [:70] 预算内 7 项须全存活
  D 干净案·最坏 7 项     → FAIL  [:90] 预算内 7 项须全存活
  E 阳性对照·旧格式全名   → 复算旧 [:
90] 截断 ⇒ 须实证丢 3/6（证明本验收指标抓得到旧缺陷，非恒绿）
  F 防御案·上一输出无结尾换行 → 点名行行首 \\n 须防黏连，台名仍存活
⛔ 临时件：跑完自删（含重放件 _tmp_replay_rp.py）。
"""
import contextlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import run_checks   # noqa: E402  （import 时 chdir 到项目根）
import run_probes   # noqa: E402

ALL6 = ["iwin", "ep_rt", "ep_fn", "fin", "screen", "xform"]
ALL7 = ["check_rpy"] + ALL6
RESULTS = []


def ok(case, cond, detail):
    RESULTS.append((case, bool(cond), detail))
    print("[%s] %s  %s" % ("PASS" if cond else "FAIL", case, detail))


# ---------- 桩：模拟 check_rpy 静态层 + 6 探针行为 ----------
def make_stub(crash, check_rpy_out=None, last_no_newline=False, check_rc=1):
    """check_rpy_out 非 None ⇒ 同时跑静态层（main 需 --static，argv 由调用方给）。

    静态层走 _run("check_rpy（静态）"…) ⇒ 桩按名字分支返回 check_rpy_out，
    check_rc 为静态层退出码（3＝异常码，走「退出码异常」分支凑成 7 项最坏案）。
    """
    calls = {"n": 0}

    def _stub(name, cmd, cwd):
        calls["n"] += 1
        print("\n===== [%s] =====" % name)
        is_static = name.startswith("check_rpy")
        if crash and not is_static:
            sys.stderr.write('Traceback (most recent call last):\n  File "x.py", line 1\nRuntimeError: boom\n')
        total = 7 if check_rpy_out is not None else 6
        last = calls["n"] == total
        rc_val = check_rc if is_static else 1
        if last and last_no_newline:
            sys.stdout.write("no-newline-tail")   # 无结尾换行
        else:
            print("===== [%s] 退出码 %d =====" % (name, rc_val))
        if is_static:
            return check_rc, (check_rpy_out if check_rpy_out is not None else "")
        return 1, ("Traceback (most recent call last):\nRuntimeError: boom\n" if crash else "")
    return _stub


def capture_main(argv, stub):
    run_probes._run = stub
    # 确定性：并发编辑检测若真抓到（并行会话在改工程）会把 ✅ 行换成 ⚠️ 多行块，
    # 打乱「末 2 行」预算 —— 本 harness 只验点名三修，故打桩为「无并发编辑」。
    run_probes._snapshot_mtimes = lambda: {}
    run_probes._report_concurrent_edits = lambda snap: []
    old = sys.argv
    sys.argv = ["run_probes.py"] + argv
    out_buf, err_buf = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            code = run_probes.main()
    finally:
        sys.argv = old
    return code, out_buf.getvalue(), err_buf.getvalue()


def replay_via_run_one(out_text, err_text, rc=1):
    """把捕获的双流重放进**真实** run_checks.run_one（临时重放件自删）。"""
    fake = os.path.join(HERE, "_tmp_replay_rp.py")
    with open(fake, "w", encoding="utf-8") as f:
        f.write("# -*- coding: utf-8 -*-\nimport sys\n")
        f.write("sys.stdout.buffer.write(%r.encode('utf-8'))\n" % out_text)
        f.write("sys.stderr.buffer.write(%r.encode('utf-8'))\n" % err_text)
        f.write("sys.exit(%d)\n" % rc)
    try:
        status, r, dt, tail = run_checks.run_one(
            {"file": "_tmp_replay_rp.py", "ok_rc": [0], "review_rc": []})
        return status, r, tail
    finally:
        if os.path.exists(fake):
            os.remove(fake)


def names_in(tail, names):
    return [n for n in names if n in tail]


# ---------- A 崩溃案·6 探针全挂 ----------
code, o, e = capture_main(["--runtime"], make_stub(crash=True))
st, r, tail = replay_via_run_one(o, e, rc=code)
ok("A 崩溃案·6探针", st == "CRASH" and len(names_in(tail, ALL6)) == 6,
   "status=%s tail=%r 存活=%s" % (st, tail, names_in(tail, ALL6)))

# ---------- B 干净案·6 探针全挂 ----------
code, o, e = capture_main(["--runtime"], make_stub(crash=False))
st, r, tail = replay_via_run_one(o, e, rc=code)
surv = names_in(tail, ALL6)
ok("B 干净案·6探针", st == "FAIL" and len(surv) == 6 and len(tail) <= 90,
   "status=%s len(tail)=%d 存活=%d/6" % (st, len(tail), len(surv)))

# ---------- C/D 最坏 7 项（静态层 rc=3 异常 ⇒ check_rpy 进 failed）----------
# ⚠️ argv 不带 --static/--runtime：main() 的 want_* 逻辑是「--runtime 不在 ⇒ 跑静态、
#    --static 不在 ⇒ 跑运行时」⇒ 两 flag 同给反而全不跑（既有语义，勿在此测）。
code, o, e = capture_main([], make_stub(crash=True, check_rpy_out="FATAL=6", check_rc=3))
st, r, tail = replay_via_run_one(o, e, rc=code)
ok("C 崩溃案·7项", st == "CRASH" and len(names_in(tail, ALL7)) == 7 and len(tail) <= 70,
   "status=%s len(tail)=%d 存活=%s" % (st, len(tail), names_in(tail, ALL7)))

code, o, e = capture_main([], make_stub(crash=False, check_rpy_out="FATAL=6", check_rc=3))
st, r, tail = replay_via_run_one(o, e, rc=code)
surv = names_in(tail, ALL7)
ok("D 干净案·7项", st == "FAIL" and len(surv) == 7 and len(tail) <= 90,
   "status=%s len(tail)=%d 存活=%d/7" % (st, len(tail), len(surv)))

# ---------- E 阳性对照·旧格式全名（证明指标能抓旧缺陷，非恒绿）----------
conc = "✅ 并发编辑检测：探针运行期间无源文件被外部修改（结果可信）"
old_line = "❌ 存在失败：iwin_probe、ep_runtime_probe、ep_func_probe、fin_jump_probe、screen_sweep_probe、transform_sweep_probe（见上方各阶段）"
old_tail = (" | ".join([conc, old_line]))[:90]
FULL = ["iwin_probe", "ep_runtime_probe", "ep_func_probe", "fin_jump_probe", "screen_sweep_probe", "transform_sweep_probe"]
lost = [n for n in FULL if n not in old_tail]
ok("E 阳性对照·旧格式", len(lost) >= 3,
   "旧 tail 截断实证丢失 %d/6：%s（指标抓得到旧缺陷 ⇒ 非恒绿）" % (len(lost), lost))

# ---------- F 防御案·上一输出无结尾换行 ----------
code, o, e = capture_main(["--runtime"], make_stub(crash=False, last_no_newline=True))
st, r, tail = replay_via_run_one(o, e, rc=code)
surv = names_in(tail, ALL6)
ok("F 防黏连", st == "FAIL" and len(surv) == 6 and len(tail) <= 90,
   "status=%s len(tail)=%d 存活=%d/6" % (st, len(tail), len(surv)))

# ---------- 汇总 ----------
n_fail = sum(1 for _, c, _ in RESULTS if not c)
print("\n===== 汇总：%d/%d 通过 =====" % (len(RESULTS) - n_fail, len(RESULTS)))
sys.exit(1 if n_fail else 0)
