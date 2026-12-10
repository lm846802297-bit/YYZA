#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ctrl_check_flush_margin.py —— `check_flush_margin.py` 的阳性对照（夹具自证）。

判据（本项目铁律）：**检查器必须先证明自己能抓到已知坏样本**，否则「跑绿了」只说明它没在看。
本对照建临时工程，逐条断言：

    ① bbox 分支（引擎裁到包围盒 ⇒ 边距 0）：无 zoom、超屏 22px  ⇒ **必须 rc=1**
    ② 同上但 `zoom` 恰好收进 555                              ⇒ rc=0
    ③ 同上且写了 `# flush-ok <理由>`                          ⇒ rc=0（豁免生效）
    ④ 非 bbox 分支（画布含 250px 透明边距）：超屏 126px ≤ 边距  ⇒ rc=0（不误报）
    ⑤ 同 ④ 换成超屏 276px > 边距                              ⇒ **必须 rc=1**
    ⑥ 非 bbox 但源图 PNG 不存在 ⇒ 盲区                          ⇒ rc=2（⛔ 不假装通过）
    ⑦ 全仓没有绝对 `xpos` 档（只有 xalign）                     ⇒ rc=0 且 seen=0

跑法：`python tools/ctrl_check_flush_margin.py`
"""
import io
from safe_rmtree import rmtree_safe  # noqa: E402  判据 35xs
import os
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
CTRL = os.path.join(HERE, "check_flush_margin.py")
PY = sys.executable

ENV = dict(os.environ)
ENV["PYTHONIOENCODING"] = "utf-8"

TABLES_SIZE = '''# 夹具：立绘画布尺寸
_SPR_SIZE = {}
_SPR_SIZE["spr_demo_01"] = (945, 1400)
_SPR_SIZE["spr_wide_01"] = (600, 1400)
'''

TABLES_BBOX = '''# 夹具：人物包围盒 + 系列基准高
# ⚠️ 系列键＝`base_编号`（如 spr_demo_01），不是 base —— base.series_of() 保留编号，
#    写错成 base 会让「是否有 bbox 分支」判成 False ⇒ 检查器落到 alpha 分支 ⇒ 误报盲区。
_SPR_FIG = {}
_SPR_FIG["spr_demo_01"] = (777, 1400)
_SPR_SERIES_DISP_H = {}
_SPR_SERIES_DISP_H["spr_demo_01"] = 1040
_SPR_BBOX = {}
_SPR_BBOX["spr_demo_01"] = (0, 0, 777, 1400)
'''

STAGE = '''# 夹具：站位
transform sprite_frame_right_flush:
    xpos 1365
    yalign 1.0

transform sprite_frame_right_fit:
    xpos 1365
    zoom 0.9615
    yalign 1.0

transform sprite_left:
    xalign 0.12
    yalign 1.0
'''

BODY_SRC = '''image spr_wide_01 = "images/spr/spr_wide_01.png"

label start:
    scene frame_cg_demo with dissolve
%s
    return
'''


def make_png(path, size, fig_box):
    """造一张「人物只在 fig_box 内、其余全透明」的立绘（用于量 alpha 边距）。"""
    try:
        from PIL import Image
    except ImportError:
        return False
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    x0, y0, x1, y1 = fig_box
    for y in range(y0, y1):
        for x in range(x0, x1):
            im.putpixel((x, y), (200, 180, 170, 255))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path)
    return True


def build(tmp, body, with_png=True):
    game = os.path.join(tmp, "game")
    os.makedirs(os.path.join(game, "images", "spr"), exist_ok=True)
    os.makedirs(os.path.join(game, "systems"), exist_ok=True)
    os.makedirs(os.path.join(game, "script"), exist_ok=True)
    io.open(os.path.join(game, "images_spr_png.rpy"), "w", encoding="utf-8", newline="\n").write(TABLES_SIZE)
    io.open(os.path.join(game, "images_spr_bbox.rpy"), "w", encoding="utf-8", newline="\n").write(TABLES_BBOX)
    io.open(os.path.join(game, "systems", "stage.rpy"), "w", encoding="utf-8", newline="\n").write(STAGE)
    if with_png:
        make_png(os.path.join(game, "images", "spr", "spr_wide_01.png"), (600, 1400), (50, 0, 350, 1400))
    io.open(os.path.join(game, "script", "fixture.rpy"), "w", encoding="utf-8", newline="\n").write(
        BODY_SRC % body)


def run(tmp):
    p = subprocess.run([PY, CTRL, "--root", tmp], capture_output=True, env=ENV)
    out = p.stdout.decode("utf-8", "replace")
    return p.returncode, out


def main():
    tests = []

    def case(name, body, want_rc, want_in=None):
        tests.append((name, body, want_rc, want_in))

    case("① bbox 无 zoom 超屏 22px 必须抓",
         '    show spr_demo_01 as spr_demo at sprite_frame_right_flush',
         1, "右超屏 22.2px")
    case("② bbox + zoom 收进 555 应放行",
         '    show spr_demo_01 as spr_demo at sprite_frame_right_fit',
         0, "✅ 通过")
    case("③ 带 flush-ok 豁免应放行",
         '    # flush-ok 有意裁 22px：该镜构图需要右缘出血\n'
         '    show spr_demo_01 as spr_demo at sprite_frame_right_flush',
         0, "✅ 通过")
    case("④ 非 bbox、超屏 126px 在 186px 边距内应放行",
         '    show spr_wide_01 as spr_wide at sprite_frame_right_flush_w',
         0, None)  # 需要 xpos 1600 的档位，见下方 extra
    case("⑤ 非 bbox、超屏 276px 超出边距必须抓",
         '    show spr_wide_01 as spr_wide at sprite_frame_right_over',
         1, "右超屏 275.7px")
    case("⑥ 非 bbox 但源图缺失 ⇒ 盲区 rc=2",
         '    show spr_wide_01 as spr_wide at sprite_frame_right_flush',
         2, "盲区")
    case("⑦ 全仓无绝对 xpos 档 ⇒ 通过且扫描 0 处",
         '    show spr_demo_01 as spr_demo at sprite_left',
         0, "0 处 show 使用绝对 xpos 档")

    # ④ 需要两个额外档位：1600（边距内）／1750（超边距）
    extra = {
        "④ 非 bbox、超屏 126px 在 186px 边距内应放行": STAGE + '''
transform sprite_frame_right_flush_w:
    xpos 1600
    yalign 1.0
''',
        "⑤ 非 bbox、超屏 276px 超出边距必须抓": STAGE + '''
transform sprite_frame_right_over:
    xpos 1750
    yalign 1.0
''',
    }

    ok = 0
    total = 0
    for name, body, want_rc, want_in in tests:
        total += 1
        tmp = tempfile.mkdtemp(prefix="ctrl_flush_")
        try:
            need_png = "源图缺失" not in name
            build(tmp, body, with_png=need_png)
            if name in extra:
                io.open(os.path.join(tmp, "game", "systems", "stage.rpy"), "w",
                        encoding="utf-8", newline="\n").write(extra[name])
            rc, out = run(tmp)
            good = (rc == want_rc) and (want_in is None or want_in in out)
            print("%s %s   rc=%d(期望 %d)%s"
                  % ("✅" if good else "❌", name, rc, want_rc,
                     "" if good else "\n    实际输出：\n" + "\n".join(
                         "      " + l for l in out.strip().split("\n")[-6:])))
            ok += 1 if good else 0
        finally:
            # 🔴 判据 35xs：rmtree(ignore_errors=True) 挡不住 sys.audit 抛的
            #   CHAT_REFERENCE_PROTECTED ⇒ 收尾崩掉整个对照。改用 rmtree_safe。
            if not rmtree_safe(tmp, tries=3):
                print("ℹ️ 沙箱清理未完成（⛔ 不影响结论，属环境锁定）：" + str(tmp))

    # 盲区断言附注：⑥ 里 PNG 缺失，但脚本仍声明了 image 路径 ⇒ 应报「量不到源图 alpha」
    print("-" * 70)
    print("%s %d/%d" % ("✅ 全绿" if ok == total else "❌ 有失配", ok, total))
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
