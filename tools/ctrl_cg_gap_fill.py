#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_check_cg_gap_fill.py —— `check_cg_gap_fill.py` 的阳性对照（2026-10-27）

判据（AGENTS 35gb / game-bug-hunt）：**新检查器必须自带阳性对照**——
「跑出 0 违规」只证明它没崩，不证明它会报警。

本对照在临时目录里用**合成真机帧**（形状与 `cg_frame` 的合成结果同构：左右面板 555 宽、
中央槽 810 宽、内容按 933×1400 源图缩到 719.7×1080、两侧各留 45px 缝）造夹具，
逐条断言「该报的报、不该报的不报、量不到就 rc=2」。

⭐ 关键的三条反误报位（都是本轮实跑踩到的）：
  · ⑤ **深色**：缝内本来就暗（ash 面板内侧近黑、CG 边缘极暗）⇒ ⛔ 不能判黑带。
    初版判据「近黑列连续宽度」正是在真机帧上把 arima_18（连续 10 列 <3）误报成缺陷，
    改判据后由本项守住。
  · ⑦ **低对比度**：内容首列 std < 8 ⇒ 相关系数不可靠 ⇒ 只记 NOTE，⛔ 不算失败。
  · ⑧ **无缝隙**：fit_w ≥ 槽宽 ⇒ 根本没有缝，⛔ 不能因为没有缝就判红。

夹具来源（2026-10-27 主人点名抽出通用模板）
------------------------------------------
造缝／造帧的机制已抽到 `tools/fixture_two_layer_alpha.py`（「双层叠加 ＋ alpha 渐变带」通用
模板，几何参数化）。本对照只负责「按 CG 几何把模板配起来 ＋ 逐条断言」，⛔ 不再各写一份
`_seam()`。⑬ 直接跑模板自检（两套不同几何），⑭ 验证帧陈旧度只 WARN 不判红。

跑法：`python tools/ctrl_cg_gap_fill.py`（零依赖 PIL，秒级）

🔴 2026-11-07 合并（主人点名授权「合并双夹具」）：本文件是**唯一实现**（登记表
`checkers.json` 的 accept 登记件）。`tools/ctrl_check_cg_gap_fill.py` 只作兼容转发，
⛔ 不再维护第二份实现 —— 两份曾各自演化：旧名里只长到 17 项且有 C2R 独坏⑰ ＋
`rmtree_safe`（35xs），新名里有 C5 异色⑱⑲ 却丢了这两样。本轮取**并集**＝19 项，
只增不减：⑰ 保留为「右缝独坏」，C5 异色两条顺延为 ⑱／⑲。
"""
import math
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import os
import shutil
import subprocess
import sys
import tempfile
import time

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import fixture_two_layer_alpha as fx          # noqa: E402  （同目录夹具模板）

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_cg_gap_fill.py")
PY = sys.executable
# ⑬ 会用 subprocess 起本文件的 python 跑夹具模板自检 —— 子进程继承不到调用方的
# PYTHONIOENCODING（本仓 check_encoding_guard 核 D 有硬检查），故在模块级兜底设成 UTF-8。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

VW, VH = 1920, 1080
SLOT_LEFT, SLOT_W = 555, 810
GAP = 45                      # (810 - 933*1080/1400)/2 ≈ 45.05
CW = SLOT_W - 2 * GAP         # 720 内容宽
PANEL_W = 555

_CACHE = {}

# 模板实例：CG 缝的真实几何（槽 555..1365、缝 45、面板 555 宽）。
FIX = fx.TwoLayerAlpha(vw=VW, vh=VH, slot_left=SLOT_LEFT, slot_w=SLOT_W,
                       panel_w=PANEL_W, gap=GAP, masks=(fx.MASK_L, fx.MASK_R))

# 本对照沿用的模式名 → 模板模式名（历史用例名保持不变，便于对照日志逐条比对）
_MODE = {"good": "feather", "black": "black", "groove": "groove", "flat": "flat",
         "fadetoblack": "fade_to_black", "dip": "dip", "opaque": "opaque"}


def _panel_texture(base=90):
    """面板纹理；`base` 可造不同亮度的面板（C5 用例要「左右异色」）。"""
    key = "panel_%d" % base
    if key not in _CACHE:
        data = bytes(base + (y * 6) // VH + (x * 13 + y * 5) % 7 - 3
                     for y in range(VH) for x in range(PANEL_W))
        _CACHE[key] = Image.frombytes("L", (PANEL_W, VH), data)
    return _CACHE[key]


def _content_texture():
    if "content" not in _CACHE:
        data = bytes(min(255, max(0, 60 + (y * 70) // VH + (x * 37 + y * 11) % 13))
                     for y in range(VH) for x in range(CW))
        _CACHE["content"] = Image.frombytes("L", (CW, VH), data)
    return _CACHE["content"]


def _content_lowcontrast():
    if "lowc" not in _CACHE:
        data = bytes(120 + (x * 7 + y * 3) % 3 - 1 for y in range(VH) for x in range(CW))
        _CACHE["lowc"] = Image.frombytes("L", (CW, VH), data)
    return _CACHE["lowc"]


def build_frame(path, content=None, seam_mode="good", bright=0, seam_bright=0,
                back_r=None):
    """按 CG 几何造整帧；造缝交给通用模板 `fixture_two_layer_alpha`。

    seam_mode 沿用本对照的历史名字（good/black/groove/flat/dip/fadetoblack）。
    `seam_bright`：造缝时取**加亮后**的边缘结构（⑨ 用它拉开边界亮度）。
    `back_r`：右侧面板纹理（默认＝左面板 ⇒ 对称；⑱ 异色合法帧用真引擎语义）。
    """
    if "|" in seam_mode:
        seam_mode = seam_mode.split("|")[0]
    base = content or _content_texture()
    # 造缝默认取**未加亮**的内容边缘（⛔ 别用渲染里那份加亮后的 front，否则 ⑨
    # 「内容 +12 而缝仍取原边缘」这个亮阶用例会被自己抹平 —— 2026-10-27 踩过）。
    seam_src = (base.point(lambda v: min(255, v + seam_bright))
                if seam_bright else base)
    img = FIX.render(_panel_texture(), base, front_seam=seam_src, bright=bright,
                     back_r=back_r, mode=_MODE.get(seam_mode, seam_mode))
    img.save(path)


def build_case(tmp, name, src_size=(933, 1400), content=None,
               seam_mode="good", bright=0, seam_bright=0, frame=None,
               back_r=None):
    d_frames = os.path.join(tmp, name, "frames")
    d_src = os.path.join(tmp, name, "src")
    os.makedirs(d_frames, exist_ok=True)
    os.makedirs(d_src, exist_ok=True)
    cid = "cg_ctrl_" + name
    Image.new("RGB", src_size, (30, 30, 30)).save(os.path.join(d_src, cid + ".png"))
    if frame is None:
        build_frame(os.path.join(d_frames, "frame_%s.png" % cid),
                    content=content, seam_mode=seam_mode, bright=bright,
                    seam_bright=seam_bright, back_r=back_r)
    else:
        frame.save(os.path.join(d_frames, "frame_%s.png" % cid))
    return d_frames, d_src


def run(d_frames, d_src):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([PY, CHECKER, "--dir", d_frames, "--src-dir", d_src],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    ok = 0
    fail = []
    tmp = tempfile.mkdtemp(prefix="ctrl_cggap_")
    try:
        # ① 合格帧 ⇒ rc=0
        rc, out = run(*build_case(tmp, "good"))
        if rc == 0 and "✅" in out and "❌ C" not in out:
            ok += 1
        else:
            fail.append("① 合格帧未通过 rc=%s out=%r" % (rc, out[-400:]))

        # ② 缝中段塌陷（暗沟槽）⇒ rc=1 且点名 C1
        rc, out = run(*build_case(tmp, "dip", seam_mode="dip"))
        if rc == 1 and "C1" in out and "沟槽" in out:
            ok += 1
        else:
            fail.append("② 中段塌陷未抓到 rc=%s out=%r" % (rc, out[-400:]))

        # ③ 整条压暗 ×0.5（历史缺陷）⇒ rc=1 且点名 C2
        rc, out = run(*build_case(tmp, "groove", seam_mode="groove"))
        if rc == 1 and "C2" in out:
            ok += 1
        else:
            fail.append("③ 整条压暗未抓到 rc=%s out=%r" % (rc, out[-400:]))

        # ④ 纯黑缝 ⇒ rc=1（C2 边界亮度差爆掉）
        rc, out = run(*build_case(tmp, "black", seam_mode="black"))
        if rc == 1 and "C2" in out:
            ok += 1
        else:
            fail.append("④ 纯黑缝未抓到 rc=%s out=%r" % (rc, out[-400:]))

        # ⑤ 深色但**合法**（面板/边缘本来就暗）⇒ ⛔ 不许红（初版判据的误报位）
        dark = _content_texture().point(lambda v: max(0, v - 70))
        rc, out = run(*build_case(tmp, "darklegit", content=dark))
        if rc == 0:
            ok += 1
        else:
            fail.append("⑤ 深色合法帧被误报 rc=%s out=%r" % (rc, out[-400:]))

        # ⑥ 中性灰缝（丢结构）⇒ rc=1 且点名 C3
        rc, out = run(*build_case(tmp, "flat", seam_mode="flat"))
        if rc == 1 and "C3" in out:
            ok += 1
        else:
            fail.append("⑥ 纯色缝未抓到 rc=%s out=%r" % (rc, out[-400:]))

        # ⑦ 低对比度内容 ⇒ rc=0 且给 NOTE（⛔ 不算失败）
        rc, out = run(*build_case(tmp, "lowc", content=_content_lowcontrast()))
        if rc == 0 and "NOTE" in out and "C3 跳过" in out:
            ok += 1
        else:
            fail.append("⑦ 低对比度未给 NOTE 或误红 rc=%s out=%r" % (rc, out[-400:]))

        # ⑧ 无缝隙（fit_w ≥ 槽宽）⇒ rc=0 且 NOTE「无缝隙」
        rc, out = run(*build_case(tmp, "noseam", src_size=(VW, VH)))
        if rc == 0 and "无缝隙" in out:
            ok += 1
        else:
            fail.append("⑧ 无缝隙未给 NOTE rc=%s out=%r" % (rc, out[-400:]))

        # ⑨ 边界亮阶（内容整体 +12、缝仍取原边缘）⇒ rc=1（C2／C4）
        rc, out = run(*build_case(tmp, "step", bright=12))
        if rc == 1 and ("C2" in out or "C4" in out):
            ok += 1
        else:
            fail.append("⑨ 边界亮阶未抓到 rc=%s out=%r" % (rc, out[-400:]))

        # ⑩ 空目录 ⇒ rc=2（⛔ 不许静默通过）
        empty = os.path.join(tmp, "empty", "frames")
        os.makedirs(empty, exist_ok=True)
        rc, out = run(empty, os.path.join(tmp, "empty", "frames"))
        if rc == 2:
            ok += 1
        else:
            fail.append("⑩ 空目录未报盲区 rc=%s out=%r" % (rc, out[-400:]))

        # ⑪ 缝外端淡入**黑**（而底下面是亮面板）⇒ rc=1 且点名 C5
        rc, out = run(*build_case(tmp, "fadeblack", seam_mode="fadetoblack"))
        if rc == 1 and "C5" in out:
            ok += 1
        else:
            fail.append("⑪ 外端淡入黑未抓到 rc=%s out=%r" % (rc, out[-400:]))

        # ⑫ 亮面板 ＋ 正确缝 ⇒ C5 不许红（frost/雪景那类）
        rc, out = run(*build_case(tmp, "goodbright"))
        if rc == 0 and "C5" not in out:
            ok += 1
        else:
            fail.append("⑫ 亮面板正确缝被误报 rc=%s out=%r" % (rc, out[-400:]))
        # ⑬ 夹具模板自检（两套**不同几何**）：证明造缝机制不是写死 555/810/45
        p = subprocess.run([PY, fx.__file__, "--self-test"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        if p.returncode == 0 and "自检通过" in (p.stdout or ""):
            ok += 1
        else:
            fail.append("⑬ 夹具模板自检未通过 rc=%s out=%r"
                        % (p.returncode, ((p.stdout or "") + (p.stderr or ""))[-400:]))

        # ⑭ 陈旧帧 ⇒ rc=0 但必须给 W1 WARN（陈旧度只警告、⛔ 不判红）
        frame = Image.open(os.path.join(tmp, "good", "frames",
                                        "frame_cg_ctrl_good.png"))
        d_frames, d_src = build_case(tmp, "stale", frame=frame)
        fpath = os.path.join(d_frames, "frame_cg_ctrl_stale.png")
        old = time.time() - 30 * 86400
        os.utime(fpath, (old, old))
        rc, out = run(d_frames, d_src)
        if rc == 0 and "W1" in out:
            ok += 1
        else:
            fail.append("⑭ 陈旧帧未给 W1 WARN 或误判红 rc=%s out=%r"
                        % (rc, out[-400:]))

        # ⑮ 窄缝（源图 1328×1776 ⇒ gap≈1.2px）⇒ rc=0 但必须明说「无有效缝、判据不适用」
        #    ⛔ 不许静默通过（那会把「没量」伪装成「量过且合格」）。
        rc, out = run(*build_case(tmp, "subpixel", src_size=(1328, 1776)))
        if rc == 0 and "无有效缝" in out:
            ok += 1
        else:
            fail.append("⑮ 窄缝未标「无有效缝」或误判 rc=%s out=%r"
                        % (rc, out[-400:]))
        # ⑯ 渐隐完全没生效（整条缝＝内容色）⇒ 外端没接上相邻面 ⇒ rc=1 且点名 C5
        #    2026-10-28 加：C5 重新定义为「相邻面连续性」后，必须有一条直接打这一点的用例。
        rc, out = run(*build_case(tmp, "opaque", seam_mode="opaque"))
        if rc == 1 and "C5" in out:
            ok += 1
        else:
            fail.append("⑯ 外端未渐隐未抓到 rc=%s out=%r" % (rc, out[-400:]))
        # ⑰ **只有右缝坏**（左缝完好）⇒ 必须点名 C2R，⛔ 不许「左缝绿＝整体绿」。
        #    2026-10-29 加（主人 m01572 第 A 条）：此前 C1–C4 只量左缝，右侧从来没被验过。
        #    造法：直接在合格帧上把**右缝内段**（内容右起点右侧 10 列）提亮 +18 —— 左缝不动。
        d_frames, d_src = build_case(tmp, "rightonly")
        fp = os.path.join(d_frames, "frame_cg_ctrl_rightonly.png")
        im = Image.open(fp).convert("RGB")
        cs_v = SLOT_LEFT + (SLOT_W - 933 * 1080.0 / 1400.0) / 2.0    # 左内容起点 ≈600.1
        cs_r = SLOT_LEFT + SLOT_W - (cs_v - SLOT_LEFT)               # 右内容起点 ≈1319.9
        box = (int(math.ceil(cs_r)), 100,
               int(math.floor(SLOT_LEFT + SLOT_W)), 680)
        patch = im.crop(box).point(lambda x: min(255, x + 18))
        im.paste(patch, box)
        im.save(fp)
        rc, out = run(d_frames, d_src)
        if rc == 1 and "❌ C2R" in out and "❌ C2 " not in out:
            ok += 1
        else:
            fail.append("⑰ 右缝独坏未点名 C2R（或误报左缝）rc=%s out=%r"
                        % (rc, out[-400:]))
        # ⑱ 左右面板异色（真引擎 frost 面板左 111~124／右 54~74）＋ 缝各对齐**各自**面板
        #    ⇒ rc=0 且 C5 不许红。2026-11-06 加（旧名里的⑰，合并时顺延为⑱）：
        #    C5 本就是「左缝对左面板／右缝对右面板」，但旧对照只有对称面板 ⇒
        #    逐侧语义从未被非平凡地验证过。
        rc, out = run(*build_case(tmp, "goodasym", back_r=_panel_texture(28)))
        if rc == 0 and "C5" not in out:
            ok += 1
        else:
            fail.append("⑱ 异色面板各对齐被误报 rc=%s out=%r" % (rc, out[-400:]))
        # ⑲ 左右面板异色 ＋ 右缝错淡到**左**面板色（frost 式错配）⇒ rc=1 且点名 C5
        #    （旧名里的⑱）。造法：先渲染对称亮面板（两条缝都淡到亮面板色），
        #    再把右面板区域盖成暗色 —— 缝条（1320..1364）不在这块区域内，
        #    外端仍亮、pan_r（1365..1368）变暗 ⇒ 右侧 C5 必红。
        bad_frame = FIX.render(_panel_texture(), _content_texture(), mode="feather")
        bad_frame.paste(_panel_texture(28), (SLOT_LEFT + SLOT_W, 0))
        rc, out = run(*build_case(tmp, "mismatch", frame=bad_frame))
        if rc == 1 and "C5" in out:
            ok += 1
        else:
            fail.append("⑲ 异色面板右缝错配未抓到 rc=%s out=%r" % (rc, out[-400:]))
    finally:
        # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
        #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
        if not rmtree_safe(tmp, tries=3):
            print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    total = 19
    for f in fail:
        print("❌ " + f)
    print("=" * 60)
    if ok == total:
        print("✅ 阳性对照全部通过（%d/%d）" % (ok, total))
        return 0
    print("❌ 阳性对照未通过 %d/%d" % (ok, total))
    return 1


if __name__ == "__main__":
    sys.exit(main())
