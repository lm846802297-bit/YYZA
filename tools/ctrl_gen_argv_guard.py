#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`check_gen_argv_guard.py` 的对照件（判据 35xy：新建门禁必须同批补对照）。

五层，⛔ 缺一层就等于没验：

  ① **守卫本身有牙**（`argv_guard.guard`）：合法参数放行／未知参数 `SystemExit(2)`／
     `--help` 必须被拒（⛔ 不许当合法参数）——被守的正是这条实测事故。
     另含**带值参数**（`--doc 开发进度`）三条：值要放行、缺值要报、多余参数仍算未知。
  ② **白名单三条反向牙**（判据 36ap 家族）：新增未守／过期条目／孤儿条目 各造一个必红。
     只加白名单不加牙＝洗白红灯后门。
  ③ **真实仓库跑通**：`rc=0`（限用允许，但「新增未守」必须为 0）。
  ④ **真机行为**：直接跑被守的 `gen_bg_stock_index.py --help`，
     断言 `rc=2` 且产物 md5 **一字节未动** —— ②③ 都是「读代码」，只有这条是「看行为」。
  ⑤ **放行 `--help` 必须有真分支**：两个白盒探针（无 `__doc__` 必被抓／有则不得误报）。
     ⛔ 只在真仓库上验不够 —— 现在全部合规，「被抓」那条路径永远走不到，等于假绿。

用法：`python tools/ctrl_gen_argv_guard.py`（退出码 0=全部通过）

⚠️ 文件名口径（判据 36au 落地的第二个坑）：元门禁 `check_gate_controls.py` 的 `ctrl_for()`
   规则是「去掉 `check_` 前缀再拼 `ctrl_`」⇒ `check_gen_argv_guard.py` 的对照件必须叫
   `ctrl_gen_argv_guard.py`。本件初版误命名 `ctrl_check_gen_argv_guard.py`，**盘上有文件却仍报
   「②未覆盖」** —— 改完当场 `check_gate_controls --static` 由 uncovered 2 降到 1 才是真修。
"""
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

# 编码护栏（判据 35hk／check_encoding_guard 核 B）：本件 print 里带 ✅❌⚠️ 等非 GBK 字符，
# 不设则 GBK 管道下一 print 就崩 ⇒ 看起来像「对照自己坏了」。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import argv_guard as G            # noqa: E402
import check_gen_argv_guard as C  # noqa: E402

_RESULT = []


def ok(name, cond, detail=""):
    _RESULT.append((bool(cond), name, detail))
    if not cond:
        print("❌ " + name + (("：" + detail) if detail else ""))


def md5(p):
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def layer1_guard():
    """① 守卫本身：放行合法、拒绝未知、⛔ 不把 --help 当合法。"""
    ok("L1-a 合法参数放行", G.check(("--check",), ["--check"])[0] == [])
    ok("L1-b 未知参数被判出", G.check(("--check",), ["--help"])[0] == ["--help"])
    ok("L1-c 多参数里只挑未知", G.check(("--check",), ["--check", "-x", "--y"])[0] == ["-x", "--y"])
    ok("L1-d 空白名单时任何参数都算未知", G.check((), ["--check"])[0] == ["--check"])
    ok("L1-e 裸跑不拦", G.check(("--check",), [])[0] == [])
    # 真的退出：捕获 SystemExit
    try:
        G.guard(("--check",), ["--help"], who="_selftest")
        ok("L1-f 未知参数必须 SystemExit(2)", False, "居然没退出 —— 守卫无效")
    except SystemExit as e:
        ok("L1-f 未知参数必须 SystemExit(2)", e.code == 2, "退出码 %r ≠ 2" % (e.code,))
    # ── 带值参数（`--doc 开发进度`）：🔴 真机踩过 —— 先判 allowed 会让值被误判未知 ──
    ok("L1-g 带值参数与其值都放行",
       G.check(("--write",), ["--doc", "开发进度"], takes_value=("--doc",))[0] == [])
    ok("L1-h 带值参数缺值必须报出来",
       G.check(("--write",), ["--doc"], takes_value=("--doc",))[0] == ["--doc"])
    ok("L1-i 带值参数后面的多余参数仍算未知",
       G.check((), ["--doc", "开发进度", "--zzz"], takes_value=("--doc",))[0] == ["--zzz"])


def layer5_help_branch():
    """⑤ 放行 `--help` 必须有 help 分支（⛔ 白名单加 --help 却没分支＝静默接受）。

    白盒两个探针（判据 35ve：宽容态必须自证）：
      · 无 `__doc__` 却放行 --help ⇒ 必须被抓
      · 有 `__doc__` 且放行 --help ⇒ 不得误报
    ⛔ 只在真仓库上验不够：现在 6 个脚本都合规，「被抓」这条路径永远走不到 ⇒ 假绿。
    """
    good = os.path.join(HERE, "_ctrl_probe_help_ok.py")
    bad = os.path.join(HERE, "_ctrl_probe_help_nodoc.py")
    head = ("import sys, os\n"
            "sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\n"
            "from argv_guard import guard\n"
            'guard(("--help", "-h"))\n')
    try:
        with open(good, "w", encoding="utf-8", newline="\n") as f:
            f.write('"""有 help 分支的探针。"""\n' + head
                    + 'if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:\n'
                      '    print(__doc__)\n    sys.exit(0)\n')
        with open(bad, "w", encoding="utf-8", newline="\n") as f:
            # 🔴 关键反例：文档字符串里**提到** __doc__，但没有 --help 分支 ——
            #    「源码含 __doc__」这种弱判据会把它放过去（实测踩到），必须被抓。
            f.write('"""本探针故意没有 --help 分支（不是 print(__doc__) 那个）。"""\n'
                    + head)
        got_good = C.help_granted_source({os.path.relpath(good, ROOT)})
        got_bad = C.help_granted_source({os.path.relpath(bad, ROOT)})
        bad_fails = C.help_branch_fails(
            {os.path.relpath(good, ROOT), os.path.relpath(bad, ROOT)})
        ok("L5-a 放行 --help 的探针能被识别",
           got_good and got_bad, "good=%s bad=%s" % (sorted(got_good), sorted(got_bad)))
        ok("L5-b 无 help 分支者必被抓",
           os.path.relpath(bad, ROOT) in bad_fails, str(bad_fails))
        ok("L5-c 有 help 分支者不得误报",
           os.path.relpath(good, ROOT) not in bad_fails, str(bad_fails))
        # L5-e：docstring 里**提到** __doc__ 但无分支 —— 弱判据会漏，AST 判据必须抓到
        with open(bad, "r", encoding="utf-8") as f:
            _src = f.read()
        ok("L5-e 弱判据陷阱：提到 __doc__ 但无分支仍判红",
           "__doc__" in _src and os.path.relpath(bad, ROOT) in bad_fails,
           "源码含 __doc__ 却未判红 ⇒ 判据退化成弱形态")
    finally:
        for p in (good, bad):
            if os.path.exists(p):
                os.remove(p)
    # 真实仓库这一面也必须过（现在应为空）
    ok("L5-d 真实仓库无「放行--help却无分支」",
       C.help_branch_fails(C.guarded_set(C.load_registered())) == [], "有脚本不合格")


def layer2_pending_teeth():
    """② 白名单三条反向牙：新增／过期／孤儿，各自必须报红。"""
    reg = {"a.py", "b.py", "c.py"}

    # 正例：全守 + 白名单空 ⇒ 无 fails
    f, line, lim = C.judge(reg, set(reg), {})
    ok("L2-a 全守时零 fails", f == [], str(f))
    ok("L2-a2 全守时限用为空", lim == [], str(lim))

    # 反例 1：新增未守（不在白名单）⇒ 必须点名
    f, _, _ = C.judge(reg, {"a.py", "b.py"}, {})
    ok("L2-b 新增未守必报红", any("c.py" in x and "新增未守" in x for x in f), str(f))

    # 反例 2：白名单过期（已守却仍挂着）⇒ 必须报红
    f, _, _ = C.judge(reg, set(reg), {"a.py": "理由"})
    ok("L2-c 白名单过期必报红", any("过期" in x and "a.py" in x for x in f), str(f))

    # 反例 3：白名单孤儿（不在登记表）⇒ 必须报红
    f, _, _ = C.judge(reg, set(reg), {"ghost.py": "理由"})
    ok("L2-d 白名单孤儿必报红", any("孤儿" in x and "ghost.py" in x for x in f), str(f))

    # 反例 4：限用条目必须算进「限用」读数，⛔ 不许从分母里消失
    f, line, lim = C.judge(reg, {"a.py"}, {"b.py": "理由", "c.py": "理由"})
    ok("L2-e 限用计入读数", lim == ["b.py", "c.py"] and "限用 2" in line, line)


def layer3_real_repo():
    """③ 真实仓库：新增未守必须为 0（限用允许，但读数要如实出现在行里）。"""
    registered = C.load_registered()
    guarded = C.guarded_set(registered | set(C.PENDING))
    fails, line, limited = C.judge(registered, guarded, C.PENDING)
    ok("L3-a 真实仓库无新增未守", not fails, str(fails))
    ok("L3-b 结论行含限用读数", ("限用 %d" % len(limited)) in line, line)
    # 幽灵条目（文件不存在）单独查：judge 是纯函数，不该碰文件系统
    ghost = [p for p in C.PENDING if not os.path.exists(os.path.join(ROOT, p))]
    ok("L3-c 白名单无幽灵条目", not ghost, str(ghost))
    # 白名单自洽：每条都写了非空理由（⛔ 不许「待办」两个字了事）
    weak = [p for p, why in C.PENDING.items() if len((why or "").strip()) < 8]
    ok("L3-d 白名单每条都有实质理由", not weak, str(weak))


def layer4_real_behavior():
    """④ 真机：被守的生成器 `--help` 必须 rc=2，且产物一字节未动。

    ⛔ 这条不能省：前三层全是「读源码猜」，只有这一条看的是**行为**。
       （判据 35vm：扫描器结论须用真实运行过滤；判据 35ve：宽容态须自证。）
    """
    gen = os.path.join(HERE, "gen_bg_stock_index.py")
    out = os.path.join(ROOT, "design", "art-bible", "背景库存索引_20261021.md")
    if not (os.path.exists(gen) and os.path.exists(out)):
        ok("L4 前置：文件在位", False, "缺 %s 或产物" % gen)
        return
    before = md5(out)
    # 🔴 判据 35ya 同族：子进程必须显式带 UTF-8 环境，否则中文 Windows 下 stdout 落 GBK，
    #    报错里的中文一 print 就炸 ⇒ 变成「守卫本身崩了」的假红。
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, gen, "--help"], capture_output=True,
                       timeout=180, env=env)
    after = md5(out)
    ok("L4-a --help 非零退出", r.returncode == 2, "rc=%r（期望 2＝参数用错，不同于业务失败 1）"
       % (r.returncode,))
    ok("L4-b --help 未写盘", before == after, "产物 md5 变了 ⇒ 又静默写盘了")
    err = (r.stderr or b"").decode("utf-8", "replace")
    ok("L4-c 报错点明「不接受」与合法参数", ("不接受" in err and "--check" in err), err[:200])


def main():
    # 🔴 判据 35nq：本件 L5 会**写探针文件**（`_ctrl_probe_help_ok.py` 等），
    #    于是它从「纯只读器」变成「带写盘动作的脚本」⇒ 必须有 `--help` 只读出口，
    #    且必须排在 `sys.stdout.reconfigure` 之后（否则 print 撞 GBK 崩）。
    #    —— 加 L5 那轮实测被 `check_argv_help_guard.py` 抓红，特此补齐。
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:
        print(__doc__)
        return 0
    layer1_guard()
    layer2_pending_teeth()
    layer3_real_repo()
    layer4_real_behavior()
    layer5_help_branch()
    bad = [r for r in _RESULT if not r[0]]
    print("-" * 78)
    if bad:
        print("❌ 对照未通过：%d/%d 项失败" % (len(bad), len(_RESULT)))
        return 1
    print("✅ 对照成立：%d/%d 项全过（守卫语义／带值参数／白名单三牙／真实仓库／"
          "真机行为／help 分支牙）" % (len(_RESULT), len(_RESULT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
