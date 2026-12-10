#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/check_gate_needles_drift.py —— 元门禁基线锚点漂移告警器（判据 35lu·补4）。

## 病

`tools/ctrl_gate_common.py` 的 `NEEDLES` 登记表是「会随主器漂移的读数」的**唯一家**
（判据 35lu·补2／35lu·补3：对照器改用 `needle("键")` 取值，⛔ 不许散落字面量）。

但 `check_needle_registry.py` 只保证「读数**只有一处**」，**没有任何机制保证那一处
登记值与归口主器当前输出仍然一致** ⇒ 主器加一条断言 → 登记值过期 →
`ctrl_*` 的 EXPECT 永不命中 → 元门禁 ⑤a 红。

🔴 症状误导：红灯长在**对照侧**，看着像「对照件坏了／门禁坏了」，实际只是
「一个数字过期了」。2026-11-06 已亲历第二次同族事故（38bl 记录）。
⇒ 本器把「过期锚点」从**事后修**变成**提前报**：直接告诉人
「哪个 key 过期了、登记值是什么、主器现在的实测值是什么」。

## 判据（六条）

    ① 射程自检：登记项 ≥ `MIN_NEEDLES`、归口主器 ≥ `MIN_OWNERS`、实际跑起来的主器 ≥ `MIN_OWNERS`
       ——⛔ 0 违规 ≠ 扫了 0 个（判据 35ny 同款纪律）
    ② 形态守恒：每条登记读数的「数字归一形态」必须出现在归口主器当前输出里
       ——抓「主器改了输出格式／改了行名」（⇒ 所有消费方一起失效）
    ③ 数值一致（基线侧）：登记读数**逐字**出现在主器输出里 ⇒ 一致；
       形态一致但数值不同 ⇒ 按方向分流（见下）
    ④ 注入侧分流：形态一致且差异方向是「失败计数上升 ＋ 成功计数下降」⇒ 判为
       「注入侧读数」（它是**注入后**才出现的期望值，正常输出里本就不该有）
       ⇒ 不报漂移，但要求它的归口对照件在位（否则这条期望没人兜底）
    ⑤ 消费可达：每条登记 key 至少被一个 `tools/ctrl_*.py` 以 `needle("键")` 消费
       ——没人消费 ⇒ 死条目（登记了但漂移了也没人知道）
    ⑥ 归口在位：归口主器文件在磁盘上存在 ＋ 登记在 `tools/checkers.json` ＋
       惯例配对件 `ctrl_<去 check_ 前缀同名>.py` 在磁盘上存在

## 判定口径（为什么能分开「基线侧」与「注入侧」）

读数里的数字按「紧邻其前的标签」配对（`PASS=150` ⇒ 标签 `PASS`；`违规 0` ⇒ 标签 `违规`）。
标签分两类：`FAIL／违规／失败／错误` ＝**失败计数**（注入后应当上升）；
`PASS／通过／已标注` ＝**成功计数**（注入后应当下降）。
其它标签（含空标签）＝**方向不明** ⇒ 一律判漂移（宁可吵，不可放过）。

    · 登记值逐字命中主器输出            ⇒ 一致
    · 形态命中 ＋ 差异全是「失败计数↑／成功计数↓」＋ 至少一处失败计数↑
                                          ⇒ 注入侧读数（由对照件实跑兜底）
    · 其它（形态不中／成功计数↑／失败计数↓／方向不明）⇒ 漂移（rc=1）

## 退出码

    0 ＝ 无漂移
    1 ＝ 有漂移（登记值与归口主器实测不一致）
    2 ＝ 扫描面异常（登记表读不到／归口主器大面积跑不起来／射程不足）⇒ ⛔ 不静默通过

## CLI

    python tools/check_gate_needles_drift.py            # 扫真仓库
    python tools/check_gate_needles_drift.py --json     # 机器读数
    python tools/check_gate_needles_drift.py --selftest # 纯内存自证（不碰磁盘）
    python tools/check_gate_needles_drift.py --root R   # 指定根（阳性对照沙箱用）

NOTE: 本器只读——不写任何文件、不改仓库；跑归口主器时**不传任何注入**，
      与 `run_checks.py` 的日常跑法完全一致（六个主器已实测为纯只读）。
"""
import ast
import io
import json
import os
import re
import subprocess
import sys

# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），主器里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

try:  # 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
REGISTRY_REL = "tools/ctrl_gate_common.py"
CHECKERS_REL = "tools/checkers.json"
NEEDLES_NAME = "NEEDLES"

# 射程下限（判据 35ny 同款纪律：0 违规 ≠ 扫了 0 个）
MIN_NEEDLES = 6
MIN_OWNERS = 4

PER_OWNER_TIMEOUT = 180

_DIGIT_RUN = re.compile(r"\d+")
# 标签＝数字前紧邻的一串「非数字」词。先剥掉分隔符（空白/=/:/,/／/｜/- 等），
# 再取尾部一段「字母或中日韩汉字」⇒ `PASS=150`⇒`PASS`；`已标注 73`⇒`已标注`；
# `73／73` 的第二位前面是数字 ⇒ 标签为空（方向不明）。
_SEP_TAIL = re.compile(r"[\s=:：,，、/|｜\-—·＋+]+$")
_LABEL_TAIL = re.compile(r"([A-Za-z一-鿿]+)$")

FAIL_KIND = re.compile(r"FAIL|违规|失败|错误")
PASS_KIND = re.compile(r"PASS|通过|已标注")

# 归口主器「本次跑绿」的判定：登记表里登记的 ok_rc（缺登记时只认 0）
DEFAULT_OK_RC = (0,)


# ─────────────────────────── 纯函数（可被阳性对照白盒喂样本）───────────────────────────
def shape_of(text):
    """数字归一形态：把每段连续数字换成 `#`（⇒ 「汇总: PASS=150 FAIL=0」→「汇总: PASS=# FAIL=#」）。"""
    return _DIGIT_RUN.sub("#", text or "")


def _label_of(prefix):
    """取数字前紧邻的标签（`PASS=150` ⇒ `PASS`；`违规 0` ⇒ `违规`；`73／73` 的第二位 ⇒ 空）。"""
    s = _SEP_TAIL.sub("", prefix or "")
    m = _LABEL_TAIL.search(s)
    return (m.group(1) if m else "")


def number_pairs(text):
    """读数 → `[(标签, 数字)]`（按出现顺序）。"""
    out = []
    for m in _DIGIT_RUN.finditer(text or ""):
        out.append((_label_of(text[:m.start()]), int(m.group(0))))
    return out


def _by_label(pairs):
    d = {}
    for lab, num in pairs:
        d.setdefault(lab, []).append(num)
    return d


def _label_kind(label):
    if FAIL_KIND.search(label or ""):
        return "fail"
    if PASS_KIND.search(label or ""):
        return "pass"
    return "unknown"


def compare_line(registered, line):
    """比较一条登记读数与主器输出里的**某一行**。

    返回 `(verdict, why)`；verdict ∈ `consistent` / `neg_side` / `drift`。

    🔴 方向语义（本器最核心的一处推理，判据 35lu·补4）：
      登记值 `R` 与**实测基线** `L` 比。
      · 「注入侧读数」＝ 对照件**注入后**才该出现的期望值：注入打破一条断言 ⇒
        失败计数 **+1**、成功计数 **−1**（或该断言本就不在成功集里 ⇒ 成功计数不变）。
      · 「基线读数」＝ 主器干净跑就该出现的值 ⇒ 一旦对不上就是**过期**。
      ⇒ 判为注入侧的**充分必要条件**（全满足才算）：
        ① 至少有一处**失败计数**登记值 ＞ 实测值（注入让失败变多）
        ② 每一处失败计数差异都是登记值 ＞ 实测值（不能反向）
        ③ 每一处成功计数差异都是登记值 ＜ 实测值（注入让成功变少，不能反向）
        ④ 成功计数要么「有差异且变少」，要么「登记值里根本没有成功计数字段」
           （后者＝断言本就不在成功集里，注入只加失败）
      ⛔ 宁可吵不可放过：条件不满足 ⇒ 判 drift（报给人看证据），⛔ 不静默放过。
    ⛔ 纯函数：无 I/O、无全局副作用（判据 35vi）。
    """
    rp = _by_label(number_pairs(registered))
    lp = _by_label(number_pairs(line))
    shared = sorted(set(rp) & set(lp))
    if not shared:
        return "drift", "形态命中但没有可比的数字标签"
    diffs = []
    for lab in shared:
        for r, l in zip(rp[lab], lp[lab]):
            if r != l:
                diffs.append((lab, r, l))
    if not diffs:
        return "consistent", "数值全部一致"
    fail_up = False
    pass_down = False
    for lab, r, l in diffs:
        kind = _label_kind(lab)
        if kind == "fail":
            if r > l:
                fail_up = True          # 登记值期望的失败数比实测多 ⇒ 注入侧方向
            else:
                return "drift", "失败计数标签「%s」实测比登记多（登记 %s ＜ 实测 %s）" % (lab, r, l)
        elif kind == "pass":
            if r > l:
                return "drift", "成功计数标签「%s」实测比登记少（登记 %s ＞ 实测 %s）" % (lab, r, l)
            pass_down = True            # 登记值期望的成功数比实测少 ⇒ 注入侧方向
        else:
            return "drift", "标签「%s」方向不明（%s→%s）" % (lab or "(空)", r, l)
    # 条件①：至少一处失败计数上升
    if not fail_up:
        return "drift", "差异里没有「失败计数上升」⇒ 不是注入侧读数，是基线漂移"
    # 条件④：成功计数要么变少，要么登记值里根本没有成功计数字段
    has_pass_label = any(_label_kind(l) == "pass" for l in rp)
    if has_pass_label and not pass_down:
        return "drift", "失败计数上升了，但成功计数没下降 ⇒ 不是注入侧读数，是基线漂移"
    return "neg_side", "差异方向＝失败计数↑／成功计数↓ ⇒ 注入侧读数"


def compare_reading(registered, live_output):
    """把一条登记读数与归口主器的**整段输出**比对。

    返回 `(verdict, why, evidence)`；verdict ∈ `consistent` / `neg_side` / `drift`。
    """
    reg = registered or ""
    live = live_output or ""
    if reg and reg in live:
        return "consistent", "逐字命中主器当前输出", ""
    shape = shape_of(reg)
    cands = [ln for ln in live.splitlines() if shape and shape in shape_of(ln)]
    if not cands:
        return "drift", "形态守恒失败：主器输出里找不到「%s」" % shape, ""
    verdicts = [compare_line(reg, ln) for ln in cands]
    for v, why in verdicts:
        if v == "consistent":
            return "consistent", why, ""
    for v, why in verdicts:
        if v == "neg_side":
            return "neg_side", why, cands[0].strip()[:120]
    return "drift", verdicts[0][1], cands[0].strip()[:120]


def extract_needles_from_src(src):
    """从 `ctrl_gate_common.py` 源码里抽 `NEEDLES` 字典（AST，⛔ 不 import ⇒ 无副作用）。

    返回 `({键: (归口主器, 读数)}, None)` 或 `(None, 原因)`。
    """
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return None, "语法错：%s" % e
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if NEEDLES_NAME not in targets:
            continue
        try:
            val = ast.literal_eval(node.value)
        except Exception as e:
            return None, "NEEDLES 不是字面量（不可静态求值）：%s" % e
        if not isinstance(val, dict):
            return None, "NEEDLES 不是 dict（%s）" % type(val).__name__
        out = {}
        for k, v in val.items():
            if not (isinstance(v, (tuple, list)) and len(v) == 2):
                return None, "登记项 %r 不是 (归口主器, 读数) 二元组" % (k,)
            out[k] = (v[0], v[1])
        return out, None
    return None, "源码里找不到 %s 赋值" % NEEDLES_NAME


def ctrl_for(owner):
    """惯例配对件名（判据：新增对照件一律用 `ctrl_<去 check_ 前缀同名>`）。

    `check_redlines_r257.py` ⇒ `ctrl_redlines_r257.py`（⛔ 别重复加扩展名）。
    """
    stem = os.path.basename(owner)
    if stem.endswith(".py"):
        stem = stem[:-len(".py")]
    if stem.startswith("check_"):
        stem = stem[len("check_"):]
    return "ctrl_" + stem + ".py"


def load_registry(root):
    """读 `tools/checkers.json` → `{file: 条目}`（读不到 ⇒ 空 dict）。"""
    p = os.path.join(root, "tools", "checkers.json")
    try:
        d = json.load(io.open(p, encoding="utf-8"))
    except Exception:
        return {}
    items = d if isinstance(d, list) else d.get("checkers", [])
    out = {}
    for c in items:
        if isinstance(c, dict) and c.get("file"):
            out[c["file"]] = c
    return out


# ─────────────────────────── 自证（纯内存）───────────────────────────
# 🔴 35lu·补3 纪律：本文件里的读数**必须是 `%d` 模板**——
#    `check_needle_registry.py` 扫的是「抄死的读数」（`PASS=<数字>` 字面量），
#    本器的样本若写死数字 ⇒ 会被那个门禁当成「又一处抄写」报候选。
#    ⇒ 样本一律写成模板再 `%` 代入（模板里是 `%d` 不是数字 ⇒ 不命中该门禁）。
def selftest():
    """纯内存自证：八组正反样本，⛔ 不碰磁盘（判据 35vi：纯函数才验得动）。"""
    ok = True
    T_PF = "汇总: PASS=%d FAIL=%d"       # 通用「PASS/FAIL 计数」模板
    T_CP = "内容判据汇总: PASS=%d FAIL=%d"  # 「内容判据汇总」模板
    T_MARK = "已标注 %d／%d 个热点"        # 「已标注」模板
    cases = [
        ("基线一致（逐字命中）",
         T_PF % (150, 0),
         T_PF % (150, 0), "consistent"),
        ("基线一致（同一行的子串）",
         T_CP % (6, 0),
         T_CP % (6, 0) + " ｜ 违规合计=%d ｜ 扫描面 rpy=%d" % (0, 430), "consistent"),
        ("注入侧（失败计数↑ ＋ 成功计数↓）",
         T_PF % (5, 1),
         T_CP % (6, 0) + " ｜ 违规合计=%d" % 0, "neg_side"),
        ("注入侧（只有失败计数标签）",
         "违规 %d" % 1,
         T_MARK % (73, 73) + " ｜ 违规 %d ｜ 待标 %d" % (0, 0), "neg_side"),
        ("基线漂移（成功计数被改大）",
         T_PF % (150, 0),
         T_PF % (151, 0), "drift"),
        ("基线漂移（失败计数被改小）",
         T_PF % (150, 2),
         T_PF % (150, 0), "drift"),
        ("形态不符（行名改了）",
         T_PF % (150, 0),
         "总览: PASS=%d FAIL=%d" % (150, 0), "drift"),
        ("方向不明（空标签变化）",
         T_MARK % (73, 73),
         T_MARK % (73, 74), "drift"),
    ]
    print("── 纯内存自证（%d 组）──" % len(cases))
    for name, reg, live, want in cases:
        got, why, _ev = compare_reading(reg, live)
        good = (got == want)
        ok = ok and good
        print("   %s %-28s ⇒ %s（期望 %s）%s"
              % ("✅" if good else "🔴", name, got, want, ("｜" + why) if not good else ""))
    # 标签配对
    pairs = number_pairs(T_PF % (150, 0))
    good = pairs == [("PASS", 150), ("FAIL", 0)]
    ok = ok and good
    print("   %s 数字标签配对 ⇒ %r" % ("✅" if good else "🔴", pairs))
    # NEEDLES 抽取（纯 AST）
    src = ("NEEDLES = {\n"
           "    \"k.base\": (\"check_x.py\", \"汇总: PASS=%d FAIL=%d\"),\n"
           "}\n" % (1, 0))
    got, err = extract_needles_from_src(src)
    want_needle = {"k.base": ("check_x.py", "汇总: PASS=%d FAIL=%d" % (1, 0))}
    good = (err is None and got == want_needle)
    ok = ok and good
    print("   %s NEEDLES 静态抽取 ⇒ %r %r" % ("✅" if good else "🔴", got, err))
    # 语法错 ⇒ 显式报错（⛔ 不静默当空）
    got, err = extract_needles_from_src("NEEDLES = {\n")
    good = (got is None and err is not None)
    ok = ok and good
    print("   %s 语法错 ⇒ 显式报错 %r" % ("✅" if good else "🔴", err))
    print("SELFTEST %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


# ─────────────────────────── 主流程 ───────────────────────────
def _consumers(root, key):
    """哪些 `tools/ctrl_*.py` 以 `needle("键")` 消费了这条登记（排除本器自己的对照件）。"""
    pat = re.compile(r"needle\(\s*[\"']%s[\"']\s*\)" % re.escape(key))
    hits = []
    tools_dir = os.path.join(root, "tools")
    try:
        names = sorted(os.listdir(tools_dir))
    except OSError:
        return hits
    for n in names:
        if not (n.startswith("ctrl_") and n.endswith(".py")):
            continue
        if n == "ctrl_gate_needles_drift.py":
            continue          # 本器自己的对照件不算消费方（否则自证即恒绿）
        try:
            src = io.open(os.path.join(tools_dir, n), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if pat.search(src):
            hits.append(n)
    return hits


def _run_owner(root, owner):
    """跑一个归口主器（只读、不注入）⇒ `(rc, 输出, 错误说明)`。"""
    path = os.path.join(root, "tools", owner)
    if not os.path.isfile(path):
        return None, "", "归口主器文件不在盘：tools/%s" % owner
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", YYZA_ROOT=root)
    try:
        r = subprocess.run([sys.executable, path], cwd=root, env=env,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=PER_OWNER_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, "", "归口主器超时（>%ds）：tools/%s" % (PER_OWNER_TIMEOUT, owner)
    except OSError as e:
        return None, "", "归口主器跑不起来：%s" % e
    return r.returncode, (r.stdout or "") + (r.stderr or ""), None


def check(root=None):
    """跑一遍 ⇒ `(读数 dict, 问题列表, 警告列表)`。

    `读数` 结构：`{"needles": n, "owners": n, "ran": n, "rows": [...], "verdict": "ok"/"drift"}`。
    ⛔ 纯读：不写任何文件。
    """
    base = os.path.abspath(root or ROOT)
    reg_src_path = os.path.join(base, "tools", "ctrl_gate_common.py")
    try:
        reg_src = io.open(reg_src_path, encoding="utf-8", errors="replace").read()
    except OSError as e:
        return {"verdict": "scan_error", "why": "登记表读不到：%s" % e}
    needles, err = extract_needles_from_src(reg_src)
    if err:
        return {"verdict": "scan_error", "why": err}
    registry = load_registry(base)

    # 归口主器去重
    owners = sorted({v[0] for v in needles.values()})
    outs = {}
    ran_ok = []
    problems = []
    warns = []
    for owner in owners:
        rc, out, err2 = _run_owner(base, owner)
        if err2:
            warns.append(err2)
            continue
        ok_rc = tuple(registry.get(owner, {}).get("ok_rc") or DEFAULT_OK_RC)
        if rc not in ok_rc:
            warns.append("归口主器本次未绿（rc=%s，登记 ok_rc=%s）：tools/%s"
                         % (rc, list(ok_rc), owner))
            continue
        outs[owner] = out
        ran_ok.append(owner)

    rows = []
    drift = []
    for key in sorted(needles):
        owner, reading = needles[key]
        row = {"key": key, "owner": owner, "reading": reading}
        # ⑥ 归口在位
        if owner not in registry:
            row["problem"] = "归口主器未登记进 tools/checkers.json"
        elif owner not in outs:
            row["problem"] = "归口主器本次没跑起来（无法比对）"
        elif owner not in needles and False:
            pass
        else:
            verdict, why, ev = compare_reading(reading, outs[owner])
            row["verdict"] = verdict
            row["why"] = why
            if ev:
                row["evidence"] = ev
            if verdict == "drift":
                row["problem"] = "漂移：%s" % why
        # ⑤ 消费可达
        consumers = _consumers(base, key)
        row["consumers"] = consumers
        if not consumers:
            row["problem"] = row.get("problem", "登记了却无人消费（死条目）")
        # ④ 注入侧 ⇒ 归口对照件必须在位
        if row.get("verdict") == "neg_side":
            cf = ctrl_for(owner)
            if not os.path.isfile(os.path.join(base, "tools", cf)):
                row["problem"] = "注入侧读数，但归口对照件不在盘：tools/%s" % cf
        if row.get("problem"):
            drift.append(row)
        rows.append(row)

    return {
        "verdict": "drift" if drift else "ok",
        "needles": len(needles),
        "owners": len(owners),
        "ran": len(ran_ok),
        "ran_owners": ran_ok,
        "rows": rows,
        "drift": drift,
        "warns": warns,
    }


def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__)
        return 0
    if "--selftest" in args:
        return selftest()

    root = ROOT
    if "--root" in args:
        try:
            root = os.path.abspath(args[args.index("--root") + 1])
        except IndexError:
            print("⛔ --root 后面缺目录")
            return 2

    res = check(root)

    # ① 射程自检（判据 35ny 同款：0 违规 ≠ 扫了 0 个）
    #    🔴 必须**先于任何输出分支**判（含 --json）——否则 JSON 模式会绕开射程判据，
    #    登记表被削到 3 条时会返回 rc=0 的「无漂移」（假绿）。
    range_ok = (res["needles"] >= MIN_NEEDLES
                and res["owners"] >= MIN_OWNERS
                and res["ran"] >= MIN_OWNERS)
    res["range_ok"] = range_ok

    if res.get("verdict") == "scan_error":
        print("❌ 扫描面异常：%s（⛔ 不代表它安全，只代表本器瞎了）" % res.get("why"))
        return 2

    as_json = "--json" in args
    if as_json:
        print(json.dumps({k: res.get(k) for k in
                          ("verdict", "needles", "owners", "ran", "range_ok",
                           "rows", "drift", "warns")},
                         ensure_ascii=False, default=str))
        if not range_ok:
            return 2
        return 1 if res["verdict"] == "drift" else 0

    print("=" * 92)
    print("元门禁基线锚点漂移告警器（判据 35lu·补4）  登记读数 %d 条 ｜ 归口主器 %d 个 ｜ 实跑 %d 个"
          % (res["needles"], res["owners"], res["ran"]))
    print("=" * 92)
    for w in res.get("warns") or []:
        print("⚠️  %s" % w)

    if not range_ok:
        print("❌ 射程自检 FAIL：登记 %d 条（须 ≥%d）／主器 %d 个（须 ≥%d）／实跑 %d 个（须 ≥%d）"
              % (res["needles"], MIN_NEEDLES, res["owners"], MIN_OWNERS,
                 res["ran"], MIN_OWNERS))
        print("   ⇒ 登记表可能被削／归口主器大面积跑不起来 ⇒ ⛔ 不许静默通过")
        return 2

    for row in res["rows"]:
        tag = {"consistent": "✅ 一致", "neg_side": "🟡 注入侧", "drift": "🔴 漂移"}.get(
            row.get("verdict"), "· 未判")
        line = "   %-9s %-34s %-28s %s" % (tag, row["key"], row["owner"], row.get("why", ""))
        print(line)
        if row.get("evidence"):
            print("             └ 实测行：%s" % row["evidence"])
        if row.get("problem"):
            print("             ⛔ %s" % row["problem"])

    if res["drift"]:
        print()
        print("❌ %d 条登记读数已漂移（对照件的 EXPECT 会永不命中 ⇒ 元门禁 ⑤a 红）：" % len(res["drift"]))
        for row in res["drift"]:
            print("   · %s（归口 %s）" % (row["key"], row["owner"]))
        print()
        print("⇒ 修法：改 tools/ctrl_gate_common.py 的 NEEDLES 那一行（⛔ 别改对照件里的现算逻辑）")
        return 1

    print()
    print("✅ 无漂移：%d 条登记读数与归口主器当前输出全部一致" % res["needles"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
