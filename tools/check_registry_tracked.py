#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/check_registry_tracked.py —— **筛查器（screen）**：登记表全登记件须 git-tracked

## 为什么要有它（实证 2026-10-15 · vfx_wiring 挂约 13 小时才被主人肉眼抓到）

`tools/checkers.json` 是验证体系的**登记表**；`selftest_checkers.py`（checkers-exist）只验
「登记件**在磁盘上**」，`check_gate_controls.py` 只验「登记件**能跑**」——两件读的都是
**文件系统**，⛔ 均不读 git ⇒ 一件登记件可以长期「登记了、磁盘在、能跑」，却从未入库
（跨机器/跨 agent 拿不到 ⇒ 状态漂移无人知）。本器补上第三根支柱：**登记 ≠ 入库须判红**。

## 射程（自证）

1. `tools/checkers.json` 顶层每个条目的 `file` 字段（默认带 `tools/` 前缀）⇒ 须 `git ls-files --error-unmatch` 跟踪
2. 每件已登记 `check_X.py` 的**惯例配对件** `ctrl_X.py`（磁盘存在才查）⇒ 同上
3. `tools/checkers.json` 自身（信任链的根）⇒ 同上
4. 🔴 **登记表的路径类字段必须在磁盘上真的存在**（2026-10-29 加 · 主人 m02087 第③条）：
   `mirror_review.ctrl`、`mirror_review.baselines[]` 以及 `file` 自身的**存在性**校验。
   为什么这条必须单列：`selftest_checkers.py` 的 checkers-exist **只查 `file`**（实测 217 条全在），
   `mirror_review` 里的 `ctrl`／`baselines` **无人验存在** ⇒ 一件「登记了但文件不在」可以长期躺着，
   而且它降级的形态极其隐蔽：**gate 的约束文件被搬走后，gate 从 rc=0 退化成 rc=2（＝review）**，
   看起来像「有候选待复核」而不是「硬盘上少了一个文件」。
   实证（2026-10-29 本轮）：`check_output_contract.py` 的 `tools/output_contract_allowlist.json`
   被搬进 `tools/_archive_products_20261028/` 且**工作区是删除态** ⇒ 未登记候选 2→4；
   `check_archive_refs.py` 的 `tools/archive_refs_exempt.json` 只剩归档副本 ⇒ 该 **gate** 静默退回
   rc=2 review，豁免表 14 条全丢。两件都已复原（见本条证据）。

## 退出码语义

- 0 ＝ 射程内全部 git-tracked 且登记路径都存在（干净）
- 1 ＝ 有候选（登记但未跟踪 ／ 登记指向不存在的文件）——筛查器，人工复核后入库或改登记
- 2 ＝ 扫描面异常（登记表不可读／JSON 结构不符／条目数低于下限）⇒ 防静默空转（同 MIN_FILES 纪律 35gq）

## 用法

    python tools/check_registry_tracked.py            # 按仓库根（git rev-parse --show-toplevel 或 cwd）
    python tools/check_registry_tracked.py --root R   # 显式指定仓库根（对照沙箱用）
    python tools/check_registry_tracked.py --selftest # 内置注入自证（临时 git 仓库，⛔ 不碰真实工程）

## 对照

`tools/ctrl_registry_tracked.py` —— 差分式阳性对照（临时 git 仓库三相）。
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

try:  # 🔴 35hk：print ⛔／✅ 前必须 reconfigure（GBK 编不出）
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

REG_REL = "tools/checkers.json"
MIN_ENTRIES = 50  # 扫描面下限（实测 109 条目；低于下限＝登记表结构变/读残 ⇒ 判扫描面异常）


def _tracked_snapshot(root):
    """一次性取 git tracked 全量集合（2026-10-17 · 判据 35ln/35mf 提速）。

    旧实现＝每条目一次 `git ls-files --error-unmatch`（实测 193 次子进程 7.4s，
    Windows CreateProcess 为主因）；新实现＝单次 `git ls-files` 取全量 tracked
    ⇒ 集合查询。语义等价：`--error-unmatch` rc!=0 ⇔ rel ∉ tracked 集合。
    🔴 ⛔ 不得加 `-o`（others）：首版曾用 `-co` ⇒ 临时仓库 selftest 例4 当场
    抓红——`-o` 把「磁盘在、未 add」件也列进集合 ⇒ 未 add 的配对件被误判
    tracked（旧语义 `--error-unmatch` 对未 add 件 rc!=0 ⇒ 判候选）⇒ 语义回归。
    （真实仓库当时未爆是因为 untracked 件恰好都被 `.gitignore tools/_*.py`
    挡住——探针 6 形态全覆盖不到 `-o` 坑 ⇒ selftest/对照才是真防线。）
    """
    r = subprocess.run(["git", "ls-files"],
                       cwd=root, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return None
    return set((r.stdout or "").split())


def resolve_root(arg_root):
    if arg_root:
        return os.path.abspath(arg_root)
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 and (r.stdout or "").strip():
            return os.path.abspath(r.stdout.strip())
    except OSError:
        pass
    return os.path.abspath(os.getcwd())


def load_registry(root):
    """读登记表 → (条目列表, None) 或 (None, 错误说明)。"""
    p = os.path.join(root, REG_REL)
    if not os.path.exists(p):
        return None, "登记表不存在：%s" % p
    try:
        d = json.load(io.open(p, encoding="utf-8"))
    except Exception as e:
        return None, "登记表不可读（JSON 解析失败）：%s" % e
    if isinstance(d, list):
        entries = d
    elif isinstance(d, dict):
        for v in ("checkers", "entries", "items"):
            if isinstance(d.get(v), list):
                entries = d[v]
                break
        else:
            return None, "登记表结构不符：顶层 dict 无 list 型 checkers/entries/items 键"
    else:
        return None, "登记表结构不符：顶层为 %s（须 list 或 dict）" % type(d).__name__
    return entries, None


def collect_targets(root, entries):
    """射程收集 → [(rel, 来源说明)]；不去重（同件多处登记就报同件多次，与登记表一致）。"""
    targets = [(REG_REL, "登记表自身")]
    for c in entries:
        if not isinstance(c, dict):
            continue
        f = c.get("file")
        if not f:
            continue
        rel = f.replace("\\", "/")
        if rel.startswith("tools/"):
            rel = rel[len("tools/"):]  # 容错：登记值带了 tools/ 前缀则归一
        rel = "tools/" + rel
        kind = c.get("kind", "?")
        targets.append((rel, "登记件(%s)" % kind))
        if os.path.basename(rel).startswith("check_"):
            # 🔴 2026-10-17 判据 35mf 批发现：os.path.join 在 Windows 产出反斜杠
            #   （旧实现传给 git 时被 git 归一所以恰好工作）；快照集合查询是字面
            #   比较正斜杠输出 ⇒ 须归一为 '/'（且打印形态与旧版一致的 git 风格）。
            ctrl = (os.path.dirname(rel) + "/"
                    + "ctrl_" + os.path.basename(rel)[len("check_"):])
            if os.path.exists(os.path.join(root, ctrl.replace("/", os.sep))):
                targets.append((ctrl, "惯例配对件"))
    return targets


def collect_declared_paths(entries):
    """登记表里**所有路径类字段** → [(root 相对路径, 来源说明)]（2026-10-29 加 · 主人 m02087 第③条）。

    为什么不能只查 `file`：checkers-exist 已经查了 `file` 的存在性，而
    `mirror_review.ctrl`／`mirror_review.baselines[]` 是「凭它才敢说这个 gate 无害」的证据链，
    **没有任何器验它们存在**（实测 `check_gen_drift.py` 的 `baselines` 指向
    `tools/gen_autoregen_stats.json`／`tools/generators.json`，一旦被搬走，结论就变成空口）。
    ⛔ 这里只做「存不存在」，不做语义判定（基线内容对不对是 `check_ctrl_mirror_census.py` 的事）。
    """
    out = []
    for c in entries:
        if not isinstance(c, dict):
            continue
        f = c.get("file")
        if f:
            rel = f.replace("\\", "/")
            if rel.startswith("tools/"):
                rel = rel[len("tools/"):]
            out.append(("tools/" + rel, "登记件(%s)" % c.get("kind", "?")))
        mr = c.get("mirror_review")
        if isinstance(mr, dict):
            ctrl = mr.get("ctrl")
            if ctrl:
                out.append(("tools/" + str(ctrl).replace("\\", "/").removeprefix("./"), "mirror_review.ctrl"))
            for b in mr.get("baselines") or []:
                out.append((str(b).replace("\\", "/"), "mirror_review.baselines"))
    return out


def check(root, min_entries=MIN_ENTRIES):
    # ⚠️ min_entries 仅 --selftest 的迷你登记表传 1 放宽；真实运行保持默认 50（护栏语义不变）。
    entries, err = load_registry(root)
    if err is not None:
        print("FAIL 扫描面异常：%s" % err)
        print("SUMMARY: ENTRIES=0 UNTRACKED=0 SCAN-SURFACE-ERROR=1")
        return 2
    if len(entries) < min_entries:
        print("FAIL 扫描面异常：登记表条目 %d 低于下限 %d（防 JSON 结构变化静默空转）"
              % (len(entries), min_entries))
        print("SUMMARY: ENTRIES=%d UNTRACKED=0 SCAN-SURFACE-ERROR=1" % len(entries))
        return 2

    targets = collect_targets(root, entries)
    tracked = _tracked_snapshot(root)
    if tracked is None:
        print("FAIL 扫描面异常：git ls-files 失败（非仓库？）")
        print("SUMMARY: ENTRIES=%d UNTRACKED=0 SCAN-SURFACE-ERROR=1" % len(entries))
        return 2
    cands = []
    for rel, why in targets:
        if rel not in tracked:
            cands.append((rel, why))
    missing = []
    seen_missing = set()
    for rel, why in collect_declared_paths(entries):
        if rel in seen_missing:
            continue
        if not os.path.exists(os.path.join(root, rel.replace("/", os.sep))):
            seen_missing.add(rel)
            missing.append((rel, why))
    print("登记表条目 %d ｜ 射程 %d 件（含登记表自身与惯例配对件）" % (len(entries), len(targets)))
    for rel, why in cands:
        print("FAIL 登记但 git 未跟踪（%s）：%s" % (why, rel))
    for rel, why in missing:
        print("FAIL 登记指向不存在的文件（%s）：%s" % (why, rel))
    if cands or missing:
        # 🔴 两个计数分开报：UNTRACKED＝「入库漏了」（人补 add 即可），
        #    MISSING＝「登记指向空气」（要改登记表或复原文件，语义完全不同）。
        print("SUMMARY: ENTRIES=%d UNTRACKED=%d MISSING=%d SCAN-SURFACE-ERROR=0"
              % (len(entries), len(cands), len(missing)))
        if cands:
            print("候选 %d 件须人工复核后入库" % len(cands))
        if missing:
            print("⛔ %d 件登记指向不存在的文件（screen：rc=1）——"
                  "若是 gate 的约束文件被搬走，该 gate 会静默退化成 review，⛔ 别当成「有候选待复核」" % len(missing))
        return 1
    print("OK 射程内全部 git-tracked，且登记路径全部存在")
    print("SUMMARY: ENTRIES=%d UNTRACKED=0 MISSING=0 SCAN-SURFACE-ERROR=0" % len(entries))
    return 0


def rmtree_safe(p, tries=5):
    """删临时 git 仓库目录（Windows 上 git 松对象**只读 0444** ⇒ 先清属性再删）。

    `shutil.rmtree` 直接删只读文件会抛 PermissionError [WinError 5]（2026-10-15 实测：
    临时 git 仓库 `.git/objects/**` 全为只读 ⇒ selftest/对照沙箱残留 ⇒ 判红）。
    仅用于本器自建临时目录（`--selftest`／对照），⛔ 不用于真实工程文件。
    """
    import stat
    import time
    if not os.path.exists(p):
        return True
    for _ in range(tries):
        cleanup_safe(p)
        if not os.path.exists(p):
            return True
        time.sleep(0.3)
    for dirpath, _dirs, fnames in os.walk(p, topdown=False):
        for fn in fnames:
            fp = os.path.join(dirpath, fn)
            try:
                os.chmod(fp, stat.S_IWRITE | stat.S_IREAD)
            except OSError:
                pass
            try:
                os.remove(fp)
            except OSError:
                pass
    cleanup_safe(p)
    return not os.path.exists(p)


# ── 内置自证（--selftest）：临时 git 仓库四例，⛔ 不碰真实工程 ──
def selftest():
    import tempfile
    import time
    ok = 0
    base = os.path.join(tempfile.gettempdir(), "st_check_registry_tracked_selftest")
    for _ in range(3):
        if not os.path.exists(base):
            break
        rmtree_safe(base)
        time.sleep(0.3)
    os.makedirs(os.path.join(base, "tools"))

    def w(rel, s):
        io.open(os.path.join(base, rel), "w", encoding="utf-8", newline="\n").write(s)

    reg = '{"checkers": [{"file": "check_a.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "a"}]}'
    reg2 = ('{"checkers": [{"file": "check_a.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "a"},'
            ' {"file": "check_b.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "b"}]}')
    reg3 = ('{"checkers": [{"file": "check_a.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "a"},'
            ' {"file": "check_b.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "b"},'
            ' {"file": "check_c.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "c"}]}')

    def git(*a):
        subprocess.run(["git"] + list(a), cwd=base, capture_output=True)

    w("tools/check_a.py", "# a\n")
    w("tools/ctrl_a.py", "# ctrl of a\n")
    w("tools/check_b.py", "# b\n")
    w("tools/check_c.py", "# c\n")
    git("init", "-q")
    git("config", "user.email", "ctrl@example.invalid")
    git("config", "user.name", "ctrl")

    def run():
        return check(base, min_entries=1)  # 迷你登记表 ⇒ 显式放宽下限（仅自证路径）

    # 例1（反向）：登记表已 commit 但登记件 check_a.py 未 add ⇒ 候选 1 ⇒ rc=1
    w(REG_REL, reg)
    git("add", REG_REL)
    git("commit", "-q", "-m", "reg only")
    rc = run()
    print(("✅" if rc == 1 else "⛔") + " 例1 反向自证：登记件未入库 ⇒ rc=%d（期望 1）" % rc)
    ok += (rc == 1)
    # 例2（正向）：补 add check_a.py+ctrl_a.py 并 commit ⇒ rc=0
    git("add", "tools/check_a.py", "tools/ctrl_a.py")
    git("commit", "-q", "-m", "checker in")
    rc = run()
    print(("✅" if rc == 0 else "⛔") + " 例2 正向自证：全入库 ⇒ rc=%d（期望 0）" % rc)
    ok += (rc == 0)
    # 例3（反向）：登记表追加 check_b.py（磁盘在、未 add）⇒ 候选 1 ⇒ rc=1
    w(REG_REL, reg2)
    rc = run()
    print(("✅" if rc == 1 else "⛔") + " 例3 反向自证：登记表新条目未入库 ⇒ rc=%d（期望 1）" % rc)
    ok += (rc == 1)
    # 例4（反向·配对件）：全部入库后，登记表追加 check_c.py 且其配对件 ctrl_c.py 磁盘在未 add ⇒ rc=1
    w("tools/ctrl_c.py", "# ctrl of c\n")
    git("add", REG_REL, "tools/check_b.py", "tools/check_c.py")
    git("commit", "-q", "-m", "b c in")
    w(REG_REL, reg3)
    rc = run()
    print(("✅" if rc == 1 else "⛔") + " 例4 配对件自证：check_c 入库而 ctrl_c 未入库 ⇒ rc=%d（期望 1）" % rc)
    ok += (rc == 1)
    # 例5（反向·登记指向空气）：全部入库后，给登记表塞一条 `mirror_review.baselines`
    #   指向**不存在的文件** ⇒ 必须 rc=1（MISSING 面；2026-10-29 加 · 主人 m02087 第③条）
    git("add", "tools/ctrl_c.py")
    git("commit", "-q", "-m", "ctrl_c in")
    reg4 = ('{"checkers": ['
            '{"file": "check_a.py", "kind": "gate", "ok_rc": [0], "review_rc": [1], "desc": "a",'
            ' "mirror_review": {"verdict": "harmless", "ctrl": "ctrl_a.py",'
            ' "baselines": ["tools/no_such_baseline.json"]}}]}')
    w(REG_REL, reg4)
    rc = run()
    print(("✅" if rc == 1 else "⛔") + " 例5 反向自证：登记指向不存在的 baselines ⇒ rc=%d（期望 1）" % rc)
    ok += (rc == 1)
    # 例6（扫描面）：登记表结构变坏 ⇒ rc=2
    w(REG_REL, "not json at all")
    rc = run()
    print(("✅" if rc == 2 else "⛔") + " 例6 扫描面自证：登记表不可读 ⇒ rc=%d（期望 2）" % rc)
    ok += (rc == 2)
    rmtree_safe(base)
    print("SELFTEST: %d/6 通过（临时 git 仓库已清理，未触碰真实工程）" % ok)
    return 0 if ok == 6 else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None, help="仓库根（默认 git rev-parse 或 cwd）")
    ap.add_argument("--selftest", action="store_true", help="内置注入自证（临时 git 仓库）")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    sys.exit(check(resolve_root(a.root)))
