# -*- coding: utf-8 -*-
"""把 images_spr_png.rpy 的「bbox 段」拆到独立文件 images_spr_bbox.rpy（C 方案）。

C 方案要解决的真问题（只读模拟实测，判据 35sg）：
  `tools/spr_png_import.py:_rewrite_rpy()` 用 `open(...,'w')` **整文件重写**
  `images_spr_png.rpy`，而它只写 `_SPR_SIZE` ＋ **旧版画布对齐**版 `spr_fit_alpha`
  ＋ image 声明 ⇒ **不写**三表／`_spr_series`／crop 版 `spr_fit_alpha`
  ⇒ 任何人重跑立绘导入 ⇒ 1710 行掉到 830 行，且**不报错**（安全默认兜住崩溃，
    代价是换表情人物跳大小 yugao 系列极差 224px ＋ 大画布图撑出屏幕 1317 高 > 1080）。

本脚本做**一次性拆分**（幂等）：
  1. 从 images_spr_png.rpy 摘出「三表段 ＋ _spr_series ＋ crop 版 spr_fit_alpha」
  2. 写成独立 `YYZA/game/images_spr_bbox.rpy`（init offset = 2，晚于 nohu 的 offset 1）
  3. images_spr_png.rpy 里的旧版 `spr_fit_alpha` **保留**（它是 import 的产物），
     但改为**薄壳**：只调 `spr_fit_alpha_bbox`（新文件里的 crop 版）
     ⇒ import 重跑后旧版被覆盖也**不会**降级（降级路径已断）
  4. 两侧都加头注指纹，指明对方文件

⚠️ 为什么用「薄壳」而不是「直接删掉旧版」：
   import 重跑会用**旧版** spr_fit_alpha 覆盖同名定义 ⇒ 若 crop 版与它同名，
   后者胜（Ren'Py 同名 def 后者覆盖）⇒ 画面又降级。
   故新文件里的函数**改名**为 `spr_fit_alpha_bbox`，旧版薄壳调用它 ⇒ 永不被覆盖。
"""
import io
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
SRC = os.path.join(ROOT, "YYZA", "game", "images_spr_png.rpy")
DST = os.path.join(ROOT, "YYZA", "game", "images_spr_bbox.rpy")
# 摘取区间：从三表段头注释开始，到 crop 版 spr_fit_alpha 函数结束（即 image 声明段之前）
START_MARK = "# ==================================================================\n# _SPR_FIG"
END_MARK = "\n## ---- 透明底立绘图像声明 ----"

NEW_HEADER = """# -*- coding: utf-8 -*-
## 透明底立绘**人物包围盒三表** ＋ 按人物对齐的 `spr_fit_alpha_bbox`
##   —— 由 tools/gen_spr_bbox_table.py 生成数据、tools/split_spr_bbox.py 拆出，⛔ 勿手改
##
## 🔴 为什么独立成文件（判据 35sg · 2026-10-25）：
##   原先三表＋crop 版 `spr_fit_alpha` 混在 `images_spr_png.rpy` 里，而那个文件是
##   `tools/spr_png_import.py` 的**整文件重写产物** ⇒ 重跑导入会把三表整体清空、
##   并把 `spr_fit_alpha` 退回旧版（整张画布缩放）⇒ **不报错但画面悄悄变差**
##   （换表情人物跳大小 yugao 系列极差 224px；大画布图撑出屏幕 1317 高 > 1080）。
##   拆开后：import 只碰 `images_spr_png.rpy`（声明 ＋ `_SPR_SIZE`），
##   本文件独立持有三表与 crop 版 ⇒ 两边职责清晰，重跑不再互相覆盖。
##
## ⚠️ init offset = 2：**必须晚于** `images_nohu_spr.rpy`（offset 1）——
##   `_SPR_SIZE` 由 offset 0 的 `images_spr_png.rpy` 建表、offset 1 的 nohu 文件补键；
##   本文件的 `spr_fit_alpha_bbox` 在运行期读它，故 offset 2 最稳。
##   （Ren'Py init 顺序：先按 offset 升序，同 offset 再按文件名序。）
##
## ⚠️ 函数名是 `spr_fit_alpha_bbox`（⛔ 不叫 `spr_fit_alpha`）：
##   import 重跑会用**旧版** `spr_fit_alpha` 覆盖同名定义（同名 def 后者胜）
##   ⇒ 若本文件也用同名，crop 版会被覆盖回旧版 ⇒ 降级路径依然存在。
##   改名后，`images_spr_png.rpy` 的旧版只作**薄壳**调用本函数 ⇒ 永不被降级。
##
## ⚠️ 重跑两步：`python tools/gen_spr_bbox_table.py`
##      ⇒ `python tools/apply_spr_bbox_tables.py`
"""


def main():
    # 🔴 判据 35nq：`--help` 必须在**任何写盘动作之前**退出，
    #    否则 `--help` 会静默把文件改了。
    # ⚠️ 此守卫必须排在 `sys.stdout.reconfigure(...)` 之后（否则 print 撞 GBK 崩）。
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:
        print(__doc__)
        return 0

    raw = io.open(SRC, "r", encoding="utf-8", newline="").read()
    nl = "\r\n" if raw.count("\r\n") > (raw.count("\n") - raw.count("\r\n")) else "\n"
    text = raw.replace("\r\n", "\n")

    s = text.find(START_MARK)
    e = text.find(END_MARK)
    if s < 0 or e < 0 or e <= s:
        # 幂等：源文件里已无三表段 ⇒ 说明拆分已完成 ⇒ 报「已完成」而不是「定位失败」
        if "_SPR_FIG = {}" not in text and os.path.exists(DST):
            print("✅ 已是拆分后状态（源文件无三表段，%s 存在）——无需重跑"
                  % os.path.basename(DST))
            return 0
        print("❌ 摘取区间定位失败：start=%d end=%d" % (s, e))
        return 2
    block = text[s:e]
    print("摘取区间：行 %d..%d ｜ %d 字符" % (
        text[:s].count("\n") + 1, text[:e].count("\n") + 1, len(block)))

    # ── 1) 组装新文件 ──────────────────────────────────────────────
    #    把 crop 版 spr_fit_alpha 改名，其余原样搬。
    newblk = block.replace("def spr_fit_alpha(img, h=1040):",
                           "def spr_fit_alpha_bbox(img, h=1040):")
    if "def spr_fit_alpha_bbox" not in newblk:
        print("❌ 改名失败：未找到 def spr_fit_alpha")
        return 2
    # 新文件里需要 init python: 包裹（原文件里三表已在 init python 块内）
    #    ⇒ 原样保留缩进即可（4 空格），但要补 init offset 与 init python: 头。
    #    找原 init python 块的位置：三表段之前最近的 "init python:"
    ip = text.rfind("init python:", 0, s)
    if ip < 0:
        print("❌ 未找到 init python: 块")
        return 2
    indent_block = text[ip:text.find("\n", ip) + 1]  # "init python:\n"
    body = text[text.find("\n", ip) + 1:s]           # init python 块内、到三表段前的部分
    # body 含 _SPR_SIZE 表 —— ⛔ 不能搬（那是 import 的产物）⇒ 只搬三表段本体
    del body
    dst_text = NEW_HEADER + "\ninit offset = 2\n\ninit python:\n" + newblk.rstrip("\n") + "\n"

    # ── 2) 改源文件：删掉三表段，把 crop 版 spr_fit_alpha 换成薄壳 ──
    #    先定位 crop 版函数体（它含 crop=）
    ci = text.find("    def spr_fit_alpha(img, h=1040):")
    if ci < 0:
        print("❌ 未找到 crop 版 spr_fit_alpha")
        return 2
    # 函数结束 = 下一个顶层 "## ----" 之前的缩进块结束
    cend = text.find(END_MARK, ci)
    if cend < 0:
        print("❌ 未找到 crop 版函数结尾")
        return 2
    old_fn = text[ci:cend]

    thin = '''    def spr_fit_alpha(img, h=1040):
        """薄壳：转发到 `spr_fit_alpha_bbox`（crop 版，按人物 bbox ＋ 系列对齐）。

        🔴 2026-10-25 判据 35sg：本文件是 `tools/spr_png_import.py` 的**整文件重写产物**
        ⇒ 重跑导入会把这里换成**旧版**（整张画布缩放）⇒ 换表情人物跳大小。
        故真正的实现放在独立文件 `images_spr_bbox.rpy`（`spr_fit_alpha_bbox`），
        本函数只做转发 ⇒ 无论本文件被重跑覆盖多少次，**画面都不会降级**。
        """
        return spr_fit_alpha_bbox(img, h=h)
'''
    # 删掉三表段 + 原 crop 版函数，换成薄壳
    newsrc = text[:s] + thin + text[cend:]

    # ── 3) 源文件头注补一行指针 ────────────────────────────────────
    ptr_anchor = "## 后声明同名 image，覆盖 JPEG 伪立绘的 01-05；06-20 仍走旧 JPEG 兜底。\n"
    ptr_new = ptr_anchor + (
        "## 🔴 人物包围盒三表 ＋ crop 版 `spr_fit_alpha` **已拆到 `images_spr_bbox.rpy`**\n"
        "##   （判据 35sg：本文件被 import 整文件重写，三表放这里会被清空且不报错）\n")
    if newsrc.count(ptr_anchor) != 1:
        print("❌ 头注锚点命中 %d 次" % newsrc.count(ptr_anchor))
        return 2
    newsrc = newsrc.replace(ptr_anchor, ptr_new)

    # ── 4) 自检 ────────────────────────────────────────────────────
    for sym in ("_SPR_FIG = {}", "_SPR_BBOX = {}", "_SPR_SERIES_DISP_H = {}",
                "def spr_fit_alpha_bbox", "def _spr_series", "import re as _re_mod"):
        if sym not in dst_text:
            print("❌ 新文件缺符号：%s" % sym)
            return 2
    if "def spr_fit_alpha(img" not in newsrc:
        print("❌ 源文件薄壳缺失")
        return 2
    if "_SPR_FIG[" in newsrc:
        print("❌ 源文件仍残留三表条目")
        return 2
    n_fig = len(re.findall(r'_SPR_FIG\["', dst_text))
    n_bb = len(re.findall(r'_SPR_BBOX\["', dst_text))
    n_sh = len(re.findall(r'_SPR_SERIES_DISP_H\["', dst_text))
    n_nohu = len(re.findall(r'_SPR_FIG\["spr_nohu_', dst_text))
    print("新文件三表：_SPR_FIG %d ｜ _SPR_BBOX %d ｜ _SPR_SERIES_DISP_H %d ｜ nohu %d"
          % (n_fig, n_bb, n_sh, n_nohu))
    print("源文件：%d 行 → %d 行" % (text.count("\n"), newsrc.count("\n")))
    print("新文件：%d 行" % dst_text.count("\n"))

    if "--check" in sys.argv[1:]:
        print("（--check 模式，未写盘）")
        return 0

    # ── 5) 写盘（走 wb_io.write_checked：快照→备份→原子写→强制校验→失败回滚） ──
    # 🔴 判据 35hz/35ia：⛔ 不用裸 open() 写盘 ⇒ 写完不看就是温床。
    #    write_checked 内部负责 eol 转换（传入的 text 必须只含 \n）。
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import wb_io

    def w(path, t, tag, must=(), must_not=()):
        wb_io.write_checked(path, t, eol=nl, backup_tag=tag,
                            must_contain=must, must_not_contain=must_not)
        print("✅ 已写 %s（行尾 %s，备份 .bak_%s）"
              % (os.path.basename(path), repr(nl), tag))

    w(SRC, newsrc, "split1",
      must=("def spr_fit_alpha(img, h=1040):", "spr_fit_alpha_bbox(img, h=h)"),
      must_not=("_SPR_FIG[", "_SPR_BBOX[", "_SPR_SERIES_DISP_H["))
    w(DST, dst_text, "split1",
      must=("def spr_fit_alpha_bbox", "def _spr_series", "import re as _re_mod",
            "_SPR_FIG = {}", "_SPR_BBOX = {}", "_SPR_SERIES_DISP_H = {}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
