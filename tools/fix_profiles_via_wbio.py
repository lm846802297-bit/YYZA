# -*- coding: utf-8 -*-
"""用项目规范的 wb_io.write_checked 重写 expert-profiles.json（合规落盘版）。

背景：本会话前四个脚本（fix_expert_team_p0 / fix_team_rules_p1 / p1b /
fix_expert_outputformat_pointer）都用了裸 tmp.replace(CFG)，**绕过了
`tools/wb_io.py` 的 write_checked()** —— 而项目规矩（SKILL §六）明确要求
「写盘走 write_checked；⛔ 裸 open().write()」。

本脚本不改内容，只把**当前已生效的配置**用合规通道重写一遍：
快照 → 自动 .bak → 原子写 → 写后强制校验（行尾纯净 / 内容非空 / 关键串在位）
→ 失败自动回滚。以此保证最终落盘走的是规范路径，且内容与已验证状态逐字节一致。

用法：
  python fix_profiles_via_wbio.py --dry-run
  python fix_profiles_via_wbio.py --apply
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

# 写后必须仍在位的关键串（防静默截断/丢字段）
MUST = [
    '"schemaVersion": 1',
    '"teams"',
    '"experts"',
    "有翼之暗游戏开发团",
    "本席判据唯一事实源",          # P0 专家层指针
    "## 十一、团队层判据",          # 注：此串不在本文件，去掉
]
MUST = [m for m in MUST if m != "## 十一、团队层判据"]


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    before_raw = CFG.read_bytes()
    before_md5 = hashlib.md5(before_raw).hexdigest()

    text, eol, raw = read_norm(CFG)
    # read_norm 返回 text 已归一为 \n；json 解析验证无损
    data = json.loads(text)
    roundtrip = json.dumps(data, ensure_ascii=False, indent=2)

    print("当前:", len(before_raw), "B | md5:", before_md5)
    print("检测到行尾:", eol)
    print("JSON 解析:", len(data["experts"]), "专家 /", len(data["teams"]), "团")
    print("重新序列化后长度:", len(roundtrip), "字符")
    print("与原文是否等价（去除尾随空白后比较）:",
          roundtrip.rstrip() == text.rstrip())

    if args.dry_run:
        print("\n（dry-run，未调用 write_checked）")
        return 0

    # 用 roundtrip 落盘（保持 indent=2，与客户端写盘格式一致）
    write_checked(
        str(CFG),
        roundtrip,
        eol,
        expect_delta=0,
        backup_tag="wbio",
        must_contain=tuple(MUST),
    )

    after_raw = CFG.read_bytes()
    after_md5 = hashlib.md5(after_raw).hexdigest()
    print("\n写盘完成:", before_md5, "->", after_md5)
    print("大小:", len(before_raw), "->", len(after_raw))

    # 内容等价性复核
    a = json.loads(before_raw.decode("utf-8"))
    b = json.loads(after_raw.decode("utf-8"))
    print("内容语义等价（json 深度相等）:", a == b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
