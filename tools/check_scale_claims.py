#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_scale_claims.py ——「文档里的规模数字是不是量级错」筛查器（C 项 · **screen 非门禁**）

🔴 定位：这是**筛查器（screen）**，不是门禁。rc=1 只代表「有候选，需人工判」，
   ⛔ 不代表工程错了。理由：一个数字是真错还是「专指／历史快照／估值」，
   机器判不了——它只能把「值得看一眼」的行挑出来（同 35km：判据不可达就不能设成门禁）。

【为什么要它】2026-10-29 主人勾选的「C 项·量级错体检」：文档里到处写「全库 N 行 / 合计 M 个」，
   这类数字最贵的错法是**量级错**（多写一位、把「万」写成「千」、把单篇当全库），
   而人工逐份读文档必然漏。⇒ 把口径固定成机器可复跑的筛查。

【命中条件（v2 三条件，三条同时成立才算候选）】
  ① **数字＋量词，且量级过阈值**：
       行 ≥ 5000 ／ 句 ≥ 2000 ／ 个 ≥ 100 ／ 小时 ≥ 24 ／ **万行·万字 ≥ 1**（即 ≥1 万，单独一档）
     支持千分位（`88,219`）、小数（`1.8 万行`）、范围（`35-40 小时` 取大值）。
  ② **同一行须含规模词**（否则它只是在数一个局部东西，不是规模断言）：
       工程规模 ｜ 代码量 ｜ 总行数 ｜ 全库 ｜ 全项目 ｜ 总计 ｜ 合计 ｜ 体量 ｜ 规模 ｜ 总量
  ③ **不在排除面内**（见下）。

【排除面（③）——三层，全部逐条写理由】
  · 路径级（v2 原口径）：路径含 `_archive`／`.bak`；文件名含
    `历史轮次｜会话交接｜汇编裁决书｜项目缺口诊断｜归档`；`开发进度.md`（看板本身是账本）。
  · 目录级（补 · 同「过程/历史类」精神）：`.trash`／`.workbuddy`（每日日志＝过程记录）／
    `.dsh`（skill 说明）／`outputs`／`generated-images`／`artifacts`／`.pytest_cache`／
    `.box-agent-scratch`／`node_modules`／`_archive*`（运行产物归档）。
  · 行级（补）：**变更表／日志行**——以 `|` 开头且行内含 `20YY-MM-DD` 的表格行。
    理由：它们是「某天的变更流水」，里面的行数/个数天然是当时的读数（＝历史快照），
    ⛔ 不是当前规模断言；不排除则「单篇行数／批末统计」会天天报（v2 实测 12 条里就有这类）。

【已知「合规但看起来像命中」的形态】（命中≠错，人工按这六条判）
  1. `脚本/真相圣经/有翼之暗_真相圣经_开发版.md` 的「8790 行」＝**原作引用基线**（L#### 号体系依托它）；
  2. `docs/02_系统设计/鸦DLC_全篇施工图_*.md` 的 5,114／5,685 ＝**单篇行数**；
  3. `docs/02_系统设计/三类AVG玩法扩展方案_*.md` 的「35-40 小时」＝**工时估算**；
  4. `docs/03_质检与审计/P0收口审计_*.md` 的「1.2-1.8 万行」＝**历史快照/目标带**；
  5. `docs/02_系统设计/分支点可插性_逐条重审_*.md` 的「合计 104 个 label」＝**单批统计量**；
  6. **已附当场复现命令**（数字旁边有可自证的 `python -c …` 之类）⇒ 读数可信，合规。

【白名单（v3 补 · 主人 m00625「消噪」）：`tools/scale_claims_allow.json`】
  上面六种形态里**字面必然命中**的那些（尤其③④⑤）会每轮都报 ⇒ 用白名单一次性登记：
    {"file": "<相对路径或后缀>", "contains": "<该行必含的原文片段>", "form": "③", "why": "<一句理由>"}
  · 命中白名单的候选移出候选列表，只在汇总里计 `允许 N 条`；
  · 🔴 **白名单自带失效断言（反「恒绿」）**：某条 `contains` 一次都没匹配到任何候选 ⇒ 报
    `⚠️ 白名单失效`，并**计入 rc=1**（⛔ 不许静默烂掉——文件被改、行被删都会触发，逼人重判）；
  · `--no-allow` 可临时忽略白名单（审计「白名单是不是在掩护真命中」时用）；
  · 🕐 **老化**：每条带 `checked`（判定日期），>30 天未复核 ⇒ 报「白名单超期」
    （`--strict-allow-age` 可把它计入 rc=1）——登记的是「判定当时」读数，放着＝悄悄老化；
  · `--allow-status` 只读白名单点名的文件，毫秒级给出「N 条 · 失效 M · 超期 K」，
    供 `tools/run_checks.py` 的回归尾部软提醒用（⛔ 不扫全仓）。

【射程（v3 扩展 · 主人 m00625 第③条）】
  `.md` ＋ **`.rpy`／`.py`**（脚本 docstring／注释里同样会写规模断言）。
  ⛔ 本器自身与对照、白名单文件按绝对路径排除（它们是夹具，里面**故意**有规模数字）。

用法：
    python tools/check_scale_claims.py                 # 默认＝--list：逐条列候选（人判用）
    python tools/check_scale_claims.py --quiet         # 只打汇总（回归/分诊用）
    python tools/check_scale_claims.py --no-allow      # 忽略白名单（审计白名单用）
    python tools/check_scale_claims.py --allow-status  # 白名单状态（N 条·失效·超期，只读点名文件）
    python tools/check_scale_claims.py --root <路径>   # 换扫描根（⛔ 阳性对照靠它指向夹具目录）
    python tools/check_scale_claims.py --help          # 只读帮助（⛔ 无任何写盘）
退出码：0＝无候选（通过）｜1＝有候选需人工复核（含白名单失效；--strict-allow-age 时含超期）｜2＝没扫到任何可扫文件（射程异常，⛔ 不算通过）

⭐ 射程自检（判据 35ny「rc=0 不等于射程里还有东西」）：扫默认仓库根时若扫到的文件少于
   MIN_FILES，额外打一行 `⚠️ 射程自检` 告警（目录被改名/搬家时本器会恒绿，必须能看见）。
   带 `--root` 指向夹具时不告警（夹具本来就小）。
"""
import io
import os
import re
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_FILES = 100          # 射程自检下限（真实仓库现有 1600+ 个可扫文件）
SCAN_EXTS = (".md", ".rpy", ".py")     # v3：扩到脚本（docstring/注释里也有规模断言）

# 自身与夹具文件：里面**故意**写着规模数字，按绝对路径排除（⛔ 别用白名单，会被失效断言绕过）
SELF_SKIP = ("tools/check_scale_claims.py", "tools/ctrl_scale_claims.py",
             "tools/scale_claims_allow.json")
ALLOW_PATH = os.path.join(ROOT, "tools", "scale_claims_allow.json")
MAX_AGE_DAYS = 30        # 白名单条目复核期限（判据：登记的是「判定当时」读数，放着＝悄悄老化）

# ── ③ 排除面：路径级（v2 原口径）──
SKIP_PATH_MARKS = ("_archive", ".bak")
SKIP_NAME_WORDS = ("历史轮次", "会话交接", "汇编裁决书", "项目缺口诊断", "归档")
SKIP_FILE_RE = re.compile(r"开发进度\.md$")
# v3.1 补：根目录临时作业文件（.tmp_staged.md 等 10 个，2026-10-29 看板编辑遗留
# ⇒ 单日贡献 ~60 条假候选，且临时快照里的旧读数会随真文件改走而变成假失效诱因）
SKIP_PART_PREFIX = (".tmp",)

# ── ③ 排除面：目录级（补 · 过程记录/产物区）──
SKIP_DIRS = {
    ".git", "node_modules", ".trash", ".workbuddy", ".dsh",
    ".pytest_cache", ".box-agent-scratch", "outputs", "generated-images", "artifacts",
}

# ── ② 规模词（长词在前：保证「工程规模」不会被截成「规模」）──
SCALE_WORDS = ("工程规模", "代码量", "总行数", "全库", "全项目", "总计", "合计", "体量", "规模", "总量")
SCALE_RE = re.compile("|".join(SCALE_WORDS))

# ── ① 数字＋量词 ──
NUM = r"(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
NUM_SPAN = r"(?:%s\s*[-–—~～至]\s*%s|%s)" % (NUM, NUM, NUM)   # 支持 35-40 这类区间
RE_WAN = re.compile(NUM_SPAN + r"\s*万\s*(行|字)")            # 万行／万字（阈值＝1 万）
RE_NORM = re.compile(NUM_SPAN + r"\s*(行|句|个|小时)")
THRESH = {"行": 5000, "句": 2000, "个": 100, "小时": 24}
WAN_THRESHOLD = 1.0      # 「万行/万字」≥ 1（= 1 万）

# ── ③ 排除面：行级（变更表/日志行）──
RE_DATE = re.compile(r"20\d\d-\d\d-\d\d")

MAX_HITS_SHOWN = 5       # 一行里命中的数字+量词最多列出几个


def _num(tok):
    """把『88,219』『1.8』这类记号转成 float。"""
    return float(tok.replace(",", "").replace("，", ""))


def scan_hits(line):
    """返回本行所有过阈值的「数字+量词」，形如 [('88,219 行', 88219.0)]。"""
    out = []
    for m in RE_WAN.finditer(line):
        raw = m.group(0).strip()
        vals = [_num(x) for x in re.findall(NUM, raw)]
        if vals and max(vals) >= WAN_THRESHOLD:
            out.append((raw, max(vals) * 10000.0, "万%s" % m.group(1)))
    for m in RE_NORM.finditer(line):
        raw = m.group(0).strip()
        unit = m.group(1)
        vals = [_num(x) for x in re.findall(NUM, raw[: len(raw) - len(unit)])]
        if vals and max(vals) >= THRESH[unit]:
            out.append((raw, max(vals), unit))
    return out


def is_log_row(line):
    """变更表/日志行：表格行（以 | 开头）且行内含 YYYY-MM-DD。"""
    s = line.lstrip()
    return s.startswith("|") and bool(RE_DATE.search(s))


def skip_path(rel):
    """③ 路径级/目录级排除。rel 用 / 分隔的相对路径。"""
    parts = rel.split("/")
    if any(p in SKIP_DIRS or p.startswith("_archive") for p in parts[:-1]):
        return True
    if any(p.startswith(SKIP_PART_PREFIX) for p in parts):
        return True
    if any(mark in rel for mark in SKIP_PATH_MARKS):
        return True
    if SKIP_FILE_RE.search(rel):
        return True
    return any(w in rel for w in SKIP_NAME_WORDS)


def collect_md(root):
    """返回 (可扫文件 rel 列表, 被排除的文件计数)。v3 起射程含 .rpy/.py。"""
    files, skipped = [], 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules")]
        for fn in filenames:
            if not fn.lower().endswith(SCAN_EXTS):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), root).replace("\\", "/")
            if rel in SELF_SKIP or skip_path(rel):
                skipped += 1
            else:
                files.append(rel)
    files.sort()
    return files, skipped


def load_allow(path=None):
    """读白名单；文件不存在 ⇒ 空表（⛔ 不报错：白名单是可选夹具）。"""
    path = path or ALLOW_PATH
    if not os.path.isfile(path):
        return []
    try:
        import json
        data = json.load(io.open(path, encoding="utf-8"))
    except Exception as exc:                     # 白名单坏了必须吵，⛔ 不许静默当空表
        print("⚠️ 白名单解析失败（%s）：%s ⇒ 本次按「无白名单」跑" % (path, exc))
        return []
    return [e for e in data.get("allow", []) if e.get("file") and e.get("contains")]


def _allow_match(entry, cand):
    """白名单条目能否认领该候选：文件后缀匹配 ＋ 该行含 contains。"""
    f = cand["file"]
    want = entry["file"].replace("\\", "/")
    if not (f == want or f.endswith("/" + want) or f.endswith(want)):
        return False
    return entry["contains"] in cand["raw"]


def _age_days(entry):
    """条目判定日距今天数；无 `checked` ⇒ None（＝必须补，按超期处理）。"""
    s = (entry.get("checked") or "").strip()
    if not s:
        return None
    try:
        y, m, d = (int(x) for x in s.split("-")[:3])
        return (date.today() - date(y, m, d)).days
    except Exception:
        return None


def split_aged(allow, max_age_days=MAX_AGE_DAYS):
    """返回超期未复核的条目（含缺 `checked` 的）：白名单登记的是**判定当时**读数，
    放着不复核就等于悄悄老化（主人 m00732 第②条）。"""
    return [e for e in allow if (lambda n: n is None or n > max_age_days)(_age_days(e))]


def allow_status(path=None, max_age_days=MAX_AGE_DAYS):
    """快速自检（⛔ 不扫全仓，只读白名单点名的文件）：返回 (total, stale, aged, oldest)。

    给 `run_checks.py` 的回归尾部用——全仓扫描要几秒，这里只读 38 个文件，毫秒级。
    失效判定＝文件不存在 或 该文件里已找不到 `contains`（行被改/被删都会命中）。
    """
    allow = load_allow(path)
    stale, oldest, oldest_days = [], None, -1
    cache = {}
    for e in allow:
        rel = e["file"].replace("\\", "/")
        if rel not in cache:
            p = os.path.join(ROOT if path is None else os.path.dirname(os.path.dirname(path)), rel)
            try:
                cache[rel] = io.open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                cache[rel] = None
        text = cache[rel]
        if text is None or e["contains"] not in text:
            stale.append(e)
        n = _age_days(e)
        if n is not None and n > oldest_days:
            oldest_days, oldest = n, (e.get("checked"), rel)
    aged = split_aged(allow, max_age_days)
    return len(allow), stale, aged, (oldest_days, oldest)


def scan(root, allow=None):
    """返回 (candidates, n_files, n_skipped, allowed, stale_allow)；candidate = dict。"""
    files, skipped = collect_md(root)
    allow = allow or []
    used = [0] * len(allow)
    cands, allowed = [], []
    for rel in files:
        path = os.path.join(root, rel)
        try:
            text = io.open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            hits = scan_hits(line)
            if not hits:
                continue
            scale = SCALE_RE.search(line)
            if not scale:
                continue
            if is_log_row(line):
                continue
            c = {
                "file": rel,
                "line": i,
                "hits": hits,
                "scale": scale.group(0),
                "frag": line.strip()[:80],
                "raw": line,
            }
            hit_idx = [k for k, e in enumerate(allow) if _allow_match(e, c)]
            if hit_idx:
                for k in hit_idx:
                    used[k] += 1
                c["form"] = allow[hit_idx[0]].get("form", "?")
                allowed.append(c)
            else:
                cands.append(c)
    stale = [allow[k] for k, n in enumerate(used) if n == 0]
    return cands, len(files), skipped, allowed, stale


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0

    # ── 快速白名单自检（供 run_checks.py 回归尾部调用：只读白名单点名的文件，毫秒级）──
    if "--allow-status" in argv:
        max_age = MAX_AGE_DAYS
        for i, a in enumerate(argv):
            if a == "--max-age-days" and i + 1 < len(argv):
                max_age = int(argv[i + 1])
        total, stale, aged, (odays, odesc) = allow_status(None, max_age)
        oldest_txt = ("最早 checked %s（%d 天前）" % (odesc[0], odays)) if odesc else "无 checked 日期"
        print("白名单状态: %d 条 · 失效 %d · 超期 %d（>%d 天）｜%s"
              % (total, len(stale), len(aged), max_age, oldest_txt))
        for e in stale[:5]:
            print("   ⛔ 失效：[%s] %s ← contains「%s」" % (e.get("form", "?"), e["file"],
                                                        e["contains"][:40]))
        for e in aged[:5]:
            n = _age_days(e)
            print("   🕐 超期：[%s] %s（%s）" % (e.get("form", "?"), e["file"],
                                             "缺 checked" if n is None else "%d 天未复核" % n))
        return 1 if stale else 0

    quiet = "--quiet" in argv          # --list 是默认模式，识别但无需分支
    no_allow = "--no-allow" in argv
    strict_age = "--strict-allow-age" in argv
    max_age = MAX_AGE_DAYS
    root = ROOT
    for i, a in enumerate(argv):
        if a == "--root" and i + 1 < len(argv):
            root = os.path.abspath(argv[i + 1])
        elif a.startswith("--root="):
            root = os.path.abspath(a.split("=", 1)[1])
        elif a == "--max-age-days" and i + 1 < len(argv):
            max_age = int(argv[i + 1])

    allow = [] if no_allow else (load_allow() if root == ROOT else [])
    cands, n_files, n_skipped, allowed, stale = scan(root, allow)
    aged = split_aged(allow, max_age)
    total = len(cands) + len(stale) + (len(aged) if strict_age else 0)

    if n_files == 0:
        if not quiet:
            print("=" * 88)
            print("规模断言量级筛查（C 项 · screen）")
            print("=" * 88)
            print("  ⚠️ 没扫到任何可扫文件（扫描根 %s）" % root)
            print("  💡 口径：扫 <root>/**/*(.md|.rpy|.py)；排除归档/备份/过程文档/产物区后为空 "
                  "⇒ 射程异常，⛔ 不算通过")
        print("汇总: 射程为空（0 个文件）")
        return 2

    if not quiet:
        print("=" * 88)
        print("规模断言量级筛查（C 项 · screen · ⛔ 非门禁）")
        print("=" * 88)
        print("  扫描面：%d 个文件（.md/.rpy/.py）｜ 排除 %d 个（归档/备份/过程文档/产物区/自身夹具）"
              % (n_files, n_skipped))
        print("  命中口径：数字+量词（行≥5000·句≥2000·个≥100·小时≥24·万行/万字≥1）"
              "＋ 同行规模词 ＋ 非变更表行")
        if allowed:
            forms = sorted({c.get("form", "?") for c in allowed})
            print("  ↪ 白名单放行 %d 条（形态 %s · 见 tools/scale_claims_allow.json）"
                  % (len(allowed), "/".join(forms)))
        if stale:
            print("  ⚠️ 白名单失效 %d 条（一次都没匹配到候选 ⇒ 文件被改/行被删，须重判后更新白名单）："
                  % len(stale))
            for e in stale:
                print("     [%s] %s ← contains「%s」（%s）"
                      % (e.get("form", "?"), e["file"], e["contains"], e.get("why", "")))
        if aged:
            print("  🕐 白名单超期 %d 条（>%d 天未复核 ⇒ 请按当前实测重判；"
                  "`--strict-allow-age` 可把它计入 rc=1）：" % (len(aged), max_age))
            for e in aged[:8]:
                n = _age_days(e)
                print("     [%s] %s（%s）" % (e.get("form", "?"), e["file"],
                                           "缺 checked 日期" if n is None else "%d 天" % n))
        if cands:
            print("  ⛔ 候选 %d 条（需人工复核是否为『工程规模断言』；⛔ 候选≠失败）" % len(cands))
            for c in cands:
                hits = "、".join(h[0] for h in c["hits"][:MAX_HITS_SHOWN])
                if len(c["hits"]) > MAX_HITS_SHOWN:
                    hits += " 等 %d 处" % len(c["hits"])
                print("     %s:%d | %s | %s | %s"
                      % (c["file"], c["line"], hits, c["scale"], c["frag"]))
            print("  💡 人工判据：先问『它量的是什么』——专指某篇/某批/某基线/某日快照 ⇒ 合规；"
                  "声称全库/全项目/总量 ⇒ 复算；判合规后登记进白名单（下次不再报）。")
        elif not stale:
            print("  ✅ 0 条候选：没有「过阈值数字 ＋ 同行规模词」的规模断言")
        if root == ROOT and n_files < MIN_FILES:
            print("  ⚠️ 射程自检：可扫文件只有 %d 个（下限 %d）⇒ 目录可能被改名/搬家，"
                  "⛔ 别把本次 rc=0 当成『已扫全』（判据 35ny）" % (n_files, MIN_FILES))

    # 汇总行统一形状（run_checks.py 会 grep 它取「失效/超期」读数，⛔ 别改字段名）
    head = "汇总: 候选 %d（白名单放行 %d · 失效 %d · 超期 %d）｜白名单 %d 条｜扫描 %d 个文件" % (
        len(cands), len(allowed), len(stale), len(aged), len(allow), n_files)
    if quiet:
        print(head)
    elif total:
        print(head)
    else:
        print(head.replace("汇总: 候选 0", "汇总: PASS"))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
