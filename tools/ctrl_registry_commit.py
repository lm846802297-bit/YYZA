# -*- coding: utf-8 -*-
"""ctrl_registry_commit.py —— check_registry_commit.py 的阳性/阴性对照（判据 35dh④／35fw）

四例，全部在 `tempfile.mkdtemp()` 里现建**沙箱 git 仓库**（⛔ 不碰本仓任何文件；
⛔ 不 rmtree 沙箱——判据 35je 记载「沙箱收尾 rmtree 被 safe-delete 批量守卫打死」曾白查 40 分钟）：

  对照 0 器 ＋ 登记**同批提交**              ⇒ 器 rc=0（⭐ 防恒红：证明本器不是恒红）
  对照 1 只提交器、`checkers.json` 留未提交  ⇒ 器 rc=1 且点名 `checkers.json`（R1 · 复现 50acc6d5 形态）
  对照 2 器已提交但登记表里没有它            ⇒ 器 rc=1 且点名「未登记」（R2）
  对照 3 **只**提交 `ctrl_*.py`（登记表脏）   ⇒ 器 rc=0（⭐ **阴性对照**：射程收窄，⛔ 不误抓）

判据来源：2026-10-18 提交 `50acc6d5` 只 `git add` 了两个新件、`checkers.json` 的登记改动漏在工作区
⇒ 「新建 → 登记 → 提交显式路径」三连缺第三步。本对照用 `WB_REPO_UNDER_TEST` 把器指向沙箱仓库。
"""
import io
import json
import os
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(TOOLS, "check_registry_commit.py")


def git(repo, *args):
    r = subprocess.run(["git", "-c", "user.email=ctrl@example.com", "-c", "user.name=ctrl"] + list(args),
                       cwd=repo, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=60)
    if r.returncode != 0:
        raise RuntimeError("git %s rc=%d：%s" % (" ".join(args), r.returncode, (r.stderr or "")[:200]))
    return r


def make_repo(dummy_registered=True, commit_registry=True, only_ctrl=False):
    """造一个沙箱仓库；返回路径。"""
    d = tempfile.mkdtemp(prefix="regctrl_")
    os.makedirs(os.path.join(d, "tools"))
    reg = {"checkers": ([{"file": "check_dummy.py", "kind": "gate"}] if dummy_registered else [])}
    io.open(os.path.join(d, "tools", "checkers.json"), "w", encoding="utf-8").write(
        json.dumps(reg, ensure_ascii=False, indent=2) + "\n")
    git(d, "init", "-q")
    if only_ctrl:
        io.open(os.path.join(d, "tools", "ctrl_dummy.py"), "w", encoding="utf-8").write("# ctrl\n")
        git(d, "add", "tools/ctrl_dummy.py")
    else:
        io.open(os.path.join(d, "tools", "check_dummy.py"), "w", encoding="utf-8").write("# dummy gate\n")
        git(d, "add", "tools/check_dummy.py")
        if commit_registry:
            git(d, "add", "tools/checkers.json")
    git(d, "commit", "-q", "-m", "case setup")
    return d


def run_checker(repo):
    env = dict(os.environ)
    env["WB_REPO_UNDER_TEST"] = repo
    r = subprocess.run([sys.executable, CHECK], cwd=TOOLS, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=120)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    cases = [
        ("对照 0 器＋登记同批提交（干净）", dict(), 0, None),
        ("对照 1 只提交器、登记留未提交", dict(commit_registry=False), 1, "checkers.json"),
        ("对照 2 器已提交但登记表里没有它", dict(dummy_registered=False), 1, "未登记"),
        ("对照 3 只提交 ctrl_（阴性对照：不该抓）", dict(only_ctrl=True), 0, None),
    ]
    bad = []
    for name, kw, want_rc, want_text in cases:
        repo = make_repo(**kw)
        rc, out = run_checker(repo)
        ok = (rc == want_rc) and (want_text is None or want_text in out)
        line = [l.strip() for l in out.splitlines() if l.strip()]
        detail = (line[0] if line else "")[:90]
        print("%s %-38s rc=%d（期望 %d）｜%s" % ("✅" if ok else "🔴", name, rc, want_rc, detail))
        if not ok:
            bad.append((name, rc, want_rc, want_text, out[-400:]))

    # ── ⑤ 白盒：self_check() 纯函数（判据 35ny「恒绿不可信」射程自检自己的射程）──
    import check_registry_commit as mod
    A = mod.ANCHOR_CHECKERS
    ok_sw = sorted(A) + ["_pseudo_%02d.py" % i for i in range(40 - len(A))]
    # ① 正常世界（真仓库、条目够、锚点全在）不许红
    f1, _ = mod.self_check(120, set(ok_sw), True)
    if f1:
        bad.append(("白盒①正常世界误报红", f1))
    # ② 条目数塌下限 ⇒ 必须红
    f2, _ = mod.self_check(30, set(ok_sw), True)
    if not f2:
        bad.append("白盒②条目塌下限未报红")
    # ③ 锚点丢 1 个 ⇒ 必须红且点名**类别**
    lost_name = sorted(A)[0]
    f3, _ = mod.self_check(120, [x for x in ok_sw if x != lost_name], True)
    if not f3 or not any(lost_name in s for s in f3):
        bad.append("白盒③锚点丢失未红或未点名：%s" % f3)
    elif ("%s: %s" % (mod._label_of(A, lost_name), lost_name)) not in " ".join(f3):
        bad.append("白盒③锚点丢失未点出类别（应出现「%s: %s」）：%s"
                   % (mod._label_of(A, lost_name), lost_name, f3))
    # ④ 传 set（旧喂法）兜底「未分类」且不崩
    fs, _ = mod.self_check(120, [x for x in ok_sw if x != lost_name], True, anchors=set(A))
    if not fs:
        bad.append("白盒④传 set 未报红（旧喂法兼容路径失效）")
    elif ("%s: %s" % (mod._ANCHOR_UNLABELED, lost_name)) not in " ".join(fs):
        bad.append("白盒④传 set 未兜底「未分类」：%s" % fs)
    # ⑤ 沙箱侧（is_real_repo=False）必须跳过 ⇒ 不红
    f5, l5 = mod.self_check(0, set(), False)
    if f5 or l5 is not None:
        bad.append("白盒⑤沙箱侧未跳过（应返回 ([], None)）：%s / %s" % (f5, l5))
    if not bad:
        print("✅ 白盒自检 5 项全过（①正常不红 ②塌下限必红 ③锚点丢必红且点名类别 ④set 兜底未分类 ⑤沙箱跳过）")

    if bad:
        print("❌ 阳性对照失败 %d 例：" % len(bad))
        for name, rc, want_rc, want_text, tail in bad:
            print("   · %s：rc=%d（期望 %d，期望文本 %r）\n%s" % (name, rc, want_rc, want_text, tail))
        return 1
    print("阳性对照全部成立：%d 例（含阴性对照 1 例）——R1/R2 都能红，且「只提 ctrl_」不误抓" % len(cases))
    return 0


if __name__ == "__main__":
    sys.exit(main())
