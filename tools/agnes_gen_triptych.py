# -*- coding: utf-8 -*-
"""
手法三态想象图 · 批量生成（路线 A：初态基底 + 图生图锁构图）
================================================================
执行依据：design/art-bible/手法三态图_外发AI生成说明_20260929.md (v2)

为什么按格生成而非单张三联图：
  · 验收要求**精确** 1600×480、三格 500×480、间隔 50px（500*3+50*2=1600）
  · agnes CLI 比例表无 10:3，单张三联图只能强行拉伸/裁切 → 构图变形
  · 每格独立 1:1 出图，再由项目侧精确拼版，尺寸零误差

一致性怎么保证（本品类最大风险，见外发包 §四）：
  · 第 1 格（初态）纯文生图作为**基底**
  · 第 2/3 格用 `--image` 把第 1 格当锚点做**图生图**，只改"状态元素"
  · prompt 显式声明"保持构图/透视/光源/机位不变" → 视角与光影由同一次基底锁死

⚠️ 相对 v1 外发包的两处修正（2026-10-01 首轮出图实测）：
  B-1 原 prompt 让【中段】【终态】"frame empty"（人消失）→ 状态不可读；
     改为中段人仍在、终态用**覆布双形体**表达"分离"（无伤口细节，合规）。
  B-2 原图初态钥匙浮在灰**面**上 → 与"藏于灰下"不符；
     改为初/终态**完全不见钥匙**（灰面均匀），中段才半露。

用法：
  python tools/agnes_gen_triptych.py --only b3          # 单张
  python tools/agnes_gen_triptych.py                    # 全量（B-1/B-2 重跑 + B-3/B-4 新建）
  python tools/agnes_gen_triptych.py --force            # 忽略已有产物
输出：
  generated-images/triptych_20261001/<name>_{s0,s1,s2}.png   单格原图 1024×1024
  generated-images/triptych_20261001/<name>.png              拼版成品 1600×480 PNG-24
"""


import argparse
import os
import subprocess
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import time
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

PY = r"C:\Users\84680\.workbuddy\binaries\python\versions\3.13.12\python.exe"
AGNES_IMAGE = r"C:\Users\84680\.workbuddy\skills\agnes-ai-multimodal\scripts\agnes_image.py"
KEY_FILE = r"C:\Users\84680\.workbuddy\agnes_api_key.txt"
ROOT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
OUT_DIR = os.path.join(ROOT, "generated-images", "triptych_20261001")

# ---------- 通用风格锚（四张图共用 → 跨图同族） ----------
STYLE = (
    "1990年代日本轻小说插画，厚涂油画质感，笔触可见，暗调哥特氛围；"
    "单格近方构图（1:1），主体居中偏下、四周留呼吸空间；"
    "光源方向固定为画面左上方油灯暖光，环境其余部分沉入冷绿灰暗影；"
    "painterly realism, ink-wash edge darkening；"
    # ⚠️ 第二轮教训：只在负面词里禁血无效，模型照样画血 → 正向硬约束
    "画面绝对干净：没有任何红色、没有血、没有血迹、没有血泊、没有液体、"
    "没有红色污渍或红斑、没有任何伤口或切面；所有物体表面干燥。"
    "画面内不得出现任何可读文字、符号、数字、水印、角标。"
)
NEG = (" 负面：blood, gore, blood pool, red liquid, red stains, wound, injury, "
       "血腥，血，血迹，血泊，红色液体，红色污渍，伤口，切面，"
       "可读文字，字幕，水印，角标，logo，签名，印章，边框，"
       "明亮日光，高饱和，Q版，chibi，坏手，肢体错误，3D渲染，照片写实，"
       "赛璐璐平涂，美式漫画")

# ---------- 场景锚（同张三格必须同房间、同机位） ----------
SC_GUILLOTINE = (
    "场景：19世纪末日式宅邸地下室（地狱之门石室），灰白石壁与木桶杂物，"
    "地面石板潮湿反光，角落一盏链条油灯。低角度四分之三视角，断头台位于画面中央，"
    "木构黑褐色、铸铁刀片斜刃、绳索滑轮机构清晰。"
)
SC_CUPBOARD = (
    "场景：日式宅邸卧室墙角一只小型木制壁柜（柜门敞开），柜内木质搁板上铺着一层明显可见的"
    "灰白色粉末覆盖层（像撒了一层薄薄的雪，均匀铺满整个搁板表面，质感清楚）。"
    "**画面右上角必须有一扇木框纸窗，一束斜光穿过窗格投在粉末表面形成清晰的窗格光斑**；"
    "左上角一盏油灯暖光。视角为柜内俯视，壁柜居中。"
    "**三格构图必须完全相同：同样的机位、同样的灯、同样的窗、同样的窗格光斑位置、同样的粉末形状。**"
)
# B-3 专用：第二轮教训——它原先误用断头台场景，把血意象带了进来
SC_STORAGE = (
    "场景：宅邸一楼储藏室一角，深色木制双门储物柜（柜门敞开），柜内两层搁板；"
    "室内无窗，仅左侧一盏油灯暖光，地面是干燥的石板与木地板，色调暗绿灰。"
    "正面平视，储物柜居中，构图在三格之间完全不变。"
)

# ---------- 任务表 ----------
# 每张：name / scene / s0(初态) / s1(中段) / s2(终态)
TASKS = {
    "b1": dict(
        file="B1_diag_guillotine_living_beheading",
        scene=SC_GUILLOTINE,
        s0="【初态·事件前】画面中必须出现一名完整人物：一名身着深色长衫的活人端正站在断头台"
           "的颈圈固定带内，面部表情平静、身体直立有生气，刀片升至顶部待发，绳索紧绷，木架完整。"
           "人物是画面主体，占据画面中央约三分之二高度。",
        s1="【中段·手法执行中】同一机位同一断头台：**人物必须仍在画面中**，"
           "刀片固定在断头台两根立柱之间的导槽内正向下滑（半空，带运动残影），"
           "人物站在导槽前的固定带内、姿态与初态基本一致；绳索被拉紧。"
           "**人物双手自然下垂，手中不持任何东西**；地面与木架保持与参考图同样的干燥干净，"
           "不要添加任何液体或污渍。",
        s2="【终态·事件后】同一机位同一断头台：刀片已回到顶部、机构复位；"
           "台面上横卧一具覆着白布的形体，旁边另有一件同样覆着白布的小形体置于台侧石地，"
           "两件形体清楚分离但均被白布完全覆盖——完全看不到任何伤口、切面、血迹，克制处理。",
    ),
    "b2": dict(
        file="B2_diag_spare_key_usage",
        scene=SC_CUPBOARD,
        # ⚠️ 初/终态**完全不提"钥匙"**——一旦提示"钥匙埋在下面"，模型就会把它画出来。
        #    钥匙的存在由中段格交代，初/终态只需"粉末完整、无物体露出"。
        s0="【初态·事件前】**画面焦点是搁板上那层灰白色粉末**：柜内木质搁板上铺着一层厚实的"
           "灰白色粉末，像一层薄雪，**厚到完全遮住木质底板、看不到木纹**，"
           "覆盖整个搁板表面、厚度均匀，表面平整完好、毫无扰动；"
           "**粉末表面没有任何物体、没有任何金属物、没有任何东西露出**。"
           "右上角纸窗的窗格光斑落在粉末上，左上角有油灯。"
           "⚠️ 不要画成空柜子——搁板必须被粉末完全覆盖。"
           "**画面中不得出现任何人物、脸、头发、肩膀或身体**——初态格里只有柜子、粉末、灯和窗，没有任何人。",
        s1="【中段·手法执行中】同一柜内同一机位、同灯同窗同光斑：灰白色粉末层被局部拨开，"
           "露出下方木质，一把黄铜钥匙半露在凹陷处；"
           "一只成人的手与手腕从画面右侧伸入（只有手与手腕，绝无脸、绝无身体其余部分），"
           "正在取用钥匙；凹陷处**只画一个细箭头**指示取用方向，不得有第二个箭头。"
           "除被拨开处外，其余粉末保持完整。",
        s2="【终态·事件后】同一柜内同一机位、同灯同窗同光斑：灰白色粉末层重新被撒平恢复均匀，"
           "覆盖整个搁板表面、厚度均匀；**粉末表面没有任何物体、没有任何金属物露出**。"
           "**画面必须与初态参考图看起来几乎一模一样**——同样的灯、同样的窗格光斑位置、"
           "同样的粉末形状与边缘，肉眼无法与初态区分。"
           "**画面中不得出现任何人物、脸、头发或肩膀**——终态格里只有柜子、粉末、灯和窗，没有任何人。",
    ),
    "b3": dict(
        file="B3_diag_wig_head_swap",
        scene=SC_STORAGE,
        s0="【初态·事件前】储物柜内上层搁板：左侧放着一件被深布完全包裹的圆形小包裹，"
           "右侧放着一件被深布完全包裹的长条形包裹，两者清楚地分开摆放，中间留有明显空隙。"
           "包裹完全遮盖内部，看不到任何人体特征、看不到任何脸。",
        s1="【中段·手法执行中】同一储物柜同一机位：上层搁板的两件深布包裹正在互相交换位置，"
           "处于交错过程中（左侧长包裹正被移向右、右侧圆包裹正被移向左）。"
           "**整个画面只画一个箭头**（单个箭头，指示交换方向即可），不得出现第二个箭头；"
           "包裹始终完全遮盖内部，看不到任何人体特征、看不到脸。",
        s2="【终态·事件后】同一储物柜同一机位：上层搁板只剩一件被深布完全覆盖的卧姿长包裹，"
           "姿态端正自然，看不出此前分开或移动过；搁板整洁，地面干燥干净，与初态氛围一致。",
    ),
    "b4": dict(
        file="B4_diag_ash_restore",
        scene=SC_CUPBOARD,
        s0="【初态·事件前】柜内搁板上均匀铺满一层明显可见的灰白色粉末（像撒了一层薄雪），"
           "覆盖整个搁板表面、厚度均匀，粉末颗粒质感清楚，表面平整完好、毫无扰动。",
        s1="【中段·手法执行中】同一搁板同一机位：灰白色粉末层被手指从中间向两侧推开，"
           "形成一道露出木质的月牙状凹槽（凹槽就是被推开的粉末边界，露出下面的木底）；"
           "凹槽旁**只画一个箭头**指示推开方向，不得出现第二个箭头。其余表面粉末层保持完整。",
        s2="【终态·事件后】同一搁板同一机位：灰白色粉末层重新被撒平恢复均匀，"
           "与初态完全一样——整个搁板重新被均匀粉末覆盖，看不到任何拨痕、看不到木底，"
           "肉眼无法与初态区分。",
    ),
}


def load_key():
    with open(KEY_FILE, encoding="utf-8") as f:
        return f.read().strip()


def gen(key, prompt, ratio, out, anchor=None, attempt=4, force=False):
    """单次生成，带 429 退避重试。返回是否成功。"""
    if os.path.exists(out) and not force:
        print(f"  [skip] {os.path.basename(out)}", flush=True)
        return True
    cmd = [PY, AGNES_IMAGE, "--prompt", prompt, "--size", "1K",
           "--ratio", ratio, "--out", out, "--key", key]
    if anchor:
        cmd += ["--image", anchor]
    for i in range(attempt):
        print(f"  [gen] {os.path.basename(out)} attempt {i+1}/{attempt}", flush=True)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=360,
                           encoding="utf-8", errors="replace")
        if r.returncode == 0 and os.path.exists(out):
            print(f"  [ok] {os.path.basename(out)}", flush=True)
            return True
        err = ((r.stderr or "") + (r.stdout or ""))[-400:]
        print(f"  [retry] {err}", flush=True)
        if "429" in err or "rate" in err.lower():
            time.sleep(30)
        else:
            time.sleep(4)
    print(f"  [FAIL] {os.path.basename(out)}", flush=True)
    return False


def compose(paths, out_png):
    """三格 1:1 → 精确拼版 1600×480（500×480 + 50 间隔）。"""
    from PIL import Image
    canvas = Image.new("RGB", (1600, 480), (0, 0, 0))
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGB")
        # 1024×1024 → 500×500 → 中心裁到 500×480（顶底各裁 10px）
        im = im.resize((500, 500), Image.LANCZOS)
        im = im.crop((0, 10, 500, 490))
        canvas.paste(im, (i * 550, 0))
    canvas.save(out_png, "PNG", optimize=True)
    print(f"  [compose] {out_png} {canvas.size} {os.path.getsize(out_png)//1024}KB", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="只跑指定卡（b1/b2/b3/b4）")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-compose", action="store_true")
    a = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    key = load_key()
    ok = fail = 0

    for tag, t in TASKS.items():
        if a.only and tag != a.only.lower():
            continue
        final = os.path.join(OUT_DIR, t["file"] + ".png")
        if os.path.exists(final) and not a.force:
            print(f"[skip-exists] {t['file']}", flush=True)
            ok += 1
            continue

        print(f"\n=== {tag.upper()} · {t['file']} ===", flush=True)
        p0 = os.path.join(OUT_DIR, f"{t['file']}_s0.png")
        p1 = os.path.join(OUT_DIR, f"{t['file']}_s1.png")
        p2 = os.path.join(OUT_DIR, f"{t['file']}_s2.png")

        # s0 纯文生图作基底
        if not gen(key, t["scene"] + STYLE + t["s0"] + NEG, "1:1", p0, force=a.force):
            fail += 1
            continue
        # s1/s2 图生图：以 s0 为锚锁构图/机位/光影
        keep = ("参考第一张（初态基底图）：**机位、构图、透视、光源方向、房间结构、"
                "主要物件位置必须与参考图完全一致**，只改变下述状态元素。")
        if not gen(key, t["scene"] + STYLE + keep + t["s1"] + NEG, "1:1", p1, anchor=p0, force=a.force):
            fail += 1
            continue
        if not gen(key, t["scene"] + STYLE + keep + t["s2"] + NEG, "1:1", p2, anchor=p0, force=a.force):
            fail += 1
            continue

        if not a.no_compose:
            compose([p0, p1, p2], final)
        ok += 1

    print(f"\n===== 完成：成功 {ok} / 失败 {fail} =====", flush=True)
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
