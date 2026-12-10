# -*- coding: utf-8 -*-
"""B 方案：专家级 outputFormat 由「死配置」改为指向席位卡产出契约的指针。

背景（实测，见 docs/02_系统设计/调查_outputFormat失效影响与修法_20261025.md）：
  - 专家级 outputFormat **不进模型上下文**（9 席原文在 system 中 0 次命中）
  - 席位卡 `## 产出契约` 是另一套、且更严的格式，且正常注入
  - 于是 JSON 那套成了白写的死配置，还会误导维护者「改了 outputFormat 就改了格式」

做法：9 名成员各改一句指针，指向自己席位卡的产出契约节。
⛔ 不动席位卡一个字（那套更严的格式继续生效）。
⛔ 不动主理人（它无席位卡；且其 outputFormat 与团队层 outputFormat 同值，
   无法区分那 1 次注入来自哪个字段，改它有回归风险）。

上限：cleanLine(input.outputFormat, 220) ⇒ 指针须 ≤220 字符，脚本写前自检。
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = Path.home() / ".box-agent" / "config" / "expert-profiles.json"
LIMIT = 220
SECTION_KEYS = ["产出契约", "判定产出"]


def section_title(path: Path):
    """返回该文件里产出契约节的实际标题（08 号叫「判定产出」）。"""
    lines = path.read_text(encoding="utf-8").split("\n")
    in_code = False
    for ln in lines:
        if ln.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or not ln.startswith("## "):
            continue
        if any(k in ln for k in SECTION_KEYS):
            return ln[3:].strip()
    return None


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    raw = CFG.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    plan, errs = [], []

    for e in data["experts"]:
        arr = e.get("visibleRules") or [""]
        m = re.search(r"`([^`]+\.md)`", arr[0]) if arr else None
        if not m:
            plan.append((e["name"], "跳过（无席位卡指针，主理人）", None))
            continue
        rel = m.group(1)
        f = ROOT / rel
        title = section_title(f) if f.is_file() else None
        if not title:
            errs.append(f"{e['name']}: 找不到产出契约节 ({rel})")
            continue
        new = f"交付格式见 `{rel}`「{title}」，以文件为准、此处不复述。"
        if len(new) > LIMIT:
            errs.append(f"{e['name']}: 指针 {len(new)} > {LIMIT}")
            continue
        plan.append((e["name"], e.get("outputFormat"), new))

    print("= = = 改动计划 = = =")
    for name, old, new in plan:
        print(f"\n--- {name}")
        print("  旧:", old)
        print("  新:", new)
        if new:
            print(f"  （{len(new)} 字符 / 上限 {LIMIT}）")

    if errs:
        print("\n⛔ 自检未过：")
        for x in errs:
            print("   -", x)
        return 1

    if args.dry_run:
        print("\n（dry-run，未落盘）")
        return 0

    bak = CFG.with_name(CFG.name + ".bak_p3fmt_20261025")
    if not bak.exists():
        shutil.copy2(CFG, bak)
        print("\n备份:", bak.name)

    for name, old, new in plan:
        if new is None:
            continue
        for e in data["experts"]:
            if e["name"] == name:
                e["outputFormat"] = new

    out = json.dumps(data, ensure_ascii=False, indent=2)
    tmp = CFG.with_name(CFG.name + ".p3fmt.tmp")
    tmp.write_text(out, encoding="utf-8", newline="\n")
    tmp.replace(CFG)

    print("已落盘  大小:", CFG.stat().st_size,
          "| md5:", hashlib.md5(CFG.read_bytes()).hexdigest()[:12])
    return 0


if __name__ == "__main__":
    sys.exit(main())
