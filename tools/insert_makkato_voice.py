# -*- coding: utf-8 -*-
"""在 makkato 台词前批量插入 voice 语句（接入 Ren'Py 配音）。

依据：C:\\yyza_tts\\scripts\\makkato_all_lines.csv（file, line, text, out_name）
插法：目标 say 行的前一行插入 `    voice "audio/voice/makkato/{out_name}.ogg"`
幂等：目标行前一行已是本管线 voice 语句则跳过
顺序：每文件内行号降序插入（避免行号偏移）
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import csv
import io
import os
from collections import defaultdict

CSV_PATH = r"C:/yyza_tts/scripts/makkato_all_lines.csv"
GAME_DIR = r"C:/Users/84680/Desktop/有翼之暗开发项目（副本）/YYZA/game"
VOICE_PREFIX = 'voice "audio/voice/makkato/'


def main():
    rows = list(csv.DictReader(io.open(CSV_PATH, encoding="utf-8")))
    by_file = defaultdict(list)
    for r in rows:
        by_file[r["file"]].append((int(r["line"]), r["out_name"], r["text"]))

    total = 0
    for fname, items in by_file.items():
        path = os.path.join(GAME_DIR, "script", fname)
        with open(path, "r", encoding="utf-8", newline="") as f:
            lines = f.readlines()
        # 行号降序
        items.sort(key=lambda x: x[0], reverse=True)
        inserted_in_file = 0
        for lineno, out_name, text in items:
            idx = lineno - 1  # 0-based
            if idx < 0 or idx >= len(lines):
                print(f"  !! {fname}:{lineno} 越界跳过: {text[:20]}")
                continue
            prev = lines[idx - 1] if idx - 1 >= 0 else ""
            if prev.lstrip().startswith(VOICE_PREFIX):
                continue  # 已插过，幂等
            indent = lines[idx][: len(lines[idx]) - len(lines[idx].lstrip())]
            voice_stmt = f"{indent}{VOICE_PREFIX}{out_name}.ogg\"\n"
            lines.insert(idx, voice_stmt)
            inserted_in_file += 1
            total += 1
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.writelines(lines)
        print(f"{fname}: 插入 {inserted_in_file} / {len(items)}")

    print(f"\n总计插入 {total} 条 voice 语句（目标 {len(rows)}）")


if __name__ == "__main__":
    main()