# -*- coding: utf-8 -*-
"""check_mirror_review_stale.py 的阳性对照（判据 35vm：先证明器能报，再相信它的「零」）。

用例（沙箱全部在系统临时目录，⛔ 不动仓库文件）：
  A 真实仓库：18 条结案、0 条过期 ⇒ rc=0，且必须打印 NOTE 计数行（供 run_checks 汇总）
  B 注入「结论 100 天前 ＋ 门禁改过」⇒ rc=1 并点名该门禁
  C 日期不可解析 ⇒ rc=1（数据坏也要报）
  D 门禁文件不存在 ⇒ rc=1（结论指向空气）
  E 射程：登记表缺失 ⇒ rc=2；一条 mirror_review 都没有 ⇒ rc=2
"""
import datetime
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(HERE, "check_mirror_review_stale.py")

# 🔴 判据 35vl（自己先照做）：被测门禁读 `tools/checkers.json`（登记表＝它的唯一输入），
#   本对照也用真实登记表跑 A/E 用例，必须显式声明镜像了这份基线 —— 否则
#   `check_ctrl_mirror_census.py` 会把它报成「缺镜像」候选（自指噪音）。
MIRROR = ["tools/checkers.json"]

PASS, FAIL = [], []


def ck(ok, name, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  ✅ " if ok else "  ❌ ") + name + ((" ｜ " + str(detail)) if detail else ""))


def run(*args):
    p = subprocess.run([sys.executable, TOOL] + list(args), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def mkroot(tmp, entries, gate_names, mtime=None):
    tools = os.path.join(tmp, "tools")
    os.makedirs(tools, exist_ok=True)
    for g in gate_names:
        p = os.path.join(tools, g)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write("# probe gate\nprint('probe')\n")
        if mtime is not None:
            os.utime(p, (mtime, mtime))
    reg = os.path.join(tools, "checkers.json")
    with open(reg, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"checkers": entries}, f, ensure_ascii=False, indent=2)
    return reg


print("【A】真实仓库：18 条结案、全部未过期 ⇒ rc=0 ＋ NOTE 行")
rc, out = run("--registry", os.path.join("tools", "checkers.json"), "--root", ROOT)
ck(rc == 0, "A1 真实仓库 rc=0", rc)
ck("NOTE: 镜像结案体检" in out and "过期提示 0 条" in out, "A2 打印 NOTE 汇总行",
   [l for l in out.splitlines() if l.startswith("NOTE:")])

tmp = tempfile.mkdtemp(prefix="probe_stale_")
try:
    today = datetime.date.today()
    old = today.replace(year=today.year - 1) if today.month != 2 or today.day != 29 else \
        today - datetime.timedelta(days=365)
    old_s = old.isoformat()
    new_ts = (datetime.datetime.combine(today, datetime.time(12, 0))).timestamp()

    print("\n【B】结论 1 年前 ＋ 门禁今天改过 ⇒ rc=1 并点名")
    reg = mkroot(os.path.join(tmp, "b"), [{"file": "check_probe_b.py", "kind": "gate",
                                           "mirror_review": {"verdict": "harmless", "ctrl": "ctrl_probe_b.py",
                                                             "baselines": ["tools/x.json"], "date": old_s,
                                                             "evidence": "probe", "why": "probe"}}],
                 ["check_probe_b.py"], mtime=new_ts)
    rc_b, out_b = run("--registry", reg, "--root", os.path.join(tmp, "b"))
    ck(rc_b == 1 and "check_probe_b.py" in out_b and "改过" in out_b, "B1 过期结论被点名", rc_b)

    print("\n【B2】结论 1 年前但门禁**没改过** ⇒ 不该报（只报「改了又没复核」）")
    old_ts = (datetime.datetime.combine(old, datetime.time(12, 0))).timestamp()
    reg2 = mkroot(os.path.join(tmp, "b2"), [{"file": "check_probe_b2.py", "kind": "gate",
                                             "mirror_review": {"verdict": "harmless", "ctrl": "ctrl_probe_b2.py",
                                                               "baselines": ["tools/x.json"], "date": old_s,
                                                               "evidence": "probe", "why": "probe"}}],
                  ["check_probe_b2.py"], mtime=old_ts)
    rc_b2, out_b2 = run("--registry", reg2, "--root", os.path.join(tmp, "b2"))
    ck(rc_b2 == 0, "B2 门禁未改过的老结论不报（防止全量喊狼）", rc_b2)

    print("\n【C】日期不可解析 ⇒ rc=1")
    reg3 = mkroot(os.path.join(tmp, "c"), [{"file": "check_probe_c.py", "kind": "gate",
                                            "mirror_review": {"verdict": "harmless", "ctrl": "ctrl_probe_c.py",
                                                              "baselines": ["tools/x.json"], "date": "不是日期",
                                                              "evidence": "probe", "why": "probe"}}],
                  ["check_probe_c.py"])
    rc_c, out_c = run("--registry", reg3, "--root", os.path.join(tmp, "c"))
    ck(rc_c == 1 and "date 不可解析" in out_c, "C1 坏日期被抓", rc_c)

    print("\n【D】门禁文件不存在 ⇒ rc=1")
    reg4 = mkroot(os.path.join(tmp, "d"), [{"file": "check_gone.py", "kind": "gate",
                                            "mirror_review": {"verdict": "harmless", "ctrl": "ctrl_gone.py",
                                                              "baselines": [], "date": today.isoformat(),
                                                              "evidence": "probe", "why": "probe"}}],
                  [])
    rc_d, out_d = run("--registry", reg4, "--root", os.path.join(tmp, "d"))
    ck(rc_d == 1 and "检查器不存在" not in out_d and "门禁文件不存在" in out_d, "D1 空气结论被抓", rc_d)

    print("\n【E】射程自检")
    rc_e, _ = run("--registry", os.path.join(tmp, "__no_such__.json"), "--root", tmp)
    ck(rc_e == 2, "E1 登记表缺失 ⇒ rc=2", rc_e)
    reg5 = mkroot(os.path.join(tmp, "e"), [{"file": "check_norev.py", "kind": "gate"}], ["check_norev.py"])
    rc_e2, out_e2 = run("--registry", reg5, "--root", os.path.join(tmp, "e"))
    ck(rc_e2 == 2 and "一条" in out_e2, "E2 一条 mirror_review 都没有 ⇒ rc=2", rc_e2)
finally:
    # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
    #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
    if not rmtree_safe(tmp, tries=3):
        print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

print("\n" + "=" * 70)
print("阳性对照总结：PASS %d ｜ FAIL %d" % (len(PASS), len(FAIL)))
print("结论：%s" % ("✅ 全部成立" if not FAIL else "❌ 有失败项：" + ", ".join(FAIL)))
sys.exit(0 if not FAIL else 1)
