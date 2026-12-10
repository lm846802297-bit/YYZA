# -*- coding: utf-8 -*-
"""tools/ctrl_skill_bundle.py —— `check_skill_bundle.py` 的阳性对照（2026-10-28 新登记时配套）

## 它证明什么（⛔ 只断言 rc ＝只证明没崩）
`check_skill_bundle.py` 是 Node 器 `tools/_verify_dsh_skills.cjs` 的 Python 外壳
（`.cjs` 进不了 `run_checks.py`）。外壳最容易死成**恒绿**：node 起不来、
输出格式改了导致解析不到、或者把「退役残渣跳过」误写成「静默放过」——
三种都会让门禁全绿而问题堆积。所以本对照用 `DSH_SKILLS_BASE` 指到 `%TEMP%` 里的
**假 skills 根**，造三种目录实跑外壳，逐段查**关键输出片段**：

  ① 全合法：`aa-ok/SKILL.md`（合法 frontmatter）
       ⇒ rc=0，输出含 `RESULT: PASS` / `1/1 通过`，且**不得**出现跳过汇总
       （证明「没有退役残渣时不会凭空多报一个跳过」）。
  ② 再加「只剩 `.trash` 的退役目录」`bb-retired/`
       ⇒ 仍 rc=0，但输出**必须**含 `[-- ]` / `另跳过 1 个退役残渣` /
         `跳过（退役残渣）: 1 个 -> bb-retired`
       （证明退役残渣不判红、但按本项目铁律**必须单列露出**，⛔ 不许静默通过）。
  ③ 换成「有 `helper.py` 却无 SKILL.md」的 `cc-broken/`
       ⇒ rc=1，输出点名 `cc-broken` 且含分诊文案
         `缺 SKILL.md（但目录内有内容`（证明门禁**红得起来**，不是恒绿摆设）。

## 纪律
· 只写 `%TEMP%`（`tempfile.mkdtemp`），⛔ 不碰工作区（判据 35fw）。
· 清理走 `safe_rmtree.cleanup_safe`（判据 35tw：桌面端 audit hook 会打断裸 `shutil.rmtree`）。
· 每段印 `[OK ]`／`[!! ]`，末尾一行机器可读 `RESULT:`。

退出码：0＝3/3 段全部断言成立 ｜ 1＝有断言不成立（打印是哪一段哪一条）
跑法：`python tools/ctrl_skill_bundle.py`（约 3–6 s）
"""
import os
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from safe_rmtree import cleanup_safe  # noqa: E402  判据 35tw

# 🔴 判据 35hk：本文件 spawn 的 python 子进程统一 UTF-8，否则子进程按 cp936 输出 ⇒ 中文/符号炸
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHECKER = os.path.join(HERE, "check_skill_bundle.py")
SKILL_TMPL = "---\nname: %s\ndescription: 测试用\n---\n"


def _mk_skill(base, name):
    """造一个合法 skill 目录（frontmatter 的 name 必须与目录名一致，否则 .cjs 会判 kebab 不符）。"""
    d = os.path.join(base, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(SKILL_TMPL % name)
    return d


def _mk_retired(base, name):
    """造一个「退役残渣」目录：没有 SKILL.md，只剩 .trash 里的本地态。"""
    d = os.path.join(base, name)
    os.makedirs(os.path.join(d, ".trash"), exist_ok=True)
    with open(os.path.join(d, ".trash", "SKILL.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(SKILL_TMPL % name)
    return d


def _mk_broken(base, name):
    """造一个「非 dot 内容却没有 SKILL.md」的目录：应判红（退役没清干净）。"""
    d = os.path.join(base, name)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "helper.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# 退役没清干净：脚本还在、SKILL.md 已被删\n")
    return d


def _run(base):
    env = dict(os.environ)
    env["DSH_SKILLS_BASE"] = base
    return subprocess.run([sys.executable, CHECKER], cwd=ROOT, env=env,
                          capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)


def _show(tag, r):
    print("--- %s：rc=%d，外壳输出尾 6 行 ---" % (tag, r.returncode))
    lines = (r.stdout or "").replace("\r\n", "\n").strip().split("\n")
    for line in lines[-6:]:
        print("  " + line)


def _expect(fails, tag, cond, what):
    if cond:
        print("[OK ] %s  %s" % (tag, what))
    else:
        print("[!! ] %s  ✗ %s" % (tag, what))
        fails.append("%s: %s" % (tag, what))


def main():
    print("ctrl_skill_bundle：check_skill_bundle.py 的阳性对照（3 段；只写 %TEMP%，⛔ 不碰工作区）")
    if not os.path.isfile(CHECKER):
        print("FAIL 被测门禁不存在：%s" % CHECKER)
        print("RESULT: FAIL（缺 check_skill_bundle.py，对照无从下手）")
        return 1

    fails = []
    cases = []
    tmp = tempfile.mkdtemp(prefix="ctrl_skill_bundle_")
    try:
        # ── ① 全合法：只在「有真违规/真跳过」时才允许出现对应字样 ─────────────
        c1 = os.path.join(tmp, "case1_ok")
        os.makedirs(c1)
        _mk_skill(c1, "aa-ok")
        r1 = _run(c1)
        _show("① 全合法", r1)
        _expect(fails, "①", r1.returncode == 0, "rc=0（实际 %d）" % r1.returncode)
        _expect(fails, "①", "RESULT: PASS" in r1.stdout, "输出含 RESULT: PASS")
        _expect(fails, "①", "1/1 通过" in r1.stdout, "输出含 1/1 通过（真校验 1 个）")
        _expect(fails, "①", "退役残渣跳过 0" in r1.stdout,
                "RESULT 行显式写「退役残渣跳过 0」（零跳过也要露数）")
        _expect(fails, "①", "跳过（退役残渣）" not in r1.stdout,
                "无退役残渣时⛔ 不得凭空打跳过名单行")
        cases.append("①全合法 rc=%d" % r1.returncode)

        # ── ② 退役残渣：不判红，但必须单列露出（⛔ 不许静默）───────────────
        c2 = os.path.join(tmp, "case2_retired")
        os.makedirs(c2)
        _mk_skill(c2, "aa-ok")
        _mk_retired(c2, "bb-retired")
        r2 = _run(c2)
        _show("② 退役残渣", r2)
        _expect(fails, "②", r2.returncode == 0, "rc=0（退役残渣不算不通过；实际 %d）" % r2.returncode)
        _expect(fails, "②", "RESULT: PASS" in r2.stdout, "输出含 RESULT: PASS")
        _expect(fails, "②", "1/1 通过" in r2.stdout, "分母只算真校验的 1 个（1/1 通过）")
        _expect(fails, "②", "另跳过 1 个退役残渣" in r2.stdout, "输出含「另跳过 1 个退役残渣」")
        _expect(fails, "②", "跳过（退役残渣）: 1 个 -> bb-retired" in r2.stdout,
                "跳过名单点名 bb-retired")
        _expect(fails, "②", "[-- ]" in r2.stdout, "逐目录行有 [-- ] 标记")
        cases.append("②退役残渣 rc=%d" % r2.returncode)

        # ── ③ 真红：有非 dot 内容却无 SKILL.md ⇒ rc=1 且分诊点名 ────────────
        c3 = os.path.join(tmp, "case3_broken")
        os.makedirs(c3)
        _mk_skill(c3, "aa-ok")
        _mk_broken(c3, "cc-broken")
        r3 = _run(c3)
        _show("③ 真红", r3)
        _expect(fails, "③", r3.returncode == 1, "rc=1（实际 %d）" % r3.returncode)
        _expect(fails, "③", "RESULT: FAIL" in r3.stdout, "输出含 RESULT: FAIL")
        _expect(fails, "③", "cc-broken" in r3.stdout, "点名不通过目录 cc-broken")
        _expect(fails, "③", "缺 SKILL.md（但目录内有内容" in r3.stdout,
                "含分诊文案「缺 SKILL.md（但目录内有内容…」")
        cases.append("③真红 rc=%d" % r3.returncode)
    finally:
        cleanup_safe(tmp)
        print("清理：%s %s" % (tmp, "已删" if not os.path.exists(tmp) else "⚠ 仍在"))

    print("读数：%s" % " ／ ".join(cases))
    if fails:
        print("不成立的断言（%d 条）：" % len(fails))
        for f in fails:
            print("  ✗ %s" % f)
        print("RESULT: FAIL（对照不成立：外壳可能恒绿／解析退化／静默跳过）")
        return 1
    print("RESULT: PASS（3/3 段成立：全合法绿、退役残渣绿但露出、真红红得起来）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
