# -*- coding: utf-8 -*-
"""ctrl_sprite_frame_overlap.py —— check_sprite_frame_overlap.py 的阳性对照（第二代）

判据 35fw：检查器必须证明自己**能红**（恒绿的器＝假保险）。
判据 35qt：射程从「token 名」扩到「实测 x 区间」后，**必须重跑对照**——
           ⛔ 老夹具只能证明「token 还认得」，证明不了「几何算得对」。

做法：在系统临时目录造一棵假工程（含真的三张立绘宽表 + 真的 stage.rpy 站位），
设置「窄立绘 297px / 宽立绘 936px」两种画布，然后以 `--root <tmp>` 调真器，断言：

  ① frame 段内 `at sprite_left`  ＋ 宽立绘 ⇒ 必须抓（x=[118,1054] 压槽 499px）
  ② frame 段内 `at sprite_right` ＋ 宽立绘 ⇒ 必须抓（x=[ 866,1802] 压槽 437px）
  ③ frame 段内 `at sprite_right` ＋ 窄立绘 ⇒ **必须不报**（x=[1428,1725]，几何上真不压）
  ④ frame 段内 `at sprite_frame_right` ＋ 窄 ⇒ 必须不报（x=[1587,1884]）
  ⑤ frame 段内 `at sprite_frame_right` ＋ 宽 ⇒ **必须抓**（x=[962,1898] 压槽 403px）
     —— 这条正是「frame 站位也不安全」的证据（d3 木更津画布 760 > 边条 555 的复现）
  ⑥ frame 段内 `at sprite_center` ＋ 窄 ⇒ 必须抓（x=[812,1109]，第一代会漏）
  ⑦ 同一句带 `# frame-ok 理由` ⇒ 必须豁免
  ⑧ `scene bg_hall` 段内 `at sprite_right` ⇒ 必须不报（非 frame 段）
  ⑨ 零 frame 段的干净树 ⇒ 必须 rc=2（没扫到＝不算通过）
  ⑩ 有 frame 段且零违规 ⇒ 必须 rc=0
  ⑬ slot_w=700 收窄内容区 ⇒ 临界 25px 压线不再报；⑭ 同树去掉 slot_w ⇒ 该行必须报
     —— 这两条保证「检查器跟随 slot_w」不是靠豁免糊过去的。
  ⑪ 站位名本器不认识（`at mystery_station`）⇒ 不算候选，但**必须**在「盲区」里点名

⚠️ 安全（判据 35fq：阳性对照是危险品）：只写 `tempfile.mkdtemp()` 下的临时文件，
   结束即由 `cleanup_safe()` 清沙箱；⛔ 不碰任何生产文件，被 import 时零副作用。
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

TOOLS = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(TOOLS, "check_sprite_frame_overlap.py")

# 窄立绘 spr_demo_01：画布 1000x1400 → 未裁时 742px；按人物 bbox 400x1400 与系列高 1040
#   ⇒ 显示宽 = 400 * 1040 / 1400 = 297px
# 宽立绘 spr_demo_wide：bbox 900x1000 ⇒ 900 * 1040 / 1000 = 936px
TABLES_SIZE = """\
init python:
    _SPR_SIZE = {}
    _SPR_SIZE["spr_demo_01"] = (1000, 1400)
    _SPR_SIZE["spr_demo_wide"] = (1000, 1000)
    _SPR_SIZE["spr_demo_slot"] = (550, 1040)
"""

TABLES_BBOX = """\
init python:
    _SPR_FIG = {}
    _SPR_FIG["spr_demo_01"] = (400, 1400)
    _SPR_FIG["spr_demo_wide"] = (900, 1000)
    _SPR_FIG["spr_demo_slot"] = (550, 1040)
    _SPR_SERIES_DISP_H = {}
    _SPR_SERIES_DISP_H["spr_demo_01"] = 1040
    _SPR_SERIES_DISP_H["spr_demo_wide"] = 1040
    _SPR_SERIES_DISP_H["spr_demo_slot"] = 1040
"""

STAGE = """\
transform sprite_left:
    xalign 0.12
    yalign 1.0

transform sprite_center:
    xalign 0.5
    yalign 1.0

transform sprite_right:
    xalign 0.88
    yalign 1.0

transform sprite_frame_left:
    xalign 0.0224
    yalign 1.0

transform sprite_frame_right:
    xalign 0.978
    yalign 1.0
"""

FIXTURE = """\
label fixture:
    scene frame_cg_demo_one with dissolve
    show expression spr_fit_alpha("spr_demo_wide") as spr_a at sprite_left
    show expression spr_fit_alpha("spr_demo_wide") as spr_b at sprite_right
    show expression spr_fit_alpha("spr_demo_01") as spr_c at sprite_right
    show expression spr_fit_alpha("spr_demo_01") as spr_d at sprite_frame_right
    show expression spr_fit_alpha("spr_demo_wide") as spr_e at sprite_frame_right
    show expression spr_fit_alpha("spr_demo_01") as spr_f at sprite_center
    show expression spr_fit_alpha("spr_demo_wide") as spr_g at sprite_right  # frame-ok 人工确认：故意压框
    scene bg_hall with dissolve
    show expression spr_fit_alpha("spr_demo_wide") as spr_h at sprite_right
"""   # 行号：3=① 4=② 5=③ 6=④ 7=⑤ 8=⑥ 9=⑦ 10=bg 11=⑧

CLEAN_NO_FRAME = """\
label clean:
    scene bg_hall with dissolve
    show expression spr_fit_alpha("spr_demo_wide") as spr_a at sprite_left
"""

CLEAN_WITH_FRAME = """\
label clean2:
    scene frame_cg_demo_one with dissolve
    show expression spr_fit_alpha("spr_demo_01") as spr_a at sprite_frame_left
    show expression spr_fit_alpha("spr_demo_01") as spr_b at sprite_frame_right
"""

SLOT_BODY = """
label slot:
    scene frame_cg_demo_one with dissolve
    show expression spr_fit_alpha("spr_demo_slot") as spr_a at sprite_frame_right
"""

# w=550 ⇒ x0 = 0.978*(1920-550) = 1339.9
#   整槽 810（右界 1365）⇒ 压 25.1px 必须报
#   收窄 700（右界 1310）⇒ 压 0px 必须不报
SLOT_DECL = """
init python:
    declare_cg_frame("cg_demo_one", "frame_cg_demo_one", variant="crimson", slot_w=700)
"""

BLIND = """\
label blind:
    scene frame_cg_demo_one with dissolve
    show expression spr_fit_alpha("spr_demo_wide") as spr_a at mystery_station
"""


def run_checker(root, verbose=False):
    # 🔴 判据 35hk 第二形态：spawn 子进程必须给它 UTF-8 环境，否则子进程 stdout 落 GBK，
    #    被测器里的 ✅/⚠️/❌ 会把子进程打成 UnicodeEncodeError，阳性对照于是假红。
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    cmd = [sys.executable, CHECKER, "--root", root]
    if verbose:
        cmd.append("--verbose")
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    out = p.stdout.decode("utf-8", "replace")
    return p.returncode, out


def build(tmp, name, body, extra=None):
    root = os.path.join(tmp, name)
    game = os.path.join(root, "YYZA", "game")
    os.makedirs(os.path.join(game, "script"), exist_ok=True)
    os.makedirs(os.path.join(game, "systems"), exist_ok=True)
    for rel, txt in (("images_spr_png.rpy", TABLES_SIZE),
                     ("images_spr_bbox.rpy", TABLES_BBOX),
                     ("systems/stage.rpy", STAGE),
                     ("script/fixture.rpy", body)):
        p = os.path.join(game, rel.replace("/", os.sep))
        with io.open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
    for rel, txt in (extra or {}).items():
        p = os.path.join(game, rel.replace("/", os.sep))
        with io.open(p, "w", encoding="utf-8") as f2:
            f2.write(txt)
    return root


def main():
    tmp = tempfile.mkdtemp(prefix="ctrl_frame_overlap_")
    ok = True
    try:
        r1 = build(tmp, "case_dirty", FIXTURE)
        rc, out = run_checker(r1)

        def hit(ln):
            return ("fixture.rpy:%d" % ln) in out

        checks = [
            ("① frame 段内 at sprite_left ＋宽立绘 被抓", rc == 1 and hit(3)),
            ("② frame 段内 at sprite_right ＋宽立绘 被抓", hit(4)),
            ("③ 窄立绘 at sprite_right 不误报（几何上真不压）", not hit(5)),
            ("④ 窄立绘 at sprite_frame_right 不误报", not hit(6)),
            ("⑤ 宽立绘 at sprite_frame_right 被抓（frame 位也不安全）", hit(7)),
            ("⑥ at sprite_center 被抓（第一代会漏的那类）", hit(8)),
            ("⑦ # frame-ok 豁免生效", not hit(9)),
            ("⑧ 非 frame 段（bg_hall）不误报", not hit(11)),
            ("⑨ 命中行数恰为 4（无多报）", out.count("fixture.rpy:") == 4),
        ]

        r2 = build(tmp, "case_no_frame", CLEAN_NO_FRAME)
        rc2, _ = run_checker(r2)
        checks.append(("⑩ 零 frame 段 ⇒ rc=2（没扫到不算通过）", rc2 == 2))

        r3 = build(tmp, "case_clean", CLEAN_WITH_FRAME)
        rc3, _ = run_checker(r3)
        checks.append(("⑪ 有 frame 段且零违规 ⇒ rc=0", rc3 == 0))

        r4 = build(tmp, "case_blind", BLIND)
        rc4, out4 = run_checker(r4)
        checks.append(("⑫ 未知站位不算候选、但在盲区里点名",
                       rc4 == 0 and "mystery_station" in out4 and "盲区" in out4))

        r5 = build(tmp, "case_slot_narrow", SLOT_BODY,
                   extra={"script/decl.rpy": SLOT_DECL})
        rc5, out5 = run_checker(r5)
        checks.append(("⑬ slot_w=700 收窄内容区 ⇒ 临界 25px 压线不再报",
                       rc5 == 0 and "fixture.rpy:4" not in out5))

        r6 = build(tmp, "case_slot_full", SLOT_BODY)
        rc6, out6 = run_checker(r6)
        checks.append(("⑭ 同树去掉 slot_w ⇒ 同一行必须报（证明⑬的绿来自 slot_w）",
                       rc6 == 1 and "fixture.rpy:4" in out6))

        for name, good in checks:
            print("  %s %s" % ("✅" if good else "❌", name))
            ok = ok and good

        if not ok:
            print("\n--- 脏夹具下真器实际输出 ---")
            print(out)
    finally:
        cleanup_safe(tmp)

    print("\n阳性对照结论：%s" % ("✅ 检查器能红也能绿（14/14）" if ok else "❌ 检查器失效（恒绿或误报）"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
