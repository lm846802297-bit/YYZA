# -*- coding: utf-8 -*-
"""归档快照「改名换位」对账器 —— 判据 35wq·补6。

`archive_dedupe.py` 只认**同路径**（含 `spr__`／`bg__`／`cg__` 扁平名与 `.bak_<tag>` 后缀）
的重复；本器解决另一类同源：**文件被改名／编号被重编**（例 `spr_yugao_21_cl` → `spr_yugao_01_cl`），
路径对不上但字节一模一样。做法是**按内容找亲**，不看路径：

  ① 建仓库索引：`size → [repo 相对路径]`（跳过 `.git`／`.trash`／归档区／回滚源，否则自己匹配自己）
  ② 快照件只在**同尺寸**候选里比 `--head-bytes`（默认 1024）文件头 md5（粗筛，成本极低）
  ③ 头部命中的再跑**全文件 md5** 复核 ⇒ 全等＝`identical`；头同尾不同＝`near`（⛔ 不算重复）
  ④ 对 `identical` 再问一句**正本是否被 git 跟踪**：
     `A`＝已跟踪（正本在库里 ⇒ 快照件零信息损失，可退役）
     `C`＝未跟踪（正本自己也是 `.bak_*` 备份 ⇒ ⛔ 别当零损失，先出清单）

用法：
    python tools/archive_similar.py                      # 干跑，扫默认归档根
    python tools/archive_similar.py --root tools/_archive_bak_20261025
    python tools/archive_similar.py --root ... --json     # 机器可读
    python tools/archive_similar.py --root ... --apply    # 才动：只搬 A 档（可逆搬移，⛔ 不删）

退出码：0＝无事可做或已 apply ｜ 1＝干跑有可清退候选（提示级）｜ 2＝用法错或无根 ｜
        3＝`--repo` 不像仓库根（缺 `YYZA/`）。
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE) if os.path.isdir(os.path.join(os.path.dirname(HERE), "YYZA")) else HERE
DEFAULT_REPO = os.path.join(ROOT, "YYZA")

HEAD_BYTES = 1024
MIN_SIZE = 4096                     # 太小的文件按内容对账没有意义（配置/占位图易误配）
SKIP_DIR_MARKERS = (".git", ".trash", "_archive_", "_rollback_", "_retire_", "_stale")
SKIP_REL_MARKERS = (".trash", "_archive_", "_rollback_", "_retire_")


# --------------------------------------------------------------------------- 基础工具
def head_md5(path, n=HEAD_BYTES):
    h = hashlib.md5()
    with io.open(path, "rb") as f:
        h.update(f.read(n))
    return h.hexdigest()


def full_md5(path):
    h = hashlib.md5()
    with io.open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not any(m in d for m in SKIP_DIR_MARKERS)]
        for name in filenames:
            full = os.path.join(dirpath, name)
            if os.path.isfile(full):
                yield os.path.relpath(full, root).replace("\\", "/")


def default_roots():
    import glob
    pats = ("tools/_archive_bak_*", "tools/_archive_products_*")
    out = []
    for pat in pats:
        out.extend(sorted(p for p in glob.glob(os.path.join(ROOT, pat)) if os.path.isdir(p)))
    return out


# --------------------------------------------------------------------------- 仓库索引
def index_repo(repo=DEFAULT_REPO, min_size=MIN_SIZE, on_progress=None):
    """返回 {size: [(rel, head_md5)]}；跳过归档/中转区，避免自己匹配自己。"""
    index = {}
    n = 0
    for rel in iter_files(repo):
        if any(m in rel for m in SKIP_REL_MARKERS):
            continue
        full = os.path.join(repo, rel)
        try:
            size = os.path.getsize(full)
        except OSError:
            continue
        if size < min_size:
            continue
        index.setdefault(size, []).append((rel, head_md5(full)))
        n += 1
        if on_progress and n % 500 == 0:
            on_progress(n)
    return index


def tracked_set(repo, rels, chunk=128):
    """分批问 git「这些仓库相对路径被跟踪了吗」。

    2026-11-23 修：原实现把全部路径塞进一次 `git ls-files -- <rels>`；
    3.1 GB 归档区有 5,794 个同名/同尺寸候选时触发 Windows
    `WinError 206`（命令行过长）。改为每批 128 条，语义不变。
    """
    rels = [r for r in rels if r]
    if not rels:
        return set()
    tracked = set()
    for start in range(0, len(rels), chunk):
        batch = rels[start:start + chunk]
        out = subprocess.run(["git", "-C", repo, "ls-files", "-z", "--"] + batch,
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        tracked.update(x for x in (out.stdout or "").split("\0") if x)
    return tracked


# --------------------------------------------------------------------------- 对账
def classify_pair(snap_path, repo_path, size, head_bytes=HEAD_BYTES):
    """单件判定：identical / near / 不一致时的 None（供纯函数级对照注入使用）。"""
    if os.path.getsize(snap_path) != size or os.path.getsize(repo_path) != size:
        return None
    if head_md5(snap_path, head_bytes) != head_md5(repo_path, head_bytes):
        return None
    return "identical" if full_md5(snap_path) == full_md5(repo_path) else "near"


def classify_similar(root, index, tracked=None, min_size=MIN_SIZE, head_bytes=HEAD_BYTES):
    """对一个快照根做「改名换位」对账。

    返回 dict：{root, identical:[{snap,repo,size,bucket,head_md5}], near:[...],
                only_here:[(rel,size)], n_files, bytes_identical}
    `tracked` 可注入（不传则内部问 git），便于阳性对照造夹具。
    """
    tracked = set(tracked or ())
    out = {"root": root, "identical": [], "near": [], "only_here": [],
           "n_files": 0, "bytes_identical": 0}
    pending = []                      # 先攒 identical，统一问一次 git
    for rel in iter_files(root):
        full = os.path.join(root, rel)
        try:
            size = os.path.getsize(full)
        except OSError:
            continue
        out["n_files"] += 1
        if size < min_size or size not in index:
            out["only_here"].append((rel, size))
            continue
        h = head_md5(full, head_bytes)
        hit = None
        for cand, cand_head in index[size]:
            if cand_head == h:
                hit = cand
                break
        if hit is None:
            out["only_here"].append((rel, size))
            continue
        snap_abs = os.path.join(root, rel)
        repo_abs = os.path.join(DEFAULT_REPO, hit) if not os.path.isabs(hit) else hit
        kind = classify_pair(snap_abs, repo_abs, size, head_bytes)
        row = {"snap": rel, "repo": hit, "size": size}
        if kind == "identical":
            row["md5"] = full_md5(snap_abs)
            pending.append(row)
        elif kind == "near":
            out["near"].append(row)
        else:
            out["only_here"].append((rel, size))
    if pending:
        if not tracked:
            tracked = tracked_set(DEFAULT_REPO, [p["repo"] for p in pending])
        for row in pending:
            row["bucket"] = "A" if row["repo"] in tracked else "C"
            out["identical"].append(row)
            if row["bucket"] == "A":
                out["bytes_identical"] += row["size"]
    return out


def plan_summary(rep):
    a = [r for r in rep["identical"] if r["bucket"] == "A"]
    c = [r for r in rep["identical"] if r["bucket"] == "C"]
    return {"a_items": len(a), "a_bytes": sum(r["size"] for r in a),
            "c_items": len(c), "c_bytes": sum(r["size"] for r in c),
            "near_items": len(rep["near"]),
            "near_bytes": sum(r["size"] for r in rep["near"]),
            "only_here_items": len(rep["only_here"]),
            "only_here_bytes": sum(s for _r, s in rep["only_here"])}


def apply_identical(rep, root, log_path=None, dest_root=None, verifier=None):
    """把 A 档可逆搬移到 `.trash/_retire_<今天>/<快照名>_改名换位/`。⛔ 不删除。

    搬前**再验一次**（还在 + 尺寸 + 全 md5），不符则跳过并记原因（防两次运行之间仓库被改）。
    `verifier(snap_abs, repo_abs) -> bool` 可注入，便于对照造「正本刚被改」的情形。
    """
    import datetime
    a_rows = [r for r in rep["identical"] if r["bucket"] == "A"]
    snap_name = os.path.basename(os.path.normpath(root))
    dest_root = dest_root or os.path.join(ROOT, ".trash", "_retire_" + datetime.date.today().strftime("%Y%m%d"),
                                         snap_name + "_改名换位")
    os.makedirs(dest_root, exist_ok=True)
    rows = ["快照路径\t正本路径\t字节\tmd5\t结果"]
    moved = skipped = freed = 0
    for row in a_rows:
        snap_abs = os.path.join(root, row["snap"])
        repo_abs = os.path.join(DEFAULT_REPO, row["repo"])
        reason = None
        if not os.path.isfile(snap_abs):
            reason = "快照件已不在"
        elif not os.path.isfile(repo_abs):
            reason = "正本已不在"
        elif os.path.getsize(snap_abs) != row["size"] or os.path.getsize(repo_abs) != row["size"]:
            reason = "尺寸变了"
        elif verifier is not None and not verifier(snap_abs, repo_abs):
            reason = "二次校验不通过"
        elif full_md5(snap_abs) != row["md5"] or full_md5(repo_abs) != row["md5"]:
            reason = "md5 变了"
        if reason:
            skipped += 1
            rows.append("%s\t%s\t%d\t%s\t跳过（%s）"
                        % (row["snap"], row["repo"], row["size"], row["md5"], reason))
            continue
        target = os.path.join(dest_root, row["snap"])
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.move(snap_abs, target)
        moved += 1
        freed += row["size"]
        rows.append("%s\t%s\t%d\t%s\t已搬移" % (row["snap"], row["repo"], row["size"], row["md5"]))
    # 清空目录（自底向上）
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        if dirpath == root:
            continue
        try:
            if not os.listdir(dirpath):
                os.rmdir(dirpath)
        except OSError:
            pass
    log_path = log_path or os.path.join(ROOT, "tools",
                                        "_archive_bak_%s" % datetime.date.today().strftime("%Y%m%d"),
                                        "退役日志_%s_改名换位.tsv" % snap_name)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    text = "\n".join(rows) + "\n"
    old = io.open(log_path, encoding="utf-8", newline="").read() if os.path.isfile(log_path) else ""
    sys.path.insert(0, HERE)
    try:
        import wb_io
        wb_io.write_checked(log_path, text, "\n", backup_tag="sim")
    except Exception as exc:                                  # noqa: BLE001 — 落盘失败不该吞掉搬移结果
        print("⚠️ 日志写入 wb_io 失败（%s），退回直写" % exc)
        with io.open(log_path, "w", encoding="utf-8", newline="") as f:
            f.write(old + text)
    if io.open(log_path, encoding="utf-8", newline="").read() != text:
        print("⚠️ 日志校验不符：%s" % log_path)
    return moved, skipped, freed, dest_root, log_path


# --------------------------------------------------------------------------- CLI
def main(argv=None):
    global DEFAULT_REPO
    argv = list(sys.argv[1:] if argv is None else argv)
    roots, repo = [], DEFAULT_REPO
    apply_ = False
    as_json = quiet = False
    min_size = MIN_SIZE
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--root" and i + 1 < len(argv):
            roots.append(argv[i + 1])
            i += 2
        elif a == "--repo" and i + 1 < len(argv):
            repo = argv[i + 1]
            i += 2
        elif a == "--min-size" and i + 1 < len(argv):
            min_size = int(argv[i + 1])
            i += 2
        elif a == "--apply":
            apply_ = True
            i += 1
        elif a == "--json":
            as_json = True
            i += 1
        elif a == "--quiet":
            quiet = True
            i += 1
        elif a in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            print("⛔ 未知参数：%s（--help 看用法）" % a)
            return 2
    if not os.path.isdir(os.path.join(repo, "YYZA")) and not os.path.basename(repo.rstrip("\\/")) == "YYZA":
        print("⛔ --repo 不像仓库根（缺 YYZA/）：%s" % repo)
        return 3
    DEFAULT_REPO = repo
    if not roots:
        roots = default_roots()
    roots = [r for r in roots if os.path.isdir(r)]
    if not roots:
        print("⛔ 没有可扫的归档根（--root 指定）")
        return 2

    index = index_repo(repo, min_size=min_size,
                       on_progress=None if quiet else (lambda n: print("  … 索引 %d 个文件" % n)))
    if not quiet:
        print("仓库索引：%d 个文件／%d 个尺寸" % (sum(len(v) for v in index.values()), len(index)))
    reports, total_a = [], 0
    for root in roots:
        rep = classify_similar(root, index, min_size=min_size)
        reports.append(rep)
        s = plan_summary(rep)
        if not quiet:
            print("\n%s" % os.path.relpath(root, ROOT))
            print("  %d 项 ⇒ 改名换位全等 %d 项（A 档 %d 项／%s｜C 档 %d 项／%s）"
                  "｜头同尾异 %d 项｜未匹配 %d 项"
                  % (rep["n_files"], len(rep["identical"]),
                     s["a_items"], _human(s["a_bytes"]),
                     s["c_items"], _human(s["c_bytes"]),
                     s["near_items"], s["only_here_items"]))
        total_a += s["a_items"]
    if as_json:
        print(json.dumps({"roots": [{"root": os.path.relpath(r["root"], ROOT),
                                     "summary": plan_summary(r),
                                     "identical": r["identical"],
                                     "near": r["near"]} for r in reports],
                          "a_items": total_a, "applied": apply_}, ensure_ascii=False, indent=1))
    if apply_:
        grand = {"moved": 0, "skipped": 0, "freed": 0}
        for rep in reports:
            if not any(r["bucket"] == "A" for r in rep["identical"]):
                continue
            moved, skipped, freed, dest, log = apply_identical(rep, rep["root"])
            grand["moved"] += moved
            grand["skipped"] += skipped
            grand["freed"] += freed
            print("✅ %s ⇒ 搬移 %d 项／%s（跳过 %d）→ %s"
                  % (os.path.relpath(rep["root"], ROOT), moved, _human(freed), skipped,
                     os.path.relpath(dest, ROOT)))
            print("   日志：%s" % os.path.relpath(log, ROOT))
        print("RESULT: PASS（A 档已可逆搬移 %d 项／%s；⛔ 未删除任何文件）"
              % (grand["moved"], _human(grand["freed"])))
        return 0
    if total_a:
        print("\nRESULT: CANDIDATES（A 档 %d 项可清退：加 --apply 可逆搬移；⛔ 本器不删除）" % total_a)
        return 1
    print("\nRESULT: PASS（没有可清退的改名换位副本）")
    return 0


def _human(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return "%.1f %s" % (n, unit) if unit != "B" else "%d B" % n
        n /= 1024.0
    return "%.1f GB" % n


if __name__ == "__main__":
    sys.exit(main())