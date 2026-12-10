# -*- coding: utf-8 -*-
"""P1 后续：把四个团队层字段的指针由「共享一节」改为「各自精确指向」。

前一步 fix_team_rules_p1.py 里 qualityGates 与 blockedConditions 共用了同一条
（同时提「质量门槛」「阻塞条件」两节），workflow 与 reviewRules 也共用一条。
指针应当精确——否则某字段改动后，读者无法判断该看哪一节。
"""
import hashlib
import json
from pathlib import Path

CFG = Path.home() / ".box-agent" / "config" / "expert-profiles.json"
BASE = "`.dsh/skills/game-dev-expert-team/SKILL.md` §十一"

LIM = {"qualityGates": 420, "blockedConditions": 420, "reviewRules": 520, "workflow": 520}


def main():
    data = json.loads(CFG.read_text(encoding="utf-8"))
    t = data["teams"][0]

    t["qualityGates"] = [f"质量门槛判据：见 {BASE} 的「11.1 质量门槛」，以文件为准、此处不复述。"]
    t["blockedConditions"] = [f"阻塞条件判据：见 {BASE} 的「11.2 阻塞条件」，以文件为准、此处不复述。"]
    t["workflow"] = [f"工作流：见 {BASE} 的「11.4 工作流」，以文件为准、此处不复述。"]

    keep = [s for s in (t.get("reviewRules") or []) if "§十一" not in s]
    t["reviewRules"] = keep + [f"复核规则：见 {BASE} 的「11.3 复核规则」，以文件为准、此处不复述。"]

    for k, lim in LIM.items():
        for s in t[k]:
            if len(s) > lim:
                print(f"❌ {k} 单条 {len(s)} > {lim}")
                return 1

    out = json.dumps(data, ensure_ascii=False, indent=2)
    tmp = CFG.with_name(CFG.name + ".p1fix2.tmp")
    tmp.write_text(out, encoding="utf-8", newline="\n")
    tmp.replace(CFG)

    print("已精确化  大小:", CFG.stat().st_size,
          "| md5:", hashlib.md5(CFG.read_bytes()).hexdigest()[:12])
    for k in LIM:
        print(f"\n{k} ({len(t[k])} 条):")
        for s in t[k]:
            print("   ·", s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
