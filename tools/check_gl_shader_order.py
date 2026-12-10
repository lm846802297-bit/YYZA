#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_gl_shader_order.py —— 自定义 GL shader 的「注册名 / 优先级 / 引用」一致性。

背景（判据 35wc，出处＝2026-10-27 读引擎镜像 `renpy/gl2/` 的定标结论）：

1. **同一优先级内按 (priority, name) 字典序排序**，不是按注册顺序
   —— `renpy/gl2/gl2shadercache.py:134` 组成 `(priority, name)` 元组、
   `:257` 对 `parts` 做 `sort()`。
   ⇒ 想「稳居某 stage 的最后一位」，名字必须挑字母序靠后的；同名 stage 混排时
   实际执行序可能与你的意图相反（本项目 `yyza.film` 的 `fragment_450` 恰好独占 450，
   但它若改挂 200 就会排在 `renpy.texture`/`renpy.solid` 之后——那仍是字典序在起作用）。

2. **uniform 未在 shader 源码里出现 ⇒ 静默丢弃**
   —— `renpy/gl2/gl2shader.pyx:202-224` 的 `find_variables` 只认源码行内声明，
   `location >= 0` 才算填入；`gl2shadercache.py:176-193` 的 `u__` 展开只补类型声明。
   （此项本器只做提示，不判定——真正的判定需要解析 shader 正文，见 `--verbose`。）

3. `Transform(shader="nope")` **不报错也不生效**（非 model-based 渲染器直接忽略）
   ⇒ 拼错名字＝「写了但没效果」的头号静默失效。本器把「引用了未注册的 shader 名」
   报成候选，正是为抓这一类。

判定（三种候选，全为 WARN 级，rc=1）：
  A. `shader=` 引用的名字既不在项目注册表、也不在引擎内置表（且不以 `renpy.` 开头）
     ⇒ 极可能是拼写错误，真机上会静默无效。
  B. 项目自定义 shader 与引擎内置 shader 撞同一 `fragment_<N>`/`vertex_<N>` 优先级，
     且内置名在字典序里排在项目名**之后** ⇒ 内置 shader 会叠在项目之后（项目不在末位）。
  C. 项目内两个自定义 shader 撞同一优先级 ⇒ 实际执行序＝字典序，打印出来供核对
     （注册顺序与之不同时额外提示）。

用法：
    python tools/check_gl_shader_order.py            # 默认扫本项目 + SDK 内置表
    python tools/check_gl_shader_order.py --verbose  # 附带列出每个 shader 的优先级
    python tools/check_gl_shader_order.py --game <dir> --engine <_shaders.rpym>

退出码：0＝无候选 ｜ 1＝有候选（WARN 级，登记为 screen）｜ 3＝环境不满足（找不到引擎内置表）
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GAME = ROOT / "YYZA" / "game"
DEFAULT_ENGINE = Path(r"C:\Renpy\renpy-8.5.3-sdk\renpy\common\_shaders.rpym")

# renpy.register_shader("name", ...) —— 抓到左括号后截到匹配的右括号，再在参数里找优先级键
RE_REG = re.compile(r'renpy\.register_shader\(\s*[\'"]([^\'"]+)[\'"]', re.S)
RE_PRIO = re.compile(r'\b(fragment|vertex)_(\d+)\s*=')
# shader="name" / shader='name'
# ⛔ 负向后顾：排除源码字符串里的 `"shader=" + var`（Ren'Py 文本 TAG，不是 shader 引用）
RE_USE = re.compile(r'(?<![\'"])\bshader\s*=\s*[\'"]([^\'"]+)[\'"]')
RE_COMMENT = re.compile(r'^\s*#')

# 判定用：字典序比较直接作用于 (priority, name)


def _strip_comments(text: str) -> str:
    """去掉整行注释（只处理行首 #，避免误伤 shader 源码里的 // 与 #）。"""
    out = []
    for line in text.splitlines():
        out.append("" if RE_COMMENT.match(line) else line)
    return "\n".join(out)


def _balanced(text: str, open_idx: int) -> str:
    """从 `(` 起截到配对的 `)`（只按括号计数，忽略字符串里的括号——够用）。"""
    depth = 0
    in_str = None
    i = open_idx
    while i < len(text):
        ch = text[i]
        if in_str:
            if ch == in_str and text[i - 1] != "\\":
                in_str = None
        elif ch in "\"'":
            in_str = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[open_idx:i + 1]
        i += 1
    return text[open_idx:]


def parse_shaders(path: Path) -> dict:
    """解析一个文件里的 register_shader 调用 ⇒ {name: {kind: [(prio, lineno)]}}。"""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    text = _strip_comments(raw)
    out: dict = {}
    for m in RE_REG.finditer(text):
        name = m.group(1)
        open_idx = text.find("(", m.start())
        args = _balanced(text, open_idx)
        lineno = text.count("\n", 0, m.start()) + 1
        kinds: dict = {}
        for km in RE_PRIO.finditer(args):
            kinds.setdefault(km.group(1), []).append((int(km.group(2)), lineno))
        out[name] = kinds
    return out


def parse_uses(path: Path) -> list:
    """解析 `shader="name"` 引用 ⇒ [(name, lineno)]。"""
    try:
        text = _strip_comments(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return []
    return [
        (m.group(1), text.count("\n", 0, m.start()) + 1)
        for m in RE_USE.finditer(text)
    ]


def collect(game_files, engine_file) -> tuple:
    project: dict = {}
    where: dict = {}
    for p in game_files:
        for name, kinds in parse_shaders(p).items():
            project.setdefault(name, {}).setdefault(p, kinds)
            where.setdefault(name, p)
    engine = parse_shaders(engine_file) if engine_file and engine_file.is_file() else {}
    uses = []
    for p in game_files:
        for name, lineno in parse_uses(p):
            uses.append((name, p, lineno))
    return project, engine, uses, where


def judge(project: dict, engine: dict, uses: list) -> list:
    """返回候选列表 [(code, message)]；空列表＝通过。纯函数，供阳性对照直接调用。"""
    cands = []

    # A. 引用了未注册的名字
    known = set(project) | set(engine)
    for name, path, lineno in uses:
        if name not in known:
            cands.append(("A", f"引用了未注册的 shader 名 `{name}`（{path.name}:{lineno}）"
                                "—— 真机上不会报错，只会静默无效"))

    # 项目 shader 按文件合并成 {name: {kind: set(prio)}}
    proj_prio: dict = {}
    for name, per_file in project.items():
        merged: dict = {}
        for kinds in per_file.values():
            for kind, items in kinds.items():
                merged.setdefault(kind, set()).update(p for p, _ in items)
        proj_prio[name] = merged

    # B. 与引擎内置撞同优先级，且内置名排在其后
    for name, merged in proj_prio.items():
        for kind, prios in merged.items():
            for prio in sorted(prios):
                for ename, ekinds in engine.items():
                    if prio in {p for p, _ in ekinds.get(kind, [])} and ename > name:
                        cands.append((
                            "B",
                            f"`{name}` 的 {kind}_{prio} 与内置 `{ename}` 同优先级，"
                            f"而 `{ename}` 字典序在后 ⇒ 实际执行序是 `{name}` → `{ename}`"
                            f"（{name} 不在末位）",
                        ))

    # C. 项目内两个 shader 撞同优先级
    # ⭐ 人工核对豁免（2026-11-18）：`yyza.film` 与 `yyza.film_edge` 是**互斥**的两套胶片滤镜
    #    （film_grain ／ film_grain_edge 按需二选一，同一画面不会同时挂两者）⇒ 同优先级不构成
    #    实际执行序冲突。⛔ 不是漏检：两者一旦被同一画面同时使用，应从本集合移除。
    ALLOW_SAME_PRIO = {frozenset(("yyza.film", "yyza.film_edge"))}
    names = sorted(proj_prio)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            for kind in ("fragment", "vertex"):
                shared = proj_prio[a].get(kind, set()) & proj_prio[b].get(kind, set())
                for prio in sorted(shared):
                    if frozenset((a, b)) in ALLOW_SAME_PRIO:
                        continue
                    order = sorted([a, b])
                    cands.append((
                        "C",
                        f"`{a}` 与 `{b}` 都注册了 {kind}_{prio} ⇒ 实际执行序按字典序："
                        f"`{order[0]}` → `{order[1]}`（注册顺序不参与排序）",
                    ))
    return cands


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="自定义 GL shader 注册名/优先级/引用一致性检查")
    ap.add_argument("--game", default=str(DEFAULT_GAME), help="游戏目录（.rpy 扫描根）")
    ap.add_argument("--engine", default=str(DEFAULT_ENGINE), help="引擎 _shaders.rpym 路径")
    ap.add_argument("--verbose", action="store_true", help="列出每个 shader 的优先级明细")
    ap.add_argument("--quiet", action="store_true", help="只打结论行")
    args = ap.parse_args(argv)

    game = Path(args.game)
    engine_file = Path(args.engine)

    if not game.is_dir():
        print(f"❌ 游戏目录不存在：{game}")
        return 2
    if not engine_file.is_file():
        print(f"🟡 环境不满足：找不到引擎内置 shader 表 {engine_file}")
        print("   ⇒ 无法比对同优先级内置名（判据 35st：环境不满足不计 FAIL）")
        return 3

    game_files = sorted(game.rglob("*.rpy"))
    project, engine, uses, where = collect(game_files, engine_file)
    engine = parse_shaders(engine_file)
    cands = judge(project, engine, uses)

    if not args.quiet:
        print("=" * 74)
        print("GL shader 注册名 / 优先级 / 引用一致性")
        print("=" * 74)
        print(f"扫描根：{game}")
        print(f"引擎内置表：{engine_file}（{len(engine)} 个内置 shader）")
        print(f".rpy 文件 {len(game_files)} 个 ｜ 项目自定义 shader {len(project)} 个"
              f" ｜ shader= 引用 {len(uses)} 处")
        if args.verbose:
            for name in sorted(project):
                merged: dict = {}
                for kinds in project[name].values():
                    for kind, items in kinds.items():
                        merged.setdefault(kind, set()).update(p for p, _ in items)
                detail = "、".join(
                    f"{k}_{p}" for k in sorted(merged) for p in sorted(merged[k])
                ) or "（未注册任何优先级）"
                print(f"  · {name}  ←  {where[name].relative_to(ROOT) if where[name].is_relative_to(ROOT) else where[name]}"
                      f" ｜ {detail}")
        print("-" * 74)

    if not cands:
        print(f"✅ 未发现候选：项目自定义 shader {len(project)} 个、引用 {len(uses)} 处"
              f"，与引擎内置表（{len(engine)} 个）无同优先级字典序冲突（判据 35wc）")
        return 0

    for code, msg in cands:
        print(f"[WARN·{code}] {msg}")
    print(f"结论：有候选 {len(cands)} 条（WARN 级，须人工复核）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
