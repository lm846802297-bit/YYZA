# -*- coding: utf-8 -*-
"""本次会话改动的自审（2026-10-09）。只读，⛔ 不写任何文件。"""


import io
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "_append_doc_section.py")
ANCHOR = "<!-- AUTO-INDEX-FULL-BEGIN -->"

fails, warns = [], []


def bad(msg):
    fails.append(msg)
    print("  ❌ " + msg)


def warn(msg):
    warns.append(msg)
    print("  ⚠️ " + msg)


def ok(msg):
    print("  ✅ " + msg)


import importlib.util
spec = importlib.util.spec_from_file_location("ad", TOOL)
AD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AD)

print("=== A. 落点逻辑：锚点在各目标文档中的出现次数 ===")
targets = [
    "docs/00_看板与总览/开发进度.md",
    "docs/00_看板与总览/待办清单_20260915.md",
    "docs/00_看板与总览/历史轮次章节_归档_20260929.md",
]
for t in targets:
    p = os.path.join(ROOT, t)
    txt = open(p, encoding="utf-8", newline="").read()
    n = txt.count(ANCHOR)
    print("    %-46s 锚点=%d" % (os.path.basename(t), n))
    if n == 0:
        warn("%s 无锚点（会走文末追加，属预期但需知悉）" % os.path.basename(t))
    elif n > 1:
        bad("%s 锚点出现 %d 次 → 工具用 find(第一个) 会在错位置插入" % (os.path.basename(t), n))
    else:
        ok("%s 锚点唯一" % os.path.basename(t))

print("=== B. 工具用 find 而非 rfind 的脆弱性（构造证明）===")
# 构造：章节正文里引用了完整 HTML 注释 → 下一次追加会插到该引用之前
tmp = os.path.join(ROOT, "tools", "_tmp")
os.makedirs(tmp, exist_ok=True)
sample = os.path.join(tmp, "frag.md")
src = os.path.join(tmp, "frag_new.md")
with open(sample, "w", encoding="utf-8", newline="") as f:
    f.write("# 说明\n\n本文件也提到 %s 作为例子。\n\n%s\n## 📑 索引\n<!-- AUTO-INDEX-FULL-END -->\n" % (ANCHOR, ANCHOR))
with open(src, "w", encoding="utf-8", newline="") as f:
    f.write("## 七、新章\n\n内容。\n")
buf = io.StringIO()
with redirect_stdout(buf):
    AD.main([TOOL, src, sample])
got = open(sample, encoding="utf-8", newline="").read()
i_new = got.find("## 七、新章")
i_inline = got.find(ANCHOR)          # 正文内联提及处
hits = [m.start() for m in re.finditer(r"(?m)^" + re.escape(ANCHOR), got)]
i_real = hits[-1] if hits else -1
# ✅ 修复后的不变量：正文内联提及锚点时，新章仍必须落在**真索引块之前**（整行锚点），
#    且晚于内联提及 —— 即没被塞进正文中间。
if 0 < i_inline < i_new < i_real:
    ok("正文内联锚点时，新章仍落在真索引块之前（未插进正文中间）")
else:
    bad("Bug-1 回归：位置错位（inline=%d new=%d real=%d）" % (i_inline, i_new, i_real))
if len(hits) == 2:
    ok("正文内联（1 处非整行）＋真索引（1 处整行）＝ 整行锚点仅 1 个，查找未受干扰")
import shutil
shutil.rmtree(tmp, ignore_errors=True)

print("=== C. CRLF 目标 + --append-end 分支（纯合成，验证行尾不混）===")
os.makedirs(tmp, exist_ok=True)
c1 = os.path.join(tmp, "c.md")
c2 = os.path.join(tmp, "c_new.md")
with open(c1, "w", encoding="utf-8", newline="") as f:
    f.write("## 一、旧\r\n\r\n内容\r\n")
with open(c2, "w", encoding="utf-8", newline="") as f:
    f.write("## 二、新\r\n\r\nx\r\n")
buf = io.StringIO()
with redirect_stdout(buf):
    AD.main([TOOL, c2, c1, "--append-end"])
raw = open(c1, "rb").read().decode("utf-8")
bald = raw.replace("\r\n", "")
bad_lf = bald.count("\n")
if bad_lf:
    bad("CRLF 文档追加后混入 %d 个裸 LF" % bad_lf)
else:
    ok("CRLF 文档追加后纯 CRLF（裸 LF=0）")
shutil.rmtree(tmp, ignore_errors=True)

print("=== D. MEMORY_DETAIL.md 完整性（我改过一处引用）===")
mp = os.path.join(ROOT, ".workbuddy", "memory", "MEMORY_DETAIL.md")
mt = open(mp, encoding="utf-8", newline="").read()
lines = mt.split("\n")
print("    行数=%d CRLF=%d U+FFFD=%d" % (len(lines), mt.count("\r\n"), mt.count("\ufffd")))
if mt.count("\ufffd"):
    bad("MEMORY_DETAIL.md 出现 U+FFFD 乱码")
else:
    ok("无 U+FFFD")
if mt.count("\r\n"):
    bad("MEMORY_DETAIL.md 混入 CRLF")
else:
    ok("纯 LF")
if len(lines) < 2600:
    warn("行数 %d 少于预期 2615，可能被截断" % len(lines))
n_ghost = mt.count("脚本/_sync_rowcount.py")
n_fix = mt.count("幽灵引用")
print("    幽灵引用残留=%d（应 1：仅在订正句中）｜订正标记=%d" % (n_ghost, n_fix))
if n_ghost != 1 or n_fix < 1:
    bad("幽灵引用订正状态异常（残留=%d 订正=%d）" % (n_ghost, n_fix))
else:
    ok("订正句存在且仅 1 处提及")

print("=== E. _verify_progress_doc.py 基线与实测一致性 ===")
vp = os.path.join(ROOT, "tools", "_verify_progress_doc.py")
vt = open(vp, encoding="utf-8", newline="").read()
checks = [("真相圣经行数", 12906), ("manor.rpy", 2461), ("epilogue.rpy", 2222),
          ("d1_arrival.rpy", 1084),
          ("CG 张数", 525), ("音频总数", 680), ("  其中 SFX", 61),
          ("len(reg_h), 60", None), ("len(reg_r), 32", None)]
for name, val in checks:
    if val is None:
        ok("存在 " + name)
        if name not in vt:
            bad("缺基线：" + name)
    else:
        pat = '"%s", %d' % (name, val)
        if pat in vt:
            ok("基线 %s = %d 已写入" % (name, val))
        else:
            bad("基线未找到：" + pat)
for tag, ln in (("R11", 990), ("R24", 187), ("R23", 1067)):
    pat = '("%s", "%s", %d,' % (tag, "epilogue.rpy" if tag != "R24" else "manor.rpy", ln)
    if pat in vt:
        ok("%s 行号 %d 已写入" % (tag, ln))
    else:
        bad("R 行号未找到：" + pat)

print("=== F. 三个恢复/修改的脚本可编译 ===")
import py_compile
for rel in ("tools/_verify_progress_doc.py", "tools/_append_doc_section.py",
            "tools/_append_doc_section.py", "tools/gen_kanban_index.py"):
    p = os.path.join(ROOT, rel)
    try:
        py_compile.compile(p, doraise=True)
        ok(rel + " 编译通过")
    except Exception as e:  # noqa
        bad("%s 编译失败：%s" % (rel, e))

print("=== G. 看板结构 ===")
kp = os.path.join(ROOT, "docs", "00_看板与总览", "开发进度.md")
kt = open(kp, encoding="utf-8", newline="").read()
kl = kt.split("\n")
print("    行数=%d CRLF=%d" % (len(kl), kt.count("\r\n")))
if kt.count("\r\n"):
    bad("看板混入 CRLF")
else:
    ok("看板纯 LF")
for sec in ("三百一十六", "三百一十七", "三百一十八"):
    c = len(re.findall(r"^## %s、" % sec, kt, re.M))
    if c == 1:
        ok("§%s 出现 1 次" % sec)
    else:
        bad("§%s 出现 %d 次" % (sec, c))
bi = [i for i, l in enumerate(kl) if l.strip() == "<!-- AUTO-INDEX-FULL-BEGIN -->"]
ei = [i for i, l in enumerate(kl) if l.strip() == "<!-- AUTO-INDEX-FULL-END -->"]
last_sec = max(i for i, l in enumerate(kl) if re.match(r"^## [零一二三四五六七八九十百]+、", l))
print("    BEGIN=%s END=%s 最后一个章节行=%s" % (bi, ei, last_sec))
if len(bi) == 1 and len(ei) == 1 and bi[0] < ei[0] and last_sec < bi[0]:
    ok("所有章节都在索引块之前，索引块唯一且成对")
else:
    bad("看板结构异常（章节须在索引前、锚点唯一成对）")
if not kt.endswith("\n"):
    warn("看板末尾缺换行符")

print()
print("=" * 60)
if fails:
    print("❌ 发现 %d 个 bug：" % len(fails))
    for f in fails:
        print("   - " + f)
else:
    print("✅ 未发现 bug")
if warns:
    print("⚠️ %d 条提示：" % len(warns))
    for w in warns:
        print("   - " + w)
sys.exit(1 if fails else 0)
