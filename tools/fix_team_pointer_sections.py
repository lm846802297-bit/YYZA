# -*- coding: utf-8 -*-
"""修团队层 4 条指针的小节标题：补齐文件里的真实后缀。

缺陷（2026-10-25 由 check_expert_team_pointers.py 抓到）：
  P1 写的指针是「11.1 质量门槛」，但 SKILL.md 的真实标题是
  「11.1 质量门槛（qualityGates）」⇒ 逐字比对不成立。

  这属于「指针承诺的小节名与实际不符」——正是复核文档 §缺陷 2 的同类问题
  （08 号那次是「核心判据表」不存在），我在 P1 又犯了一次。

做法：把 4 条指针的小节名改成文件里的完整标题（含括号后缀）。
⛔ 不改 SKILL.md（文件是对的，指针是错的）。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from wb_io import read_norm, write_checked  # noqa: E402

CFG = Path.home() / ".box-agent" / "config" / "expert-profiles.json"
SKILL_REL = ".dsh/skills/game-dev-expert-team/SKILL.md"

FIX = {
    "qualityGates": ("11.1 质量门槛", "11.1 质量门槛（qualityGates）"),
    "blockedConditions": ("11.2 阻塞条件", "11.2 阻塞条件（blockedConditions）"),
    "reviewRules": ("11.3 复核规则", "11.3 复核规则（reviewRules）"),
    "workflow": ("11.4 工作流", "11.4 工作流（workflow）"),
}


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    text, eol, raw = read_norm(CFG)
    data = json.loads(text)
    team = data["teams"][0]

    # 先确认 SKILL.md 里这 4 个标题确实存在（防「改了指针却指向不存在的标题」）
    skill = (ROOT / SKILL_REL).read_text(encoding="utf-8")
    for old, new in FIX.values():
        if f"### {new}" not in skill:
            print(f"⛔ SKILL.md 里不存在标题「### {new}」——先核对文件再改指针")
            return 1

    changed = []
    for key, (old_sec, new_sec) in FIX.items():
        arr = team.get(key) or []
        new_arr = []
        for s in arr:
            if f"「{old_sec}」" in s and f"「{new_sec}」" not in s:
                s2 = s.replace(f"「{old_sec}」", f"「{new_sec}」")
                changed.append((key, s, s2))
                new_arr.append(s2)
            else:
                new_arr.append(s)
        team[key] = new_arr

    print("= = = 改动 = = =")
    for key, a, b in changed:
        print(f"\n[{key}]")
        print("  旧:", a)
        print("  新:", b)
    print(f"\n共 {len(changed)} 条")

    if args.dry_run:
        print("\n（dry-run，未落盘）")
        return 0

    out = json.dumps(data, ensure_ascii=False, indent=2)
    write_checked(
        str(CFG), out, eol, expect_delta=0, backup_tag="ptrfix",
        must_contain=("11.1 质量门槛（qualityGates）",),
    )
    print("\n已落盘 大小:", CFG.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
