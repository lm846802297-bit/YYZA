#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_proof_steps.py —— 从总集 §17 提取自然语言推理链，生成 proof 的 `steps` 补丁。

## 背景（主人 2026-10-09 要求）
「这个证明过程不要只有逻辑学的证明，自然语言的推理过程也要有，不然玩家看不懂」

实测：`solution_proofs.rpy` 的 67 条只有 `symbols/axioms/derivation`（**纯逻辑符号**），
缺自然语言那一层。而**上游总集 §17** 本来就有：
  · L1–L4：逐条三段式（① 推理过程／② 证伪过程／③ 证伪条件）
  · H1–H20：表格（「推理过程」列 ＋「证伪条件」列）
  · P-A…P-G：表格（同）
  · X1–X6：§17.4 统一说明（全丙型）

## 输出
`tools/_proof_steps_data.py` —— {sid: [自然语言步骤, ...]}（供人工/脚本并入 solution_proofs.rpy）

## ⛔ 纪律
  · ⛔ 不改逻辑层（symbols/axioms/derivation 原样保留）——**新增** steps 字段；
  · ⛔ 不点破真凶（C.3b）——只搬运上游原文；
  · ⛔ 玩家面术语由渲染层清洗（见 solution_proofs.rpy 的清洗函数）。
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "脚本/真相圣经/有翼之暗_解答总集与合理性检验.md"
OUT = ROOT / "tools/_proof_steps_data.py"


def clean(s):
    """去掉 markdown 强调/行号标注，保留可读文本。"""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def main():
    text = SRC.read_text(encoding="utf-8")
    m = re.search(r"^## 17\.", text, re.M)
    m2 = re.search(r"^## 18\.", text[m.end():], re.M)
    sec = text[m.start(): m.end() + m2.start()]

    out = {}

    # ── L1–L4：逐条三段式 ──
    blocks = re.split(r"(?=^####\s+L\d)", sec, flags=re.M)
    for b in blocks:
        hm = re.match(r"^####\s+(L\d)\s*[　\s]\s*(.+)", b)
        if not hm:
            continue
        cid = hm.group(1)
        steps = []
        # ① 推理过程：编号行
        cm = re.search(r"\*\*① 推理过程\*\*\s*\n(.*?)(?=\n\*\*②)", b, re.S)
        if cm:
            for ln in cm.group(1).split("\n"):
                t = clean(ln)
                t = re.sub(r"^\d+\.\s*", "", t)
                if t:
                    steps.append(t)
        # ② 证伪过程
        fm = re.search(r"\*\*② 证伪过程\*\*[：:]\s*(.*?)(?=\n\*\*③)", b, re.S)
        if fm:
            steps.append("证伪：" + clean(fm.group(1)))
        # ③ 证伪条件
        gm = re.search(r"\*\*③ 证伪条件\*\*[：:]\s*(.*?)(?=\n\*\*状态|\n>|\n---)", b, re.S)
        if gm:
            steps.append("推翻条件：" + clean(gm.group(1)))
        if steps:
            out[cid] = steps

    # ── H 系列：表格行 ──
    hm_sec = re.search(r"###\s*17\.2(.*?)(?=###\s*17\.3)", sec, re.S)
    if hm_sec:
        for rm in re.finditer(r"^\|\s*\*\*(H\d+)\*\*\s*\|(.+)$", hm_sec.group(1), re.M):
            cid = rm.group(1)
            cells = [clean(c) for c in rm.group(2).split("|")]
            # 列序：名称 | 推理过程 | 证伪条件 | 已观察? | 状态
            steps = []
            if len(cells) >= 2 and cells[1]:
                steps.append("推理：" + cells[1])
            if len(cells) >= 3 and cells[2]:
                steps.append("推翻条件：" + cells[2])
            if len(cells) >= 4 and cells[3]:
                steps.append("证伪：" + cells[3])
            if steps:
                out[cid] = steps

    # ── P 系列：表格行 ──
    #   ⚠️ 实测格式：编号在**第一列**，且**粗体可有可无**：
    #      `| P-A1 | 双胞胎为真凶 | 🔴 若…→ 可复活 | ✅ 甲型（…） |`
    #      `| **P-B1** | **T6 接力型** | 🔴 若…| ✅ 甲型 |`
    #   ⇒ 正则须容忍可选 `**`。
    pm_sec = re.search(r"###\s*17\.3(.*?)(?=###\s*17\.4)", sec, re.S)
    if pm_sec:
        for rm in re.finditer(r"^\|\s*\*{0,2}(P-[A-G]\d+)\*{0,2}\s*\|(.+)$",
                              pm_sec.group(1), re.M):
            cid = rm.group(1)
            cells = [clean(c) for c in rm.group(2).split("|")]
            steps = []
            if len(cells) >= 1 and cells[0]:
                steps.append("推理：" + cells[0])
            if len(cells) >= 2 and cells[1]:
                steps.append("推翻条件：" + cells[1])
            if len(cells) >= 3 and cells[2]:
                steps.append("证伪：" + cells[2])
            if steps:
                out[cid] = steps

    # ── X 系列：§17.4 统一说明 ──
    xm = re.search(r"###\s*17\.4(.*?)(?=###\s*17\.5)", sec, re.S)
    if xm:
        body = clean(xm.group(1))
        for i in range(1, 7):
            out["X%d" % i] = ["推理：" + body[:200]]

    # 写输出
    lines = [
        "# -*- coding: utf-8 -*-",
        '"""_proof_steps_data.py —— 从总集 §17 提取的自然语言推理链（自动生成）。',
        "",
        "⛔ 手改无效——改内容请改总集 §17，然后重跑 tools/gen_proof_steps.py",
        '"""',
        "",
        "PROOF_STEPS = {",
    ]
    for cid in sorted(out.keys()):
        steps = out[cid]
        lines.append('    "%s": [' % cid)
        for s in steps:
            esc = s.replace("\\", "\\\\").replace('"', '\\"')
            lines.append('        "%s",' % esc)
        lines.append("    ],")
    lines.append("}")
    lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8", newline="")

    print(f"✅ 提取 {len(out)} 条")
    # 分类统计
    for pre, name in (("L", "L 系列"), ("H", "H 系列"), ("P-", "P 系列"), ("X", "X 系列")):
        n = len([k for k in out if k.startswith(pre)])
        print(f"   {name}: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
