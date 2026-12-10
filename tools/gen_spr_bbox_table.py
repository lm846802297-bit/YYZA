# -*- coding: utf-8 -*-
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
"""C 方案前置探针（只读）：统计每张立绘的人物 bbox 与画布的关系。
用于判断「改为按 bbox 对齐」是否会引入异常（如 bbox 贴边、比例极端）。
⛔ 只读，不写任何文件。
"""
import os, re, io, json

_re_s = re.compile(r"^(spr_[a-z]+_\d+)")


def _series(name):
    """资产名 → 系列键（`_SPR_SERIES_DISP_H` 的分组键）。

    🔴 2026-10-25 补（判据 35mz：图在位≠已接线，但同一角色换表情必须同高）：
    旧实现只有 `^(spr_[a-z]+_\\d+)` 一条正则，**nohu 系全部匹配不上**（`spr_nohu_akuta_01`
    里 `nohu` 后不是数字）⇒ 61 张会各自成组，等于没有「同角色同显示高」这层保护。
    新规则两级：
      ① 带 `_NN` 的（可选尾部 2 字母表情后缀）⇒ 截到 `_NN` 为止；
         `spr_arima_01_an` → `spr_arima_01`／`spr_nohu_akuta_01_an` → `spr_nohu_akuta_01`
      ② 无 `_NN` 但尾部是 2 字母表情后缀 ⇒ 去掉后缀；
         `spr_nohu_matsumushi_live_co` → `spr_nohu_matsumushi_live`
      ③ 其余（如 `spr_kozuki_cl_cloak`、`spr_yugao_cl_bed`）⇒ 自成一系（与原行为一致）
    """
    m = re.match(r"^(spr_[a-z0-9]+(?:_[a-z0-9]+)*?)_(\d\d)(?:_[a-z]{2})?$", name)
    if m:
        return m.group(1) + "_" + m.group(2)
    m = re.match(r"^(spr_[a-z0-9]+(?:_[a-z0-9]+)*?)_[a-z]{2}$", name)
    if m:
        return m.group(1)
    return name


ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
GAME = os.path.join(ROOT, "YYZA", "game")
PY = os.path.join(ROOT, ".venv_pil", "Scripts", "python.exe")

# 优先用带 Pillow 的解释器
import sys
try:
    from PIL import Image
except ImportError:
    print("!! 当前解释器缺 Pillow，改用系统 python 重试")
    sys.exit(3)

SRC = os.path.join(GAME, "images_spr_png.rpy")
text = io.open(SRC, encoding="utf-8").read().replace("\r\n", "\n")

# 解析 _SPR_SIZE 表
size_map = {}
for m in re.finditer(r'_SPR_SIZE\["([^"]+)"\]\s*=\s*\((\d+),\s*(\d+)\)', text):
    size_map[m.group(1)] = (int(m.group(2)), int(m.group(3)))

# 解析 image 声明 → 文件路径
img_map = {}
for m in re.finditer(r'^image\s+(\S+)\s*=\s*"([^"]+)"', text, re.M):
    img_map[m.group(1)] = m.group(2)

# ---- 追加「补丁声明」层 `images_spr_extra.rpy`（2026-10-31 补 · 判据 W-M08）----
# 🔴 为什么需要：导入器 `spr_png_import.py` 根目录白名单只覆盖 01–05，
#   06–20 号（如 `spr_makkato_12`）的声明只能**手写**在 extra 文件里；
#   但本器此前只读 `images_spr_png.rpy` ＋ `images_nohu_spr.rpy` 两个固定源
#   ⇒ 手写的条目**扫不到** ⇒ `_SPR_FIG`/`_SPR_BBOX` 缺该图
#   ⇒ `spr_fit_alpha` 回落整画布对齐 ⇒ 站位算错、超屏裁人（判据 35ql/§5.4）。
#   ⛔ 不要靠手补三表绕过：三表是生成物，下次重跑即丢。
EXTRA = os.path.join(GAME, "images_spr_extra.rpy")
_extra_n = 0
if os.path.exists(EXTRA):
    _t4 = io.open(EXTRA, encoding="utf-8").read().replace("\r\n", "\n")
    # 只认 offset=1 里那两类写法：
    #   ①  `_SPR_SIZE["名"] = (w, h)`
    #   ②  `image 名 = "路径"`（可带 4 空格缩进，位于 init python 块内）
    for m in re.finditer(r'_SPR_SIZE\["([^"]+)"\]\s*=\s*\((\d+),\s*(\d+)\)', _t4):
        size_map[m.group(1)] = (int(m.group(2)), int(m.group(3)))
        _extra_n += 1
    for m in re.finditer(r'^\s*image\s+(\S+)\s*=\s*"([^"]+)"', _t4, re.M):
        img_map[m.group(1)] = m.group(2)
    if _extra_n:
        print(f"＋补丁声明层（images_spr_extra）{_extra_n} 条"
              f" ⇒ 合计待测 {len(size_map)}")

print(f"_SPR_SIZE 条目 {len(size_map)} ｜ image 声明 {len(img_map)}")

# ---- 追加鸦 DLC 立绘（`images_nohu_spr.rpy` 的 `_NOHU_SPR` 表）----
# 🔴 2026-10-25 补：nohu 61 张**不在** `_SPR_SIZE` 也不在字面 `image` 声明里
#   （它们走 `renpy.image()` 动态注册，见 `images_nohu_spr.rpy:114-118`），
#   旧实现扫不到 ⇒ `_SPR_FIG` 268 条里 `nohu` 系列 0 条 ⇒ 换表情回落画布对齐。
NOHU = os.path.join(GAME, "images_nohu_spr.rpy")
if os.path.exists(NOHU):
    _t3 = io.open(NOHU, encoding="utf-8").read().replace("\r\n", "\n")
    _m3 = re.search(r"_NOHU_SPR\s*=\s*\[(.*?)\n    \]", _t3, re.S)
    if _m3:
        _add = 0
        for _n, _d, _w, _h in re.findall(
                r'\(\s*"([^"]+)",\s*"(\w+)",\s*\((\d+),\s*(\d+)\)\)', _m3.group(1)):
            size_map[_n] = (int(_w), int(_h))
            img_map[_n] = ("images/spr/%s.png" % _n if _d == "spr"
                           else "images/spr/expr/%s.png" % _n)
            _add += 1
        print(f"＋鸦 DLC 立绘（_NOHU_SPR）{_add} 张 ⇒ 合计待测 {len(size_map)}")
    else:
        print("⚠️ images_nohu_spr.rpy 里 _NOHU_SPR 段未命中（表结构变了？）")

rows = []
missing, nobbox = [], []
for name, (cw, ch) in sorted(size_map.items()):
    rel = img_map.get(name)
    if not rel:
        missing.append(name)
        continue
    p = os.path.join(GAME, rel.replace("/", os.sep))
    if not os.path.exists(p):
        missing.append((name, rel))
        continue
    try:
        im = Image.open(p)
        W, H = im.size
        a = im.convert("RGBA").split()[3]
        bb = a.getbbox()
    except Exception as e:
        nobbox.append((name, str(e)))
        continue
    if not bb:
        nobbox.append((name, "全透明"))
        continue
    fw, fh = bb[2] - bb[0], bb[3] - bb[1]
    rows.append({
        "name": name, "file": rel,
        "canvas": (W, H), "decl": (cw, ch),
        "bbox": bb, "fig": (fw, fh),
        "fig_h_ratio": round(fh / H, 4),
        "fig_w_ratio": round(fw / W, 4),
        "size_mismatch": (W, H) != (cw, ch),
        "left_clip": bb[0] == 0,
        "right_clip": bb[2] == W,
        "top_clip": bb[1] == 0,
        "bottom_clip": bb[3] == H,
    })

print(f"有效测量 {len(rows)} 张｜缺文件 {len(missing)}｜异常 {len(nobbox)}")

# 关键统计
ratios = sorted(r["fig_h_ratio"] for r in rows)
def pct(v, q): return v[min(len(v)-1, int(len(v)*q))]
print(f"\n人物高/画布高 分布：min={ratios[0]:.3f} p25={pct(ratios,.25):.3f} "
      f"median={pct(ratios,.5):.3f} p75={pct(ratios,.75):.3f} max={ratios[-1]:.3f}")

mismatch = [r for r in rows if r["size_mismatch"]]
print(f"\n声明的 _SPR_SIZE 与真实文件尺寸不符：{len(mismatch)} 张")
for r in mismatch[:10]:
    print(f"  {r['name']}: 声明{r['decl']} 实际{r['canvas']}")

clips = [r for r in rows if r["left_clip"] or r["right_clip"] or r["top_clip"] or r["bottom_clip"]]
print(f"\nbbox 贴边（可能被裁）：{len(clips)} 张")
for r in clips[:10]:
    print(f"  {r['name']}: bbox={r['bbox']} canvas={r['canvas']}")

# 极端比例（按 bbox 对齐后会变很大/很小的）
if rows:
    med = pct(ratios, .5)
    extreme = [r for r in rows if abs(r["fig_h_ratio"] - med) > 0.25]
    print(f"\n人物占比异常（偏离中位数 >25%）：{len(extreme)} 张")
    for r in extreme[:10]:
        print(f"  {r['name']}: {r['fig_h_ratio']:.3f} (中位 {med:.3f}) canvas={r['canvas']}")

if missing:
    print(f"\n缺文件/无声明 {len(missing)} 条：")
    for x in missing[:8]:
        print("  ", x)

if nobbox:
    print(f"\n无法测量 {len(nobbox)} 条：")
    for x in nobbox[:8]:
        print("  ", x)

# ---- 落盘（走 wb_io.write_checked：快照＋原子写＋校验，判据 35hz/35ia）----
sys.path.insert(0, os.path.join(ROOT, "tools"))
import wb_io

out = os.path.join(ROOT, "tools", "spr_bbox_table.json")
payload = json.dumps(rows, ensure_ascii=False, indent=1)
wb_io.write_checked(out, payload, "\n", backup_tag="spr_bbox")
print("\n明细已写 %s（%d 条）" % (out, len(rows)))

# ---- 附：直接产出可粘贴进 images_spr_bbox.rpy 的三张表 ----
# 🔴 2026-10-25 C 方案（判据 35sg）：粘贴目标已从 `images_spr_png.rpy`
#    改为 `images_spr_bbox.rpy`（三表独立成文件 ⇒ import 重跑不再清空它）。
import statistics as _st
lines = ["# ===== 由 tools/gen_spr_bbox_table.py 自动生成，请整块粘贴 =====", ""]
lines.append("    _SPR_FIG = {}")
for r in sorted(rows, key=lambda x: x["name"]):
    lines.append('    _SPR_FIG["%s"] = (%d, %d)' % (r["name"], r["fig"][0], r["fig"][1]))
lines.append("")
lines.append("    _SPR_BBOX = {}")
for r in sorted(rows, key=lambda x: x["name"]):
    x0, y0, x1, y1 = r["bbox"]
    lines.append('    _SPR_BBOX["%s"] = (%d, %d, %d, %d)' % (r["name"], x0, y0, x1, y1))
lines.append("")
lines.append("    _SPR_SERIES_DISP_H = {}")
_g = {}
for r in rows:
    m2 = _re_s.match(r["name"])
    _g.setdefault(_series(r["name"]), []).append(r)
for s, rs in sorted(_g.items()):
    med = _st.median([x["fig"][1] for x in rs])
    ref = min(rs, key=lambda x: abs(x["fig"][1] - med))
    v = int(round(ref["fig"][1] * 1040.0 / ref["canvas"][1]))
    lines.append('    _SPR_SERIES_DISP_H["%s"] = %d' % (s, v))

frag = os.path.join(ROOT, "tools", "spr_bbox_tables.rpy.txt")
wb_io.write_checked(frag, "\n".join(lines) + "\n", "\n", backup_tag="spr_bbox_frag")
print("表片段已写 %s" % frag)
