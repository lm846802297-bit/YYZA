# -*- coding: utf-8 -*-
"""口头结论普查（判据 35vp 的措辞面）：把「已确认无害／无需处理／不代改」这类**口头结论**
变成可审计的候选清单。

## 为什么要有它

判据 35vp 说「候选清单的复核结论必须落成登记表里的可判字段」。但实际写作时，
这类结论常常只以**措辞**出现在报告里：「已确认无害」「无需处理」「不代改」。
它们有三种性质完全不同的用法：

1. **政策声明**（`不代改` ——「别人在途的文件我不代改」）⇒ 合法且必要，⛔ 不该当成缺陷；
2. **设计性说明**（`无需处理` ——「E6 收据黑屏——设计性」）⇒ 合法；
3. **真悬空结论**（「已确认无害」但没有任何字段／证据）⇒ 正是 35vp 要治的。

⇒ 本器的口径不是「出现这些词就红」，而是：**出现在扫描面里、且不在白名单上的 ⇒ 候选（提示级）**，
由人逐条判「这是政策声明、设计性说明，还是该落字段的悬空结论」。白名单即上面第 1、2 类的登记面。

## 🔴 界线：政策声明 vs 结论性表述（2026-10-28 主人 m00896 ④ 点名写清）

措辞表里的词在正文有两种**相反身份**，旧版只按「词是否出现」判 ⇒ 把①也报成候选：

| | 判据（机器可判） | 例子 | 是否候选 |
| --- | --- | --- | --- |
| ①**政策声明／引用** | 措辞**紧前一个字符**是引号（`「『"'`` `）⇒ 在「讲这条措辞」；或紧前 **24 字符窗口**内出现 `⛔／别／勿／禁／只写／只许／不得／不许／莫` ⇒ 禁的是这个说法 | `⛔ 只写口头「已确认无害」` ／ `⛔ 不代改` | ⛔ 不计候选（只记数 `政策/引用语境 N 处`） |
| ②**结论性表述** | 以上都不成立 ⇒ 对具体对象下判语却无取证字段 | 报告里写 `这一项已确认无害` | ✅ 计入候选，逐条判或补证据落字段 |

边界细节（都配了注入式断言，见 `tools/ctrl_verbal_conclusion.py` 层 H／I）：
- 窗口**只有 24 字符且只看前半行**：⛔ 别扩到整行——「⛔ 不许 X」与「Y 已确认无害」常在同段，
  整行放宽会把真结论一起吃掉；⛔ 也别把窗口开得更小（18 字符内仍要能判成政策，I6 钉住）；
- 措辞**自身含否定字**的（`不代改`）⛔ 别把那个「不」当否定标记 ⇒ 按引号／窗口判（I5）；
- 已知混同：`⛔ 非演出图，无需处理` 这类**设计性说明**会被归到①（窗口里有 ⛔）。
  两者都不该是候选，故不影响结论；差别只在 NOTE 的计数归类，⛔ 别据此当「政策数量」指标。
- 白名单仍是精确匹配（文件＋措辞），⛔ 不是整目录放行（层 C／C2 钉住）。

## 退出码

- `0` 无候选（或只有白名单内的命中）
- `1` 有候选（提示级：⛔ 不是门禁红，逐条判读后进白名单或落字段）
- `2` 射程自检失败（扫描面文件数 < `MIN_FILES`、白名单缺失／坏 ⇒ 判据 35pd「不知道也判红」）
- `3` **强档红**：本批次（`git diff HEAD` ∪ 未跟踪）新增/改动的 `.md` 里出现措辞且未豁免 ⇒ 判据 35vw：⛔ 别靠加白名单绕过（白名单只该装「政策声明／设计性说明」，新写的东西当场改掉或补证据）

末两行前会印 `NOTE: 口头结论普查 …`，供 `run_checks.py` 收进「📝 备注」块（判据 35vs）。

用法：
    python tools/check_verbal_conclusion.py                 # 查全仓
    python tools/check_verbal_conclusion.py --root <DIR>    # 沙箱（阳性对照用）
    python tools/check_verbal_conclusion.py --list          # 只列清单
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE) if os.path.isdir(os.path.join(os.path.dirname(HERE), "YYZA")) else HERE
ALLOW = os.path.join(HERE, "verbal_conclusion_allowlist.json")

# 扫描面（相对 ROOT）：报告／脚本／记忆。⛔ 不扫 .git／_archive*／__pycache__／.trash
SCAN_DIRS = ("docs", "tools", ".workbuddy/memory")
SKIP_DIR_MARKERS = ("_archive", "__pycache__", ".trash", ".git", "_work")
EXTS = (".md", ".py", ".txt")

# 措辞表（判据 35vp 的「口头结论」族）。⛔ 只加「结论性」措辞，别把普通叙述词塞进来。
PHRASES = (
    "已确认无害",
    "已确认无需",
    "已核实无需",
    "无需处理",
    "不用处理",
    "确认不会",
    "不代改",
)

MIN_FILES = 100          # 射程下限（当前实测 ~1480；退化到 <100 说明 glob 或 root 坏了）

# 射程外（判据 35gs 一族：器自己／对照／白名单本身会把措辞表原文写进源码 ⇒ 必假阳）
EXCLUDE_FILES = {
    "tools/check_verbal_conclusion.py",
    "tools/ctrl_verbal_conclusion.py",
    "tools/verbal_conclusion_allowlist.json",
}


def eol_of(text):
    return "\r\n" if "\r\n" in text else "\n"


def iter_files(root):
    for d in SCAN_DIRS:
        base = os.path.join(root, d)
        if not os.path.isdir(base):
            continue
        for wd, dirs, files in os.walk(base):
            dirs[:] = [x for x in dirs
                       if x not in SKIP_DIR_MARKERS
                       and not any(x.startswith(m) for m in ("_archive", "__pycache__"))]
            for f in files:
                if f.endswith(EXTS):
                    yield os.path.join(wd, f)


def load_allow(path=ALLOW):
    """白名单：{"waive": [{"file": "tools/x.py", "phrase": "不代改", "why": "…"}]}

    文件不存在／解析失败 ⇒ 返回 None（由调用方判 rc=2：⛔ 不能静默当「零豁免」，
    那样会把 54 处合法措辞全报成候选，让人以为门禁坏了）。
    """
    if not os.path.exists(path):
        return None
    try:
        with io.open(path, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    if not isinstance(d, dict) or not isinstance(d.get("waive"), list):
        return None
    return d["waive"]


def git_new_md(root):
    """本批次「新增／改动」的 .md 集合（相对 root、正斜杠）。返回 (集合, ok)。

    口径（判据 35vw，2026-10-27 定）：`git diff --name-only HEAD`（已跟踪改动，含暂存）
    ∪ `git ls-files --others --exclude-standard`（未跟踪新文件）。
    ⛔ 不用 mtime 判「新」——并行会话会同时改一批文件，mtime 分不清批次归属。
    取不到 git／不在仓库内 ⇒ ok=False（强档降级为提示级，并在输出里明说，⛔ 不静默）。
    """
    def _run(args):
        try:
            p = subprocess.run(["git", "-C", root] + args, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=60)
        except Exception:
            return None
        if p.returncode != 0:
            return None
        return [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip()]

    a = _run(["diff", "--name-only", "HEAD"])
    b = _run(["ls-files", "--others", "--exclude-standard"])
    if a is None or b is None:
        return set(), False
    rels = {x.replace(chr(92), "/") for x in (a + b)}
    return {x for x in rels if x.lower().endswith(".md")}, True


# ── 政策声明 vs 结论性表述（判据 35vp·补 界线，2026-10-28 主人 m00896 ④ 点名写清）──────────
# 病：措辞表里的词在正文有两种完全相反的身份 ——
#   ①**在讲这个说法**（禁止它／引用它当反例）：「⛔ 只写口头「已确认无害」」「不代改」
#   ②**正在下这个结论**（对具体对象下判语、却没给取证）：报告里写「这个文件已确认无害」
# 旧版只按「词是否出现」判 ⇒ 把 ① 也报成候选（实测假阳性：`tools/_tmp_apply_judges.py:37`
# 那行是把 35vp 的规则原文抄进脚本的 SHORT 字典，却因含「已确认无害」被列入候选）。
# 🔴 界线（只看同一行、只看该措辞**出现位置之前**的窗口）：
#   · **标题**：整行是 `#`~`######` 开头的小节标题 ⇒ 在命名主题（「为什么本会话不代改」），⛔ 不是结论；
#   · **引用**：措辞紧前一个字符是引号／反引号 ⇒ 在谈论措辞本身，⛔ 不是结论；
#   · **否定／禁止**：窗口内出现 ⛔／别／勿／禁／只写／不得／不许／莫 ⇒ 禁的是这个说法；
#   · **制度条目**：措辞前 80 字符内出现 判据／规范／铁律／宪法／口径／禁令 ⇒ 在复述规则；
#   · 其余一律算**结论性表述**（宁可留候选让人判，也别把真结论放走）。
# ⚠️ 窗口只有 24 字符且只看前半行：⛔ 别扩到整行——「⛔ 不许 X」跟「Y 已确认无害」常同段出现，
#   整行放宽会把真结论一起吃掉（本器是**提示级**，宁可多报）。
# 📏 窗口取值有实测依据（2026-10-28 · 主人 m01387 ⑤「24 是拍的」）：对同一批 1568 个文件，
#   `POLICY_WINDOW ∈ {8,12,16,20,24,28,32}` 七个值读数**完全一致**（policy 54／waived 39／候选 0）
#   ⇒ 24 落在**稳定平台**中央、不贴边；到 48 才变形（2 处正文被当政策：policy 54→56、waived 39→37）
#   ⇒ 平台是 [8,32]，24 居中。⛔ 别为了「多抓几处」把窗口拉过 32（实测那会开始吃正文）。
POLICY_WINDOW = 24
QUOTE_BEFORE = ("「", "『", "\"", "'", "`", "（`", "“", "‘")
NEG_BEFORE = ("⛔", "别", "勿", "禁", "只写", "只许", "不得", "不许", "莫", "⛔️")
# 标题行：`#`/`##`/`###`… 开头 ＝ 在**命名主题**（「为什么本会话不代改」讲的是做法本身），
# 不是对某个对象下判语 ⇒ 政策/说明语境。实测 3 处候选里有 2 处是这种小节标题。
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s")
# 制度词：同一行里「判据/规范/铁律/宪法/口径/禁令」出现在措辞之前 ⇒ 这行在复述规则。
# 🔴 必须同时限制**前缀长度**（SYSTEM_PREFIX_MAX）：前缀一长就成了「先引规则、后下结论」的长句，
#   那种必须留成候选（宁可多报）；短前缀才是「规则条目」的形态。
SYSTEM_WORDS = ("判据", "规范", "铁律", "宪法", "口径", "禁令")
SYSTEM_PREFIX_MAX = 80


def is_policy_use(line, phrase, start=0):
    """该行 `start` 起的这处措辞，是「政策声明／引用／制度条目」而不是「结论」吗？（判据 35vp·补）

    纯函数，便于对照注入；⛔ 不做模糊匹配、不看其它行。四条口径（命中任一即 policy）：
    ① 标题行（`^\\s{0,3}#{1,6}\\s`）——在命名主题；
    ② 措辞紧前是引号／反引号——在谈论措辞本身；
    ③ 措辞前 `POLICY_WINDOW` 字符内有否定/禁止标记——禁的是这个说法；
    ④ 措辞前 80 字符内有制度词（判据/规范/铁律/宪法/口径/禁令）——在复述规则条目。
    """
    idx = line.find(phrase, start)
    if idx < 0:
        return False
    if HEADING_RE.match(line):
        return True
    if idx > 0 and line[idx - 1] in QUOTE_BEFORE:
        return True
    head = line[max(0, idx - POLICY_WINDOW):idx]
    if any(m in head for m in NEG_BEFORE):
        return True
    prefix = line[:idx]
    if len(prefix) <= SYSTEM_PREFIX_MAX and any(w in prefix for w in SYSTEM_WORDS):
        return True
    return False


def scan(root, allow):
    """返回 (hits, waived, policy, n_files)，均为 (相对路径, 措辞, 行号) 列表。

    `policy` ＝ 政策声明／引用语境（⛔ 不计候选，只在 NOTE 里报数，便于「射程还在」自证）。
    """
    key = {(w.get("file"), w.get("phrase")) for w in (allow or [])}
    hits, waived, policy, n_files = [], [], [], 0
    for p in iter_files(root):
        n_files += 1
        rel = os.path.relpath(p, root).replace("\\", "/")
        if rel in EXCLUDE_FILES:
            continue
        try:
            text = io.open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for ph in PHRASES:
            if ph not in text:
                continue
            for i, ln in enumerate(text.splitlines(), 1):
                pos = 0
                while True:
                    idx = ln.find(ph, pos)
                    if idx < 0:
                        break
                    pos = idx + len(ph)
                    if is_policy_use(ln, ph, idx):
                        policy.append((rel, ph, i))
                    elif (rel, ph) in key:
                        waived.append((rel, ph, i))
                    else:
                        hits.append((rel, ph, i))
    return hits, waived, policy, n_files


def main():
    ap = argparse.ArgumentParser(description="口头结论普查（判据 35vp 的措辞面）")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--allow", default=ALLOW)
    ap.add_argument("--list", action="store_true", help="只列候选，不打印分组")
    ap.add_argument("--new-from", default="", metavar="FILE", help="测试钩子：从文件逐行读「本批次新增 md」清单，替代 git（沙箱非仓库时用）")
    ap.add_argument("--no-strict-new", action="store_true", help="关闭强档（本批次新增 md 命中只算提示级 rc=1）")
    args = ap.parse_args()

    allow = load_allow(args.allow)
    if allow is None:
        print("⛔ 白名单缺失或解析失败：%s" % args.allow)
        print("   ⇒ 判据 35pd：不知道也判红（⛔ 不能当「零豁免」静默放过）")
        print("RESULT: ENV（射程自检失败）")
        return 2

    hits, waived, policy, n_files = scan(args.root, allow)

    # 强档口径（判据 35vw）：只对**本批次新增/改动**的 md 升级为 rc=3，
    #   老文件仍走提示级 —— 否则「白名单越加越长」会把新写的悬空结论一起吞掉。
    if args.no_strict_new:
        new_md, git_ok = set(), False
    elif args.new_from:
        try:
            with io.open(args.new_from, encoding="utf-8") as _f:
                new_md = set()
            with io.open(args.new_from, encoding="utf-8") as _f:  # 补回 with 体缩进
                for _ln in _f:
                    _ln = _ln.strip()
                    if not _ln:
                        continue
                    # 判据 35kn：⛔ 别用 lstrip("./") 归一化——字符集剥离会吃掉前导点
                    new_md.add(_ln[2:] if _ln.startswith("./") else _ln)
            git_ok = True
        except OSError:
            new_md, git_ok = set(), False
    else:
        new_md, git_ok = git_new_md(args.root)
    strict = [h for h in hits if h[0] in new_md]
    if n_files < MIN_FILES:
        print("⛔ 射程自检失败：只扫到 %d 个文件（下限 %d）⇒ 扫描面坏了，候选清单不可信"
              % (n_files, MIN_FILES))
        print("RESULT: ENV（射程自检失败）")
        return 2

    print("扫描面：%d 个文件（%s）｜白名单 %d 条" % (n_files, "／".join(SCAN_DIRS), len(allow)))
    if args.no_strict_new:
        print("强档：已按 --no-strict-new 关闭（所有命中只算提示级）")
    elif not git_ok:
        print("⚠ 强档降级：取不到 git 变更集（非仓库／git 不可用）⇒ 命中只算提示级，"
              "⛔ 别把「强档没红」当「本批次干净」")
    else:
        print("强档：本批次新增/改动 md %d 个（git diff HEAD ∪ 未跟踪）" % len(new_md))
    if not args.list:
        by_phrase = {}
        for rel, ph, ln in hits:
            by_phrase.setdefault(ph, []).append((rel, ln))
        for ph in PHRASES:
            if by_phrase.get(ph):
                print("  · %s：%d 处" % (ph, len(by_phrase[ph])))
    for rel, ph, ln in hits[:40]:
        print("     候选：%s:%d  「%s」" % (rel, ln, ph))
    if len(hits) > 40:
        print("     … 另有 %d 处（用 --list 看全量）" % (len(hits) - 40))

    print("NOTE: 口头结论普查 %d 个文件｜已豁免 %d 处｜政策/引用语境 %d 处｜候选 %d 处｜强档（本批次新增 md）%d 处"
          % (n_files, len(waived), len(policy), len(hits), len(strict)))
    if strict:
        for rel, ph, ln in strict[:20]:
            print("     强档：%s:%d  「%s」" % (rel, ln, ph))
        if len(strict) > 20:
            print("     … 另有 %d 处（用 --list 看全量）" % (len(strict) - 20))
        print("RESULT: FAIL（强档：本批次新增/改动的 md 里出现口头结论措辞 ⇒ 当场消解："
              "改措辞、或补证据后落字段；⛔ 别加白名单绕过，判据 35vp／35vw）")
        return 3
    if hits:
        print("RESULT: CANDIDATES（提示级：逐条判「政策声明／设计性说明／该落字段」，"
              "⛔ 不是门禁红）")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
