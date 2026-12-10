# -*- coding: utf-8 -*-
"""
check_registry_commit.py —— 「新建器已提交、登记表却还在工作区」门禁（2026-10-18 立 · 判据 35na）

为什么存在：2026-10-18 提交 `50acc6d5` 时（新建 `tools/check_wb_io_rollback.py` ＋ `tools/ctrl_wb_io_rollback.py`）
**只 `git add` 了这两个新件**，`tools/checkers.json` 的登记改动留在工作区（` M`）⇒
「器已进 git、登记没进」＝半成品，直到下一个会话才发现。
这是收尾三连「**新建 → 登记 → 提交显式路径**」缺第三步的**唯一可机械化形态**。

判据（射程刻意收窄 ⇒ 免疫并行会话噪声；实测当下全仓 `git status` 有 300+ 条在途改动）：
  R1 最近一次提交里若**新增**了 `tools/check_*.py`，而 `tools/checkers.json` 此刻仍是未提交状态
     ⇒ FAIL（登记没跟着提交）。
  R2 最近一次提交新增的 `tools/check_*.py`，若**没在** `checkers.json` 里出现 ⇒ FAIL（登记漏了）。
  · ⛔ 只新增 `ctrl_*.py`／`gen_*.py` 时不判 R1（登记表不一定该变）＝**阴性对照**靠这条成立。

退出码：0＝无此形态（含「本批无新建器 ⇒ 跳过」）｜1＝命中（点名提交号＋路径）｜2＝git 不可用/非仓库（仅提示）。
被测仓库可用 `WB_REPO_UNDER_TEST=<path>` 覆盖（阳性对照 `tools/ctrl_registry_commit.py` 在沙箱 git 里注入四例）。
"""
import io
import json
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))

# ── ⑩ 射程自检锚点（判据 35ny：0 违规 ≠ 扫了 0 个文件）──
# 本器 R1/R2 从 `checkers.json` 的 `checkers` 清单推导；⛔ 但没有任何东西检查
# 「登记表本身是不是完整的」。若 checkers.json 被截断/损坏，R2 的 `miss` 恒空 ⇒
# 本器恒绿但射程萎缩（同族漏检：35ny「依赖某清单的检查器，必须同时验证该清单没被削」）。
# ⇒ 锚点 + 下限是机器可读的读数，也是把「登记表没被截断」变成一行可核对的断言。
ANCHOR_CHECKERS = {
    "check_gate_controls.py":    "元门禁",
    "check_argv_help_guard.py":  "写盘开关族",
    "check_encoding_guard.py":   "编码族",
    "check_write_guard.py":      "写盘族",
    "check_gen_drift.py":        "生成器漂移族",
    "check_lint.py":             "RenPy lint",
}
# 未分类兜底标签（锚点表是 dict 但缺 key／调用方传 set/list 时用）
_ANCHOR_UNLABELED = "未分类"
# 射程下限：登记 `kind=gate` 的条目数当前 84 ⇒ 门槛取 60。
# ⛔ 这是**自检口径**，不是本器 R1/R2 的判定阈值——只用来发现「登记表被截断」。
MIN_CHECKERS = 60


def _label_of(anchors, name):
    """锚点类别标签：非 dict（旧喂法 set/list）或缺 key ⇒ 「未分类」——⛔ 不假装知道。"""
    if isinstance(anchors, dict):
        return anchors.get(name, _ANCHOR_UNLABELED)
    return _ANCHOR_UNLABELED


def self_check(n_checkers, checker_names, is_real_repo, anchors=None,
               min_checkers=None):
    """⑩ 射程自检（判据 35ny：0 违规 ≠ 扫了 0 个文件）。

    ⛔ 纯函数：无 I/O、无 git 调用、无全局副作用 —— 阳性对照
       `ctrl_registry_commit.py` 的白盒直接喂参数测它。
    · `n_checkers`＝登记表 `checkers` 列表长度；`checker_names`＝其 `file` basename 集合。
    · `is_real_repo`＝只对真实仓库侧生效；`WB_REPO_UNDER_TEST` 沙箱侧跳过。
    · `min_checkers` 缺省取模块常量（防被调用方写 0 绕过）。
    返回 (fails, line)：fails 非空 ⇒ 射程被削；line＝机器可读的一行读数。
    """
    if not is_real_repo:
        return [], None
    if anchors is None:
        anchors = ANCHOR_CHECKERS
    if min_checkers is None:
        min_checkers = MIN_CHECKERS
    fails = []
    if n_checkers < min_checkers:
        fails.append("登记表条目数塌到 %d（下限 %d）—— checkers.json 可能被截断"
                     % (n_checkers, min_checkers))
    _lost = [a for a in anchors if a not in checker_names]
    if _lost:
        _tagged = ["%s: %s" % (_label_of(anchors, a), a) for a in sorted(_lost)]
        fails.append("锚点检查器不在登记表 %d 个：%s" % (len(_lost), "、".join(_tagged)))
    line = ("射程自检（判据 35jm 恒绿不可信）：登记 %d（≥%d）｜锚点 %d/%d"
            % (n_checkers, min_checkers,
               len(anchors) - len(_lost), len(anchors)))
    return fails, line


def _git(repo, args):
    return subprocess.run(["git"] + args, cwd=repo, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)


def parse_last_commit(out):
    """返回 (hash, [新增路径…])。"""
    lines = [l for l in out.splitlines() if l.strip()]
    if not lines:
        return None, []
    head = lines[0].strip()
    added = []
    for l in lines[1:]:
        parts = l.split("\t")
        if len(parts) >= 2 and parts[0].strip().startswith("A"):
            added.append(parts[-1].strip())
    return head, added


def is_instrument(path):
    p = path.replace("\\", "/")
    d, b = os.path.dirname(p), os.path.basename(p)
    if d not in ("tools", "./tools", ""):
        return False
    return bool(re.match(r"^(check|ctrl|gen)_[A-Za-z0-9_]+\.py$", b))


def main():
    repo = os.environ.get("WB_REPO_UNDER_TEST") or os.path.dirname(TOOLS)
    try:
        r = _git(repo, ["rev-parse", "--show-toplevel"])
        if r.returncode != 0:
            print("⚠️ 非 git 仓库或 git 不可用（rc=%d）⇒ 仅提示，不判红" % r.returncode)
            return 2
        repo = (r.stdout or "").strip() or repo
        out = _git(repo, ["log", "-1", "--pretty=format:%H", "--name-status"]).stdout
        head, added = parse_last_commit(out)
    except Exception as e:                                    # noqa: BLE001
        print("⚠️ git 调用失败：%r ⇒ 仅提示，不判红" % (e,))
        return 2

    instr = [p for p in added if is_instrument(p)]
    newcheck = [os.path.basename(p) for p in instr if os.path.basename(p).startswith("check_")]

    # ── ⑩ 射程自检（判据 35ny：0 违规 ≠ 扫了 0 个文件）── 纯静态，⛔ 本器自身也不能逃。
    # 放在「无新增器 ⇒ 跳过」**之前**：即使本批没有新器，登记表被截断也要红。
    _real_repo = not bool(os.environ.get("WB_REPO_UNDER_TEST"))
    _regpath = os.path.join(repo, "tools", "checkers.json")
    _n_reg, _names = -1, set()
    try:
        _data = json.load(io.open(_regpath, encoding="utf-8"))
        _n_reg = len(_data.get("checkers", []))
        _names = {os.path.basename(e.get("file", "")) for e in _data.get("checkers", [])}
    except Exception as _e:                                     # noqa: BLE001
        pass
    _self_fails, _self_line = self_check(_n_reg, _names, _real_repo)
    print(_self_line or "射程自检：跳过（沙箱 WB_REPO_UNDER_TEST 侧）")
    if _self_fails:
        print("❌ FAIL 射程自检：")
        for p in _self_fails:
            print("   · %s" % p)
        return 1

    print("射程：最近一次提交 %s｜新增器 %d（check_ %d）｜只看 tools/checkers.json ＋ 这些新增器"
          % ((head or "?")[:8], len(instr), len(newcheck)))
    if not instr:
        print("✅ 本批无新建器 ⇒ 本判据不适用（跳过）")
        return 0

    problems = []
    # R1：登记表是否跟着这次提交一起进 git（⛔ 只在新增 check_ 时判）
    if newcheck:
        st = _git(repo, ["status", "--porcelain", "--", "tools/checkers.json"]).stdout.strip()
        if st:
            problems.append("R1 提交 %s 新增了器，但 tools/checkers.json 仍是工作区未提交状态"
                            "（%s）⇒ 登记没跟着提交" % ((head or "?")[:8], st.splitlines()[0].strip()))
    # R2：新增的 check_ 是否出现在登记表
    regpath = os.path.join(repo, "tools", "checkers.json")
    reg = set()
    try:
        data = json.load(io.open(regpath, encoding="utf-8"))
        reg = {os.path.basename(e.get("file", "")) for e in data.get("checkers", [])}
    except Exception as e:                                    # noqa: BLE001
        problems.append("R2 读不到 tools/checkers.json：%r" % (e,))
    miss = sorted(set(newcheck) - reg)
    if miss:
        problems.append("R2 本次新增的器未登记 tools/checkers.json：%s" % "、".join(miss))

    if problems:
        print("❌ FAIL：")
        for p in problems:
            print("   · %s" % p)
        print("   ⇒ 正解＝`git add tools/checkers.json <新增器显式路径…>` 后**同批提交**"
              "（判据 35na：新建 → 登记 → 提交显式路径，缺一即半成品）。")
        return 1
    print("✅ 登记与提交同批（新增 check_ %d 个，全部已在 checkers.json）" % len(newcheck))
    return 0


if __name__ == "__main__":
    sys.exit(main())
