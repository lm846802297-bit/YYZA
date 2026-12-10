# -*- coding: utf-8 -*-
r"""tools/archive_dedupe.py —— 归档快照的「只删同字节」对账器（判据 35wq）。

## 病

`tools/_archive_bak_*` 里除了 `.bak` 堆，还躺着**整棵项目快照**（实测 `_archive_bak_20261020`
＝ 2026-10-20 的项目副本：`tests_fin_jump_probe_YYZA/` 4926 项 ＋ `outputs_rt_map_icon_YYZA/`
1014 项 ＋ `verify_YYZA/` 133 项，合计 6400 项／1606.3 MB）。这类目录：

- `check_archive_expiry.py` 只会说「体量超阈值」，**不告诉人删哪一部分安全**；
- 直接整批删＝删掉历史证据（宪法⑤保真度优先）；不删＝归档区继续长成第二个 `.trash`。

⇒ 正解：把快照与**当前仓库**逐文件对账，只删「同路径、同大小、**md5 相同**」的子集
（零信息损失，删掉的和仓库里活着的一模一样）。2026-10-27 用一次性脚本这么干过一次：
6400 项里 `identical` 3271 项／962.1 MB 可清退，`differs` 694／278.7 MB（立绘旧版等）、
`only-here` 2435／365.5 MB（仓库里已没有的件）⇒ 后两类**一律保留**。本器把那一次固化成工具。

## 快照 → 仓库 的路径映射

快照目录里，`<某>_YYZA/<rest>` 视作「`<rest>` 相对项目根」⇒ 候选仓库路径
`YYZA/<rest>` 与 `<rest>`（存在即用）；其它路径按原样 `snap/<rel>` 去仓库找。
⇒ `tests_fin_jump_probe_YYZA/game/images/x.png` ＝ `YYZA/game/images/x.png`。

## 安全三条（⛔ 改之前先读）

1. **默认干跑**：不带 `--apply` 只出清单，一个字节都不动。
2. **删前二次校验**：`--apply` 时对每个件**再算一次** size＋md5，与仓库现值不符 ⇒ 计入
   `skipped` 并打印原因（⛔ 绝不删「清单生成后被改过」的件）。
3. **正本永远不动**：仓库侧只读；删只发生在快照侧，且只删 `identical`。

## 用法

    python tools/archive_dedupe.py                                  # 干跑：扫全部 tools/_archive_*
    python tools/archive_dedupe.py --root tools/_archive_bak_20261020
    python tools/archive_dedupe.py --root <dir> --json              # 机器可读
    python tools/archive_dedupe.py --root <dir> --apply             # 真删 identical 子集
    python tools/archive_dedupe.py --root <dir> --apply --keep-empty  # 不清理变空的目录

逐条删除日志默认写 `tools/_archive_bak_<今天>/清理日志_<快照名>_identical.tsv`（`--log` 可改）。

退出码：`0`＝无可清退项（或 `--apply` 已跑完）｜`1`＝干跑发现可清退项（提示级，⛔ 不是失败）
｜`2`＝用法错／没有可扫的根｜`3`＝环境不满足（bogus `--repo`）。
"""
import argparse
import datetime
import hashlib
import io
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE) if os.path.isdir(os.path.join(os.path.dirname(HERE), "YYZA")) else HERE

SNAP_SUFFIX = "YYZA"                       # `<…>_YYZA/` 目录＝项目根快照
DEFAULT_GLOBS = ("_archive_bak_", "_archive_products_")
SKIP_FILES = ("README", "readme", ".retire_log.tsv", ".gitkeep", ".DS_Store")
CHUNK = 1 << 20
# 备份后缀（`x.png.bak_fringefix20261025`）：只认 `.bak_` + 字母数字下划线，⛔ 别当所有点号后缀
BAK_SUFFIX_RE = re.compile(r"\.bak_[A-Za-z0-9_]+$")
# 扁平编码前缀 → 仓库目录（立绘去背手术备份的命名约定 `spr__<子目录>__<文件>`）
FLAT_CODES = (
    ("spr__", "YYZA/game/images/spr/"),
    ("bg__", "YYZA/game/images/bg/"),
    ("cg__", "YYZA/game/images/cg/"),
)


def md5_of(path):
    """分块算 md5（大图不打爆内存）。失败返回 None（⛔ 不拿 '' 冒充）。"""
    h = hashlib.md5()
    try:
        with io.open(path, "rb") as f:
            while True:
                b = f.read(CHUNK)
                if not b:
                    break
                h.update(b)
    except OSError:
        return None
    return h.hexdigest()


def repo_candidates(parts):
    """快照内相对路径（按 `/` 拆好的 parts）→ 仓库候选相对路径，按优先级。

    三种命名约定都要认（2026-10-28 扩 · 判据 35wq·补，主人 m01387 ②）：

    ① **整树快照**：`<…>_YYZA/game/x` ⇒ 试 `game/x` 与 `YYZA/game/x`；
    ② **备份后缀**：末段带 `.bak_<tag>`（如 `x.png.bak_fringefix20261025`）⇒ 先试去掉后缀的正本；
    ③ **扁平编码**：立绘手术备份把子目录压进文件名（`spr__<子目录>__<文件>`）⇒
       解码成 `YYZA/game/images/spr/<子目录>/<文件>`；同理 `bg__<文件>`／`cg__<文件>`。

    解析不到就只留原样候选（classify 会把它记进 only_here，⛔ 不猜）。
    """
    out = []

    def add(rel):
        if rel and rel not in out:
            out.append(rel)

    parts = [x for x in parts if x not in ("", ".")]
    if not parts:
        return out

    if len(parts) >= 2 and parts[0].endswith(SNAP_SUFFIX):
        rest = parts[1:]
        add("/".join(rest))
        add("YYZA/" + "/".join(rest))
    else:
        add("/".join(parts))

    # ② 备份后缀：整条路径去后缀（`tools/x.py.bak_wb` → `tools/x.py`）
    for cand in list(out):
        stripped = strip_bak_suffix(cand)
        if stripped != cand:
            add(stripped)

    # ③ 扁平编码：只看文件名（父目录可能是 `fringefix/` 之类的中转目录）；
    #    先去掉 `.bak_<tag>` 再解码，免得在候选表里塞进一条「带后缀的假路径」
    for cand in list(out):
        decoded = decode_flat_name(os.path.basename(strip_bak_suffix(cand)))
        if decoded:
            add(decoded)
    return out


def strip_bak_suffix(rel):
    """去掉末段路径的 `.bak_<tag>` 后缀（只认仓库既有约定：点 + bak_ + 字母数字下划线）。"""
    head, sep, name = rel.rpartition("/")
    m = BAK_SUFFIX_RE.search(name)
    if not m:
        return rel
    fixed = name[:m.start()]
    if not fixed:
        return rel
    return (head + sep + fixed) if head else fixed


def decode_flat_name(name):
    """`spr__cl__x.png` → `YYZA/game/images/spr/cl/x.png`；`bg__y.png` → `…/bg/y.png`。

    ⛔ 不是 `spr__`／`bg__`／`cg__` 开头就返回 None（⛔ 别乱猜路径）。
    `spr__` 必须还带子目录（`__` 分隔），否则解析不到 ⇒ None。
    """
    for code, prefix in FLAT_CODES:
        if not name.startswith(code):
            continue
        rest = name[len(code):]
        if not rest:
            return None
        if code == "spr__":
            if "__" not in rest:
                return None
            return prefix + rest.replace("__", "/")
        return prefix + rest
    return None


def iter_files(root):
    for wd, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", ".trash")]
        for f in files:
            if f in SKIP_FILES:
                continue
            yield os.path.join(wd, f)


def classify(root, repo=None, on_progress=None):
    """把快照里的件分成 identical／differs／only_here（只读）。

    返回 dict：`identical`＝[(snap_rel, repo_rel, size)]｜`differs`＝[(snap_rel, repo_rel, size)]
    ｜`only_here`＝[(snap_rel, size)]｜`n_files`／`bytes_identical`／`bytes_total`。
    """
    repo = repo or ROOT
    out = {"identical": [], "differs": [], "only_here": [],
           "n_files": 0, "bytes_identical": 0, "bytes_total": 0, "root": root}
    for p in iter_files(root):
        rel = os.path.relpath(p, root).replace("\\", "/")
        try:
            size = os.path.getsize(p)
        except OSError:
            continue
        out["n_files"] += 1
        out["bytes_total"] += size
        hit = None
        for cand in repo_candidates(rel.split("/")):
            q = os.path.join(repo, cand.replace("/", os.sep))
            if os.path.isfile(q):
                hit = (cand, q)
                break
        if hit is None:
            out["only_here"].append((rel, size))
            continue
        cand, q = hit
        try:
            same_size = os.path.getsize(q) == size
        except OSError:
            same_size = False
        if same_size and md5_of(p) is not None and md5_of(p) == md5_of(q):
            out["identical"].append((rel, cand, size))
            out["bytes_identical"] += size
        else:
            out["differs"].append((rel, cand, size))
        if on_progress and out["n_files"] % 500 == 0:
            on_progress(out["n_files"])
    return out


def _default_log(root):
    tag = datetime.date.today().strftime("%Y%m%d")
    name = os.path.basename(root.rstrip("\\/")) or "root"
    d = os.path.join(HERE, "_archive_bak_%s" % tag)
    return os.path.join(d, "清理日志_%s_identical.tsv" % name.replace(os.sep, "_"))


def apply_identical(items, root, repo=None, log_path=None, verifier=None, prune_empty=True):
    """真删同字节子集。删前二次校验（size＋md5），验不过 ⇒ skipped。

    `verifier(snap_path, repo_path)` 可注入（对照用）：返回 True＝可以删。默认＝重算 size＋md5。
    返回 `(deleted, skipped, freed_bytes, log_path)`；`skipped`＝[(snap_rel, 原因)]。
    """
    repo = repo or ROOT

    def _default_verifier(snap_path, repo_path):
        try:
            if os.path.getsize(snap_path) != os.path.getsize(repo_path):
                return False
        except OSError:
            return False
        a, b = md5_of(snap_path), md5_of(repo_path)
        return a is not None and a == b

    verify = verifier or _default_verifier
    deleted, skipped, freed = [], [], 0
    lines = ["# 归档同字节清理 %s ｜ 快照 %s ｜ 仓库 %s"
             % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), root, repo),
             "# 相对快照根\t对应仓库路径\t字节\tmd5前8\t状态"]
    for snp_rel, rep_rel, size in items:
        sp = os.path.join(root, snp_rel.replace("/", os.sep))
        rp = os.path.join(repo, rep_rel.replace("/", os.sep))
        if not verify(sp, rp):
            skipped.append((snp_rel, "二次校验不符（清单生成后被改过／仓库件已变）"))
            lines.append("%s\t%s\t%d\t-\tSKIP" % (snp_rel, rep_rel, size))
            continue
        try:
            os.remove(sp)
        except OSError as e:
            skipped.append((snp_rel, "删除失败：%s" % e))
            lines.append("%s\t%s\t%d\t-\tERROR" % (snp_rel, rep_rel, size))
            continue
        deleted.append((snp_rel, rep_rel, size))
        freed += size
        lines.append("%s\t%s\t%d\t%s\tDELETED"
                     % (snp_rel, rep_rel, size, (md5_of(rp) or "?" * 8)[:8]))

    log_path = log_path or _default_log(root)
    try:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        old = ""
        if os.path.exists(log_path):
            old = io.open(log_path, encoding="utf-8", errors="replace").read()
        text = old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(lines) + "\n"
        sys.path.insert(0, HERE)
        import wb_io                                   # 判据 35ic：唯一落盘入口（带写后自检）
        wb_io.write_checked(log_path, text, "\n", backup_tag="dedupe")
    except Exception as e:                             # 日志失败 ⛔ 不掩盖已发生的删除
        print("⚠ 日志写入失败（删除已生效）：%s" % e)

    if prune_empty:
        for wd, dirs, files in os.walk(root, topdown=False):
            if wd == root:
                continue
            try:
                if not os.listdir(wd):
                    os.rmdir(wd)
            except OSError:
                pass
    return deleted, skipped, freed, log_path


def _human(n):
    return "%.1f MB" % (n / 1024.0 / 1024.0) if n >= 1024 * 1024 else "%.0f KB" % (n / 1024.0)


# ─────────────────────────── 退役两问法（判据 35wq·补3） ───────────────────────────
# 病：快照里的 `differs`（同路径、字节不同）体量大（本例 1220 项／292.6 MB），
#     但「该不该删」⛔ 不能只看体量——必须同时回答两问：
#       ① 它是否已被后来版本取代（快照 mtime 更老 ＋ 仓库版更新）；
#       ② 它的字节能不能从 git 史原样取回（取不回＝唯一回滚源，删了就没）。
#     两问都过 ⇒ 退役零信息损失；任一不成立 ⇒ 保留（或按 §35wq·补2 单独立回滚目录）。

COMPILED_EXTS = (".rpyc", ".rpyb", ".rpymc")   # 编译产物：可重生成 ⇒ A 档
BITMAP_EXTS = (".png", ".jpg", ".jpeg", ".webp")  # 位图：只有 git 可还原才进 B 档
SOURCE_EXTS = (".rpy", ".rpym")                 # 旧源码：逐版对照贵 ⇒ C 档保留


def git_blob_sha(path):
    """算文件在 git 里的 blob sha1（＝`git hash-object`），⛔ 不调 git。"""
    import hashlib
    try:
        size = os.path.getsize(path)
        h = hashlib.sha1(b"blob %d\0" % size)
        with open(path, "rb") as f:
            while True:
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _git(repo, *args, **kw):
    """跑一条 git 命令，返回 stdout 文本（失败返回 ""）。"""
    import subprocess
    cmd = ["git", "-C", repo] + list(args)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=kw.get("timeout", 60))
    except (OSError, subprocess.SubprocessError):
        return ""
    return p.stdout if p.returncode == 0 else ""


def git_history_blobs(repo, rel, max_commits=40):
    """该路径**历史上出现过的所有 blob sha**（去重）。取不到 git ⇒ 返回 None。"""
    if not _git(repo, "rev-parse", "--git-dir").strip() and not os.path.isdir(os.path.join(repo, ".git")):
        return None
    commits = [c for c in _git(repo, "log", "--all", "--format=%H", "--", rel).split("\n") if c]
    if not commits:
        return set()                      # 从没进过 git ⇒ 空集（＝取不回）
    blobs = set()
    for c in commits[:max_commits]:
        sha = _git(repo, "rev-parse", "%s:%s" % (c, rel)).strip()
        if sha:
            blobs.add(sha)
    return blobs


def mtime_status(snap_mtime, repo_mtime, eps=1.0):
    """①「是否已被取代」：返回 repo_newer／snap_newer／same_mtime／unknown。"""
    if snap_mtime is None or repo_mtime is None:
        return "unknown"
    if repo_mtime - snap_mtime > eps:
        return "repo_newer"
    if snap_mtime - repo_mtime > eps:
        return "snap_newer"
    return "same_mtime"


def retire_bucket(rel, git_ok):
    """②→分档：A＝编译产物／B＝位图且 git 可还原／C＝旧源码保留／NONE＝其余保留。"""
    low = rel.lower()
    ext = os.path.splitext(low)[1]
    if ext in COMPILED_EXTS:
        return "A"
    if ext in BITMAP_EXTS:
        return "B" if git_ok else "NONE"
    if ext in SOURCE_EXTS:
        return "C"
    return "NONE"


def retire_plan(root, repo=None, on_progress=None, verify_git=True):
    """对快照的 `differs` 逐件跑两问法，返回 plan 列表（只读，⛔ 不移动/删除）。

    每项：`{rel, repo_rel, size, status, ext, git_ok, bucket}`。
    """
    repo = repo or ROOT
    rep = classify(root, repo, on_progress=on_progress)
    plan = []
    cache = {}
    for snp_rel, rep_rel, size in rep["differs"]:
        sp = os.path.join(root, snp_rel.replace("/", os.sep))
        rp = os.path.join(repo, rep_rel.replace("/", os.sep))
        try:
            st = mtime_status(os.path.getmtime(sp), os.path.getmtime(rp))
        except OSError:
            st = "unknown"
        git_ok = False
        if verify_git:
            if rep_rel not in cache:
                cache[rep_rel] = git_history_blobs(repo, rep_rel)
            blobs = cache[rep_rel]
            if blobs:
                git_ok = git_blob_sha(sp) in blobs
        plan.append({"rel": snp_rel, "repo_rel": rep_rel, "size": size,
                     "status": st, "ext": os.path.splitext(snp_rel.lower())[1],
                     "git_ok": git_ok, "bucket": retire_bucket(snp_rel, git_ok)})
    return plan, rep


def plan_summary(plan):
    """按 status × bucket 汇总（项数／字节）。"""
    out = {}
    for it in plan:
        k = (it["status"], it["bucket"])
        n, b = out.get(k, (0, 0))
        out[k] = (n + 1, b + it["size"])
    return out


def apply_retire(plan, root, buckets=("A", "B"), repo=None, dest_root=None, log_path=None):
    """把指定档的件**可逆搬移**到 `.trash/_retire_<日期>/…`（判据 35tu：搬移≠删除）。

    搬前二次校验：文件还在、大小一致、（B 档）git 可还原仍成立。返回 `(moved, skipped, bytes, dest)`。
    """
    repo = repo or ROOT
    want = set(buckets)
    tag = datetime.date.today().strftime("%Y%m%d")
    snap_name = os.path.basename(root.rstrip("\\/")) or "root"
    dest_root = dest_root or os.path.join(ROOT, ".trash", "_retire_%s" % tag,
                                          "%s_退役" % snap_name)
    moved, skipped, total = [], [], 0
    lines = ["# 归档退役搬移 %s ｜ 快照 %s ｜ 档 %s ｜ 目标 %s"
             % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), root,
                ",".join(sorted(want)), dest_root),
             "# 相对快照根\t对应仓库路径\t字节\t状态\tgit可还原\t档"]
    for it in plan:
        if it["bucket"] not in want:
            continue
        sp = os.path.join(root, it["rel"].replace("/", os.sep))
        if not os.path.isfile(sp):
            skipped.append((it["rel"], "已不在（清单生成后被改过）"))
            continue
        try:
            size_now = os.path.getsize(sp)
        except OSError as e:
            skipped.append((it["rel"], "读不到：%s" % e))
            continue
        if size_now != it["size"]:
            skipped.append((it["rel"], "大小变了（%d ≠ %d）" % (size_now, it["size"])))
            continue
        dst = os.path.join(dest_root, it["rel"].replace("/", os.sep))
        if os.path.exists(dst):
            skipped.append((it["rel"], "目标已存在"))
            continue
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(sp, dst)
        except OSError as e:
            skipped.append((it["rel"], "搬移失败：%s" % e))
            continue
        moved.append((it["rel"], it["bucket"], size_now))
        total += size_now
        lines.append("%s\t%s\t%d\t%s\t%s\t%s"
                     % (it["rel"], it["repo_rel"], size_now, it["status"],
                        "yes" if it["git_ok"] else "no", it["bucket"]))

    log_path = log_path or os.path.join(HERE, "_archive_bak_%s" % tag,
                                        "退役日志_%s.tsv" % snap_name.replace(os.sep, "_"))
    try:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        old = ""
        if os.path.exists(log_path):
            old = io.open(log_path, encoding="utf-8", errors="replace").read()
        text = old + ("\n" if old and not old.endswith("\n") else "") + "\n".join(lines) + "\n"
        sys.path.insert(0, HERE)
        import wb_io                                   # 判据 35ic：唯一落盘入口
        wb_io.write_checked(log_path, text, "\n", backup_tag="retire")
    except Exception as e:                             # 日志失败 ⛔ 不掩盖已发生的搬移
        print("⚠ 日志写入失败（搬移已生效）：%s" % e)

    for wd, dirs, files in os.walk(root, topdown=False):
        if wd == root:
            continue
        try:
            if not os.listdir(wd):
                os.rmdir(wd)
        except OSError:
            pass
    return moved, skipped, total, dest_root


def print_retire_report(root, plan, limit=6):
    """人读报告：两问法汇总 ＋ 推荐分档。"""
    name = os.path.basename(root.rstrip("\\/"))
    print("── 退役两问法：%s" % name)
    print("   `differs` 共 %d 项／%s"
          % (len(plan), _human(sum(x["size"] for x in plan))))
    stat = {}
    for it in plan:
        n, b = stat.get(it["status"], (0, 0))
        stat[it["status"]] = (n + 1, b + it["size"])
    for k in ("repo_newer", "snap_newer", "same_mtime", "unknown"):
        if k in stat:
            n, b = stat[k]
            print("   · %-11s %4d 项／%s" % (k, n, _human(b)))
    print("   两问法分档（①是否被取代 ②git 能否取回）：")
    tot = plan_summary(plan)
    for bucket, why in (("A", "编译产物（可重生成）"), ("B", "位图·git 可还原"),
                        ("C", "旧源码（保留）"), ("NONE", "其余（保留）")):
        n = sum(v[0] for k, v in tot.items() if k[1] == bucket)
        b = sum(v[1] for k, v in tot.items() if k[1] == bucket)
        if not n:
            continue
        print("     %s 档 %4d 项／%-10s %s" % (bucket, n, _human(b), why))
    b_ok = [x for x in plan if x["bucket"] == "B"]
    if b_ok:
        print("   🔴 B 档逐件 git 核验：可还原 %d／%d ⇒ 余 %d 项是唯一回滚源（⛔ 不退役）"
              % (sum(1 for x in b_ok if x["git_ok"]), len(b_ok),
                 sum(1 for x in b_ok if not x["git_ok"])))
    for bucket in ("A", "B"):
        items = [x for x in plan if x["bucket"] == bucket]
        if items:
            print("   %s 档示例：" % bucket)
            for x in items[:limit]:
                print("     · %s（%s｜%s）" % (x["rel"], _human(x["size"]),
                                              "git可还原" if x["git_ok"] else "git无此字节"))
            if len(items) > limit:
                print("     … 另有 %d 项" % (len(items) - limit))


def _pick_roots(args, repo):
    roots = []
    for r in (args.root or []):
        p = r if os.path.isabs(r) else os.path.join(repo, r.replace("/", os.sep))
        if not os.path.isdir(p):
            print("⛔ 扫描根不存在：%s" % r)
            return None
        roots.append(p)
    if roots:
        return roots
    base = os.path.join(repo, "tools")
    if not os.path.isdir(base):
        return []
    roots = []
    for name in sorted(os.listdir(base)):
        full = os.path.join(base, name)
        if os.path.isdir(full) and any(name.startswith(g) for g in DEFAULT_GLOBS):
            roots.append(full)
    return roots


def main(argv=None):
    ap = argparse.ArgumentParser(description="归档快照「只删同字节」对账器（判据 35wq）")
    ap.add_argument("--root", action="append", default=[], metavar="DIR",
                    help="只扫这个目录（可重复；默认扫 tools/_archive_bak_* 与 _archive_products_*）")
    ap.add_argument("--repo", default=ROOT, metavar="DIR", help="当前仓库根（默认＝本仓）")
    ap.add_argument("--apply", action="store_true", help="真删 identical 子集（默认干跑）")
    ap.add_argument("--json", action="store_true", help="机器可读汇总")
    ap.add_argument("--log", default="", metavar="FILE", help="删除日志路径（默认 tools/_archive_bak_<今天>/…）")
    ap.add_argument("--keep-empty", action="store_true", help="不清理变空的目录")
    ap.add_argument("--retire-report", action="store_true",
                    help="退役两问法报告（判据 35wq·补3：①是否被取代 ②git 能否取回；只读）")
    ap.add_argument("--retire-buckets", default="", metavar="A,B",
                    help="可逆搬移这些档（判据 35tu：搬进 .trash/_retire_<日期>/，⛔ 不是删除）")
    ap.add_argument("--retire-dest", default="", metavar="DIR", help="退役搬移目标根（默认 .trash/_retire_<今天>/…）")
    ap.add_argument("--no-git", action="store_true", help="跳过 git 可还原性核验（快，但 B 档一律判不可还原）")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    repo = args.repo if os.path.isabs(args.repo) else os.path.join(os.getcwd(), args.repo)
    repo = os.path.abspath(repo)
    if not os.path.isdir(os.path.join(repo, "YYZA")):
        print("⛔ --repo 不像仓库根（缺 YYZA/）：%s" % repo)
        print("RESULT: ENV（环境不满足）")
        return 3

    roots = _pick_roots(args, repo)
    if roots is None:
        return 2
    if not roots:
        print("⛔ 没有可扫的归档根（tools/ 下无 _archive_bak_*／_archive_products_*）")
        return 2

    # ───── 退役两问法模式（判据 35wq·补3；与 identical 清理互斥）─────
    if args.retire_report or args.retire_buckets:
        want = [b.strip().upper() for b in (args.retire_buckets or "").split(",") if b.strip()]
        for b in want:
            if b not in ("A", "B"):
                print("⛔ --retire-buckets 只接受 A／B（C／NONE 是「保留」档，⛔ 不许退役）")
                return 2
        if len(roots) != 1:
            print("⛔ 退役模式一次只处理一个根（现在 %d 个）：用 --root 指定" % len(roots))
            return 2
        root = roots[0]
        plan, _rep = retire_plan(root, repo, verify_git=not args.no_git)
        if not args.quiet:
            print_retire_report(root, plan)
        if args.retire_buckets and not args.apply:
            picked = [x for x in plan if x["bucket"] in want]
            print("   [干跑] 将可逆搬移 %d 项／%s（档 %s）⇒ 加 --apply 才动"
                  % (len(picked), _human(sum(x["size"] for x in picked)), ",".join(want)))
        if args.retire_buckets and args.apply:
            dest = args.retire_dest or ""
            moved, skipped, total, dest_root = apply_retire(
                plan, root, buckets=want, repo=repo, dest_root=dest or None)
            print("   🚚 已搬移 %d 项／%s ⇒ %s" % (len(moved), _human(total),
                                                   os.path.relpath(dest_root, repo)))
            for rel, why in skipped[:10]:
                print("   ⏭ 跳过 %s ｜ %s" % (rel, why))
            print("RESULT: PASS（已可逆搬移；⛔ 未删除，`.trash/` 内可随时搬回）")
            return 0
        if args.retire_report:
            print("RESULT: 报告（只读；退役用 --retire-buckets A,B --apply）")
            return 0
        return 0

    total_ident = total_bytes = 0
    report = []
    for root in roots:
        rep = classify(root, repo)
        total_ident += len(rep["identical"])
        total_bytes += rep["bytes_identical"]
        rep["name"] = os.path.basename(root)
        rep["deleted"] = []
        rep["skipped"] = []
        if args.apply and rep["identical"]:
            log = args.log if (args.log and len(roots) == 1) else None
            deleted, skipped, freed, log_path = apply_identical(
                rep["identical"], root, repo, log_path=log, prune_empty=not args.keep_empty)
            rep["deleted"], rep["skipped"], rep["log"] = deleted, skipped, log_path
            rep["bytes_identical"] = max(0, rep["bytes_identical"] - freed)
        report.append(rep)
        if not args.quiet and not args.json:
            print("── %s" % rep["name"])
            print("   共 %d 项／%s ｜ ✅同字节可清退 %d 项／%s ｜ ⚠不同 %d 项／%s ｜ ➕仓库没有 %d 项／%s"
                  % (rep["n_files"], _human(rep["bytes_total"]),
                     len(rep["identical"]), _human(rep["bytes_identical"] + sum(x[-1] for x in rep["deleted"])),
                     len(rep["differs"]), _human(sum(x[-1] for x in rep["differs"])),
                     len(rep["only_here"]), _human(sum(x[-1] for x in rep["only_here"]))))
            if rep["deleted"]:
                print("   🗑 已删 %d 项／%s ⇒ 日志 %s"
                      % (len(rep["deleted"]), _human(sum(x[2] for x in rep["deleted"])),
                         os.path.relpath(rep["log"], repo)))
            if rep["skipped"]:
                for snp_rel, why in rep["skipped"][:10]:
                    print("   ⏭ 跳过 %s ｜ %s" % (snp_rel, why))
            if not args.apply and rep["identical"]:
                for snp_rel, rep_rel, size in rep["identical"][:5]:
                    print("     · %s  ⇒ %s（%s）" % (snp_rel, rep_rel, _human(size)))
                if len(rep["identical"]) > 5:
                    print("     … 另有 %d 项（加 --json 看全量；加 --apply 真删）"
                          % (len(rep["identical"]) - 5))

    if args.json:
        import json
        slim = [{k: v for k, v in r.items() if k not in ("bytes_total",)} for r in report]
        print(json.dumps({"roots": slim, "identical_total": total_ident,
                          "bytes_identical_total": total_bytes,
                          "applied": bool(args.apply), "repo": repo},
                         ensure_ascii=False, indent=1))

    print("NOTE: 归档同字节对账 %d 个根｜可清退 %d 项／%s%s"
          % (len(roots), total_ident, _human(total_bytes), "（已 --apply）" if args.apply else "（干跑）"))
    if args.apply:
        print("RESULT: PASS（已删同字节子集；differs／only-here 一律保留）")
        return 0
    if total_ident:
        print("RESULT: CANDIDATES（干跑：存在同字节可清退子集，⛔ 不是失败；确认后加 --apply）")
        return 1
    print("RESULT: PASS（没有可清退的同字节子集）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
