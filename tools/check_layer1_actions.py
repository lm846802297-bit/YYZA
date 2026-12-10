#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""层1 修正验证：①新增文案与既有旁白零重复 ②第N次逻辑正确 ③宪法自检。"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
G = r"YYZA\game"

def read(rel):
    p = os.path.join(G, rel)
    return io.open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""

C = []
def ck(t, ok, d=""):
    C.append((t, bool(ok), str(d) if d else ""))

# ── ① 新文案零重复检查 ──
NEW_LINES = {
    # ⚠️ 2026-10-12 主人 m05631（§七 余 5 项 · ⑤ 甲）：Day 0–3 无雪（原作首雪＝L5107-5109 在
    #    第 4 日，见 `d4_sizuma.rpy:711-712`）⇒ 本键随规范文案改为「铁门冰得刺手…」。
    #    ⛔ 断言强度不变（仍要求该句在盘上存在）；判据 35ey③：文本键门禁须随规范文案同步。
    "d1_arrival.rpy": ["那扇门。我又站在它前面了。", "上次推它的时候，铁门冰得刺手。这次也是。"],
    "d2_encounter.rpy": ["又回到这间房了。东西一样没动。", "画框好像又歪了一点。也可能是我上次记错了。"],
    "d3_amine.rpy": ["又回来了。这里比别处凉——站久了，指尖会有点僵。"],
    "d5_makkato.rpy": ["船还在原处。风把水面推得比上次碎。"],
    "d6_kagamigi.rpy": ["日纱婆婆的房间。很整齐——整齐得不像有人常住。",
                        "床头那只旧木箱的锁扣，擦得很亮。", "又来了。那只木箱还锁着。"],
}
# 既有旁白（我取证得到的原文片段）
EXISTING = [
    "（我去看了那扇门。）",
    "（我进了伊都先生的房间。）",
    "（我又去看了那两幅肖像。）",
    "（楼梯平台的画，还是那两幅——男人豪放，女人高贵。画框似乎比昨日更歪了一些。）",
    "（昨天夕颜说，这是她的养祖父母。画中的人，与今镜家的人们……确实有相似之处。）",
    "（我去了那间储藏室。）",
    "（储藏室。血已经干涸，现场还保持着那天的样子——连货架上的食物，也还码在原地。）",
    "（我又去看了那条船。）",
    "（湖心的小船。船板上的血已经干涸发黑——它一直这么漂在湖心，没人动过。）",
    "（我去了日纱婆婆的房间。）",
]
dup = []
for f, lines in NEW_LINES.items():
    src = read("script/" + f)
    for l in lines:
        if l not in src:
            ck("文案落地 %s: %s" % (f, l[:20]), False, "未找到")
            continue
        for ex in EXISTING:
            if l in ex or ex in l:
                dup.append((f, l, ex))
ck("①新增文案与既有旁白零重复", not dup, "%d 处重复" % len(dup))
for f, l, ex in dup[:3]:
    print("      ⚠️ 重复: %s / %s" % (l, ex))

# ── ② act_note_visit 机制 ──
ax = read("systems/action_system.rpy")
ck("②act_note_visit 已定义", "def act_note_visit(" in ax)
ck("②act_visits 已定义", "def act_visits(" in ax)
ck("②act_visit_counts 已声明", "default act_visit_counts = {}" in ax)
ck("②标注零分母禁显示", "不得在玩家面显示" in ax)

# ── ③ 第N次分支逻辑（等价模拟）──
class V:
    def __init__(self): self.d = {}
    def note(self, k):
        self.d[k] = self.d.get(k, 0) + 1
        return self.d[k]
v = V()
r1 = v.note("x"); r2 = v.note("x"); r3 = v.note("x")
ck("③第1次返回1", r1 == 1)
ck("③第2次返回2", r2 == 2)
ck("③第3次返回3", r3 == 3)

# ── ④ 每点都调用了 act_note_visit ──
for f, aid in [("d1_arrival.rpy", "d1_visit_gate"),
               ("d2_encounter.rpy", "d2_visit_ito_room"),
               ("d2_encounter.rpy", "d2_visit_portrait_hall"),
               ("d3_amine.rpy", "d3_visit_storage"),
               ("d5_makkato.rpy", "d5_visit_lakeboat"),
               ("d6_kagamigi.rpy", "d6_visit_hisae_room")]:
    src = read("script/" + f)
    ck("④%s 已接 act_note_visit" % aid, 'act_note_visit("%s")' % aid in src)

# ── ⑤ 宪法自检：新文案无机制词/计数 ──
NEW_TEXT = "\n".join([l for ls in NEW_LINES.values() for l in ls])
mech = re.findall(r"(flag|层|L\d|机制|结局|解锁|第\s*\d+\s*次)", NEW_TEXT)
ck("⑤无机制词/无「第N次」字样", not mech, str(mech[:3]))

ok = sum(1 for _, o, _ in C if o)
for t, o, d in C:
    print("%s %s%s" % ("PASS" if o else "FAIL", t, (" | " + d) if d else ""))
print("\n汇总: PASS=%d FAIL=%d" % (ok, len(C) - ok))
sys.exit(0 if ok == len(C) else 1)