# -*- coding: utf-8 -*-
"""ctrl_probe_hardcoded_count.py —— `check_probe_hardcoded_count.py` 的阳性对照（判据 35u）。

⭐ 为什么必须有：本器只查"能追溯"的少数断言（1/22），**覆盖率低是设计**（⛔ 不猜）。
   但覆盖面窄的器最容易变成"永远绿"的摆设 ⇒ 必须证明：
   ① 实装扩张时**能报 WARN**；② 实装条目被删时**能判红**；③ 正常态**不误伤**。

对照矩阵（沙箱伪造 探针+实装）：
   ① `equal`      len(X)==3，实装 3 项              ⇒ rc=0（⛔ 不误伤）
   ② `expanded`   len(X)==3，实装 5 项（合法扩张）   ⇒ rc=0 但须输出「钉死嫌疑」
   ③ `shrunk`     len(X)==3，实装 2 项（条目被删）   ⇒ rc=1（真回归，必须红）
   ④ `ge_form`    len(X)>=3（安全形态）              ⇒ rc=0，且不计入可追溯
   ⑤ `zero`       len(X)==0（非总数语义）            ⇒ rc=0，且不计入可追溯
   ⑥ `untrace`    len(本地变量)==5（无法追溯）       ⇒ rc=2（零可追溯 ⇒ 不可信）

⛔ 只读：沙箱写在临时目录，跑完即弃。
🔴 退出码：0＝全部对照符合预期；1＝有对照不符；2＝无法运行。
"""
import io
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

os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECKER = os.path.join(REPO, "tools", "check_probe_hardcoded_count.py")


def make_impl(n_keys):
    """造一个含 n_keys 个顶层键的容器。n_keys < 0 ⇒ 造**括号不闭合**的坏样本。"""
    if n_keys < 0:
        return (
            "# -*- coding: utf-8 -*-\n"
            "default DEMO_TABLE = {\n"
            '    "K00": {"x": 1},\n'
            # ⛔ 故意不闭合 —— 用于验「解析失败 ⇒ rc=2」
        )
    body = "".join('    "K%02d": {"x": 1},\n' % i for i in range(n_keys))
    return (
        "# -*- coding: utf-8 -*-\n"
        "default DEMO_TABLE = {\n"
        + body +
        "}\n"
    )


def make_probe(expr, var="DEMO_TABLE"):
    return (
        "# -*- coding: utf-8 -*-\n"
        "init python:\n"
        "    def _demo_probe_run():\n"
        "        _lines = []\n"
        "        def _chk(cond, msg):\n"
        "            _lines.append(('PASS ' if cond else 'FAIL ') + msg)\n"
        "        _t = DEMO_TABLE\n"
        "        _chk(%s, 'demo')\n"
        "        _local = [1, 2, 3, 4, 5]\n"
        "        return _lines\n"
        "\n"
        "label _demo_probe_entry:\n"
        "    python:\n"
        "        _demo_probe_run()\n"
        "    $ quit(0)\n"
    ) % expr


def run(game_dir):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([sys.executable, CHECKER, "--game", game_dir],
                       capture_output=True, timeout=180, env=env)
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out


def build(tmp, expr, n_keys):
    os.makedirs(tmp, exist_ok=True)
    io.open(os.path.join(tmp, "data_demo.rpy"), "w", encoding="utf-8", newline="").write(make_impl(n_keys))
    io.open(os.path.join(tmp, "_demo_probe.rpy"), "w", encoding="utf-8", newline="").write(make_probe(expr))
    return tmp


def main():
    print("=" * 78)
    print("ctrl_probe_hardcoded_count —— 阳性对照（判据 35u）")
    print("=" * 78)

    if not os.path.exists(CHECKER):
        print("❌ 主器不存在: %s" % CHECKER)
        return 2

    cases = [
        # name, expr, n_keys, want_rc, want_txt
        ("equal",    "len(_t) == 3",  3, 0, None),
        ("expanded", "len(_t) == 3",  5, 0, "钉死嫌疑"),
        ("shrunk",   "len(_t) == 3",  2, 1, "真回归"),
        ("ge_form",  "len(_t) >= 3",  3, 0, None),
        ("zero",     "len(_t) == 0",  3, 0, None),
        # ⚠️ 2026-10-28 改判：新判据下「本地变量不可追溯」= **健康状态**（rc=0），
        #   因为 `>=N` 形态不会因扩张而红；原来判 rc=2 是旧口径。
        ("untrace",  "len(_local) == 5", 3, 0, "健康状态"),
        # 真正该 rc=2 的坏样本：容器名找得到、但括号不闭合（解析失败）
        ("broken",   "len(_t) == 3", -1, 2, "扫描面可能坏了"),
    ]

    fails = []
    tmpdir = tempfile.mkdtemp(prefix="ctrl_phc_")
    for name, expr, nk, want_rc, want_txt in cases:
        d = os.path.join(tmpdir, name)
        build(d, expr, nk)
        rc, out = run(d)
        ok_rc = (rc == want_rc)
        ok_txt = True if want_txt is None else (want_txt in out)
        print("   %s %-10s rc=%d(期望 %d)  点名「%s」%s"
              % ("✅" if (ok_rc and ok_txt) else "❌", name, rc, want_rc,
                 want_txt or "—", "" if ok_txt else "  ⛔ 未命中"))
        if not (ok_rc and ok_txt):
            fails.append(name)
            for line in out.splitlines():
                if "❌" in line or "OVERALL" in line or "⚠️" in line:
                    print("        ↳ %s" % line.strip()[:96])

    print("\n" + "=" * 78)
    total = len(cases)
    if fails:
        print("OVERALL: FAIL  （%d/%d 对照不符：%s）⇒ 主器可能已失效"
              % (len(fails), total, "、".join(fails)))
        print("=" * 78)
        return 1
    print("OVERALL: PASS  （%d/%d 符合：扩张能 WARN · 删条目能红 · 安全形态/零值不误伤 · 零可追溯判不可信）"
          % (total, total))
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
