#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阳性对照：备份轮转不可抛门禁 `check_bak_rotate_safe.py`（判据 35dh④／35rd）。

## 为什么样本放在 `tools/_ctrl_samples/` 而不是 `tools/` 下
本门禁的射程是 `tools/*.py` ＋ 根 `*.py`（**非递归**）。样本必须：
  · 能被 `run_control` 用 `files=[...]` 镜像进沙箱（⇒ 必须是仓库里**真实存在**的文件）；
  · 又⛔ 不能落进真仓库的射程（否则阳性样本会让真门禁恒红）。
⇒ 放 `tools/_ctrl_samples/`（子目录、glob 不递归）＝ 两个条件同时满足。
镜像时目标路径改成沙箱根的**相对同形**（`_ctrl_samples/xxx.py`），
再靠 `patch_gate` 给沙箱门禁补一条递归射程，让它扫得到样本。

## 断言链
    基线：`neg`（已 try 轮转 ＋ 原子写 `os.replace(tmp,path)`）⇒ rc=0 ＋「零违规」
          ⇒ 证「合规样本不误报、原子写不被误伤」
    注入：`neg` → `pos`（备份源裸调用，remove 分支 ＋ replace 分支各一处）
          ⇒ rc=1 ＋ 出现「未降级」＋ `os.remove(bak)` ＋ `os.replace(bak)`
          ⇒ 证「两条分支都被抓」

## 已知让步（如实披露，⛔ 不是漏检）
`patch_gate` 把 `MIN_FILES` 由 400 降到 1 —— 沙箱只有 2 个 .py，不降就被射程自检先拦下、
测不到判据本体。射程自检逻辑本身由两道另证守住：
  ① 门禁自带 `--selftest`（阳性 2 处／阴性 0 处）；
  ② 真实仓库读数（739 个 .py ｜ 备份源调用 3 处 ｜ 0 违规）——数字非零即证射程未空转。

## 附带验证的射程盲区（⭐ 本轮实测发现，已写进门禁 docstring）
`MIN_FILES` 只数「文件个数」，不数「备份源调用个数」。若某次重构把这 3 处全删了，
射程自检仍绿（文件数够），但判据已**无对象可检** ⇒ 属 `35jn/35jq` 族「射程里没东西」。
本对照的基线样本**刻意包含 1 处合规备份源调用**，正是为了让「合规但存在」这个态被覆盖。
"""
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ctrl_gate_common import run_control  # noqa: E402

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATE = "check_bak_rotate_safe.py"
NEG_REL = "tools/_ctrl_samples/bak_rotate_neg.py"
POS_REL = "tools/_ctrl_samples/bak_rotate_pos.py"


def _ensure_samples():
    """样本是**本地生成物**（`tools/_*.py` 被 .gitignore 忽略 ⇒ 从未入库）。

    2026-12-10 实测：清理后 `tools/_ctrl_samples/` 不存在 ⇒ 对照 FileNotFoundError。
    ⇒ 直接从门禁自带的 POSITIVE/NEGATIVE 常量落盘（单一事实源，内容变了自动同步），
    ⛔ 不再依赖手工提交的样本。
    """
    import check_bak_rotate_safe as _gate
    here = os.path.dirname(os.path.abspath(__file__))
    d = os.path.join(here, "_ctrl_samples")
    if not os.path.isdir(d):
        os.makedirs(d)
    for rel, content in ((NEG_REL, _gate.NEGATIVE), (POS_REL, _gate.POSITIVE)):
        fp = os.path.normpath(os.path.join(here, "..", rel))
        same = os.path.exists(fp) and io.open(fp, encoding="utf-8").read() == content
        if not same:
            io.open(fp, "w", encoding="utf-8", newline="\n").write(content)
            print("ℹ️  样本缺失/过期 ⇒ 已从门禁常量重建：%s" % rel)


def main():
    _ensure_samples()
    return run_control(
        gate=GATE,
        # 只镜像样本本身（⛔ 不镜像全仓 739 个 .py）
        files=[NEG_REL],
        injections=[{"rel": NEG_REL,
                     "old": open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                              "_ctrl_samples", "bak_rotate_neg.py"),
                                 encoding="utf-8").read(),
                     "new": open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                              "_ctrl_samples", "bak_rotate_pos.py"),
                                 encoding="utf-8").read()}],
        expect=("备份轮转**调用未降级", "os.remove(bak)", "os.replace(bak)"),
        base_rc=0,
        mut_rc=1,
        base_expect=("零违规",),
        # 沙箱只有 2 个 .py ⇒ 下限降到 1；并把样本目录纳入射程
        patch_gate=[
            ("MIN_FILES = 400", "MIN_FILES = 1"),
            # 沙箱里没有 YYZA/game ⇒ 加 .rpy 射程后不会多扫（但显式关掉更稳）
            ('RpyRoot = "YYZA/game"', 'RpyRoot = "__no_such_dir__"'),
            ('pats = [os.path.join(base, "tools", "*.py"), os.path.join(base, "*.py")]',
             'pats = [os.path.join(base, "tools", "*.py"), os.path.join(base, "*.py"),\n'
             '                    os.path.join(base, "tools", "_ctrl_samples", "*.py")]'),
        ],
        note="样本镜像自 tools/_ctrl_samples/；MIN_FILES 降为 1 并补递归射程（已知让步见 docstring）",
    )


if __name__ == "__main__":
    sys.exit(main())
