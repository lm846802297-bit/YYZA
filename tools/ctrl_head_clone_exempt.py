#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_head_clone_exempt.py —— check_head_clone_exempt.py 的阳性对照（判据 35dh④／35uu）

为什么这条对照必须存在（判据 35uu：自证不挂元门禁＝等于没有）：
    `check_head_clone_exempt.py` 是「豁免表到期」的唯一日常档守卫。
    如果它悄悄失效（例如 class 常量被改、日期比较写反、JSON 坏却返回 0），
    那么 `tools/head_clone_exempt.json` 里那些 `expires` 又变回摆设 ——
    而这正是它被造出来的原因（判据 35wb·补）。
    ⇒ 对照件逐条喂「该红的样本」，确认它真的会红。

八条判据逐条对应：
    ① 全部合法且未过期 ⇒ rc=0
    ② inflight 已过期 ⇒ rc=1 且点名那个 gate
    ③ class 不在三类里 ⇒ rc=1
    ④ inflight 缺 expires（无限期豁免＝洗绿）⇒ rc=1
    ⑤ 同一 gate 重复登记 ⇒ rc=1
    ⑥ reason 少于 10 字（写不清为什么红）⇒ rc=1
    ⑦ 表 JSON 坏 ⇒ rc=2（⛔ 带病不许判绿）
    ⑧ 表不存在 ⇒ rc=2
    ⑨ 距到期 3 天 ⇒ rc=0，但**必须**给出提醒（提醒不判红）

⛔ 本对照不碰真仓库：所有样本表与坏表都写在临时目录，用完删除。
   镜像口径（判据 35vl）：被测器读 tools/head_clone_exempt.json，本对照用 `--data` 换成沙箱文件，
   两条路径都登记在下面的 FILES 里，供 check_ctrl_mirror_census.py 比对。

用法：python tools/ctrl_head_clone_exempt.py [--keep]
退出码：0＝全部情形符合预期；N＝不符合预期的情形数
"""
import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(ROOT, "tools", "check_head_clone_exempt.py")

# 判据 35vl：被测器读的基线文件 —— 本对照必须能把它换成沙箱副本
FILES = [
    os.path.join(ROOT, "tools", "head_clone_exempt.json"),
]
MIRROR = FILES                                       # 别名，供镜像普查识别

TODAY = "2026-10-27"
PAST = "2026-10-01"       # 比 TODAY 早 26 天 ⇒ 过期
SOON = "2026-10-30"       # 比 TODAY 晚 3 天 ⇒ 提醒（不判红）
FUTURE = "2099-01-01"

REASON = "并行会话的修复还没提交，等它落库之后这条红自然消失"


def entry(gate="check_b.py", cls="inflight", reason=REASON, owner="并行会话", expires=FUTURE):
    e = {"gate": gate, "class": cls, "reason": reason, "owner": owner}
    if expires is not None:
        e["expires"] = expires
    return e


# ── 样本表（@ 结尾的注释行说明每个样本想抓什么）────────────────────────────
OK = {"exemptions": [
    entry("check_a.py", "untracked-input", "结构性：生成器的输入本来就不入库，克隆里必然红", "结构性", None),
    entry("check_b.py", "inflight", REASON, "并行会话", FUTURE),
    entry("check_c.py", "env", "需要真机探针产物，克隆里不可能有", "环境", None),
]}
EXPIRED = {"exemptions": [entry("check_b.py", "inflight", REASON, "并行会话", PAST)]}
SOON_TABLE = {"exemptions": [entry("check_b.py", "inflight", REASON, "并行会话", SOON)]}
BAD_CLASS = {"exemptions": [entry("check_b.py", "随便哪类", REASON, "并行会话", FUTURE)]}
NO_EXPIRES = {"exemptions": [entry("check_b.py", "inflight", REASON, "并行会话", None)]}
DUP = {"exemptions": [entry("check_b.py", "inflight", REASON, "并行会话", FUTURE),
                      entry("check_b.py", "inflight", "另一条重复登记，想抓重复 gate", "并行会话", FUTURE)]}
SHORT_REASON = {"exemptions": [entry("check_b.py", "inflight", "短", "并行会话", FUTURE)]}


def run_gate(tmp, table, today=TODAY, raw=None):
    """把样本表落进沙箱跑被测器 ⇒ (rc, stdout+stderr)。raw 给字符串时按原样写（造坏 JSON）。"""
    path = os.path.join(tmp, "exempt_%d.json" % len(os.listdir(tmp)))
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        if raw is not None:
            f.write(raw)
        else:
            f.write(json.dumps(table, ensure_ascii=False, indent=2))
    cmd = [sys.executable, "-X", "utf8", GATE, "--data", path, "--today", today]
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=120)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main(argv):
    keep = "--keep" in argv
    tmp = tempfile.mkdtemp(prefix="ctrl_hcexempt_")
    fails = []
    checks = []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        if not ok:
            fails.append("%s ｜ %s" % (name, detail))

    try:
        # ① 全部合法且未过期 ⇒ rc=0
        rc, out = run_gate(tmp, OK)
        check("①全合法未过期⇒rc=0", rc == 0 and "✅" in out, "rc=%s" % rc)

        # ② inflight 已过期 ⇒ rc=1 且点名
        rc, out = run_gate(tmp, EXPIRED)
        check("②inflight过期⇒rc=1且点名", rc == 1 and "已过期" in out and "check_b.py" in out,
              "rc=%s 命中=%s" % (rc, "已过期" in out))

        # ③ class 非法 ⇒ rc=1
        rc, out = run_gate(tmp, BAD_CLASS)
        check("③class非法⇒rc=1", rc == 1 and "class=" in out, "rc=%s" % rc)

        # ④ inflight 缺 expires ⇒ rc=1（⛔ 无限期豁免）
        rc, out = run_gate(tmp, NO_EXPIRES)
        check("④inflight缺expires⇒rc=1", rc == 1 and "必须带" in out, "rc=%s" % rc)

        # ⑤ 重复 gate ⇒ rc=1
        rc, out = run_gate(tmp, DUP)
        check("⑤重复gate⇒rc=1", rc == 1 and "重复登记" in out, "rc=%s" % rc)

        # ⑥ reason 太短 ⇒ rc=1
        rc, out = run_gate(tmp, SHORT_REASON)
        check("⑥reason太短⇒rc=1", rc == 1 and "reason" in out, "rc=%s" % rc)

        # ⑦ 表 JSON 坏 ⇒ rc=2（⛔ 带病不许判绿）
        rc, out = run_gate(tmp, None, raw="{ this is not json ")
        check("⑦JSON坏⇒rc=2", rc == 2 and "解析失败" in out, "rc=%s" % rc)

        # ⑧ 表不存在 ⇒ rc=2
        miss = os.path.join(tmp, "definitely_absent.json")
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        p = subprocess.run([sys.executable, "-X", "utf8", GATE, "--data", miss, "--today", TODAY],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=120)
        check("⑧表不存在⇒rc=2", p.returncode == 2 and "不存在" in (p.stdout or "") + (p.stderr or ""),
              "rc=%s" % p.returncode)

        # ⑨ 距到期 3 天 ⇒ rc=0 但有提醒（提醒不判红 —— ⛔ 与②必须不同）
        rc, out = run_gate(tmp, SOON_TABLE)
        check("⑨临到期⇒rc=0且提醒", rc == 0 and "距到期" in out and "🟡" in out,
              "rc=%s 提醒=%s" % (rc, "距到期" in out))
    finally:
        if keep:
            print("ℹ --keep：保留沙箱 %s" % tmp)
        else:
            # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
            #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
            if not rmtree_safe(tmp, tries=3):
                print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    print("=" * 90)
    print("check_head_clone_exempt.py 阳性对照（合成豁免表 ⇒ 该红的必须红）")
    print("=" * 90)
    for name, ok, detail in checks:
        print("%s %s%s" % ("✅" if ok else "❌", name, "" if ok else "  ← " + detail))
    print("─" * 90)
    print("通过 %d / %d" % (len(checks) - len(fails), len(checks)))
    if fails:
        print("⛔ 有 %d 项不符合预期 —— 到期守卫可能已失效，⛔ 别信它的绿" % len(fails))
        sys.exit(len(fails))
    print("✅ 对照全部符合预期（过期/残缺/重复必红，JSON坏与表缺失 rc=2，临到期只提醒）")
    sys.exit(0)


if __name__ == "__main__":
    main(sys.argv[1:])
