#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_solution_map.py —— 解答卡实装地图生成器（v2 配套）

用途：解析 8 个卡库 md 的假设卡（ID/标题/性质/【实装】五元组），
生成机器可读的实装地图 JSON——实装时程序直接消费（查载体/挂点/门控/驱动/状态），
不再需要人肉翻文档。

输出：docs/_work/solution_map.json
  { "<库别名>": { "<卡ID>": { "title":…, "nature":…,
      "carrier":…, "mount":…, "gate":…, "drive":…, "status":… } } }

只读卡库，不改任何游戏文件。退出码＝解析异常数（0＝成功）。
"""


import json
import os as _os_g
import sys as _sys_g
_sys_g.path.insert(0, _os_g.path.dirname(_os_g.path.abspath(__file__)))
from argv_guard import guard  # noqa: E402  判据 36as：⛔ 未知参数不得静默落进写盘路径
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

import wb_io  # 同目录（sys.path[0]＝tools/）：行尾自适应的安全写盘（判据 35we）

ROOT = Path(__file__).resolve().parent.parent
LIBS = [
    ("U1",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库.md"),
    ("U2",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-2.md"),
    ("U3",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-3.md"),
    ("U4",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-4.md"),
    ("U5",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-5.md"),
    ("U6",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-6.md"),
    ("U7",  ROOT / "脚本/真相圣经/有翼之暗_伪解答库_U-7.md"),
    ("P",   ROOT / "脚本/真相圣经/有翼之暗_伪解答库_P系列.md"),
]
OUT = ROOT / "docs/_work/solution_map.json"
CARD = re.compile(r"^####\s+(.+?)\s*｜(.+)$")
FIELDS = {"载体": "carrier", "挂点": "mount", "门控": "gate", "驱动": "drive", "状态": "status"}


def parse_card(lines, i):
    """从第 i 行（#### 标题）解析一张卡，返回 (card_dict, 下一 i)。"""
    m = CARD.match(lines[i])
    card = {"title": m.group(1).strip(), "nature": m.group(2).strip()}
    j = i + 1
    while j < len(lines) and not lines[j].startswith("####") and not lines[j].startswith("## "):
        ln = lines[j].strip()
        if ln.startswith("【实装】"):
            body = ln.lstrip("【实装】").strip()
            for part in body.split("｜"):
                for f_en, k in FIELDS.items():
                    if part.strip().startswith(f_en + "="):
                        card[k] = part.strip()[len(f_en) + 1:].strip()
        j += 1
    return card, j


def main():
    errors = 0
    result = {}
    for alias, path in LIBS:
        if not path.exists():
            print(f"⛔ 缺文件: {path.name}")
            errors += 1
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        lib = {}
        i = 0
        while i < len(lines):
            if CARD.match(lines[i]):
                card, i = parse_card(lines, i)
                cid = card["title"].split("·")[0].strip()
                cid = re.sub(r"^U\d-", "", cid)          # U2-W6 → W6（统一无案前缀）
                if cid in lib:                            # P5-b 等同名卡：用括注消歧
                    suffix = re.search(r"（(.+?)）", card["title"])
                    cid = cid + "（" + (suffix.group(1) if suffix else "b") + "）"
                lib[cid] = card
            else:
                i += 1
        result[alias] = lib
        print(f"{alias}: {len(lib)} 卡")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # 🔴 判据 35we：⛔ 用 write_text 默认行尾（Windows ⇒ CRLF）；行尾自适应写盘
    wb_io.write_auto(str(OUT), json.dumps(result, ensure_ascii=False, indent=1),
                     backup_tag="gensm")
    total = sum(len(v) for v in result.values())
    print(f"✅ 输出 {OUT.relative_to(ROOT)}（{total} 卡）")
    return errors


if __name__ == "__main__":
    guard()   # 🔴 判据 36as
    sys.exit(main())
