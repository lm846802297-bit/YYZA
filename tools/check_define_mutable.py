# -*- coding: utf-8 -*-
"""check_define_mutable.py —— 找出「define 声明为可变容器（list/dict/set）且运行期被原地修改」的变量。

为什么是真 bug（Ren'Py 语义）：
  - `define X = []` 在 **init 阶段**求值一次，不进入存档；
  - 运行期 `X.append(...)` / `X[k] = v` 改的是**同一个对象**；
  - 存档不保存它 ⇒ 读档后回到「这局开始时」的内容；
  - 更糟：define 的对象在 store 里是**进程级**的，`renpy.utter_restart`/回主菜单
    不重建 ⇒ 上一局 append 的东西会残留在下一局（跨周目污染）。
正确写法是 `default X = []`（每局新建＋进存档）。

判据：
  M1  define NAME = 可变字面量（[] / {} / set() / list() / dict()）或可变构造
  M2  全库出现 NAME.append / .extend / .insert / .remove / .pop / .add /
      .update / .setdefault / .clear / NAME[ ... ] = 这类原地修改
"""
import io, os, re, sys

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

RE_DEFINE = re.compile(r"^\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$")
MUTABLE_LIT = re.compile(r"^\s*(\[|\{|\bdict\(|\blist\(|\bset\()")
MUT_METHODS = ("append", "extend", "insert", "remove", "pop", "add",
               "update", "setdefault", "clear", "discard")
RE_ITEMSET = r"%s\s*\[[^\]]+\]\s*(=|\+=|-=|\*=)"   # 下标赋值
# 2026-11-08 提速（判据 35ss：先修实现、不降频）：M2 原来对**每个可变 define 名**各跑一遍
# 全库「文件×行×2 条正则」⇒ O(名字数 × 总行数)，实测 16.5s / 6700 万次表达式调用。
# 改成**单遍扫描**：每行只剥一次注释，用两条「通用」正则抓出被改动的标识符名，再与 M1 名单求交。
# 判据语义不变（仍是：M1 命中 ∩ M2 命中 = 候选）。
RE_METHOD_CALL = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\.\s*(%s)\s*\(" % "|".join(MUT_METHODS))
RE_ITEMSET_G = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\[[^\]]+\]\s*(=|\+=|-=|\*=)")


def strip_comment(line):
    i = line.find("#")
    return line if i < 0 else line[:i]


def main():
    files = []
    for dp, dn, fns in os.walk(ROOT):
        for fn in fns:
            if fn.endswith(".rpy"):
                files.append(os.path.join(dp, fn))
    files.sort()

    texts = {}
    for p in files:
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        try:
            with io.open(p, encoding="utf-8", errors="replace") as f:
                texts[rel] = f.read().splitlines()
        except Exception:
            continue

    # M1
    mut_defs = {}
    for rel, lines in texts.items():
        for idx, raw in enumerate(lines, 1):
            m = RE_DEFINE.match(strip_comment(raw))
            if not m:
                continue
            name, rhs = m.group(1), m.group(2).strip()
            if MUTABLE_LIT.match(rhs):
                mut_defs.setdefault(name, []).append((rel, idx, raw.strip()))

    # M2 —— 单遍扫描（见文件头 RE_METHOD_CALL 处说明）
    found_by_name = {}
    for rel, lines in texts.items():
        for idx, raw in enumerate(lines, 1):
            code = strip_comment(raw)
            if not code:
                continue
            names = set()
            for m in RE_METHOD_CALL.finditer(code):
                if m.group(2) in MUT_METHODS:
                    names.add(m.group(1))
            for m in RE_ITEMSET_G.finditer(code):
                names.add(m.group(1))
            if not names:
                continue
            for nm in names:
                found_by_name.setdefault(nm, []).append((rel, idx, raw.strip()))

    hits = {}
    for name in mut_defs:
        found = found_by_name.get(name, [])
        if found:
            hits[name] = found

    print("扫描 .rpy: %d 个文件" % len(texts))
    print("define 可变容器: %d 个" % len(mut_defs))
    if not hits:
        print("\n=== 违规: 0（没有 define 容器被原地修改） ===")
        return 0

    print("\n=== 候选 %d 个：define 容器 + 运行期原地修改 ===" % len(hits))
    for name in sorted(hits):
        print("\n[%s]" % name)
        for f, l, s in mut_defs[name]:
            print("   define  %s:%d  %s" % (f, l, s))
        for f, l, s in hits[name][:6]:
            print("   mutate  %s:%d  %s" % (f, l, s))
        if len(hits[name]) > 6:
            print("   ... 共 %d 处" % len(hits[name]))
    return len(hits)


if __name__ == "__main__":
    sys.exit(min(main(), 250))
