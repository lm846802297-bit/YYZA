# -*- coding: utf-8 -*-
"""ctrl_checkers_structure.py —— `check_checkers_structure.py` 的**阳性对照**。

## 为什么需要（判据 35u／35jm：看守者自己也可能失效）

`check_checkers_structure.py` 是守 `tools/checkers.json` 结构的器。
但如果它自己的断言写松了（例如只查重复、不查顺序），它会**恒绿** ——
那么「整体重排」「同名折叠」这两个真实事故依旧没人拦。

⇒ 本对照造出**四种**真实的破坏形态，逐一确认守门器**必须变红**：

  A `reorder`       —— 整体按文件名重排（2026-10-28 事故①：diff 炸成 1145+/1043−）
  B `fold_dup`      —— 同名双口径被折叠成两条相同（事故②：**默认窄扫静默消失**）
  C `drop_entry`    —— 删掉一条基线条目（某器从回归里静默消失）
  D `truncate`      —— 截断到 5 条（射程塌陷 ⇒ 应判 rc=2「不可判」而非绿）

**阴性对照**：合法新增（末尾追加／中间插入）⇒ 守门器必须 **rc=0 不误报**。
⚠️ 这条和阳性同等重要：若合法新增也变红，本器就会恒红然后被人无视。

## 工程要点

- 守门器的 ②③ 项需要 **git HEAD 基线** ⇒ 沙箱必须是一个**独立 git 仓库**
  （`git init` ＋ 一次提交把所有条目作为 HEAD），否则它会走 rc=2「不可判」分支，
  阳性对照就测不到 ②③。
- 沙箱只用系统临时目录，跑完清理；⛔ 不碰真实 `tools/checkers.json`。
- 每个场景独立 `git init` 一个新仓库（避免上一次的提交污染下一次的 HEAD）。

判据：A/B/C 三案守门器 **rc=1 且点名对应断言**；D 案 **rc=2**；两个阴性案 **rc=0**。
"""
import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
# 🔴 2026-10-28 补（判据 35hk）：本器会 spawn `check_safe_rmtree.py` 子进程，
#    ⛔ 不设则子进程继承系统控制台编码（中文 Windows = cp936/GBK），
#    它一 print 非 GBK 字符（✅/⛔/中文标点）就 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

CHECKER = "check_checkers_structure.py"
SRC_CHECKER = os.path.join(REPO, "tools", CHECKER)
SRC_REG = os.path.join(REPO, "tools", "checkers.json")
BASE_TAG = "ctrlstruct-base"   # 基准提交的 tag（场景间 git reset --hard 复位用）


def _git(sb, *args):
    return subprocess.run(["git"] + list(args), cwd=sb, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def _make_repo(entries):
    """建一个**独立 git 仓库**：tools/checkers.json ＋ 一次提交（作为 HEAD 基线）。"""
    sb = tempfile.mkdtemp(prefix="ctrlstruct_")
    os.makedirs(os.path.join(sb, "tools"))
    shutil.copy2(SRC_CHECKER, os.path.join(sb, "tools", CHECKER))
    _write_reg(sb, entries)
    _git(sb, "init", "-q")
    _git(sb, "config", "user.email", "ctrl@local")
    _git(sb, "config", "user.name", "ctrl")
    _git(sb, "add", "-A")
    _git(sb, "commit", "-q", "-m", "base")
    _git(sb, "tag", BASE_TAG)          # ⚠️ 必须打 tag：B 案会补一次 commit 改掉 HEAD
    return sb


def _reset_repo(sb):
    """把仓库复位回 HEAD 提交态（场景之间复用同一个仓库）。

    🔴 2026-10-28 提速（实测 53.5s → 9.6s）。**瓶颈不是建仓，是删仓**：
       `_make_repo` 只要 **0.27s**，但 `shutil.rmtree(git 仓库)` 要 **6.7–7.8s**
       —— 与文件数关系不大（27 文件／26KB 也要 6.7s），是 `.git` 目录触发了
       运行时删除守卫的重扫描（判据 35tw 同源）。
       原设计 7 个场景各建各删 ⇒ 光是删除就 ≈ **47s**，占总耗时 88%。
       ⇒ 改为**建一次、场景间 `git reset --hard` 复位、最后一次才删**。
       实测：6 轮「改文件 + 跑守门器 + reset」合计 **0.81s**，末次删除 7.84s ⇒ 总计 ≈ 9s。
    ⚠️ 复位必须连**未跟踪文件**一起清（`git clean -fdq`）——B 案会自造
       `check_fake_dual.py` 并补一次提交，若只 reset 不 clean，那个提交会留在历史里，
       污染后续场景的 HEAD 基线（本对照的 ②③ 依赖 HEAD，被污染即假绿）。
       ⚠️ 但 B 案**改过 HEAD**（多一次 commit）⇒ 复位还要回到「base」提交，
       故 `_make_repo` 里给基准提交打 tag，复位时 `git reset --hard <tag>`。
    """
    _git(sb, "reset", "--hard", "-q", BASE_TAG)
    _git(sb, "clean", "-fdq")


def _write_reg(sb, entries):
    io.open(os.path.join(sb, "tools", "checkers.json"), "w",
            encoding="utf-8", newline="").write(
        json.dumps({"checkers": entries}, ensure_ascii=False, indent=2) + "\n")


def _run_checker(sb):
    r = subprocess.run([sys.executable, os.path.join("tools", CHECKER)], cwd=sb,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=180)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _baseline_entries():
    """取真实登记表作为基线（保证 100+ 条，越过守门器的射程下限）。"""
    with io.open(SRC_REG, encoding="utf-8") as f:
        return json.load(f)["checkers"]


def main():
    print("=" * 78)
    print("ctrl_checkers_structure —— 结构守门器的阳性对照")
    print("=" * 78)

    if not os.path.exists(SRC_CHECKER):
        print("[FAIL] 被测守门器不存在：%s" % SRC_CHECKER)
        return 1

    base = _baseline_entries()
    print("基线条目：%d 条（取自真实 checkers.json）" % len(base))
    if len(base) < 100:
        print("[FAIL] 基线不足 100 条 ⇒ 守门器会判射程塌陷，本对照无法进行")
        return 1

    results = []

    def ck(name, ok, detail=""):
        results.append((name, bool(ok), detail))
        print("  %s %-46s %s" % ("PASS" if ok else "FAIL", name, detail))

    # 🔴 2026-10-28 提速：整个 main 只建一次仓库，场景之间 _reset_repo 复位。
    #   实测建仓 0.27s、删仓 6.7-7.8s（.git 触发运行时删除守卫重扫描，判据 35tw 同源）
    #   ⇒ 原设计 7 个场景各建各删，光删除就约 47s／53.5s。复用后约 9.6s。
    sb = _make_repo(base)
    try:
        # 基线：未破坏 ⇒ 必须绿
        rc, out = _run_checker(sb)
        print("")
        print("[基线] 原样 -> rc=%d %s" % (rc, "OK" if rc == 0 else "FAIL"))
        ck("基线（未破坏）rc=0", rc == 0, "" if rc == 0 else "rc=%d" % rc)
        if rc != 0:
            for ln in out.strip().splitlines()[-6:]:
                print("     | %s" % ln.strip()[:96])

        # A 整体重排（事故一：diff 炸成 1145+/1043-）
        _reset_repo(sb)
        _write_reg(sb, sorted(base, key=lambda e: e.get("file") or ""))
        rc, out = _run_checker(sb)
        hit3 = ("③" in out) and ("FAIL" in out)
        print("")
        print("[A reorder] 整体按文件名重排 -> rc=%d" % rc)
        ck("A 重排被抓到（③ 顺序断言）", rc == 1 and hit3,
           "" if (rc == 1 and hit3) else "rc=%d hit3=%s" % (rc, hit3))

        # B 同名折叠（事故二：默认窄扫静默消失）
        _reset_repo(sb)
        fold = json.loads(json.dumps(base))
        from collections import Counter
        cnt = Counter(e.get("file") for e in fold)
        dupfile = next((f for f, n in cnt.items() if n > 1), None)
        if dupfile is None:
            # 基线里没有同名双口径 ⇒ 自造一组并补一次提交（使 HEAD 认得它）
            fold.append({"file": "check_fake_dual.py", "kind": "screen",
                         "ok_rc": [0], "desc": "A 口径"})
            fold.append({"file": "check_fake_dual.py", "kind": "screen",
                         "ok_rc": [0], "args": ["--wide"], "desc": "B 口径"})
            _write_reg(sb, fold)
            _git(sb, "add", "-A")
            _git(sb, "commit", "-q", "-m", "dual")
            dupfile = "check_fake_dual.py"
        idx = [i for i, e in enumerate(fold) if e.get("file") == dupfile]
        wide = next((fold[i] for i in idx if fold[i].get("args")), fold[idx[0]])
        fold[idx[0]] = json.loads(json.dumps(wide))
        _write_reg(sb, fold)
        rc, out = _run_checker(sb)
        hit = (("①" in out) or ("②" in out)) and ("FAIL" in out)
        print("")
        print("[B fold_dup] 同名折叠（%s） -> rc=%d" % (dupfile, rc))
        ck("B 同名折叠被抓到（① 重复 / ② 丢条目）", rc == 1 and hit,
           "" if (rc == 1 and hit) else "rc=%d hit=%s" % (rc, hit))

        # C 删一条基线条目
        _reset_repo(sb)
        drop = json.loads(json.dumps(base))
        victim = drop[0].get("file")
        drop = [e for e in drop if e.get("file") != victim]
        _write_reg(sb, drop)
        rc, out = _run_checker(sb)
        hit2 = ("②" in out) and ("FAIL" in out)
        print("")
        print("[C drop_entry] 删掉 %s -> rc=%d" % (victim, rc))
        ck("C 基线丢条目被抓到（② 断言）", rc == 1 and hit2,
           "" if (rc == 1 and hit2) else "rc=%d hit2=%s" % (rc, hit2))

        # D 截断（射程塌陷 ⇒ rc=2 不可判）
        _reset_repo(sb)
        _write_reg(sb, base[:5])
        rc, out = _run_checker(sb)
        print("")
        print("[D truncate] 截断到 5 条 -> rc=%d（期望 2 = 不可判）" % rc)
        ck("D 射程塌陷判 rc=2（不是绿）", rc == 2,
           "" if rc == 2 else "rc=%d（若为 0 = 恒绿；若为 1 = 语义不对）" % rc)

        # E/F 阴性：合法新增不许误报
        for label, mutate in (
            ("E 阴性·末尾新增", lambda d: d + [{"file": "check_brand_new.py",
                                                "kind": "gate", "ok_rc": [0], "desc": "新"}]),
            ("F 阴性·中间插入", lambda d: d[:3] + [{"file": "check_inserted.py",
                                                    "kind": "screen", "ok_rc": [0],
                                                    "desc": "插中间"}] + d[3:]),
        ):
            _reset_repo(sb)
            _write_reg(sb, mutate(json.loads(json.dumps(base))))
            rc, out = _run_checker(sb)
            print("")
            print("[%s] -> rc=%d（期望 0）" % (label, rc))
            ck("%s 不误报" % label.split("·")[0], rc == 0,
               "" if rc == 0 else "rc=%d（合法新增被误判 = 本器会恒红）" % rc)
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(sb, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(sb))

    # 汇总
    bad = [(n, d) for n, ok, d in results if not ok]
    print("")
    print("=" * 78)
    print("汇总: PASS=%d FAIL=%d（核 %d 项）" % (len(results) - len(bad), len(bad), len(results)))
    if bad:
        print("不符合项：")
        for n, d in bad:
            print("   - %s %s" % (n, d))
        print("   ⚠ 阳性案漏检 ⇒ 守门器断言写松了，那些破坏会静默通过。")
        print("   ⚠ 阴性案误报 ⇒ 守门器会恒红，然后被无视（与恒绿同族病）。")
        print("=" * 78)
        return 1
    print("OK 四种破坏逐一被抓（A/B/C 判 rc=1、D 判 rc=2），两种合法新增不误报")
    print("真实 tools/checkers.json 未被改动（全程沙箱 git 仓库）。")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
