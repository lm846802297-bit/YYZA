# -*- coding: utf-8 -*-
"""E6 收据两屏：玩家面文案残留扫描（可复现 · 非门禁）。
用法:
  python tools/verify_e6_receipt_text.py            # 只扫两个收据屏
  python tools/verify_e6_receipt_text.py --repo     # 全库扫旧措辞（分类：玩家面 .rpy / 注释 / 文档 / 沙箱）

来历：原为一次性临时器（`tools/_tmp_verify_e6_clean.py` / `_tmp_scan_old_receipt_strings.py`），
被并行会话的 `_tmp_*` 清场扫掉 ⇒ 改名为常驻可复现脚本，供后续复核引用。
⛔ 只读，不改任何文件。
"""
import io
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCREENS = [
    "YYZA/game/screens/e6_receipt.rpy",
    "YYZA/game/screens/e6_reasoning_receipt.rpy",
]
# 允许保留（在册正名／取数层键名）
ALLOW = {"控诉清单", "layer", "unit", "who", "how", "scene"}
BAN = [
    "报告书", "段说法", "周目", "哥德尔", "形式系统", "奎因", "层推理",
    "《有翼之暗》", "推理轨迹", "排除法轨迹", "这不是你的错", "本身就有价值",
    "1931", "不完备定理", "第N场", "排除法的可靠性", "完备性",
]
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')


def scan_screens():
    hits = []
    for path in SCREENS:
        src = io.open(path, encoding="utf-8", newline="").read()
        for ln, line in enumerate(src.split("\n"), 1):
            if line.lstrip().startswith("#"):
                continue
            for lit in LIT.findall(line):
                for w in BAN:
                    if w in lit and lit not in ALLOW:
                        hits.append((path, ln, w, lit))
    print("扫描屏：%d 个" % len(SCREENS))
    print("残留命中：%d" % len(hits))
    for p, ln, w, lit in hits:
        print("  %s:%d  [%s]  %s" % (p, ln, w, lit[:70]))
    return hits


# ⚠️ 只列「本轮从两屏替换掉」的旧句／旧词（判据 35gx 的改写清单），
# ⛔ 不含「周目／报告书」这类在本作另有合法用法的词（它们大量出现在注释与剧情内文书里，
#    纳入扫描只会产生假阳性 —— 2026-10-13 实测：误报 61 个「玩家面」文件）。
OLD_E6 = [
    "这不是报告书。这是你读过这本书的方式。",
    "第[p['layer']]场",
    "段说法",
    "你的推理轨迹",
    "排除法的悖论",
    "你使用了三次排除法。",
    "每一次都得出了不同的结论。",
    "这就像麦卡托的案子：",
    "推理的不完备性",
    "这就是第一个后期奎因问题：",
    "答案是：无法确保。",
    "排除法轨迹",
    "查看详细证明",
    "第一层推理：", "第三层推理：", "第四层推理：",
    "你的三个结论互相排斥。",
    "排除法的可靠性，依赖于前提的完备性。",
    "哥德尔不完备定理",
    "1931年，数学家哥德尔证明了：",
    "简化版证明：",
    "在《有翼之暗》中：",
    "你的推理系统就是一个形式系统。",
    "这是推理本身的限制。",
    "你的推理……留下了轨迹。",
    "它们并非无意义。",
    "接近真相的过程，本身就有价值。",
]
# 已知「合法复用」：同一句话在本作别处由 NPC 正当说出（非收据残留）
KNOWN_LEGIT = {
    ("YYZA\\game\\script\\d4_sizuma.rpy", "这不是你的错。"),
}
# 具名角色台词行（`名字 "..."`）＝世界内正当发言，⛔ 不是收据残留。
# ⚠️ 必须排除 Ren'Py screen 语句关键字——`text "..."` 是**玩家面文案**，
#    若误当台词归类会漏掉真残留（2026-10-13 踩：my_stance_screen 的 4 行被误归台词）。
SCREEN_KW = {
    "text", "textbutton", "label", "button", "use", "add", "imagebutton",
    "vbox", "hbox", "frame", "viewport", "grid", "vpgrid", "side", "window",
    "bar", "key", "timer", "null", "nulltext", "input", "mousearea",
    "style", "default", "if", "elif", "else", "for", "while", "return",
}
SPEAKER = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s+"')


def is_speaker_line(line):
    m = SPEAKER.match(line)
    if not m:
        return False
    return m.group(1) not in SCREEN_KW


def scan_repo():
    """全库找**本轮替换掉的旧 E6 句/词**，只报「非注释、非具名台词」的残留。

    用途＝复核看板 §502 的证据包读数。⛔ 不把「周目／报告书」等通用词计入。
    """
    buckets = {"玩家面.rpy(无主残留)": [], "具名角色台词": [], "注释内": [],
               "文档": [], "沙箱": [], "临时/归档脚本": [],
               "玩家面.rpy(已知合法复用)": []}
    skip_dirs = {".git", ".trash", "saves", "cache", "__pycache__"}
    n_player_lines = 0
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fn in files:
            if not fn.lower().endswith((".rpy", ".md", ".py", ".txt")):
                continue
            p = os.path.normpath(os.path.join(root, fn))
            try:
                lines = io.open(p, encoding="utf-8", errors="ignore").read().split("\n")
            except Exception:
                continue
            hits_line, hits_comment, hits_speaker = [], [], []
            for ln, line in enumerate(lines, 1):
                found = [s for s in OLD_E6 if s in line]
                if not found:
                    continue
                tag = "/".join(found)
                if line.lstrip().startswith("#"):
                    hits_comment.append((ln, tag))
                elif is_speaker_line(line):
                    hits_speaker.append((ln, tag))
                else:
                    hits_line.append((ln, tag))
            if not (hits_line or hits_comment or hits_speaker):
                continue
            if "_screen_sweep" in p:
                buckets["沙箱"].append((p, hits_line + hits_comment + hits_speaker))
            elif p.startswith("YYZA") and fn.endswith(".rpy"):
                n_player_lines += len(hits_line) + len(hits_speaker)
                if hits_line:
                    legit = [h for h in hits_line if (p, h[1]) in KNOWN_LEGIT]
                    real = [h for h in hits_line if (p, h[1]) not in KNOWN_LEGIT]
                    if legit:
                        buckets["玩家面.rpy(已知合法复用)"].append((p, legit))
                    if real:
                        buckets["玩家面.rpy(无主残留)"].append((p, real))
                if hits_speaker:
                    buckets["具名角色台词"].append((p, hits_speaker))
                if hits_comment:
                    buckets["注释内"].append((p, hits_comment))
            elif p.startswith("docs") or p.startswith(".workbuddy"):
                buckets["文档"].append((p, hits_line + hits_speaker + hits_comment))
            else:
                buckets["临时/归档脚本"].append(
                    (p, hits_line + hits_speaker + hits_comment))

    print("全库扫「本轮从 E6 两屏替换掉的旧句/旧词」（跳过 .git/.trash/saves/cache）")
    for k, v in buckets.items():
        print("  %-22s %d 个文件" % (k, len(v)))
    print()
    print("🔴 玩家面 .rpy「无主残留」（真正的风险）:")
    if not buckets["玩家面.rpy(无主残留)"]:
        print("  （无）")
    for p, hs in buckets["玩家面.rpy(无主残留)"]:
        for ln, s in hs:
            print("  %s:%d  %s" % (p, ln, s))
    print()
    print("ℹ️ 具名角色台词（世界内正当发言·非残留）:")
    for p, hs in buckets["具名角色台词"]:
        for ln, s in hs:
            print("  %s:%d  %s" % (p, ln, s))
    if buckets["玩家面.rpy(已知合法复用)"]:
        print()
        print("ℹ️ 同句在别处由 NPC 正当说出（非收据残留）:")
        for p, hs in buckets["玩家面.rpy(已知合法复用)"]:
            for ln, s in hs:
                print("  %s:%d  %s" % (p, ln, s))
    print()
    print("（参考：玩家面非注释命中行数 = %d）" % n_player_lines)
    return buckets


if __name__ == "__main__":
    if "--repo" in sys.argv:
        b = scan_repo()
        bad = len(b["玩家面.rpy(无主残留)"])
        print()
        print("判定：玩家面无主残留 = %d ⇒ %s" % (bad, "rc=1（有候选）" if bad else "rc=0"))
        sys.exit(1 if bad else 0)
    hits = scan_screens()
    print()
    print("判定：残留命中 = %d ⇒ %s" % (len(hits), "rc=1（有候选）" if hits else "rc=0"))
    sys.exit(1 if hits else 0)
