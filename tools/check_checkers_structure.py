# -*- coding: utf-8 -*-
"""check_checkers_structure.py —— `tools/checkers.json` 的**结构守门器**。

## 为什么需要（判据 35tw·补，2026-10-28 我亲手撞的两次）

同一轮里我把这份登记表**改坏过两次**，两次都「门禁没报错、但我自己比对才发现」：

  ① **整体重排**：用 `json.dump` 前顺手写了 `sort(key=file)`。
     该文件原本按**功能族分组**（首条是 `check_encoding_guard.py`，不是字母序），
     重排后 diff 从「+2 条」炸成 **1145+/1043−** ⇒ 真实改动被噪声彻底淹没。

  ② **同名折叠**：用 `{e["file"]: e}` 建字典去配对。
     `check_zero_denominator.py` 有**两口径条目**（`args` 缺省 ＋ `args=["--wide"]`），
     同名即键冲突 ⇒ 缺省那条被 `--wide` 覆盖、并生成两条一模一样的 `--wide`。
     ⚠️ 最严重的后果：**C3 默认窄扫从回归里静默消失**，而门禁全绿。

⇒ 两者都能被同一组结构断言抓住，所以固化成守门器，⛔ 不再靠人「事后比对」。

## 判据（四条，全部为「结构」而非「内容」）

  ① **无重复键**：`(file, args)` 唯一。⛔ 别用 `file` 单列当键 ——
     `check_zero_denominator` 就是同名双口径的现行实例。
  ② **基线条目一个都没丢**：HEAD 里有的 `(file,args)`，当前必须有。
     （丢条目＝某检查器从回归里静默消失，是本器最重的一条。）
  ③ **基线的相对顺序被保留**：HEAD 的键序列必须是当前的**子序列**。
     （新增条目允许插在任意位置，但 ⛔ 不许把老条目重排 —— 那会制造假 diff。）
  ④ **字段最小完备**：每条要有 `file` / `kind` / `ok_rc`；`kind` 取自合法枚举。

## 为什么用 HEAD 当基线（而不是另存快照文件）

- HEAD 天然是「上一次提交的已知良好状态」，不需要额外快照文件（少一处会漂移的事实源）。
- **并行会话新增条目不会误报**：本器只要求「基线 ⊆ 当前」＋「顺序是子序列」
  ⇒ **纯新增永远合法**。这条是本器能被长期留在门禁里的前提。
- ⚠️ 若某次提交**故意**删条目/重排（罕见），本器会红 ⇒ 在 note 里写明理由后，
  随同一次提交让 HEAD 前进即可自然转绿（⛔ 不要为本器开白名单，那会让它恒绿）。

## 射程自检（判据 35jm）

  · 登记条数下限 100（防「文件被截断成空表」时本器安静变绿）
  · `git show` 失败（不在 git 仓库／浅克隆）⇒ **rc=2「不可判」**，
    ⛔ 不判绿（没有基线就无法验结构，静默放行＝恒绿）

退出码：0＝结构完好 ｜ 1＝有不符合项 ｜ 2＝不可判（无 git 基线／射程塌陷）
"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REL = "tools/checkers.json"

MIN_ENTRIES = 100          # 射程下限（防截断后安静变绿）
KINDS = {"gate", "screen", "accept", "legacy"}


def entry_key(e):
    """条目身份＝(file, args)。

    🔴 ⛔ **不能只用 file**：`check_zero_denominator.py` 存在两口径条目
       （`args` 缺省 ＝ C3 默认窄扫；`args=["--wide"]` ＝ 宽抽取面）。
       单用 file 作键会把两者折叠成一条，实测后果＝**默认窄扫静默消失**。
    """
    return (e.get("file"),
            json.dumps(e.get("args"), ensure_ascii=False, sort_keys=True))


def load_current():
    p = os.path.join(ROOT, REL)
    with open(p, encoding="utf-8") as f:
        doc = json.load(f)
    return doc.get("checkers") or []


def load_head():
    """HEAD 里的 checkers.json；失败返回 (None, 原因)。"""
    try:
        r = subprocess.run(["git", "show", "HEAD:%s" % REL], cwd=ROOT,
                           capture_output=True)
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)
    if r.returncode != 0:
        msg = (r.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        return None, (msg[-1][:120] if msg else "git show rc=%d" % r.returncode)
    try:
        doc = json.loads(r.stdout.decode("utf-8"))
    except Exception as e:
        return None, "HEAD 版本 JSON 解析失败：%s" % e
    return (doc.get("checkers") or []), None


def is_subsequence(small, big):
    """small 是否为 big 的**子序列**（保序、可跳）。"""
    it = iter(big)
    return all(x in it for x in small)


def main():
    print("=" * 78)
    print("checkers.json 结构守门器（禁重排 · 禁文件名作键 · 基线不许丢条目）")
    print("=" * 78)

    try:
        cur = load_current()
    except Exception as e:
        print("❌ 读取/解析 %s 失败：%s: %s" % (REL, type(e).__name__, e))
        return 1

    print("当前登记：%d 条" % len(cur))

    # ── 射程自检（判据 35jm / 35ny）──
    if len(cur) < MIN_ENTRIES:
        print("❌ 射程塌陷：只读到 %d 条（下限 %d）⇒ 登记表可能被截断/结构变了，"
              "⛔ 本器结论不可信" % (len(cur), MIN_ENTRIES))
        return 2

    head, err = load_head()
    if head is None:
        print("🟡 不可判：取不到 HEAD 基线（%s）" % err)
        print("   ⇒ 没有基线就无法验结构；⛔ 不判绿（静默放行＝恒绿，判据 35jm）")
        return 2

    print("HEAD 基线：%d 条" % len(head))

    cur_keys = [entry_key(e) for e in cur]
    head_keys = [entry_key(e) for e in head]

    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))
        print("  %s %-50s %s" % ("✅" if ok else "❌", name, detail))

    # ── ① 无重复键 ──
    dup = {}
    for k in cur_keys:
        dup[k] = dup.get(k, 0) + 1
    dup = {k: v for k, v in dup.items() if v > 1}
    ck("① (file,args) 无重复", not dup,
       "" if not dup else "重复 %d 组：%s" % (len(dup), list(dup)[:2]))

    # ── ② 基线条目一个都没丢 ──
    cur_set = set(cur_keys)
    missing = [k for k in head_keys if k not in cur_set]
    ck("② 基线条目无丢失（HEAD ⊆ 当前）", not missing,
       "" if not missing else "丢了 %d 条：%s" % (len(missing), [k[0] for k in missing[:4]]))

    # ── ③ 基线相对顺序被保留 ──
    ok_order = is_subsequence(head_keys, cur_keys)
    ck("③ 基线顺序是当前的子序列（⛔ 禁整体重排）", ok_order,
       "" if ok_order else "老条目被重排了 ⇒ 会产生假 diff（实测 1145+/1043−）")

    # ── ④ 字段最小完备 ──
    #    🔴 2026-10-28 拆两级（避免本器一建成就红、进而被人当噪声忽略）：
    #      · **硬项**：`file` 必须非空、`kind` 必须在合法枚举内
    #        —— 缺这两样会让 `run_checks` 的筛选（`kind in gate/screen`）直接漏掉该器，
    #           即「登记了但永远不跑」，属于必须拦的结构缺陷。
    #      · **软项（提示不判红）**：`ok_rc` 缺失。
    #        `run_one` 里是 `entry.get("ok_rc", [0])` ⇒ **缺省即等价于 [0]**，功能无损。
    #        实测 HEAD 就已存在 1 条（`check_ui_nongoal.py`，2026-10-23 遗留），
    #        且它真跑 rc=0 PASS ⇒ 属「写法不规范」而非缺陷。
    #        ⛔ 不因此判红：本器的价值是守「结构被破坏」，不是顺手罚历史债
    #          （那会让本器恒红、然后被无视 —— 正是 35jm 说的恒绿/恒红同族病）。
    hard_bad, soft_bad = [], []
    for e in cur:
        if not e.get("file"):
            hard_bad.append("<无 file>")
        elif e.get("kind") not in KINDS:
            hard_bad.append("%s(kind=%r)" % (e.get("file"), e.get("kind")))
        elif "ok_rc" not in e:
            soft_bad.append(e.get("file"))
    ck("④ 每条含 file 且 kind 合法（硬项）", not hard_bad,
       "" if not hard_bad else "异常 %d 条：%s" % (len(hard_bad), hard_bad[:3]))
    if soft_bad:
        print("  ℹ️  提示（⛔ 不判红）：%d 条缺 `ok_rc`（`run_one` 缺省即 `[0]`，功能无损）"
              "：%s" % (len(soft_bad), soft_bad[:4]))

    # ── 汇总（附带新增条目清单，便于人看这次多了什么）──
    added = [k for k in cur_keys if k not in set(head_keys)]
    if added:
        print("\nℹ️  相对 HEAD 新增 %d 条（结构允许，仅列出便于复核）：" % len(added))
        for k in added:
            args = "" if k[1] == "null" else " args=%s" % k[1]
            print("   + %s%s" % (k[0], args))

    bad = [(n, d) for n, ok, d in checks if not ok]
    print("\n" + "=" * 78)
    print("汇总: PASS=%d FAIL=%d（核 %d 项）" % (len(checks) - len(bad), len(bad), len(checks)))
    if bad:
        print("❌ 不符合项：")
        for n, d in bad:
            print("   · %s %s" % (n, d))
        if any(n.startswith("①") for n, _ in bad):
            print("   ⚠️ 出现重复键最常见的成因：**用 `file` 单列当字典键**去配对/去重")
            print("      ⇒ 同名双口径条目（如 check_zero_denominator 的默认/--wide）被折叠。")
        if any(n.startswith("③") for n, _ in bad):
            print("   ⚠️ 顺序被打乱最常见的成因：`json.dump` 前写了 `sort_keys`/`sort(key=...)`")
            print("      ⇒ 本文件按**功能族分组**，⛔ 不是文件名序。")
        print("=" * 78)
        return 1
    print("✅ 结构完好：无重复键 · 基线无丢失 · 顺序未乱 · 字段完备")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
