#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_tier_parity.py —— `check_tier_parity.py` 的阳性对照（判据 35wk）。

为什么要它：分档自洽性门禁自己说「通过」时，必须能证明**它真会红**。
本对照在临时目录里造一份**故意有病**的登记表，逐条断言「该报的报出来了」。

三枚注入（对应主器判据 ①-④）：
    ❶ `tier="closeuot"`（错字）            ⇒ 必须点名「tier 非法 ⇒ 永不被分档跳过」
    ❷ `ok_rc=[0]` 与 `review_rc=[0,1]` 重叠 ⇒ 必须点名「ok_rc 与 review_rc 重叠」
    ❸ 同一 `(file, kind, args)` 登记两次    ⇒ 必须点名「被登记两次」
    ❹ 反例（合法登记）                    ⇒ ⛔ 不得误报（阴性对照）
    ❺ `tier="fast"`（合法档）              ⇒ ⛔ 不得误报（阴性对照）
        ⚠️ 2026-11-01 立此条的原因：run_checks 2026-10-30 就加了 "fast" 档，
        本主器的白名单没跟 ⇒ 5 个合法登记的器被误判「tier 非法」。补白名单时
        **必须同时**补下面 ❻，否则「补白名单」＝把白名单变成无底洞。
    ❻ `tier="fats"`（❺ 的错字版）          ⇒ 必须点名「tier 非法」（白名单仍有牙）

层 1＝直接调主器的 `static_checks()`（毫秒级，不 spawn）。
层 2＝端到端跑主器 CLI（`--static-only --registry <临时表> --tools-dir <临时目录>`），
      断言退出码 1 且三条点名都出现在 stdout。

层 3（判据 35wk·补1）＝`run_checks.py` 的**注册期**字段校验：
      · 病表（`tier="closeuot"`）⇒ 必须 rc=2 且点名 `tier='closeuot'`、「未运行任何检查器」；
      · 健表（`tier="closeout"`）⇒ ⛔ 不得被当成字段违规（阴性对照）。
      ⭐ 这一层的价值：主器（check_tier_parity）是**事后**体检，若人不跑它，
      错字会在每次日常回归里静默放跑慢器；层 3 证明「加载登记表时就会炸」。
层 4（判据 35wk·补2）＝抽样数按档自适应 ＋ 慢器自动跳过（纯函数，不 spawn）：
      7 个档位解析用例 ＋ 「61s 跳／59s 不跳／未量不跳／自指必跳」。

退出码：0 = 对照成立（三报一不报）；1 = 对照失效（主器漏报或误报）
"""
import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import json
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UTF8_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
# 判据 35vd／check_gate_controls ⑨：候选语义门的对照件**必须声明基线三态**。
# 本对照完全自造夹具（临时目录 + 假登记表），**不读仓内任何产物** ⇒ 基线恒「干净」，
# 声明 None 是如实描述，⛔ 不是为了让门禁闭嘴。
base_rc=None
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

sys.path.insert(0, HERE)
import check_tier_parity as main_checker  # noqa: E402


def _mk_entries():
    """造 6 条登记：4 病 2 健。文件都在临时 tools 目录里各建一个空文件即可。"""
    return [
        # ❶ tier 错字
        {"file": "fake_a.py", "kind": "gate", "ok_rc": [0], "review_rc": [1],
         "tier": "closeuot"},
        # ❷ ok/review 重叠
        {"file": "fake_b.py", "kind": "gate", "ok_rc": [0], "review_rc": [0, 1]},
        # ❸ 同一身份登记两次（第三条与第四条完全同 file+kind+args）
        {"file": "fake_c.py", "kind": "screen", "ok_rc": [0], "review_rc": [1],
         "args": ["--wide"]},
        {"file": "fake_c.py", "kind": "screen", "ok_rc": [0], "review_rc": [1],
         "args": ["--wide"]},
        # ❹ 合法：同文件不同 args（实证 check_zero_denominator 的窄/宽双登）⇒ ⛔ 不得报
        {"file": "fake_c.py", "kind": "screen", "ok_rc": [0], "review_rc": [1]},
        # ❺ tier="fast" 合法（run_checks 2026-10-30 起就认）⇒ ⛔ 不得报
        #    ⚠️ 2026-11-01 前主器白名单漏了它，5 个合法登记被误判「tier 非法」。
        {"file": "fake_d.py", "kind": "screen", "ok_rc": [0], "review_rc": [1],
         "tier": "fast"},
        # ❻ ❺ 的错字版：白名单补了 "fast" 之后，⛔ 仍必须咬得住近似写法
        #    （否则「补白名单」就把白名单变成了什么都放行的无底洞）
        {"file": "fake_e.py", "kind": "screen", "ok_rc": [0], "review_rc": [1],
         "tier": "fats"},
    ]


_EXPECT_NEEDLES = [
    ("tier 错字", "tier='closeuot'"),
    ("rc 重叠", "重叠 [0]"),
    ("重复登记", "被登记两次"),
    ("fast 错字", "tier='fats'"),
]

def _missing(text, expect=_EXPECT_NEEDLES):
    """返回 text 里**缺失**的期望标记名（空列表＝全部命中）。

    基线三态（判据 35vd／check_gate_controls ⑨）：本对照自造夹具、**不读仓内产物**
    ⇒ 基线恒干净，`base_rc=None` 是如实声明；`expect=` 传给本函数即「基线侧验证」
    —— 断言的是「该报的报出来了」，⛔ 不是「仓内本来就没问题」。
    """
    return [name for name, needle in expect if needle not in text]

MUST_NOT = ["fake_c.py, kind=", "fake_c.py[0]", "fake_c.py[4]"]


def layer1():
    """层 1：直接调主器 static_checks，返回 (ok, 说明)。"""
    tmp = tempfile.mkdtemp(prefix="ctrl_tierparity_")
    try:
        for n in ("fake_a.py", "fake_b.py", "fake_c.py", "fake_d.py", "fake_e.py"):
            io.open(os.path.join(tmp, n), "w", encoding="utf-8").write("# fake\n")
        viol, _infos = main_checker.static_checks(_mk_entries(), tmp)
        blob = "\n".join(viol)
        miss = _missing(blob, expect=_EXPECT_NEEDLES)
        if miss:
            return False, "漏报：%s（实际 %d 条：%s）" % (miss, len(viol), blob[:300])
        # 阴性对照：第 5 条（fake_c.py[4]，同文件但 args 为空 ⇒ 不同口径）不得被判重
        bad = [v for v in viol if "fake_c.py[4]" in v]
        if bad:
            return False, "误报：同文件不同 args 被当成重复登记（%s）" % bad[0][:120]
        # 阴性对照（2026-11-01 加）：合法的 tier="fast" 不得被判非法
        bad_fast = [v for v in viol if "fake_d.py" in v]
        if bad_fast:
            return False, "误报：合法 tier='fast' 被判非法（%s）" % bad_fast[0][:120]
        return True, "四报二不报 ⇒ static_checks 判据有效（%d 条命中）" % len(viol)
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))


def layer2():
    """层 2：端到端 CLI，断言 rc=1 且三条点名都在 stdout。"""
    tmp = tempfile.mkdtemp(prefix="ctrl_tierparity_e2e_")
    try:
        tools = os.path.join(tmp, "tools")
        os.makedirs(tools, exist_ok=True)
        for n in ("fake_a.py", "fake_b.py", "fake_c.py", "fake_d.py", "fake_e.py"):
            io.open(os.path.join(tools, n), "w", encoding="utf-8").write("# fake\n")
        reg = os.path.join(tmp, "checkers.json")
        io.open(reg, "w", encoding="utf-8").write(json.dumps(
            {"checkers": _mk_entries()}, ensure_ascii=False, indent=2))
        cmd = [sys.executable, os.path.join(HERE, "check_tier_parity.py"),
               "--static-only", "--registry", reg, "--tools-dir", tools]
        r = subprocess.run(cmd, cwd=ROOT, env=UTF8_ENV, capture_output=True, timeout=120)
        out = r.stdout.decode("utf-8", "replace")
        if r.returncode != 1:
            return False, "退出码 %d（期望 1）" % r.returncode
        miss = _missing(out, expect=_EXPECT_NEEDLES)
        if miss:
            return False, "stdout 漏报：%s" % miss
        return True, "CLI rc=1 且三条点名齐全"
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))


def layer3():
    """层 3：`run_checks.py` 注册期字段校验（判据 35wk·补1）——病表必拒、健表不误报。"""
    tmp = tempfile.mkdtemp(prefix="ctrl_tierparity_reg_")
    try:
        bad_reg = os.path.join(tmp, "bad_registry.json")
        good_reg = os.path.join(tmp, "good_registry.json")
        io.open(bad_reg, "w", encoding="utf-8").write(json.dumps(
            {"checkers": [{"file": "fake_a.py", "kind": "gate", "tier": "closeuot",
                           "ok_rc": [0], "review_rc": [1], "desc": "病表：tier 错字"}]},
            ensure_ascii=False, indent=2))
        io.open(good_reg, "w", encoding="utf-8").write(json.dumps(
            {"checkers": [
                {"file": "fake_a.py", "kind": "gate", "tier": "closeout",
                 "ok_rc": [0], "review_rc": [1], "desc": "健表：合法 tier"},
                # 2026-11-01：run_checks 的白名单早就有 "fast"，是本器漏了 ⇒
                # 这一条同时证明**两份白名单口径一致**（⛔ 别只改一边）。
                {"file": "fake_a.py", "kind": "screen", "tier": "fast",
                 "ok_rc": [0], "review_rc": [1], "desc": "健表：合法 tier=fast"},
            ]},
            ensure_ascii=False, indent=2))

        def _run(reg_path):
            env = dict(UTF8_ENV, YYZA_CHECKERS=reg_path)
            r = subprocess.run(
                [sys.executable, os.path.join(HERE, "run_checks.py"), "--only", "绝不存在的条目"],
                cwd=ROOT, env=env, capture_output=True, timeout=180)
            return r.returncode, (r.stdout or b"").decode("utf-8", "replace") + \
                (r.stderr or b"").decode("utf-8", "replace")

        rc, out = _run(bad_reg)
        if rc != 2:
            return False, "病表退出码 %d（期望 2 ＝注册期硬拒）" % rc
        for needle in ("tier='closeuot'", "已中止", "未运行任何检查器"):
            if needle not in out:
                return False, "病表漏报 %r（输出前 200 字：%s）" % (needle, out[:200])
        rc2, out2 = _run(good_reg)
        if "字段违规" in out2:
            return False, "健表被误判为字段违规：%s" % out2[:200]
        return True, "病表 rc=2 且点名 tier='closeuot'／健表未误报（健表 rc=%d 属无匹配）" % rc2
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED（收尾崩掉整个对照）⇒ 用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))


def layer4():
    """层 4：抽样数按档自适应 ＋ 慢器自动跳过（判据 35wk·补2）——纯函数，不 spawn。"""
    cases = [
        (None, "only", 3), (None, "gate_only", 3), (None, "default", 6),
        (None, "closeout", 10), (None, "slow", 10),
        (None, "不存在的档名", 6),   # 未知档位 ⇒ 回落默认档（⛔ 不炸、不静默 0 抽样）
        (4, "closeout", 4),          # 显式 --sample 优先于档位
    ]
    for cli, tier, want in cases:
        got = main_checker.resolve_sample(cli, tier)
        if got != want:
            return False, "resolve_sample(%r, %r)=%r（期望 %r）" % (cli, tier, got, want)
    now = 1_700_000_000.0
    fresh_at = {"x.py": now - 3600}
    expired_at = {"x.py": now - main_checker.SLOW_TTL_SECONDS - 1}
    checks = [
        ("自指必须跳", main_checker.is_auto_skip("check_tier_parity.py", {}), True),
        ("61s 慢器（近期实测）必须跳",
         main_checker.is_auto_skip("x.py", {"x.py": 61.0}, fresh_at, now), True),
        ("61s 慢器（超复核期）必须重测",
         main_checker.is_auto_skip("x.py", {"x.py": 61.0}, expired_at, now), False),
        ("61s 慢器（无时戳旧缓存）必须重测",
         main_checker.is_auto_skip("x.py", {"x.py": 61.0}, {}, now), False),
        ("59s 不得跳（阈值 60s）",
         main_checker.is_auto_skip("x.py", {"x.py": 59.0}, fresh_at, now), False),
        ("无耗时记录不得跳", main_checker.is_auto_skip("x.py", {}, {}, now), False),
    ]
    for name, got, want in checks:
        if bool(got) != want:
            return False, "%s：实际 %r（期望 %r）" % (name, got, want)
    # 旋转抽样：游标必须让**下一次抽到不同的一批**（否则覆盖停摆＝只验最快的几个）
    rot = [
        ("游标 0 原序", main_checker._rotate_pool(["a", "b", "c"], 0), ["a", "b", "c"]),
        ("游标 1 前移一位", main_checker._rotate_pool(["a", "b", "c"], 1), ["b", "c", "a"]),
        ("游标越界取模", main_checker._rotate_pool(["a", "b", "c"], 4), ["b", "c", "a"]),
        ("空池不炸", main_checker._rotate_pool([], 7), []),
    ]
    for name, got, want in rot:
        if list(got) != want:
            return False, "%s：实际 %r（期望 %r）" % (name, got, want)
    if list(main_checker._rotate_pool(["a", "b", "c"], 0)) == \
            list(main_checker._rotate_pool(["a", "b", "c"], 1)):
        return False, "游标旋转无效：cursor=0 与 cursor=1 抽到同一批 ⇒ 覆盖会停摆"
    # 子腿超时折算（判据 35wk·补3）：剩余预算必须**真的**封住子腿，且不许给出 0/负数
    legs = [
        ("不传 ⇒ 常规上限", main_checker._leg_timeout(), main_checker.PER_CHECK_TIMEOUT),
        ("预算充足 ⇒ 取上限", main_checker._leg_timeout(999), main_checker.PER_CHECK_TIMEOUT),
        ("剩余 30s ⇒ 30s", main_checker._leg_timeout(30), 30.0),
        ("剩余 0.3s ⇒ 兜底 5s（⛔ 不返回 0）", main_checker._leg_timeout(0.3), 5.0),
        ("剩余负数 ⇒ 兜底 5s", main_checker._leg_timeout(-9), 5.0),
    ]
    for name, got, want in legs:
        if abs(float(got) - float(want)) > 1e-6:
            return False, "%s：实际 %r（期望 %r）" % (name, got, want)
    # ── 判据 35wk·补5：总预算按并发度自适应（父进程 `YYZA_RUN_JOBS`）──
    budgets = [
        ("默认（无环境变量）⇒ 基准 60s", main_checker.resolve_budget(None), 60.0),
        ("jobs=16 ⇒ 基准 60s", main_checker.resolve_budget("16"), 60.0),
        ("jobs=1 独占 ⇒ 放宽到上限 90s", main_checker.resolve_budget("1"),
         main_checker.SAMPLE_BUDGET_MAX),
        ("jobs=32 挤压 ⇒ 收到下限 30s", main_checker.resolve_budget("32"),
         main_checker.SAMPLE_BUDGET_MIN),
        ("jobs=0／负数按下限处理不炸", main_checker.resolve_budget("0"), 90.0),
        ("jobs 非数字 ⇒ 回落基准", main_checker.resolve_budget("abc"), 60.0),
    ]
    for name, got, want in budgets:
        if abs(float(got) - float(want)) > 1e-6:
            return False, "%s：实际 %r（期望 %r）" % (name, got, want)
    # 最坏总耗时＝预算 ＋ 最后一条腿的两条子腿（各被**剩余预算**封顶，≤ 预算）＝ 3×预算。
    # ⭐ 判据 35wk·补6 再加一次复核：两条腿各被**剩余复核预算**封顶（≤ 复核预算），
    #    另一条最坏拿 5s 兜底 ⇒ ＋复核预算 ＋ 5s。
    # ⚠️ 用**上限**（jobs=1 时的 90s）而不是基准：自适应以后最坏情况是独占档。
    worst = (3 * main_checker.SAMPLE_BUDGET_MAX
             + main_checker.SAMPLE_RETRY_BUDGET_SECONDS + 5.0)
    if worst > 290:
        return False, ("最坏耗时 %ss > 290s ⇒ 会顶穿 run_checks 的 300s TIMEOUT"
                       "（⛔ 别单独调大 SAMPLE_BUDGET_MAX／SAMPLE_RETRY_BUDGET_SECONDS）"
                       % worst)
    return True, ("7 个档位解析全对；慢器缓存 6 例全对（近期 61s 跳／超 7 天或无时戳重测／"
                  "59s 不跳／未量不跳／自指跳）；"
                  "游标旋转 4 例全对（cursor 前移即换批）；子腿超时折算 5 例全对；"
                  "预算自适应 6 例全对（最坏 3×%ss＋复核 %ss＋兜底 5s＝%ss ＜ 300s 父上限）"
                  % (main_checker.SAMPLE_BUDGET_MAX,
                     main_checker.SAMPLE_RETRY_BUDGET_SECONDS, worst))


def layer5():
    """层 5：判红前复核的**裁决纯函数**（判据 35wk·补6）——夹具逐分支，不 spawn。

    为什么要专门对照：复核逻辑线上极难触发（要「两条腿恰好打架」），跑一万次正常回归
    也验不到它 —— 这种「只在出问题时才走的分支」最容易写错而永远不被发现。
    """
    judge_cases = [
        ("正常一致 PASS", (0, False, False, [0]), "ok"),
        ("正常一致 FAIL", (1, True, False, [0]), "ok"),
        ("正常一致 ENV（rc=3 且 run_checks 算 ENV）", (3, False, True, [0]), "ok"),
        ("该 FAIL 却判 PASS ⇒ 打架", (1, False, False, [0]), "mismatch"),
        ("该 PASS 却判 FAIL ⇒ 打架", (0, True, False, [0]), "mismatch"),
        ("rc=3 却没算 ENV ⇒ 打架", (3, False, False, [0]), "mismatch"),
        ("直接跑没起来（rc=None）⇒ broken", (None, False, False, [0]), "broken"),
        ("run_checks 起不来（via_fail=None）⇒ broken", (0, None, None, [0]), "broken"),
    ]
    for name, args, want in judge_cases:
        got, note = main_checker._judge(*args)
        if got != want:
            return False, "_judge %s：实际 %r（期望 %r）｜%s" % (name, got, want, note)
    confirm_cases = [
        ("复核后两条腿一致 ⇒ 降级（⛔ 不计违例）",
         ("x.py", 1, "读数打架…", 1, "ok", "PASS"), "cleared"),
        ("两次直跑 rc 就不同 ⇒ 该器自身不稳（点名但不计违例）",
         ("x.py", 1, "读数打架…", 0, "mismatch", "读数打架…"), "volatile"),
        ("复核仍不一致 ⇒ 真违例",
         ("x.py", 1, "读数打架…", 1, "mismatch", "读数打架…"), "viol"),
        ("复核仍起不来 ⇒ 真违例",
         ("x.py", None, "两条路径有一边起不来…", None, "broken",
          "两条路径有一边起不来…"), "viol"),
    ]
    for name, args, want in confirm_cases:
        got, note = main_checker._confirm_verdict(*args)
        if got != want:
            return False, "_confirm_verdict %s：实际 %r（期望 %r）｜%s" % (
                name, got, want, note)
    return True, ("_judge 8 例全对（含 broken 两例、打架三例）；"
                  "_confirm_verdict 4 例全对（cleared／volatile／viol×2）")


def layer6():
    """层 6：两条腿的解释器必须同口径（QA218）——缺 Pillow 时不得一条 rc=3、一条 PASS。"""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import run_checks as runner
    py = main_checker._resolved_python()
    want = runner.find_deps_python()
    if os.path.normcase(os.path.abspath(py)) != os.path.normcase(os.path.abspath(want)):
        return False, "两处解释器解析不一致：check_tier_parity=%s／run_checks=%s" % (py, want)
    if not os.path.isfile(py):
        return False, "解析出的解释器不存在：%s" % py
    probe = subprocess.run([py, "-c", "import PIL"], capture_output=True,
                           timeout=60, env=UTF8_ENV)
    if probe.returncode != 0:
        return False, "解析出的解释器不能 import PIL：%s" % py
    tag = "本解释器已含 PIL" if runner._has_module("PIL") else "本解释器缺 PIL，已随 run_checks 切到辅助 env"
    return True, "直接腿与 run_checks 腿统一用 %s（%s）" % (os.path.basename(py), tag)


def layer7():
    """层 7：超时缓存分流（QA219）——短预算超时不得把检查器永久赶出抽样池。"""
    now = 1_700_000_000.0
    # ① 正常完成：记实际耗时＋时戳（下次按实测判断）
    d, at = {}, {}
    ok = main_checker.record_outcome(d, at, "fast.py", 5.5, False, 60.0, now)
    if not ok or d.get("fast.py") != 5.5 or at.get("fast.py") != now:
        return False, "正常完成未正确落缓存：%r %r" % (d, at)
    # ② 短预算超时（limit=5s）：⛔ 不写耗时/时戳，下次仍能被抽到
    d2 = {"x.py": 61.0}
    at2 = {"x.py": now - main_checker.SLOW_TTL_SECONDS - 1}
    ok2 = main_checker.record_outcome(d2, at2, "x.py", 0.0, True, 5.0, now)
    if ok2 or d2.get("x.py") != 61.0 or at2.get("x.py") >= now:
        return False, "短预算超时污染了缓存：%r %r" % (d2, at2)
    if main_checker.is_auto_skip("x.py", d2, at2, now):
        return False, "短预算超时后仍被自动跳过（应重测）"
    # ③ 真撞到 60s 阈值超时：记 ≥61s＋时戳，7 天内跳过
    d3, at3 = {}, {}
    ok3 = main_checker.record_outcome(d3, at3, "slow.py", 0.0, True, 60.0, now)
    if not ok3 or d3.get("slow.py", 0.0) <= main_checker.SLOW_SECONDS \
            or at3.get("slow.py") != now:
        return False, "60s 阈值超时未计慢器：%r %r" % (d3, at3)
    if not main_checker.is_auto_skip("slow.py", d3, at3, now):
        return False, "60s 阈值超时近期却未被跳过"
    return True, ("完成 5.5s 落缓存；短预算 5s 超时不计慢器（仍可抽）；"
                  "60s 阈值超时记 ≥61s 且 7 天内跳过")


def main():
    print("=" * 78)
    print("阳性对照  ctrl_tier_parity.py（对照 check_tier_parity.py ＋ run_checks 注册期校验）")
    print("=" * 78)
    fails = 0
    for name, fn in (("层1 static_checks", layer1), ("层2 CLI 端到端", layer2),
                     ("层3 run_checks 注册期硬拒", layer3),
                     ("层4 抽样自适应/慢器自动跳过", layer4),
                     ("层5 判红前复核裁决（补6）", layer5),
                     ("层6 两条腿解释器同口径", layer6),
                     ("层7 超时缓存分流", layer7)):
        try:
            ok, msg = fn()
        except Exception as exc:
            ok, msg = False, "异常 %r" % (exc,)
        print(("  ✅ " if ok else "  ❌ ") + "%s：%s" % (name, msg))
        if not ok:
            fails += 1
    print("-" * 78)
    if fails:
        print("❌ 对照失效 %d 项：主器「通过」不可信" % fails)
        print("=" * 78)
        return 1
    print("✅ 对照成立：四枚注入全命中（含 tier='fats' 错字）、合法双登与 tier='fast' 均未误报；"
          "注册期硬拒与抽样自适应亦成立")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
