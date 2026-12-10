# -*- coding: utf-8 -*-
"""第 88 条筛查器：主线「旁白夹带台词」与「独白物证级新事实」（判据 35fc）。

动机（2026-10-12 m05272）：第 86 条器只扫 `speaker "…"` 型台词行，独白/旁白只计数
（E5）⇒ 两类漏网：
  A 类 **旁白内嵌引语**：旁白行里用「…」＋说话动词直接给出角色台词
     （实证：`script/d3_amine.rpy:686`「「这里的东西，一样都没动过。」他说。」＝主线自造台词）；
  B 类 **独白物证级新事实**：独白里写出现场痕迹/鉴识动作（指痕、划痕、粉笔线、勘验标记…），
     原作零命中 ⇒ 触碰「现象层/物证清单」宪法＋假线索（35dk）。

⛔ 本器**不改**第 86 条的判据与基线（其豁免口径已固化），只补这两类漏网。
⛔ 判据 35ek：新扫描器必须配阳性对照——本器内置「判据自试」（把本批已下屏/已改的原句
   喂进同一个谓词，必须命中；把保留文案喂进去，必须不命中）＋阳性对照器
   `tools/ctrl_mainline_narration_facts.py`（改真文件注入，须红得起来、复原后绿）。
退出码：0＝无未登记候选｜1＝有候选（待人工复核）｜2＝扫描面异常。
"""
import glob
import io
import json
import os
import re
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
ALLOW = os.path.join(ROOT, "tools", "mainline_narration_allowlist.json")
ORIG = os.path.join(ROOT, "脚本", "原作", "有翼之暗.md")
EXCL = re.compile(r'(branch|ending|outro|epilogue|manor|rejoin|retro|_n[1-4]_|world_break|nohu)')
NAR = re.compile(r'^\s*"([^"]+)"\s*$')

# A 类：旁白内嵌引语（「…」＋说话动词）
QUOTE = re.compile(r"「[^」]{1,80}」")
VERB = re.compile(r"(他说|她说|喃喃自语|咕哝道|小声开口|低声说|问道|叫道|说道|应了一声|答道)")
# B 类：物证级新事实／鉴识动作（原作物证清单外）
PHE = re.compile(r"(指痕|划痕|刮痕|擦痕|磨痕|粉笔|勘验的标记|勘验标记|水泥墙|血痕|门槛边)")

C = []


def ck(t, ok, d=""):
    C.append((t, bool(ok), d))
    print("  %s %s%s" % ("✅" if ok else "❌", t, ("｜" + d) if d else ""))


def scan():
    cand, tot, nar = [], 0, 0
    for f in sorted(glob.glob(os.path.join(G, "script", "*.rpy"))):
        if EXCL.search(os.path.basename(f)):
            continue
        tot += 1
        s = io.open(f, encoding="utf-8", newline="").read()
        for i, l in enumerate(s.split("\n"), 1):
            m = NAR.match(l)
            if not m:
                continue
            nar += 1
            t = m.group(1)
            if t.startswith("（"):          # 内心独白括注形态：⛔ 不判（E5 口径）
                continue
            if QUOTE.search(t) and VERB.search(t):
                cand.append((os.path.relpath(f, ROOT).replace("\\", "/"), i, t, "A"))
            elif PHE.search(t):
                cand.append((os.path.relpath(f, ROOT).replace("\\", "/"), i, t, "B"))
    return cand, tot, nar


def main():
    print("=" * 92)
    print("主线「旁白夹带台词（A）」与「独白物证级新事实（B）」筛查（判据 35fc · 第 88 条）")
    print("=" * 92)
    cand, tot, nar = scan()
    print("  扫描主线 script/*.rpy %d 个 ｜ 旁白行 %d ｜ 原始候选 %d 条" % (tot, nar, len(cand)))

    allow = {"entries": []}
    if os.path.exists(ALLOW):
        try:
            allow = json.loads(io.open(ALLOW, encoding="utf-8").read())
        except Exception as e:
            print("  ❌ 允许清单不可解析：%s" % e)
            return 2
    keys = set((e.get("file"), e.get("text")) for e in allow.get("entries", []))
    rows = {(r[0], r[2]) for r in cand}
    unreg = [r for r in cand if (r[0], r[2]) not in keys]
    stale = [e for e in allow.get("entries", []) if (e.get("file"), e.get("text")) not in rows]

    print("\n[候选清单]")
    for f, i, t, k in cand:
        tag = "✅已登记" if (f, t) in keys else "🔴未登记"
        print("   %s [%s] %s:%d | %s" % (tag, k, f, i, t[:88]))

    print("\n[自证]")
    ck("原作正文在场", os.path.exists(ORIG), os.path.relpath(ORIG, ROOT))
    ck("扫描面 >0 主线文件", tot > 0, "主线文件 %d" % tot)
    ck("扫描面 >0 旁白行", nar > 0, "旁白行 %d" % nar)
    # ⭐ 29ex（2026-10-25 · 存在性判据普查）：原来是 `ck("允许清单可解析", True, …)`
    #   ⇒ **恒真断言**（而且"可解析"在上面的 try/except 里已经用 `return 2` 判过了）
    #   ⇒ 这行永远绿、什么都没验证。改为真判据：键非空 ＋ 每条 file/text 都不空。
    ck("允许清单键非空且无空字段（file/text 齐备）",
       bool(keys) and all((k[0] or "").strip() and (k[1] or "").strip() for k in keys),
       "已登记 %d 条" % len(keys))
    # 判据自试：本批已下屏/已改的原句必须命中，保留文案必须不命中
    BAD_A = "「这里的东西，一样都没动过。」他说。"
    BAD_B1 = "我绕到那排货架后面。水泥墙上有几道很深的划痕，像是搬重物时蹭出来的。"
    BAD_B2 = "草席上那片赤红已经发暗。有人用白粉笔在边缘画了一道线，又擦掉了。"
    BAD_B3 = "我盯着地板上那片已经发黑的血——它从储藏室中央，一直淌到门槛边。"
    OK1 = "浴池边散着一条叠得很整齐的毛巾。整齐得像是没有人用过。"
    OK2 = "置棺室里点着两盏提灯。光只够照亮最靠外的两具棺材。"
    for t in (BAD_A,):
        ck("自试 A 类可命中（本批已下屏的旁白内嵌引语）", QUOTE.search(t) and VERB.search(t), t[:26] + "…")
    for t in (BAD_B1, BAD_B2, BAD_B3):
        ck("自试 B 类可命中（本批已改的物证级独白）", bool(PHE.search(t)), t[:26] + "…")
    for t in (OK1, OK2):
        ck("自试 B 类不误报（保留文案）", not PHE.search(t), t[:26] + "…")

    print("\n[允许清单]")
    if stale:
        print("   ⚠️ 陈旧允许清单 %d 条（盘上找不到该文案）：%s"
              % (len(stale), [(s.get("file"), (s.get("text") or "")[:20]) for s in stale[:3]]))
    else:
        print("   ✅ 无陈旧条目（%d 条全部能在盘上找到）" % len(keys))

    ok = sum(1 for _, o, _ in C if o)
    print("\n[汇总] 自证 PASS=%d FAIL=%d ｜ 候选 %d 条（未登记 %d）｜ 允许清单 %d 条"
          % (ok, len(C) - ok, len(cand), len(unreg), len(keys)))
    if len(C) - ok:
        return 2
    if unreg or stale:
        if stale:
            print("➡ 有陈旧允许清单 ⇒ 待更新（rc=1）")
        if unreg:
            print("➡ 有未登记候选 ⇒ 待人工复核（rc=1）")
        return 1
    print("➡ ✅ 无未登记候选")
    return 0


if __name__ == "__main__":
    sys.exit(main())
