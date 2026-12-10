# -*- coding: utf-8 -*-
"""check_persistent_init.py —— `persistent.X` 被数值/容器使用但从未初始化。

为什么是真崩溃：Ren'Py 对**未设置**的 persistent 字段返回 `None`（不抛 AttributeError），
于是 `persistent.foo >= 2` ⇒ `TypeError: '>=' not supported between 'NoneType' and 'int'`；
`len(persistent.foo)` ⇒ `TypeError: object of type 'NoneType' has no len()`；
`persistent.foo[ "k" ]` ⇒ `TypeError: 'NoneType' object is not subscriptable`。
⇒ 新装/旧装（无该键）在走到那一行时**直接报错**，lint 完全看不出。

口径：
  A1  初始化来源：`default persistent.X = ...`（任意 `persistent.X = ...` 也算，
       但仅当它出现在 `init`/`python` 初始化段时才算——本器保守地把所有赋值都算）
  U1  危险用法：`persistent.X` 紧跟比较符 / 算术符 / `len(` / 下标 `[` / `.get(` / `.add(`
  ⇒ X 无任何初始化**且**有危险用法 ⇒ 候选

⛔ 局限：不解析 `getattr(persistent, "x", default)` 形态（那本身是正确写法，跳过）；
      不判 `is None` 守卫（若同文件确实先判空再比较，会误报——须人工 triage）。

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

RE_ASSIGN = re.compile(r"persistent\.([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)")
RE_DANGER = re.compile(
    r"persistent\.([A-Za-z_][A-Za-z0-9_]*)\s*(?:"
    r">=|<=|==|!=|>|<|\+|-)"
    r"|len\s*\(\s*persistent\.([A-Za-z_][A-Za-z0-9_]*)\s*\)"
    r"|persistent\.([A-Za-z_][A-Za-z0-9_]*)\s*\["
    r"|persistent\.([A-Za-z_][A-Za-z0-9_]*)\s*\.\s*(?:get|add|append|discard|update|items|keys|values)\s*\("
)


def main():
    files = {}
    for dp, dn, fns in os.walk(ROOT):
        for fn in fns:
            if fn.endswith(".rpy"):
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, ROOT).replace("\\", "/")
                try:
                    with io.open(p, encoding="utf-8", errors="replace") as f:
                        files[rel] = f.read().splitlines()
                except Exception:
                    pass

    inited = {}
    danger = {}
    for rel, lines in files.items():
        low = os.path.basename(rel).lower()
        # 探针/截图脚本（_*probe*/_*shot*）会故意造/删 persistent 键，不算产品代码
        if "probe" in low or "shot" in low:
            continue
        for idx, raw in enumerate(lines, 1):
            if raw.lstrip().startswith("#"):
                continue
            code = raw.split("#")[0] if "#" in raw else raw
            for m in RE_ASSIGN.finditer(code):
                inited.setdefault(m.group(1), []).append((rel, idx))
            for m in RE_DANGER.finditer(code):
                fld = next((g for g in m.groups() if g), None)
                if fld:
                    danger.setdefault(fld, []).append((rel, idx, raw.strip()[:110]))

    cands = []
    for fld, uses in danger.items():
        if fld in inited:
            continue
        cands.append((fld, uses))

    print("扫描 .rpy: %d 个文件" % len(files))
    print("persistent 字段: 有赋值 %d 个 / 有危险用法 %d 个" % (len(inited), len(danger)))
    if not cands:
        print("\n=== 候选: 0（所有数值/容器用法的字段都有初始化） ===")
        return 0
    print("\n=== 候选 %d 个字段 ===" % len(cands))
    for fld, uses in cands:
        print("  persistent.%s —— 无初始化但有 %d 处危险用法" % (fld, len(uses)))
        for rel, idx, src in uses[:3]:
            print("        %s:%d  %s" % (rel, idx, src))
        if len(uses) > 3:
            print("        … 另 %d 处" % (len(uses) - 3))
    return 1


if __name__ == "__main__":
    sys.exit(main())
