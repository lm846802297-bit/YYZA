# -*- coding: utf-8 -*-
"""关键 CSV 台账「行尾统一 ＋ 列数等长」门禁（判据 35rd 附带）。

## 为什么存在

`design/art-bible/AI出图产物登记.csv` 是全项目唯一一份**混合行尾**的关键台账
（实测 2026-10-24：前 126 行 CRLF ＋ 后 250 行裸 LF —— 两次不同工具追加留下的）。
后果不是「不好看」，而是**写盘必翻车**：

    `wb_io.write_checked()` 按单一 `eol` 回写 ⇒ 整个文件被统一成一种行尾
    ⇒ `git diff` 从「+3 行」炸成「253 增 / 250 删」，把真实改动淹没在行尾噪声里。
    （2026-10-24 实证：本轮补 3 条产物登记，diff 变成了 253/250。）

⇒ 一次性归一为纯 CRLF 后，本门禁把它**锁住**：任何一次再引入裸 LF 就报红，
  下次追加只需正常写盘，不必再走「按字节追加」的特殊照顾。

## 判据（三条，缺一即红）

① **行尾统一**：`CRLF 数 == LF 总数`（即裸 LF ＝ 0）。BOM 允许存在且不计入。
② **列数等长**：所有数据行的字段数与表头相同。
   ⭐ 为什么这条必须一起上：同一份文件实测存在 1 行「未转义逗号」脏行
   （第 6 列写成 `ROI 0.685,0.865,1.00,1.00` 未加引号 ⇒ 该行被切成 13 列）。
   这种行对 `csv` 解析器是**静默错位**（后面所有列整体右移），
   比行尾问题更隐蔽 —— 行尾坏了看得见，列错位只能靠断言抓。
③ **射程自检**：被检文件必须 ≥1 个且行数 ≥ 100（判据 35ny：rc=0 ≠ 射程里还有东西）。

## 射程

`TARGETS` 显式列出（⛔ 不 glob 全仓 CSV —— 混行尾的历史 CSV 可能还有别的，
一次性全归一风险大；本门禁只守**已被归一、且每次都会被写**的那几份）。
要新增 ⇒ 先手工归一 ＋ 三重校验（语义等价／行尾守恒／剔除行尾后逐字节一致），
再把路径加进 `TARGETS`。

## CLI

    python tools/check_csv_eol_uniform.py            # 扫 TARGETS（rc=0 绿／1 红）
    python tools/check_csv_eol_uniform.py --selftest # 沙箱自证（4 例）
"""
from __future__ import annotations

import csv
import io
import os
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 射程：已被归一为纯 CRLF 的台账（扩射程须**先归一 ＋ 三重校验**后才可列入）
#   2026-10-25（yugao21guard20261025）：补入 spr 立绘映射表——
#   实测已是纯 CRLF（275 行／裸 LF 0／BOM 有／6 列等长），且三重校验通过：
#     ① 语义等价（归一为幂等操作，解析结果不变）② 行尾守恒（LF == CRLF）③ 剔除行尾后逐行与 HEAD 一致（仅新增 9 行）
TARGETS = (
    "design/art-bible/AI出图产物登记.csv",
    "design/art-bible/spr_png_映射表.csv",
)
MIN_LINES = 100


def inspect_bytes(raw):
    """返回 (problems, info)。problems 非空 ⇒ 判红。"""
    problems, info = [], []
    bom = raw[:3] == b"\xef\xbb\xbf"
    body = raw[3:] if bom else raw
    crlf = body.count(b"\r\n")
    bare = body.count(b"\n") - crlf
    total = body.count(b"\n")
    info.append("行数 %d ｜ CRLF %d ｜ 裸LF %d ｜ BOM %s"
                % (total, crlf, bare, "有" if bom else "无"))
    if bare:
        problems.append("行尾不统一：裸 LF %d 处（应为 0）⇒ 用 wb_io 统一回写或按 CRLF 追加"
                        % bare)
    # 列数等长
    txt = body.decode("utf-8", "replace").replace("\r\n", "\n")
    try:
        rows = list(csv.reader(io.StringIO(txt, newline="")))
    except Exception as e:
        problems.append("CSV 解析失败：%s" % e)
        return problems, info
    rows = [r for r in rows if r and any(c.strip() for c in r)]
    if not rows:
        problems.append("文件为空")
        return problems, info
    head_n = len(rows[0])
    bad = [(i + 1, len(r)) for i, r in enumerate(rows) if len(r) != head_n]
    info.append("表头 %d 列 ｜ 数据行 %d ｜ 列数不等 %d"
                % (head_n, len(rows) - 1, len(bad)))
    for lineno, n in bad[:10]:
        problems.append("第 %d 行列数 %d ≠ 表头 %d（多半是内嵌未转义逗号）"
                        % (lineno, n, head_n))
    if len(bad) > 10:
        problems.append("…另有 %d 行列数不等" % (len(bad) - 10))
    return problems, info


def check(root=None):
    base = root or ROOT
    allprob, infos, files = [], [], 0
    for rel in TARGETS:
        p = os.path.join(base, rel.replace("/", os.sep))
        if not os.path.exists(p):
            allprob.append("目标缺失：%s" % rel)
            continue
        files += 1
        raw = io.open(p, "rb").read()
        prob, info = inspect_bytes(raw)
        allprob.extend("%s：%s" % (rel, x) for x in prob)
        infos.append((rel, info))
    return allprob, infos, files


# ─────────────────────────── 自证 ───────────────────────────
SAMPLES = [
    ("ok_crlf", "批次,文件名\r\na.jpg,x.png\r\nb.jpg,y.png\r\n", True),
    ("bad_bare_lf", "批次,文件名\na.jpg,x.png\r\nb.jpg,y.png\r\n", False),
    ("bad_colcount", "批次,文件名,备注\r\na.jpg,x.png,ROI 1,2,3,4\r\n", False),
    ("ok_quoted_comma", '批次,文件名,备注\r\na.jpg,x.png,"ROI 1,2,3,4"\r\n', True),
]


def selftest():
    ok = True
    for name, body, expect_green in SAMPLES:
        raw = ("\ufeff" + body).encode("utf-8")
        prob, info = inspect_bytes(raw)
        green = not prob
        mark = "✅" if green == expect_green else "❌"
        if green != expect_green:
            ok = False
        print("%s %-16s 期望%s 实得%s ｜ %s"
              % (mark, name, "绿" if expect_green else "红",
                 "绿" if green else "红", "；".join(prob) or info[0]))
    print("SELFTEST %s（4 例：2 绿必绿／2 红必红，含「引号内逗号必须放行」）"
          % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:   # 判据 35nq
        print(__doc__)
        return 0
    if "--selftest" in args:
        return selftest()

    allprob, infos, files = check()
    print("=" * 88)
    print("关键 CSV 台账门禁（行尾统一 ＋ 列数等长）  射程 %d 份" % files)
    print("=" * 88)

    # 射程自检（35ny）
    if files < 1:
        print("❌ 射程自检 FAIL：一份目标都没检查到")
        return 1

    for rel, info in infos:
        print("· %s" % rel)
        for l in info:
            print("    %s" % l)
        if "行数 0 " in info[0] or int(info[0].split("行数 ")[1].split(" ")[0]) < MIN_LINES:
            print("    ❌ 行数低于下限 %d（文件可能被截断）" % MIN_LINES)
            allprob.append("%s：行数不足" % rel)

    print()
    if allprob:
        print("❌ 违规：")
        for p in allprob:
            print("   · %s" % p)
        return 1
    print("✅ 全部通过（行尾纯 CRLF ｜ 列数等长）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
