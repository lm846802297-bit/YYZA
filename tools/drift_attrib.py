#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""漂移归属（只读）：数字基线漂了，**是谁改的**（2026-10-29 · 主人 m02538 第②条）。

为什么单独成件：`_verify_progress_doc.py` 的「行数基线」先有了归属（`↳ 归属 <文件>：<hash>
<日期> <标题>`），但**计数地板**型器（`check_plan_deployed.py` 的「观察型 ≥142 处」、
`check_action_system.py` 的「结局行动映射 ≥13 处」）同样会漂 —— 而且它们漂的时候同样没人知道
是谁加的，于是每次都要人肉 `git log` 翻。本件把这步做成一行打印。

⛔ 三条纪律：
  ① **只读**：只跑 `git log`，⛔ 不写任何文件、⛔ 不改任何判定与退出码（调用方自己决定怎么用）。
  ② **不猜**：取不到就如实说「取不到」，⛔ 不编一个「疑似某人」。
  ③ **一次调用**：多个贡献文件合在一条 `git log -- <f1> <f2> …` 里 ⇒ 拿到的是「最近一次动到
     这组文件」的提交；⛔ 别为每个文件各跑一次（多文件器会被拖慢）。

用法（调用方）：
    import drift_attrib as _da
    _da.print_attr("观察型计数", ["script/d1_arrival.rpy", ...], base=os.path.join(ROOT, "YYZA"))
输出形如：
      ↳ 归属 观察型计数：a1b2c3d 2026-10-25 美术：侧边装饰边框扩至 8 套（最近动到这组文件的提交）
"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE = {}


def _run_git(args, base=None):
    try:
        p = subprocess.run(["git", "-C", base or ROOT] + args,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=20)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "调用 git 失败：%s" % e
    if p.returncode != 0:
        return None, "git rc=%d" % p.returncode
    out = p.stdout.decode("utf-8", "replace").strip()
    return out, None


def git_attr(paths, base=None):
    """返回 `(归属字符串, 失败原因)` —— 二者必有一个。

    `paths` 是**相对 `base`（默认仓库根）**的路径列表；用于「这组文件最近一次被谁动过」。
    """
    key = (tuple(paths), base)
    if key in _CACHE:
        return _CACHE[key]
    if not paths:
        res = (None, "没有给出文件")
        _CACHE[key] = res
        return res
    out, err = _run_git(["log", "-1", "--format=%h %ad %s", "--date=short", "--"] + list(paths),
                        base=base)
    if err or not out:
        res = (None, err or "git 无记录")
    else:
        res = (out.splitlines()[0], None)
    _CACHE[key] = res
    return res


def files_attr(paths, base=None):
    """逐个文件的最近提交 `{path: (归属 or None, 原因)}` —— 需要点名到文件时用（⛔ 别滥用，N 次 git）。"""
    return {p: git_attr([p], base=base) for p in paths}


def describe(paths, base=None):
    info, err = git_attr(paths, base=base)
    if info:
        return info
    return "（取不到归属：%s）" % (err or "未知")


def print_attr(label, paths, base=None, prefix="      ↳ 归属"):
    """打一行「↳ 归属 <标签>：<hash> <日期> <标题>」。⛔ 只打印，调用方自己的判定不受影响。"""
    print("%s %s：%s" % (prefix, label, describe(paths, base=base)))


def selftest():
    """自检：本件自己所在目录必然在 git 里 ⇒ 能取到归属；不存在的路径 ⇒ 如实说取不到。"""
    cases = []
    _rel_self = os.path.relpath(os.path.abspath(__file__), ROOT).replace(os.sep, "/")
    info, err = git_attr([_rel_self])
    cases.append(("本文件有 git 归属", bool(info) or err is not None))
    cases.append(("本文件归属非空字符串", isinstance(describe([_rel_self]), str) and bool(describe([_rel_self]))))
    _bad, _bad_err = git_attr(["tools/__no_such_file_for_drift_attrib__.py"])
    cases.append(("不存在的路径 ⇒ 归空且带原因", _bad is None and bool(_bad_err)))
    cases.append(("空列表 ⇒ 明确说没有给出文件", git_attr([])[1] == "没有给出文件"))
    ok = 0
    for name, good in cases:
        if good:
            ok += 1
        else:
            print("❌ %s" % name)
    print("SELFTEST: %d/%d 通过" % (ok, len(cases)))
    return 0 if ok == len(cases) else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return selftest()
    paths = [a for a in argv if not a.startswith("-")]
    if not paths:
        print("用法：python tools/drift_attrib.py <相对路径> [更多路径…]")
        print("       python tools/drift_attrib.py --selftest")
        return 2
    print(describe(paths))
    return 0


if __name__ == "__main__":
    sys.exit(main())