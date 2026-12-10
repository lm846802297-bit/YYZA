#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""tools/archive_baks.py —— 全仓 `.bak*` 归档搬运器（判据 35vh·补 · 2026-10-27 从一次性脚本提升）

背景：《文件存放规范》§六 要求「旧批次备份归档、⛔ 不是删除」，但**没有常驻执行者** ⇒
  本轮实测全仓积了 **7782 个 `.bak*`（约 1.4 GB）**，只能靠人记得手工搬。
  本器把这条规范变成一条命令；`tools/check_archive_expiry.py` 负责「搬完之后会不会又堆成第二个 .trash」。

归档口径（两条，取并集）：
  ① **同宿主留最新 `--keep` 份（默认 3）** ⇒ 第 keep+1 份起，**不论龄**一律归档（规范 §六 正条）；
  ② **同宿主同 tag**：最新一份之外、且龄 > `--days`（默认 7）⇒ 归档（判据 35mk 的「同 tag 只留最近一次」）。

⛔ 永不触碰：
  · 名字含 `m<2位以上数字>` 的（并行会话在途备份的会话号后缀）；
  · 路径段以 `_archive` 开头的（否则会把归档区**再归档**一次＝套娃，本轮实测多报 65 个）；
  · `.git/`、`.trash/`、`node_modules/`、`__pycache__/`、`state/`、`.workbuddy/_tmp_cg/`、`.box-agent-scratch/`。

用法：
  python tools/archive_baks.py                    # 干跑（默认，只打印分组统计与前 20 条）
  python tools/archive_baks.py --apply            # 真搬（目标 tools/_archive_bak_<YYYYMMDD>/，按原相对路径落位）
  python tools/archive_baks.py --days 14 --keep 2 # 换口径
  python tools/archive_baks.py --selftest         # 三情形自证（第 keep+1 份／同 tag 过期／在途跳过）

退出码：0＝无需归档或已搬完 / 1＝干跑下「有待归档项」/ 2＝用法或目标目录错误。
"""
import argparse
import os
import re
import shutil
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DAYS = 7
DEFAULT_KEEP = 3
SKIP_DIRS = {".git", ".trash", "node_modules", "__pycache__", "state",
             ".box-agent-scratch", "_tmp_cg"}
INFLIGHT_RE = re.compile(r"m\d{2,}")


def _is_bak(name):
    return ".bak" in name


def _host_of(path):
    """`a/b/c.png.bak_20261020` ⇒ `a/b/c.png`（以第一个 `.bak` 为界）。"""
    i = path.find(".bak")
    return path[:i] if i > 0 else path


def _tag_of(path):
    """`.bak` 之后的 tag 段（`_35vh` ／ `_metrics` …）；无 tag 返回空串。"""
    i = path.find(".bak")
    if i < 0:
        return ""
    rest = os.path.basename(path)[i + 4:]
    return rest.strip("_") or ""


def _skip_dir(d):
    return (d in SKIP_DIRS) or d.startswith("_archive") or d.startswith(".")


def collect(root=None):
    root = root or ROOT
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _skip_dir(d)]
        for fn in filenames:
            if not _is_bak(fn):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root).replace("\\", "/")
            out.append(rel)
    return sorted(out)


def plan(files, root=None, days=DEFAULT_DAYS, keep=DEFAULT_KEEP, now=None):
    """返回 (archive_list, skipped_inflight, stats)。文件是仓库相对路径（正斜杠）。"""
    root = root or ROOT
    now = now or __import__("time").time()
    inflight, live = [], []
    for rel in files:
        if INFLIGHT_RE.search(os.path.basename(rel)):
            inflight.append(rel)
        else:
            live.append(rel)

    def mtime(rel):
        try:
            return os.path.getmtime(os.path.join(root, rel))
        except OSError:
            return 0.0

    by_host = {}
    for rel in live:
        by_host.setdefault(_host_of(rel), []).append(rel)

    archive, why = [], {}
    for host, group in by_host.items():
        group.sort(key=lambda r: (-mtime(r), r))
        for idx, rel in enumerate(group):
            if idx >= keep:
                archive.append(rel)
                why[rel] = "同宿主第 %d 份（keep=%d）" % (idx + 1, keep)
    # ② 同宿主同 tag：最新一份之外且龄 > days
    for host in by_host:
        by_tag = {}
        for rel in by_host[host]:
            by_tag.setdefault(_tag_of(rel), []).append(rel)
        for tag, group in by_tag.items():
            group.sort(key=lambda r: (-mtime(r), r))
            for idx, rel in enumerate(group):
                if idx == 0 or rel in why:
                    continue
                age = (now - mtime(rel)) / 86400.0
                if age > days:
                    archive.append(rel)
                    why[rel] = "同 tag「%s」旧批次（龄 %.1f 天 > %d）" % (tag, age, days)
    archive = sorted(set(archive))
    stats = {"hosts": len(by_host), "live": len(live), "inflight": len(inflight),
             "archive": len(archive),
             "bytes": sum(os.path.getsize(os.path.join(root, r)) for r in archive
                          if os.path.isfile(os.path.join(root, r)))}
    return archive, inflight, stats, why


def _fmt(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.1f %s" % (n, unit) if unit != "B" else "%d B" % n
        n /= 1024.0
    return "%.1f GB" % n


def main(argv):
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--apply", action="store_true", help="真搬（默认干跑）")
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS)
    ap.add_argument("--keep", type=int, default=DEFAULT_KEEP)
    ap.add_argument("--dest", default="", help="归档目标目录（默认 tools/_archive_bak_<YYYYMMDD>）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--count", action="store_true",
                    help="只打印「待归档个数」（供 run_checks 软提醒调用；⛔ 不搬任何文件）")
    args = ap.parse_args(argv)

    if args.selftest:
        return _selftest()
    if args.keep < 1 or args.days < 0:
        print("⛔ --keep 须 ≥1、--days 须 ≥0")
        return 2

    import time
    files = collect(ROOT)
    archive, inflight, stats, why = plan(files, ROOT, args.days, args.keep)
    if args.count:                      # 判据 35wg·补：只给数，⛔ 不动盘
        print(stats["archive"])
        return 0
    dest_name = args.dest or ("tools/_archive_bak_" + time.strftime("%Y%m%d"))
    dest = os.path.join(ROOT, dest_name)
    print("仓库：%s" % ROOT)
    print("宿主 %d ｜ 可动 .bak %d ｜ 并行在途跳过 %d ｜ 待归档 %d ｜ %s"
          % (stats["hosts"], stats["live"], stats["inflight"], stats["archive"], _fmt(stats["bytes"])))
    if not archive:
        print("✅ 无需归档")
        return 0
    for rel in archive[:20]:
        print("   · %-70s ← %s" % (rel, why.get(rel, "")))
    if len(archive) > 20:
        print("   …（余 %d 条）" % (len(archive) - 20))
    if not args.apply:
        print("--dry：未移动任何文件（加 --apply 执行；目标 %s）" % dest_name)
        return 1

    moved = failed = 0
    for rel in archive:
        src = os.path.join(ROOT, rel)
        dst = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            shutil.move(src, dst)
            moved += 1
        except OSError as e:
            failed += 1
            print("   ⚠️ 失败 %s（%s）" % (rel, e))
    print("%s 已移动 %d 个 → %s（失败 %d）" % ("✅" if not failed else "⚠️", moved, dest_name, failed))
    return 0 if not failed else 1


def _selftest():
    """三情形：第 keep+1 份必归档 ／ 同 tag 过期旧批次归档 ／ 并行在途不碰。"""
    tmp = tempfile.mkdtemp(prefix="st_archive_baks_")
    ok = True
    try:
        import time
        now = time.time()
        old = now - 30 * 86400

        def mk(rel, stamp):
            p = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copy2(__file__, p)   # 夹具＝本文件副本（⛔ 别在字面量里 open(...,"wb")）
            os.utime(p, (stamp, stamp))

        host = "tools/demo.py"
        for i in range(5):                      # 5 份，最新的是 i=0
            mk(host + ".bak_v%d" % i, now - i * 3600)
        mk(host + ".bak_oldtag", old)           # 同宿主第 6 份（更老）＋ 独立旧 tag
        mk("tools/other.py.bak_m12", now)       # 并行在途（m12）
        files = collect(tmp)
        archive, inflight, stats, why = plan(files, tmp, days=7, keep=3, now=now)
        a = set(archive)
        c1 = (host + ".bak_v3") in a and (host + ".bak_v4") in a
        c2 = (host + ".bak_v0") not in a and (host + ".bak_v1") not in a
        c3 = (host + ".bak_oldtag") in a
        c4 = "tools/other.py.bak_m12" in inflight and "tools/other.py.bak_m12" not in a
        for label, cond in (("①阳性：第 keep+1 份起归档", c1),
                            ("②阴性：最新 keep 份保留", c2 and c3),
                            ("③阳性：同 tag 过期旧批次归档", c3),
                            ("④阴性：并行在途（m12）不碰", c4)):
            print("   %s %s" % ("✅" if cond else "❌", label))
            ok = ok and cond
    finally:
        try:
            from safe_rmtree import cleanup_safe
            cleanup_safe(tmp)
        except Exception:
            cleanup_safe(tmp)
    print("SELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
