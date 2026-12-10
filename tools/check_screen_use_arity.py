# -*- coding: utf-8 -*-
"""check_screen_use_arity.py —— `use SCREEN(...)` 的实参 vs `screen SCREEN(...)` 的形参。

为什么是真崩溃：Ren'Py 的 `use` 按 screen 参数绑参，多传/少传必填 ⇒
`TypeError: ... unexpected keyword argument`，该屏**整屏不渲染**（黑屏/空白），
lint 对跨文件 use 覆盖有限。

口径：
  S1  `screen NAME(params):` → 必填数 / 位置总数 / 是否 **kw / *args
  U1  `use NAME(args)`（可带 `pass`）
  ⇒ 关键字实参名不在形参表且无 **kw ⇒ BAD_KW（多传）
  ⇒ 实参（位置+关键字）覆盖不到必填 ⇒ MISS（少传）
  ⛔ 跳过 `use expression`、`use NAME` 无参形态（无法判定）

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_call_arity import split_args  # 复用顶层逗号切分

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

RE_SCREEN = re.compile(r"^\s*screen\s+([A-Za-z_][A-Za-z0-9_]*)\s*\((.*?)\)\s*:")
RE_SCREEN_NP = re.compile(r"^\s*screen\s+([A-Za-z_][A-Za-z0-9_]*)\s*:")
RE_USE = re.compile(r"^\s*use\s+(?!expression\b)([A-Za-z_][A-Za-z0-9_.]*)")
KWARG_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\s*=(?!=)")

RE_SCREEN_HDR = re.compile(r"^\s*screen\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def balanced_inner(s, open_idx):
    """s[open_idx] == '('，返回配平括号内的子串；不配平返回 None。"""
    if open_idx >= len(s) or s[open_idx] != "(":
        return None
    depth = 0
    quote = None
    i = open_idx
    while i < len(s):
        ch = s[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return s[open_idx + 1:i]
        i += 1
    return None


def parse_screen_params(spec):
    """→ (必填名列表, 全部位置名列表, kwargs?, args?)"""
    required = []
    allpos = []
    kwargs = args_star = False
    for a in split_args(spec or ""):
        a = a.strip()
        if a.startswith("**"):
            kwargs = True; continue
        if a.startswith("*"):
            args_star = True; continue
        name = a.split("=")[0].strip()
        if not name:
            continue
        allpos.append(name)
        if "=" not in a:
            required.append(name)
    return required, allpos, kwargs, args_star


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

    screens = {}
    for rel, lines in files.items():
        for idx, raw in enumerate(lines, 1):
            if raw.lstrip().startswith("#"):
                continue
            mh = RE_SCREEN_HDR.match(raw)
            if mh:
                inner = balanced_inner(raw, mh.end() - 1)
                screens[mh.group(1)] = (parse_screen_params(inner or ""), rel, idx)
                continue
            m = RE_SCREEN_NP.match(raw)
            if m:
                screens.setdefault(m.group(1), (([], [], False, False), rel, idx))

    cands = []
    n_use = n_resolved = 0
    for rel, lines in files.items():
        for idx, raw in enumerate(lines, 1):
            code = raw.split("#")[0] if not raw.lstrip().startswith("#") else ""
            if not re.match(r"^\s*use\s+", code):
                continue
            n_use += 1
            m = RE_USE.match(code)
            if not m:
                continue
            name = m.group(1)
            # 紧跟 '(' ⇒ 取配平内的实参串；否则视为无参
            rest = code[m.end():]
            k = 0
            while k < len(rest) and rest[k] in " \t":
                k += 1
            if k >= len(rest) or rest[k] != "(":
                continue   # 无参 use / expression
            inner = balanced_inner(rest, k)
            if inner is None:
                continue
            if name not in screens:
                continue
            n_resolved += 1
            (req, allpos, kwgp, stararg), srel, sidx = screens[name]
            args = split_args(inner)
            pos_n = 0
            kws = []
            for a in args:
                aa = a.strip()
                if aa.startswith("**"):
                    kws.append("**"); pos_n += 1; continue
                if aa.startswith("*"):
                    pos_n += 1; continue
                if KWARG_RE.match(aa):
                    kws.append(aa.split("=")[0].strip())
                else:
                    pos_n += 1
            if kwgp or stararg:
                # 接受任意：只查必填是否被覆盖（保守：只要传了就算）
                pass
            else:
                bad_kw = [k for k in kws if k not in allpos]
                if bad_kw:
                    cands.append(("BAD_KW", rel, idx, name, "未知关键字 " + ",".join(bad_kw), raw.strip(), srel, sidx))
                    continue
            covered = set(allpos[:pos_n]) | set(kws)
            missing = [r for r in req if r not in covered]
            if missing:
                cands.append(("MISS", rel, idx, name, "缺必填 " + ",".join(missing), raw.strip(), srel, sidx))

    print("扫描 .rpy: %d 个文件" % len(files))
    print("screen 定义: %d 个（带形参 %d）"
          % (len(screens), sum(1 for v in screens.values() if v[0][1])))
    print("use 行: %d 条，可解析带实参的 %d 条" % (n_use, n_resolved))

    if not cands:
        print("\n=== 候选: 0（use 实参与 screen 形参一致） ===")
        return 0
    print("\n=== 候选 %d 处 ===" % len(cands))
    for tag, rel, idx, name, why, src, srel, sidx in cands:
        print("  [%s] %s:%d  use %s —— %s   ← screen 定义 %s:%d"
              % (tag, rel, idx, name, why, srel, sidx))
        print("        %s" % src)
    return 1


if __name__ == "__main__":
    sys.exit(main())
