#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_ai_player_text.py —— AI 知识门玩家面文本审阅器。

背景（2026-10-10 主人裁定「AI 知识门里不能出现出戏的词，这块以后要专门审阅」）：
KG_makkato_005「谁写下了剧本」被删（U4-M3 由 L5 认领，麦卡托一周目不可泄 L5 谜面）。
本检查器扫 brain_knowledge.rpy 的 content（玩家听到的话），两类违规：
  A. 创作框架词（写/讲/叙述/稿/作者/剧本——指"香月在写作/讲故事"）；
  B. L5 谜面暗示词（谁写/谁编/谁安排/幕后/布局者/剧本——提前泄"幕后有人编排"）。
合法语境豁免：委托信（写信=物证）／奎因书/旧书/那部书（比拟对象）／讲义（侦探解说）／读书（雾绘）。
退出码：违规数；0=干净（归 checkers.json kind=screen ok_rc=0 review_rc=1）。
"""
import io, re, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"YYZA\game\systems\ai_brain\brain_knowledge.rpy"

# 创作框架词（指"写故事/讲故事/当作者"，非物证写信/书/讲义）
FRAME_WORDS = ["执笔", "叙述者", "作者", "剧本", "写下", "写成", "写出来", "写书",
               "讲故事", "这本书", "这部书", "创作", "稿"]
# L5 谜面暗示（"幕后有人编排"）
L5_HINT = ["谁写的", "谁写下的", "谁安排的", "谁编的", "谁布置", "幕后", "布局者",
           "编排者", "主谋是谁", "谁主导"]
# 合法语境豁免（子串）
LEGAL = ["委托信", "恐吓信", "旧书", "那部书", "书里的", "这种书", "那些书",
         "外文书", "英文的书", "日文的书", "读书", "书页", "小说的书", "书的门",
         "讲义", "讲给", "这部书", "那本书", "一本书", "翻书", "在看书", "抱着书",
         "荷在", "五部作品"]

def main():
    raw = io.open(P, encoding="utf-8", errors="replace").read()
    bad = []
    for m in re.finditer(r'"content":\s*"((?:[^"\\]|\\.)*)"', raw):
        content = m.group(1).replace('\\"', '"').replace("\\\\", "\\")
        line = raw[:m.start()].count("\n") + 1
        for w in FRAME_WORDS + L5_HINT:
            if w in content:
                # 合法豁免
                if any(lg in content for lg in LEGAL):
                    continue
                bad.append((line, w, content[:90]))
    if bad:
        print("🔴 AI 知识门玩家面文本违规 %d 处：" % len(bad))
        for ln, w, c in bad:
            print("  L%-4d 词「%s」  %s" % (ln, w, c))
        sys.exit(len(bad))
    print("✅ AI 知识门玩家面文本干净（无创作框架词/无 L5 谜面暗示）")
    sys.exit(0)

if __name__ == "__main__":
    main()