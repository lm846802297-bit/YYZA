#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
提取拆分表.py —— 从 .rpy 剧本的 [PASSAGE] 元信息头自动生成《拆分全景表》。

用法：
    python 提取拆分表.py <脚本.rpy> [--out 输出.md] [--inventory 库存清单] [--inventory-total 380]

设计要点
--------
1. **字段顺序无关**：按 `# [PASSAGE] <name>` 头块切分（块 = 其后连续的 `#` 行），
   再在块内逐字段 re.search。容忍 `演出层`/`素材` 等任意附加行、任意字段顺序、CRLF。
   （旧版正则要求字段「连续且定序」，ch01 头块中间夹 演出层/素材 即整块失配 → 0 命中。）
2. **输出表**：`| # | passage | 原作位置 | 交互层 | 演出层 | 素材 | 产出 | 备注 |`
3. **演出层统计**：CG / AVG / 过场 / 暗线 段数。
4. **复用率三口径**（照抄 design/演出与分镜规范.md §4.3 / §5.3）：
   - 覆盖率       = 素材属于库存白的 CG 段 ÷ CG 段总数
   - 库存利用率   = distinct(素材) ÷ 库存总量（默认 380）
   - 平均复用     = CG 段数 ÷ distinct(素材)
   库存白名单来源：`--inventory <file>`（每行/CSV 一个 ASCII id）；未提供时 best-effort
   尝试从 `design/art-bible/资产规格与命名规范.md` 抽取 `cg_*` id。取不到则覆盖率记 n/a。
5. **节奏自检**：原 4 条 + 新增 2 条（连续 ≥4 段 CG 预警 / 演出层与冲击等级匹配）；
   并对后两条做**自动检测**，命中即在「自动预警」区列出。
6. **静默失败保险**：解析出的 passage 数 < 源码中 `[PASSAGE]` 标记数（或为 0）时，
   输出明确 WARN 并**以非零码退出**，绝不静默产出 0 行表。
7. **输出定向**：默认写到**本脚本所在目录**，不再污染 cwd；可用 `--out` 覆盖。

改造依据：design/演出与分镜规范.md §5.3（表头 +2 列 / 演出层统计 / 复用率三口径 / 自检两条）。
授权：team-lead（2026-09-10）——原 §5.3「不改脚本」铁律由工程侧解除。
"""
import io
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def _default_out_for(path):
    """根据输入脚本名推断输出文件名（防 clobber：ch01.rpy → _ch01.md）。"""
    base = os.path.basename(path)
    m = re.match(r'ch(\d+)\.rpy', base, re.I)
    if m:
        return os.path.join(SCRIPT_DIR, "拆分全景表_ch%s.md" % m.group(1))
    return os.path.join(SCRIPT_DIR, "拆分全景表.md")

DEFAULT_OUT = None  # 由 main 根据输入文件动态算
NAMING_DOC = os.path.join(os.path.dirname(os.path.dirname(SCRIPT_DIR)),
                          "design", "art-bible", "资产规格与命名规范.md")

_LAYER_SPLIT = re.compile(r'[｜|]')
_IS_EMPTY_ASSET = lambda s: (s is None) or (s.strip() in ("", "—", "-", "－"))


def _field(block_lines, key):
    """在块内按字段名取值（与顺序无关）。"""
    pat = re.compile(r'^\s*#\s*[^：:#]*?%s[　 ]*：(.*)$' % re.escape(key))
    for ln in block_lines:
        m = pat.match(ln)
        if m:
            return m.group(1).strip()
    return ""


def extract_rows(path):
    """返回 (rows, marker_count, label_count)。rows 为 dict 列表。"""
    src = io.open(path, encoding='utf-8-sig').read()
    lines = src.splitlines()

    rows = []
    marker_count = 0
    i = 0
    n = len(lines)
    while i < n:
        m = re.match(r'^\s*#\s*\[PASSAGE\]\s*(\w+)', lines[i])
        if not m:
            i += 1
            continue
        marker_count += 1
        name = m.group(1)
        block = []
        j = i + 1
        while (j < n and lines[j].lstrip().startswith('#')
               and not re.match(r'^\s*#\s*\[PASSAGE\]', lines[j])):
            block.append(lines[j])
            j += 1

        perf = _field(block, "演出层")
        parts = _LAYER_SPLIT.split(perf, 1)
        layer = parts[0].strip() if perf else ""
        asset = _field(block, "素材")
        rows.append({
            "name": name,
            "src": _field(block, "原作位置"),
            "inter": _field(block, "交互层"),
            "perf": perf.strip(),
            "layer": layer,
            "sub": parts[1].strip() if len(parts) > 1 else "",
            "asset": "" if _IS_EMPTY_ASSET(asset) else asset,
            "prod": _field(block, "产出"),
            "note": _field(block, "备注"),
        })
        i = j

    label_count = len(re.findall(r'^\s*label\s+\w+', src, re.M))
    return rows, marker_count, label_count


def load_inventory(explicit):
    """返回 (whitelist:set, source_desc)。取不到返回 (None, desc)。"""
    if explicit:
        if not os.path.isfile(explicit):
            return None, "指定清单不存在：%s" % explicit
        ids = set()
        for line in io.open(explicit, encoding='utf-8-sig'):
            for tok in re.split(r'[,\t; ]+', line.strip()):
                if tok:
                    ids.add(tok.strip())
        return (ids or None), "指定清单：%s（%d id）" % (os.path.basename(explicit), len(ids))
    if os.path.isfile(NAMING_DOC):
        txt = io.open(NAMING_DOC, encoding='utf-8-sig').read()
        ids = set(re.findall(r'\b(cg_[a-z][a-z0-9_]*?_\d{2})\b', txt))
        if ids:
            return ids, "自动抽取自 %s（%d id）" % (os.path.basename(NAMING_DOC), len(ids))
    return None, "未找到可用库存清单（覆盖率记 n/a）"


def build_markdown(path, rows, marker_count, label_count, whitelist, inv_desc, inv_total):
    from collections import Counter

    cg = [r for r in rows if r["layer"] == "CG"]
    avg = [r for r in rows if r["layer"] == "AVG"]
    gc = [r for r in rows if r["layer"] == "过场"]
    dark = [r for r in rows if r["layer"] == "暗线"]

    assets = [r["asset"] for r in rows if r["asset"]]
    distinct = sorted(set(assets))
    refs = len(assets)
    uniq = len(distinct)

    # 复用率
    if whitelist:
        hit = sum(1 for r in cg if r["asset"] and r["asset"] in whitelist)
        cov = ("%.1f%%（%d/%d）" % (100.0 * hit / len(cg), hit, len(cg))) if cg else "n/a"
    else:
        cov = "n/a（%s）" % inv_desc
    inv_util = "%.1f%%（%d/%d）" % (100.0 * uniq / inv_total, uniq, inv_total) if inv_total else "n/a"
    avg_reuse = ("%.2f（%d/%d）" % (float(len(cg)) / uniq, len(cg), uniq)) if uniq else "n/a"
    tag_rate = "%.1f%%（%d/%d）" % (100.0 * refs / len(rows), refs, len(rows)) if rows else "n/a"

    rows_txt = [
        u'# 拆分全景表（自动从脚本提取）',
        u'',
        u'> 数据源：`%s`' % os.path.basename(path),
        u'> 生成方式：`python 提取拆分表.py %s`' % os.path.basename(path),
        u'> 口径：design/演出与分镜规范.md §4.3 / §5.3',
        u'',
        u'| # | passage | 原作位置 | 交互层 | 演出层 | 素材 | 产出 | 备注 |',
        u'|---|---|---|---|---|---|---|---|',
    ]
    def esc(*vals):
        return [v.replace('|', '\\|') for v in vals]

    for k, r in enumerate(rows, 1):
        c = esc(r["src"], r["inter"], r["perf"], r["asset"] or "—", r["prod"], r["note"])
        rows_txt.append(u'| %d | `%s` | %s | %s | %s | %s | %s | %s |' % (
            k, r["name"], c[0], c[1], c[2], c[3], c[4], c[5]))

    # 线索统计
    src_all = io.open(path, encoding='utf-8-sig').read()
    h = len(set(re.findall(r'add_clue\("(H\d+)"', src_all)))
    rr = len(set(re.findall(r'add_clue\("(R\d+)"', src_all)))
    u = len(set(re.findall(r'add_clue\("(U\d+)"', src_all)))
    b = len(set(re.findall(r'record_blank\((\d+)', src_all)))
    nodes = len(re.findall(r'交互层[　 ]*：★ 选择点', src_all))

    rows_txt += [
        u'',
        u'## 统计',
        u'',
        u'| 项 | 数 |',
        u'|---|---|',
        u'| passage 总数 | %d |' % len(rows),
        u'| H（案件线索） | %d |' % h,
        u'| R（推理钥匙） | %d |' % rr,
        u'| U（未解之物） | %d |' % u,
        u'| 空白时间 | %d |' % b,
        u'| 选择点 | %d |' % nodes,
        u'',
        u'### 演出层分布',
        u'',
        u'| 演出层 | 段数 |',
        u'|---|---|',
        u'| CG | %d |' % len(cg),
        u'| AVG | %d |' % len(avg),
        u'| 过场 | %d |' % len(gc),
        u'| 暗线 | %d |' % len(dark),
        u'| 合计 | %d |' % (len(cg) + len(avg) + len(gc) + len(dark)),
        u'',
        u'### 复用率（§4.3 / §5.3）',
        u'',
        u'| 口径 | 值 | 说明 |',
        u'|---|---|---|',
        u'| 覆盖率 | %s | 素材属库存白的 CG 段 ÷ CG 段总数 |' % cov,
        u'| 库存利用率 | %s | distinct(素材) ÷ 库存总量 %d |' % (inv_util, inv_total),
        u'| 平均复用 | %s | CG 段数 ÷ distinct(素材) |' % avg_reuse,
        u'| （辅）素材标注率 | %s | 有素材的段数 ÷ 总段数 |' % tag_rate,
        u'| 库存白名单来源 | %s | |' % inv_desc,
        u'| 唯一素材 | %s | %d 个 |' % (u'、'.join('`%s`' % a for a in distinct) or '—', uniq),
        u'',
        u'## 自动预警',
        u'',
    ]

    warnings = []
    # 连续 >=4 段 CG
    run = 0
    runs = []
    start = None
    for idx, r in enumerate(rows, 1):
        if r["layer"] == "CG":
            if run == 0:
                start = idx
            run += 1
        else:
            if run >= 4:
                runs.append((start, idx - 1, run))
            run = 0
    if run >= 4:
        runs.append((start, len(rows), run))
    for (s, e, ln) in runs:
        warnings.append(u'连续 %d 段 CG（第 %d–%d 段）——成本预警 + 冲击钝化风险' % (ln, s, e))
    # I3/I4 必须 CG
    for idx, r in enumerate(rows, 1):
        if re.search(r'I[34]', r["perf"]) and r["layer"] != "CG":
            warnings.append(u'第 %d 段 `%s`：冲击 I3/I4 但演出层为 `%s`（应 CG）' % (
                idx, r["name"], r["layer"] or "空"))
    # 解析完整性
    if marker_count == 0 or len(rows) < marker_count:
        warnings.append(u'解析不完整：[PASSAGE] 标记 %d 个，成功解析 %d 个' % (marker_count, len(rows)))
    if len(rows) == 0:
        warnings.append(u'解析结果为 0 行——内容/格式可能已变更')

    if warnings:
        rows_txt += [u'- ⚠ %s' % w for w in warnings]
    else:
        rows_txt.append(u'- 无')

    rows_txt += [
        u'',
        u'## 节奏自检',
        u'',
        u'- [ ] Flag 密度是否均匀？（连续多个 passage 产出为「—」= 节奏空档）',
        u'- [ ] 选择点间隔是否过长？（建议每 20-30 分钟一个）',
        u'- [ ] 每个 R 类是否都有唯一获取途径？',
        u'- [ ] 每个选择点的正确选项是否都由 R 解锁？',
        u'- [ ] 是否出现连续 ≥ 4 个 CG 段？（成本预警；且冲击会被钝化）',
        u'- [ ] 演出层是否与冲击等级匹配？（I3/I4 必须 CG；§3.2 判决表核对）',
        u'',
        u'> 解析完整性：`[PASSAGE]` 标记 %d 个 / 成功解析 %d 段 / 源码 `label` %d 个。' % (
            marker_count, len(rows), label_count),
        u'',
    ]
    return u'\n'.join(rows_txt), warnings


def main(argv):
    args = argv[1:]
    if not args:
        sys.stderr.write(u'用法：python 提取拆分表.py <脚本.rpy> [--out 输出.md] '
                         u'[--inventory 清单] [--inventory-total 380]\n')
        return 3
    path = args[0]
    # 默认输出文件名根据输入脚本动态推断（防 clobber）
    out = _default_out_for(path)
    inventory = None
    inv_total = 380
    k = 1
    while k < len(args):
        a = args[k]
        if a == "--out" and k + 1 < len(args):
            out = args[k + 1]; k += 2
        elif a == "--inventory" and k + 1 < len(args):
            inventory = args[k + 1]; k += 2
        elif a == "--inventory-total" and k + 1 < len(args):
            try:
                inv_total = int(args[k + 1])
            except ValueError:
                pass
            k += 2
        else:
            k += 1

    if not os.path.isfile(path):
        sys.stderr.write(u'[ERROR] 输入文件不存在：%s\n' % path)
        return 3

    rows, marker_count, label_count = extract_rows(path)
    whitelist, inv_desc = load_inventory(inventory)
    md, warnings = build_markdown(path, rows, marker_count, label_count,
                                  whitelist, inv_desc, inv_total)

    out_dir = os.path.dirname(os.path.abspath(out))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    io.open(out, 'w', encoding='utf-8').write(md)

    print(u'已生成 %s' % out)
    print(u'[摘要] passage=%d / 标记=%d / label=%d；CG=%d AVG=%d 过场=%d 暗线=%d' % (
        len(rows), marker_count, label_count,
        sum(1 for r in rows if r['layer'] == 'CG'),
        sum(1 for r in rows if r['layer'] == 'AVG'),
        sum(1 for r in rows if r['layer'] == '过场'),
        sum(1 for r in rows if r['layer'] == '暗线')))
    for w in warnings:
        print(u'[WARN] %s' % w)

    # 静默失败保险：解析不完整或 0 行 → 非零退出
    if marker_count == 0 or len(rows) < marker_count or len(rows) == 0:
        sys.stderr.write(u'[FATAL] 解析不完整（标记 %d / 解析 %d），已非零退出。\n'
                         % (marker_count, len(rows)))
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
