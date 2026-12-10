#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/check_claim_vs_git.py —— 「文档声称已改」⇄ 实装/版本史 取证器（判据 35jd）

## 为什么需要它

2026-10-15 实证：看板 §517／§518 两节白纸黑字写着「原：X ／ 改：Y」并附上验证读数
（新句 3 处命中、旧句零残留、lint 通过），但 `git log --all -S 'Y' -- YYZA/game/script/…`
**零命中** —— 那两次改动**只存在于工作区、从未提交**，后被多会话写盘冲掉，HEAD 里一直是旧句。
⇒ 文档给后人留下「已做」的假象（我据此差点误判一次语义反转）。

已有 `check_doc_vs_impl.py` 只查固定几项（menu 数／调用点行号等），**覆盖不到
「看板历史章节里声称的文本改写」** ⇒ 这个面此前**无器**。

## 判定（三档，只报候选 ⇒ kind=screen）

对每条改写声明的**新文本 Y**：
 ① 当前 `YYZA/game/**.rpy` 里能找到 Y ⇒ OK（已落地）；
 ② 否则查 git 全历史 `git log --all -S Y -- YYZA/game` ⇒ 命中 ⇒ 「曾入库、后被改走」（低优先）；
 ③ 两处皆无 ⇒ **「git 全历史零命中」**（高优先：可能从未入库，最易骗人）。
⚠️ 性质是**候选而非定论**：② ③ 都可能合法（如又被后续裁定改走）⇒ 一律交人工复核，
   ⛔ 本器不做 gate，也 ⛔ 不改工作区（判据 35fw）。

## 用法

    python tools/check_claim_vs_git.py                 # 扫仓库根
    python tools/check_claim_vs_git.py --repo <root>   # 指定仓库根（对照沙箱用）

输出：候选行 `FAIL ①…`（供 ctrl_gate_common._fail_lines 识别），末行 `RESULT: PASS|FAIL`。
退出码：0＝无候选／1＝有候选（rc 归一为 0/1，候选条数打印在正文）。
"""
import io
import os
import re
import subprocess
import sys

# 🔴 35hk：GBK 控制台下 print ⛔／✅ 会 UnicodeEncodeError ⇒ 器自崩被判 CRASH。
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

# 「改写声明」的两种形态（⛔ 只取**成对**出现者，避免把计划/建议误判成已完成）
PAIR_OLD_NEW = re.compile(r"原[:：]\s*[`\"']?(.+?)[`\"']?\s*$")
PAIR_NEW = re.compile(r"改[:：]\s*[`\"']?(.+?)[`\"']?\s*$")
# ⛔ 已移除 `A` → `B` 形态（2026-10-15 首跑实证：它把 `.dsh/skills/**` 里
#    「错误写法 → 正确写法」的**教学示例**全抓成候选，40 条里几乎全是误报；
#    判据 35gi：排除模板/样例过滤器最易误伤 ⇒ 直接砍掉该形态，只留成对声明）

# 扫描面：**只扫本项目 docs/**，逐条点名排除**（⛔ 宽 glob；判据 35gw）
#   · `.dsh/skills/**` ＝ skill 教学库，其「原/改」是示范文本，非本项目改动声明
#   · `outputs/` ＝ 导出产物；`tools/_verify/` ＝ 归档副本
DOCS_ROOTS = ["docs"]
SKIP_RELS = {".dsh/skills", "outputs", "tools/_verify"}
SKIP_DIRS = {".git", "__pycache__", "_st_ctrl", "probes_archive", ".trash", "node_modules"}
DOCS_EXTS = (".md",)
CODE_EXTS = (".rpy",)
MIN_LEN = 4          # 新文本过短 ⇒ 噪声太大，跳过
MAX_CAND = 20        # 候选上限（防御性）


def _read(path):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def collect_docs(root):
    out = []
    skip_abs = set(os.path.normpath(os.path.join(root, r)) for r in SKIP_RELS)
    for dr in DOCS_ROOTS:
        base0 = os.path.join(root, dr)
        if not os.path.isdir(base0):
            continue
        for base, dirs, files in os.walk(base0):
            dirs[:] = [d for d in dirs
                       if d not in SKIP_DIRS
                       and os.path.normpath(os.path.join(base, d)) not in skip_abs]
            if os.path.normpath(base) in skip_abs:
                continue
            for fn in files:
                if fn.lower().endswith(DOCS_EXTS):
                    out.append(os.path.join(base, fn))
    return sorted(out)


def collect_code(root):
    """把 YYZA/game 下 .rpy 全文拼成一个大串（只判「文本是否出现」，不需要行号）。"""
    buf = []
    game = os.path.join(root, "YYZA", "game")
    for base in (game, os.path.join(root, "YYZA")):
        if not os.path.isdir(base):
            continue
        for d, dirs, files in os.walk(base):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for fn in files:
                if fn.lower().endswith(CODE_EXTS):
                    try:
                        buf.append(_read(os.path.join(d, fn)))
                    except OSError:
                        pass
    return "\n".join(buf)


def is_git_repo(root):
    if not root:
        return False
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "--is-inside-work-tree"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode == 0 and r.stdout.strip() == "true"
    except OSError:
        return False


def in_git_history(text, root):
    """git 全历史检索（限定 YYZA/game，⛔ 不限路径会撞到 PDF 等二进制报错）。"""
    try:
        r = subprocess.run(["git", "-C", root, "log", "--all", "--oneline",
                            "-S", text, "--", "YYZA/game"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return bool((r.stdout or "").strip())
    except OSError:
        return None   # None＝查不了（沙箱/非仓库）


def parse_claims(text):
    """从文档正文抽 (old, new) 改写声明。"""
    claims = []
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        # 形态一：相邻两行的「原：… / 改：…」
        if PAIR_OLD_NEW.search(ln):
            for j in range(i + 1, min(i + 3, len(lines))):
                m_new = PAIR_NEW.search(lines[j])
                if m_new and not PAIR_OLD_NEW.search(lines[j]):
                    o = PAIR_OLD_NEW.search(ln).group(1).strip()
                    n = m_new.group(1).strip()
                    if len(n) >= MIN_LEN:
                        claims.append((o, n))
                    break
    return claims


def main(argv):
    repo = None
    if "--repo" in argv:
        repo = argv[argv.index("--repo") + 1]
    root = repo or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not os.path.isdir(root):
        print("FAIL ①扫描根不存在：%s" % root)
        print("RESULT: FAIL")
        return 1

    code_text = collect_code(root)
    git_ok = is_git_repo(root)

    cands = []
    for dp in collect_docs(root):
        try:
            txt = _read(dp)
        except OSError:
            continue
        for old, new in parse_claims(txt):
            if len(cands) >= MAX_CAND:
                break
            if new in code_text:
                continue                      # ① 已落地
            # ⛔ 文档内标记（【…】／✅／❌／表格竖线）不是游戏文本 ⇒ 不适用本判据
            #   （首跑实证：预设卡报告里「【投放】✅ 已投放…」即属此类）
            if any(ch in new for ch in ("【", "】", "\u2705", "\u274c", "|")):
                continue
            hit = in_git_history(new, root) if git_ok else None
            if hit:
                level = "低"
                why = "曾入库、后被改走（当前代码已无此文本）"
            elif hit is None:
                level = "高"
                why = "当前代码无此文本，且 git 不可用（沙箱/非仓库）⇒ 无法证明曾入库"
            else:
                level = "高"
                why = "git 全历史零命中 ⇒ 该改写可能从未入库"
            rel = os.path.relpath(dp, root).replace("\\", "/")
            cands.append((rel, new[:40], level, why))
        if len(cands) >= MAX_CAND:
            break

    for rel, new, level, why in cands:
        print("FAIL ①文档声称已改但取证不落地（%s）%s ｜ 新文本「%s…」｜ %s"
              % (level, rel, new, why))
    print("扫描根：%s ｜ git 可用=%s ｜ 候选 %d 条" % (root, git_ok, len(cands)))
    print("RESULT: %s" % ("FAIL" if cands else "PASS"))
    return 1 if cands else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
