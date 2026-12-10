# -*- coding: utf-8 -*-
"""tools/check_investigation_map_complete.py —— 地图卡「✓ 已调查」口径静态扫描

判据（2026-11-16 主人点名）：
  凡 `investigation_map.rpy` 的卡片，其对应现场（`investigation_sites.rpy`）有
  `required` 线索，`complete_check` 就必须是 `investigation_required_all('<site>')`；
  仍写单线索 `has('H18')` / `has('H29')` / `has('H12')` / `has('H36')` 等 ⇒ FAIL，
  防止未来新增卡退回「只拿一条就显示已调查」。

为什么需要：`check_leave_fallback_probe.py` 只覆盖四个已知 id；本器扫**全表**，
是静态面，慢探针是运行时面，两者互补。

退出码：0＝全部合规；1＝有单线索卡（逐条点名）；2＝数据表解析失败/扫描面为空。
⛔ 不 import Ren'Py：`.rpy` 里的 `define X = {...}` 用括号配对＋ast.literal_eval 读。
"""
import argparse
import ast
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REL_MAP = os.path.join("YYZA", "game", "data", "investigation_map.rpy")
REL_SITES = os.path.join("YYZA", "game", "data", "investigation_sites.rpy")


def extract_dict(text, name):
    """从 `define NAME = {...}` 里抠出 dict 字面量（忽略字符串/注释里的花括号）。"""
    m = re.search(r"%s\s*=\s*\{" % re.escape(name), text)
    if not m:
        return None
    start = text.index("{", m.start())
    depth = 0
    quote = None
    esc = False
    comment = False
    i = start
    while i < len(text):
        ch = text[i]
        if comment:
            if ch == "\n":
                comment = False
        elif quote:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif quote in ("'''", '"""'):
                if text.startswith(quote, i):
                    quote = None
                    i += 2
            elif ch == quote:
                quote = None
        else:
            if ch == "#":
                comment = True
            elif ch in ("'", '"'):
                if text.startswith(ch * 3, i):
                    quote = ch * 3
                    i += 2
                else:
                    quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return ast.literal_eval(text[start:i + 1])
        i += 1
    return None


def load_data(root):
    with open(os.path.join(root, REL_MAP), "r", encoding="utf-8") as f:
        map_text = f.read()
    with open(os.path.join(root, REL_SITES), "r", encoding="utf-8") as f:
        sites_text = f.read()
    return extract_dict(map_text, "INVESTIGATION_MAP"), extract_dict(sites_text, "INVESTIGATION_SITES")


def check(root):
    mapping, sites = load_data(root)
    if not mapping or not sites:
        print("FAIL 数据表解析失败（map=%r sites=%r）" % (bool(mapping), bool(sites)))
        return 2

    violations = []
    checked = 0
    for day, cards in mapping.items():
        for card in cards or []:
            cid = card.get("id") or "?"
            sid = card.get("site_id") or cid
            site = sites.get(sid)
            expr = (card.get("complete_check") or "").strip()

            if site is None:
                # 未登记现场：若单线索 has() 恰好落在某个有 required 的现场，仍算违规
                m = re.fullmatch(r"has\(\s*['\"]([^'\"]+)['\"]\s*\)", expr)
                if m:
                    owners = [k for k, v in sites.items()
                              if v.get("required") and m.group(1) in v.get("required")]
                    if owners:
                        violations.append(
                            "%s/%s：卡 id 未登记 site_id，单线索 has('%s') 命中现场 %s 的 required"
                            % (day, cid, m.group(1), "/".join(sorted(owners))))
                continue

            required = site.get("required") or []
            if not required:
                continue
            checked += 1
            want = re.compile(r"investigation_required_all\(\s*['\"]%s['\"]\s*\)" % re.escape(sid))
            if not want.search(expr):
                violations.append(
                    "%s/%s：现场 %s 有 required=%s，complete_check 仍是 %r（应为 investigation_required_all('%s')）"
                    % (day, cid, sid, required, expr, sid))

    print("扫描：%d 张含 required 的卡；违规 %d 条" % (checked, len(violations)))
    for v in violations:
        print("  ❌ " + v)
    if violations:
        print("FAIL —— 单线索口径会让玩家只拿一条就看到「✓ 已调查」")
        return 1
    if checked == 0:
        print("FAIL 扫描面为空（没有任何含 required 的卡）")
        return 2
    print("✅ PASS —— 所有含 required 的卡均用 investigation_required_all()")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=PROJ)
    args = ap.parse_args()
    return check(os.path.abspath(args.root))


if __name__ == "__main__":
    sys.exit(main())
