# -*- coding: utf-8 -*-
"""批 AZ：d2_dinner 写家书段——修背景穿帮 + 03 伏案写作 CG 接入 + 演出顺序改 B

主人 2026-10-24 确认「按你建议做」＝B 方案（三处全做，含调演出顺序）。

改动（原 :902-908）：
  ① 修穿帮：`（晚餐在沉默中结束。）` 之后补 `scene bg_room with fade`
     —— 台词说「回到房间」而背景一直是 bg_hall（饭厅），已存在的矛盾。
  ② 03 接入：`（回到房间，桌上摊着纸笔…）` 之后接 `scene cg_kozuki_03_writing`＋pause
     —— 03＝伏案执笔+台灯+稿纸，与「桌上摊着纸笔」逐字吻合；构图呼应 bg_room 书桌与灯。
  ③ 顺序改 B：先 `hide screen`（玩家关信箱）→ `scene bg_room` 复位 → 再「今晚就写到这儿吧。」
     —— 原顺序里该旁白出现在 1280×720 modal 黑屏之上，读起来像读在黑块上。
  ⚠️ `hide screen` 与原「关闭」按钮 Hide 双保险（stdlib Hide 重复调用无副作用）。

铁律核验：③ 是 CG（scene 全屏）不是 POV 立绘站位 ⇒ 不破《立绘铺设执行单》铁律 2；
         ② 有可视动作语义（执笔写信）＋CG 形态，符合 11① 精神。
"""

import io
import os
import sys

P = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA\game\script\d2_encounter.rpy"

LINE_QUOTED = chr(34) + "——今晚就写到这儿吧。" + chr(34)

OLD = (
    '    "（晚餐在沉默中结束。）"\n'
    '    "（回到房间，桌上摊着纸笔。也许可以给外面的人写封信，问问情况……）"\n'
    '    # 【接入】书信通讯系统（#13）——晚上在房间里写信\n'
    '    pause 1.0\n'
    '    show screen letter_office_screen\n'
    '    "——今晚就写到这儿吧。"\n'
    '    pause 1.0\n'
)

NEW = (
    '    "（晚餐在沉默中结束。）"\n'
    '    # 🔴 2026-10-24 批 AZ 修穿帮：本段此前全程 bg_hall（饭厅），与下一句「回到房间」矛盾\n'
    '    #   ⇒ 补切到客房夜景（bg_room＝bg_guestroom_night.jpg，书桌/散纸/油灯在画面里）\n'
    '    scene bg_room with fade\n'
    '    "（回到房间，桌上摊着纸笔。也许可以给外面的人写封信，问问情况……）"\n'
    '    # [CG 挂点 · 2026-10-24 批 AZ]「桌上摊着纸笔…写封信」⇒ 03 伏案执笔横屏 CG\n'
    '    #   03＝伏案写作（1292×1400 场景化插图，底部 alpha 全 255 不可贴背景）；\n'
    '    #   主人选定载体 A ⇒ 离线预烘焙 cg_kozuki_03_writing（tools/bake_cg_kozuki_03_writing.py），\n'
    '    #   构图呼应 bg_room 的书桌与台灯。这是 CG 全屏画面，非 POV 立绘站位 ⇒ 不破铁律 2。\n'
    '    scene cg_kozuki_03_writing with dissolve\n'
    '    pause 1.5\n'
    '    # 【接入】书信通讯系统（#13）——晚上在房间里写信\n'
    '    pause 1.0\n'
    '    show screen letter_office_screen\n'
    '    # 🔴 2026-10-24 批 AZ 演出顺序改 B：收笔那句原本出现在 1280×720 modal 黑屏之上\n'
    '    #   （玩家读在黑块上）⇒ 改为先复位、再念。⛔ 本注释不复述台词原文，避免与真台词混淆。\n'
    '    #   `hide screen` 与原「关闭」按钮的 Hide 双保险（stdlib Hide 重复调用无副作用）。\n'
    '    hide screen letter_office_screen\n'
    '    scene bg_room with dissolve\n'
    '    "——今晚就写到这儿吧。"\n'
    '    pause 1.0\n'
)


def _order_ok(text):
    """行级顺序核验：hide 语句行必须早于**真台词行**。

    ⚠️ 不能用 str.index 找台词——注释里也会出现同一串字（2026-10-24 实测被自己的注释
       坑过一次：注释复述台词 ⇒ index 命中注释 ⇒ 误判「顺序反了」）。
       ⇒ 只认 strip 后完全等于 \"<台词>\"" 的行（含引号、无注释前缀）。
    """
    lines = text.split("\n")
    hid = [i for i, x in enumerate(lines) if x == "    hide screen letter_office_screen"]
    lin = [i for i, x in enumerate(lines) if x.strip() == LINE_QUOTED]
    assert len(hid) == 1, "hide 语句行 %d 处（须 1）" % len(hid)
    assert len(lin) == 1, "台词行 %d 处（须 1）" % len(lin)
    return hid[0] < lin[0], hid[0], lin[0]


def main():
    """执行/复核。⛔ 直接 io.open(w) 写盘被 check_write_guard 判违规（判据 35hz/35ia：
    写完不看＝温床）⇒ 统一走 tools/wb_io.write_checked（快照→备份→原子写→强校验→失败回滚）。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from wb_io import write_checked

    s = io.open(P, encoding="utf-8", newline="").read()

    # 幂等：已应用过则只复核，不重复写
    if s.count("scene cg_kozuki_03_writing") == 1:
        ok, ih, il = _order_ok(s)
        print("已应用（幂等跳过写盘）。顺序核验 hide@%d < 台词@%d ⇒ %s" % (ih + 1, il + 1, ok))
        assert ok
        return 0

    n = s.count(OLD)
    assert n == 1, "锚点命中 %d 次（须 1）" % n
    out = s.replace(OLD, NEW, 1)
    expect = NEW.count("\n") - OLD.count("\n")

    write_checked(
        P, out, eol="\n",
        expect_delta=expect,
        backup_tag="kz03write_az",
        must_contain=("scene cg_kozuki_03_writing", "hide screen letter_office_screen",
                      "scene bg_room with fade"),
    )

    after = io.open(P, encoding="utf-8", newline="").read()
    assert after.count("\r\n") == 0, "行尾污染"
    assert after.count("scene cg_kozuki_03_writing") == 1
    ok, ih, il = _order_ok(after)
    print("OK  +%d 行  lines=%d  顺序核验 hide@%d < 台词@%d ⇒ %s"
          % (expect, after.count("\n"), ih + 1, il + 1, ok))
    assert ok
    return 0


if __name__ == "__main__":
    sys.exit(main())
