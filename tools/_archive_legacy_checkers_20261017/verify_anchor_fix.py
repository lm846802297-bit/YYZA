# -*- coding: utf-8 -*-
"""复刻 brain_core.ai_inject_anchor 的字符串处理，验证 sentence_tail 标点修复。"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def inject(reply, line, pl="sentence_tail"):
    if not reply or not line:
        return reply
    line = (line or "").strip()
    if not line:
        return reply
    if pl == "sentence_head":
        return line + "\n\n" + reply
    if pl == "standalone":
        return reply.rstrip() + "\n\n" + line
    base = reply.rstrip().rstrip("。．.！!？?…—~～ \t").rstrip()
    if not base:
        return line
    return base + "——" + line

KINUYO = "今镜家的顺序，从来不该乱。"
KISA = "证据不会说谎，但会说谎的人会用证据。"

cases = [
    ("这我不能说。", KINUYO),
    ("你说什么？", KISA),
    ("证据就在眼前……", KISA),                    # 中文省略号
    ("他其实是——", KINUYO),                        # reply 半截破折号，防 ————
    ("我知道了", KINUYO),                          # 无尾标点
    ("I don't know.", KISA),                       # 英文句号
    ("这种事啊！！", KINUYO),                      # 重复叹号
    ("别再问了～", KISA),                          # 拖音波浪
    ("   末尾有空白。  \n ", KINUYO),             # 尾部空白
]
print("===== sentence_tail =====")
for reply, line in cases:
    out = inject(reply, line)
    bad = ("。——" in out) or ("！——" in out) or ("？——" in out) or ("————" in out) or ("……——" in out) or (".——" in out)
    flag = "  <<< 残留叠标点!" if bad else ""
    print(repr(reply), "->", out, flag)

print("\n===== 其他 placement 不受影响 =====")
print("HEAD:", repr(inject("正文回复。", KINUYO, "sentence_head")[:20]))
print("STAND:", repr(inject("正文回复。", KINUYO, "standalone")))

print("\n===== 极端：reply 剥净为空 =====")
print(repr(inject("。。。", KINUYO)))
