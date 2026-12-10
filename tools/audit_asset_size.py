# -*- coding: utf-8 -*-
"""
包体积审计脚本 - EP-01 S10
审计 YYZA/game/ 总体积并输出分类明细
（ADR-008 §10 修订：2026-09-12 主人裁定取消硬门，仅记录、不判罚）
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME_DIR = os.path.join(BASE, 'YYZA', 'game')

def audit():
    total = 0
    breakdown = {}
    
    for root, dirs, files in os.walk(GAME_DIR):
        for f in files:
            path = os.path.join(root, f)
            try:
                size = os.path.getsize(path)
                total += size
                ext = os.path.splitext(f)[1].lower()
                breakdown[ext] = breakdown.get(ext, 0) + size
            except OSError:
                continue
    
    total_mb = total / 1024 / 1024
    print(f"总包体积: {total_mb:.1f} MB")
    print(f"\n分类明细 (Top 10):")
    for ext, size in sorted(breakdown.items(), key=lambda x: -x[1])[:10]:
        print(f"  {ext or '(无扩展名)'}: {size / 1024 / 1024:.1f} MB")
    
    # ADR-008 §10（2026-09-12 主人裁定）：硬门已取消，以下仅作参考线，不判罚
    HARD_LIMIT_MB = 550  # 历史参考值（原硬门，已取消）
    if total_mb > HARD_LIMIT_MB:
        overage = total_mb - HARD_LIMIT_MB
        print(f"\nℹ️ 参考: 总包 {total_mb:.1f} MB 超出原 550MB 参考线 {overage:.1f} MB")
        print("    （无硬门，仅记录；ADR-008 §10。如需缩包，BGM→OGG 转码为最优先零痛杠杆）")
    else:
        margin = HARD_LIMIT_MB - total_mb
        print(f"\nℹ️ 参考: 总包 {total_mb:.1f} MB，低于原 550MB 参考线 {margin:.1f} MB")
        print("    （无硬门，仅记录；ADR-008 §10）")
    return True

if __name__ == '__main__':
    audit()
