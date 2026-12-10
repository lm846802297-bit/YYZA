# -*- coding: utf-8 -*-
"""_append_doc_section.py 落点改造回归测试（2026-10-09）。
六组断言：
  1 有索引锚点 → 插在锚点之前，索引块完整保留在后（默认行为 / 红线 30b）
  2 --append-end → 仍追加到文末（逃生口可用）
  3 无锚点文档 → 仍追加到文末（老用法不受影响）
  4 CRLF 目标 → 插入正文也转成 CRLF（不得混入裸 LF）
  5 --check → 绝不写盘
  6 撞号告警 + --auto-number 改号 仍工作（本次改动不得破坏既有能力）
"""


import os
import shutil
import subprocess
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "_append_doc_section.py")
TMP = os.path.join(HERE, "_tmp")
shutil.rmtree(TMP, ignore_errors=True)
os.makedirs(TMP, exist_ok=True)

fails = []


def run(src, dst, *extra):
    r = subprocess.run([sys.executable, TOOL, src, dst] + list(extra),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return (r.stdout or "") + (r.stderr or "")


def expect(desc, cond, detail=""):
    print("%s %s %s" % ("✅" if cond else "❌", desc, detail))
    if not cond:
        fails.append(desc)


ANCHOR = "<!-- AUTO-INDEX-FULL-BEGIN -->\n## 📑 索引\n| §一 | 甲 | 1 |\n<!-- AUTO-INDEX-FULL-END -->\n"
INLINE_MARK = "<!-- AUTO-INDEX-FULL-BEGIN -->"   # 单行标记：正文内联提及时只出现它

# ---- 1/2/4 有锚点的目标 ----
dst1 = os.path.join(TMP, "board.md")
with open(dst1, "w", encoding="utf-8", newline="") as f:
    f.write("正文段落。\n\n## 三百一、旧章\n\n旧内容。\n\n" + ANCHOR)
src1 = os.path.join(TMP, "new.md")
with open(src1, "w", encoding="utf-8", newline="") as f:
    f.write("## 三百二、新章\n\n新内容。\n")

out = run(src1, dst1)
expect("1a 输出标明落点在索引前", "自动索引块之前" in out, out.strip().splitlines()[-1])
got = open(dst1, encoding="utf-8", newline="").read()
i_new, i_anchor, i_end = got.find("## 三百二、新章"), got.find(ANCHOR), got.find("<!-- AUTO-INDEX-FULL-END -->")
expect("1b 新章在锚点之前", i_new > 0 and i_anchor > 0 and i_new < i_anchor)
expect("1c 索引块完整保留在新章之后", i_anchor > 0 and i_end > i_anchor)
expect("1d 旧正文仍在最前", got.startswith("正文段落。"))

# ---- 2 --append-end ----
dst2 = os.path.join(TMP, "board_end.md")
shutil.copyfile(dst1, dst2)  # 此时 dst1 已含新章，做独立样本
with open(dst2, "w", encoding="utf-8", newline="") as f:
    f.write("正文。\n\n" + ANCHOR)
out2 = run(src1, dst2, "--append-end")
got2 = open(dst2, encoding="utf-8", newline="").read()
expect("2a 落点打印含 --append-end 警示", "--append-end" in out2)
expect("2b 新章落在索引块之后（旧行为）", got2.find("## 三百二、新章") > got2.find(ANCHOR))

# ---- 3 无锚点 ----
dst3 = os.path.join(TMP, "plain.md")
with open(dst3, "w", encoding="utf-8", newline="") as f:
    f.write("# 普通文档\n\n内容。\n")
out3 = run(src1, dst3)
got3 = open(dst3, encoding="utf-8", newline="").read()
expect("3a 无锚点 → 打印「目标文档无自动索引块」", "目标文档无自动索引块" in out3)
expect("3b 新章追加到文末（仍在旧正文之后）",
       "## 三百二、新章" in got3 and got3.find("## 三百二、新章") > got3.find("# 普通文档"))

# ---- 4 CRLF 目标 → 正文也 CRLF ----
dst4 = os.path.join(TMP, "board_crlf.md")
with open(dst4, "w", encoding="utf-8", newline="") as f:
    f.write("正文。\r\n\r\n## 二百章、旧\r\n\r\n" + ANCHOR.replace("\n", "\r\n"))
run(src1, dst4)
raw = open(dst4, "rb").read().decode("utf-8")
seg_start = raw.find("## 三百二、新章")
seg_end = raw.find(ANCHOR.replace("\n", "\r\n"))
seg = raw[seg_start:seg_end]
expect("4a 插入段为纯 CRLF（无裸 LF）", seg.count("\r\n") > 0 and seg.replace("\r\n", "").find("\n") == -1,
       "裸LF=%d" % seg.replace("\r\n", "").count("\n"))
expect("4b 索引块仍在其后", seg_end > seg_start)

# ---- 5 --check 不写盘 ----
dst5 = os.path.join(TMP, "board_check.md")
with open(dst5, "w", encoding="utf-8", newline="") as f:
    f.write("正文。\n\n" + ANCHOR)
before = open(dst5, "rb").read()
run(src1, dst5, "--check")
after = open(dst5, "rb").read()
expect("5 --check 字节完全未变", before == after)

# ---- 6 撞号 + --auto-number ----
dst6 = os.path.join(TMP, "board_dup.md")
with open(dst6, "w", encoding="utf-8", newline="") as f:
    f.write("## 三百二、已占用\n\nx。\n\n" + ANCHOR)
src6 = os.path.join(TMP, "new6.md")
with open(src6, "w", encoding="utf-8", newline="") as f:
    f.write("## 三百二、重复号\n\ny。\n")
out6 = run(src6, dst6)
expect("6a 撞号告警仍工作", "号 三百二 已被占用" in out6 or "已被占用" in out6)
out6b = run(src6, dst6, "--auto-number")
got6 = open(dst6, encoding="utf-8", newline="").read()
# 注：int_to_cn(303) = 「三百零三」（百位后补零是本工具的既有中文数字规范），不是「三百三」。
expect("6b --auto-number 自动改号", "自动改为" in out6b and "## 三百零三、" in got6,
       [l for l in out6b.splitlines() if "自动改" in l])

# ---- 7 锚点查找：只认整行 + 取最后一个（2026-10-09 自审修正）----
# 场景：正文里**内联**提到 `<!-- AUTO-INDEX-FULL-BEGIN -->`。旧实现 norm.find(第一个)
#       会把它当落点 → 新章插到正文中间（自审构造用例已复现，属真 bug）。
dst7 = os.path.join(TMP, "board_inline.md")
with open(dst7, "w", encoding="utf-8", newline="") as f:
    f.write("# 说明\n\n句子中内联提到 <!-- AUTO-INDEX-FULL-BEGIN --> 作为例子。\n\n"
            "## 二百章、旧\n\n内容。\n\n" + ANCHOR)
run(src1, dst7)
got7 = open(dst7, encoding="utf-8", newline="").read()
i_inline = got7.find(INLINE_MARK)                  # 正文内联那处（只有 BEGIN 那一行，非整行锚点）
i_new7 = got7.find("## 三百二、新章")
import re as _re
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
_hits = [m.start() for m in _re.finditer(r"(?m)^" + _re.escape(ANCHOR), got7)]
i_real = _hits[-1] if _hits else -1
# 正确的不变量：新章必须晚于正文里的内联提及（即没被塞进正文中间）
expect("7a 新章不在正文中间（晚于内联提及）", 0 < i_inline < i_new7,
       "inline=%d new=%d" % (i_inline, i_new7))
expect("7b 新章在真索引块之前（整行锚点）", 0 < i_new7 < i_real,
       "new=%d real=%d" % (i_new7, i_real))
expect("7c 文中整行锚点只有 1 个", len(_hits) == 1, "hits=%d" % len(_hits))

# ---- 8 多个整行锚点 → 取最后一个并告警 ----
dst8 = os.path.join(TMP, "board_multianchor.md")
with open(dst8, "w", encoding="utf-8", newline="") as f:
    f.write("# 说明\n\n" + ANCHOR + "（上面是示例行）\n\n正文。\n\n" + ANCHOR)
out8 = run(src1, dst8)
got8 = open(dst8, encoding="utf-8", newline="").read()
_hits8 = [m.start() for m in _re.finditer(r"(?m)^" + _re.escape(ANCHOR), got8)]
i_new8 = got8.find("## 三百二、新章")
expect("8a 打印「整行锚点出现 2 次」告警", "整行锚点出现 2 次" in out8)
expect("8b 新章插在**最后一个**锚点之前（而非第一个）",
       len(_hits8) == 2 and _hits8[0] < i_new8 < _hits8[1],
       "new=%d hits=%s" % (i_new8, _hits8))

shutil.rmtree(TMP, ignore_errors=True)
print()
if fails:
    print("❌ 失败 %d 项：%s" % (len(fails), fails))
    sys.exit(1)
print("✅ 全部断言通过")
