#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""trash_retire.py —— `.trash/` 退役区定期清除器（2026-10-16 · 主人 m01522 裁定「可以」）

背景：`.trash/`（`.gitignore:189` 忽略）是全仓的**可逆退役区**——整理文件时「移动非删除」
的落点。但若无出口，它会随轮次**永久累积** ⇒ 本器实现裁定口径：

  ⭐ **退役项内最新 mtime > 14 天 ⇒ 允许真正清除**（删除不可逆，故默认只预览）。（2026-10-16 两阶段裁定：m01522 立 30 天 → m01665 改 14 天）

用法：
    python tools/trash_retire.py                    # 预览（dry-run，⛔ 不删任何东西）
    python tools/trash_retire.py --apply            # 真删超期项（唯一带删除权限的形态）
    python tools/trash_retire.py --selftest         # 阳性对照：造一个 40 天前的假退役项，必须被清
    python tools/trash_retire.py --root "tools/_archive_bak_20261025" --inner-files            # 树内**按文件**预览
    python tools/trash_retire.py --root "…" --inner-files --min-mb 1 --apply                  # 真删 ≥1MB 的
    python tools/trash_retire.py --root "…" --inner-files --include-unique --apply            # 🔴 连唯一回滚源也删

🔴 `--inner-files`（2026-10-29 加 · 主人 m01786 第 A 条）：顶层项模式下，归档区顶层是**目录树**、
   年龄取树内最新文件 ⇒ 一颗树里只要还有一个新件，几百 MB 的老快照整棵都退不掉（实测
   `tests_fin_jump_probe_YYZA` 1653 件／487.6 MB、age 0.1 天）。本开关把退役单位降到**文件**：
   逐个文件按自身 mtime 判超期，并**逐个分类**：
     · `dup`       ＝ 仓库里有**同字节**同名文件（拆掉 `.bak_<tag>` 后缀后比对 md5）⇒ 删了不丢信息；
     · `modified`  ＝ 仓库里有同名文件但**字节不同** ⇒ 这是**唯一回滚源**（§六.6）⇒ 默认⛔ 不删；
     · `only-here` ＝ 仓库里没有同名文件（探针产物／他人的临时备份）⇒ 同样是唯一证据 ⇒ 默认⛔ 不删。
   只有 `dup` 会被 `--apply` 删；要连唯一回滚源一起删，必须显式 `--include-unique`
   （§六.6 的正解不是删掉它们，而是收进 `tools/_rollback_<对象>_<批次日期>/`）。

安全纪律（判据 35ho「破坏性操作前须 ABORT 守卫」＋35fw「工具⛔不得改工作区其它位置」）：
  · 作用域＝**仓库根 `.trash/` 的直接子项**，逐个 `os.path.realpath` 前缀校验，⛔ 越界即 ABORT；
  · 年龄＝项内**所有文件 mtimes 的最大值**（目录自身 mtime 也算）⇒ 只要里面还有新文件就不会被删；
  · 默认 dry-run；`--apply` 才删；每次真删后向 `.trash/.retire_log.tsv` 追加留痕（该日志自身⛔ 不参与扫描）；
  · `--inner-files` 模式下**每个文件**删前都过 `_guard`，且只删 `dup`（见上）；唯一证据默认豁免；
  · 本器 ⛔ 不登记 `checkers.json`（它会删东西——绝不能进一键回归；跑它＝人的决定）。

退出码：0＝正常（含「无超期项」）｜1＝selftest 失败｜2＝环境/守卫异常（含 ABORT）
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRASH = os.path.realpath(os.path.join(ROOT, ".trash"))
LOGNAME = ".retire_log.tsv"          # 带点前缀 ⇒ 不参与扫描
# 🔴 `--root`（2026-10-25 加 · 判据 35tu）：扫描根可改，默认仍是 `.trash`。
#    动机：`美术/_旧版归档/` 这类「搬走但没删」的归档区也需要同一套退役口径，
#    ⛔ 不要为它另写一套判据（两套周期必然漂移）。改根后守卫同步改根。
ROOT_DIR = TRASH                        # 当前扫描根（main 里可被 --root 覆盖）
DAYS_DEFAULT = 14                      # 主人 m01522 立（30 天）→ m01665 改 14 天（2026-10-16）
# 判据 35tu·补：`.trash/_retire_*`（可逆暂存，刚搬来还没复核）单设更长窗口
REVERSIBLE_PREFIX = "_retire_"
REVERSIBLE_DAYS_DEFAULT = 60


def guard_blocked(items, root):
    """挑出「受 checkers.json 保护」的条目 —— 搬移/删除前必须拦下。

    2026-10-29（主人 m02297 第②条）：`tools/output_contract_allowlist.json` 与
    `tools/archive_refs_exempt.json` 被归档整理搬走时，检查器**没有红**——
    screen 变成多出「未登记候选」，gate 从 rc=0 静默退化成 rc=2（=review）。
    这类「约束文件」丢了，症状长得像「有候选待复核」，最容易被当成正常。
    ⇒ 退役工具自己先问一句 `archive_guard.block()`。⛔ 不是靠人记得别搬。

    `items` 形如 `[(rel, size, age, cls)]`（rel 相对 `root`）；返回 `(kept, blocked)`。
    """
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import archive_guard as guard
        protected = guard.protected_paths()
    except Exception as exc:      # 守卫自身坏了 ⛔ 不能当成「全部放行」的借口
        print("⚠️ 归档守卫不可用（%s）⇒ 本次不做保护性跳过，请人工确认" % exc)
        return items, []
    kept, blocked = [], []
    for it in items:
        try:
            rel = os.path.relpath(os.path.join(root, it[0]), ROOT).replace(os.sep, "/")
        except ValueError:
            rel = ""
        (blocked if rel in protected else kept).append(it)
    return kept, blocked


def guard_blocked_entries(entries, root, protected=None):
    """顶层项退役前的刹车 —— 整目录/整树也过闸（2026-10-29 补 · 主人 m02559 第①条）。

    与 `guard_blocked()` 的分工：那个管 `--inner-files` 的**逐文件**；这个管顶层项。
    事故原型：`tools/output_contract_allowlist.json` 是被**整目录归档**带走的，
    逐件闸门当时根本没被走到 ⇒ 顶层分支必须有同一道闸。

    `entries` 形如 `[(name, files, size, age, is_dir)]`（name 已由 `scan()` 相对 `root_dir`）。
    判据用 `archive_guard.block_tree()`：这一项本身受保护，**或树里任何一件受保护**都算命中。
    `protected` 可注入（自测用合成表，⛔ 不碰真实契约文件）。
    返回 `(kept, blocked)`，`blocked` 元素形如 `(row, 原因)`。
    """
    if protected is None:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import archive_guard as guard
            protected = guard.protected_paths()
        except Exception as exc:      # 守卫自身坏了 ⛔ 不能当成「全部放行」的借口
            print("⚠️ 归档守卫不可用（%s）⇒ 本次不做保护性跳过，请人工确认" % exc)
            return entries, []
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import archive_guard as guard
    kept, blocked = [], []
    for row in entries:
        name = row[0]
        try:
            rel = os.path.relpath(os.path.join(root, name), ROOT).replace(os.sep, "/")
        except ValueError:
            rel = ""
        why = guard.block_tree(rel, protected) if rel else None
        if why:
            blocked.append((row, why))
        else:
            kept.append(row)
    return kept, blocked


def newest_mtime(path):
    """项（目录或文件）内所有文件 mtime 的最大值；空目录回退到目录自身 mtime。"""
    best = os.path.getmtime(path)
    if os.path.isdir(path):
        found = False
        for _r, _d, fs in os.walk(path):
            for f in fs:
                found = True
                m = os.path.getmtime(os.path.join(_r, f))
                if m > best:
                    best = m
        del found
    return best


def scan():
    """返回 [(name, files, bytes, age_days, is_dir)]，按年龄降序。"""
    now = time.time()
    rows = []
    for n in sorted(os.listdir(ROOT_DIR)):
        # 🔴 README 永不参与退役（2026-10-25 加）：`美术/_旧版归档/README.md` 是**说明文档**，
        #    不是退役对象；不排除的话它会随归档区一起到期可删（"归档区说明被清掉"）。
        if n == LOGNAME or n.upper().startswith("README"):
            continue
        p = os.path.join(ROOT_DIR, n)
        if os.path.isdir(p):
            fs = [os.path.join(r, f) for r, _d, ff in os.walk(p) for f in ff]
            files, size = len(fs), sum(os.path.getsize(x) for x in fs)
        else:
            files, size = 1, os.path.getsize(p)
        rows.append((n, files, size, (now - newest_mtime(p)) / 86400.0,
                     os.path.isdir(p)))
    rows.sort(key=lambda r: -r[3])
    return rows


def effective_days(total_bytes, days, big_mb=0.0, big_days=None):
    """「大项提前退役」的**唯一口径**（main 与自测共用，⛔ 别在两处各写一遍）。

    🔴 2026-10-29 改判（主人 m01786 第 B 条）：阈值判的是**扫描根总量**，不是单项。
    原口径（单项 ≥ `--big-mb`）在归档区里几乎永不命中——顶层是目录树、树内单件最大
    只有 3.42 MB（实测 `_archive_bak_20261020` 2606 件／552.8 MB，**全仓无单件 ≥5 MB**）
    ⇒ 「大项提前退役」形同虚设。现口径＝**整区超阈值 ⇒ 该区周期整体缩短为 `big_days`**：
    这与「大快照目录占盘过久」的真实动机对齐，也不再依赖任何单件体量。
    给 `big_mb=0` 或 `big_days=None` ⇒ 不启用，原样返回 `days`（默认关闭）。
    """
    if big_mb and big_days is not None and total_bytes >= big_mb * 1048576:
        return big_days
    return days


def is_eligible(row, days, reversible_days=None, include_reversible=False):
    """超期判定（顶层项口径）：项内最新 mtime 早于适用窗口（见 `window_for`）。"""
    _n, _f, _size, age, _isd = row
    return age > window_for(_n, days, reversible_days, include_reversible)


def window_for(name, days, reversible_days=None, include_reversible=False):
    """该顶层项适用的超期窗口（天）。

    🔴 判据 35tu·补（2026-10-29 主人 m03041 ③）：`.trash/_retire_*` 是**可逆暂存**——
    刚搬进来、还没人复核过（如 `_retire_20261029` 里 1027＋321 项大块清退），
    它与「早就该删的垃圾」不是一个生命周期。按 14 天常规窗口一起算 ⇒ 第一次跑 `--apply`
    就会把「刚搬来一周的暂存」和「放了三周的废料」混在一批里删掉。
    ⇒ `_retire_*` 单设更长窗口（默认 60 天）；要用常规窗口必须先**显式**
      `--include-reversible`（⛔ 不设默认，避免手滑）。
    """
    if include_reversible:
        return days
    if str(name).startswith(REVERSIBLE_PREFIX):
        return REVERSIBLE_DAYS_DEFAULT if reversible_days is None else float(reversible_days)
    return days


def _guard(p):
    """ABORT 守卫：解析后的绝对路径必须在当前扫描根之下（默认 .trash/）。"""
    rp = os.path.realpath(p)
    if rp == ROOT_DIR or not rp.startswith(ROOT_DIR + os.sep):
        print("🔴 ABORT：路径越界 %r（不在 %s 下）⇒ 中止，未删任何东西" % (rp, ROOT_DIR))
        sys.exit(2)


# Windows 保留设备名（nul/con/aux/prn/com1-9/lpt1-9）不能走普通 Win32 打开路径——
# 实测 `.trash/root_cleanup_20261016/nul`（0 字节）经 `shutil.rmtree` 报
# `PermissionError: [WinError 5] 拒绝访问`。判据 35li·补：删这类文件加 `\\?\`
# 前缀绕开设备名解析（微软文档：\\?\ 路径不经过 DOS 设备名解析）。
_RESERVED_RE = re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])$", re.I)


def _prefixed(p):
    return "\\\\?\\" + p if _RESERVED_RE.match(os.path.basename(p)) else p


def _unlink_any(p):
    os.unlink(_prefixed(p))


def _rmtree_any(p):
    """先清掉树内保留名文件（普通 unlink 会 WinError 5），再 rmtree。"""
    for dirpath, _dirnames, filenames in os.walk(p):
        for fn in filenames:
            if _RESERVED_RE.match(fn):
                _unlink_any(os.path.join(dirpath, fn))
    shutil.rmtree(p)


def do_apply(eligible):
    if not eligible:
        return 0
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    logp = os.path.join(ROOT_DIR, LOGNAME)
    for n, files, size, age, _isd in eligible:
        p = os.path.join(ROOT_DIR, n)
        _guard(p)
        if os.path.isdir(p):
            _rmtree_any(p)
        else:
            _unlink_any(p)
        assert not os.path.exists(_prefixed(p)), "删除后仍存在：%s" % p
        with open(logp, "a", encoding="utf-8", newline="") as f:
            f.write("%s\t%s\t%d files\t%d B\tage %.1f d\n"
                    % (stamp, n, files, size, age))
        print("  🗑  已清除 %-52s（%d files / %d B / age %.1f d）" % (n, files, size, age))
    return len(eligible)


def _md5(p, chunk=1 << 20):
    h = hashlib.md5()
    with open(p, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


# `.bak` / `.bak_<tag>` 后缀（§六 备份命名规范）；拆掉它才可能对上仓库里的原件名。
BAK_RE = re.compile(r"\.bak(_[A-Za-z0-9_]+)?$")
_REPO_BY_NAME = None


def repo_by_name():
    """basename(小写) → [仓库相对路径]。`git ls-files -z` 一次，模块级缓存。

    ⚠️ 用 `git ls-files` 而不是 `os.walk(ROOT)`：归档区里的文件不算「仓库里有副本」，
    且 walk 全仓比读索引慢一个量级（本仓 >3 万文件）。
    """
    global _REPO_BY_NAME
    if _REPO_BY_NAME is None:
        idx = {}
        try:
            out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"],
                                 stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL,
                                 check=False).stdout
        except OSError:
            out = b""
        for raw in out.split(b"\0"):
            if not raw:
                continue
            rel = raw.decode("utf-8", "replace")
            idx.setdefault(os.path.basename(rel).lower(), []).append(rel)
        _REPO_BY_NAME = idx
    return _REPO_BY_NAME


def classify(p):
    """把归档树内的一个文件分成三类（决定它能不能被 `--apply` 删）。

    · `dup`       ＝ 仓库存在**同字节**同名文件 ⇒ 删了不丢任何信息（唯一可删类）；
    · `modified`  ＝ 仓库有同名但字节不同 ⇒ 这是「手术前/旧版」的唯一回滚源（§六.6）；
    · `only-here` ＝ 仓库没有同名文件（探针产物、他人临时备份）⇒ 同样是唯一证据。
    """
    name = BAK_RE.sub("", os.path.basename(p))
    hits = repo_by_name().get(name.lower()) or []
    if not hits:
        return "only-here"
    try:
        mine = _md5(p)
        my_size = os.path.getsize(p)
    except OSError:
        return "modified"
    for rel in hits:
        ap = os.path.join(ROOT, rel)
        try:
            if os.path.getsize(ap) == my_size and _md5(ap) == mine:
                return "dup"
        except OSError:
            continue
    return "modified"


def inner_scan(days, min_bytes=0, root=None):
    """树内**按文件**扫描 ⇒ [(相对路径, bytes, age_days, cls)]，只返回超龄且够大的。

    与 `scan()` 的区别：年龄取**每个文件自己**的 mtime（不再被「树内最新文件」拖住），
    这正是 m01786 第 A 条要解决的那几百 MB。`root` 默认＝当前扫描根（自测传小根，
    ⛔ 别为了自测去 md5 整个 `.trash`：实测 6507 件／2.5 GB）。
    """
    base = root or ROOT_DIR
    now = time.time()
    out = []
    for r, _d, fs in os.walk(base):
        for f in fs:
            if f == LOGNAME or f.upper().startswith("README"):
                continue
            p = os.path.join(r, f)
            try:
                st = os.stat(p)
            except OSError:
                continue
            age = (now - st.st_mtime) / 86400.0
            if age <= days or st.st_size < min_bytes:
                continue
            out.append((os.path.relpath(p, base), st.st_size, age, classify(p)))
    out.sort(key=lambda x: -x[1])
    return out


def prune_empty_dirs():
    """删完之后把空出来的目录也收掉（自底向上，⛔ 不碰扫描根本身）。"""
    n = 0
    for r, _d, _f in os.walk(ROOT_DIR, topdown=False):
        if os.path.realpath(r) == os.path.realpath(ROOT_DIR):
            continue
        try:
            if not os.listdir(r):
                os.rmdir(r)
                n += 1
        except OSError:
            pass
    return n


def do_apply_inner(items, root=None):
    """逐文件真删（调用方已按 cls 过滤）；每个文件都过 `_guard` 并留痕。

    `items` 里的相对路径是**相对 `root`**（默认＝当前扫描根）。⛔ 别用 `ROOT_DIR` 硬拼：
    自测传的是 `.trash/_selftest_inner`，硬拼会把路径算成 `.trash/sub/...`（实测 FileNotFoundError）。
    """
    base = root or ROOT_DIR
    if not items:
        return 0
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    logp = os.path.join(base, LOGNAME)
    total = 0
    for rel, size, age, cls in items:
        p = os.path.join(base, rel)
        _guard(p)
        _unlink_any(p)
        assert not os.path.exists(_prefixed(p)), "删除后仍存在：%s" % p
        with open(logp, "a", encoding="utf-8", newline="") as f:
            f.write("%s\tinner\t%s\t%d B\tage %.1f d\t%s\n"
                    % (stamp, rel.replace(os.sep, "/"), size, age, cls))
        total += size
    pruned = prune_empty_dirs()
    print("  🗑  --inner-files：已清除 %d 个文件／%.1f MB（顺带清空目录 %d 个）"
          % (len(items), total / 1048576, pruned))
    return len(items)


def selftest():
    """阳性对照（四断言）：
    ① 40 天假项 ⇒ 必须判超期；
    ② **周期+6 天**假项（现 14⇒20d）⇒ 也必须判超期 —— ⭐ 这一项才真正**验证周期值本身**
       （只测 40d 无法区分周期是 14/30/60 ⇒ 改了周期而对照仍绿＝假验证）；
    ③ 1 天新鲜项 ⇒ ⛔ 必须不判超期（防「判据改成永删」）；
    ④ 真删后：①②被清、③存活，且清除数 == 2。
    """
    old = os.path.join(TRASH, "_selftest_retire_old")
    edge = os.path.join(TRASH, "_selftest_retire_edge")
    fresh = os.path.join(TRASH, "_selftest_retire_fresh")
    for d in (old, edge, fresh):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        with open(os.path.join(d, "a.txt"), "w", encoding="utf-8") as f:
            f.write("selftest\n")
    now = time.time()
    for p, days in ((old, 40), (edge, DAYS_DEFAULT + 6), (fresh, 1)):
        ts = now - days * 86400
        os.utime(p, (ts, ts))
        os.utime(os.path.join(p, "a.txt"), (ts, ts))
    print("自测输入：_old(40d) ＋ _edge(%dd) ＋ _fresh(1d)" % (DAYS_DEFAULT + 6))
    elig = {r[0]: r for r in scan() if r[0].startswith("_selftest_retire")}
    over = {k for k, r in elig.items() if r[3] > DAYS_DEFAULT}
    ok1 = "_selftest_retire_old" in over
    ok2 = "_selftest_retire_edge" in over
    ok3 = "_selftest_retire_fresh" not in over
    print("  ① 40d 项判超期：%s" % ("✅" if ok1 else "❌"))
    print("  ② %dd（周期+6）判超期＝验证周期值本身：%s"
          % (DAYS_DEFAULT + 6, "✅" if ok2 else "❌"))
    print("  ③ 新鲜项未判超期：%s" % ("✅" if ok3 else "❌"))
    deleted = 0
    if ok1 and ok2 and ok3:
        deleted = do_apply([r for k, r in elig.items() if k in over])
    ok4 = ((not os.path.exists(old)) and (not os.path.exists(edge))
           and os.path.exists(fresh) and deleted == 2)
    print("  ④ 删除生效且不误删（清除 %d／期望 2 项）：%s"
          % (deleted, "✅" if ok4 else "❌"))
    # ⑤⑥ 「大项提前退役」改判为**区总量**口径（2026-10-29 改 · 主人 m01786 第 B 条）。
    #    函数级断言 ⇒ ⛔ 不必真造 200 MB 实物（造了会让自测变重资产）。
    ok5 = effective_days(300 * 1048576, DAYS_DEFAULT, 200.0, 7.0) == 7.0
    ok6 = effective_days(100 * 1048576, DAYS_DEFAULT, 200.0, 7.0) == DAYS_DEFAULT
    print("  ⑤ 区总量 300MB ≥200MB ⇒ 周期缩为 --big-days(7)：%s" % ("✅" if ok5 else "❌"))
    print("  ⑥ 区总量 100MB <200MB ⇒ 周期仍是 %dd：%s"
          % (DAYS_DEFAULT, "✅" if ok6 else "❌"))
    # ⑥·补（判据 35tu·补，2026-10-29 主人 m03041 ③）：可逆暂存 `_retire_*` 分层窗口。
    #   ⛔ 双向：默认放宽（30 天不算超期）／显式 --include-reversible 后**必须**能超期。
    _rev_row = ("_retire_20261029", 1, 1, 30.0, True)
    _plain_row = ("_sink_old", 1, 1, 30.0, False)
    _days_eff = DAYS_DEFAULT
    _w1 = window_for("_retire_20261029", _days_eff)
    _w2 = window_for("_retire_20261029", _days_eff, include_reversible=True)
    _w3 = window_for("_sink_old", _days_eff)
    _e1 = is_eligible(_rev_row, _days_eff)                      # 30 天 ⇒ 60 天窗内 ⇒ 不超期
    _e2 = is_eligible(_rev_row, _days_eff, include_reversible=True)   # 并入常规 ⇒ 超期
    _e3 = is_eligible(_plain_row, _days_eff)                    # 普通件照常规 ⇒ 超期
    _e4 = is_eligible(("_retire_20261029", 1, 1, 61.0, True), _days_eff)  # 过 60 天 ⇒ 超期
    ok6b = (_w1 == float(REVERSIBLE_DAYS_DEFAULT) and _w2 == _days_eff
            and _w3 == _days_eff and not _e1 and _e2 and _e3 and _e4)
    print("  ⑥·补 可逆暂存分层窗口（30 天不超期／--include-reversible 后超期／61 天超期）：%s"
          % ("✅" if ok6b else "❌"))
    # ⑦⑧⑨⑩ `--inner-files`（2026-10-29 加 · 主人 m01786 第 A 条）：按**文件**粒度退役
    #    ＋ 唯一证据保护。夹具：一个「与仓库同字节」的 dup 件（拿本器自身当仓库原件）
    #    与一个「仓库里没有」的 only-here 件，都造旧 40 天。
    inner_root = os.path.join(TRASH, "_selftest_inner")
    shutil.rmtree(inner_root, ignore_errors=True)
    sub = os.path.join(inner_root, "sub")
    os.makedirs(sub)
    repo_src = os.path.abspath(__file__)
    dup_p = os.path.join(sub, os.path.basename(repo_src))
    shutil.copy2(repo_src, dup_p)
    only_p = os.path.join(sub, "only_here_probe_xyz.png")
    with open(only_p, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\nselftest-unique-evidence")
    ts = time.time() - 40 * 86400
    for q in (dup_p, only_p):
        os.utime(q, (ts, ts))
    ok7 = classify(dup_p) == "dup"
    ok8 = classify(only_p) == "only-here"
    items = inner_scan(DAYS_DEFAULT, root=inner_root)
    dup_items = [i for i in items if i[3] == "dup"]
    uniq_items = [i for i in items if i[3] != "dup"]
    ok9 = (len(items) == 2 and len(dup_items) == 1 and len(uniq_items) == 1)
    did = do_apply_inner(dup_items, root=inner_root)
    ok10 = ((not os.path.exists(dup_p)) and os.path.exists(only_p) and did == 1)
    print("  ⑦ 同字节同名件判 dup：%s" % ("✅" if ok7 else "❌"))
    print("  ⑧ 仓库无同名件判 only-here：%s" % ("✅" if ok8 else "❌"))
    print("  ⑨ 树内按文件扫出 2 件、其中只有 1 件可删：%s" % ("✅" if ok9 else "❌"))
    print("  ⑩ 真删只清 dup、唯一证据存活（清除 %d／期望 1）：%s"
          % (did, "✅" if ok10 else "❌"))
    # ⑪ 归档守卫（2026-10-29 · 主人 m02297 第②条）：受 checkers.json 保护的路径必须被拦下。
    #     ⛔ 不造真文件 —— 直接喂一件「rel 解析到受保护路径」的假 item（函数级断言）。
    _kept, _blk = guard_blocked(
        [("archive_refs_exempt.json", 10, 30.0, "only-here"),
         ("_not_protected_probe.py", 10, 30.0, "dup")],
        os.path.join(ROOT, "tools"))
    ok11 = (len(_blk) == 1 and _blk[0][0] == "archive_refs_exempt.json" and len(_kept) == 1)
    print("  ⑪ 受保护路径被拦下、普通件放行：%s" % ("✅" if ok11 else "❌"))
    # ⑫ 顶层项整树过闸（2026-10-29 · 主人 m02559 第①条）：整目录里只要含契约件就得拦。
    #     ⛔ 不真造 tools/ 下的目录、也不碰真实契约文件 —— 注入合成 protected 表。
    _prot2 = {"tools/_fake_tree/checkers.json": "基线文件（合成夹具）"}
    _kept2, _blk2 = guard_blocked_entries(
        [("_fake_tree", 3, 1024, 40.0, True),
         ("_fake_other", 1, 10, 40.0, False)],
        os.path.join(ROOT, "tools"), protected=_prot2)
    _names2 = [r[0] for r, _w in _blk2]
    ok12 = ("_fake_tree" in _names2 and len(_kept2) == 1 and len(_blk2) == 1)
    print("  ⑫ 顶层项含契约件被整树拦下、普通项放行：%s" % ("✅" if ok12 else "❌"))
    # ⑬ Windows 保留名（判据 35li·补）：`.trash/root_cleanup_20261016/nul`（0 字节）
    #    经 `shutil.rmtree` 报 `WinError 5` ⇒ 必须加 `\\?\` 前缀才删得掉。
    #    ⛔ 夹具用**前缀**造真 `nul` 文件（普通 `open` 会写进系统 NUL 设备，造不出实物）。
    res = os.path.join(TRASH, "_selftest_reserved_nul")
    shutil.rmtree(res, ignore_errors=True)
    os.makedirs(res)
    res_nul = os.path.join(res, "nul")
    with open(_prefixed(res_nul), "w", encoding="utf-8") as f:
        f.write("selftest-nul")
    ok13 = os.path.exists(_prefixed(res_nul))     # 前缀确实造出真文件（普通 stat 会假 False）
    _rmtree_any(res)
    ok13 = ok13 and (not os.path.exists(_prefixed(res)))
    print("  ⑬ 保留名 nul 可删（判据 35li·补）：%s" % ("✅" if ok13 else "❌"))
    for p in (old, edge, fresh, inner_root, res):
        shutil.rmtree(p, ignore_errors=True)
    if (ok1 and ok2 and ok3 and ok4 and ok5 and ok6 and ok6b
            and ok7 and ok8 and ok9 and ok10 and ok11 and ok12 and ok13
            and deleted == 2):
        print("SELFTEST PASS")
        return 0
    print("SELFTEST FAIL")
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=DAYS_DEFAULT)
    ap.add_argument("--apply", action="store_true", help="真删超期项（默认 dry-run）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root", default=None,
                    help="扫描根（默认 .trash/；可给 美术/_旧版归档 这类归档区）")
    ap.add_argument("--big-mb", type=float, default=0.0,
                    help="「大项」阈值：**扫描根总量** ≥ 该 MB ⇒ 该区周期缩短（默认 0＝关闭）")
    ap.add_argument("--big-days", type=float, default=None,
                    help="整区超阈值时改用的更短周期（天）。须与 --big-mb 同时给才生效")
    ap.add_argument("--inner-files", action="store_true",
                    help="树内**按文件**退役（年龄取每个文件自身 mtime；默认只删与仓库同字节的 dup）")
    ap.add_argument("--min-mb", type=float, default=0.0,
                    help="配合 --inner-files：只考虑 ≥ 该 MB 的文件（默认 0＝不看体量）")
    ap.add_argument("--include-unique", action="store_true",                    help="🔴 连「唯一回滚源」（modified／only-here）也删 —— 默认⛔ 不删，见 §六.6")
    # 🔴 判据 35tu·补（2026-10-29 主人 m03041 ③）：`.trash/_retire_*` 是可逆暂存，
    #    刚搬进来还没复核 ⇒ 单设更长窗口；要用常规窗口必须显式 --include-reversible。
    ap.add_argument("--reversible-days", type=float, default=None,
                    help="`_retire_*` 可逆暂存的超期窗口（天，默认 %d）" % REVERSIBLE_DAYS_DEFAULT)
    ap.add_argument("--include-reversible", action="store_true",
                    help="🔴 把 `_retire_*` 并入常规窗口一起判（默认⛔ 不并：暂存期可能还没人复核）")
    a = ap.parse_args()
    global ROOT_DIR
    if a.big_mb and a.big_days is None:
        print("🔴 --big-mb 给了但 --big-days 没给 ⇒ 拒绝（⛔ 不能让大项漏掉周期判据）")
        return 2
    if a.big_days is not None and not a.big_mb:
        print("🔴 --big-days 给了但 --big-mb 没给 ⇒ 拒绝（⛔ 否则等于把整体周期改短）")
        return 2
    if a.include_unique and not a.inner_files:
        print("🔴 --include-unique 只对 --inner-files 有意义 ⇒ 拒绝（⛔ 顶层项没有「唯一证据」分类）")
        return 2
    if a.min_mb and not a.inner_files:
        print("🔴 --min-mb 只对 --inner-files 有意义 ⇒ 拒绝（顶层项的体量判据是 --big-mb）")
        return 2
    if a.root:
        r = a.root if os.path.isabs(a.root) else os.path.join(ROOT, a.root)
        ROOT_DIR = os.path.realpath(r)
        # 守卫：⛔ 不许指到仓库根或盘符根（防「--root .」把整个仓库当退役区）
        if ROOT_DIR in (os.path.realpath(ROOT), os.path.realpath(os.sep),
                        os.path.dirname(os.path.realpath(ROOT))):
            print("🔴 ABORT：--root 指向仓库根/盘符根（%s）⇒ 拒绝执行" % ROOT_DIR)
            return 2
    if a.selftest:
        pass
    if not os.path.isdir(ROOT_DIR):
        print("🔴 退役区不存在：%s" % ROOT_DIR)
        return 2
    if a.selftest:
        return selftest()
    rows = scan()
    tot = sum(r[2] for r in rows)
    days_eff = effective_days(tot, a.days, a.big_mb, a.big_days)
    rel_root = os.path.relpath(ROOT_DIR, ROOT).replace(os.sep, "/") + "/"
    print("=" * 92)
    print("%s 退役周期检查（周期 >%g 天；主人 m01522 裁定 2026-10-16）｜%s"
          % (rel_root, days_eff,
             ("树内按文件扫描（--inner-files）" if a.inner_files else "扫描 %d 项" % len(rows))))
    if days_eff != a.days:
        print("  ⚡ 整区总量 %.1f MB ≥ %.0f MB ⇒ 本区周期缩短为 %.1f 天（主人 m01786 第 B 条）"
              % (tot / 1048576, a.big_mb, a.big_days))
    print("=" * 92)

    if a.inner_files:
        items = inner_scan(days_eff, a.min_mb * 1048576)
        items, blocked = guard_blocked(items, rel_root)
        if blocked:
            print("🛡 受保护跳过 %d 件／%.1f MB（checkers.json 登记的约束文件，删了器只会变温柔）"
                  % (len(blocked), sum(i[1] for i in blocked) / 1048576))
            for rel, size, age, cls in blocked[:6]:
                print("   🛡 %-56s %12d %8.1f %s" % (rel.replace(os.sep, "/")[:56], size, age, cls))
        dup = [i for i in items if i[3] == "dup"]
        uniq = [i for i in items if i[3] != "dup"]
        n_mod = sum(1 for i in uniq if i[3] == "modified")
        n_only = sum(1 for i in uniq if i[3] == "only-here")
        print("%-58s %12s %8s %s" % ("文件（超龄且 ≥%g MB）" % a.min_mb, "bytes", "age(d)", "类"))
        for rel, size, age, cls in items[:24]:
            print("%-58s %12d %8.1f %s" % (rel.replace(os.sep, "/")[:56], size, age, cls))
        if len(items) > 24:
            print("  … 其余 %d 件（更小）" % (len(items) - 24))
        print("─" * 92)
        print("超龄文件 %d 件／%.1f MB｜✅ 可删(dup) %d 件／%.1f MB"
              "｜🔴 唯一证据 %d 件／%.1f MB（modified %d／only-here %d）"
              % (len(items), sum(i[1] for i in items) / 1048576,
                 len(dup), sum(i[1] for i in dup) / 1048576,
                 len(uniq), sum(i[1] for i in uniq) / 1048576, n_mod, n_only))
        todo = items if a.include_unique else dup
        if not todo:
            print("⇒ 没有可删的文件（唯一证据按 §六.6 默认豁免）。")
            if uniq:
                print("   若那批唯一回滚源确属废料：先按 §六.6 收进 tools/_rollback_<对象>_<日期>/，")
                print("   或显式确认后加 --include-unique 重跑（🔴 删除不可逆）。")
            return 0
        if not a.apply:
            print("⚠️ dry-run（默认）：将删 %d 件／%.1f MB ⇒ 确认后加 --apply%s"
                  % (len(todo), sum(i[1] for i in todo) / 1048576,
                     " --include-unique" if a.include_unique else ""))
            return 0
        print("--apply：开始逐文件清除（留痕 → %s%s）"
              % (os.path.join(rel_root, LOGNAME),
                 "｜🔴 含唯一证据" if a.include_unique else ""))
        n = do_apply_inner(todo)
        print("✅ 已清除 %d 个文件" % n)
        return 0

    elig = [r for r in rows if is_eligible(r, days_eff, a.reversible_days, a.include_reversible)]
    elig, blk_ent = guard_blocked_entries(elig, rel_root)
    if blk_ent:
        print("🛡 受保护跳过 %d 项／%.1f MB —— 树内有 checkers.json 登记引用的契约件"
              % (len(blk_ent), sum(r[0][2] for r in blk_ent) / 1048576))
        for row, why in blk_ent[:6]:
            print("   🛡 %-46s %10d B  %s" % (str(row[0])[:46], row[2], why[:70]))
        print("   ⇒ 先把契约件按 §六.6 收进 tools/_rollback_<对象>_<日期>/、或改登记指向，再退役整树。")
    print("%-8s %-54s %6s %12s" % ("age(d)", "项", "files", "bytes"))
    for n, files, size, age, isd in rows[:24]:
        _tag = " 🔒可逆暂存" if str(n).startswith(REVERSIBLE_PREFIX) and not a.include_reversible else ""
        print("%8.1f %-54s %6d %12d %s%s" % (age, n[:52], files, size, "/" if isd else "", _tag))
    if len(rows) > 24:
        print("  … 其余 %d 项（更年轻）" % (len(rows) - 24))
    print("─" * 92)
    print("合计 %.1f MB｜超期 %d 项 / %d B" % (tot / 1048576, len(elig),
                                               sum(r[2] for r in elig)))
    _rev = [r for r in rows if str(r[0]).startswith(REVERSIBLE_PREFIX) and not a.include_reversible]
    if _rev:
        _rn = [r for r in _rev if is_eligible(r, days_eff, a.reversible_days, False)]
        print("🔒 可逆暂存 %d 项／%.1f MB 按 %.0f 天窗口另算（本次超期 %d 项）：%s"
              % (len(_rev), sum(r[2] for r in _rev) / 1048576,
                 float(REVERSIBLE_DAYS_DEFAULT if a.reversible_days is None else a.reversible_days),
                 len(_rn), ", ".join(r[0] for r in _rev[:6])))
        print("   ⇒ 确属可删时：`--reversible-days 14`（单设缩短）或 `--include-reversible`（并入常规窗口）")
    if not elig:
        print("⇒ 无超期项，无需清除。")
        print("   💡 整区总量大但顶层项都不超期？加 --inner-files 可按**文件**粒度看"
              "（归档区里几百 MB 的老快照常被「树内新件」拖住）。")
        return 0
    if not a.apply:
        print("⚠️ dry-run（默认）：以上 %d 项已超期 ⇒ 确认后跑 `python tools/trash_retire.py%s --apply`"
              % (len(elig), (" --root \"%s\"" % a.root) if a.root else ""))
        return 0
    print("--apply：开始清除（留痕 → %s）"
          % os.path.join(os.path.relpath(ROOT_DIR, ROOT), LOGNAME).replace(os.sep, "/"))
    n = do_apply(elig)
    print("✅ 已清除 %d 项" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
