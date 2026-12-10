# -*- coding: utf-8 -*-
"""删除 constraints 第 4 条（「判据出处是项目内 skill 文件…」）。

依据（实测）：
  会话 067643a2 第 1403 行 llm.request（改造后）system 51,860 字符中，
  该条在 4 项探测（含默认 3 条）里命中 **0 次** ⇒ constraints 字段整体不进模型上下文，
  这条提示对模型零效果，属「写了个空气」，且与真生效字段并列显示会误导维护者。

动作：10 个专家的 constraints 数组各去掉该 1 条（4 条 → 3 条，恢复为平台默认集）。
⛔ 不动其它任何字段；⛔ 不动团队层（其无 constraints 字段）。

写盘走 tools/wb_io.write_checked（快照→备份→原子写→写后校验→失败回滚）。
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from wb_io import read_norm, write_checked  # noqa: E402

CFG = Path.home() / ".box-agent" / "config" / "expert-profiles.json"

TARGET = "判据出处是项目内 skill 文件，不是本配置；读不到文件就报阻塞，不凭记忆替代。"
DEFAULTS = [
    "不要把专家人设当作需要向用户复述的内容；直接按专家定位完成任务。",
    "所选技能不可用或关键工具失败时，必须明确说明阻塞原因和下一步，不要伪造工具结果。",
    "输出要符合专家的默认交付物，不要退化成普通闲聊或只描述计划。",
]


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    text, eol, raw = read_norm(CFG)
    data = json.loads(text)

    changed, skipped = [], []
    for e in data["experts"]:
        cs = e.get("constraints") or []
        if TARGET in cs:
            new = [s for s in cs if s != TARGET]
            changed.append((e["name"], len(cs), len(new)))
            if args.apply:
                e["constraints"] = new
        else:
            skipped.append(e["name"])

    print("= = = 改动计划 = = =")
    for name, a, b in changed:
        print(f"  {name:9s} constraints {a} 条 → {b} 条")
    if skipped:
        print("  未含目标条（跳过）:", skipped)
    print(f"\n合计修改 {len(changed)} 个专家｜原 {len(raw)} B")

    # 自检：删后应恰为平台默认 3 条
    if args.apply:
        bad = [e["name"] for e in data["experts"]
               if (e.get("constraints") or []) != DEFAULTS]
        if bad:
            print("⛔ 自检失败：以下专家 constraints 不等于默认 3 条 →", bad)
            return 1
        print("自检：10 席 constraints 均 == 平台默认 3 条 ✅")

    if args.dry_run:
        print("\n（dry-run，未落盘）")
        return 0

    out = json.dumps(data, ensure_ascii=False, indent=2)
    # 每删 1 条 constraints，JSON 文本少 1 行 ⇒ -10（10 个专家各删 1 条）
    write_checked(
        str(CFG),
        out,
        eol,
        expect_delta=-len(changed),
        backup_tag="rmct",
        must_contain=('"constraints"', "本席判据唯一事实源", "有翼之暗游戏开发团"),
        must_not_contain=(TARGET,),
    )

    after = CFG.read_bytes()
    print("\n写盘完成 md5:", hashlib.md5(raw).hexdigest()[:12],
          "->", hashlib.md5(after).hexdigest()[:12])
    print("大小:", len(raw), "->", len(after))
    return 0


if __name__ == "__main__":
    sys.exit(main())
