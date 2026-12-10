#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""画架守卫：登记的生成器必须拒收未知参数（判据 36as）。

🔴 为什么它必须存在：
    `python tools/gen_bg_stock_index.py --help` 实测**直接跑正常路径并写盘** ——
    查用法这个只读动作变成了未授权写入（该产物当时正是并行会话的上游投影）。
    这不是一个脚本的偶然，而是形态缺陷：手判 `X in sys.argv` 的脚本只认自己关心的开关，
    其余参数既不错也不拒，自然落进「裸跑＝写盘」分支；完全不读 argv 的更彻底。

判定口径（⚠️ 只认**明确标记**，⛔ 不猜行为形态）：
    登记在 `tools/generators.json` 的生成器，源码里必须出现 `argv_guard`
    （`from argv_guard import guard` ＋ `guard((...))` 那两行）。
    ⛔ 不用「有没有 sys.exit／有没有出现『未知』二字」这类正则猜 ——
      那会把「碰巧写到」判成安全，是典型的假绿（判据 35ve）。

三档：
    · 已守        → 通过
    · 未守且在 `PENDING` 白名单 → 限用（不阻断，汇总只给读数；每条必须写理由）
    · 未守且不在白名单        → **FAIL**（新生成器必须带守卫才能登记）

白名单自带三条反向牙（判据 36ap 同族，⛔ 只加白名单＝洗白红灯后门）：
    ① 过期：已补守卫却还挂在白名单 ⇒ FAIL
    ② 孤儿：白名单里的路径已不在 generators.json ⇒ FAIL
    ③ 幽灵：白名单里的文件已不存在 ⇒ FAIL
    ⇒ 白名单条目数必须**恒等于**当前未守集合，多一条少一条都要报红。

用法：`python tools/check_gen_argv_guard.py`（退出码 0=通过／1=有红）
"""
import ast
import io
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join("tools", "generators.json")
MARK = "argv_guard"      # 源码必须出现的标记（import 或调用）

# ── 限用于（存量待补）─────────────────────────────────────────────────────
# 🔴 2026-11-01 第二批：14 个存量生成器已全部补齐守卫 ⇒ 白名单**清空**。
# ⛔ 白名单一旦空了就必须空着，别再往里塞新条目 —— `judge()` 的过期／孤儿／幽灵三条牙
#    就是为了防止它变成「一直挂着、永远不用改」的洗白后门（判据 36ap）。
# 新登记生成器若暂时补不上，才允许临时加条目，且必须写**为什么现在不补**（≥8 字）。
PENDING = {}


def load_registered():
    """登记表里的生成器路径集合（去重：`gen_art_counts.py` 挂两个产物）。"""
    with io.open(os.path.join(ROOT, REGISTRY), encoding="utf-8") as f:
        reg = json.load(f)
    return {g["gen"] for g in reg["generators"] if isinstance(g, dict) and g.get("gen")}


def guarded_set(paths):
    """已守判定 —— 只认**两种可检查的形态**，⛔ 不猜行为：

    ① 源码含 `argv_guard` 标记（本仓库统一入口，`guard((...))`）
    ② 含 `argparse` **且** 含 `parse_args` —— 引擎级拒绝：`parse_args()` 遇未知参数
       会自己报错并以 2 退出，不需要额外代码。（只 `import argparse` 不调用实现，
       等于没装门，故必须两样都在。）

    ⛔ 别把「有 `--help` 分支」当已守：`gen_doc_map` 就只拦了 `--help`/`-h`，
       其余未知参数照样落进写盘分支（实测在案，已列 PENDING）。
    读不到源码的**不计入**（⇒ 会判未守，⛔ 不静默放行）。
    """
    out = set()
    for p in paths:
        try:
            with io.open(os.path.join(ROOT, p), encoding="utf-8") as f:
                src = f.read()
        except OSError:
            continue
        if MARK in src:
            out.add(p)
        elif "argparse" in src and "parse_args" in src:
            out.add(p)
    return out


def judge(registered, guarded, pending):
    """纯函数：返回 `(fails, line, limited)`。⛔ 无 I/O，对照件直接喂参数测它。

    · `registered`／`guarded`：路径集合。
    · `pending`：`{路径: 理由}`。
    """
    fails = []
    pend = set(pending or ())
    # ① 新增未守：登记了、没守卫、也不在白名单
    fresh = sorted(registered - guarded - pend)
    if fresh:
        fails.append("新增未守 %d 个（登记生成器必须带 `argv_guard`）：%s"
                     % (len(fresh), "、".join(fresh)))
    # ② 过期：已补守卫却仍挂白名单
    stale = sorted(pend & guarded)
    if stale:
        fails.append("白名单过期 %d 条（已带守卫，请从 PENDING 删除）：%s"
                     % (len(stale), "、".join(stale)))
    # ③ 孤儿：白名单指向未登记的脚本
    orphan = sorted(pend - registered)
    if orphan:
        fails.append("白名单孤儿 %d 条（不在 generators.json）：%s"
                     % (len(orphan), "、".join(orphan)))
    limited = sorted((registered & pend) - guarded)
    line = ("守卫射程：登记 %d｜已守 %d｜限用 %d｜新增未守 %d"
            % (len(registered), len(guarded & registered), len(limited), len(fresh)))
    return fails, line, limited


def help_granted_source(paths):
    """放行了 `--help`／`-h` 的脚本源码集合（AST 读 `guard(...)` 的白名单）。

    ⛔ 只看「守卫已装」不够：白名单里加了 `--help` 而脚本**没有** help 分支，
    等于把 `--help` 静默接受、继续跑正常路径 —— 正是 36as 要防的那个坑
    （`gen_doc_map` 只拦 `--help` 却被当安全，就是这么来的）。
    故配套要求：放行 `--help` ⇒ 源码必须含 `__doc__`（真打印用法的那一步）。
    """
    out = set()
    for p in sorted(paths):
        try:
            src = io.open(os.path.join(ROOT, p), encoding="utf-8").read()
        except OSError:
            continue
        if MARK not in src:
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name) and node.func.id == "guard"):
                continue
            if not (node.args and isinstance(node.args[0], (ast.Tuple, ast.List))):
                continue
            vals = [e.value for e in node.args[0].elts if isinstance(e, ast.Constant)]
            if "--help" in vals or "-h" in vals:
                out.add(p)
                break
    return out


def _has_help_branch(tree):
    """AST 判「有 `--help` 条件分支，且该分支体内打印了 `__doc__`」。

    🔴 ⛔ 别退化成「源码里出现 `__doc__` 四个字符」（29ex 家族：在场 ≠ 内容对）：
    一个只在模块 docstring 里提到 `__doc__`、或把它写在别处的脚本，会被那条弱判据放行，
    但 `--help` 照样跑正常路径 ⇒ 假绿。故必须**同时**满足：
      ① 存在 `if ... "--help"/"-h" ...` 的分支；
      ② 该分支 body 里出现 `__doc__`。
    """
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        cond = ast.dump(node.test)
        if "'--help'" not in cond and "'-h'" not in cond:
            continue
        body = ast.dump(ast.Module(body=node.body, type_ignores=[]))
        if "__doc__" in body:
            return True
    return False


def help_branch_fails(paths):
    """放行 `--help` 却没有真 help 分支的脚本列表。

    抽成纯函数是为了能被对照件直接调（白盒两个探针：无分支必红／有分支不得误报）。
    """
    bad = []
    for p in sorted(help_granted_source(paths)):
        try:
            src = io.open(os.path.join(ROOT, p), encoding="utf-8").read()
        except OSError:
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            bad.append(p)          # 解析不了 ⇒ ⛔ 不敢说它合规
            continue
        if not _has_help_branch(tree):
            bad.append(p)
    return bad


def main():
    registered = load_registered()
    guarded = guarded_set(registered | set(PENDING))
    # ③ 幽灵：白名单里的文件不存在（⛔ 不并进 judge：那是纯函数，文件系统不该进去）
    ghost = sorted(p for p in PENDING if not os.path.exists(os.path.join(ROOT, p)))

    fails, line, limited = judge(registered, guarded, PENDING)
    print("=" * 96)
    print("生成器 argv 守卫生效面（判据 36as）")
    print("=" * 96)
    print("  " + line)
    if ghost:
        fails.append("白名单幽灵 %d 条（文件不存在）：%s" % (len(ghost), "、".join(ghost)))
    # ④ 放行 --help ⇒ 必须有真 help 分支（可检查形态：源码含 `__doc__`）
    for p in help_branch_fails(guarded & registered):
        fails.append(
            "放行 --help 但源码没有 help 分支：%s（要么补 `if \"--help\" in args: "
            "print(__doc__); return 0`，要么从 guard 白名单里去掉 --help）" % p)
    if fails:
        print()
        for f in fails:
            print("❌ " + f)
        print()
        print("⇒ 修：生成器里加两行 —— `from argv_guard import guard` ＋ "
              "`guard((\"--check\",))`（裸跑写空元组）。")
        return 1
    if limited:
        # 存量不刷屏（判据 35wh：无事时闭嘴）；但⛔ 不许把「没新增缺口」说成「全覆盖」——
        # 那正是恒绿话术（判据 29ex 家族）。限用数必须出现在结论行里。
        print("  ⚠ 限用 %d 个：这些脚本传未知参数仍会跑正常路径（理由见源码 PENDING）"
              % len(limited))
        print("✅ 无新增缺口（限用 %d 个仍待补 —— ⛔ 这不等于全覆盖）" % len(limited))
    else:
        print("✅ 已登记生成器全部拒收未知参数（守卫标记 `%s` 或 argparse.parse_args）" % MARK)
    return 0


if __name__ == "__main__":
    sys.exit(main())
