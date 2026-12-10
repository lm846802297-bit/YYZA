#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_cg_gap_fill.py —— `cg_frame` 缝填充的**真机帧**验收（2026-10-27 · 慢档 slow）

背景（为什么需要它）
------------------
`cg_frame` 把「按高 1080 适配后宽不足 810」的缺口（gap）用**源图边缘 4px 延展 ＋
`cg_gap_mask_{l,r}.png` 渐隐**填起来。2026-10-27 上一版为了「向画框沉下去」把延展条
整体乘了 ×0.50（`TintMatrix("#808080")`），实测造成「暗色沟槽」：贴 CG 那一列比 CG
自身边缘列暗 **34.1~53.4 亮度单位** ⇒ 比纯黑缝更难看（纯黑至少是硬边界，沟槽是假渐变）。
后来改成「接缝亮度 ＝ CG 边缘像素，渐隐全交给 mask」。

那一轮的量测是**手跑临时脚本＋肉眼挑列**得出的 ⇒ 换图／改 mask／有人手滑再把压暗
加回来，都不会有任何机器报警。本器把那批读数固化成可复跑的验收。

⛔ 输入必须是**干净的真机帧**：由 `YYZA/game/_probe_cgfit.rpy` 的 `CAPTURE:` 模式在
   `run --warp script/<f>.rpy:<行号>` 下产出。⚠️ 主菜单阶段 `config.periodic_callbacks`
   截的帧**不可用**（`renpy.scene()` 清不掉 screen 层，实测装饰区像素级相同 80–87%，
   缝宽差 44px 的两张 CG 在 x=560 只差 0.2）——取证见 `.dsh/skills/game-bug-hunt`
   §五·补·②。

判据（虚拟 x 口径，中央槽 555..1365；全部在 y 100–680 带内取列均值）
------------------------------------------------------------------
  C1 **中段塌陷（暗沟槽）**：缝应从「面板内侧」单调过渡到「CG 边缘」，两端谁都不该比
     中段亮。取滑窗 6 列的缝内最低值，若 < min(缝外端 8 列均值, 缝内端 8 列均值) − 8
     ⇒ 判「沟槽」。
     🔴 **为什么不是「近黑列宽度」**（初版写法，已实测证伪）：`ash` 面板内侧本就近黑、
     `cg_arima_18_snow_night_return` 边缘也极暗（实测缝内逐列 0.0~13.7）⇒「整列 < 3 的
     连续列数」对深色 CG 恒红（实测 arima_18 连续 10 列、twins 5 列，**两帧都是合法的**）。
     判据必须是**相对形态**（两端亮、中间暗），不是绝对值。

  C2 **边界亮度匹配**：缝贴 CG 侧 6 列均值 vs 内容首 6 列均值，|Δ| ≤ 8.0。
     正常实测 Δ 0.0~4.5；旧「整条压暗」缺陷实测 34.1~53.4 ⇒ 必红。
     ⚠️ 2026-11-06 教训：曾据**一张错帧**（探针 hold 期间剧本 scene 掉了画框 CG）
      把本判据收窄成「边界 2 列」并写了新根因——真帧（状态驱动重抓）复核 k=2/3/4/6
      四种窗宽**双侧全通过**（左 Δ−1.0~−1.7／右 Δ−2.0~−3.0）⇒ 6 列窗并非假红，已回退。
  C3 **结构相关**：缝贴 CG 侧列 vs 内容首列 的**竖向**灰度曲线皮尔逊 r ≥ 0.80
     （填充必须带源图自身结构，不是中性灰）。⚠️ 内容首列 std < 8 ⇒ 只记 NOTE 跳过：
     低对比度下相关系数不可靠（实测 `cg_arima_18_snow_night_return` 该图边缘极暗、
     std 2.4~2.9 ⇒ r 只 0.559~0.754，**不是填充失败**）。
     若缝列为纯色（std < 1.0）⇒ 直接判红（不可能「恰好纯色且正确」）。
  C4 **边界台阶**：预测内容起点处 |c[cs] − c[cs−1]| ≤ 4.0 **且** 3 列带均值台阶 ≤ 6.0
     ——两条**同时**超标才判「接缝线可见」。⚠️ 单列 1px 台阶被 `film_grain` 噪声主导
     （同一张 CG 连拍两次，makkato 的 1px 台阶在 0.0 与 6.0 之间跳），只拿它做判据会
     假绿假红随机跳；3 列带把粒噪声平均掉，真接缝（夹具 ⑨ 的 +12 亮阶）两条都超标。
  C5 **外端连续性**（2026-10-28 重定义，主人 m01230 授权）：缝的**最外 n 列**（贴面板侧）
     vs 相邻的**面板最内 n 列**，|Δ| ≤ 8.0，n = `PANEL_PROBE` = 3 ⇒ 判据只在**相邻面**上有定义。
     🔴 为什么重定义（原版量的是错的东西，**是被污染帧教错的**）：
       ① 原版拿「面板内侧 8 列」当分母，可它在**被污染帧**上标定 —— 当时读数 panel=111
          是主菜单叠加层，于是误以为「缝外端应该接面板表面色」。
       ② 真机逐列剖面（4 张有缝帧，band y100–680）显示：面板素材自身在 x 528→555 是
          **倒角渐变到纯黑**（lake_boat：528:16 → 544:6 → 553:0 → 555:0），所以「内侧
          8 列」均值只有 2.0；而面板**表面**亮带在更外侧 16–32px（实测 9.3~19.0）。
       ③ 缝底下垫的根本不是面板：`stage.rpy` 的 `cg_frame` 先铺 `Solid("#000000")`，
          左面板只铺到 x<555 ⇒ 缝外端该渐隐到**黑／倒角终值**，⛔ 不可能等于面板表面色。
       ④ 实测两套取带（13 帧，2026-10-28）：改「表面带 16–32px」⇒ 四帧 |Δ| 反而涨到
          −12.8~+3.4（arima −12.8 假红，把倒角黑与表面亮带混为一谈）；取「相邻 3 列」
          ⇒ |Δ| ≤ 3.3，且「渐隐没生效」时外端＝内容色 ⇒ Δ 数十 ⇒ 缺陷照抓（对照 ⑯）。
       ⑤ 侧向不同色依旧成立 ⇒ ⛔ 不能拿全局面板色当分母，必须取**该侧**紧邻列。
  C1R–C4R **右缝同口径对账**（2026-10-29 加，主人 m01572 第 A 条）：缝是**两条**，而 C1–C4
     原先只量左缝 ⇒「左缝绿」会被当成「整体绿」。右缝一律走**镜像取样**
     `cm_mir(vx) = cm_at(VW − vx)`（轴＝槽中线 x=960），⛔ 不另写一套右缝算术 ——
     两套算术会各自漂移（C5 已经踩过「取错带」的同类坑）。判据与阈值和左缝**完全相同**，
     只是编号带 R 后缀，便于一句话说清「哪一侧坏了」。
  ⛔ **本器不判「内容起点偏 N px」**：起点由源图 aspect 决定，是引擎算术
     （`gap=(810−fit_w)/2`），那条链由 `check_cg_fit_table.py` 守（源图尺寸 ⇄ 快照）。
     本器只管「填得对不对」（亮度／结构／台阶），两者不重叠。
  ⚠️ **缝宽 < 2px ⇒ C1–C5 全部记 NOTE 跳过**（`TH_GAP_MIN`）：13 张真留黑 CG 里 9 张是
     1328×1776／1047×1400（`fit_w≈807.6` ⇒ `gap≈1.1–1.2px`），那 1px「缝」是抗锯齿边、
     不是填充区；硬量会把内容区第一列当成缝，读数看似正常实则无意义。⛔ 这种帧只能算
     「已覆盖」、⛔ 不能算「通过了填充验收」——两者在汇总里分开计（NOTE 不抵违规）。

帧陈旧度（WARN，⛔ 不影响退出码；2026-10-27 主人点名加）
------------------------------------------------------
真机帧是**易腐证据**：拿 10-24 抓的帧判定今天的状态，读数再漂亮也可能已经过期。三条：
  W1 帧本身 mtime 超 `--max-age-days`（默认 7 天）⇒ 陈旧。
  W2 对应 **CG 源图**比帧新 ⇒ 该帧取证早于源图改动，量的不是当前画面。
  W3 **引擎实现／蒙版**（`YYZA/game/systems/stage.rpy`、`cg_gap_mask_{l,r}.png`）比帧新
     ⇒ 缝的形态可能已变（判据结论未必还成立）。
⛔ 三条都只记 WARN：帧陈旧是「证据效力」问题，不是「画面缺陷」问题——判红会让门禁
在没重取证的日子里无谓变红，反而诱发「把器关掉」。

输入
----
  <dir>/frame_cg_<id>.png   真机帧（默认 `tools/_cgfit_shots/`）
  <src-dir>/<id>.<ext>      源图（默认 `YYZA/game/images/cg/`，ext ∈ jpg/jpeg/png/webp）

退出码：0=通过 ｜ 1=有违规 ｜ 2=量不到（无帧／无源图／帧尺寸异常 ⇒ ⛔ 不假装通过）

用法：
  python tools/check_cg_gap_fill.py                       # 默认目录
  python tools/check_cg_gap_fill.py --dir tools/_archive_products_20261027
  python tools/check_cg_gap_fill.py --dir <临时目录> --src-dir <临时目录>   # 对照用
"""
import argparse
import math
import os
import re
import sys

try:
    from PIL import Image
except ImportError:
    print("!! 缺 Pillow，本检查器不可用（ENV rc=3）")
    sys.exit(3)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SLOT_LEFT = 555.0
SLOT_W = 810.0
TARGET_H = 1080.0
VW, VH = 1920.0, 1080.0
BAND_Y = (100.0, 680.0)          # 避开底部对话框／立绘头部
SRC_EXTS = (".jpg", ".jpeg", ".png", ".webp")

RE_FRAME = re.compile(r"^frame_(cg_.+)\.png$")

# --- 阈值（全部来自 2026-10-27 的实测读数，⛔ 别凭感觉调）----------------------
TH_TROUGH = 8.0                  # C1 中段比两端最低者还暗多少 ⇒ 沟槽
TH_TROUGH_WIN = 6                # C1 滑窗列数
TH_EDGE_DELTA = 8.0              # C2 边界亮度差（缺陷实测 34.1~53.4，正常 0.0~4.5）
TH_CORR = 0.80                   # C3 结构相关下限
TH_CORR_STD_SKIP = 8.0           # C3 内容列 std 低于此值 ⇒ NOTE 跳过
TH_SEAM_FLAT_STD = 1.0           # C3 缝列 std 低于此值 ⇒ 纯色，判红
TH_STEP = 4.0                    # C4 1px 台阶（⚠️ 受 film_grain 影响，须与下一条**同时**超标）
TH_STEP_BAND = 6.0               # C4 3 列带均值台阶（合法帧实测最大 5.5）
TH_PANEL_DELTA = 8.0             # C5 外端连续性（2026-10-28 重新标定：相邻 3 列，实测 |Δ| ≤ 3.3）
PANEL_PROBE = 3                  # C5 取样列数。⛔ 别放大：面板内侧是「渐变到黑的倒角」，
                                 #   取 8 列以上会把面板表面亮带算进来 ⇒ arima −12.8 假红
PANEL_PAD = 8.0                  # band 向槽外多取的虚拟宽度（供 C5 取槽外相邻列）
TH_GAP_MIN = 2.0                 # 缝宽下限：< 此值 ⇒ 无有效缝，C1–C5 全部记 NOTE 跳过
                                 # （13 张真留黑 CG 里 9 张 gap≈1.1–1.2px，见 check_cg_fit_table 快照）

# --- 帧陈旧度（WARN 级，⛔ 不改退出码）--------------------------------------
STALE_DAYS = 7.0                 # W1 默认上限（可 --max-age-days 覆盖）
ENGINE_IMPL = (                  # W3 监视对象：缝的形态由这些文件决定
    os.path.join("YYZA", "game", "systems", "stage.rpy"),
    os.path.join("YYZA", "game", "images", "ui", "cg_gap_mask_l.png"),
    os.path.join("YYZA", "game", "images", "ui", "cg_gap_mask_r.png"),
)


def find_source(src_dir, cid):
    for ext in SRC_EXTS:
        p = os.path.join(src_dir, cid + ext)
        if os.path.isfile(p):
            return p
    return None


def pearson(xs, ys):
    n = len(xs)
    if n < 3 or n != len(ys):
        return None
    mx = sum(xs) / float(n)
    my = sum(ys) / float(n)
    sxx = sum((v - mx) ** 2 for v in xs)
    syy = sum((v - my) ** 2 for v in ys)
    if sxx <= 0 or syy <= 0:
        return None
    sxy = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    return sxy / math.sqrt(sxx * syy)


def std(xs):
    n = len(xs)
    if n < 2:
        return 0.0
    m = sum(xs) / float(n)
    return math.sqrt(sum((v - m) ** 2 for v in xs) / float(n))


def vcol_curve(gray, px, y0p, y1p):
    """取某物理列的竖向灰度曲线（PIL 裁剪，避免逐像素 python 循环）。"""
    col = gray.crop((px, y0p, px + 1, y1p))
    return list(col.tobytes())


def analyse(frame_path, src_path, verbose=True):
    """返回 (violations, notes)；violations 为 [(crit_id, msg)]。"""
    v, notes = [], []
    shot = Image.open(frame_path).convert("RGB")
    src = Image.open(src_path)
    sw, sh = shot.size
    src_w, src_h = src.size

    if sw < 200 or sh < 200:
        return [("INPUT", "真机帧尺寸异常 %dx%d" % (sw, sh))], notes

    sx, sy = sw / VW, sh / VH
    fit_w = src_w * TARGET_H / src_h
    if fit_w >= SLOT_W - 1.0:
        notes.append("fit_w=%.1f ≥ 槽宽 ⇒ 本图无缝隙，C1–C4 不适用" % fit_w)
        return v, notes

    gap = (SLOT_W - fit_w) / 2.0
    # 缝宽不足 ⇒ 五条判据全部不适用（⛔ 既不判红，也不假装"量过"）。
    # 本项目 13 张真留黑 CG 里 9 张是 1328×1776／1047×1400（fit_w≈807.6 ⇒ gap≈1.2px），
    # 那 1px「缝」实际上是抗锯齿边、不是填充区；硬量会把内容区第一列当缝 ⇒ 读数无意义。
    if gap < TH_GAP_MIN:
        notes.append("缝宽 %.1fpx < %.1fpx ⇒ 无有效缝（源图 aspect 已接近整槽），"
                     "C1–C5 均不适用；⛔ 别把这种帧当「通过」的证据"
                     % (gap, TH_GAP_MIN))
        return v, notes
    cs = SLOT_LEFT + gap                     # 预测内容起点（虚拟 x）
    # band 向左右各多取 PANEL_PAD：C5 要读「槽外」的面板内侧列（槽内取不到）
    x_p0 = int(round((SLOT_LEFT - PANEL_PAD) * sx))
    x_p1 = int(round((SLOT_LEFT + SLOT_W + PANEL_PAD) * sx)) + 1
    x_p0 = max(0, x_p0)
    x_p1 = min(sw, x_p1)
    y_p0 = int(round(BAND_Y[0] * sy))
    y_p1 = int(round(BAND_Y[1] * sy))

    band = shot.crop((x_p0, y_p0, x_p1, y_p1)).convert("L")
    cm = list(band.resize((band.width, 1), Image.BOX).tobytes())
    n_cm = len(cm)

    def cm_at(vx):
        i = int(round(vx * sx)) - x_p0
        return float(cm[max(0, min(n_cm - 1, i))])

    def phys(vx):
        """虚拟 x ⇒ **band 内**列索引（⛔ 别再 + x_p0：band 已按槽左界裁过，
        再加回绝对坐标会落到槽外/内容区，2026-10-27 阳性对照 ⑥⑦ 抓到过此错）。"""
        i = int(round(vx * sx)) - x_p0
        return max(0, min(n_cm - 1, i))

    # --- C1 中段塌陷（暗沟槽）--------------------------------------------
    seam_lo, seam_hi = SLOT_LEFT + 1.0, cs - 0.5
    seam_v = []
    x = seam_lo
    while x <= seam_hi:
        seam_v.append(cm_at(x))
        x += 1.0
    n_seam = len(seam_v)
    if n_seam >= TH_TROUGH_WIN + 2:
        win = TH_TROUGH_WIN
        win_means = [sum(seam_v[i:i + win]) / float(win)
                     for i in range(0, n_seam - win + 1)]
        trough = min(win_means)
        outer = sum(seam_v[:8]) / 8.0
        inner = sum(seam_v[-8:]) / 8.0
        floor_v = min(outer, inner)
        if trough < floor_v - TH_TROUGH:
            v.append(("C1", "缝中段最低 %.1f < 两端最低 %.1f − %.1f ⇒ 暗色沟槽"
                      "（外端 %.1f / 内端 %.1f）"
                      % (trough, floor_v, TH_TROUGH, outer, inner)))

    # --- C2 边界亮度 -----------------------------------------------------
    # ⚠️ 2026-11-06 教训（**曾经误改，已回退**）：曾把本判据从「6 列窗」收窄成
    #   「边界 2 列」，理由是「6 列窗跨越内容自身渐暗梯度」——那个根因分析建立在
    #   **一张错帧**上（探针 hold 期间剧本 scene 掉了画框 CG，帧里其实是
    #   bg_chapel_day）。🔴 帧取证必须**状态驱动**（master 层出现目标 tag 才拍），
    #   否则一切读数作废（skill `game-bug-hunt` §五·补·⑯ 已记）。
    #   真帧（`frame_cg_makkato_chapel.png`，状态驱动重抓）复核：k=2/3/4/6 四种窗宽
    #   **双侧全部通过**（左 Δ−1.0~−1.7／右 Δ−2.0~−3.0，均 ≤8.0）⇒ 6 列窗并非假红，
    #   收窄无依据 ⇒ 回退（35jg：假红须**证伪**后收窄，不能凭错帧改口径）。
    #   真帧逐列剖面（左/右缝）：k=1 Δ−1.0 ⇒ 边界连续（1px 裁切修复生效）。
    near = [cm_at(cs - k) for k in range(1, 7)]
    cont = [cm_at(cs + k) for k in range(1, 7)]
    m_near = sum(near) / len(near)
    m_cont = sum(cont) / len(cont)
    d_edge = m_near - m_cont
    if abs(d_edge) > TH_EDGE_DELTA:
        v.append(("C2", "缝贴 CG 侧均值 %.1f vs 内容首 6 列 %.1f ⇒ Δ%+.1f > %.1f"
                  "（像「整条压暗」旧缺陷）"
                  % (m_near, m_cont, d_edge, TH_EDGE_DELTA)))

    # --- C3 结构相关 -----------------------------------------------------
    seam_col = vcol_curve(band, phys(cs - 2.0), 0, band.height)
    cont_col = vcol_curve(band, phys(cs + 3.0), 0, band.height)
    s_seam, s_cont = std(seam_col), std(cont_col)
    if s_cont < TH_CORR_STD_SKIP:
        # ⚠️ 顺序要紧：内容本身没结构 ⇒ 缝「看起来纯色」是**必然**的，
        # ⛔ 不能据此判红（2026-10-27 阳性对照 ⑦ 抓到过反序误红）。
        notes.append("C3 跳过：内容首列 std=%.2f < %.1f（低对比度，相关不可靠，⛔ 非失败）"
                     % (s_cont, TH_CORR_STD_SKIP))
    elif s_seam < TH_SEAM_FLAT_STD:
        v.append(("C3", "缝贴 CG 侧列近乎纯色（std=%.2f）⇒ 未带源图结构" % s_seam))
    else:
        r = pearson(seam_col, cont_col)
        if r is None:
            notes.append("C3 跳过：相关系数不可算（seam std=%.2f / cont std=%.2f）"
                         % (s_seam, s_cont))
        elif r < TH_CORR:
            v.append(("C3", "缝列与内容首列竖向相关 r=%.3f < %.2f ⇒ 填充不是源图边缘结构"
                      % (r, TH_CORR)))

    # --- C4 边界台阶 -----------------------------------------------------
    # ⚠️ 2026-10-27 修：单列 1px 台阶**被 film_grain 噪声主导**——同一张 CG 连拍两
    # 次，makkato 的 1px 台阶在 0.0 与 6.0 之间跳（相邻两物理列在强对比边缘上差分
    # 只要 ±1 物理列就变 3–6 个灰阶）。⇒ 改成**双条件**：1px 台阶超标 **且**
    # 3 列带均值台阶也超标，才判「接缝线可见」。真接缝（夹具 ⑨ 的 +12 亮阶）
    # 两条同时超标；粒噪声只抬高前者。
    # 实测四帧（2026-10-27 抓取）1px / 3列带：arima 0.0/2.2、twins 2.0/3.5、
    # lake 1.0/0.3、makkato 0.0~6.0/5.5 ⇒ 带阈值 6.0（合法最大 5.5 + 余量）。
    step = abs(cm_at(cs) - cm_at(cs - 1.0))
    band_before = sum(cm_at(cs - k) for k in (3, 2, 1)) / 3.0
    band_after = sum(cm_at(cs + k) for k in (0, 1, 2)) / 3.0
    step_band = abs(band_before - band_after)
    if step > TH_STEP and step_band > TH_STEP_BAND:
        v.append(("C4", "预测内容起点台阶 1px %.1f > %.1f 且 3 列带 %.1f > %.1f"
                  " ⇒ 接缝线可见" % (step, TH_STEP, step_band, TH_STEP_BAND)))

    # --- 右缝同口径对账（C1R–C4R）----------------------------------------
    # 缝有**两条**：只量左缝时「左缝绿」会被当成「整体绿」（2026-10-29 主人 m01572 第 A 条）。
    # 取样一律镜像：cm_mir(vx) = cm_at(VW - vx)，轴＝槽中线 x=960；
    # ⛔ 不另写一套右缝算术（C5 已经踩过「取错带」的同类坑，两套算术会各自漂移）。
    def cm_mir(vx):
        return cm_at(VW - vx)

    def phys_mir(vx):
        return phys(VW - vx)

    seam_v_r = []
    x = seam_lo
    while x <= seam_hi:
        seam_v_r.append(cm_mir(x))
        x += 1.0
    n_seam_r = len(seam_v_r)
    if n_seam_r >= TH_TROUGH_WIN + 2:
        win = TH_TROUGH_WIN
        win_means = [sum(seam_v_r[i:i + win]) / float(win)
                     for i in range(0, n_seam_r - win + 1)]
        trough_r = min(win_means)
        outer_r = sum(seam_v_r[:8]) / 8.0
        inner_r = sum(seam_v_r[-8:]) / 8.0
        floor_r = min(outer_r, inner_r)
        if trough_r < floor_r - TH_TROUGH:
            v.append(("C1R", "右缝中段最低 %.1f < 两端最低 %.1f − %.1f ⇒ 暗色沟槽"
                      "（外端 %.1f / 内端 %.1f）"
                      % (trough_r, floor_r, TH_TROUGH, outer_r, inner_r)))

    # C2R 与 C2 同口径（6 列窗；2026-11-06 曾误收窄成边界 2 列，已回退，见左缝 C2 注释）
    near_r = [cm_mir(cs - k) for k in range(1, 7)]
    cont_r = [cm_mir(cs + k) for k in range(1, 7)]
    m_near_r = sum(near_r) / len(near_r)
    m_cont_r = sum(cont_r) / len(cont_r)
    d_edge_r = m_near_r - m_cont_r
    if abs(d_edge_r) > TH_EDGE_DELTA:
        v.append(("C2R", "右缝贴 CG 侧均值 %.1f vs 内容末 6 列 %.1f ⇒ Δ%+.1f > %.1f"
                  "（右缝与内容基准面不同）"
                  % (m_near_r, m_cont_r, d_edge_r, TH_EDGE_DELTA)))

    seam_col_r = vcol_curve(band, phys_mir(cs - 2.0), 0, band.height)
    cont_col_r = vcol_curve(band, phys_mir(cs + 3.0), 0, band.height)
    s_seam_r, s_cont_r = std(seam_col_r), std(cont_col_r)
    if s_cont_r < TH_CORR_STD_SKIP:
        notes.append("C3R 跳过：右缝内容末列 std=%.2f < %.1f（低对比度，相关不可靠，⛔ 非失败）"
                     % (s_cont_r, TH_CORR_STD_SKIP))
    elif s_seam_r < TH_SEAM_FLAT_STD:
        v.append(("C3R", "右缝贴 CG 侧列近乎纯色（std=%.2f）⇒ 未带源图结构" % s_seam_r))
    else:
        r_r = pearson(seam_col_r, cont_col_r)
        if r_r is None:
            notes.append("C3R 跳过：相关系数不可算（右缝 std=%.2f / 右内容 std=%.2f）"
                         % (s_seam_r, s_cont_r))
        elif r_r < TH_CORR:
            v.append(("C3R", "右缝列与内容末列竖向相关 r=%.3f < %.2f ⇒ 填充不是源图边缘结构"
                      % (r_r, TH_CORR)))

    step_r = abs(cm_mir(cs) - cm_mir(cs - 1.0))
    band_before_r = sum(cm_mir(cs - k) for k in (3, 2, 1)) / 3.0
    band_after_r = sum(cm_mir(cs + k) for k in (0, 1, 2)) / 3.0
    step_band_r = abs(band_before_r - band_after_r)
    if step_r > TH_STEP and step_band_r > TH_STEP_BAND:
        v.append(("C4R", "右缝内容起点台阶 1px %.1f > %.1f 且 3 列带 %.1f > %.1f"
                  " ⇒ 接缝线可见" % (step_r, TH_STEP, step_band_r, TH_STEP_BAND)))

    # --- C5 外端连续性（相邻面：缝最外 n 列 vs 面板最内 n 列）-----------------
    n = PANEL_PROBE

    def seg_mean(a, b):
        """虚拟 x 区间 [a, b) 的列均值（用 cm_at 口径，越界自动夹）。"""
        vals = []
        x = a
        while x < b:
            vals.append(cm_at(x + 0.5))
            x += 1.0
        return (sum(vals) / len(vals)) if vals else 0.0

    slot_r = SLOT_LEFT + SLOT_W
    pan_l = seg_mean(SLOT_LEFT - n, SLOT_LEFT)          # 面板最内 n 列
    sea_l = seg_mean(SLOT_LEFT, SLOT_LEFT + n)          # 缝最外 n 列（从槽左界起算）
    pan_r = seg_mean(slot_r, slot_r + n)
    sea_r = seg_mean(slot_r - n, slot_r)
    d_l, d_r = sea_l - pan_l, sea_r - pan_r
    for side, dd, pv, sv in (("左", d_l, pan_l, sea_l), ("右", d_r, pan_r, sea_r)):
        if abs(dd) > TH_PANEL_DELTA:
            v.append(("C5", "%s缝外端 %.1f vs %s面板末列 %.1f ⇒ Δ%+.1f > %.1f"
                      "（外端没接上相邻面：渐隐没生效，或缝底下不是黑底 ⇒ 会出现假边）"
                      % (side, sv, side, pv, dd, TH_PANEL_DELTA)))

    if verbose:
        print("  %-46s src=%dx%d fit_w=%.1f gap=%.1f cs=%.1f"
              % (os.path.basename(frame_path), src_w, src_h, fit_w, gap, cs))
        print("      缝贴CG %.1f / 内容首列 %.1f / Δ%+.1f ｜ seam_std=%.2f cont_std=%.2f"
              % (m_near, m_cont, d_edge, s_seam, s_cont))
        print("      面板末列/缝外端 左 Δ%+.1f（面板 %.1f）／右 Δ%+.1f（面板 %.1f）"
              % (d_l, pan_l, d_r, pan_r))
        print("      起点台阶 1px %.1f（阈 %.1f）／3列带 %.1f（阈 %.1f）"
              % (step, TH_STEP, step_band, TH_STEP_BAND))
        print("      右缝贴CG %.1f / 内容末列 %.1f / Δ%+.1f ｜ seam_std=%.2f cont_std=%.2f"
              % (m_near_r, m_cont_r, d_edge_r, s_seam_r, s_cont_r))
        print("      右起点台阶 1px %.1f（阈 %.1f）／3列带 %.1f（阈 %.1f）"
              % (step_r, TH_STEP, step_band_r, TH_STEP_BAND))
    return v, notes


def staleness(frame_path, src_path, max_age_days=STALE_DAYS):
    """帧陈旧度（W1/W2/W3）⇒ 返回警告字符串列表。⛔ 只做 WARN，不产生违规。"""
    import time
    warns = []
    try:
        t_frame = os.path.getmtime(frame_path)
    except OSError:
        return warns
    age_days = (time.time() - t_frame) / 86400.0
    if age_days > max_age_days:
        warns.append("W1 帧已陈旧 %.1f 天 > %.0f 天 ⇒ 读数可能不代表当前状态，"
                     "建议重取证（python tools/gen_cg_fit_frames.py）"
                     % (age_days, max_age_days))
    try:
        newer_src = (os.path.getmtime(src_path) - t_frame) / 86400.0
    except OSError:
        newer_src = 0.0
    if newer_src > 0:
        warns.append("W2 源图比帧新 %+.1f 天 ⇒ 该帧取证早于源图改动" % newer_src)
    newer_impl = []
    for rel in ENGINE_IMPL:
        p = os.path.join(ROOT, rel)
        try:
            dt = (os.path.getmtime(p) - t_frame) / 86400.0
        except OSError:
            continue
        if dt > 0:
            newer_impl.append("%s +%.1f 天" % (os.path.basename(rel), dt))
    if newer_impl:
        warns.append("W3 实现/蒙版比帧新 ⇒ 缝形态可能已变（%s）" % "、".join(newer_impl))
    return warns


def autodiscover_dirs():
    """默认找帧的目录序列：活的探针输出目录 → 最新的产物归档目录。

    为什么不是单一路径：证据帧按收尾规范会被搬进 `tools/_archive_products_<日期>/`，
    若把门禁钉死在活目录，归档一次就整器变盲（rc=2）。两者都试 ⇒ 归档不影响门禁。
    """
    cands = [os.path.join(ROOT, "tools", "_cgfit_shots")]
    arch = os.path.join(ROOT, "tools")
    if os.path.isdir(arch):
        hist = [d for d in os.listdir(arch)
                if d.startswith("_archive_products_") and os.path.isdir(os.path.join(arch, d))]
        for d in sorted(hist, reverse=True):
            cands.append(os.path.join(arch, d))
    return cands


def pick_dir(explicit=None):
    if explicit:
        return explicit
    for d in autodiscover_dirs():
        if not os.path.isdir(d):
            continue
        if any(fn.lower().endswith(".png") and RE_FRAME.match(fn) for fn in os.listdir(d)):
            return d
    return autodiscover_dirs()[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description="cg_frame 缝填充真机帧验收（慢档）")
    ap.add_argument("--dir", default=None,
                    help="真机帧目录（默认自动：tools/_cgfit_shots → 最新 _archive_products_*）")
    ap.add_argument("--src-dir", default=os.path.join(ROOT, "YYZA", "game", "images", "cg"),
                    help="CG 源图目录（默认 YYZA/game/images/cg）")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--max-age-days", type=float, default=STALE_DAYS,
                    help="帧陈旧度 WARN 上限（天，默认 %.0f；⛔ 只警告不判红）" % STALE_DAYS)
    a = ap.parse_args(argv)
    a.dir = pick_dir(a.dir)

    print("[cg-gap] 帧目录 %s" % a.dir)
    if not os.path.isdir(a.dir):
        print("[cg-gap] ⛔ 目录不存在 ⇒ 盲区（rc=2）")
        return 2

    frames = sorted(fn for fn in os.listdir(a.dir)
                    if fn.lower().endswith(".png") and RE_FRAME.match(fn))
    if not frames:
        print("[cg-gap] ⛔ 无 `frame_cg_*.png` 真机帧 ⇒ 盲区（rc=2）")
        print("       取证方法：YYZA/game/_probe_cgfit.rpy 的 `CAPTURE:` 模式 ＋")
        print("       renpy.exe <项目> run --warp script/<f>.rpy:<行号>")
        return 2

    total_v, total_n, measured, blind = [], 0, 0, []
    total_w = []
    for fn in frames:
        cid = RE_FRAME.match(fn).group(1)
        src = find_source(a.src_dir, cid)
        if not src:
            blind.append(cid)
            print("  %-46s ⛔ 源图缺失（%s）⇒ 计入盲区" % (fn, cid))
            continue
        try:
            v, notes = analyse(os.path.join(a.dir, fn), src, verbose=not a.quiet)
        except Exception as e:
            blind.append(cid)
            print("  %-46s ⛔ 解析失败 %r" % (fn, e))
            continue
        measured += 1
        for cid_, msg in v:
            total_v.append((fn, cid_, msg))
        total_n += len(notes)
        for n in notes:
            print("      NOTE %s" % n)
        for w in staleness(os.path.join(a.dir, fn), src, a.max_age_days):
            total_w.append((fn, w))
            print("      WARN %s" % w)

    print("[cg-gap] 扫描 %d 帧 ｜ 可量 %d ｜ 违规 %d ｜ NOTE %d ｜ 盲区 %d ｜ WARN %d"
          % (len(frames), measured, len(total_v), total_n, len(blind), len(total_w)))
    for fn, cid_, msg in total_v:
        print("  ❌ %s %s: %s" % (cid_, fn, msg))
    if blind:
        print("  盲区：%s" % "、".join(blind))

    if total_v:
        return 1
    if measured == 0:
        print("[cg-gap] ⛔ 一帧都量不了 ⇒ 盲区（rc=2）")
        return 2
    if not a.quiet:
        print("✅ 缝填充判据全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
