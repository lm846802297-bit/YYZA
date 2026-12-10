#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成器／工具脚本的 argv 守卫 —— 拒绝未知参数，⛔ 不静默按正常路径跑。

🔴 为什么要它（判据 36as · 2026-11-01 实证）：
    实测 `python tools/gen_bg_stock_index.py --help` **没有打印任何用法**，
    它把这个未知参数当成「没传参数」⇒ 直接走了**正常生成路径并写盘**
    （输出「已写入 …236 行 / 437 个 bg 名」）。
    查用法是只读操作，却产生了未授权写盘 —— 而且这类脚本的产物多为
    **并行会话正在改的上游投影**，一次误写就可能把别人的未提交状态覆盖掉。

根因是形态问题，不是粗心：
    · 手判 `X in sys.argv` 的脚本，只认自己关心的那几个开关，
      其余参数**既不报错也不忽略**，而是自然落进「裸跑」分支；
    · 完全不读 argv 的脚本更彻底 —— 任何参数都被无声吞掉。
    ⇒ 「传了个参数」和「什么都没传」在它们眼里等价，而后者是会写盘的。

用法（改任意生成器只需两行）：
    from argv_guard import guard
    ...
    if __name__ == "__main__":
        guard(("--check",))        # 合法参数白名单；裸跑＝空元组
        sys.exit(main())

带值参数（如 `--doc 开发进度`）：
    guard(("--write",), takes_value=("--doc",))
    ⇒ `--doc` 与其后一个值都算合法；`--doc` 在末尾缺值也算不合法（exit 2）。

设计取舍：
    · `--help` 怎么办：本仓库生成器自带
      `if "--help" in args: print(__doc__); return 0`（判据 35nq：探测不得触发写盘）。
      ⇒ 已有该分支的脚本**允许**把 `--help`／`-h` 放进 `allowed`（放行才不退化）；
      ⛔ **没有该分支的脚本不许放行** —— 那等于重新打开「未知参数被忽略」的坑。
      门禁 `check_gen_argv_guard.py` 校验这一条：白名单含 `--help` ⇒ 源码必须含 `__doc__`。
      用法仍以文件头 docstring 为准。
    · 退出码用 **2**（区别于业务失败 1）：调用方（如 check_gen_drift）
      能把「参数用错」与「生成失败」分开处理。
    · 纯函数式、无 I/O、无全局副作用：可被对照件直接 import 测试。
"""
import sys

__all__ = ["guard", "check"]

_DEFAULT_HINT = ("⛔ 不支持 --help —— 用法见该脚本文件头 docstring"
                 "（历史教训：--help 曾被当成「没传参数」，直接跑正常路径并写盘）")


def check(allowed=(), argv=None, takes_value=()):
    """纯函数：返回 `(unknown, allow)`，⛔ 不打印、不退出。

    `allowed` 是合法参数白名单（可迭代）；`argv` 缺省读 `sys.argv[1:]`。
    `takes_value` 是**带值参数**（如 `--doc 开发进度`）——它本身合法，且
    紧随其后的一个位置参数也合法。`--doc` 落在末尾（缺值）算不合法。
    """
    args = list(sys.argv[1:] if argv is None else argv)
    allow = set(allowed)
    tv = set(takes_value)
    unknown = []
    i = 0
    while i < len(args):
        a = args[i]
        # 🔴 **必须先判 takes_value**：带值参数同时出现在 allowed 与 takes_value 里
        #    （`--doc` 既是合法开关又吃一个值），若先命中 allowed 分支，它的值就会被判未知
        #    —— 真机实测：`--doc 开发进度` 被自己的守卫拒掉。
        if a in tv:
            if i + 1 >= len(args):
                unknown.append(a)      # 带值参数缺值 ⇒ 不合法（⛔ 别静默当裸跑）
                i += 1
            else:
                i += 2                 # 参数 + 它的值
        elif a in allow:
            i += 1
        else:
            unknown.append(a)
            i += 1
    return unknown, allow | tv


def guard(allowed=(), argv=None, who=None, hint=_DEFAULT_HINT, takes_value=()):
    """拒绝未知参数并返回合法参数列表；有未知参数 ⇒ 打印用法到 stderr 并 `SystemExit(2)`。

    🔴 关于 `--help`：本仓库生成器写法不统一，多数自带
    `if "--help" in args: print(__doc__); return 0` 分支（判据 35nq：探测不得触发写盘）。
    ⇒ **允许把这些参数放进 `allowed`**，但只在该脚本**确实有处理分支**时才放 ——
    门禁侧有对应校验（白名单含 `--help` 的脚本必须能在源码里找到 `__doc__`）。
    ⛔ 对没有处理分支的脚本放行 `--help`，等于重新打开「未知参数被忽略」的坑。
    """
    unknown, allow = check(allowed, argv, takes_value)
    if unknown:
        prog = who or sys.argv[0]
        how = " ".join(sorted(allow)) or "（无参数，裸跑即执行）"
        sys.stderr.write(
            "⛔ %s 不接受这些参数：%s\n"
            "   本脚本只接受：%s\n"
            "   %s\n" % (prog, " ".join(unknown), how, hint))
        raise SystemExit(2)
    return list(sys.argv[1:] if argv is None else argv)
