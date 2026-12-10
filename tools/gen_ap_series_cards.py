#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_ap_series_cards.py —— 从总集 §16 生成「AP-P 系列」卡库（37 条伪解答）。

## 背景（P3⑥ 定案）
`P3四项_定案_20261009.md` ⑥：圣经 §7.5（文件 28）已登记 A-P 37 条，
但**圣经伪解答库**里没有对应的卡片库。本生成器补上。

## 数据源
`脚本/真相圣经/有翼之暗_解答总集与合理性检验.md` §16（L3923 起）
  条目格式：`#### P-A1　标题` + **① 构造** / **② 推理链** / **③ 否证** / **④ 留档价值**

## 输出
`脚本/真相圣经/有翼之暗_伪解答库_AP-P系列.md`（四段式卡片，供游戏侧参考）

## ⛔ 纪律
  · 编号：总集用 `P-A1`；圣经 §28.3 加前缀为 `A-P-A1`。
    本库**沿用总集写法 `P-A1`**（⛔ 避免与 `_A系列.md` 的 `AP-A1` 混淆）。
  · ⛔ 不改数据内容（逐字搬运 ①②③④）。
  · 中文 md：newline="" ＋ 纯 LF。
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
OUT = ROOT / "脚本/真相圣经/有翼之暗_伪解答库_AP-P系列.md"

HEADER = """# 《有翼之暗》伪解答库 · AP-P 系列（外部《解答总集》§16 · 37 条）

> 🔗 **导航**：全项目文档索引 `docs/00_看板与总览/文档地图_20260918.md`
> 🔗 **关联**：`有翼之暗_解答总集与合理性检验.md` §16（**唯一权威**）｜
> `有翼之暗_真相圣经_开发版.md` §7.5／§28.3（登记归宿）｜
> `有翼之暗_伪解答库_A系列.md`（**不同**：那是 AP 43 卡，本库是 37 条伪解答）

---

> **本库性质**：📋 **自动生成的卡片索引**（源＝总集 §16）。
> ⛔ **手改无效**——改内容请改总集 §16，然后重跑
> `python tools/gen_ap_series_cards.py`。
>
> **为什么单独建库**（P3⑥ 定案）：
> · 总集 §16 是**资产归宿**（完整推理链）；
> · 圣经 §7.5 是**登记归宿**（否证要点＋留档价值）；
> · **本库是「可卡片化」形态**（四段式，与其余伪解答库同构）；
> · 游戏 `data/solution_proofs.rpy` 的 `A-P-*` 37 条 proof 是**呈现归宿**。
>
> ⚠️ **命名**：总集编号为 `P-A1`；圣经 §28.3 写作 `A-P-A1`（加前缀防撞名）。
> 本库**沿用总集写法**，并在每条标注圣经写法。
>
> ⛔ **三套 P 编号警告**（圣经 §28.1）：本库的 `P-xN` ⛔ **不是** U-1 现象编号（P1–P15），
> ⛔ 也**不是**游戏 P 族（P-P1 等）。

---

## 〇、总览

"""

FOOTER = """
---

## 登记

| 项 | 内容 |
|---|---|
| 🆕 | **2026-10-09 自动生成**（P3⑥ 定案）：从总集 §16 逐条搬运 ①②③④，共 **{n} 条** |
| ⛔ | 本库为**生成物**——改内容请改总集 §16 后重跑生成器 |
| ⭐ | 三端分工：总集 §16（资产）／圣经 §7.5（登记）／本库（卡片）／游戏 proof（呈现） |

*本库由 `tools/gen_ap_series_cards.py` 生成，⛔ 请勿手改。*
"""


def parse():
    """解析总集 §16 的条目。返回 [(编号, 标题, {①..④: 文本})]"""
    text = SRC.read_text(encoding="utf-8")
    # §16 段：从 "## 16." 到下一个 "## 17."
    m = re.search(r"^## 16\.", text, re.M)
    if not m:
        return []
    start = m.start()
    m2 = re.search(r"^## 17\.", text[m.end():], re.M)
    end = m.end() + (m2.start() if m2 else len(text) - m.end())
    sec = text[start:end]

    items = []
    # 条目标题：`#### P-A1　标题`（全角空格分隔）
    blocks = re.split(r"(?=^####\s+P-[A-G]\d+)", sec, flags=re.M)
    for b in blocks:
        hm = re.match(r"^####\s+(P-[A-G]\d+)\s*[　\s]\s*(.+)", b)
        if not hm:
            continue
        cid, title = hm.group(1), hm.group(2).strip()
        fields = {}
        for label, key in (("① 构造", "construct"), ("② 推理链", "chain"),
                           ("③ 否证", "refute"), ("④ 留档价值", "value")):
            fm = re.search(r"\*\*" + re.escape(label) + r"\*\*[：:]\s*(.+)", b)
            fields[key] = fm.group(1).strip() if fm else ""
        items.append((cid, title, fields))
    return items


def main():
    items = parse()
    print(f"解析到 {len(items)} 条")
    if not items:
        print("⛔ 零命中——请检查总集 §16 的标题格式")
        return 1

    # 总览表
    lines = [HEADER]
    lines.append("| 编号 | 标题 | 圣经写法 |\n|---|---|---|\n")
    for cid, title, _f in items:
        bible = cid.replace("P-", "A-P-", 1)
        lines.append(f"| `{cid}` | {title} | `{bible}` |\n")
    lines.append("\n---\n\n## 一、逐条卡片（四段式）\n\n")

    for cid, title, f in items:
        bible = cid.replace("P-", "A-P-", 1)
        lines.append(f"#### {cid}　{title} ｜ 圣经写作 `{bible}`\n\n")
        lines.append(f"【构造】{f['construct']}\n\n")
        lines.append(f"【推理链】{f['chain']}\n\n")
        lines.append(f"【否证】{f['refute']}\n\n")
        lines.append(f"【留档价值】{f['value']}\n\n")
        lines.append(f"【实装】载体=档案页「解答」（只读） ｜ 门控=logic_graduation_viewed ｜ "
                     f"驱动=— ｜ 状态=已登记（{bible}）\n\n")
        lines.append("---\n\n")

    lines.append(FOOTER.format(n=len(items)))
    OUT.write_text("".join(lines), encoding="utf-8", newline="")
    print(f"✅ 已写入 {OUT.name}（{len(items)} 条）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
