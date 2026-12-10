# -*- coding: utf-8 -*-
"""按规范 §六.2（2026-10-18 主人 m00835 批准口径）：**同一原文件只留最近 3 份备份**，其余归档。

🔴 口径变更（m00835 A 案）：旧口径「只留最近一次」→ 新口径「同原文件留最新 N 份（N=3）」。
   「原文件」＝去掉尾部 `.bak`／`.bak_<tag>` 得到的**宿主路径**（⛔ 不按目录成组——
   实测按目录会误伤同目录不同宿主的备份）。

安全面（规范 §三 并行会话安全判据 ＋ §六.3/§六.4）：
  · 只 **移动非删除**，落点 = tools/_archive_bak_20261018/（git check-ignore 实证 rc=0）
  · ⛔ 已在归档位／待退役区／工具链缓存的路径一律 SKIP（再搬＝纯 churn）
  · 同名目标 ⇒ 追加 `__rN` 序号（⛔ 不覆盖归档区已有件）
  · 逐个 os.replace ＋ 落盘后断言目标存在、源已消失
  · 写 manifest TSV 逐条留痕
  · ⛔ 不进 checkers.json（会移动文件，同 trash_retire.py 性质）

用法：
    python tools/archive_baks_keep3.py            # dry-run（默认）
    python tools/archive_baks_keep3.py --apply    # 真移动
"""
import argparse
import datetime
import io
import os
import re
import sys

from wb_io import read_norm, write_checked

KEEP = 3
ARCHIVE = "tools/_archive_bak_20261018"
MANIFEST = "_manifest_p3b_keep3.tsv"

SKIP_PREFIX = (
    "tools/_archive_bak", "tools/_verify", "tools/_bak_", "tools/probe_evidence",
    "tools/probes_archive", "tools/_tmp_cg", ".trash", ".git",
)
SKIP_SUBSTR = (
    "node_modules", "pnpm/store", ".venv", "site-packages",
    "/_archive_bak", "_archive/backups", "/_archive/",
)


def split_host(path):
    """`<host>.bak` / `<host>.bak_<tag>` → (host, tag)。tag 可为空串。"""
    i = path.find(".bak")
    if i < 0:
        return None, None
    return path[:i], path[i + 4:]


def collect(root="."):
    rows = []
    for dp, dn, fn in os.walk(root):
        dpref = dp.replace("\\", "/")
        dn[:] = [d for d in dn
                 if not d.startswith(".git") and not d.startswith("__pycache__")
                 and not any((dpref + "/" + d).startswith(s) for s in SKIP_PREFIX)]
        for f in fn:
            rel = dpref + "/" + f
            # 🔴 2026-10-19 修复：⛔ 不能用 `.lstrip("./")` —— 它会把 `.workbuddy/` 剥成
            #    `workbuddy/`，导致 os.stat(rel) 必然 FileNotFoundError，.workbuddy 下
            #    184 份 .bak* 从未进入扫描（静默漏检）。只去掉一个前导 `./`。
            if rel.startswith("./"):
                rel = rel[2:]
            if any(rel.startswith(s) for s in SKIP_PREFIX):
                continue
            if any(s in rel for s in SKIP_SUBSTR):
                continue
            host, tag = split_host(rel)
            if host is None:
                continue
            try:
                st = os.stat(rel)
            except OSError:
                continue
            rows.append({"path": rel, "size": st.st_size, "mtime": st.st_mtime,
                         "host": host, "tag": tag})
    return rows


def is_intransit(tag):
    """⛔ 并行会话在途备份：tag 带 `m<会话号>` 或 `YYYYMMDD_HHMMSS` 时间戳 ⇒ 不动。"""
    return re.search(r"_m\d{4,}|\d{8}_\d{6}", tag) is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--min-age", type=float, default=24.0,
                    help="候选备份自身年龄下限（小时，默认 24）——宿主仍在被高频写时，"
                         "把当天的中间态搬走会削弱回滚面")
    ap.add_argument("--keep-intransit", action="store_true",
                    help="把疑似在途备份也纳入候选（默认剔除）")
    ap.add_argument("--exclude-host", action="append", default=[], metavar="SUBSTR",
                    help="宿主路径含该子串的一律不入选（可重复；用于排除并行会话正在写的宿主）")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    rows = collect(".")
    groups = {}
    for r in rows:
        groups.setdefault(r["host"], []).append(r)

    if a.exclude_host:
        n0 = sum(len(v) for v in groups.values())
        groups = {h: g for h, g in groups.items()
                   if not any(s in h for s in a.exclude_host)}
        print("⏭️ --exclude-host 排除宿主：%s ⇒ 扫描 %d → %d 份"
              % ("、".join(a.exclude_host), n0, sum(len(v) for v in groups.values())))

    keep, move = [], []
    for host, g in groups.items():
        g.sort(key=lambda r: (-r["mtime"], r["path"]))
        keep.extend(g[:KEEP])
        move.extend(g[KEEP:])

    skipped = []
    if not a.keep_intransit:
        kept2 = []
        for r in move:
            (skipped if is_intransit(r["tag"]) else kept2).append(r)
        move, skipped = kept2, skipped

    import time
    now = time.time()
    fresh = [r for r in move if (now - r["mtime"]) < a.min_age * 3600.0]
    if fresh:
        print("⏭️ 跳过 %d 份年龄 <%.0fh 的候选（宿主仍在被高频写，保留回滚面）："
              % (len(fresh), a.min_age))
        for r in sorted(fresh, key=lambda x: -x["mtime"]):
            print("   %-74s %.1f h" % (r["path"], (now - r["mtime"]) / 3600.0))
        move = [r for r in move if r not in fresh]
        skipped.extend(fresh)

    mb = sum(r["size"] for r in move) / 1048576.0
    print("扫描 %d 份 .bak*｜宿主组 %d｜KEEP=%d" % (len(rows), len(groups), KEEP))
    print("留 %d 份｜候选移动 %d 份（%.2f MB）｜跳过 %d 份" % (len(keep), len(move), mb, len(skipped)))
    print("模式：%s" % ("APPLY（真移动）" if a.apply else "DRY-RUN（只出清单）"))
    print("落点：%s/" % ARCHIVE)

    if a.apply:
        os.makedirs(ARCHIVE, exist_ok=True)
        moved = 0
        for r in sorted(move, key=lambda x: x["path"]):
            base = os.path.basename(r["path"])
            tgt = os.path.join(ARCHIVE, base)
            n = 2
            while os.path.exists(tgt):
                tgt = os.path.join(ARCHIVE, "%s__r%d" % (base, n))
                n += 1
            os.replace(r["path"], tgt)
            if not os.path.exists(tgt):
                raise SystemExit("🔴 落盘校验失败：%s" % tgt)
            if os.path.exists(r["path"]):
                raise SystemExit("🔴 源未消失：%s" % r["path"])
            r["moved_to"] = tgt
            moved += 1
        print("已移动 %d 份" % moved)
        man = os.path.join(ARCHIVE, MANIFEST)
        # 🔴 2026-10-18 修：**追加留痕**（⛔ 不再 "w" 重写）＋ 写盘走 wb_io（判据 35nh／35ms）。
        #    事故实证：第二次 apply 只搬 1 份，却把前几批共 172 份的源路径留痕**覆盖成 1 行**
        #    ⇒ 归档位不进 git（.gitignore `tools/_archive_bak_*/` 实证 rc=0）⇒ 留痕永久丢失。
        #    修法：read → 拼接（原有 ＋ 本次新增，按 src 去重）→ write_checked 强校验行数增量。
        if os.path.exists(man):
            _pre_text, _eol, _ = read_norm(man)
            _ls = _pre_text.split("\n")
            _has_hdr = bool(_ls) and _ls[0].startswith("src\t")
            _hdr = _ls[0] if _has_hdr else "src\tsize\tmoved_to\tmtime_iso"
            _pre_rows = [r for r in (_ls[1:] if _has_hdr else _ls) if r.strip()]
        else:
            _eol, _hdr, _pre_rows = "\n", "src\tsize\tmoved_to\tmtime_iso", []
        _known = set(r.split("\t")[0] for r in _pre_rows)
        _add = []
        for r in sorted(move, key=lambda x: x["path"]):
            if r["path"] in _known:      # 同 src 重复登记无意义
                continue
            _add.append("%s\t%d\t%s\t%s" % (
                r["path"], r["size"], r.get("moved_to", ""),
                datetime.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d %H:%M")))
        if not _pre_rows and not _add:
            print("manifest：无可登记条目（未创建 %s）" % MANIFEST)
        else:
            _new_text = "\n".join([_hdr] + _pre_rows + _add) + "\n"
            _res = write_checked(man, _new_text, _eol,
                                 expect_delta=len(_add), backup_tag="manifest")
            print("manifest：%s（累计 %d 行＝表头 1 ＋原有 %d ＋本次新增 %d，"
                  "write_checked 实测 Δ=%+d）"
                  % (man, _res["lines"], len(_pre_rows), len(_add), _res["delta"]))

    print("\n最大 8 份候选：")
    for r in sorted(move, key=lambda x: -x["size"])[:8]:
        print("   %-74s %6.2f MB" % (r["path"], r["size"] / 1048576.0))
    grp = {}
    for r in move:
        d = os.path.dirname(r["path"])
        grp[d] = grp.get(d, 0) + 1
    print("\n候选最集中的目录 top10：")
    for d, n in sorted(grp.items(), key=lambda x: -x[1])[:10]:
        print("   %-58s %d 份" % (d, n))


if __name__ == "__main__":
    main()
