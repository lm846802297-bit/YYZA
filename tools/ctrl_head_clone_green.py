#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/ctrl_head_clone_green.py —— check_head_clone_green.py 的阳性对照（判据 35dh④／35uu）

为什么对照不用真克隆（判据 35vi）：
    被测器的真跑要 `git worktree add` 11,522 个文件 ＋ 110 个门禁（≈60–90s），
    ⛔ 对照件每次跑一分钟不现实，而且会把「断言失败」和「环境慢」混在一起。
    ⇒ 本对照只喂它 **`--classify-only`＋样本行**，验证「判定逻辑能不能红、会不会洗绿」。
    真克隆路径由被测器自己的 `--keep`／真跑覆盖，两者分工在它的 docstring 里。

四条判据逐条对应：
    ① 未登记的红 ⇒ 必须 rc=1（⛔ 不许静默放过）
    ② 登记齐且未过期 ⇒ rc=0
    ③ `inflight` 到期仍红 ⇒ rc=1（⛔ 豁免不许无限期）
    ④ 登记了却不再红（stale）⇒ rc=0 但必须点名「可删」（防豁免表腐烂）
    ⑤ 豁免表结构坏（inflight 缺 expires / class 非法 / 理由太短）⇒ rc=2（⛔ 带病不许判定）
    ⑥ ENV／REVIEW 不算红（判据 35st／35vm）

⛔ 本对照不碰真仓库：样本行与豁免表都写在临时目录，用完删除。
   镜像口径（判据 35vl）：被测器读 tools/head_clone_exempt.json，本对照用 `--exempt` 换成沙箱文件，
   两条路径都登记在下面的 FILES 里，供 check_ctrl_mirror_census.py 比对。

用法：python tools/ctrl_head_clone_green.py [--keep]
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
GATE = os.path.join(ROOT, "tools", "check_head_clone_green.py")

# 判据 35vl：被测器读的基线文件 —— 本对照必须能把它换成沙箱副本
FILES = [
    os.path.join(ROOT, "tools", "head_clone_exempt.json"),
]
MIRROR = FILES                                       # 别名，供镜像普查识别

TODAY = "2026-10-27"
PAST = "2026-10-01"
FUTURE = "2099-01-01"

EXEMPT_OK = {
    "_README": "对照沙箱用",
    "exemptions": [
        {"gate": "check_a.py", "class": "untracked-input",
         "reason": "结构性：生成器输入本来就不入库", "owner": "结构性"},
        {"gate": "check_b.py", "class": "inflight",
         "reason": "并行会话的修复还没提交，等它落库",
         "owner": "并行会话", "expires": FUTURE},
    ],
}
EXEMPT_EXPIRED = {
    "exemptions": [
        {"gate": "check_b.py", "class": "inflight",
         "reason": "并行会话的修复还没提交，等它落库",
         "owner": "并行会话", "expires": PAST},
    ],
}
EXEMPT_BAD = {
    "exemptions": [
        {"gate": "check_b.py", "class": "inflight",
         "reason": "并行会话的修复还没提交，等它落库", "owner": "并行会话"},
        {"gate": "check_c.py", "class": "随便", "reason": "短", "owner": "无"},
    ],
}


def row(file, status, rc=1, tail="合成样本"):
    return {"file": file, "kind": "gate", "status": status, "rc": rc,
            "secs": 0.01, "tail": tail}


def run_gate(tmp, rows, exempt, extra=None):
    """把样本行与豁免表落进沙箱，跑被测器的 --classify-only ⇒ (rc, payload, stdout)。"""
    rows_path = os.path.join(tmp, "rows.json")
    ex_path = os.path.join(tmp, "exempt.json")
    with io.open(rows_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rows, ensure_ascii=False, indent=2))
    with io.open(ex_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(exempt, ensure_ascii=False, indent=2))
    cmd = [sys.executable, "-X", "utf8", GATE,
           "--classify-only", rows_path, "--exempt", ex_path, "--json"] + (extra or [])
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=300)
    try:
        payload = json.loads((p.stdout or "").strip() or "{}")
    except ValueError:
        payload = {"_raw": (p.stdout or "")[:400]}
    return p.returncode, payload, (p.stdout or "") + (p.stderr or "")


def main(argv):
    keep = "--keep" in argv
    tmp = tempfile.mkdtemp(prefix="ctrl_headclone_")
    fails = []
    checks = []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        if not ok:
            fails.append("%s ｜ %s" % (name, detail))

    try:
        # ① 未登记的红 ⇒ rc=1（⛔ 不许静默放过）
        rc, got, out = run_gate(tmp, [row("check_x.py", "FAIL")], EXEMPT_OK)
        check("①未登记红⇒rc=1", rc == 1 and got.get("unexplained") == ["check_x.py"],
              "rc=%s unexplained=%s" % (rc, got.get("unexplained")))

        # ② 登记齐且未过期 ⇒ rc=0
        rc, got, out = run_gate(tmp, [row("check_a.py", "FAIL"), row("check_b.py", "FAIL")],
                                EXEMPT_OK)
        check("②全登记未过期⇒rc=0", rc == 0 and not got.get("unexplained")
              and len(got.get("explained") or []) == 2,
              "rc=%s explained=%s" % (rc, len(got.get("explained") or [])))

        # ③ inflight 到期仍红 ⇒ rc=1（⛔ 豁免不许无限期）
        rc, got, out = run_gate(tmp, [row("check_b.py", "FAIL")], EXEMPT_EXPIRED)
        exp = got.get("expired") or []
        check("③inflight过期⇒rc=1", rc == 1 and exp and exp[0].get("gate") == "check_b.py",
              "rc=%s expired=%s" % (rc, exp))

        # ④ 登记了却不再红 ⇒ rc=0 但点名「可删」
        rc, got, out = run_gate(tmp, [row("check_a.py", "PASS", 0)], EXEMPT_OK)
        check("④登记却已绿⇒stale点名", rc == 0 and set(got.get("stale") or []) ==
              {"check_a.py", "check_b.py"},
              "rc=%s stale=%s" % (rc, got.get("stale")))

        # ⑤ 豁免表结构坏 ⇒ rc=2（⛔ 带病不许判定）
        rc, got, out = run_gate(tmp, [row("check_b.py", "FAIL")], EXEMPT_BAD)
        check("⑤结构坏⇒rc=2", rc == 2 and len(got.get("struct_errors") or []) >= 3,
              "rc=%s struct_errors=%s" % (rc, len(got.get("struct_errors") or [])))

        # ⑥ ENV／REVIEW 不算红（判据 35st／35vm）
        rc, got, out = run_gate(tmp, [row("check_e.py", "ENV", 3), row("check_r.py", "REVIEW")],
                                {"exemptions": []})
        check("⑥ENV/REVIEW不算红⇒rc=0", rc == 0 and not got.get("unexplained"),
              "rc=%s unexplained=%s" % (rc, got.get("unexplained")))
    finally:
        if keep:
            print("ℹ --keep：保留沙箱 %s" % tmp)
        else:
            # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
            #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
            if not rmtree_safe(tmp, tries=3):
                print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    print("=" * 78)
    print("check_head_clone_green.py 阳性对照（合成行 ⇒ 判定逻辑必须逐项对应）")
    print("=" * 78)
    for name, ok, detail in checks:
        print("%s %s%s" % ("✅" if ok else "❌", name, "" if ok else "  ← " + detail))
    print("─" * 78)
    print("通过 %d / %d" % (len(checks) - len(fails), len(checks)))
    if fails:
        print("⛔ 有 %d 项不符合预期 —— 被测器可能失效，⛔ 别信它的绿" % len(fails))
        sys.exit(len(fails))
    print("✅ 对照全部符合预期（未登记/过期必红、ENV 不判红、结构坏 rc=2、stale 要点名）")
    sys.exit(0)


if __name__ == "__main__":
    main(sys.argv[1:])
