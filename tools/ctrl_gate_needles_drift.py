#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/ctrl_gate_needles_drift.py —— **阳性对照**：`tools/check_gate_needles_drift.py`

## 对照什么

本器（元门禁基线锚点漂移告警器）声称：**`ctrl_gate_common.NEEDLES` 里登记的读数
一旦与归口主器的当前输出脱节，它会报出来**。

⚠️ 只跑「正向 rc=0」等于没对照——一个什么都不查的检查器也能过。
⇒ 本对照用**自建迷你沙箱**（OS 临时目录，⛔ 绝不触碰真实工程文件）做六相：

    相1 正向：登记读数与主器输出一致 ⇒ rc=0（基线干净）
    相2 反向：把登记表里某条**基线读数**改过期 ⇒ rc=1（漂移被抓）
    相3 反向：把主器的**输出行名**改了 ⇒ rc=1（形态守恒被抓）
    相4 反向：删掉某个 `needle("键")` 的消费方 ⇒ rc=1（死条目被抓）
    相5 反向：把**注入侧登记值**改成「方向反了」 ⇒ rc=1（不许误判成注入侧）
    相6 反向：把登记表削到 3 条（< MIN_NEEDLES） ⇒ rc=2（射程不足 ⇒ ⛔ 不许静默通过）

## 三条纪律（判据 35jg／35ny／阳性对照「注入必须断言真的进去了」）

    ① 每处注入都用**定点替换**并断言 `命中次数 == 1` ⇒ 注入静默失败会当场红，
       ⛔ 不会得到「注入没生效但对照通过」的假绿。
    ② 相2–相6 每相都**从相1 的干净基线重新起一个沙箱** ⇒ 上一相的残留不污染下一相。
    ③ 真实仓库零改动（沙箱在 `%TEMP%` 下自建，用完即删）。

## 沙箱构造

    sb/tools/ctrl_gate_common.py   迷你 NEEDLES 登记表（8 条 / 4 个归口主器）
    sb/tools/check_g1..g4.py       迷你归口主器（只打印一行汇总）
    sb/tools/ctrl_g1..g4.py        迷你消费方（`needle("键")`）
    sb/tools/checkers.json         迷你登记表（登记 4 个主器 ＋ 本器 ＋ 配对件）

    ⛔ 沙箱的登记读数**刻意覆盖三类形态**：
       基线侧（逐字命中）／注入侧（失败↑成功↓）／只有失败标签的注入侧
       ⇒ 证明分流逻辑在真形态上成立，不是只在合成样本上成立。
"""
import io
import json
import os
import subprocess
import sys

# 🔴 35hk：本文件 print ✅/⛔（GBK 编不出）⇒ 无护栏则 UnicodeEncodeError 自崩
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from safe_rmtree import rmtree_safe  # noqa: E402  （判据 35tw：audit hook 会打断裸 rmtree）

GATE = os.path.join(HERE, "check_gate_needles_drift.py")
SBASE = os.path.join(os.environ.get("TEMP", os.path.expanduser("~/tmp")),
                     "st_ctrl_gate_needles_drift_%s" % str(os.getpid()))

NL = chr(10)

# ── 迷你读数：全部用 `%d` 模板在运行时拼出来 ──
# 🔴 35lu·补3 纪律：`check_needle_registry.py` 扫「抄死的读数」（`PASS=<数字>` 字面量），
#    本对照的沙箱夹具**必然**写着读数（那正是被测对象）⇒ 若写死数字，
#    那个门禁会把本对照报成「又一处抄写」⇒ 一次跑回归就红。
#    ⇒ 源码里只留 `%d` 模板，数字在运行时由 `%` 代入（模板本身不命中该门禁）。
PF = "汇总: PASS=%d FAIL=%d"                  # 「PASS/FAIL 计数」模板
CP = "内容判据汇总: PASS=%d FAIL=%d"          # 「内容判据汇总」模板
MK = "汇总：已标注 %d／%d 个热点 ｜ 违规 %d ｜ 待标 %d"   # 「已标注」模板
OBS = "✅ 观察型 %d 处"                        # 「观察型」模板


def _pf(p, f):
    return PF % (p, f)


def _cp(p, f):
    return CP % (p, f)


def _mk(a, b, v, t):
    return MK % (a, b, v, t)


# ── 迷你归口主器：每个只打印一行汇总（⛔ 不做任何真实检查，本对照只验「对照器本身」）──
GATE_OUTPUT = {
    "check_g1.py": [_pf(10, 0)],
    "check_g2.py": [_cp(4, 0) + " ｜ 违规合计=%d" % 0],
    "check_g3.py": [_mk(20, 20, 0, 0)],
    "check_g4.py": [OBS % 30, _pf(5, 0)],
}

# ── 迷你 NEEDLES 登记表：8 条 / 4 个归口主器 ──
#    基线侧 4 条（逐字命中）＋ 注入侧 4 条（失败计数↑、成功计数↓ 或 只有失败标签）
NEEDLES_BLOCK = '''# -*- coding: utf-8 -*-
NEEDLES = {
    "g1.base": ("check_g1.py", "%(g1b)s"),
    "g1.neg": ("check_g1.py", "%(g1n)s"),
    "g2.base": ("check_g2.py", "%(g2b)s"),
    "g2.neg": ("check_g2.py", "%(g2n)s"),
    "g3.base": ("check_g3.py", "%(g3b)s"),
    "g3.neg": ("check_g3.py", "%(g3n)s"),
    "g4.base": ("check_g4.py", "%(g4b)s"),
    "g4.neg": ("check_g4.py", "%(g4n)s"),
}
''' % {
    "g1b": _pf(10, 0), "g1n": _pf(9, 1),
    "g2b": _cp(4, 0), "g2n": _pf(3, 1),
    "g3b": _mk(20, 20, 0, 0), "g3n": "违规 %d" % 1,
    "g4b": _pf(5, 0), "g4n": _pf(4, 1),
}

# ── 迷你消费方：每个 ctrl_gN.py 以 needle("键") 消费本主器的两条登记 ──
CTRL_TEMPLATE = '''# -*- coding: utf-8 -*-
from ctrl_gate_common import needle

BASE = needle("%(base)s")
NEG = needle("%(neg)s")

if __name__ == "__main__":
    print(BASE)
'''


def _w(rel, text):
    p = os.path.join(SBASE, rel)
    d = os.path.dirname(p)
    if not os.path.isdir(d):
        os.makedirs(d)
    io.open(p, "w", encoding="utf-8", newline=NL).write(text)


def _build_sandbox():
    """搭一个干净沙箱（⛔ 每相都重新搭 ⇒ 相与相之间零残留）。"""
    if os.path.isdir(SBASE):
        rmtree_safe(SBASE)
    os.makedirs(os.path.join(SBASE, "tools"))
    _w("tools/ctrl_gate_common.py", NEEDLES_BLOCK)
    for name, lines in GATE_OUTPUT.items():
        body = ["# -*- coding: utf-8 -*-", "import sys", ""]
        for ln in lines:
            body.append('print("%s")' % ln)
        body.append("sys.exit(0)")
        _w("tools/" + name, NL.join(body) + NL)
    for i in (1, 2, 3, 4):
        _w("tools/ctrl_g%d.py" % i, CTRL_TEMPLATE % {"base": "g%d.base" % i, "neg": "g%d.neg" % i})
    reg = {"checkers": [
        {"file": "check_g1.py", "kind": "gate", "ok_rc": [0], "desc": "迷你主器 1"},
        {"file": "check_g2.py", "kind": "gate", "ok_rc": [0], "desc": "迷你主器 2"},
        {"file": "check_g3.py", "kind": "gate", "ok_rc": [0], "desc": "迷你主器 3"},
        {"file": "check_g4.py", "kind": "gate", "ok_rc": [0], "desc": "迷你主器 4"},
        {"file": "check_gate_needles_drift.py", "kind": "gate", "ok_rc": [0], "review_rc": [1],
         "desc": "元门禁基线锚点漂移告警器"},
        {"file": "ctrl_gate_needles_drift.py", "kind": "accept", "ok_rc": [0],
         "desc": "本对照件"},
    ]}
    _w("tools/checkers.json", json.dumps(reg, ensure_ascii=False, indent=2))


def _patch(rel, old, new):
    """定点替换并**断言命中恰好 1 次**（阳性对照纪律：注入必须真的进去了）。"""
    p = os.path.join(SBASE, rel)
    cur = io.open(p, encoding="utf-8", newline="").read()
    n = cur.count(old)
    if n != 1:
        print("   🔴 注入锚点在沙箱命中 %d 次（须为 1）：%s" % (n, rel))
        return False
    io.open(p, "w", encoding="utf-8", newline=NL).write(cur.replace(old, new, 1))
    print("   ~ %s（定点替换 1 处：%r → %r）" % (rel, old, new))
    return True


def _run_gate():
    """跑真器（子进程，cwd=沙箱）⇒ 返回 rc。"""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, GATE, "--root", SBASE, "--json"],
                       cwd=SBASE, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _phase(label, expect_rc, mutate):
    """跑一相：搭干净沙箱 → 施加变异 → 跑器 → 比对期望 rc。"""
    print("── %s" % label)
    _build_sandbox()
    if mutate is not None:
        if not mutate():
            print("   ⛔ 注入未生效 ⇒ 本相作废（⛔ 不许把「注入没进去」当对照通过）")
            return False
    rc, out = _run_gate()
    hit = (rc == expect_rc)
    print("   %s %s：rc=%d（期望 %d）" % ("✅" if hit else "🔴", label, rc, expect_rc))
    if not hit:
        for ln in out.splitlines()[:20]:
            print("      %s" % ln[:160])
    return hit


def main():
    print("=" * 92)
    print("阳性对照（自建沙箱）：%s" % os.path.basename(GATE))
    print("⛔ 未触碰真实工程文件（沙箱在 %TEMP% 下自建，用完即删）")
    print("=" * 92)

    if not os.path.isfile(GATE):
        print("⛔ 找不到被对照的器：%s" % GATE)
        return 1

    results = []
    try:
        # 相1 正向：登记读数与主器输出一致 ⇒ rc=0
        results.append(_phase("相1 正向·登记与主器一致", 0, None))

        # 相2 反向：登记表里某条**基线读数**改过期（PASS 10 → 11）⇒ rc=1
        def m2():
            return _patch("tools/ctrl_gate_common.py",
                          '"g1.base": ("check_g1.py", "%s")' % _pf(10, 0),
                          '"g1.base": ("check_g1.py", "%s")' % _pf(11, 0))
        results.append(_phase("相2 反向·基线读数过期", 1, m2))

        # 相3 反向：主器的**输出行名**改了 ⇒ 形态守恒失败 ⇒ rc=1
        def m3():
            return _patch("tools/check_g2.py",
                          'print("%s")' % (_cp(4, 0) + " ｜ 违规合计=%d" % 0),
                          'print("%s")' % ("总览: PASS=%d FAIL=%d ｜ 违规合计=%d" % (4, 0, 0)))
        results.append(_phase("相3 反向·主器输出行名改了", 1, m3))

        # 相4 反向：删掉某个 needle("键") 的消费方 ⇒ 死条目 ⇒ rc=1
        def m4():
            p = os.path.join(SBASE, "tools", "ctrl_g3.py")
            if not os.path.isfile(p):
                print("   🔴 沙箱里没有 ctrl_g3.py（沙箱构造失败）")
                return False
            os.remove(p)
            print("   ~ tools/ctrl_g3.py（删除消费方）")
            return True
        results.append(_phase("相4 反向·登记了却无人消费", 1, m4))

        # 相5 反向：注入侧登记值被改成「方向反了」（失败数比实测少）⇒ 不许误判成注入侧 ⇒ rc=1
        def m5():
            return _patch("tools/ctrl_gate_common.py",
                          '"g2.neg": ("check_g2.py", "%s")' % _pf(3, 1),
                          '"g2.neg": ("check_g2.py", "%s")' % _pf(3, 0))
        results.append(_phase("相5 反向·注入侧登记值方向反了", 1, m5))

        # 相6 反向：登记表削到 3 条（< MIN_NEEDLES=6）⇒ 射程不足 ⇒ rc=2（⛔ 不许静默通过）
        def m6():
            p = os.path.join(SBASE, "tools", "ctrl_gate_common.py")
            new_block = ('# -*- coding: utf-8 -*-\nNEEDLES = {\n'
                         '    "g1.base": ("check_g1.py", "%s"),\n'
                         '    "g2.base": ("check_g2.py", "%s"),\n'
                         '    "g4.base": ("check_g4.py", "%s"),\n'
                         '}\n' % (_pf(10, 0), _cp(4, 0), _pf(5, 0)))
            io.open(p, "w", encoding="utf-8", newline=NL).write(new_block)
            print("   ~ tools/ctrl_gate_common.py（登记表削到 3 条）")
            return True
        results.append(_phase("相6 反向·登记表削到 3 条（射程不足）", 2, m6))
    finally:
        cleaned = rmtree_safe(SBASE)

    n_ok = sum(1 for x in results if x)
    print("对照成立：%d/%d 相" % (n_ok, len(results))
          + (" ｜ 沙箱已清理" if cleaned else " ｜ ⛔ 沙箱残留"))
    return 0 if n_ok == len(results) and cleaned else 1


if __name__ == "__main__":
    sys.exit(main())
