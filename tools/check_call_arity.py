# -*- coding: utf-8 -*-
"""check_call_arity.py —— `call label(...)` 的实参个数 vs label 形参的必填个数（运行时 TypeError）。

为什么是真崩溃：Ren'Py 在 `call` 时按 Python 语义绑参；少传必填参数 ⇒
`TypeError: ... missing required positional argument`，整段剧情停住（lint 不一定报）。
本器也顺带报「多传」——多传同样 TypeError。

口径：
  L1  label 定义：`label NAME(a, b=None, *args, **kwargs):`
        · 必填 = 无默认值的位置参个数（*args/**kwargs 存在 ⇒ 接受任意，跳过）
        · 也记录总位置参个数（报「多传」用）
  C1  调用：`call NAME` / `call NAME(a, b)` / 可带 `from _call_x`
        · ⛔ 跳过 `call screen` / `call expression`（动态）
  ⇒ 实参个数 < 必填 ⇒ MISS（少传）；> 位置参总数且无 *args ⇒ EXTRA（多传）

⛔ 局限：动态 `$ renpy.call("NAME", ...)`、`call expression`、条件分支内不同调用
   都不解析；结果须人工 triage。

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

# ⛔ 只认顶格 label 语句：screen 里的 UI displayable（缩进的 label _("…")／label h.who:）不是 label 定义。
RE_LABEL = re.compile(r"^label\s+([A-Za-z_][A-Za-z0-9_.]*)\s*\((.*?)\)\s*:")
RE_LABEL_NOPARAM = re.compile(r"^label\s+([A-Za-z_][A-Za-z0-9_.]*)\s*:")
RE_CALL = re.compile(
    r"^\s*call\s+(?!screen\b)(?!expression\b)([A-Za-z_][A-Za-z0-9_.]*)"
    r"\s*(?:\((.*?)\))?\s*(?:from\s+\S+)?\s*(?:#.*)?$")
# jump 同样支持传参（`jump label(args)`），参数不匹配同样 TypeError
RE_JUMP = re.compile(
    r"^\s*jump\s+(?!expression\b)([A-Za-z_][A-Za-z0-9_.]*)"
    r"\s*(?:\((.*?)\))?\s*(?:#.*)?$")


def split_args(s):
    """按顶层逗号切参数串（忽略括号/字符串内的逗号）。返回 (位置参数串列表, 有*kwargs?)"""
    depth = 0
    quote = None
    cur = []
    out = []
    i = 0
    while i < len(s):
        ch = s[i]
        if quote:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(s):
                cur.append(s[i + 1]); i += 2; continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch; cur.append(ch); i += 1; continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        out.append(tail)
    return [a for a in out if a]


def parse_param_spec(spec):
    """返回 (必填位置参数数, 位置参数总数, 是否接受任意(*args/**kwargs))"""
    if spec is None:
        return 0, 0, False
    args = split_args(spec)
    required = 0
    total_pos = 0
    star = False
    for a in args:
        a = a.strip()
        if a.startswith("**") or a.startswith("*"):
            star = True
            continue
        if not a:
            continue
        total_pos += 1
        if "=" not in a:
            required += 1
    return required, total_pos, star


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

    # 1) label 定义
    labels = {}
    dup = []
    for rel, lines in files.items():
        for idx, raw in enumerate(lines, 1):
            if raw.lstrip().startswith("#"):
                continue
            m = RE_LABEL.match(raw)
            if m:
                name = m.group(1)
                req, tot, star = parse_param_spec(m.group(2))
            else:
                m2 = RE_LABEL_NOPARAM.match(raw)
                if not m2:
                    continue
                name = m2.group(1)
                req, tot, star = 0, 0, False
            if name in labels:
                dup.append((name, rel, idx))
                continue
            labels[name] = (req, tot, star, rel, idx)

    # 2) 调用
    cands = []
    n_call_lines = 0
    n_call_resolved = 0
    for rel, lines in files.items():
        for idx, raw in enumerate(lines, 1):
            code = raw.split("#")[0] if not raw.lstrip().startswith("#") else ""
            if not code.strip():
                continue
            if not re.match(r"^\s*(?:call|jump)\s+", code):
                continue
            n_call_lines += 1
            m = RE_CALL.match(code)
            if not m:
                m = RE_JUMP.match(code)
            if not m:
                continue
            name = m.group(1)
            if name not in labels:
                continue   # 未定义 label 归 check_jump_label_define 管
            n_call_resolved += 1
            req, tot, star, lrel, lidx = labels[name]
            args = split_args(m.group(2) or "")
            # 关键字实参 `x=1` 也算提供（保守：只要传了就算）
            n = len(args)
            if star:
                continue
            if n < req:
                cands.append(("MISS", rel, idx, name, n, req, raw.strip(), lrel, lidx))
            elif n > tot and not star:
                cands.append(("EXTRA", rel, idx, name, n, tot, raw.strip(), lrel, lidx))

    print("扫描 .rpy: %d 个文件" % len(files))
    print("label 定义: %d 个（其中带形参 %d 个）"
          % (len(labels), sum(1 for v in labels.values() if v[1] > 0 or v[0] > 0)))
    print("call/jump 行: %d 条，可解析到已知 label 的 %d 条" % (n_call_lines, n_call_resolved))
    if dup:
        print("\n=== label 重复定义 %d 处（后定义覆盖前者，行为不可预期）===" % len(dup))
        for name, rel, idx in dup:
            print("  %s  %s:%d" % (name, rel, idx))
    if not cands:
        print("\n=== 候选: 0（call 实参与 label 形参个数一致） ===")
        return 1 if dup else 0

    print("\n=== 候选 %d 处（运行时 TypeError）===" % len(cands))
    for tag, rel, idx, name, n, need, src, lrel, lidx in cands:
        print("  [%s] %s:%d  call %s 实参 %d / %s %d   ← 定义 %s:%d"
              % (tag, rel, idx, name, n, "必填" if tag == "MISS" else "位置上限", need, lrel, lidx))
        print("        %s" % src)
    return 1


if __name__ == "__main__":
    sys.exit(main())
