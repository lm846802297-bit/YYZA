# -*- coding: utf-8 -*-
"""check_sprite_frame_overlap.py —— 立绘站位压画框筛查（判据 35qt · 2026-10-25）

背景（d3 执手段实证，主人 m00002 → m01081 → m01523）：
    `declare_cg_frame(...)` 生成的 `frame_<src>` 是**方案 B 侧边框**：
    中央槽固定 x∈[555,1365]（810 宽），左右哥特边条各 555 宽。
    而立绘站位按**全屏 1920 宽**算 ⇒ 宽立绘必然横向切进中央槽。

🔴 2026-10-25 第二代（主人 m01523 第 3 条：射程从「token 名」扩到「实测 x 区间」）：
    **第一代只认 `at sprite_left` / `at sprite_right` 这两个 token 名** —— 结果
    `at sprite_center`（中森）、`at sprite_pair_left/right`（d2 双胞胎）全都漏掉了；
    而 `at sprite_frame_left/right` 又被当成「绝对安全」——实测**也不安全**：
    木更津画布宽 760 > 边条 555 ⇒ `sprite_frame_left` 实测 x=26..786，仍切进中央槽 231px。

    ⇒ 本版改为**几何判定**：
        x 区间 = xalign × (1920 − w) ＋ xoffset  …  w 为该立绘的显示宽
        x 区间 ∩ [555,1365] ≠ ∅  ⇒  候选（报出重叠像素数）

    w 从**运行期同一份数据表**算（不是手抄常数）：
        `_SPR_SIZE`（images_spr_png.rpy / images_nohu_spr.rpy）
        `_SPR_FIG` ＋ `_SPR_SERIES_DISP_H`（images_spr_bbox.rpy）
        算法与 `spr_fit_alpha_bbox` 同源：未知图 → 按画布比例；有 bbox → 按人物包围盒与系列基准高。
    xalign/xoffset 从 `stage.rpy` 的 `transform` 块解析（新增站位自动纳入，⛔ 不用手改本器）。

豁免：同一行或前 3 行内带 `# frame-ok <理由>` ⇒ 跳过（须写明理由，便于复核）。

⚠️ 已知盲区（写清楚，便于日后分诊）：
    ① `at` 里出现**本器不认识的站位名**（如 renpy 内建 `center`/`left`/`truecenter`，
       或写在别的文件里的 transform）⇒ 算不出 x，跳过（不报，也不假装通过）。
    ② 同一行叠了 `zoom` / `Transform(zoom=…)` ⇒ 只按原 w 算，偏保守（可能多报不会漏报）。
    ③ 三道立绘同时在场（左右边条各一人＋中央一人）时，即使每人都不压槽，
       中央那位若站在槽内仍会压住 CG 主体 —— 本器只算「几何相交」，⛔ 不判断 CG 里有没有人。

退出码：0 = 无候选 ｜ 1 = 有候选（人工复核）｜ 2 = 没扫到（无 .rpy 或零 frame 段）

用法：
    python tools/check_sprite_frame_overlap.py
    python tools/check_sprite_frame_overlap.py --root <夹具根>   # 供 ctrl_ 阳性对照用
    python tools/check_sprite_frame_overlap.py --verbose         # 打印每行算出的 x 区间
"""
import io
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SKIP_DIRS = {"cache", "saves", "tl", "__pycache__", "_archived_bak", ".git"}
SCENE_RE = re.compile(r"^\s*scene\s+(\S+)")
SHOW_RE = re.compile(r"^\s*show\s+")
AT_RE = re.compile(r"\bat\s+(.+?)(?:\s+with\s+.*)?$")
EXEMPT = "# frame-ok"
SLOT_LEFT, SLOT_RIGHT = 555, 1365
RE_DECL_SRC = re.compile(r'declare_cg_frame\(\s*"([^"]+)"\s*(?:,\s*"([^"]+)")?')
RE_SLOT_W = re.compile(r"slot_w\s*=\s*(\d+)")      # cg_frame 中央槽（stage.rpy `cg_frame` 口径）
SCREEN_W = 1920
DEFAULT_SIZE = (1057, 1400)            # 与 spr_fit_alpha_bbox 的 `_SPR_SIZE.get(img, ...)` 同源

# 三表在哪些文件里（顺序＝查找顺序）
TABLE_FILES = ("images_spr_png.rpy", "images_nohu_spr.rpy", "images_spr_bbox.rpy")
TRANSFORM_FILES = ("systems/stage.rpy",)

RE_TABLE = re.compile(
    r'_SPR_(SIZE|FIG|SERIES_DISP_H)\["([^"]+)"\]\s*=\s*(\(\s*-?\d+\s*,\s*-?\d+\s*\)|-?\d+(?:\.\d+)?)')
RE_TRANSFORM = re.compile(r"^\s*transform\s+([A-Za-z_][\w]*)\s*:\s*$")
RE_XALIGN = re.compile(r"\bxalign\s+(-?\d+(?:\.\d+)?)")
RE_XOFFSET = re.compile(r"\bxoffset\s+(-?\d+(?:\.\d+)?)")
# 🔴 2026-11-01 补：`check_flush_margin` 需要 zoom / xpos（绝对站位档）。
#   此前只解析 xalign/xoffset ⇒ 返 2 元组，而 flush_margin 按 4 元组解包 ⇒ IndexError。
RE_ZOOM = re.compile(r"\bzoom\s+(-?\d+(?:\.\d+)?)")
RE_XPOS = re.compile(r"\bxpos\s+(-?\d+(?:\.\d+)?)")
RE_FIT = re.compile(r'spr_fit_alpha\(\s*"([^"]+)"')
# 与 images_spr_bbox.rpy 的 `_spr_series` 同源（改一处就要改另一处）
RE_SERIES1 = re.compile(r"^(spr_[a-z0-9]+(?:_[a-z0-9]+)*?)_(\d\d)(?:_[a-z]{2})?$")
RE_SERIES2 = re.compile(r"^(spr_[a-z0-9]+(?:_[a-z0-9]+)*?)_[a-z]{2}$")


# ---------------------------------------------------------------- 数据表
def load_tables(game_dir):
    size, fig, disp = {}, {}, {}
    for fn in TABLE_FILES:
        p = os.path.join(game_dir, fn)
        if not os.path.isfile(p):
            continue
        txt = io.open(p, encoding="utf-8", errors="replace").read()
        for kind, key, val in RE_TABLE.findall(txt):
            if kind == "SIZE":
                size[key] = parse_pair(val)
            elif kind == "FIG":
                fig[key] = parse_pair(val)
            else:
                disp[key] = float(val)
    return size, fig, disp


def parse_pair(val):
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", val)]
    return (nums[0], nums[1]) if len(nums) >= 2 else (0.0, 0.0)


def series_of(name):
    m = RE_SERIES1.match(name)
    if m:
        return m.group(1) + "_" + m.group(2)
    m = RE_SERIES2.match(name)
    if m:
        return m.group(1)
    return name


def disp_width(img, tables, h=1040.0):
    """立绘 `spr_fit_alpha(img, h)` 的**画布显示宽**（＝ alg 与 spr_fit_alpha_bbox 同源）。"""
    size, fig, disp = tables
    w, hh = size.get(img, DEFAULT_SIZE)
    if hh <= 0:
        hh = float(DEFAULT_SIZE[1])
    canvas_w = h * w / hh
    fv = fig.get(img)
    if not fv:
        return canvas_w
    target = disp.get(series_of(img))
    if not target or fv[1] <= 0:
        return canvas_w
    return fv[0] * (target * h / 1040.0) / fv[1]


def load_transforms(game_dir):
    """解析 `transform <name>: xalign/xoffset` ⇒ {name: (xalign, xoffset)}。"""
    out = {}
    for rel in TRANSFORM_FILES:
        p = os.path.join(game_dir, rel.replace("/", os.sep))
        if not os.path.isfile(p):
            continue
        lines = io.open(p, encoding="utf-8", errors="replace").read().split("\n")
        cur, indent = None, 0
        for line in lines:
            m = RE_TRANSFORM.match(line)
            if m:
                cur, indent = m.group(1), None
                out.setdefault(cur, [None, 0.0, None, None])
                continue
            if cur is None:
                continue
            if not line.strip():
                continue
            lead = len(line) - len(line.lstrip())
            if indent is None:
                if lead <= 0:
                    cur = None
                    continue
                indent = lead
            elif lead < indent:
                cur = None
                continue
            mx = RE_XALIGN.search(line)
            if mx:
                out[cur][0] = float(mx.group(1))
            mo = RE_XOFFSET.search(line)
            if mo:
                out[cur][1] = float(mo.group(1))
            mz = RE_ZOOM.search(line)
            if mz:
                out[cur][2] = float(mz.group(1))
            mp = RE_XPOS.search(line)
            if mp:
                out[cur][3] = float(mp.group(1))
    # 返回 (xalign, xoffset, zoom, xpos)；zoom 缺省 1.0。
    # 🔴 两类档都要返回，由各消费者自取所需：
    #    · xalign 档（本文件 scan_file 用）→ v[0] 非 None
    #    · 纯 xpos 档（check_flush_margin 用）→ v[3] 非 None、v[0] 为 None
    # ⚠️ 只返 xalign 档会让 flush_margin 扫到 0 处（静默漏检，比报错更危险）。
    return {k: (v[0], v[1], v[2] if v[2] is not None else 1.0, v[3])
            for k, v in out.items() if v[0] is not None or v[3] is not None}


# ---------------------------------------------------------------- 扫描
def iter_rpy(game_dir):
    for dirpath, dirnames, filenames in os.walk(game_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fn in sorted(filenames):
            if fn.endswith(".rpy") and not fn.startswith("_ctrl_"):
                yield os.path.join(dirpath, fn)


def at_tokens(line):
    m = AT_RE.search(line)
    if not m:
        return []
    out = []
    for tok in m.group(1).split(","):
        tok = tok.strip()
        if not tok:
            continue
        out.append(tok.split("(")[0].strip())
    return out


def sprite_of(line):
    """从 show 行取图像名：优先 `spr_fit_alpha("x")`，否则取 `show <image>` 的第一段。"""
    m = RE_FIT.search(line)
    if m:
        return m.group(1).strip()
    m = re.match(r"^\s*show\s+(?:expression\s+)?([A-Za-z_][\w]*)", line)
    return m.group(1) if m else ""


def load_slot_widths(game_dir):
    """解析 `declare_cg_frame(..., slot_w=N)` ⇒ {frame_image_name: (x0, x1)}。

    2026-10-25（主人 m01706 选 A）：`cg_frame` 新增 `slot_w` 内容区宽参数，调小后
    中央 CG 在 810 槽内居中、两侧露黑 ⇒ 立绘的真实净空比「整槽」更大。
    ⛔ 不跟随这个参数的检查器会把假阳性报到底（判据 35jg：假阳性必须收窄，不许豁免）。
    """
    out = {}
    for path in iter_rpy(game_dir):
        try:
            lines = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
        except OSError:
            continue
        for line in lines:
            if "declare_cg_frame(" not in line or "slot_w" not in line:
                continue
            m = RE_DECL_SRC.search(line)
            mw = RE_SLOT_W.search(line)
            if not (m and mw):
                continue
            src, fit = m.group(1), m.group(2)
            name = fit or ("frame_" + src)
            w = max(1, min(810, int(mw.group(1))))
            x0 = SLOT_LEFT + (810 - w) // 2
            out[name] = (float(x0), float(x0 + w))
    return out


def scan_file(path, root, tables, transforms, verbose=False, misses=None, slots=None):
    hits = []
    lines = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
    frame_mode, frame_src = False, ""
    for i, line in enumerate(lines, 1):
        ms = SCENE_RE.match(line)
        if ms:
            name = ms.group(1).strip('"\'')
            frame_mode = name.startswith("frame_")
            frame_src = name if frame_mode else ""
            continue
        if not frame_mode or not SHOW_RE.match(line):
            continue
        toks = at_tokens(line)
        if not toks:
            continue
        img = sprite_of(line)
        w = disp_width(img, tables)
        best, unknown, resolved = None, [], False
        for tok in toks:
            if tok not in transforms:
                unknown.append(tok)
                continue
            _tf = transforms[tok]
            if _tf[0] is None:
                # 纯 xpos 档（如 sprite_frame_right_flush_mk12）本器算不了 xalign，
                # 归 check_flush_margin 管；此处跳过，⛔ 不当未知、也不当成压槽。
                continue
            resolved = True
            xalign, xoff = _tf[0], _tf[1]
            x0 = xalign * (SCREEN_W - w) + xoff
            x1 = x0 + w
            f_sl, f_sr = (slots or {}).get(frame_src, (SLOT_LEFT, SLOT_RIGHT))
            ov = min(x1, f_sr) - max(x0, f_sl)
            if verbose:
                print("    %s:%d  %-22s w=%6.1f  x=[%7.1f,%7.1f]  overlap=%6.1f"
                      % (os.path.basename(path), i, tok, w, x0, x1, max(0.0, ov)))
            if ov > 0 and (best is None or ov > best[2]):
                best = (tok, (x0, x1), ov)
        if best is None:
            # 只有「整行一个站位都算不出 x」才算盲区；`at sprite_frame_left, sprite_warm`
            # 这种叠加装饰（matrixcolor / shake）不该被当成未知站位刷屏。
            if misses is not None and not resolved:
                for u in unknown:
                    if u not in misses:
                        misses.append(u)
            continue
        ctx = "\n".join(lines[max(0, i - 4):i])
        if EXEMPT in line or EXEMPT in ctx:
            continue
        hits.append((os.path.relpath(path, root).replace("\\", "/"),
                     i, best[0], frame_src, best[1], best[2], img, w))
    return hits


def main(argv):
    root = ROOT
    if "--root" in argv:
        root = argv[argv.index("--root") + 1]
    verbose = "--verbose" in argv
    game_dir = os.path.join(root, "YYZA", "game")
    if not os.path.isdir(game_dir):
        print("❌ 找不到 %s（--root 指错了？）" % game_dir)
        return 2

    files = list(iter_rpy(game_dir))
    if not files:
        print("❌ %s 下零 .rpy —— 没东西可扫" % game_dir)
        return 2

    tables = load_tables(game_dir)
    transforms = load_transforms(game_dir)
    slots = load_slot_widths(game_dir)
    size, fig, disp = tables
    print("扫 %d 个 .rpy（%s）" % (len(files), game_dir))
    print("中央槽口径：x ∈ [%d, %d]（左右各 %d 宽边条）｜画布 1920 宽"
          % (SLOT_LEFT, SLOT_RIGHT, SLOT_LEFT))
    if slots:
        k0 = sorted(slots)[0]
        print("收窄内容区：%d 个 frame image 声明了 slot_w（如 %s → x∈[%.0f,%.0f]）"
              % (len(slots), k0, slots[k0][0], slots[k0][1]))
    print("立绘宽表：_SPR_SIZE %d 项 / _SPR_FIG %d 项 / _SPR_SERIES_DISP_H %d 项"
          % (len(size), len(fig), len(disp)))
    print("站位表：%d 个 transform（%s）" % (len(transforms), ", ".join(sorted(transforms)[:8])
                                            + ("…" if len(transforms) > 8 else "")))

    hits, seen_frame, misses = [], False, []
    for f in files:
        lines = io.open(f, encoding="utf-8", errors="replace").read().split("\n")
        if any(SCENE_RE.match(l) and SCENE_RE.match(l).group(1).strip('"\'').startswith("frame_")
               for l in lines):
            seen_frame = True
        hits.extend(scan_file(f, root, tables, transforms, verbose, misses, slots))

    if not seen_frame:
        print("⚠️ 全仓零 `scene frame_*` 段 ⇒ 本器无可检对象（不算通过）")
        return 2
    if misses:
        uniq = sorted(set(misses))
        print("⚠️ 盲区：%d 个站位名本器不认识（算不出 x，已跳过）：%s"
              % (len(uniq), ", ".join(uniq[:10]) + ("…" if len(uniq) > 10 else "")))
    if not hits:
        print("✅ 无候选：所有 frame 段内的立绘（按实测宽算 x 区间）都不与中央槽相交")
        return 0

    print("\n⚠️ 候选 %d 处（人工复核；确认可接受就在该行或前 3 行加 `# frame-ok <理由>`）："
          % len(hits))
    for rel, ln, tok, src, (x0, x1), ov, img, w in hits:
        print("  %s:%d  at %-20s w=%5.0f  x=[%5.0f,%5.0f]  压槽 %3.0fpx  （%s 段内）"
              % (rel, ln, tok, w, x0, x1, ov, src))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
