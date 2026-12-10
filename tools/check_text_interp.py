# -*- coding: utf-8 -*-
"""check_text_interp.py —— 玩家面文本 `[变量]` 插值引用了未定义的名字。

为什么是真崩溃：Ren'Py 在 say/文本渲染时求值 `[name]`；name 不存在 ⇒
Text interpolation error（`NameError` 包装），**该句台词渲染失败**，
在真机上表现为对话框报错/黑块，且只有走到那一句才触发（lint 不一定报）。

口径：
  T1  抽出所有字符串字面量（含三引号跨行），找 `[ident]` / `[ident!r]` / `[ident!t]`
        · 只收**纯变量**形态（`[a]`、`[a.b]`）；含空格/运算符的表达式跳过（无法静态判）
        · `[[` 是字面方括号转义 ⇒ 跳过
  D1  已定义名复用 check_cond_undefined 的收集口径（define/default/screen/label/def 形参/
       `$` 赋值/元组解包/for 目标/import as）
  ⇒ ident 不在已定义集合 ⇒ 候选

⛔ 局限：只查第一段（`[a.b]` 查 a）；动态拼接出来的字符串不解析。

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_cond_undefined as base

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

RE_INTERP = re.compile(r"\[([A-Za-z_][A-Za-z0-9_.]*)(?:![a-zA-Z])?\]")

# 玩家面文本上下文（⛔ 只查这些：日志/正则/gui 配置里的 `[..]` 全是误报源）
RE_SAY_BARE = re.compile(r'^\s*"')                      # "台词"
RE_SAY_CHAR = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s+"')  # e "台词"
RE_UI_TEXT = re.compile(                                # text / textbutton / label ...
    r'^\s*(?:text|textbutton|label|tooltip|button_text|nvl_text)\s+"')
RE_REGEXISH = re.compile(r"\\[dDwWsSbB]|[\^$]")
RE_ASSETPATH = re.compile(r'^(?:gui|images|audio|fonts|video)/')


def is_player_text_line(raw, defined):
    if raw.lstrip().startswith("#"):
        return False
    if RE_SAY_BARE.match(raw) or RE_UI_TEXT.match(raw):
        return True
    m = RE_SAY_CHAR.match(raw)
    # ⛔ 只有已定义的 Character 变量才算说话人；`thumb "gui/..."` 这类 style 属性不是台词
    if m and m.group(1) in defined:
        return True
    return False


def extract_strings(lines):
    """逐行状态机抽字符串字面量，返回 [(行号, 内容)]。"""
    out = []
    in_triple = None
    buf = []
    start_line = 0
    for idx, raw in enumerate(lines, 1):
        i = 0
        n = len(raw)
        while i < n:
            if in_triple:
                j = raw.find(in_triple, i)
                if j >= 0:
                    buf.append(raw[i:j])
                    out.append((start_line, "".join(buf)))
                    buf = []
                    in_triple = None
                    i = j + 3
                else:
                    buf.append(raw[i:])
                    break
            else:
                if raw.startswith('"""', i) or raw.startswith("'''", i):
                    in_triple = raw[i:i + 3]
                    start_line = idx
                    buf = []
                    i += 3
                elif raw[i] in ('"', "'"):
                    q = raw[i]
                    j = i + 1
                    chunk = []
                    while j < n:
                        ch = raw[j]
                        if ch == "\\" and j + 1 < n:
                            chunk.append(raw[j:j + 2]); j += 2; continue
                        if ch == q:
                            break
                        chunk.append(ch); j += 1
                    out.append((idx, "".join(chunk)))
                    i = j + 1
                else:
                    i += 1
    if in_triple and buf:
        out.append((start_line, "".join(buf)))
    return out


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

    defined = base.collect_defined(files)

    cands = []
    n_interp = 0
    for rel, lines in files.items():
        for lineno, s in extract_strings(lines):
            # ⛔ 只查玩家面文本行（行号对应 say / screen 文本属性）
            if lineno < 1 or lineno > len(lines):
                continue
            if not is_player_text_line(lines[lineno - 1], defined):
                continue
            if RE_REGEXISH.search(s) or RE_ASSETPATH.match(s.strip()):
                continue
            # `[[` 转义：把 `[[` 先替换掉，避免误抓
            s2 = s.replace("[[", "\x00")
            for m in RE_INTERP.finditer(s2):
                ident = m.group(1).split(".")[0]
                n_interp += 1
                if ident not in defined:
                    cands.append((rel, lineno, m.group(0), ident, s.strip()[:90]))

    print("扫描 .rpy: %d 个文件（已定义名 %d）" % (len(files), len(defined)))
    print("`[变量]` 插值: %d 处" % n_interp)
    if not cands:
        print("\n=== 候选: 0（插值变量均已定义） ===")
        return 0
    print("\n=== 候选 %d 处 ===" % len(cands))
    for rel, lineno, raw, ident, ctx in cands:
        print("  %s:%d  %s   ← %s 未定义" % (rel, lineno, raw, ident))
        print("        %s" % ctx)
    return 1


if __name__ == "__main__":
    sys.exit(main())
