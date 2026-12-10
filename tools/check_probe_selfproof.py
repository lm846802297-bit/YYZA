#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_probe_selfproof.py —— 探针自证门禁（只读 · 元判据）

为什么要有这个器
----------------------------------------------------------------------------
2026-10-29 实证事故：某真机探针 4 组判据里 ① **7 条全 FAIL**，同批 ②③④ **全 PASS**。
被测对象是同一批 7 张图 —— 一张「image 不存在」的图**不可能**在 ② 里 render 出 1920×1080。
⇒ 自相矛盾，错的是探针自己（① 用了 `renpy.display.image.get_image()`，那是取 displayable
对象的内部函数，对 `image x = "path"` 这种字符串定义一律返回 None）。

更贵的代价不是那 7 条假红，而是**如果先信了探针**，就会去「修」本来正确的产物 ——
为了迁就一个写错的判据，把对的东西改坏。所以这条必须机器化，不能只写在记忆里。

本器抓什么（只抓「探针自己的结论互相矛盾」这一类，⛔ 不评判被测对象好坏）
----------------------------------------------------------------------------
A. **同批结论全相反**：同一探针输出里，存在两组编号判据（如 `①②` / `PASS ① …`），
   一组**全 FAIL 且条数 ≥ 2**，另一组**全 PASS 且条数 ≥ 2** ⇒ 报 REVIEW。
   · 为什么 ≥2：单条 FAIL 同批单条 PASS 可能真是「一张图坏了、另一张好的」，不算矛盾；
     两组各 ≥2 且一个全红一个全绿，才像「判据口径本身有问题」。
B. **探针调用了已知会误判存在性的 API**：源码里出现 `renpy.display.image.get_image(`
   ⇒ 直接报 REVIEW 并附正解（`renpy.has_image`）。这一类是**确证**过的误用，不看结果也报。
C. **探针自相矛盾地挂 `label start`**：源码里 `label start:` 且同文件注释提到探针
   ⇒ 报 REVIEW。本项目 boot 顺序 `splashscreen → 主菜单（等点击）→ start`，
   挂 start 的探针**永不执行**（不点「开始游戏」就不跑），跑完零结果最容易被误读成「通过」。
   ⚠️ 与 `main.rpy` 里的 `label start` 重名还会直接冲突。

为什么是 REVIEW 而不是 FAIL（射程声明 · 对应判据 35st 的 ENV 同款思路）
----------------------------------------------------------------------------
本器判的是「探针可能不可信」，**不是「产物有缺陷」**。产物可能完全正常，
只是探针的判据写错了。⇒ 报 REVIEW：让人去看探针，⛔ 不拦退出码；
但它会点名「哪一组全红、哪一组全绿、哪一句调用可疑」，避免假红被静默吞掉。
真要让产物负责，得靠**独立于该判据的硬证据**（本例＝render 出来的尺寸）交叉验证。

扫描面
----------------------------------------------------------------------------
`YYZA/game/_*probe*.rpy` ＋ `YYZA/game/_*_probe*.rpy` ＋ `tools/*probe*.txt|log` 的**结果文件**。
⛔ 不扫 `tools/*.py`（那些是产生探针的脚本，不是探针输出）。

⛔ 本器不做的事
----------------------------------------------------------------------------
· ⛔ 不判定「哪一组判据是对的」——那需要人读源码；
· ⛔ 不自动改探针（改判据属实质修改，须人确认）；
· ⛔ 不把 REVIEW 升级为 FAIL（见上「射程声明」）。

退出码
----------------------------------------------------------------------------
0 = 无候选；1 = 有候选（REVIEW，不阻断）；2 = 扫描面为空（没查到）；3 = 环境不满足。
"""
import os
import re
import sys


# Windows 默认控制台／管道是 GBK：本器 print 里含 ✅🟡🔴 等非 GBK 字符，
# 不加护栏会在 GBK 管道下自崩（判据见 tools/check_encoding_guard.py 核 B）。
# ⚠️ 必须排在第一个非 ASCII print 之前（核 A 查的是模块级 sys 时序）。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


# 扫描根：默认仓库根；阳性对照（ctrl_probe_selfproof.py）用环境变量改到临时目录，
# 这样自检器**不需要碰生产文件**也能证明本器会报红（判据 35st 同款纪律）。
ROOT = os.environ.get(
    "PROBE_SELFPROOF_ROOT",
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
)
GAME = os.path.join(ROOT, "YYZA", "game")

# 已知会误判「image 是否存在」的 API（确证过，见头注）
BAD_APIS = [
    ("renpy.display.image.get_image(",
     "取 displayable 对象的内部函数，对 `image x = \"path\"` 一律返回 None",
     "renpy.has_image(<name>)"),
]

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩"


def _read(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _strip_comments(text):
    """去掉 `#` 起始的注释内容（保留行数感：只清注释段，不删行）

    ⚠️ 只处理最常见的 `#` 行内/整行注释；⛔ 不试图解析字符串里的 `#`
    —— 探针里出现 `"#..."` 字面量极少，且误判方向是「更宽松」，可接受。
    """
    out = []
    for line in text.splitlines():
        # 整行注释
        st = line.lstrip()
        if st.startswith("#"):
            out.append("")
            continue
        # 行内注释：截到第一个不在引号内的 #
        in_s = None
        cut = len(line)
        for i, ch in enumerate(line):
            if in_s:
                if ch == in_s:
                    in_s = None
            elif ch in "\"'":
                in_s = ch
            elif ch == "#":
                cut = i
                break
        out.append(line[:cut])
    return "\n".join(out)


def find_probe_sources():
    """探针 .rpy 源文件"""
    out = []
    if not os.path.isdir(GAME):
        return out
    for n in sorted(os.listdir(GAME)):
        if not n.endswith(".rpy"):
            continue
        if n.startswith("_") and "probe" in n.lower():
            out.append(os.path.join(GAME, n))
    return out


def find_probe_results():
    """探针结果文件（tools/ 下的 *probe*.txt / *.log）"""
    out = []
    tdir = os.path.join(ROOT, "tools")
    if not os.path.isdir(tdir):
        return out
    for dp, _dn, fns in os.walk(tdir):
        # 跳过归档区，避免历史结果反复触发
        if "_archive" in dp or ".trash" in dp:
            continue
        for n in fns:
            low = n.lower()
            if "probe" in low and low.endswith((".txt", ".log")):
                out.append(os.path.join(dp, n))
    return out


def parse_grouped_verdicts(text):
    """把结果文本按「编号判据」分组，返回 [(标号, [True/False, ...]), ...]

    认两种常见形态：
      `PASS ① image 已注册：xxx` / `FAIL ① ...`
      `① PASS ...` / `① FAIL ...`
    ⛔ 只认同一条记录里既有编号又有 PASS/FAIL 的行，避免把普通日志算进来。
    """
    groups = {}
    pat_a = re.compile(r"^\s*(PASS|FAIL)\s*([" + CIRCLED + r"])\s")
    pat_b = re.compile(r"^\s*([" + CIRCLED + r"])\s*(PASS|FAIL)\b")
    for line in text.splitlines():
        m = pat_a.match(line)
        if m:
            ok, mark = (m.group(1) == "PASS"), m.group(2)
            groups.setdefault(mark, []).append(ok)
            continue
        m = pat_b.match(line)
        if m:
            ok, mark = (m.group(2) == "PASS"), m.group(1)
            groups.setdefault(mark, []).append(ok)
    return [(k, groups[k]) for k in sorted(groups, key=lambda c: CIRCLED.index(c)
                                           if c in CIRCLED else 99)]


def contradiction(groups):
    """A：一组全 FAIL(≥2) 且另一组全 PASS(≥2)"""
    all_fail = [(k, v) for k, v in groups if len(v) >= 2 and not any(v)]
    all_pass = [(k, v) for k, v in groups if len(v) >= 2 and all(v)]
    if all_fail and all_pass:
        return all_fail, all_pass
    return None


def main():
    sources = find_probe_sources()
    results = find_probe_results()
    if not sources and not results:
        print("扫描面为空：未找到探针源或结果文件")
        return 2

    findings = []

    # ---- B：已知误用 API（看源码） ----
    # ⚠️ 必须**跳过注释行**：探针常常在注释里记录「原用错 API、已改」的沿革，
    #    按「出现即报」会把这种正确的留档判成违规（2026-10-29 在本器自己身上实测到）。
    #    判据：只认「非注释行里出现调用」。
    for p in sources:
        txt = _read(p)
        code_lines = _strip_comments(txt)
        for api, why, fix in BAD_APIS:
            if api in code_lines:
                findings.append((
                    "B",
                    os.path.relpath(p, ROOT),
                    "调用了会误判存在性的 API：`%s`\n"
                    "     原因：%s\n"
                    "     正解：%s" % (api.rstrip("("), why, fix),
                ))

    # ---- C：探针挂 label start（看源码） ----
    for p in sources:
        txt = _read(p)
        if re.search(r"^label start:\s*$", txt, re.M):
            findings.append((
                "C",
                os.path.relpath(p, ROOT),
                "定义了 `label start:` —— 本项目 boot 顺序 splashscreen → 主菜单（等点击）→ start，"
                "探针挂此处**永不执行**（不点「开始游戏」就不跑），且与 main.rpy 同名 label 冲突",
            ))

    # ---- A：结果文件里同批结论全相反 ----
    for p in results:
        txt = _read(p)
        groups = parse_grouped_verdicts(txt)
        hit = contradiction(groups)
        if hit:
            all_fail, all_pass = hit
            fdesc = "、".join("%s×%d 全 FAIL" % (k, len(v)) for k, v in all_fail)
            pdesc = "、".join("%s×%d 全 PASS" % (k, len(v)) for k, v in all_pass)
            findings.append((
                "A",
                os.path.relpath(p, ROOT),
                "同批判据结论全相反：%s ｜ %s\n"
                "     ⇒ 大概率是**判据口径写错**（而非被测对象全坏）：\n"
                "       一张不存在的图不可能在「真机可渲染」那组里通过" % (fdesc, pdesc),
            ))

    print("=" * 78)
    print("探针自证门禁（check_probe_selfproof）")
    print("=" * 78)
    print("扫描：探针源 %d 个 ｜ 结果文件 %d 个" % (len(sources), len(results)))

    if not findings:
        print("\n✅ 无候选：未发现「探针结论自相矛盾」或「已知误用 API / 挂错 label」")
        print("\n[阳性对照] ctrl_probe_selfproof.py 植入样本被判违规：见该脚本自检")
        return 0

    print("\n🟡 候选 %d 条（REVIEW · ⛔ 不阻断：判的是「探针可能不可信」，不是「产物有缺陷」）\n"
          % len(findings))
    for kind, path, msg in findings:
        print("  [%s] %s" % (kind, path))
        print("     %s" % msg)
        print()

    print("⇒ 处置：读该探针的源码，区分「判据写错」与「产物真坏」。")
    print("   ⛔ 不要为了迁就一个错判据去改本来正确的产物。")
    print("   ✅ 判存在性用 `renpy.has_image()`；判能否显示用 `renpy.displayable()` + `renpy.render()`。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
