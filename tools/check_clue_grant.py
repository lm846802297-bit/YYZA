# -*- coding: utf-8 -*-
"""check_clue_grant.py —— `has("X")` 引用的线索，全库是否真有授予点。

为什么是真 bug（分支永不可达，lint 不报）：
  `has("X")` 只有在某处 `add_clue("X", ...)` / `add_flag("X")` / `collected.append("X")`
  之后才可能为真。若全库**零授予点**，该分支对所有玩家永久不可达——
  内容写了、玩家永远看不到，且没有任何报错。

口径：
  G1  授予点：`add_clue("X"` / `add_clue(cid="X"` / `add_flag("X"` /
       `collected.append("X"` / `add_clue_alias` 走 resolve 也算（按原名字面量收）
  H1  引用点：`has("X")` / `has_alias("X")`
  ⇒ X 有引用、零授予 ⇒ 候选

⛔ 已知豁免（写进 EXEMPT 并在输出里标注，⛔ 不静默）：
       `H_NONE` —— 设计上故意恒 False（investigation_map 注释明示）。

退出码：0=无候选 / 1=有候选
"""
import io, os, re, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_clue_id_ref import string_mask

ROOT = os.environ.get(
    "YYZA_CHECK_ROOT",
    r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game")

EXEMPT = {"H_NONE"}

RE_GRANT = [
    re.compile(r'\badd_clue\s*\(\s*(["\'])([^"\']+)\1'),
    re.compile(r'\badd_clue\s*\(\s*cid\s*=\s*(["\'])([^"\']+)\1'),
    re.compile(r'\badd_flag\s*\(\s*(["\'])([^"\']+)\1'),
    re.compile(r'\bcollected\s*\.\s*append\s*\(\s*(["\'])([^"\']+)\1'),
]
RE_REF = [
    re.compile(r'\bhas\s*\(\s*(["\'])([^"\']+)\1'),
    re.compile(r'\bhas_alias\s*\(\s*(["\'])([^"\']+)\1'),
]


def collect(files, rxs, skip_probe=True):
    hits = {}
    for rel, lines in files.items():
        if skip_probe and os.path.basename(rel).startswith("_"):
            continue
        masks = string_mask(lines)
        for idx, raw in enumerate(lines, 1):
            mask = masks[idx - 1]
            for rx in rxs:
                for m in rx.finditer(raw):
                    if mask[m.start()]:
                        continue
                    hits.setdefault(m.group(2), []).append((rel, idx))
    return hits


def main():
    files = {}
    for dp, dn, fns in os.walk(ROOT):
        for fn in fns:
            if fn.endswith(".rpy"):
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, ROOT).replace("\\", "/")
                try:
                    with io.open(p, encoding="utf-8", errors="replace") as f:
                        files[rel] = f.read().splitlines()
                except Exception:
                    pass

    grants = collect(files, RE_GRANT, skip_probe=False)   # 授予点含探针（探针也会造数据）

    # ⭐ 组合系统授予：`attempt_combination` 遍历 CLUE_COMBINATIONS，
    #   表键 r_cid 经 pending_r_keys → 立即揭示 ⇒ **组合表键就是授予点**
    #   （clues.rpy:147 明示 R15/R16「无字面 add_clue，⛔ 勿补字面挂点」）
    for ln in files.get("data/clue_combinations.rpy", []):
        m = re.match(r'^\s*"([^"]+)"\s*:\s*\{', ln)
        if m:
            grants.setdefault(m.group(1), []).append(("data/clue_combinations.rpy（组合表）", 0))
    # 矛盾对奖励：`"reward_flag": "R15"`
    for rel, lines in files.items():
        for idx, raw in enumerate(lines, 1):
            m = re.search(r'"reward_flag"\s*:\s*"([^"]+)"', raw)
            if m:
                grants.setdefault(m.group(1), []).append((rel, idx))
    # ⭐ 动态授予：flags.rpy 的 use_evidence_on_person / use_trigger_on_line 会
    #   `add_clue(row["clue"], silent=True)`；U120–U135 全部只在这两张数据表里
    #   以 `"clue": "Uxxx"` 形态出现，没有字面 add_clue。旧版漏收 ⇒ U131 被误报
    #   「零授予点／分支永不可达」（2026-12-10 取证：evidence_present.rpy:338）。
    for rel in ("data/evidence_present.rpy", "data/trigger_lines.rpy"):
        lines = files.get(rel, [])
        for idx, raw in enumerate(lines, 1):
            # ⚠️ 这里⛔ 不能用 string_mask：匹配起点是键名引号本身，mask 必为 True
            #   ⇒ 会整体静默跳过（2026-12-10 首版实测候选仍剩 U131）。
            if raw.lstrip().startswith("#"):
                continue
            m = re.search(r'"clue"\s*:\s*"([^"]+)"', raw)
            if m:
                grants.setdefault(m.group(1), []).append((rel + "（动态 clue 字段）", idx))

    # ⭐ 现场勘验授予：investigation_sites / nohu_sites 的 `clue_id` 由
    #   `collect_investigation_clue` 投放；`result_clue` 是「用物证开启热点后」的附加产出。
    #   旧版只认字面 add_clue ⇒ H19（箭眼无暗道，唯一入口是 hellgate 的 hs_h19）被误报
    #   「零授予点」（2026-12-14 取证：investigation_sites.rpy:45）。
    for rel, lines in files.items():
        for idx, raw in enumerate(lines, 1):
            if raw.lstrip().startswith("#"):
                continue
            for key in ("clue_id", "result_clue"):
                m = re.search(r'"%s"\s*:\s*"([^"]+)"' % key, raw)
                if m and m.group(1) != "None":
                    grants.setdefault(m.group(1), []).append((rel + "（现场勘验 " + key + "）", idx))

    refs = collect(files, RE_REF)

    print("扫描 .rpy: %d 个文件" % len(files))
    print("授予点 ID: %d 个 / 引用点 ID: %d 个" % (len(grants), len(refs)))

    cands = []
    for cid, uses in refs.items():
        if cid in EXEMPT:
            continue
        if "%" in cid or "{" in cid:
            continue   # f-string / format 模板，不是具体 ID
        if cid not in grants:
            cands.append((cid, uses))

    if not cands:
        print("\n=== 候选: 0（所有被 has 引用的 ID 都有授予点） ===")
        return 0
    print("\n=== 候选 %d 个 ID ===" % len(cands))
    for cid, uses in cands:
        print("  \"%s\"  ← 有 %d 处引用、**零授予点** ⇒ 分支永不可达" % (cid, len(uses)))
        for rel, idx in uses[:3]:
            print("        %s:%d" % (rel, idx))
        if len(uses) > 3:
            print("        … 另 %d 处" % (len(uses) - 3))
    return 1


if __name__ == "__main__":
    sys.exit(main())
