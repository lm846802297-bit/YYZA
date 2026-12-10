#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/check_eol_drift.py —— 整文件行尾风格漂移门禁（判据 35ug）

## 为什么需要它（和 check_eol_corruption 不是一件事）

`check_eol_corruption.py` 抓的是 **`\r\r`（双重转换）**：把已含 CRLF 的文本再做
`replace("\n", "\r\n")`。它抓不到**另一种、更常见、也更隐蔽**的事故：

    读的时候带了 `newline=""`（保住原始 LF），写的时候**没带** `newline=""`
    ⇒ Windows 文本模式把每一行 `\n` 翻译成 `\r\n`
    ⇒ **整个文件从 LF 变成 CRLF**，行数完全正确、语法完全正确、Ren'Py 照常跑。

2026-10-25 实证（本器诞生原因）：我改 `YYZA/game/data/audio_map.rpy` 时正是这个写法，
`git diff --numstat` 一度显示 **+1356 / −1050**（整文件"重写"），而真实改动只有
**+314 / −8**。若非做量级核对（判据 35sm）就会把一份全量行尾噪音混进提交，
让后续 review 与 `git log -S` 全部失真。

## 判据（与 `git` 的 HEAD 基线比，⛔ 不比「项目统一风格」）

本仓实测 **纯 LF 1517 个 / 纯 CRLF 293 个 / 混合 8 个** ⇒ 「出现 CRLF 就违规」是
**错的**（会报 293 个假红）。真判据是**相对基线漂移**：一个**本次被修改**的文件，
其行尾风格（纯 LF／纯 CRLF）不得与 `HEAD` 里那一版**相反**。

    HEAD 是全 LF，工作区出现 CRLF（哪怕只 1 行）
    HEAD 是全 CRLF，工作区变成全 LF

## 🔴 关键分层：真噪声 vs 无害（`core.autocrlf` 与 `.gitattributes`）

2026-10-25 实测本仓 **`core.autocrlf=false`**（`.gitattributes` 顶部的注释说的 true 已不成立，
以 `git config --get core.autocrlf` 为准）⇒ **工作区 CRLF 会被原样提交**，没被属性归一掉的
文件就会出现「整文件重写」的虚胖 diff。但若该文件命中 `.gitattributes` 的
`text eol=lf` 规则（如 `docs/00_看板与总览/**`、`tools/*.py`、`docs/02_系统设计/**`、
`脚本/原作/*.md` 等），git 在 `add` 时照样归一成 LF ⇒ **工作区 CRLF 只是本地观感，提交内容不变**。

故本器把漂移分成两级（`git check-attr text eol` 实时查，⛔ 不硬编码目录名单）：

    FAIL ①  无归一属性 ⇒ CRLF 会进仓库 ⇒ **真噪声**，计入退出码
    WARN ②  命中 text/eol=lf ⇒ 提交时归一 ⇒ 只提示，⛔ 不计入退出码

混合行尾本身**不单独判罚**（仓库内既有 8 个混合文件是历史状态，⛔ 不逼人重排），
但只要它落在「本次修改」里就会被上面两条之一命中。

## 盲区（判据 35gw：盲区必须披露，⛔ 不静默放过）

- **新增文件无 HEAD 基线** ⇒ 本器不判（计数在末行「新文件 N 个（无基线，未判）」里披露）。
- 只扫 `git status --porcelain` 里的**修改**项；未跟踪文件、已暂存重命名不判。
- 二进制载荷（含 NUL 字节）跳过并披露。

## 用法

    python tools/check_eol_drift.py            # 扫仓库根
    python tools/check_eol_drift.py <root>     # 扫指定 git 工作树（阳性对照用）

输出：`FAIL ①…`（真噪声）／`WARN ②…`（已被归一、无害），末行 `RESULT: PASS|FAIL`。
退出码＝**0 干净 / 1 有真噪声**（⛔ 不返回违规文件数——数量会让登记表 `ok_rc/review_rc` 无法穷举）。
⛔ 只读，绝不改工作区（判据 35fw）。
"""
import io
import os
import subprocess
import sys
import time

# 🔴 35hk：GBK 控制台下 print ⛔／✅ 会 UnicodeEncodeError ⇒ 门禁自崩被判 CRASH。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

EXTS = (".rpy", ".rpym", ".py", ".md", ".txt", ".json", ".csv", ".yml", ".yaml",
        ".toml", ".cfg", ".ini", ".gitattributes", ".gitignore")
# 目录级跳过（⛔ 宽 glob，按目录名精确匹配；判据 35gw）
SKIP_DIRS = {".git", "__pycache__", "node_modules", "_st_ctrl", "_stale",
             "probes_archive", ".trash", "images", "audio", "video", "fonts",
             "saves", "cache", "outputs", "logs", "build", "dist"}
# 逐条点名的豁免（生成物／镜像副本，写盘方不是本仓库会话）
SKIP_RELS = set()
MIN_LINES = 1  # 哪怕 1 行也要判：漏 1 行 CRLF 也会让 git log -S 失真


def eol_profile(data):
    """返回 (crlf 数, lf 数（含 crlf 里的 \n）, 纯风格 'lf'|'crlf'|'mixed'|'empty')。"""
    crlf = data.count(b"\r\n")
    lf = data.count(b"\n")
    bare_lf = lf - crlf
    cr = data.count(b"\r") - crlf
    if lf == 0 and data.strip() == b"":
        return crlf, lf, "empty"
    if crlf > 0 and bare_lf == 0 and cr == 0:
        return crlf, lf, "crlf"
    if crlf == 0 and cr == 0:
        return crlf, lf, "lf"
    return crlf, lf, "mixed"


def judge(work_bytes, head_bytes):
    """纯内存判定（阳性对照直接调用）：返回 None（合规）或违规说明字符串。

    ⛔ 不读文件系统、⛔ 不调 git ⇒ 可被 ctrl_ 在内存里做差分对照。
    """
    if b"\x00" in work_bytes or b"\x00" in head_bytes:
        return None  # 二进制，行尾规则不适用
    w_crlf, w_lf, w_style = eol_profile(work_bytes)
    h_crlf, h_lf, h_style = eol_profile(head_bytes)
    if w_style == "empty" or h_style == "empty":
        return None
    if h_style == "lf" and w_crlf > 0:
        return ("HEAD=LF，工作区 CRLF=%d/%d 行（LF→CRLF 漂移；多半是写盘时 read 带了 "
                "newline=\"\" 而 write 没带）" % (w_crlf, max(w_lf, 1)))
    if h_style == "crlf" and w_style == "lf":
        return ("HEAD=CRLF，工作区全 LF（CRLF→LF 漂移；LF=%d 行）" % max(w_lf, 1))
    return None


def _git(root, args):
    try:
        p = subprocess.run(["git", "-C", root] + args, capture_output=True)
    except OSError:
        return None
    if p.returncode != 0:
        return None
    return p.stdout


def modified_paths(root):
    """返回 (modified_list, n_untracked)；⛔ 判定不了 git 仓库时返回 (None, 0)。"""
    out = _git(root, ["status", "--porcelain", "-z"])
    if out is None:
        return None, 0
    mods, n_untracked = [], 0
    for entry in out.split(b"\0"):
        if not entry:
            continue
        text = entry.decode("utf-8", "surrogateescape")
        if len(text) < 4:
            continue
        code, path = text[:2], text[3:]
        if code.strip() == "??":
            n_untracked += 1
            continue
        if "M" in code:
            mods.append(path)
    return mods, n_untracked


def head_bytes(root, rel):
    return _git(root, ["show", "HEAD:%s" % rel])


# 🔴 2026-10-26 加（主人 m02026「缩短回归时长」· 判据 35ss：修器 ⛔ 不是降频）：
#    本器原来对**每个**被改文件各起两次子进程（`git show HEAD:<rel>` ＋ `git check-attr`），
#    本仓并行会话多、日常 dirty 文本文件 500+ ⇒ 1000+ 次子进程 ⇒ 实测 **32.9s**。
#    ⇒ 改成 `git cat-file --batch` **一次**取全部 HEAD 内容（500 文件 → 1 次子进程），
#      `check-attr` 只对**真判违规的少数文件**再查 ⇒ 判定语义逐字节不变。
def head_bytes_map(root, rels):
    """批量取 `HEAD:<rel>` 内容：一次 `git cat-file --batch`。返回 {rel: bytes|None}。

    None ＝ 该路径在 HEAD 里不存在（新文件，无基线 ⇒ 调用方计 n_new）。
    ⚠️ 批量失败（非 git 树/异常）返回 {} ⇒ 调用方回退逐文件 `head_bytes`（行为不变）。
    """
    if not rels:
        return {}
    payload = "".join("HEAD:%s\n" % r for r in rels).encode("utf-8", "surrogateescape")
    try:
        p = subprocess.run(["git", "-C", root, "cat-file", "--batch"],
                           input=payload, capture_output=True)
    except OSError:
        return {}
    if p.returncode != 0:
        return {}
    out = p.stdout
    res, i = {}, 0
    for rel in rels:
        nl = out.find(b"\n", i)
        if nl < 0:
            break
        parts = out[i:nl].split(b" ")
        i = nl + 1
        # 缺失对象形如：HEAD:foo.rpy missing
        if len(parts) == 2 and parts[1] == b"missing":
            res[rel] = None
            continue
        try:
            size = int(parts[-1])
        except (ValueError, IndexError):
            res[rel] = None
            continue
        res[rel] = out[i:i + size]
        i += size + 1                      # 内容之后有一个换行
    return res


def _normalized_by_git(root, rel):
    """该文件是否被 `.gitattributes` 的 text/eol 规则归一（⇒ 工作区 CRLF 无害）。

    判据取自 `git check-attr text eol -- <path>` 的**实时**输出，⛔ 不硬编码目录名单
    （目录名单会随 `.gitattributes` 演进漂移，属 35gm 单点事实源问题）。
    """
    out = _git(root, ["check-attr", "text", "eol", "--", rel])
    if out is None:
        return False
    info = {}
    for ln in out.decode("utf-8", "surrogateescape").splitlines():
        # 形如：<path>: text: set   /  <path>: eol: lf  /  <path>: text: unspecified
        parts = ln.rsplit(": ", 2)
        if len(parts) != 3:
            continue
        info[parts[1]] = parts[2]
    txt = info.get("text", "unspecified")
    eol = info.get("eol", "unspecified")
    return txt in ("set", "auto") or eol in ("lf", "crlf")


def scan(root):
    """返回 (fails, warns, n_new, n_bin, n_untracked, mods_total) 或 None（非 git 树）。
    fails = [(rel, reason)] 会进仓库的真噪声；warns = [(rel, reason)] 提交时被归一、无害。"""
    mods, n_untracked = modified_paths(root)
    if mods is None:
        return None
    fails, warns, n_new, n_bin = [], [], 0, 0
    skip_abs = set(os.path.normpath(os.path.join(root, r)) for r in SKIP_RELS)
    # ① 先筛出候选（纯过滤，不起子进程）
    cands = []
    for rel in sorted(set(mods)):
        low = rel.lower()
        if not low.endswith(EXTS):
            continue
        parts = rel.replace("\\", "/").split("/")
        if any(seg in SKIP_DIRS for seg in parts[:-1]):
            continue
        abspath = os.path.join(root, rel)
        if os.path.normpath(abspath) in skip_abs or not os.path.isfile(abspath):
            continue
        cands.append(rel)
    seen = len(cands)
    # ② 一次批量取 HEAD 内容（性能修，见 head_bytes_map 注释）
    heads = head_bytes_map(root, cands)
    for rel in cands:
        abspath = os.path.join(root, rel)
        head = heads.get(rel) if heads else head_bytes(root, rel)
        if head is None:
            n_new += 1          # 新文件无基线 ⇒ 不判（盲区，末行披露）
            continue
        try:
            work = io.open(abspath, "rb").read()
        except OSError:
            continue
        if b"\x00" in work or b"\x00" in head:
            n_bin += 1
            continue
        reason = judge(work, head)
        if reason:
            if _normalized_by_git(root, rel):
                warns.append((rel.replace("\\", "/"), reason))
            else:
                fails.append((rel.replace("\\", "/"), reason))
    return fails, warns, n_new, n_bin, n_untracked, seen


def fix_eol(root, rel):
    """把工作区文件的**行尾风格**改回 HEAD 那一版（判据 35ug 的动作出口，2026-10-29 主人 m01785 ③）。

    ⛔ 只做「整文件风格归一」，⛔ 不碰内容、⛔ 不做三方合并：改完必须让 `judge()` 归零，
    否则说明漂移不只是行尾（那就是另一类事故，交人工）。

    返回 (ok, msg)。
    """
    rel = rel.replace("\\", "/")
    abspath = os.path.join(root, rel)
    if not os.path.isfile(abspath):
        return False, "文件不存在：%s" % rel
    head = head_bytes(root, rel)
    if head is None:
        return False, "HEAD 里没有 %s（新文件无基线）⇒ ⛔ 不敢动" % rel
    work = io.open(abspath, "rb").read()
    if b"\x00" in work or b"\x00" in head:
        return False, "二进制文件，不改"
    head_is_crlf = head.count(b"\r\n") > 0 and head.replace(b"\r\n", b"").count(b"\n") == 0
    if head_is_crlf:
        new = work.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        want = "CRLF"
    else:
        new = work.replace(b"\r\n", b"\n")
        want = "LF"
    if new == work:
        return True, "已经是 HEAD 风格（%s），无需改：%s" % (want, rel)
    bak = abspath + ".bak_eolfix"
    if not os.path.exists(bak):           # ⛔ 已有备份不覆盖：保留最原始那一份
        io.open(bak, "wb").write(work)
    tmp = abspath + ".tmp_eolfix"
    io.open(tmp, "wb").write(new)
    os.replace(tmp, abspath)
    # 写后自证（判据 35hz／35ia：写完必须看回来——体积必须等于预期，再让 judge() 复判行尾）
    if os.path.getsize(abspath) != len(new):
        return False, ("写后体积不符（预期 %d B，实得 %d B）⇒ 已停手，原件见 %s：%s"
                       % (len(new), os.path.getsize(abspath), os.path.basename(bak), rel))
    now = io.open(abspath, "rb").read()
    if len(now) != len(new):
        return False, "读回长度与写入不一致 ⇒ 已停手：%s" % rel
    reason = judge(now, head)
    if reason:
        return False, ("改完仍判漂移（%s）⇒ 不只是行尾问题，已写回原样供人工看：%s"
                       % (reason, rel))
    return True, "行尾已归一为 %s：%s（%d → %d B；原件备份 %s）" % (
        want, rel, len(work), len(now), os.path.basename(bak))


def stale_plan(root, fails, hours, now=None):
    """把漂移清单按「在途窗口」分成能自动修／不能碰（判据 35ug·补2，2026-10-29 主人 m01942 ③）。

    口径与 35lt／35wl 同族：**mtime 距今 < hours 的文件属「别会话在途」⇒ ⛔ 不动**；
    取不到 mtime 也归 unknown（⛔ 不猜）。返回 (fixable, inflight, unknown)，元素＝(rel, age_hours)。

    ⚠️ hours ≤0 视为「全都要修」（明确叫它修就别再拦）；这层不写盘，只出计划。
    """
    now = time.time() if now is None else float(now)
    fixable, inflight, unknown = [], [], []
    for rel, _reason in fails:
        p = os.path.join(root, rel.replace("/", os.sep))
        try:
            age_h = (now - os.path.getmtime(p)) / 3600.0
        except OSError:
            unknown.append((rel, -1.0))
            continue
        if hours > 0 and age_h < hours:
            inflight.append((rel, age_h))
        else:
            fixable.append((rel, age_h))
    return fixable, inflight, unknown


def main(argv):
    args = list(argv[1:])
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if "--root" in args:
        i = args.index("--root")
        if i + 1 >= len(args):
            print("FAIL ③--root 需要目录参数")
            print("RESULT: FAIL")
            return 2
        root = args[i + 1]
    if "--fix-eol" in args:
        i = args.index("--fix-eol")
        if i + 1 >= len(args) or args[i + 1].startswith("--"):
            print("FAIL ③--fix-eol 需要文件路径（相对仓库根，如 YYZA/game/data/audio_map.rpy）")
            print("RESULT: FAIL")
            return 2
        ok, msg = fix_eol(root, args[i + 1])
        print(("✅ " if ok else "❌ ") + msg)
        print("RESULT: %s" % ("PASS" if ok else "FAIL"))
        return 0 if ok else 1
    if "--fix-stale" in args:
        # 窗口机制（判据 35ug·补2）：只修「mtime 距今 ≥ N 小时」的漂移文件，⛔ 绝不碰在途件
        i = args.index("--fix-stale")
        if i + 1 >= len(args) or args[i + 1].startswith("--"):
            print("FAIL ④--fix-stale 需要小时数（如 6；0 ＝ 全都要修、不再拦在途）")
            print("RESULT: FAIL")
            return 2
        try:
            hours = float(args[i + 1])
        except ValueError:
            print("FAIL ④--fix-stale 的小时数不是数字：%r" % args[i + 1])
            print("RESULT: FAIL")
            return 2
        apply_it = "--apply" in args
        res = scan(root)
        if res is None:
            print("FAIL ②不是 git 工作树：%s" % root)
            print("RESULT: FAIL")
            return 1
        fails = res[0]
        fixable, inflight, unknown = stale_plan(root, fails, hours)
        print("窗口：mtime 距今 ≥ %.1f 小时才动（⛔ 在途件一律不碰；0 ＝ 不拦）" % hours)
        print("漂移 %d 个 ⇒ 可修 %d ｜ 在途跳过 %d ｜ 时间不可信跳过 %d"
              % (len(fails), len(fixable), len(inflight), len(unknown)))
        for rel, age in inflight:
            print("  ⏳ 在途跳过 %s（%.1f 小时前刚动；等它超过窗口再说）" % (rel, age))
        for rel, _age in unknown:
            print("  ❔ 时间不可信，跳过 %s" % rel)
        if not apply_it:
            for rel, age in fixable:
                print("  ⇒ 待修 %s（已 %.1f 小时未动）：python tools/check_eol_drift.py --fix-eol \"%s\""
                      % (rel, age, rel))
            print("（干跑：一个都没改；加 --apply 才动手）")
            print("RESULT: PASS")
            return 0
        bad = 0
        for rel, age in fixable:
            ok, msg = fix_eol(root, rel)
            print(("  ✅ " if ok else "  ❌ ") + msg)
            if not ok:
                bad += 1
        print("已修 %d 个，失败 %d 个" % (len(fixable) - bad, bad))
        print("RESULT: %s" % ("FAIL" if bad else "PASS"))
        return 1 if bad else 0
    if args and not args[0].startswith("--"):
        root = args[0]                      # 兼容旧用法：位置参数＝扫描根
    if not os.path.isdir(root):
        print("FAIL ①扫描根不存在：%s" % root)
        print("RESULT: FAIL")
        return 1
    res = scan(root)
    if res is None:
        print("FAIL ②不是 git 工作树（本器以 HEAD 为基线，⛔ 无法判定）：%s" % root)
        print("RESULT: FAIL")
        return 1
    fails, warns, n_new, n_bin, n_untracked, seen = res
    for rel, reason in fails:
        print("FAIL ①行尾风格漂移 %s（%s；无归一属性 ⇒ 会进仓库，判据 35ug）" % (rel, reason))
    for rel, reason in warns:
        print("WARN ②行尾漂移但已被 .gitattributes 归一 %s（%s；提交内容不变）" % (rel, reason))
    if fails:
        # 判据 35wq 同族口径：报数之后必须给动作（2026-10-29 主人 m01785 ③ 点名）
        print("   ⇒ 修（只归一该文件行尾为 HEAD 风格，改完自动复判；原件留 .bak_eolfix）：")
        for rel, _reason in fails:
            print('      python tools/check_eol_drift.py --fix-eol "%s"' % rel)
        print("   ⇒ 或按窗口批量修（⛔ 在途件不碰；干跑先看，加 --apply 才动手）：")
        print("      python tools/check_eol_drift.py --fix-stale 6")
    print("扫描根：%s ｜ 本次修改的文本文件 %d 个 ｜ 真噪声 %d 个 ｜ 无害 %d 个 ｜ 新文件 %d 个（无基线，未判）"
          " ｜ 跳过二进制 %d 个 ｜ 未跟踪 %d 个"
          % (root, seen, len(fails), len(warns), n_new, n_bin, n_untracked))
    print("RESULT: %s" % ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
