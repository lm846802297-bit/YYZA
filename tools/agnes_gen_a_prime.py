# -*- coding: utf-8 -*-
"""路线 A′ · 以 `*_tri_ink.svg` 底稿为图生图基底生成三态图
================================================================
背景：外发包 §1.4 推荐 A′，但当时**本机缺 SVG 栅格化工具**，只能退而走路线 A。
2026-10-01 复核后找到可用路径：**Edge headless 截图**（`tools/rasterize_svg.py`），
故本脚本补跑 A′，目标是让 AI 图与底稿**构图对位一致**（原清单未达标项）。

流程：
  1. 读 `base_<key>_tri_ink.png`（1600×480，Edge 渲染自 SVG）
  2. 裁三格 500×480（x = 0/550/1100）
  3. 每格独立 img2img（`--image <格>` + `--ratio 1:1`），锚定构图、只改材质
  4. `compose()` 拼回 1600×480 → deblood 去血 → 落 `triptych_a2prime_20261001/`

关键 prompt 约束：
  · **完全保持构图**（物件位置/视角/明暗），只把平涂矢量提升为厚涂油画
  · ⛔ **移除底稿中的所有文字**——外发包硬规「画面内零文字」，注释由项目侧添加
  · 保持无血（仍会兜底走 deblood）

用法：
    python tools/agnes_gen_a_prime.py                # 四张
    python tools/agnes_gen_a_prime.py --only b1      # 单张
    python tools/agnes_gen_a_prime.py --force        # 忽略已有产物
"""


import argparse
import importlib.util
import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path

ROOT = Path(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）")
sys.path.insert(0, str(ROOT / "tools"))

# 复用既有生成器的 gen/compose/load_key（其 __main__ 已加守卫，导入不会触发执行）
_spec = importlib.util.spec_from_file_location(
    "agt", str(ROOT / "tools" / "agnes_gen_triptych.py"))
AGT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(AGT)

SRC = ROOT / "generated-images" / "triptych_20261001"
OUT = ROOT / "generated-images" / "triptych_a2prime_20261001"

BASE = {
    "b1": "base_b1_guillotine_tri_ink.png",
    "b2": "base_b2_spare_key_tri_ink.png",
    "b3": "base_b3_wig_head_swap_tri_ink.png",
    "b4": "base_b4_ash_restore_tri_ink.png",
}
FILE = {k: v["file"] for k, v in AGT.TASKS.items()}

KEEP = (
    "把这张**单格图解**重绘为 1990年代日本轻小说**厚涂油画**插画风格。"
    "**硬性要求一：完全保持画面构图不变**——同样的框内位置、同样的主体对象与尺寸、"
    "同样的视角与比例、同样的明暗关系；"
    "**只把平涂矢量材质提升为厚涂油画质感**（可见笔触、材质细节、边缘柔化、光影过渡）。"
    "⚠️ **硬性要求二：画面内绝对不能出现血。** 底稿里的**红色斜线与红色小箭头是图形标记"
    "（动作方向指示、状态标记），必须画成清晰的细线条标记，绝不可理解为血迹、血污、血泊、血滴。"
    "整幅画面完全无血、无血迹、无血泊、无伤口，所有表面干燥。"
    "⚠️ **硬性要求三（按图见 PEOPLE）：画面里是否有『人』必须严格遵守下述规则**"
    "——这条不能一刀切，B-1 有活人、B-2/B-3/B-4 **没有人**，写反会直接画错。"
    "⚠️ **硬性要求四：画面内不得出现任何文字、标题、说明、数字**——底稿上原有的文字全部移除。"
)

# ⚠️ 人物规则**按卡区分**：2026-10-01 实测教训——把「人物为写实成年男性」写进全局 KEEP，
#    导致 B-3（本该只有覆布包裹、无人）被要求画男人，A′ 输出里塞进三个人。
PEOPLE = {
    "b1": "画面中**必须有活着的成年男性**：写实身体比例、真人五官、深色衣物；"
          "**绝不是**玩偶、套娃、卡通、Q版、大头娃娃、白模人。",
    "b2": "初态与终态格**画面中不得出现任何人物**（只有柜子与粉末）；"
          "中段格**只有一只成人的手与手腕**从右侧伸入，绝无脸、绝无身体其余部分。",
    "b3": "画面中**绝对不得出现任何人物、玩偶、小人、儿童、白模**——"
          "本图只有**两个被布完全包裹的无生命包裹**在交换位置，"
          "包裹是布包、不是人；不得画出脸、头发、四肢、纽扣或衣服。",
    "b4": "初态与终态格**画面中不得出现任何人物**（只有柜面与粉末）；"
          "中段格最多**只有一根手指**从画面边缘伸入，绝无脸、绝无身体。",
}

INK_STYLE = (
    " dark-ground ink painting on near-black charcoal paper, dark paper surface with "
    "fibre grain and faint creases, form described by bone-white and pale ochre brush strokes, "
    "ink bleeding softly with feathered irregular edges, strokes with varying width, "
    "visible start-and-finish taper and dry-brush flying-white, layered diluted pale ink, "
    "no white or beige paper background, no vector outlines, no flat cel fill, no 3D render, "
    "oil-lamp light from upper left, 1980s-1990s Japanese mystery setting, no modern objects."
)

NEG = (" 负面：可读文字，字幕，标题，数字，水印，角标，logo，签名，印章，"
       "blood, gore, blood pool, blood splash, blood drips, red liquid, 血，血迹，血泊，血滴，伤口，"
       "toy, doll, figurine, chibi, Q版, 玩偶, 套娃, 卡通, 大头, 夸张比例, 人偶, 白模, "
       "person, people, human figure, child, boy, standing man, "
       "构图改变，主体位移，视角改变，比例失调，3D渲染，照片写实，赛璐璐平涂")

# ---------------------------------------------------------------------------
# 墨水画材质版（`--style ink`）
# 目标 = 外发包 §五「墨水画风专项」四条验收：
#   ① 深墨地底色与 theater_tri_overlay 纯黑遮罩同族
#   ② 笔触手绘不匀（粗细变化、边缘不锐利），非矢量几何直线
#   ③ 有墨韵晕染（淡墨叠层）与纸纹颗粒
#   ④ 与既有 *_tri_ink.svg 底稿构图对位一致
# 与 paint 分支的区别：目标不是厚涂油画，而是**水墨**；深色底必须原样保留。
# ---------------------------------------------------------------------------
INK_KEEP = (
    "把这张**矢量示意图**重绘成一幅**水墨画**——两者材质完全不同，"
    "必须发生明显的材质转变，**绝不能保留矢量感**。"
    "**⚠️ 底色是唯一不能搞错的：底必须是深墨暗色（近黑、炭黑），绝不是浅米色宣纸。**"
    "这是「暗底水墨」：深色纸面上用**骨白/米色的浅墨笔触**画出形体，就像夜里的墨拓；"
    "深色底要原样保持，绝不可改成浅色纸底。"
    "**硬性要求一（材质）**：深色纸面带纤维颗粒与轻微皱褶；浅墨笔触落上去边缘自然洇散开（毛边）；"
    "笔画有起笔收笔的粗细变化与飞白断墨；淡墨处可见墨色分层叠压的深浅。"
    "整体是「墨在暗纸上」——不是矢量填色、不是扁平色块、不是3D渲染。"
    "**硬性要求二（构图）**：完全保持底稿构图不变——同样的框内位置、同样的主体对象与尺寸、"
    "同样的视角与比例、同样的明暗结构。"
    "**硬性要求三（清除文字）**：⛔ 底稿里印着中文标题与说明文字——必须全部抹掉，"
    "最终画面一个字都不能有（无标题、无说明、无数字、无中文日文英文、墙上无字画对联）。"
    "**硬性要求四（无血）**：底稿里的红色斜线与红色小箭头是图形标记，保持为清晰细线标记，"
    "绝不可画成血迹、血污、血泊；整幅画面完全无血、无血泊、无伤口，所有表面干燥。"
    "**硬性要求五（三格）**：保留三格横排结构——中段格单个箭头，初态/终态格无箭头。"
    " {people}"
)


def crop_panels(base_path):
    from PIL import Image
    im = Image.open(base_path).convert("RGB")
    return [im.crop((i * 550, 0, i * 550 + 500, 480)) for i in range(3)]


def run_card(key, force=False, style="paint", out_root=None):
    import os
    t = AGT.TASKS[key]
    root = Path(out_root) if out_root else OUT
    root.mkdir(parents=True, exist_ok=True)
    final = root / (t["file"] + ".png")
    if final.exists() and not force:
        print("[skip-exists] {}".format(final.name), flush=True)
        return True

    base = SRC / BASE[key]
    if not base.exists():
        print("[FAIL] 缺底稿 {}".format(base.name), flush=True)
        return False

    panels = crop_panels(str(base))
    paths = []
    # 风格分支：paint=厚涂油画（原 A′）/ ink=水墨（外发包墨水画风专项）
    keep = INK_KEEP.format(people=PEOPLE[key]) if style == "ink" else KEEP
    style_txt = INK_STYLE if style == "ink" else AGT.STYLE
    for i, p in enumerate(panels):
        pp = str(root / "{}_p{}.png".format(t["file"], i))
        p.save(pp, "PNG")
        out = str(root / "{}_s{}.png".format(t["file"], i))
        prompt = keep + " " + PEOPLE[key] + " " + t["scene"] + style_txt + NEG
        if not AGT.gen(AGT.load_key(), prompt, "1:1", out,
                       anchor=pp, force=force):
            return False
        paths.append(out)

    AGT.compose(paths, str(final))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--style", choices=["paint", "ink"], default="paint",
                    help="paint=厚涂油画(A′原版) / ink=水墨(外发包墨水画风专项)")
    ap.add_argument("--out", default=None, help="输出目录（默认按 style 取）")
    a = ap.parse_args()
    root = a.out or str(OUT if a.style == "paint"
                        else OUT.parent / "triptych_ink_20261001")
    Path(root).mkdir(parents=True, exist_ok=True)
    ok = fail = 0
    for k in BASE:
        if a.only and k != a.only.lower():
            continue
        print("=== {} {} ===".format(a.style.upper(), k.upper()), flush=True)
        if run_card(k, force=a.force, style=a.style, out_root=root):
            ok += 1
        else:
            fail += 1
    print("===== 完成：成功 {} / 失败 {} =====".format(ok, fail), flush=True)
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
