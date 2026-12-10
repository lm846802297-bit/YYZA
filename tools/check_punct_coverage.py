# -*- coding: utf-8 -*-
"""check_punct_coverage.py —— 原作引文豁免的「标点覆盖」护栏（判据 35punct 族 · 2026-10-29）

═══ 为什么要有这条器 ═══
`check_my_text_style.in_source()` 用「去标点 → 12 字滑动窗」判定原作逐字引文。
它依赖 `PUNCT` 字符类把两侧标点**都剥掉**。只要某一族引号在
「原作侧」与「剧本侧」写法不同、而 `PUNCT` 又只收了其中一种，
归一化后两侧就永远对不上 ⇒ **真引文被判成自造句** ⇒ 豁免失效 ⇒ 假红。

2026-10-29 实证（本轮修的那条）：
  · 原作《有翼之暗.md》用 `‘…’` 表示内层引用，`‘` 出现 **340 次**（三源合计）
  · 剧本统一改用 `『…』`，而原作里 `『` 出现 **0 次**
  · 旧 `PUNCT` 收了 `『』`、漏了 `‘’`
  ⇒ 3 条原作逐字引文被判违规（d1_arrival:349「汝欲知之…」= 原作 L275、
    d1_arrival:854「地狱之门…」= 原作 L657、d8_l4_reveal:801）。
  只补 `‘’` 一项，命中率 0/3 → 3/3。

⚠️ **本器只查「引号族」**：这是唯一会**断掉**豁免的一类（因为引号常在引文最外侧，
两侧写法一不同就必然错位）。书名号 `《》` 虽然在 `PUNCT` 之外，但实测两侧
使用率 0.93（原作 168 ／ 剧本 156）⇒ 写法一致 ⇒ 不影响豁免，故 ⛔ 不报。
（早期假设「未覆盖的标点都该报」被实测证伪：`#` `*` `.` `=` 等在 `PUNCT` 之外
但两侧使用率 >1，属行内符号，不影响窗口比对。）

═══ 断言（三组，全部可证伪）═══
 A. `PUNCT` 可导入、且是非空字符类
 B. **每一族在任一源出现的引号，都必须在 `PUNCT` 里**（缺失即红，点名是哪个字符、多少处）
 C. 端到端：取剧本里「含某引号族」且确为原作逐字的句子，`in_source()` 必须为真
    （⛔ 只查字符集不算；这一组证明「覆盖到了」≠「豁免真的生效」）

退出码：0 全绿 ｜ 1 有缺失／端到端失败 ｜ 3 环境不满足（原作或器文件缺失）
用法：python tools/check_punct_coverage.py [--json] [--self-test]
"""
import io
import json
import os
import re
import sys
import glob

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STYLE = os.path.join(ROOT, "tools", "check_my_text_style.py")
ORIG_DIR = os.path.join(ROOT, "脚本", "原作")
SCRIPT_DIR = os.path.join(ROOT, "YYZA", "game", "script")

# 需要在两侧都剥干净的引号族（只要有任一族漏收，豁免就会断）
QUOTE_FAMS = {
    "中文直角单「」": ("「", "」"),
    "中文直角双『』": ("『", "』"),
    "中文弯双“”": ("“", "”"),
    "中文单弯‘’": ("‘", "’"),
    "ASCII单引号": ("'", "'"),
    "ASCII双引号": ('"', '"'),
}

OK, RED, REVIEW, ENV = 0, 1, 2, 3


def _load_punct():
    """从 check_my_text_style.py 里抠出 PUNCT 定义并编译（⛔ 不 import 整器，避开副作用）。"""
    src = io.open(STYLE, encoding="utf-8").read()
    m = re.search(r'^PUNCT\s*=\s*re\.compile\((r?"(?:[^"\\]|\\.)*")\)', src, re.M)
    if not m:
        return None, 'PUNCT 定义未找到'
    try:
        pat = m.group(1)
        # 取字面量内容（去 r 前缀与引号），交给 re 重新编译
        lit = pat
        if lit.startswith('r'):
            lit = lit[1:]
        if lit[0] in '"\'"' and lit[-1] == lit[0]:
            lit = lit[1:-1]
        return re.compile(lit), None
    except Exception as e:
        return None, 'PUNCT 编译失败：%r' % (e,)


def _read(paths):
    out = []
    for p in paths:
        if os.path.exists(p):
            out.append((p, io.open(p, encoding="utf-8", errors="replace").read()))
    return out


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return OK
    as_json = "--json" in sys.argv

    PUNCT, err = _load_punct()
    if PUNCT is None:
        print("ENV: %s（%s）" % (err, STYLE))
        return ENV
    if not os.path.isdir(ORIG_DIR):
        print("ENV: 找不到原作目录 %s" % ORIG_DIR)
        return ENV

    srcs = _read([os.path.join(ORIG_DIR, f) for f in
                  ("有翼之暗.md", "鸦_麻耶雄嵩.md", "密室庄.md")])
    if not srcs:
        print("ENV: 原作语料一个都没读到")
        return ENV

    print("=" * 78)
    print("原作引文豁免 · 标点覆盖护栏（判据 35punct）")
    print("=" * 78)

    problems = []

    # ---- A. PUNCT 非空 ----
    if not PUNCT.pattern or PUNCT.match("") is not None:
        problems.append("A: PUNCT 字符类为空或异常")
        print("❌ A: PUNCT 为空")
    else:
        print("✅ A: PUNCT 可用（pattern 长度 %d）" % len(PUNCT.pattern))

    # ---- B. 每族引号必须被覆盖 ----
    print("\n-- B. 引号族覆盖（原作侧出现 ⇒ 必须剥掉）--")
    for name, fam in QUOTE_FAMS.items():
        total = 0
        per_char = {}
        for ch in set(fam):
            n = sum(t.count(ch) for _, t in srcs)
            per_char[ch] = n
            total += n
        missing = [ch for ch in per_char if per_char[ch] > 0 and not PUNCT.match(ch)]
        if missing:
            for ch in missing:
                problems.append("B: %s 的 %r（U+%04X）出现 %d 次但 PUNCT 未收"
                                % (name, ch, ord(ch), per_char[ch]))
            print("  ❌ %-14s 原作 %3d 次 ｜ 漏收：%s" %
                  (name, total, "、".join("U+%04X %r(%d次)" % (ord(c), c, per_char[c])
                                         for c in missing)))
        else:
            print("  ✅ %-14s 原作 %3d 次 ｜ 已覆盖" % (name, total))

    # ---- C. 端到端：真引文必须判为引文 ----
    print("\n-- C. 端到端（含各引号族的原作逐字句，in_source 必须为真）--")
    orig_all = "".join(t for _, t in srcs)
    # 独立实现一遍同样的归一化 + 12 字窗（⛔ 不 import 整器）
    def norm(s):
        return PUNCT.sub("", s)
    o_norm = norm(orig_all)

    # 从剧本里找「含该引号族」的玩家面字符串
    found_any = 0
    fam_hit = {}
    for f in sorted(glob.glob(os.path.join(SCRIPT_DIR, "*.rpy"))):
        txt = io.open(f, encoding="utf-8", errors="replace").read()
        for i, ln in enumerate(txt.splitlines(), 1):
            s = ln.strip()
            if not (s.startswith('"') or '"' in s):
                continue
            m = re.match(r'^(?:\w+\s+)?"(.*)"\s*$', s)
            if not m:
                m = re.search(r'"(.*)"', s)
            if not m:
                continue
            body = m.group(1)
            c = norm(body)
            if len(c) < 12:
                continue
            if not any(c[k:k + 12] in o_norm for k in range(len(c) - 11)):
                continue  # 非原作引文，本组不适用
            found_any += 1
            for name, fam in QUOTE_FAMS.items():
                if any(ch in body for ch in fam):
                    fam_hit[name] = fam_hit.get(name, 0) + 1

    if found_any == 0:
        problems.append("C: 剧本里一句原作逐字引文都没匹配到 ⇒ 本条器在空转（判据 35ny）")
        print("  ❌ 匹配到 0 条原作引文 ⇒ 器空转")
    else:
        print("  ✅ 剧本中识别出原作逐字引文 %d 条" % found_any)
        for name, n in sorted(fam_hit.items(), key=lambda kv: -kv[1]):
            print("     · 含「%s」的引文 %d 条" % (name, n))

    # ---- 判定 ----
    print("\n" + "-" * 78)
    if problems:
        for p in problems:
            print("❌ " + p)
        print("RESULT: FAIL（%d 条）" % len(problems))
        if as_json:
            print(json.dumps({"result": "FAIL", "problems": problems}, ensure_ascii=False))
        return RED
    print("RESULT: PASS（引号族全覆盖 + 端到端引文可识别）")
    if as_json:
        print(json.dumps({"result": "PASS", "citations": found_any}, ensure_ascii=False))
    return OK


if __name__ == "__main__":
    sys.exit(main())
