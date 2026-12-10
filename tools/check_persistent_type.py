# -*- coding: utf-8 -*-
"""check_persistent_type.py —— persistent 字段的容器类型与方法调用冲突。

为什么是真崩溃：`persistent.foo = []` 而后 `persistent.foo.add(x)` ⇒
`AttributeError: 'list' object has no attribute 'add'`。这类错**只在走到那行才炸**，
且老存档（字段初值来自旧版本）更容易触发（lint 完全看不出）。

口径：
  A1  赋值形态 → 类型
        `= []` / `= [..]`        ⇒ list
        `= set()` / `= set([..])` ⇒ set
        `= {}` / `= dict()`      ⇒ dict
        `= 0` / `= 0.0` / `= ""` / `= False` / `= True` ⇒ scalar
        `= None` / 其它函数调用   ⇒ unknown（不判）
  M1  方法调用：
        set-only : add / discard
        list-only: append / extend / insert / index / sort
        dict-only: keys / values / items / setdefault
        both     : remove / pop / clear / update / copy
  ⇒ set-only 用在 list/dict/scalar；list-only 用在 set/dict；dict-only 用在 list/set ⇒ CONFLICT

⛔ 局限：只认字面量初始化；`persistent.X = get_default()` 之类记 unknown 不判。
      同一字段多处初始化类型不一致时也会报（INIT_MIX）。

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

RE_PERSIST_FIELD = re.compile(r"persistent\.([A-Za-z_][A-Za-z0-9_]*)")
# 赋值：persistent.X = <rhs>   （也吃 `default persistent.X = ...`）
RE_ASSIGN = re.compile(
    r"persistent\.([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)\s*(.*)$")
# 方法调用：persistent.X.<method>(
RE_METHOD = re.compile(r"persistent\.([A-Za-z_][A-Za-z0-9_]*)\s*\.\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(")

SET_ONLY = {"add", "discard"}
LIST_ONLY = {"append", "extend", "insert", "index", "sort"}
DICT_ONLY = {"keys", "values", "items", "setdefault"}


def classify(rhs):
    r = rhs.strip()
    # 去掉尾注释
    r = r.split("  #")[0].strip()
    if r.startswith("["):
        return "list"
    if re.match(r"set\s*\(", r):
        return "set"
    if r.startswith("{"):
        return "dict"
    if re.match(r"dict\s*\(", r):
        return "dict"
    if re.match(r"list\s*\(", r):
        return "list"
    if r in ("None", "True", "False"):
        return "scalar" if r != "None" else "unknown"
    if re.match(r"[-+]?\d", r) or r.startswith('"') or r.startswith("'"):
        return "scalar"
    return "unknown"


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

    inits = {}   # field -> [(type, rel, line)]
    calls = {}   # field -> [(method, rel, line)]
    for rel, lines in files.items():
        for idx, raw in enumerate(lines, 1):
            if raw.lstrip().startswith("#"):
                continue
            code = raw.split("#")[0]
            for m in RE_ASSIGN.finditer(code):
                fld, rhs = m.group(1), m.group(2)
                t = classify(rhs)
                if t != "unknown":
                    inits.setdefault(fld, []).append((t, rel, idx))
            for m in RE_METHOD.finditer(code):
                calls.setdefault(m.group(1), []).append((m.group(2), rel, idx))

    cands = []
    # 初始化类型前后矛盾
    for fld, lst in inits.items():
        types = {t for t, _, _ in lst}
        if len(types) > 1:
            cands.append(("INIT_MIX", fld, "初始化为多种类型: " + "/".join(sorted(types)), lst))

    # 方法 vs 类型
    for fld, cs in calls.items():
        types = {t for t, _, _ in inits.get(fld, [])}
        if not types or "unknown" in types:
            continue
        bad = None
        for meth, rel, idx in cs:
            if meth in SET_ONLY and types - {"set"}:
                bad = (meth, rel, idx, "set-only 方法用在 " + "/".join(sorted(types)))
                break
            if meth in LIST_ONLY and types - {"list"}:
                bad = (meth, rel, idx, "list-only 方法用在 " + "/".join(sorted(types)))
                break
            if meth in DICT_ONLY and types - {"dict"}:
                bad = (meth, rel, idx, "dict-only 方法用在 " + "/".join(sorted(types)))
                break
        if bad:
            cands.append(("CONFLICT", fld, bad[3], [(bad[0], bad[1], bad[2])]))

    n_fields = len(set(inits) | set(calls))
    print("扫描 .rpy: %d 个文件" % len(files))
    print("persistent 字段: %d 个（有字面量初始化 %d 个、有方法调用 %d 个）"
          % (n_fields, len(inits), len(calls)))
    if not cands:
        print("\n=== 候选: 0（persistent 字段类型与方法调用一致） ===")
        return 0
    print("\n=== 候选 %d 处 ===" % len(cands))
    for tag, fld, why, sites in cands:
        print("  [%s] persistent.%s —— %s" % (tag, fld, why))
        for a, b, c in sites:
            print("        %s:%d  %s" % (b, c, a))
    return 1


if __name__ == "__main__":
    sys.exit(main())
