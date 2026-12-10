#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_argv_help_guard.py —— `check_argv_help_guard.py` 的**阳性对照**（判据 35fw）

为什么需要（判据 35fw：检查器必须证明自己能红）：
  `check_argv_help_guard.py` 在真实仓库跑出 rc=0 时，无法区分两种世界——
  ① 真的全部合规；② **检查器坏了，永远绿**。必须另造沙箱、注入已知违例，
  要求它 rc=1 且**逐例正确点名或放过**，才能证明它不是恒绿器。

做法（沙箱隔离 · 判据 35fq：阳性对照是危险品）：
  · 在系统临时目录下建 `<tmp>/tools/`，写 7 个**人造小脚本**（每个几十行、彼此独立）；
  · 调 `check_argv_help_guard.py --root <tmp>`，**不碰真实仓库任何文件**；
  · 断言：① 退出码 rc=1（有违例时必须红）
          ② 3 个违例件逐个被点名（`❌ <文件名>` 出现在 stdout）
          ③ 4 个合规件**不被点名**（⛔ 不误伤）
          ④ 输出不含 `Traceback`
  · 任一条不满足 ⇒ 本件 rc=1（= 门禁自身失效）。
  · 沙箱在 finally 里 rmtree（失败也清），临时目录名带 PID 防并发撞车。

⚠️ 沙箱里的 `.py` 只是**文本**，⛔ 永不 import、⛔ 永不执行——它们连 `#!/usr/bin/env`
   都不需要，写盘动作指向 `target.txt` 这类虚构路径，即使被误跑也只会落在沙箱里。

用法：
  python tools/ctrl_argv_help_guard.py          # 跑阳性对照（rc=0 才算门禁可信）
  python tools/ctrl_argv_help_guard.py --keep   # 保留沙箱目录以便人眼看

退出码：0＝门禁可信（红得对、绿得对）｜1＝门禁失效（假绿／假阳／崩）
"""
import os
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rm

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_argv_help_guard.py")

# ------------------------------------------------------------------ 沙箱样本
# 每条 = (文件名, 期望判定, 源码)
# 期望判定：bad=必须被点名 ❌ ｜ ok=必须不点名 ｜ reader=必须归「纯只读器」
CASES = [
    # ① 真实违例：有 --check 写盘开关、会写盘、完全没有 --help 分支
    ("bad_no_guard.py", "bad", '''# -*- coding: utf-8 -*-
"""人造违例①：无 --help 出口。"""
import io
import sys

def main():
    check = "--check" in sys.argv
    if check:
        print("只读")
        return 0
    with io.open("target.txt", "w", encoding="utf-8") as f:
        f.write("x")
    return 0

if __name__ == "__main__":
    sys.exit(main())
'''),
    # ② 真实违例：guard 写在了写盘之后（形式有、语义失效）
    ("bad_guard_after.py", "bad", '''# -*- coding: utf-8 -*-
"""人造违例②：出口晚于写盘。"""
import io
import sys

def main():
    check = "--check" in sys.argv
    if check:
        return 0
    with io.open("target.txt", "w", encoding="utf-8") as f:
        f.write("x")
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return 0
    return 0

if __name__ == "__main__":
    sys.exit(main())
'''),
    # ③ 真实违例：写盘抽成函数（定义在前），出口在 main 里但**调用在出口之前**
    ("bad_call_before_guard.py", "bad", '''# -*- coding: utf-8 -*-
"""人造违例③：写盘函数在出口之前被调用。"""
import io
import sys

def _write_it():
    with io.open("target.txt", "w", encoding="utf-8") as f:
        f.write("x")

def main():
    check = "--check" in sys.argv
    if check:
        return 0
    _write_it()
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return 0
    return 0

if __name__ == "__main__":
    sys.exit(main())
'''),
    # ④ 合规：出口在写盘前
    ("ok_guard_before.py", "ok", '''# -*- coding: utf-8 -*-
"""人造合规④：出口先于写盘。"""
import io
import sys

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    check = "--check" in argv
    if check:
        return 0
    with io.open("target.txt", "w", encoding="utf-8") as f:
        f.write("x")
    return 0

if __name__ == "__main__":
    sys.exit(main())
'''),
    # ⑤ 合规（v1 假阳回归样本）：写盘抽成辅助函数**定义在文件前部**，
    #    main 里出口在前、调用在后 ⇒ 必须判 ✅。v1 用全文件行号比较 ⇒ 误报。
    ("ok_helper_defined_early.py", "ok", '''# -*- coding: utf-8 -*-
"""人造合规⑤：写盘抽成函数定义在前，出口在 main 里先于调用。"""
import io
import sys

def _write_it(path):
    with io.open(path, "w", encoding="utf-8") as f:
        f.write("x")
    return 0

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if "--check" in argv:
        return 0
    return _write_it("target.txt")

if __name__ == "__main__":
    sys.exit(main())
'''),
    # ⑥ 合规：模块级出口（`if "--help" in sys.argv: sys.exit(0)`）先于 main() 调用
    ("ok_module_guard.py", "ok", '''# -*- coding: utf-8 -*-
"""人造合规⑥：模块级出口挡在 main() 调用之前。"""
import io
import sys

def main():
    check = "--check" in sys.argv
    if check:
        return 0
    with io.open("target.txt", "w", encoding="utf-8") as f:
        f.write("x")
    return 0

if __name__ == "__main__":
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        sys.exit(0)
    sys.exit(main())
'''),
    # ⑦ 豁免：有 --check 开关但**从不写盘**（纯只读器）⇒ ➖，⛔ 不算违规
    ("reader_only.py", "reader", '''# -*- coding: utf-8 -*-
"""人造豁免⑦：纯只读器，--help 被忽略也无害。"""
import sys

def main():
    check = "--check" in sys.argv
    if check:
        print("只读检查")
        return 0
    print("报告模式（只打屏）")
    return 0

if __name__ == "__main__":
    sys.exit(main())
'''),
    # ⑧ 射程外：没有 `--check` 这个写盘开关 ⇒ 本器不该管它
    ("no_switch.py", "out", '''# -*- coding: utf-8 -*-
"""射程外⑧：没有 --check 开关。"""
import io
import sys

def main():
    with io.open("target.txt", "w", encoding="utf-8") as f:
        f.write("x")
    return 0

if __name__ == "__main__":
    sys.exit(main())
'''),
    # ⑨ v3 扩射程回归：`--dry` 同族也是「非它即写」，但没有 `--help` 出口 ⇒ 必须点名
    #     （真实件：tools/gen_sfx_variants.py 修复前就是这个形态）
    ("bad_dry_family.py", "bad", '''# -*- coding: utf-8 -*-
"""人造违例⑨：`--dry` 族默认写盘、无 --help 出口。"""
import io
import sys

DRY = "--dry" in sys.argv

def encode():
    with io.open("target.txt", "w", encoding="utf-8") as f:
        f.write("x")

if __name__ == "__main__":
    encode()
    if DRY:
        print("[dry] 未写盘")
        sys.exit(0)
'''),
    # ⑩ v3 扩射程回归：`--apply` 显式写开关族＝**默认只读**安全语义，
    #     没有 `--help` 也⛔ 不许点名（误伤这一族就等于把门禁变成噪声）
    ("safe_apply_family.py", "safe", '''# -*- coding: utf-8 -*-
"""人造合规⑩：默认只读、`--apply` 才写的安全语义族。"""
import io
import sys
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

def main():
    apply_ = "--apply" in sys.argv
    if not apply_:
        print("[dry] 只报告，未写盘")
        return 0
    with io.open("target.txt", "w", encoding="utf-8") as f:
        f.write("x")
    return 0

if __name__ == "__main__":
    sys.exit(main())
'''),
]


def check_self_check_logic():
    """白盒验证「射程自检」本身能红（判据 35fw：新增判定必须配阳性对照）。

    🔴 为什么白盒：射程自检只在**真实仓库**侧生效（`--root` 沙箱模式跳过），
       所以不能靠沙箱注入来验证。正解＝把它抽成纯函数 `self_check(...)`
       后直接喂退化数据。
    🔴 这一条正是本轮补的洞：v3 之前本器 rc=0 只说明「射程内 0 违规」，
       ⛔ 不说明「射程里还有东西」—— 射程被改小（改名／挪目录／换开关名）
       后仍然是全绿，属判据 35jm「恒绿不可信」的经典形态。
    返回失败原因列表（空＝自检逻辑可信）。
    """
    fails = []
    try:
        import importlib
        sys.path.insert(0, HERE)
        mod = importlib.import_module("check_argv_help_guard")
        importlib.reload(mod)
    except Exception as e:  # noqa: BLE001
        return ["无法 import check_argv_help_guard：%r" % (e,)]

    A = mod.ANCHOR_SCRIPTS
    # 正常世界＝真实规模：带开关 40 个（含锚点 12 ＋ 28 个一次性件）。
    #   ⚠️ 别只喂锚点：锚点数 12 < MIN_SWITCHED 25 会被下限判红 —— 这正是本白盒
    #   第一版踩的坑（喂 `sorted(A)` 直接假红），也反证了「总数下限」与「锚点名单」
    #   是两道**必须同时存在**的闸：锚点抓「具体某个生成器丢了」，总数抓「整类消失」。
    ok_sw = sorted(A) + ["_pseudo_%02d.py" % i for i in range(40 - len(A))]

    # ① 正常世界：不报红（⛔ 不许误伤正常仓库）
    f, line = mod.self_check(10 ** 6, ok_sw, True)
    if f:
        fails.append("正常数据被误判为射程失效：%s" % f)
    if line is None:
        fails.append("真实仓库模式未返回读数行（无法观测）")

    # ② 射程目录坏了：文件数塌到 3 ⇒ 必须红
    f2, _ = mod.self_check(3, ok_sw, True)
    if not f2:
        fails.append("文件数塌到 3 未报红（射程损坏抓不到）")
    elif "射程文件数" not in " ".join(f2):
        fails.append("文件数红得不明：%s" % f2)

    # ③ 开关普查坏了：带开关塌到 0 ⇒ 必须红
    f3, _ = mod.self_check(10 ** 6, [], True)
    if not f3:
        fails.append("带开关数塌到 0 未报红（射程被削掉抓不到）")

    # ④ 锚点丢了 1 个 ⇒ 必须红且点名（v5：还要点出**类别**，否则报告只让人「猜」它是生成器还是门禁）
    lost_name = sorted(A)[0]
    f4, _ = mod.self_check(10 ** 6, [x for x in ok_sw if x != lost_name], True)
    if not f4:
        fails.append("丢掉锚点 %s 未报红（锚点机制空转）" % lost_name)
    elif not any(lost_name in s for s in f4):
        fails.append("锚点丢失未点名（应出现 %s）：%s" % (lost_name, f4))
    else:
        # v5 类别标签断言：锚点表是 dict ⇒ 报告必须含「<类别>: <文件名>」
        exp_tag = mod._label_of(A, lost_name)
        got = " ".join(f4)
        if ("%s: %s" % (exp_tag, lost_name)) not in got:
            fails.append("锚点丢失未点出类别（应出现「%s: %s」）：%s"
                         % (exp_tag, lost_name, f4))
        # 传 set 的旧喂法必须兜底「未分类」且不崩（兼容路径）
        fs, _ = mod.self_check(10 ** 6, [x for x in ok_sw if x != lost_name],
                               True, anchors=set(A))
        if not fs:
            fails.append("传 set 锚点表时未报红（旧喂法兼容路径失效）")
        elif ("%s: %s" % (mod._ANCHOR_UNLABELED, lost_name)) not in " ".join(fs):
            fails.append("传 set 时未兜底「未分类」标签：%s" % fs)

    # ⑤ 沙箱模式必须跳过（否则 --root 阳性对照会被真仓库下限打成假红）
    f5, line5 = mod.self_check(1, [], False)
    if f5 or line5 is not None:
        fails.append("沙箱模式未跳过射程自检（假红源）：fails=%s line=%s" % (f5, line5))

    return fails


def build_sandbox(root):
    tools = os.path.join(root, "tools")
    os.makedirs(tools, exist_ok=True)
    for name, _exp, src in CASES:
        with open(os.path.join(tools, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(src)
    return tools


def check_inflight_logic():
    """白盒（判据 35ws 同族 · 主人 m04021 ③）：`split_inflight` 双向 ＋ main 接线端到端。

    · 纯函数：fresh 未跟踪 ⇒ inflight；≥48h 未跟踪 ⇒ hard；已跟踪（` M`）⇒ hard；
      `states=None`（git 不可用）⇒ 全 hard；未来 mtime／mtime 不可信 ⇒ hard；hours 参数双向生效
    · 端到端（真 git 临时仓）：未跟踪＋新鲜 ⇒ rc=0 且 ⏳ 点名；utime 到 49h ⇒ rc=1；
      `git add` 后（已跟踪）即便重新变新鲜 ⇒ rc=1（🔴 降级只给未跟踪的一次性件）
    ⛔ 夹具真落盘（真实 mtime），⛔ 不碰真实仓库。
    """
    import importlib.util
    import time as _t
    fails = []
    spec = importlib.util.spec_from_file_location("ckargv", CHECKER)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    tmp = tempfile.mkdtemp(prefix="ctrl_argv_infl_")
    try:
        tools = os.path.join(tmp, "tools")
        os.makedirs(tools)
        now = _t.time()

        def _mk(name, age_h):
            p = os.path.join(tools, name)
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write("# fixture\n")
            if age_h is not None:
                mt = now - age_h * 3600.0
                os.utime(p, (mt, mt))

        _mk("a_fresh.py", 0.0)
        _mk("b_old49.py", 49.0)
        _mk("c_win2.py", 50.0)
        _mk("d_future.py", -1.0)
        bad = [(n, "无出口") for n in ("a_fresh.py", "b_old49.py", "c_win2.py",
                                      "d_future.py", "ghost.py")]
        st = dict((n, "??") for n in ("a_fresh.py", "b_old49.py", "c_win2.py",
                                      "d_future.py", "ghost.py"))
        infl, hard = m.split_inflight(bad, st, root=tmp, now=now)
        if [r[0] for r in infl] != ["a_fresh.py"] or \
                [r[0] for r in hard] != ["b_old49.py", "c_win2.py", "d_future.py", "ghost.py"]:
            fails.append("纯函数分档不符：infl=%s hard=%s"
                         % ([r[0] for r in infl], [r[0] for r in hard]))
        infl2, hard2 = m.split_inflight(bad, {"a_fresh.py": " M"}, root=tmp, now=now)
        if infl2 or len(hard2) != 5:
            fails.append("已跟踪（M 态）未全硬判：infl=%d hard=%d" % (len(infl2), len(hard2)))
        infl3, hard3 = m.split_inflight(bad, None, root=tmp, now=now)
        if infl3 or len(hard3) != 5:
            fails.append("git 不可用（states=None）未全硬判")
        infl4, hard4 = m.split_inflight([("c_win2.py", "x")], {"c_win2.py": "??"},
                                        root=tmp, now=now, hours=60.0)
        infl5, hard5 = m.split_inflight([("c_win2.py", "x")], {"c_win2.py": "??"},
                                        root=tmp, now=now, hours=48.0)
        if [r[0] for r in infl4] != ["c_win2.py"] or hard4 \
                or [r[0] for r in hard5] != ["c_win2.py"] or infl5:
            fails.append("hours 参数不生效（60h⇒inflight／48h⇒hard 两向）")
        # ── 端到端：真 git 临时仓 ──
        g = tempfile.mkdtemp(prefix="ctrl_argv_git_")
        try:
            subprocess.run(["git", "init", "-q", g], capture_output=True, timeout=60)
            gt = os.path.join(g, "tools")
            os.makedirs(gt)
            src_bad = next(s for _n, e, s in CASES if e == "bad")
            p = os.path.join(gt, "zz_infl_probe.py")
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(src_bad)
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"   # 判据 35nn：子进程必须 UTF-8
            env["PYTHONUTF8"] = "1"

            def _run():
                r = subprocess.run([sys.executable, CHECKER, "--root", g],
                                   capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", env=env)
                return r.returncode, (r.stdout or "") + (r.stderr or "")

            rc1, out1 = _run()
            if rc1 != 0 or "⏳" not in out1:
                fails.append("未跟踪＋新鲜应降级 rc=0 且 ⏳ 点名，实际 rc=%d" % rc1)
            mt = _t.time() - 49 * 3600.0
            os.utime(p, (mt, mt))
            rc2, _o2 = _run()
            if rc2 != 1:
                fails.append("过窗（49h）应 rc=1，实际 %d" % rc2)
            subprocess.run(["git", "-C", g, "add", "tools/zz_infl_probe.py"],
                           capture_output=True, timeout=60)
            os.utime(p, (now, now))          # 重新变新鲜
            rc3, _o3 = _run()
            if rc3 != 1:
                fails.append("已跟踪（git add 后）即便新鲜也应 rc=1，实际 %d" % rc3)
        finally:
            cleanup_safe(g)
    finally:
        cleanup_safe(tmp)
    return fails


def main():
    keep = "--keep" in sys.argv[1:]
    root = tempfile.mkdtemp(prefix="ctrl_argv_help_%d_" % os.getpid())
    fails = []
    try:
        build_sandbox(root)
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run([sys.executable, CHECKER, "--root", root],
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=env)
        out = proc.stdout or ""

        print("=" * 74)
        print("阳性对照：check_argv_help_guard.py（判据 35fw）")
        print("=" * 74)
        print("沙箱：%s（%d 个人造样本）" % (root, len(CASES)))
        print("被测器 rc = %d" % proc.returncode)

        # ① 有 3 个违例 ⇒ 必须 rc=1
        if proc.returncode != 1:
            fails.append("退出码应为 1（沙箱含 3 个已知违例），实际 %d" % proc.returncode)

        # ② 违例件必须逐个点名
        for name, exp, _src in CASES:
            named = ("❌ " + name) in out
            if exp == "bad" and not named:
                fails.append("违例件未被点名：%s" % name)
            elif exp in ("ok", "safe") and named:
                fails.append("%s 件被误判为违规：%s"
                             % ("合规" if exp == "ok" else "默认只读族", name))

        # ③ 只读器／默认只读族必须落在「➖」分类
        reader_lines = [ln for ln in out.splitlines() if ln.strip().startswith("➖")]
        for name, exp, _src in CASES:
            if exp == "reader":
                if not any(name in ln for ln in reader_lines):
                    fails.append("只读器未归入豁免类：%s" % name)
            elif exp == "safe":
                if not any(name in ln for ln in reader_lines):
                    fails.append("默认只读族未归入豁免类：%s" % name)
            elif name == "no_switch.py":
                if name in out:
                    fails.append("射程外脚本被提及：%s" % name)

        # ④ ⛔ 不能崩
        if "Traceback" in out or "Traceback" in (proc.stderr or ""):
            fails.append("输出含 Traceback（器自身崩溃）")

        # ⑤ 真实仓库侧必须绿（rc=0）—— 否则门禁会永远红灯，等于没人修
        real = subprocess.run([sys.executable, CHECKER],
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=env)
        print("真实仓库侧 rc = %d" % real.returncode)
        if real.returncode != 0:
            fails.append("真实仓库侧 rc=%d（应为 0；若真有违例请先修，⛔ 别靠放水变绿）"
                         % real.returncode)

        # ⑥ 射程自检本身必须能红（白盒·判据 35fw）
        sc = check_self_check_logic()
        print("射程自检白盒：%s" % ("✅ 5 项全过" if not sc else "❌ %d 项失败" % len(sc)))
        fails.extend(sc)

        # ⑦ 在途窗口（判据 35ws 同族 · 主人 m04021 ③）：纯函数双向 ＋ 真临时仓端到端
        _inf = check_inflight_logic()
        print("在途窗口白盒＋端到端：%s"
              % ("✅ 全过" if not _inf else "❌ %d 项失败" % len(_inf)))
        fails.extend(_inf)

        # 回显沙箱报告，便于人眼复核
        print("\n--- 沙箱报告原文 ---")
        for ln in out.splitlines():
            print(ln)

        print("\n" + "=" * 74)
        if fails:
            print("❌ 阳性对照失败 %d 项 —— 门禁不可信：" % len(fails))
            for f in fails:
                print("   · " + f)
            return 1
        print("✅ 阳性对照通过：%d 个违例全被点名、%d 个合规件零误伤、1 个只读器正确豁免、"
              "1 个默认只读族正确豁免、1 个射程外不外溢、真实仓库侧 rc=0、射程自检 5 项全过、"
              "在途窗口双向＋端到端全过"
              % (sum(1 for _n, e, _s in CASES if e == "bad"),
                 sum(1 for _n, e, _s in CASES if e == "ok")))
        return 0
    finally:
        if keep:
            print("\n(--keep) 沙箱保留在：%s" % root)
        else:
            cleanup_safe(root)


if __name__ == "__main__":
    sys.exit(main())
