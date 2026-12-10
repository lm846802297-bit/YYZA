#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""tools/check_archive_expiry.py —— 归档区过期提醒（screen · 判据 35tv／35vh）

背景：`美术/_旧版归档/` 是**可退役区**（.trash 的姊妹区），退役动作靠人记得跑
  `python tools/trash_retire.py --root "美术/_旧版归档" --apply`
——「靠人记得」＝迟早忘。本器把它变成每周都会自己冒出来的提醒。

口径（与 `trash_retire.py` 的 m01522→m01665 裁定一致）：
  **项内最新 mtime > N 天（默认 14）** ⇒ 该项可退役 ⇒ 本器 rc=1 并点名（REVIEW 语义，⛔ 不自动删）。

射程（判据 35vh 补 2026-10-27）：默认扫**两类根**——
  ① `美术/_旧版归档/`（按项＝子项，逐项算龄）；
  ② 全部 `tools/_archive_bak_*／_archive_products_*`（每个归档目录整体算一项）——
     否则 `.bak` 归档区会变成「只进不出」的第二个 `.trash`。

**体量分级**（判据 35wn 补 2026-10-28）：
  只判「超期」是**不完备**的——归档区可以一直「新鲜」却无限长大（实测 `tools/_archive_bak_*`
  累计 12,119 项、单个 `_archive_bak_20261020` 就 1.6 GB，一项都没超期）。故另判体量：
  **单目录 > 500 MB 或 > 3000 个文件 ⇒ 同样 rc=1 并点名**（REVIEW 语义，⛔ 不自动删）。
  与超期是**两个独立理由**，任一成立即提醒。

**重复批次清单**（`--dup-report`）：把 `.bak` 归档里「同一原文件、多个批次」列出来
  （`.bak_<tag>` 去掉 tag 后的同名组 ≥2 ⇒ 除最新一份外都是可回收的重复批次），
  只打印不删——`check_write_guard`／`archive_baks.py` 的再生批次常在多个日期目录里重复。

用法：
  python tools/check_archive_expiry.py                 # 扫默认两类根（超期＋体量）
  python tools/check_archive_expiry.py --days 30       # 换超期阈值
  python tools/check_archive_expiry.py --root <dir>    # 只扫这一个根（沙箱/对照用）
  python tools/check_archive_expiry.py --dup-report    # 只出「同原文件多批次」清单
  python tools/check_archive_expiry.py --no-volume     # 关掉体量分级
  python tools/check_archive_expiry.py --selftest      # 七情形自证

退出码：0＝无超期且体量正常（或归档根不存在）/ 1＝有超期或体量超阈值候选 / 2＝用法错误。
"""
import argparse
import os
import shutil
import sys
import tempfile
import time
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

# 🔴 判据 35hk／check_encoding_guard：编码护栏必须**在任何 print 之前**（模块级）
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = os.path.join(ROOT, "美术", "_旧版归档")
DEFAULT_DAYS = 14
SKIP_NAMES = ("README", "readme")
BAK_PREFIXES = ("_archive_bak_", "_archive_products_")
# 体量分级（判据 35wn）：只判超期不完备——归档区可以永远「新鲜」却无限长大
SIZE_WARN_MB = 500.0
ITEMS_WARN = 3000


def _item_stats(path):
    """返回 (max_mtime, total_bytes, n_files)；文件自身也算一项。"""
    if os.path.isfile(path):
        st = os.stat(path)
        return st.st_mtime, st.st_size, 1
    mx, total, n = 0.0, 0, 0
    for dirpath, _dirnames, filenames in os.walk(path):
        for fn in filenames:
            fp = os.path.join(dirpath, fn)
            try:
                st = os.stat(fp)
            except OSError:
                continue
            mx = max(mx, st.st_mtime)
            total += st.st_size
            n += 1
    return mx, total, n


def scan(root, days=DEFAULT_DAYS, now=None):
    """返回 [(item, age_days, size_bytes, n_files), ...]（只列超期项，按 age 降序）。"""
    now = time.time() if now is None else now
    if not os.path.isdir(root):
        return None
    out = []
    for name in sorted(os.listdir(root)):
        if name.upper().startswith(SKIP_NAMES[0].upper()):
            continue
        p = os.path.join(root, name)
        mx, total, n = _item_stats(p)
        if mx <= 0:
            continue
        age = (now - mx) / 86400.0
        if age > days:
            out.append((name, age, total, n))
    out.sort(key=lambda t: -t[1])
    return out


def bak_roots(base=None):
    """`tools/_archive_bak_*` ／ `tools/_archive_products_*`（每个目录整体算一项）。"""
    t = os.path.join(base or ROOT, "tools")
    if not os.path.isdir(t):
        return []
    return sorted(os.path.join(t, d) for d in os.listdir(t)
                  if d.startswith(BAK_PREFIXES) and os.path.isdir(os.path.join(t, d)))


def scan_as_one(path, days=DEFAULT_DAYS, now=None):
    """把整个目录当**一项**算龄（归档目录用；⛔ 别拆成子项，否则挪进去的目录会被逐个数）。"""
    now = time.time() if now is None else now
    if not os.path.isdir(path):
        return None
    mx, total, n = _item_stats(path)
    if mx <= 0:
        return None
    age = (now - mx) / 86400.0
    return [(os.path.basename(path), age, total, n)] if age > days else []


def _fmt(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.1f %s" % (n, unit) if unit != "B" else "%d B" % n
        n /= 1024.0
    return "%.1f GB" % n


def _rel(path):
    r = os.path.relpath(path, ROOT) if os.path.isabs(path) else path
    return r.replace("\\", "/")          # ⛔ 别把反斜杠塞进可复制的命令提示里（bash 会当转义）


def volume_warn(roots, size_mb=SIZE_WARN_MB, items_warn=ITEMS_WARN):
    """体量分级（判据 35wn）：返回 [(rel, bytes, n_files, reasons), ...]（只管体积/项数，⛔ 不看龄）。

    动机：`--days 14` 只回答「这堆东西老了吗」，归档区可以天天有新文件却累积成 1.6 GB
    （实测 `tools/_archive_bak_20261020`）。⇒ 体积/项数必须**独立**判，否则永远不触发。
    """
    out = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        _mx, total, n = _item_stats(root)
        reasons = []
        if size_mb and total > size_mb * 1024 * 1024:
            reasons.append("%.0f MB > %.0f MB" % (total / 1048576.0, size_mb))
        if items_warn and n > items_warn:
            reasons.append("%d 个文件 > %d" % (n, items_warn))
        if reasons:
            out.append((_rel(root), total, n, reasons))
    out.sort(key=lambda t: -t[1])
    return out


def _tag_split(name):
    """`foo.py.bak_35wc` ⇒ ('foo.py', '35wc')；不带 tag 的 `.bak` ⇒ ('foo.py', '')。"""
    i = name.rfind(".bak")
    if i < 0:
        return name, None
    return name[:i], name[i + 4:].lstrip("_.")


def dup_groups(roots):
    """重复批次（判据 35wn 附带）：返回 [(orig, [(tag, size), ...], wasted), ...]，wasted＝除最新一份外的字节。"""
    by_orig = {}
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, _dn, fns in os.walk(root):
            for fn in fns:
                orig, tag = _tag_split(fn)
                if tag is None:
                    continue                      # ⛔ 非 .bak 产物不进这份清单
                fp = os.path.join(dirpath, fn)
                try:
                    st = os.stat(fp)
                except OSError:
                    continue
                by_orig.setdefault((root, orig), []).append((tag, st.st_size, st.st_mtime))
    out = []
    for (root, orig), items in by_orig.items():
        if len(items) < 2:
            continue
        items.sort(key=lambda t: -t[2])           # 最新的一份留着，其余算可回收
        wasted = sum(t[1] for t in items[1:])
        out.append((orig, [(t[0], t[1]) for t in items], wasted, _rel(root)))
    out.sort(key=lambda t: -t[2])
    return out


def main(argv):
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--root", default=None,
                    help="只扫这一个根（默认：美术/_旧版归档 + 全部 tools/_archive_bak_*）")
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS)
    ap.add_argument("--size-warn-mb", type=float, default=SIZE_WARN_MB,
                    help="单目录超此体量 ⇒ 提醒（默认 %(default)s MB）")
    ap.add_argument("--items-warn", type=int, default=ITEMS_WARN,
                    help="单目录超此文件数 ⇒ 提醒（默认 %(default)s）")
    ap.add_argument("--no-volume", action="store_true",
                    help="关掉体量分级（只判超期，回到 2026-10-27 口径）")
    ap.add_argument("--dup-report", action="store_true",
                    help="只出「同一原文件 / 多个批次」清单（纯报告，rc 恒 0）")
    ap.add_argument("--top", type=int, default=15,
                    help="--dup-report 最多列多少组（默认 %(default)s，按可回收字节降序）")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return _selftest()

    if args.root:
        targets = [(args.root, False)]
        vol_roots = [args.root]
    else:
        targets = [(ARCHIVE, False)] + [(p, True) for p in bak_roots()]
        vol_roots = [ARCHIVE] + bak_roots()

    if args.dup_report:
        groups = dup_groups(vol_roots)
        if not groups:
            print("✅ 无重复批次：没有「同一原文件存在多份 .bak」的情形")
            return 0
        total_wasted = sum(g[2] for g in groups)
        print("🔍 %d 个原文件存在多批次 .bak（累计可回收 %s，⛔ 本器不删）"
              % (len(groups), _fmt(total_wasted)))
        for orig, items, wasted, rel in groups[:args.top]:
            show = items[:6]
            tags = " / ".join("%s(%s)" % (t or "无tag", _fmt(s)) for t, s in show)
            more = "" if len(items) <= len(show) else " … +%d 份" % (len(items) - len(show))
            print("   · %-40s %3d 份 ｜ 可回收 %8s ｜ %s%s"
                  % (orig, len(items), _fmt(wasted), tags, more))
            print("     └ 出处：%s" % rel)
        if len(groups) > args.top:
            print("   … 另有 %d 组未列出（--top 调整）" % (len(groups) - args.top))
        print("   ⇒ 人工确认后逐份删除（同 tag 只留最近一次，判据见 MEMORY 写入规范第 5 条）")
        return 0

    total_hits = 0
    for root, as_one in targets:
        items = scan_as_one(root, args.days) if as_one else scan(root, args.days)
        rel = _rel(root)
        if items is None:
            print("ℹ️ 归档根不存在，跳过：%s" % rel)
            continue
        if not items:
            print("✅ 无超期项（阈值 %d 天）：%s" % (args.days, rel))
            continue
        total_hits += len(items)
        print("🔍 %d 项超过 %d 天未变动（可退役，⛔ 本器不自动删）：%s"
              % (len(items), args.days, rel))
        for name, age, size, n in items:
            print("   · %-42s 龄 %5.1f 天 ｜ %s ｜ %d 个文件" % (name, age, _fmt(size), n))
        if not as_one:
            print("   ⇒ 退役：python tools/trash_retire.py --root \"%s\" --apply" % rel)
        else:
            print("   ⇒ 归档目录整体退役：确认无回搬需求后人工删除（或 trash_retire.py --root \"%s\"）" % rel)

    # 体量分级（判据 35wn）：⛔ 别把它并进超期循环——归档区可以「新鲜」却无限长大
    vol_hits = []
    if not args.no_volume:
        vol_hits = volume_warn(vol_roots, args.size_warn_mb, args.items_warn)
        for rel, total, n, reasons in vol_hits:
            print("⚠️ 体量超阈值（%s）：%s ｜ %s ｜ %d 个文件"
                  % ("；".join(reasons), rel, _fmt(total), n))
        if vol_hits:
            print("   ⇒ 不是「超期」而是体积/项数问题：先看上哪些是同原文件多批次 "
                  "`python tools/check_archive_expiry.py --dup-report`")
            # 判据 35wq（2026-10-28）：只报「超阈值」等于让人无从下手——给动作：算「删哪部分安全」
            # ⚠️ 超阈值的常有多个根：一次把全部根都给出去（v1 只给 vol_hits[0]，另外两个根白点名）
            roots_arg = " ".join('--root "%s"' % rel for rel, _t, _n, _r in vol_hits)
            print("   ⇒ 算「删哪部分安全」：`python tools/archive_dedupe.py %s`"
                  "（默认干跑只报数；`--apply` 才删，且只删与当前仓库**同路径同 md5** 的子集；"
                  "differs／only-here 一律保留）" % roots_arg)
            # 判据 35wq·补6（2026-10-29）：改名换位是「同源」的第二类——快照里那份改了名/换了目录，
            # 按路径比永远比不上 ⇒ 必须给第二种算法的动作出口，否则人只能手写 30 行脚本。
            print("   ⇒ 改名/换位过的（同尺寸＋前 1KB md5 同）：`python tools/archive_similar.py %s`"
                  "（默认干跑；`--apply` 只搬「A 档＝正本已被 git 跟踪」的，⛔ 不删；"
                  "C 档＝正本未跟踪，出清单）" % roots_arg)
    return 1 if (total_hits or vol_hits) else 0


def _selftest():
    """五情形：新鲜项不计 / 超期项点名 / README 豁免 / 根不存在 / 归档目录整体算一项。"""
    tmp = tempfile.mkdtemp(prefix="st_archive_expiry_")
    ok = True
    try:
        now = time.time()
        for d, age_days in (("fresh_batch", 0), ("stale_batch", 40)):
            p = os.path.join(tmp, d)
            os.makedirs(p, exist_ok=True)
            f = os.path.join(p, "x.png")
            # 夹具＝本文件副本：⛔ 别写在字面量写盘代码里（check_write_guard 会把自检夹具
            # 判成「写完不看结果的写盘脚本」——判据 35ub·补，本轮实测被它染红一次）
            shutil.copy2(__file__, f)
            stamp = now - age_days * 86400 if age_days else now
            os.utime(f, (stamp, stamp))
            os.utime(p, (stamp, stamp))
        # README 即使很老也不参与
        rd = os.path.join(tmp, "README.md")
        shutil.copy2(__file__, rd)
        old = now - 100 * 86400
        os.utime(rd, (old, old))

        items = scan(tmp, DEFAULT_DAYS, now=now)
        names = [t[0] for t in items]
        c1 = "stale_batch" in names
        c2 = "fresh_batch" not in names
        c3 = not any(n.upper().startswith("README") for n in names)
        c4 = scan(os.path.join(tmp, "不存在的根"), DEFAULT_DAYS) is None

        # ⑤ 归档目录整体算一项：造一个 tools/_archive_bak_20990101（龄 40 天）
        base = os.path.join(tmp, "fake_repo")
        bt = os.path.join(base, "tools", "_archive_bak_20990101", "docs")
        os.makedirs(bt, exist_ok=True)
        fx = os.path.join(bt, "x.bak")
        shutil.copy2(__file__, fx)
        os.utime(fx, (old, old))
        roots = bak_roots(base)
        one = scan_as_one(roots[0], DEFAULT_DAYS, now=now) if roots else None
        c5 = bool(roots) and bool(one) and one[0][0] == "_archive_bak_20990101"

        # ⑥ 体量分级（判据 35wn）：项数超阈值必报；⛔ 与「龄」无关（这批是新鲜的）
        vol_hi = volume_warn([bt], size_mb=0.000001, items_warn=0.5)
        vol_lo = volume_warn([bt], size_mb=10 ** 9, items_warn=10 ** 9)
        c6 = (bool(vol_hi) and any("个文件" in r for r in vol_hi[0][3])
              and any("MB" in r for r in vol_hi[0][3]) and not vol_lo)

        # ⑦ 重复批次：同原文件两批次（a.bak_t1/a.bak_t2）⇒ 1 组且可回收 > 0；单批次不报
        dd = os.path.join(tmp, "dupdir")
        os.makedirs(dd, exist_ok=True)
        for nm in ("same.bak_t1", "same.bak_t2", "only.bak_t1"):
            shutil.copy2(__file__, os.path.join(dd, nm))
        gs = dup_groups([dd])
        c7 = len(gs) == 1 and gs[0][0] == "same" and gs[0][2] > 0

        for label, cond in (("①阳性：超期批次被点名", c1), ("②阴性：新鲜批次不计", c2),
                            ("③阴性：README 永久豁免", c3), ("④阴性：根不存在返回 None", c4),
                            ("⑤阳性：tools/_archive_bak_* 整体算一项", c5),
                            ("⑥阳性/阴性：体量项数超阈值必报、阈值大时不报", c6),
                            ("⑦阳性：同原文件多批次被合并成一组", c7)):
            print("   %s %s" % ("✅" if cond else "❌", label))
            ok = ok and cond
    finally:
        cleanup_safe(tmp)
    print("SELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))  # 编码护栏已在模块级（见文件头，判据 35hk）
