# -*- coding: utf-8 -*-
"""把 tools/spr_bbox_tables.rpy.txt（gen_spr_bbox_table.py 的产物）整块粘贴进
YYZA/game/images_spr_bbox.rpy 的「人物包围盒三表」段。

⛔ 为什么要有这个脚本（判据 35om／35sl）：
   三表（`_SPR_FIG`／`_SPR_BBOX`／`_SPR_SERIES_DISP_H`）此前靠**手工整块粘贴**，
   而 `spr_png_import.py:_rewrite_rpy()` 是 `open(...,'w')` 整文件重写、**不含**这三表
   ⇒ 任何人重跑立绘导入都会把它们整体清空，且清空后**不报错**（spr_fit_alpha 走
   「无 bbox ⇒ 回落画布对齐」的安全默认，画面只是悄悄变差）。
   有了本脚本，至少「重贴」是一步命令，而不是靠记忆手贴。

🔴 2026-10-25 判据 35sg（C 方案）：三表已从 `images_spr_png.rpy` **拆到**
   `images_spr_bbox.rpy`（那个文件才是 import 的整文件重写产物）⇒ 本脚本的粘贴
   **目标已改为新文件**。⛔ 改回旧目标会让 import 重跑再次清空三表。

用法：
    python tools/apply_spr_bbox_tables.py            # 写入（幂等）
    python tools/apply_spr_bbox_tables.py --check    # 只比对，不改文件
退出码：0＝一致或已写入／1＝--check 有差异／2＝标记段定位失败
"""
import io
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "YYZA", "game", "images_spr_bbox.rpy")
FRAG = os.path.join(ROOT, "tools", "spr_bbox_tables.rpy.txt")

START = ("# ==================================================================\n"
         "# _SPR_FIG")
END_MARK = "\n\n    import re as _re_mod"

HEADER = """# ==================================================================
# _SPR_FIG ／ _SPR_BBOX ／ _SPR_SERIES_DISP_H —— 人物 alpha 包围盒与系列基准显示高
#   用途：`spr_fit_alpha_bbox` 按「人物」而非「画布」对齐 ⇒ 换表情时人物不跳大小。
#   ⚠️ 本段由 `tools/gen_spr_bbox_table.py` 生成，⛔ 勿手改（改了下次重跑就丢）。
#   ⚠️ 数据源：`images_spr_png.rpy` 的 `_SPR_SIZE` ／ 字面 `image` 声明
#      ＋ `images_nohu_spr.rpy` 的 `_NOHU_SPR` 表
#      （2026-10-25 起纳入鸦 DLC 61 张；此前 nohu 系**全部**回落画布对齐）。
#   ⚠️ 重跑两步：`python tools/gen_spr_bbox_table.py`
#      ⇒ `python tools/apply_spr_bbox_tables.py`
# ==================================================================
"""


def build():
    if not os.path.exists(FRAG):
        print("❌ 缺片段文件：%s（先跑 tools/gen_spr_bbox_table.py）" % FRAG)
        sys.exit(2)
    frag = io.open(FRAG, encoding="utf-8", newline="").read().replace("\r\n", "\n")
    lines = frag.split("\n")
    # 去掉片段自带的「请整块粘贴」首行与其后的空行
    while lines and (lines[0].startswith("# ===== 由") or not lines[0].strip()):
        lines.pop(0)
    body = "\n".join(lines).rstrip("\n")
    return HEADER + body + "\n"


def main():
    check = "--check" in sys.argv[1:]
    if "--help" in sys.argv[1:] or "-h" in sys.argv[1:]:
        print(__doc__)
        return 0

    raw = io.open(TARGET, "r", encoding="utf-8", newline="").read()
    nl = "\r\n" if raw.count("\r\n") > (raw.count("\n") - raw.count("\r\n")) else "\n"
    text = raw.replace("\r\n", "\n")

    s = text.find(START)
    e = text.find(END_MARK)
    if s < 0 or e < 0 or e <= s:
        print("❌ 标记段定位失败：start=%d end=%d" % (s, e))
        return 2

    new = text[:s] + build() + text[e:]

    # 自检：三表条数 + 关键符号仍在
    n_fig = len(re.findall(r'_SPR_FIG\["', new))
    n_bb = len(re.findall(r'_SPR_BBOX\["', new))
    n_sh = len(re.findall(r'_SPR_SERIES_DISP_H\["', new))
    n_nohu = len(re.findall(r'_SPR_FIG\["spr_nohu_', new))
    # 🔴 2026-10-25 C 方案：crop 版函数已改名 `spr_fit_alpha_bbox`
    #    （同名会被 import 重跑的旧版覆盖 ⇒ 降级路径不断）
    for sym in ("def spr_fit_alpha_bbox", "import re as _re_mod", "def _spr_series"):
        if sym not in new:
            print("❌ 替换后缺符号：%s" % sym)
            return 2
    print("三表条数：_SPR_FIG %d ｜ _SPR_BBOX %d ｜ _SPR_SERIES_DISP_H %d ｜ 其中 nohu %d"
          % (n_fig, n_bb, n_sh, n_nohu))

    # 🔴 2026-10-25 修：三表是**集合**（顺序无关），⛔ 不能逐字比整段。
    #    不同写入者（生成器 vs 手工/并行会话）产生的条目顺序可能不同，
    #    内容一致却被判「不一致」⇒ 门禁假红。
    #    做法：把三表条目按键排序后规范化再比；其余内容仍逐字严格比。
    def _norm(t):
        out = []
        for ln in t.split("\n"):
            m = re.match(r'^(\s*_(?:SPR_FIG|SPR_BBOX|SPR_SERIES_DISP_H)\["([^"]+)"\]\s*=.*)$', ln)
            if m:
                out.append((m.group(2), m.group(1)))
            else:
                out.append((None, ln))
        # 三表条目按键排序；其余行保持原序
        tbl = sorted([x for x in out if x[0] is not None], key=lambda x: x[0])
        rest = [x[1] for x in out if x[0] is None]
        return rest + ["__TBL__"] + [x[1] for x in tbl]

    if _norm(new) == _norm(text):
        print("✅ 已是目标内容（幂等）")
        return 0
    if check:
        print("❌ --check：与片段不一致（需重跑本脚本）")
        return 1

    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import wb_io
    wb_io.write_checked(TARGET, new, eol=nl, backup_tag="sprbbox_apply")
    print("✅ 已写入 %s（行尾 %s）" % (TARGET, repr(nl)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
