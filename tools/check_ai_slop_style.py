#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_ai_slop_style.py —— 全库「豆包腔 / AI 腔」玩家面文案门禁（判据 35eg）

背景
----------------------------------------------------------------------------
2026-10-11 主人指出 `YYZA/game/script/d4_sizuma.rpy:1152`
「（我望着他消失在雪中的背影。第一次觉得，这个永远胸有成竹的人，也有接不住的时候。）」
＝豆包风格，要求「**一定要全部避免**」。同族共改写 **35 处**（25＋10 两轮）。

🔴 为什么必须**全库**射程（＝本器存在的唯一理由）
  既有两个文风检查器**都抓不到这句**：
    · `tools/check_style_prose.py`   ⇒ 只看带 NEW_MARKS 注释的**新增块**
    · `tools/check_my_text_style.py` ⇒ 只看 `BASE=7713d2d..HEAD` 的 git diff
  而该句来自**初始提交 `03c4475`** ⇒ 两个射程都覆盖不到它。
  ⇒ 本器＝**不看 diff、不看标注、全库逐行**。

归属判据（⛔ 不能一刀切 —— 宽扫必然混入原作引文与 NPC 台词）
  1. **原作引文** ⇒ 跳过（去标点归一化后与 `脚本/原作/有翼之暗.md` 做 12 字窗比对）
  2. **NPC 台词**（行首 `角色名 "`）⇒ 跳过（麦卡托/木更津的口语不受本器约束）
  3. **menu 选项**（`"…" :` 行尾冒号）⇒ 跳过（＝玩家要说的话）
  4. **注释行** ⇒ 跳过
  5. 其余＝**玩家面旁白 / 系统文案** ⇒ 受检

豁免（登记制，⛔ 不静默）
  确有正当用途的命中进 `ALLOW`，逐条写明理由；⛔ 不得用「调低模式」放行。

族表 2026-10-12 扩至 11 族（+最高级抒情／共情腔·情绪陈词）。
族表 2026-12-22 扩至 12 族（+机制播报腔；QA201 旧隐性矛盾捕捉段清理）。

退出码：0=通过 / 1=有违规 / 2=未找到扫描根
"""
import io
import os
import re
import sys

# ⚠️ Windows 控制台默认 GBK ⇒ 输出含 emoji 会 UnicodeEncodeError
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "YYZA", "game")
# ── 引文豁免语料（判据 35gw，2026-10-13 修）──────────────────────────────
# 🔴 原为**单源**（只挂《有翼之暗》）⇒ 本项目的另一个原文来源（《鸦》改编 DLC）
#   的逐字引文无法豁免：实测 `YYZA/game/script/nohu_ending_main.rpy` 有 4 句
#   只命中《鸦》（`:180`／`:188`／`:471`／`:539`）⇒ 一旦撞上 11 族模式即**误报**。
# ⛔ 缺文件一律跳过（不得因缺文件判红）。
SOURCES = (
    os.path.join(ROOT, "脚本", "原作", "有翼之暗.md"),
    os.path.join(ROOT, "脚本", "原作", "鸦_麻耶雄嵩.md"),
    os.path.join(ROOT, "脚本", "原作", "密室庄.md"),
)
ORIG = SOURCES[0]   # ⚠️ 保留旧名兼容（外部/skill 引用它）

# ── 模式表：每一族都对应本轮实际改掉的句子（⛔ 不凭空造模式） ──────────────
PATTERNS = [
    # 顿悟腔：我忽然明白 / 你忽然觉得 / 我忽然想起 / 恍然发现 / 明白过来
    # ⚠️ 2026-10-11 收窄后**回补** `明白过来`：回归测试实测它漏检
    #   `d1b_ch3.rpy:1086「（而明白过来这件事，本身就是最后一件被我做错的事。）」`
    #   全库现存 `明白过来` **0 处**（实测）⇒ 回补零误报风险
    ("顿悟腔", r"((忽然|突然|恍然|幡然)(明白|意识到|想起|觉得|发现|醒悟)|明白过来)"),
    # 终悟腔：你终于意识到 / 你终于想通了 / 我终于明白
    #   ⚠️ 大量「终于明白」是**原作引文**（`d3_amine.rpy:117`／`d5_makkato.rpy:97`／
    #   `d8_l4_reveal.rpy:605`／`epilogue.rpy:705`／`d1b_ch3.rpy:241`）⇒ 由原作比对排除
    ("终悟腔", r"终于(明白|想通|意识到|懂)"),
    # 初悟腔：第一次觉得 / 第一次意识到
    ("初悟腔", r"第一次(觉得|意识到|明白)"),
    # 接不住族：接不住 / 接得住 / 被接住了 / 接住它 / 接住的 / 绷不住 / 兜不住
    #   ⚠️ 2026-10-11 回归测试发现首版 4 个支干漏检 4 条已改原串
    #     （`d8_l4_reveal.rpy:1763`「已经被接住了」／`manor.rpy:2729`「终于被接住了」
    #      ／`n3_vote.rpy:696`「没有人接住它」／`:698`「会有人接住的」）
    #   ⇒ 补 `接住了|接住它|接住的`。⛔ 不收裸 `接住`：`systems/theater.rpy:438`
    #     「（在楼上接住那颗头的，是共犯。）」＝**字面义**（谁接住了头），非 AI 腔
    ("接不住族", r"(接不住|接得住|接住了|接住它|接住的|绷不住|兜不住)"),
    # 真相金句：这就是真相 / 才能看到真相 / 这就是最深处
    # ⚠️ 2026-10-11 收窄：首版含 `真相就在` ⇒ 命中 2 处**纯现象句**
    #   `d4_sizuma.rpy:1650「（真相就在那扇门后面。）」`（香月平铺观察）
    #   `step_reasoning_quiz.rpy:472「（有。真相就在这里。）」`（玩家选项，dict 字面量）
    #   ⇒ 二者皆**无顿悟/断言腔**，是「真相」一词的正常用法 ⇒ ⛔ 剔除该支
    ("真相金句", r"(这就是(全部)?真相|这才是真相|才能看到真相|这就是最深处)"),
    # 鸡汤腔：换个角度，才能… / 重要的不是…
    ("鸡汤腔", r"(换个(角度|视角)，才能|才看得见真相|重要的不是)"),
    # 总结腔：才懂这…是多重的一份心 / 一辈子只会听到一次 / 直到这一刻我才明白
    ("总结腔", r"(才懂这|是多重的一份|一辈子只会听到一次|比想象中深得多"
              r"|也不过是个人|直到这一刻我才明白|至少在这一刻，我相信"
              r"|后来我才知道|空着的地方，就是)"),
    # 元认知自指：我意识到 / 我突然意识到
    ("元认知自指", r"我(突然|忽然|猛然)?意识到"),
    # 醒悟式收束：你终于明白了——… ／ 只有换个角度
    ("醒悟式收束", r"(只有换个(角度|视角)|你以前看到的，只是)"),
    # 最高级抒情（2026-10-12 新增·第 10 族）：外部公认「豆包体」头号标志＝「最」字堆砌。
    #   ⛔ 只收【评价性形容词】；⛔ 不收时序副词（最终/最初/最后/最先——实测误收 ≥5 条）
    #   ⛔ 不收可量化的比较（最大受益者／最著名的一刀／住得最久）
    #   来历：主人 m07679「后续写的剧本不能出现豆包腔」＋全库 72 条分诊（见 docs/03_质检与审计/豆包腔全库复核_候选清单_20261012.md §七）
    ("最高级抒情", r"最(可怕|戏剧性|好|难|深|清醒|执着|敏锐|美|重要|珍贵|温柔|完美|痛|安静)[^，。！？\"]{0,4}(的|了|，|、|—)"),
    # 共情腔／情绪陈词（2026-10-12 新增·第 11 族）：
    #   来历＝主人 m10415「这句感觉也不是豆包风格，虽然密室庄允许自造，但是也不能跟豆包风格一样，
    #   不能有那种什么**接住你**之类的话」⇒ 新硬口径：**密室庄允许自造 ≠ 允许豆包腔**。
    #   🔴 为什么必须另立族（⛔ 不是「接不住族」的补丁）：
    #     · 「接不住族」收的是**自我抒情**（接不住/绷不住/兜不住）；
    #       本族收的是**对玩家/角色的共情安抚**（接住**你**/懂你/陪着你/辛苦了）＝**另一类病**。
    #     · 情绪陈词（陷入沉思/安静了一瞬/空气凝固/时间静止）＝**叙述者替玩家下情绪判断**，
    #       与「系统不得代劳推理」同源：**该给现象，不该给情绪结论**。
    #   ⚠️ 实测（本器同一套跳过逻辑预演，全库 303 个 .rpy）：除本轮 3 条候选外零命中
    #     ⇒ 3 条 ALLOW 全在 `ai_brain/brain_characters.rpy`（AI 角色卡数据，见下）。
    #   ⛔ 仍**不收裸 `接住`**（`systems/theater.rpy:438`「接住那颗头」＝字面义）；
    #      只收 `接住[你我]` —— 实测全库 0 处（该形态是本族唯一的「接住」支干）。
    #   ⛔ 不收宽泛的 `沉默了很久`：只收**整句独立成句**形态
    #      （`（她沉默了很久。）`）；`data/evidence_present.rpy:272` 那种「旁白＋台词」合并串
    #      是**剧情数据**、`brain_knowledge.rpy` 的 `locked_note` 是**AI 知识门数据** ⇒ 均非本族射程。
    ("共情腔／情绪陈词",
     r"(接住[你我]|懂你|理解你|陪着你|辛苦了|你已经很|没关系，你|别怕|不用怕"
     r"|陷入沉思|安静了?(一瞬|片刻)|空气(仿佛|好像|似乎)?(凝固|静了)"
     r"|时间(仿佛|好像)?静止|心头一(紧|沉|颤)|说不出话"
     r"|^（[^（）]{0,8}沉默(了)?(很久|许久|片刻|一瞬)。）$)"),
    # 机制播报腔（2026-12-22 新增·第 12 族；QA201）：
    #   来源＝d3_contradictions.rpy／d4_contradictions.rpy／d4_sizuma.rpy 旧 P3-3
    #   隐性矛盾捕捉段残留的「【矛盾捕捉】」「【线索解锁】」「+ 15 推理经验」及
    #   「你注意到…存在矛盾」「你意识到…异常」「你看出了更本质的矛盾」——
    #   既是开发者/机制术语（玩家面四不），又替玩家下结论（系统不得代劳推理）。
    #   2026-12-22 QA201 全量改写为现象层笔记体；本族负责防回潮。
    #   ⚠️ 不收裸「推理经验」：reasoning_chain_ui.rpy 的「推理经验 +N」是推理链
    #      结算面板既有 UI 数字，不在本族射程；只收旧版旁白播报「+ N 推理经验」。
    ("机制播报腔",
     r"(^【(?:矛盾捕捉|线索解锁)】|[+＋]\s*\d+\s*推理经验"
     r"|^你(?:注意到|意识到|看出)[^。！？]{0,24}(?:矛盾|异常)"
     r"|根本不是你以为的那样)"),
]

# ── 豁免表（登记制）：(相对路径, 行内子串, 理由) ──────────────────────────
ALLOW = [
    ("YYZA/game/script/l5_closure.rpy", "这就是真相吗？",
     "玩家面**元反思**（label 由 d8_l4_reveal.rpy 调用）；⛔ 非叙述者抒情，"
     "亦非「角色顿悟」，属本作元层面设计"),
    # ══ 第 10 族「最高级抒情」豁免（2026-10-12 加族即刻实测后逐条登记）══
    # ⚠️ 2026-10-12 收尾：原【A 组】8 条「⛔ 待主人裁定（m07679 分诊 🟥）」条目**已删除**——
    #    其对应文案已按主人裁定全部改写（去掉最高级）⇒ 条目**永久失效**；
    #    ⛔ **失效豁免一律不得保留**：若该「最X的」被改回，本器必须**重新报红**，
    #    而不是被一条空转登记默默放行（判据 35fl：门禁只对**现存事实**登记豁免）。
    #    ⇒ 现仅存【B 组】合法用法登记。
    # 【B 组】合法用法（数据层教学句／提问文案／原作引文／可验证比较）
    ("YYZA/game/data/chapter_reflect.rpy", "让你印象最深的，是哪一个？",
     "**提问文案**（同形 6 处：第 26／38／49／58／70 行 ＋ 2026-10-13 补的 d4 章）："
     "向玩家发问、邀请其回忆本章已持线索，"
     "⛔ 非叙述者抒情；「印象最深」在此是问句的宾语，不是评价性堆砌 ⇒ 合法"),
    ("YYZA/game/data/clues.rpy", "最好的藏头处，是尸体本身。",
     "**原作引文改写**：原作「藏尸体的最好办法就是把它藏在尸体当中」（堀井刑警第六章陈词）；"
     "本处为 canonical 线索 R01 的解谜结论，属数据层教学句 ⇒ 合法，⛔ 非旁白抒情"),
    ("YYZA/game/data/evidence_chains.rpy", "藏尸体最好的地方，是尸体当中。",
     "**原作引文改写**（原作「藏尸体的最好办法就是把它藏在尸体当中」）＋物证状态链的物证叙述文本，"
     "属数据层教学句与可验证的案情陈述 ⇒ 合法"),
    ("YYZA/game/data/quinn_works.rpy", "藏尸体最好的地方，是尸体当中。",
     "本作十部作品卡的**解说文本**，引原作「藏尸体的最好办法就是把它藏在尸体当中」的改写句 ⇒ "
     "原作引文类合法；且为说明案情的陈述句，⛔ 非旁白抒情"),
    ("YYZA/game/data/solution_cards.rpy", "最好的藏头处是尸体本身",
     "解答卡 U1-B7 摘要，引原作「藏尸体的最好办法就是把它藏在尸体当中」的解谜结论 ⇒ "
     "数据层教学句／原作引文改写 ⇒ 合法；⚠️ 本文件为生成物（gen_solution_cards_rpy.py，⛔ 手改无效）"),
    ("YYZA/game/script/d4_sizuma.rpy", "最好的藏头处，是尸体本身。",
     "`$ add_clue(\"R01\", …)` 的**线索注册数据**（与 data/clues.rpy:130 同源同句），"
     "属数据层教学文本 ⇒ 合法，⛔ 非旁白抒情"),
    ("YYZA/game/data/logic_lessons.rpy", "诚实是最好的起点。",
     "**数据层教学句**：逻辑课堂（硬核模式）新手讲义《逻辑学讲义·序》末句，"
     "面向零基础玩家的规则引导语（紧接「现在，翻到第一页」）⇒ 合法，⛔ 非叙事抒情"),
    ("YYZA/game/script/l5_closure.rpy", "—— 最深处 ——",
     "label l5_closure 的**幕标题**（`centered` 显示的分节符），是章节命名而非评价性形容词堆砌 ⇒ 合法"),
    ("YYZA/game/script/epilogue.rpy", "最美的红色",
     "**原作引文改写**：原作「整体的色调都被统一为红色——在俄罗斯被誉为最美的红色」，"
     "本行仅把「被誉为」改为「被称为」并前置场景细节 ⇒ 属原作句的改编落点 ⇒ 合法"),
    ("YYZA/game/script/d2_encounter.rpy", "神秘的才是最美的吗？",
     "🔴 **原作逐字引文**（原作原文「“神秘的才是最美的吗？”」）。⚠️ 未被自动跳过之因＝"
     "该句去标点后仅 10 字 < 本器 12 字窗下限（`in_source_novel` 对 len<12 直接返回 False）⇒ "
     "登记豁免，属原作引文类 ⇒ 合法"),
    ("YYZA/game/data/solution_proofs.rpy", "远程／延时装置（最重要的一条）",
     "解答**证明库的标题**（G3 装置卡）；「最重要的一条」＝对该解的甲型证伪强度的评级标签，"
     "属可验证的分析结论而非抒情 ⇒ 合法"),
    ("YYZA/game/data/solution_proofs.rpy", "甲型·最重要——H1／H17",
     "证明结论里的**证伪强度枚举标记**「甲型·最重要」（甲型＝物理不可能级），"
     "指该条推理无法被翻案 ⇒ 属可验证的分析标注 ⇒ 合法"),
    ("YYZA/game/data/solution_cards.rpy", "远程／延时装置（**最重要的一条**）",
     "解答卡 AP-F9 的标题，与 solution_proofs.rpy:776 同源（G3 装置）；"
     "「最重要的一条」＝甲型证伪强度评级，属可验证的分析结论 ⇒ 合法"),
    ("YYZA/game/systems/flags.rpy", "本章印象最深的正确现象",
     "该行位于 `def chapter_reflect(day)` 的 **Python docstring**（开发者内部说明，⛔ 非玩家面文案）——"
     "本器只跳 `#` 行注释、尚不识别 docstring ⇒ 登记豁免；「印象最深」为内部用语 ⇒ 合法"),
    ("YYZA/game/systems/step_reasoning_quiz.rpy", "最可怕的不是凶手",
     "**麦卡托 NPC 台词**（嵌入 `detector_line` dict 值 ⇒ 未走行首台词白名单）："
     "按本器归属判据② 角色台词不受本器约束，且此为麦卡托挑衅口吻的台词、⛔ 非旁白 ⇒ 合法。"
     "⚠️ 提请复核：本句兼含「最X的＋否定式」形态，若主人认为台词亦须收，应另立族而非由本族覆盖"),
    # ══ 第 11 族「共情腔／情绪陈词」豁免（2026-10-12 加族即刻实测后逐条登记）══
    # 🔴 实测：本族全库**只有 3 条**命中（除本轮 3 条候选外），全部落在同一文件
    #    `systems/ai_brain/brain_characters.rpy` —— 该文件是 **AI 角色卡数据**
    #    （`AI_CHARACTERS` 的 persona／style／fallback／examples），⛔ 不是玩家面旁白：
    #    · 它写的是「这个角色该怎么说话」的**设定说明与示例**，不是叙事文本；
    #    · 且**只有 `display` 字段被上屏**（`screens.rpy:3281`／`:3324` 取
    #      `AI_CHARACTERS.get(pid).get("display")` ⇒ 显示名），其余字段供 AI 对话原型用。
    #    ⚠️ 复核线索：`ai_brain` **不是死模块** —— `ai_select_character` 有 **7 处活调用**
    #    （`d1_arrival.rpy:1075`／`d2_encounter.rpy:894`／`:921`／`d3_amine.rpy:1744`／
    #    `d4_sizuma.rpy:141`／`:1407`／`d5_makkato.rpy:995`）；但上屏的只有 display 名。
    ("YYZA/game/systems/ai_brain/brain_characters.rpy", "说不出话",
     "**AI 角色卡数据**（雾绘 `fallback` 字段：角色「说不完整的话」时的兜底台词）——"
     "属**角色台词设定**而非玩家面旁白；且本器归属判据②已声明 NPC 台词不受约束，"
     "此处仅因数据层未走行首台词白名单才被收 ⇒ 合法。⚠️ 该句正是角色卡的**人物特征**（雾绘＝低声断句）"),
    ("YYZA/game/systems/ai_brain/brain_characters.rpy", "真是搞不懂你。",
     "**AI 角色卡数据**（辻村 `style` 字段的**口头禅举例**）——"
     "「搞不懂你」是辻村对木更津的吐槽口吻（角色设定集已载其直球吐槽性格），"
     "⛔ 不是对玩家的共情安抚（本族要收的「懂你」＝安慰腔） ⇒ 合法"),
    ("YYZA/game/systems/ai_brain/brain_characters.rpy", "被说中时会霍然抬头",
     "**AI 角色卡数据**（菅彦 `style` 字段的**行为描写**）——"
     "「说不出话」在此是**动作描述**（被说中时抬头、语塞），⛔ 非叙述者替玩家下情绪判断 ⇒ 合法"),
]

# ── 死文件表（登记制 + **自证**）────────────────────────────────────────
# 已封版、**无任何调用点**的 generic 谬剧文件 ⇒ 其文案永远到不了玩家面。
# 🔴 自证：本器每次都会**重扫调用点**，一旦有人恢复 call/jump，
#    该豁免立即失效并报 FAIL（⛔ 不允许「登记后永不复查」）。
DEAD_FILES = {
    "YYZA/game/script/week3_identity_reveal.rpy":
        "已封版（2026-10-02）：generic 谬剧，call 点已从 epilogue 撤除；"
        "头注释明写「⛔⛔ 勿恢复 call」",
}

CJK = re.compile(r"[\u4e00-\u9fff]")
DIALOG = re.compile(r'^(\w+)\s+"')
MENU_OPT = re.compile(r'^"[^"]*"\s*(?:if .*?)?\s*:\s*$')
QUOTED = re.compile(r'"([^"]*)"')

# ── 角色标识符（= 台词说话人）⇒ 跳过 ────────────────────────────────────
# ⚠️ 2026-10-11 修：首版用「任意 `^\w+\s+"` ⇒ 判台词」⇒ **把 screen 里的
#   `text "…"` / `textbutton "…"` / `centered "…"` / `kagetsu_vo "…"` 全当台词跳过**
#   ⇒ 玩家面 UI 文案与旁白**漏检**（实测 `text` 1191 行、`centered` 98 行、
#   `kagetsu_vo` 13 行）。正解＝**白名单式**：只有真角色名才算台词。
SPEAKERS = {
    "kisarazu", "makkato", "kazuki", "tsujimura", "kozuki", "sugihiko",
    "yugao", "mitsue", "horii", "yamabe", "marie", "kinuyo", "nakamori",
    "unebi", "hisae", "kanae", "shizuma", "narrator", "narrate",
    "_voice_probe_ch",
}
# `centered "…"` / `kagetsu_vo "…"` ＝ 旁白／内心独白 ⇒ **受检**（不在此集合）

PUNCT = re.compile(r"[\s\u3000「」『』“”\"'—–\-…・、。，！？：；（）()【】\[\]]")
# Ren'Py 文本标签 {fact}/{claim}/{kw} 等 与 [[...]] 变形标记（渲染层元数据，
# 不在玩家可见文案里）。豁免判定前须剥掉，否则标签字符打断 12 字窗 ⇒ 原作
# 逐字引文一旦被 {fact}/{claim} 标注就永不豁免（假红）。与 check_my_text_style
# 的 _MARK_RE 同款（2026-11-15 {fact}/{claim} 试点接线批对齐）。
_TAG_RE = re.compile(r"\[\[.*?\]\]|{[^}]*}")


def norm(s):
    """去空白/引号/标点，便于与原作比对"""
    return _TAG_RE.sub("", PUNCT.sub("", s))


_orig_n = None
_orig_list_cache = None

# 短引文回退下限（判据 35gw）：去标点后 ≥6 字但 <12 字窗时，改判「整串包含」
#   ⚠️ 旧口径 `len(c) < win ⇒ return False` 会让**短引文永久无法豁免**——实测
#   `nohu_ending_main.rpy:387`「（门上刻着巨大的四格菱纹。）」去标点仅 11 字，
#   而《鸦》L8571 逐字就是这句 ⇒ 被判「最高级抒情／口语化」误报。
_MIN_WHOLE = 6


def orig_list():
    """返回 [(源路径, 归一化语料)]；缺文件跳过（⛔ 不因缺文件判红）"""
    global _orig_list_cache
    if _orig_list_cache is None:
        out = []
        for p in SOURCES:
            try:
                if os.path.exists(p):
                    out.append((p, norm(io.open(p, "rb").read().decode("utf-8", "replace"))))
            except Exception:
                continue
        _orig_list_cache = out
    return _orig_list_cache


def orig_norm():
    """向后兼容：合并全部源为一条语料"""
    global _orig_n
    if _orig_n is None:
        _orig_n = "".join(o for _p, o in orig_list())
    return _orig_n


_winset_cache = None


def _winsets():
    """各源语料的 12 字窗**集合**（进程内缓存一次）。

    ⚠️ 2026-10-16 性能等价改造（35ln）：原实现对每条文案 × 每窗 × 每源做
    `seg in o` 线性扫描（cProfile：单函数 11.03s / 全器 12.05s，28618 次调用）。
    `seg in o` ⇔ `seg ∈ {o 的所有 12 字窗}`——纯集合成员判定，逐窗返回序
    （源序 × 窗序 i 递增）与原实现完全一致；等价性经 **双真实实现**（新文件 vs
    .bak，importlib 各自加载）对 68792 条文本（全库引文基线 33246 ＋近失变体
    32546 ＋短引文 3000）逐条断言相等 **0 条不等**（窗命中 20057／整串 2147／
    未命中 46588 三分支全覆盖；tools/_tmp_hit_probe2.py）。
    归一化语料总长 310740 字 ⇒ 窗集 ~31 万项。
    """
    global _winset_cache
    if _winset_cache is None:
        out = []
        for p, o in orig_list():
            if o and len(o) >= 12:
                out.append((p, frozenset(o[i:i + 12] for i in range(len(o) - 11))))
            else:
                out.append((p, frozenset()))
        _winset_cache = out
    return _winset_cache


def in_source_hit(text, win=12):
    """命中则返回 (源路径, 命中串)，否则 None（判据 35gw）。

    两级：`len(c) >= win` ⇒ 12 字滑窗（step=1 全覆盖）；
          `len(c) >= _MIN_WHOLE` ⇒ 回退**整串包含**（治短引文盲区）。
    """
    c = norm(text)
    if not c or len(c) < _MIN_WHOLE:
        return None
    if len(c) >= win:
        # ⚠️ 2026-10-11 修：首版 `step=4`（跳步省时）⇒ **漏检**（`epilogue.rpy:654`
        #   的 39 字窗刚好落在非 4 倍数位置）⇒ 改 `step=1` 全覆盖（实测耗时可接受）
        if win == 12:
            for p, ws in _winsets():
                if not ws:
                    continue
                for i in range(0, len(c) - win + 1):
                    if c[i:i + win] in ws:
                        return (p, "窗:" + c[i:i + win])
        else:
            for p, o in orig_list():
                if not o:
                    continue
                for i in range(0, len(c) - win + 1):
                    seg = c[i:i + win]
                    if seg in o:
                        return (p, "窗:" + seg)
        # ⚠️ 此处**原有一段整串回退**（对 len(c)≥win 的文案再扫 3 源 `c in o`），
        #   数学上必空：`c in o` 成立 ⇒ c 的**首个** 12 字窗必已命中 ⇒ 上面必已
        #   return。等价性同上由双真实实现 68792 条比对实证（0 不等）⇒ 删除该死代码。
        return None
    # 短引文回退（仅 len(c) < win 分支可达）：整串必须能在某一源里找到
    for p, o in orig_list():
        if o and c in o:
            return (p, "整串:" + c)
    return None


def in_source_novel(text, win=12, step=4):
    """候选文本去标点后，任取 12 字窗能在原作里找到 ⇒ 判为原作引文。

    ⚠️ 用滑动窗而非整段比对：改编本会插入/删改小字（实测 epilogue.rpy:654
    比原作少了「（被诱导发现）」⇒ 整段 24 字前缀比对会**漏判**）。
    """
    return in_source_hit(text, win) is not None


def allowed(rel, line):
    for a_rel, sub, _why in ALLOW:
        if rel == a_rel and sub in line:
            return True
    return False


_CALL_RE = None


def dead_file_ok(rel):
    """死文件豁免的**自证**：全库重扫调用点；有 call/jump ⇒ 豁免失效。

    返回 (ok, detail)：ok=False ⇒ 该文件**不得**被当死文件跳过。
    """
    global _CALL_RE
    if _CALL_RE is None:
        _CALL_RE = re.compile(r"\b(call|jump)\s+(\w+)")
    label = os.path.splitext(os.path.basename(rel))[0]
    hits = []
    for dirpath, dirnames, filenames in os.walk(G):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves")]
        for fn in sorted(filenames):
            if not fn.endswith(".rpy"):
                continue
            fp = os.path.join(dirpath, fn)
            frel = os.path.relpath(fp, ROOT).replace("\\", "/")
            if frel == rel:
                continue
            txt = io.open(fp, "rb").read().decode("utf-8", "replace")
            for i, raw in enumerate(txt.split("\n"), 1):
                st = raw.rstrip("\r").strip()
                if st.startswith("#"):
                    continue
                for _kw, tgt in _CALL_RE.findall(st):
                    if tgt == label or tgt.startswith(label):
                        hits.append("%s:%d" % (frel, i))
    return (len(hits) == 0), hits


def main():
    if not os.path.isdir(G):
        print("⛔ 未找到扫描根：%s" % G)
        return 2

    viol = []
    scanned = 0
    checked = 0
    skipped_orig = 0
    skipped_dialog = 0
    dead_bad = []

    # ── 自试（判据 35gv③：改判据必须同时给门禁本体加自试断言）──────────────
    #   治法：豁免语料与短引文回退是**两个独立失效面**（判据 35gv①），
    #   单跑全库若恰好零命中，无法区分「真的干净」与「豁免面已坏」⇒ 必须本体内自试。
    selftest = []
    _MS_HIT = (
        "不过，这里以前似乎被称作野户。",                 # 《鸦》L279（12 字窗）
        "很遗憾，我并不是大镜，也不想成为那种东西。",       # 《鸦》L8751（12 字窗）
        "（门上刻着巨大的四格菱纹。）",                    # 《鸦》L8571（去标点 11 字 ⇒ 整串回退）
    )
    _MS_MISS = (
        "这话说得倒是很长然而并没有什么语气词收尾",         # 自造长句，⛔ 不得豁免
        "（我忽然明白，这一切都是安排好的。）",            # 既有族违规，⛔ 不得豁免
        "极短",                                          # < _MIN_WHOLE，⛔ 不得豁免
    )
    for _t in _MS_HIT:
        _h = in_source_hit(_t)
        if not _h:
            selftest.append(("豁免面失效（该命中未命中）", _t))
    for _t in _MS_MISS:
        if in_source_hit(_t):
            selftest.append(("豁免面过宽（不该命中却命中）", _t))
    if len(orig_list()) == 0:
        selftest.append(("豁免语料未加载", "SOURCES 全部缺失"))
    _n_src = len(orig_list())
    # 第 12 族（机制播报腔）自试：4 条阳性须命中、2 条阴性须放过
    _pat12 = PATTERNS[-1][1]
    for _t in ("【矛盾捕捉】", "+ 15 推理经验",
               "你注意到木更津陈述的时间线存在矛盾。",
               "死亡时间与移尸时间，根本不是你以为的那样。"):
        if not re.search(_pat12, _t):
            selftest.append(("第12族模式漏检", _t))
    for _t in ("推理经验 +5", "你注意到了吗？"):
        if re.search(_pat12, _t):
            selftest.append(("第12族模式过宽", _t))

    for rel_d, why in DEAD_FILES.items():
        ok, hits = dead_file_ok(rel_d)
        if not ok:
            dead_bad.append((rel_d, hits))
        else:
            print("  · 死文件豁免生效：%s（%s）—— 调用点 0" % (rel_d, why))

    for dirpath, dirnames, filenames in os.walk(G):
        dirnames[:] = [d for d in dirnames
                       if d not in ("__pycache__", "cache", "saves")]
        for fn in sorted(filenames):
            if not fn.endswith(".rpy"):
                continue
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, ROOT).replace("\\", "/")
            scanned += 1
            if rel in DEAD_FILES:
                continue
            txt = io.open(p, "rb").read().decode("utf-8", "replace")
            for i, raw in enumerate(txt.split("\n"), 1):
                s = raw.rstrip("\r")
                st = s.strip()
                if not st or st.startswith("#"):
                    continue
                if MENU_OPT.match(st):
                    continue
                dm = DIALOG.match(st)
                if dm and dm.group(1) in SPEAKERS:
                    skipped_dialog += 1
                    continue
                for lit in QUOTED.findall(s):
                    if not CJK.search(lit):
                        continue
                    if in_source_novel(lit):
                        skipped_orig += 1
                        continue
                    checked += 1
                    for cat, pat in PATTERNS:
                        m = re.search(pat, lit)
                        if not m:
                            continue
                        if allowed(rel, s):
                            break
                        viol.append((rel, i, cat, m.group(0), lit, s))
                        break

    print("=" * 88)
    print("全库「豆包腔 / AI 腔」玩家面文案门禁（判据 35eg）")
    print("=" * 88)
    print("  豁免语料源 %d 部（判据 35gw：多源 ＋ 短引文整串回退）" % _n_src)
    if selftest:
        print("  ⛔ 自试失败 %d 项：" % len(selftest))
        for _why, _t in selftest:
            print("     %s ⇒ %s" % (_why, _t[:60]))
    else:
        print("  · 自试通过：豁免面 %d 阳 / %d 阴 ｜ 机制播报腔 4 阳 / 2 阴"
              % (len(_MS_HIT), len(_MS_MISS)))
    print("  扫描 .rpy %d 个 ｜ 受检文案 %d 条"
          " ｜ 跳过：原作引文 %d / NPC 台词行 %d"
          % (scanned, checked, skipped_orig, skipped_dialog))
    if dead_bad:
        print("  ⛔ 死文件豁免失效（调用点已恢复）%d 处：" % len(dead_bad))
        for rel_d, hits in dead_bad:
            print("     %s ⇒ %s" % (rel_d, ", ".join(hits[:5])))
    if viol:
        print("  ⛔ 命中 %d 处：" % len(viol))
        for rel, ln, cat, w, lit, s in viol:
            print("     [%s] %s:%d  命中「%s」" % (cat, rel, ln, w))
            print("           %s" % s.strip()[:110])
    if not viol and not dead_bad and not selftest:
        print("  ✅ 零命中")
    print()
    return 1 if (viol or dead_bad or selftest) else 0


if __name__ == "__main__":
    sys.exit(main())
