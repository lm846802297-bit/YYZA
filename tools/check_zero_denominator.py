#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""check_zero_denominator.py —— 全库扫「零分母」违规（宪法 C3）

★ 宪法原文（《开发要求》§一 · C3）：
    「**零分母**（正式名：**不暴露计数与缺口**）——⛔ 无 x/N、无「未解锁」、未达成不占位」
    ⛔ 不是数学的「分母为 0」；指的是**玩家面不得出现任何总数／进度／缺口表达**
    （x/N、「共 N …」、「未解锁」、「还剩 n」）。

🔑 判据：只扫**会渲染**的字符串（`text "…"` / `renpy.notify("…")` /
    `textbutton "…"` / `centered "…"`），注释行不计。
    ⇒ 本器**只做正则初筛**，⛔ 最终判定必须人工复核（见下方「已知假阳性」）。

⚠️ 已知假阳性（人工复核时注意）：
    · 「双人**共犯**可行性」——"共"后接"犯"，不是计数（本器已用 `(?<!…共)\s*\d+` 约束）
    · 「（7张·对角线+上三角）」——棋盘**静态结构说明**，非进度
    · 「选择**两条线索**后点击『创建关联』」「请先选择**两个线索**」——**操作参数**
      （"你要选几条来组合"＝动宾结构，⛔ 不是"系统总共给你几条"）⇒ 见 ⑩⑪ 的 `BD` 边界约束
    · 「是所有**没被编号**的人。」——Act4 台词，指**那个人不在编号体系里**（语义），
      ⛔ 不暴露总数/缺口量 ⇒ 故 ⑪ 要求数词＋量词同时在场，⛔ 不收「光秃秃的缺口动词」
    · 反例：静态藏品总数（如「共 10 卡」）**算违规**——它与宪法明令禁止的「共 N 层」同型

🔴 2026-10-16 v3 补（**中文数词漏报面**，判据 35u 同族）：
    宪法 C3 的三个实例形态「x/N」「共 N」「还剩 n」本器 ①–⑨ 都有，但**⑩⑪ 之前全部只认
    阿拉伯数字与插值** ⇒ 中文数词写的总数**整类逃逸**。实例：`pattern_theatre.rpy:532`
    「六字母编号 · **十二张假设** · **一张未被编号**」在活屏上，本器旧 9 条**一条都不命中**。
    ⚠️ 但 v3 首版**判据过宽**（`[一二三四五六七八九十两]+(张|道|个|条)` 无约束）实测**误报 124 处**
    （「一个」「一条」「两个人」等叙事中文全被抓）⇒ 已按 35jg 收窄为**两道约束**：
      ① **对象词**：量词后必须跟系统对象（假设/解答/卡/编号/线索/推论/伪解/结局/层/案/槽）
         —— ⛔ 不是「主力/人/人证」这类世界内实体；
      ② **分句边界 `BD`**：清点短语总独立成短语（起点／空格／间隔号／标点后），
         而「选择两条线索」是**动宾结构**（数词前是「择」）⇒ 边界直接挡掉。
    收窄后实测：全库 345 个 .rpy ⇒ **4 命中 / 3 处**，操作参数类假阳性**归零**。
    ⚠️ 该读数已过时（见下条 v3.1）：3 处中 `pattern_theatre.rpy:532` 当场修；余 2 处经
    主人 2026-10-16 裁定后亦已改文本（`graduation_intro.rpy:7/:10`、`triple_verify.rpy:85`）
    ⇒ **现全库 0 候选**（历史违规原文全部留作阳性对照，⛔ 不得删）。

🔴 2026-10-16 v3.1（**对象词补漏 ＋ 反向护栏**）：
    `triple_verify.rpy:55/:68`「三个槽已满」「三个槽都得填上」在活屏，却因对象词表里
    ⛔ 没有「槽」而**漏报**——说明对象词表本身也可能不全（纯枚举面）。补齐时同步加
    **反向护栏** `(?<!水|浴|沟|贮)槽`：本仓实存「地下贮水槽」「空水槽」「沟槽」
    （`images_bg.rpy:703-713/:890`、`script/d3_amine.rpy:393`）⇒ 无护栏即新误报源。
    ⇒ 判据：**给枚举表加新词，必须同时问「它有没有同形异义搭配」并加护栏＋阴性对照样本**。

📐 **抽取面自述（v3.2 · 让「0 处」永远带限定语）**：
    本器只扫 **4 种字面形态**：`text "…"`／`renpy.notify("…")`／`textbutton "…"`／`centered "…"`。
    ⛔ **已知未覆盖**（已量测，⛔ 不是「没有」）：
      ① **裸台词**——Ren'Py 语句级 `"……"`（不带 `text`/`notify` 前缀）；
      ② **数据字典值**——`"text": "…"`／`"thought"`／`"hint"`／`"reaction"` 等（全库 443 处）；
         `systems/step_reasoning_quiz.rpy:537/:544/:561` 把 `question['thought']`／
         `option['text']` 直接送 screen ⇒ 该类字段**确实渲染到玩家面**。
    实测（只读探针 `.workbuddy/_tmp_cg/probe_render_gap_20261016.py`，2026-10-16）：
    现抽取面命中 1643 行；拓宽到①②后**新增 11 处候选**，经逐条人工判读＝
    **5 处抽取面自身假阳性**（`_*` 探针自检断言／`source_ref` 内部溯源字段／「还差一点」惯用法／
    世界内频率「一天三次」×2）＋ **4 处世界内语义**（案件数、线索条数等剧情事实）＋
    **2 处待裁定**（`script/manor.rpy:2190`「还剩最后一个假设。」＝配音锚定的原作台词 ⇒ 建议豁免；
    `systems/step_reasoning_quiz.rpy:420`「（还差一句。我坐不稳。）」＝同屏正典已写「要三句话」
    ⇒ 无额外信息）⇒ **真违规 0 处**。
    ⇒ 判据（同族 35dd／35dk「零命中先证伪」）：**报「0 处」前必须先量抽取面**——
    「扫了 345 个 .rpy」⛔ 不等于「扫了其中**所有**玩家可见字符串」。故本器运行时固定打印
    抽取面自述（⛔ 不得删）：**本器 0 处 ≠ 全玩家面干净**。

🔴 2026-10-16 v3.3（**宽抽取面 ＋ 三道护栏**：`--wide`）：
    RENDER 之外实测有两大类**同样上屏**的字面量——**裸台词**与**数据字典值**（`"text": …`）：
    `systems/step_reasoning_quiz.rpy:537/:544/:561` 把 `question['thought']`／`option['text']`
    直接送 screen ⇒ ⛔ 「只扫 RENDER」会整类漏。故本器补 `--wide`（人工筛查口径）。
    ⛔ 默认窄扫＝**门禁口径**（0 候选＝绿）**不变**；`--wide` 有候选**不是失败**，须逐条判读。
    四道护栏（与拓宽**同批**落地；判据 35jg／35kr「拓宽前先量它会不会制造噪声」）：
      ① `_` 前缀文件（探针/工具，本仓实存 28 个）整文件跳过；
      ② 内部字段键（`source_ref`／`audit`／`audit_note`／`dev_note`）整条跳过——其值永不进渲染；
      ③ 惯用护栏：`还差` 后接「一点／一些／些／点」不算缺口；
      ④ 纯工具数据表（2026-12-23 QA221）：`data/scene_semantics.rpy` 的 `note` 仅供
         `tools/check_scene_semantics.py` 核验，游戏运行时不引用 ⇒ 宽扫整文件跳过。
    同批两处判据收紧（窄面亦生效，⛔ 今日实测零回归）：
      · ⑦「（N 条）」括号内只认**数字/插值/%-format**（原 `[\w…]+` 误伤「（每天三次）」类中文叙事）；
      · OBJ 的 `案` 加同形异义护栏 `(?!子)`（「两个案子里」＝世界内案件数，⛔ 非系统对象）。
    实测（2026-10-16，现 PATTERNS）：宽面候选 **11 → 3 → 0**（主人 m00974 裁定后）：
      ① `script/epilogue.rpy:1576`「三条线索，谁都没有说谎。」＝世界内事实 ⇒ **登记主导豁免**；
      ② `script/manor.rpy:2190`「还剩最后一个假设。」＝配音已锚定（`makkato_398.ogg`）的
         原作台词，改文本会与语音失配 ⇒ **登记主导豁免**；
      ③ `systems/step_reasoning_quiz.rpy:420`「（还差一句。我坐不稳。）」＝C3 缺口表达 ⇒ **改文案**
         （→「（还没落定。我坐不稳。）」；同屏 :411「要三句话」正典与 :421 reaction 不受影响）。
      ⇒ 豁免须**主人裁定**（⛔ 不可自行加，判据 35ag）；⛔ 改文案只动措辞，不动机制/选项数。
      ⭐ `--wide` 已另作为**独立 `screen` 条目**登记 `tools/checkers.json`（`args: ["--wide"]`）
      ⇒ 完整回归自动跑宽面；`--gate-only` 不跑（沿用筛查器语义）。

🔴 2026-10-16 v3.4（**两处判据口径缺口**——v3.3 落地后盲区自查所得）：
    (i) ⑬ 字符类补「百千两」：原类漏「两」，而 ⑪ 的类里有「两」⇒ 同族口径不一致，
        「还差**两**条线索」曾整条漏报。实测补后全仓 **1 处**（既有的 `step_reasoning_quiz.rpy:420`），零新增。
    (ii) 新增 ⑭「（数字＋量词＋对象词）」（实例形态 `（3 条线索）`）：⑦ 只认「量词**紧贴**右括号」，
        ⑩ 只认中文数词 ⇒ 该形态原**无判据**。实测（宽面全仓）**0 处命中** ⇒ 零回归。
    ⇒ 判据：**给判据补字符类/新形态前，先量「它在现仓命中几处」**——命中为 0 不等于可以不加对照，
      而是说明它今天不制造噪声、可安全落地（同 35jg／35kr；两条均已配阳性＋阴性样本）。

🔑 本器带**阳性对照**（见文件末 `_self_test`）：⛔ 不做对照就无法区分
    「真绿」与「扫描器写坏了」，这是本项目 MEMORY 35u 的硬要求。

用法：
    python tools/check_zero_denominator.py            # 扫描 + 阳性/阴性对照
    python tools/check_zero_denominator.py --no-probe # 跳过对照（快，但结论弱）
    python tools/check_zero_denominator.py --wide       # 宽抽取面筛查（6 形态＋三道护栏）
    python tools/check_zero_denominator.py --wide --no-probe
    #   ⭐ `--wide` 已作为**独立 `screen` 条目**登记 `tools/checkers.json`（`args: ["--wide"]`；
    #      `run_checks.py` 已支持 `entry["args"]`）⇒ **完整回归自动跑宽面**，⛔ 不再靠人记得。
    #      `--gate-only` 不跑它（沿用筛查器语义）；rc=2（对照失效）仍判 FAIL。

⛔ 退出码：0＝零候选 ｜ 1＝有候选（须人工复核）｜ 2＝**异常**（没扫到任何 .rpy，
    或阳性对照抓不到已知违规＝扫描器失效，或阴性对照误报＝判据过宽）——三者都「结论不可信」
    ⚠️ `--wide` 同语义（0＝宽面无候选｜1＝有候选待人工判读｜2＝宽面对照失效）。
"""
import re
import os
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "YYZA/game"

# 会渲染的字符串形态
RENDER = re.compile(
    r'(?:\btext\s+|\brenpy\.notify\(\s*|textbutton\s+|centered\s+)"([^"]*)"'
)

# 零分母违规模式（⛔ 注释行不计；下面逐条附「为何算」与「已知假阳性」）
# 🔴 2026-10-10 v2 修订：v1 **严重漏报**——只抓字面数字（`共 10 卡`），
#    漏掉 **Ren'Py 插值形态**（`[len(X)]` / `{}` / `[func()]`）。
#    实测：v1 报 0 处，v2 报 14 处（其中 8 处确认玩家可见）⇒ 已按 v2 重写。
# ── 中文数词判据的两道收窄约束（2026-10-16 · 见文件头 v3 段）──────────────
# ① 量词后必须跟**系统对象词**：⛔ 不是「主力/人/人证」这类世界内实体
OBJ = r"(假设|解答|解|卡|编号|线索|推论|伪解|结局|层|案(?!子)|(?<!水|浴|沟|贮)槽|假线索|自相矛盾)"
# ② 清点短语必须处**分句边界**：起点／空格／间隔号／标点后
#    ⇒ 「· 十二张假设」命中；「选择两条线索」不命中（数词前是「择」＝动宾结构）

# ── 🔴 2026-10-16 v3.3 · 宽抽取面护栏（判据 35jg／35kr：拓宽前先量噪声，护栏与拓宽同批）──
# ① `_` 前缀文件＝探针/工具（本仓实存 28 个：`_sg_unlock_probe.rpy`／`_mr_probe.rpy`／
#    `_solution_gallery_shot.rpy` …）⇒ ⛔ 不是玩家面。实例：`_sg_unlock_probe.rpy:108`
#    「未解锁不占位：初始态可见条数(%d) == ALWAYS 条数(%d)」是**探针断言消息**。
SKIP_FILE_PREFIXES = ("_",)
# ④ 纯工具数据表：游戏运行时不引用、只给 tools/ 检查器读（QA221 实证：全仓 .rpy 仅定义处出现）。
DEV_ONLY_FILES = ("data/scene_semantics.rpy",)


def is_non_player_file(rel):
    """宽扫文件级护栏：`_` 前缀探针/工具、纯工具数据表 ⇒ 整文件跳过。"""
    rel = rel.replace("\\", "/")
    return rel in DEV_ONLY_FILES or os.path.basename(rel).startswith(SKIP_FILE_PREFIXES)
# ② 内部字段键：其字符串**永不进渲染**（实证：`systems/ai_brain/brain_core.rpy` 只注入
#    `content`／`locked_note`；`brain_knowledge.rpy:352` 的 `source_ref` 是溯源长文，
#    `:37` 的 `audit` 恒为 "OK"）⇒ 宽抽取必须整条跳过，否则溯源文本会被当候选。
#    ⚠️ 新增键前必须先证伪「它不上屏」（同 35jg：枚举表不会自己变全）。
INTERNAL_FIELD_KEYS = ("source_ref", "audit", "audit_note", "dev_note")
BD = r"(?:^|[\s·—－，。；、：:（(「])"

PATTERNS = [
    # ① x/N 斜杠计数（插值形态；如 "消化中：[progress] / [total] 场景"）

    (r"\[\s*[^\]]+\s*\]\s*/\s*\[?\s*[^\]]*\]?", "x/N 斜杠计数（插值）"),
    # ①b2 🔴 2026-10-12 补（v2 **真实漏报形态**）：x/N 斜杠计数（**嵌套插值**）
    #    实例 retro_rebuild.rpy:734「已推翻 [len(persistent.retro_cleared or [])] /
    #    [len(RETRO_FALSIFICATIONS)] 条」——① 的 `[^\]]+` 被内层 `or []` 的右括号**截断**，
    #    导致整条候选**逃逸**（本器当年报 1 处时漏的是**活屏**，⛔ 不是只漏封版组）。
    #    ⇒ 允许一层嵌套方括号重扫。同类漏报必须常驻 PROBE_SAMPLES（判据 35u／35dr）。
    (r"\[[^\[\]]*\[[^\]]*\][^\[\]]*\]\s*/\s*\[", "x/N 斜杠计数（嵌套插值）"),
    # ①b x/N 斜杠计数（str.format 形态；如 "已查看 {}/{}"）
    (r"\{\}\s*/\s*\{\}", "x/N 斜杠计数（format）"),

    # ② 百分比（如 "（[get_falsified_percentage()]%）"）
    (r"\[\s*\w*[Pp]ercent\w*\([^\]]*\)\s*\]|\d+\s*%", "「N%」百分比"),

    # ③ 「共 N …」总数（字面）—— 与宪法明禁的「共 N 层」同型
    # ⚠️ 假阳性防护：要求「共」后**紧跟数字**（⛔ 不误伤「双人共犯可行性」）
    (r"共\s*\[?\s*\d+\s*\]?\s*(道|层|个|项|条|张|题)", "「共 N …」总数"),

    # ③b 「共 [N] …」总数（插值形态；v1 漏）
    (r"共\s*\[\s*[^\]]+\]\s*(道|层|个|项|条|张|题)", "「共 [N] …」总数（插值）"),
    (r"共\s*\[[^\]]+\]\s*[个条]", "「共 [N] …」总数（插值·黏连写法）"),

    # ④ 「未解锁」缺口（宪法点名禁止）
    (r"未解锁|尚未解锁|还没解锁", "「未解锁」缺口"),

    # ⑤ 「还剩 n」缺口
    (r"还剩\s*\[?\s*[\w\[]", "「还剩 n」缺口"),

    # ⑥ 「第 N 道（共 M 道）」—— x/N 的变体
    (r"第\s*\[\s*\w+\s*\]\s*道\s*（\s*共", "「第 N 道（共 M 道）」"),

    # ⑦ 「（N 条）」括号计数（插值形态；v1 漏）
    #    🔴 2026-10-16 v3.3 收紧：原 `[\w\.\(\)\[\]]+` 会把**中文叙事**当计数——
    #    实测误伤「（宫古一天三次）」「（每天三次）」（宽面探针 2 处假阳性）。
    #    ⇒ 括号内只认**数字／插值／%-format**；中文数词形态由 ⑩⑪ 负责（分工不重叠）。
    (r"（\s*(?:\[[^\]]+\]|%[sdif]|\d+)\s*(条|次|个|项)\s*）", "「（N 条）」括号计数"),

    # ⑧ 「已 X / Y」进度计数（插值形态；v1 漏）
    (r"已[^\"]{0,6}[:：]\s*\[[^\]]+\]\s*/\s*\[", "「已 X / Y」进度计数"),

    # ⑨ 🔴 2026-10-11 补（本器**最大盲区**）：x/N 斜杠计数（Python %-format 形态）
    #    实测本器 v1/v2 对 `pattern_theatre.rpy:751`「已揭示 %d/%d」与
    #    `attribution_matrix_player.rpy:51`「已解锁 %s/%s 条关系」两条**真实违规**
    #    都报「0 处」——因为字面量里是 `%d/%d` 而非 `\d+/\d+`，旧 8 条一条都不命中。
    #    ⇒ 「0 处」曾是**没测**，不是**合规**（与 35dd／35dk 同族）。
    (r"%\s*[sdif]\s*/\s*%\s*[sdif]", "x/N 斜杠计数（%-format）"),

    # ⑩ 🔴 2026-10-16 v3 补（**中文数词总数**——本器旧 9 条整类漏报）
    #    实例 pattern_theatre.rpy:532「六字母编号 · 十二张假设 · 一张未被编号」（活屏）
    #    ⛔ 排除不定指前缀（每/哪/某/这/那/另/同/第）⇒ 不误伤「每一张」「那一条」
    #    🔴 2026-10-16 v3.1：OBJ 加「槽」（三件套外的**人工复核新发现**：triple_verify.rpy
    #       :55／:68「三个槽」漏报）＋反向护栏 `(?<!水|浴|沟|贮)`——本仓实存「贮水槽／
    #       空水槽／沟槽」（images_bg.rpy:703-713／:890、d3_amine.rpy:393）⇒ 无护栏会误伤。
    #    ⛔ 排除「一」单独作数词（N≥2 才算"清点总数"；「一」由 ⑪ 的缺口形态管）
    (BD + r"(?<![每哪某这那另同第])[二三四五六七八九十百千两][一二三四五六七八九十]?\s*"
     r"(张|道|个|条|项|种)\s*" + OBJ, "中文数词总数（N≥2＋对象词＋分句边界）"),

    # ⑪ 🔴 2026-10-16 v3 补（**中文数词缺口**：「N 张未被…」＝宪法「还剩 n」同型）
    #    ⛔ 必须"数词＋量词"同时在场 ⇒ 「是所有没被编号的人。」（纯语义）不误报
    #    ⚠️ v3 首版曾单独收「缺口动词＋对象」（`未被编号`）⇒ 实测把上面那句 Act4 台词抓了
    #       ⇒ 已删该形态；代价＝**无数词的裸缺口动词（如「线索还没被找到」）本器不报**（已知漏报面）
    (BD + r"[一二三四五六七八九十百千两\d]\s*(张|个|条|道|项|种)\s*"
     r"(未被|还没|尚未|没被|仍未被)", "中文数词缺口（N 张未被…＋分句边界）"),

    # ⑫ 🔴 2026-10-16 v3 补（**全称量化＋对象词**：「全部线索都齐了」类总数/进度暗示）
    #    ⚠️ 命中即**候选**：须人工判它是"系统进度"还是"世界内语义"。实例 graduation_intro.rpy:7
    (BD + r"全部\s*" + OBJ, "「全部 X」全称总数"),

    # ⑬ 🔴 2026-10-16 v3 补（**「还差 N」缺口**——宪法「还剩 n」的近义形态）
    #    实例 triple_verify.rpy:85「还差一句——这一层你还坐不上去。」
    #    🔴 2026-10-16 v3.3 加**惯用护栏**：`还差一点／一些／些／点` 是模糊惯用法，
    #    ⛔ 不暴露任何总数/缺口（实例 clue_combinations.rpy:20「还差一点就能对上」）。
    (r"还差\s*(?!(?:一点|一些|些|点))[一二三四五六七八九十百千两\d]", "「还差 N」缺口"),
    #    🔴 2026-10-16 v3.4：字符类补「百千两」——原类漏「两」，而 ⑪ 的类里**有「两」**
    #      ⇒ 同族判据口径不一致（「还差两条线索」曾漏报）。实测补后全仓 **1 处**
    #      （＝既有候选 step_reasoning_quiz.rpy:420），⛔ 零新增噪声。

    # ⑭ 🔴 2026-10-16 v3.4 补（**括号内数字计数＋对象词**——⑦ 只管「量词紧贴右括号」）
    #    实例形态 `（3 条线索）`：⑦ 要求 `条` 后紧跟 `）` ⇒ 漏；⑩ 只认中文数词 ⇒ 亦漏。
    #    实测（宽面全仓）**0 处命中** ⇒ 零回归；⛔ 但须配对照（见 PROBE/NEGATIVE_SAMPLES）。
    (r"（\s*\d+\s*(?:张|道|个|条|项|种)\s*" + OBJ, "「（N 数量+对象）」括号计数"),

    # ⑮ 🔴 2026-10-30 补（**「还有 N 条／N 格」剩余量**——旧 14 条整类漏报）
    #    为什么补：本轮查 tips_archive 的死内容时顺带发现两处**活屏**真违规——
    #      · `systems/archive_library.rpy:243`「……还有 %d 条结果」
    #      · `systems/layer_closure_report.rpy:225`「（还有 [len(_unfilled)] 格没写…）」
    #    两条都**明文给出剩余数量**＝宪法「还剩 n」同型，但 ⑬ 只认「还差」，
    #    ⑤ 只认「还剩」⇒「还有」这个最常用的说法整个落在缝里。
    #
    #    ⚠️ 护栏（必须先做主谓分析，否则全是假阳性）：
    #      · 必须「还有」后**紧跟数字／插值／%-format**，且再跟**量词**；
    #        ⇒ 叙事句「还有一些路，没有走到尽头。」「还有你没看见的那一条。」
    #          「（还有反证没亮出来——再撞一次。）」全部**不命中**（已入阴性对照）。
    #      · 量词表含「格／页／处／行／字」等**界面单位**——这类才是"数缺口"的主力。
    (r"还有\s*(?:\[\s*[^\]]+\s*\]|%[sdif]|\d+)\s*"
     r"(?:条|格|个|项|处|页|行|字|张|道|种)", "「还有 N …」剩余量"),
]

# 阳性对照样本（必须能被 PATTERNS 抓到，否则说明扫描器坏了 —— MEMORY 35u）
PROBE_SAMPLES = [
    'text "密室排查 · 第[node] 道（共 [len(X)] 道）"',
    'text "消化中：[progress] / [total] 场景"',
    'text "共 10 卡，每一张都是假设。"',
    'text "已推翻：[get_falsified_count()] / [get_total_falsifiable()] 条伪推论（[get_falsified_percentage()]%）"',
    'text "—— 你写过的（[private_notes_count()] 条）——"',
    'text "已查看 {}/{}"',
    'renpy.notify("还有 3 条未解锁")',
    # 🔴 2026-10-11 补：以下两条是**本器曾真实漏报的历史违规原文**，必须常驻阳性对照
    #    （它们曾让本器报出「0 处」的假绿结论 ⇒ 只要它们在，第 ⑨ 条就不敢失效）
    'text "点击左侧节点，揭示你的排除推理（已揭示 %d/%d）"',
    'text "已解锁 %s/%s 条关系｜来源周目：%s"',
    # 🔴 2026-10-12 补：本器 ① 对**嵌套方括号插值**（`[len(x or [])] / [len(Y)]`）整条漏报，
    #    漏的是**活屏** retro_rebuild.rpy:734（入口 d0:341／d1_arrival:56）⇒ 由第 ①b2 条兜住，
    #    此条必须常驻，防「修好了但又改回去」与「模式再次退化」。
    'text "已推翻 [len(persistent.retro_cleared or [])] / [len(RETRO_FALSIFICATIONS)] 条"',
    # 🔴 2026-10-16 v3 补：**中文数词**面的历史违规原文（⑩⑪ 专治）。
    #    此条＝ pattern_theatre.rpy:532 **修复前**的原文，必须常驻（同 35dr 精神：
    #    修好的历史违规要留在对照里，防"模式再次退化"与"改回去了"）。
    'text "六字母编号 · 十二张假设 · 一张未被编号"',
    # ⑫⑬ 的历史违规原文（本器 v3 首扫才暴露）——🔴 2026-10-16 主人裁定后**已修**：
    #    graduation_intro.rpy:7/:10、triple_verify.rpy:85 均改文本（备查
    #    `.bak_c3_ceremony`／`.bak_c3_slots`）⇒ 样本常驻，防「模式再次退化／改回去」。
    'text "—— 全部线索都齐了 ——"',
    # 🔴 2026-10-16 v3.1 补：证明 OBJ 新支「槽」有效（历史违规原文＝修复前的 :68 同型）
    'text "三个槽都得填上。"',
    'text "还差一句——这一层你还坐不上去。"',
    # 🔴 2026-10-16 v3.4：两条**新判据面**的阳性样本（⑬ 补「两」／新增 ⑭）
    'text "还差两条线索。"',
    'text "（3 条线索）"',
    # 🔴 2026-10-30 补：⑮「还有 N 条／N 格」面。此两条＝本轮修补前的**活屏原文**
    #    （archive_library.rpy:243、layer_closure_report.rpy:225），常驻防模式退化。
    'text "……还有 %d 条结果"',
    'text "（还有 [len(_unfilled)] 格没写——先把你此刻的想法填完）"',
]

# 🔴 2026-10-16 v3 补 · **阴性对照**（差分测试的另一半；判据 35u／35jg）
#    ⛔ 只做阳性对照，不知道判据有没有**过宽**——v3 首版就是靠这批样本才量出 124 处误报。
#    ⇒ 每一条都必须**不被任何 PATTERNS 命中**；命中即说明收窄失效（`main` 返回 2）。
#    ·前 5 条＝中文叙事里的"假计数"（操作参数／世界内实体／纯语义缺口／不定指「每」）
#    ·后 2 条＝文件头已登记的既有假阳性（共犯／静态结构），一并纳入回归网
NEGATIVE_SAMPLES = [
    'text "选择两条线索后点击「创建关联」"',          # 操作参数（动宾结构）
    'text "请先选择两个线索"',                        # 操作参数（动宾结构）
    'text "两个主力，再加一个宫古打配合"',            # 世界内实体（非系统对象词）
    'text "是所有没被编号的人。"',                    # Act4 语义（无数词＋量词的裸缺口动词）
    'text "每一张，都是侦探在书页上排除的假设。"',    # 不定指「每」不误伤（:566 已修原文）
    'text "地窖里两个水槽都见底了。"',              # 🔴 v3.1：反向护栏（水槽≠系统槽位）
    'text "双人共犯可行性"',                          # 既有假阳性（"共"后非数字）
    'text "（7张·对角线+上三角）"',                  # 既有假阳性（静态结构说明）
    # 🔴 2026-10-16 v3.4：⑭ 的阴性样本——**同形但对象词非系统对象**（宫古＝世界内实体）
    'text "（2 个宫古在前院）"',
    # 🔴 2026-10-30：⑮ 的阴性样本——都是"还有"，但**不带数量**，属叙事/模糊措辞。
    #    ⑮ 若不与量词联合判定，这四条全会是假阳性（实测：加量词约束后 4/4 不命中）。
    'text "还有一些路，没有走到尽头。"',          # 叙事（ending_gallery.rpy:114 原文）
    'text "还有你没看见的那一条。"',               # 叙事（e6_reasoning_receipt.rpy:325 原文）
    'text "（还有反证没亮出来——再撞一次。）"',    # 叙事（hypothesis_ui.rpy:1033 原文）
    'text "他的东西还有更多说不清。"',             # 「更多」不是数字
]



# ── 🔴 2026-10-16 v3.3 · 宽抽取面（`--wide`）──────────────────────────────────
# 为什么需要：RENDER 只覆盖 4 种字面形态，而**裸台词**与**数据字典值**同样上屏
#   （`systems/step_reasoning_quiz.rpy:537/:544/:561` 把 `question['thought']`／
#   `option['text']` 直接送 screen）⇒ 只扫 RENDER 时本器的「0 处」⛔ 不等于玩家面干净。
# ⛔ 为什么默认不宽扫：宽扫未过护栏时噪声高——2026-10-16 实测在现 PATTERNS 下新增 11 处，
#   其中 5 处是**抽取面自身假阳性**（`_*` 探针断言／`source_ref` 溯源长文／「还差一点」惯用法／
#   「一天三次」×2）。三道护栏落地后 **11 → 3**（余 3 处＝已判读的世界内语义／待裁定豁免项）。
# 口径分离：默认窄扫＝门禁口径（0 候选＝绿）；`--wide`＝人工筛查口径（有候选＝待判，⛔ 不是失败）。
WIDE_PATTERNS = [
    ("dict-value", re.compile(r'"([a-z_]{2,})"\s*:\s*"([^"]*)"')),
    ("bare-dialogue", re.compile(r'^\s*(?:[A-Za-z_][\w\.]*\s+)?"([^"]*)"\s*,?\s*$')),
]


def extract_wide(line):
    """返回该行**全部玩家可见字面量** [(tag, literal)]；tag ∈ render／bare-dialogue／dict-value。

    ⛔ 与窄扫保持可比：某行一旦被 RENDER 命中，不再重复计入另两类（口径同 2026-10-16 测量探针）。
    护栏②在此生效：数据字典值的键若属 `INTERNAL_FIELD_KEYS` ⇒ 整条跳过。
    """
    hits = [("render", m.group(1)) for m in RENDER.finditer(line)]
    if hits:
        return hits
    out = []
    for tag, rx in WIDE_PATTERNS:
        m = rx.search(line)
        if not m:
            continue
        if tag == "dict-value":
            if m.group(1) in INTERNAL_FIELD_KEYS:
                continue
            out.append((tag, m.group(2)))
        else:
            out.append((tag, m.group(1)))
    return out


def _wide_scan(items):
    """items:[(filename, line)] ⇒ 宽口径候选 [(kind, lit)]；护栏①（文件级）在此生效。"""
    out = []
    for fname, line in items:
        if is_non_player_file(fname):                   # ①/④ 探针、工具与纯工具数据表跳过
            continue
        if line.strip().startswith("#"):
            continue
        for _tag, lit in extract_wide(line):
            for pat, kind in PATTERNS:
                if re.search(pat, lit):
                    out.append((kind, lit))
                    break
    return out


# 宽面阳性对照：必须能被抓到（⛔ 抓不到＝宽抽取失效）
# ⚠️ 文件名⛔ 不得带 `_` 前缀——那会被护栏①整文件跳过，阳性对照会「自己消失」
#    （2026-10-16 实测事故：样本写成 `_quiz.rpy` ⇒ `--wide` 误报「宽抽取失效」rc=2）。
#    ⇒ 判据：**对照样本必须走在被测代码的合法路径上**，⛔ 不能用护栏会挡掉的形态做阳性样本。
WIDE_PROBE_SAMPLES = [
    ("quiz.rpy", '"thought": "（还差一句。我坐不稳。）"'),
    ("quiz.rpy", '"hint": "（还有 3 条未解锁）"'),
    ("epilogue.rpy", '    "—— 全部线索都齐了 ——"'),
]

# 宽面阴性对照：⛔ 一条都不得命中（命中＝护栏失效）——每条对应一道护栏/一处收紧
WIDE_NEGATIVE_SAMPLES = [
    ("_sg_unlock_probe.rpy", '_chk("未解锁不占位：初始态可见条数(%d) == ALWAYS 条数(%d)")'),  # ①
    ("brain_knowledge.rpy", '"source_ref": "原作 L4691（赤裸浴室）／L4703（头身同处首次）"'),  # ②
    ("clue_combinations.rpy", '"text": "还差一点就能对上……再想想？"'),                       # ③
    ("reasoning_chains.rpy", '"text": "前提2：储藏室每天十二点必有人来（宫古一天三次）"'),      # ⑦收紧
    ("reasoning_chains.rpy", '"text": "A1: S → 必定被发现（每天三次）"'),                      # ⑦收紧
    ("reasoning_chains.rpy", '"text": "两个案子里，头的数量对不上"'),                          # OBJ 案(?!子)
    ("data/scene_semantics.rpy", '"note": "点击后上屏地面血迹特写（铺石血泊＋向外拖拽条痕，血色 2.51%）"'),  # ④ QA221
]


def wide_test():
    """宽面双对照：返回 (caught, bad)。caught 空＝宽抽取失效；bad 非空＝护栏失效。"""
    return _wide_scan(WIDE_PROBE_SAMPLES), _wide_scan(WIDE_NEGATIVE_SAMPLES)


def self_test():
    """阳性对照：确认 PATTERNS 能抓到已知违规。"""
    caught = []
    for s in PROBE_SAMPLES:
        m = RENDER.search(s)
        if not m:
            continue
        for pat, kind in PATTERNS:
            if re.search(pat, m.group(1)):
                caught.append(kind)
                break
    return caught


def negative_test():
    """🔴 2026-10-16 v3 补 · 阴性对照：确认收窄后的判据**不过宽**。

    返回被误伤的样本列表（空＝全部干净）。⛔ 任何一条命中 ⇒ 判据过宽，结论不可信。
    """
    bad = []
    for s in NEGATIVE_SAMPLES:
        m = RENDER.search(s)
        if not m:
            # 样本本身写坏了（RENDER 抓不到）⇒ 也算异常
            bad.append((s, "⛔ RENDER 抓不到该样本（样本失效）"))
            continue
        for pat, kind in PATTERNS:
            if re.search(pat, m.group(1)):
                bad.append((s, kind))
                break
    return bad


# ── 豁免登记（2026-10-10 · 主人裁定）────────────────────────────────────────
# 🔑 判据（MEMORY 35ag）：看它暴露的是**系统进度**还是**世界内属性／玩家自身产出**。
# ⛔ 登记门槛：**须有主人裁定**，且写明依据；⛔ 不可自行豁免。
# ⚠️ 豁免项**仍会打印**（附依据），⛔ 不静默忽略 —— 这样豁免是可审计的。
EXEMPT = {
    # 手帐翻页指示：页码＝纸质手帐的**世界内物理属性**，
    #   玩家看到「3 / 7」知道的是"我这本手帐有 7 页"，⛔ 不是"游戏还有几页没解锁"。
    #   页数由**玩家已收集的线索量**决定，不构成系统进度暴露。
    #   裁定：2026-10-10 主人（§350 三点裁定研究报告 · 裁定点 2）⇒ 豁免。
    #   ⚠️ 2026-10-11 订正：原登记行号 1999 已失效（豁免名存实亡、候选被误报）——
    #      该页码行随本文件增删漂到 2061。⛔ 行号型豁免必须随改随核，
    #      否则「已登记豁免」变成空话（同族 35dr「报 0 处 ≠ 合规」）。
    #   🔴 2026-10-12 再漂（2061→2094）＝行号型豁免**天生不可靠**⇒ 改用**内容签名**
    #      （键值为 str 时按「渲染串精确匹配」，不再依赖行号，文件怎么增删都不失效）。
    ("systems/notebook_3d.rpy", " [_idx + 1] / [_n] "):
        "手帐页码＝世界内物理属性（纸质手帐有几页），⛔ 非系统进度；"
        "主人 2026-10-10 裁定豁免（见 docs/03_质检与审计/三点裁定研究报告_20261010.md 裁定点 2）"
        "；2026-10-12 由行号型改内容签名型（同文件曾两度漂移 1999→2061→2094）",

    # 已封版组的 x/N 计数：该屏**已零可达**（入口已于 2026-10-10 撤下，
    #   `toolbox_menu.rpy` 原 ShowTransient("retro_rebuild_screen") 已注释）。
    #   ⛔ 封版存档保留原貌，不修；但若将来恢复，⛔ 必先修此处（已在文件横幅注明）。
    ("systems/retro_rebuild.rpy", 275):
        "已封版早期原型（零可达，入口 2026-10-10 已撤）；存档保留原貌。"
        "⚠️ 若恢复该组，⛔ 必先修此 x/N 计数与 :270 进度条（见 retro_rebuild.rpy 封版横幅）",

    # ── 2026-10-16 主人 m00974 裁定：宽面候选「前两处」登记豁免 ────────────────
    # 判据 35ag：看它暴露的是**系统进度/缺口**还是**世界内属性/玩家自身产出**。
    ("script/epilogue.rpy", "三条线索，谁都没有说谎。"):
        "世界内事实：该幕是玩家线索已收集后的回想，手上确有此三条 ⇒ 不构成系统进度/缺口暴露。"
        "主人 2026-10-16 裁定豁免（m00974；判读表见看板 §五百八十二 之后补记）",
    ("script/manor.rpy", "还剩最后一个假设。"):
        "L6 密室庄原作台词听写，且**配音已锚定**（audio/voice/makkato/makkato_398.ogg）"
        "⇒ 改文本会与语音失配；「最后一个假设」指叙述对象（假设链）而非系统进度。"
        "主人 2026-10-16 裁定豁免（m00974）",
}


def _exempt_reason(rel, i, line):
    """命中豁免登记则返回依据，否则 None（⛔ 豁免不静默忽略：调用方仍须打印）。"""
    for (epath, eline), reason in EXEMPT.items():
        if rel.replace("\\", "/") != epath:
            continue
        if isinstance(eline, int):
            if i == eline:
                return reason
        elif eline in line:                 # 内容签名型（不随行号漂移）
            return reason
    return None


# ────────────────────────────────────────────────────────────────────────────
# 🔴 2026-10-30 新增：裸台词抽取面（补本器自述的「⛔ 未覆盖：裸台词」）
# ----------------------------------------------------------------------------
# 背景：RENDER 只认 text/notify/textbutton/centered 四种显式形态，
#   台词（`kazuki "..."` / `"（旁白）"`）整块不在抽取面内。
# 实测规模：排除探针/测试/dev-bench/括号续行后，**15016 行**玩家可见台词。
#
# 🔴 关键设计：台词 ⛔ 不能沿用 UI 的宽 PATTERNS。
#   实测把 PATTERNS 直接套在台词上 ⇒ 2 处命中，**2 处全是假阳性**：
#     · epilogue.rpy「三条线索，谁都没有说谎。」＝角色在总结，不是系统进度
#     · manor.rpy「还剩最后一个假设。」＝麦卡托台词（且已锚定配音 makkato_398.ogg）
#   两句都已由主人 2026-10-16 裁定豁免（m00974）。
#   原因：UI 文里的「还剩 3 条」是要**暴露计数**；台词里的「还剩最后一个假设」
#   是**世界内的人在说话** ⇒ 性质不同。
#
# ⇒ 台词专用窄表：只收**玩家在世界内绝不可能说出口**的系统腔词。
#   实测：15016 行台词，窄表命中 **0 处**（阳性对照：注入「已解锁 3 条」⇒ 立抓 1 处）。
# ────────────────────────────────────────────────────────────────────────────
SPEECH = re.compile(r'^\s*(?:[A-Za-z_][\w.]*\s+)?"((?:[^"\\]|\\.)*)"\s*$')

# 台词里绝不出现的系统腔（⛔ 别把「还剩/还差/共 N」这类加进来——它们在台词里是正常叙述）
SPEECH_TABOO = [
    "已解锁", "未解锁", "完成度", "收集度", "收集进度", "游戏进度",
    "存档点", "自动存档", "系统提示", "系统消息", "恭喜解锁", "解锁条件",
    "任务完成", "主线任务", "支线任务", "好感度", "经验值", "等级提升",
]

# 台词抽取面要排除的行前缀（Python/屏语法，不是台词）
_SPEECH_SKIP_PREFIX = (
    "return ", "$", "if ", "elif ", "else", "while ", "for ", "menu:",
    "label ", "call ", "jump ", "python", "init ", "define ", "default ",
    "screen ", "transform ", "style ", "image ", "show ", "scene ", "play ",
    "stop ", "pause ", "with ", "add ", "use ", "frame", "vbox", "hbox",
    "button", "textbutton", "imagemap", "viewport", "grid", "fixed", "window",
    "bar ", "timer ", "key ", "input", "null", "xalign", "yalign", "xsize",
    "ysize", "padding", "spacing", "background", "action", "at ", "as ",
    "text ", "textbutton ", "centered ", "renpy.notify",
)
_FAKE_SPEAKERS = {"description", "assert", "print"}
_PATH_LIT = re.compile(r'^[\w\-./]+\.[\w]{2,5}$')
_DEV_LABEL = re.compile(r'^(cg_bench|.*_demo|.*_probe|.*_bench)')


def scan_speech(rel, lines):
    """在裸台词抽取面上找系统腔。返回 [(行号, 命中词, 原文)]。

    ⛔ 排除：探针/测试文件、dev-bench label、括号续行（Python 数据结构）、
       纯路径串、无中文串、非台词前缀。
    """
    base = os.path.basename(rel)
    if base.startswith("_") or base.startswith("tests_"):
        return []
    out = []
    depth = 0
    in_dev = False
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if s.startswith("label "):
            nm = s[6:].split("(")[0].rstrip(":").strip()
            in_dev = bool(_DEV_LABEL.match(nm))
        if not s.startswith("#") and depth == 0 and not in_dev:
            ok = not s.startswith(_SPEECH_SKIP_PREFIX)
            m = SPEECH.match(s) if ok else None
            if m:
                spk = None
                mm = re.match(r'^\s*([A-Za-z_][\w.]*)\s+"', s)
                if mm:
                    spk = mm.group(1)
                if spk not in _FAKE_SPEAKERS:
                    t = m.group(1)
                    if (len(t) >= 2 and not _PATH_LIT.match(t)
                            and re.search(r"[\u4e00-\u9fff]", t)):
                        for w in SPEECH_TABOO:
                            if w in t:
                                out.append((i, w, t[:70]))
                                break
        depth += s.count("(") - s.count(")")
        if depth < 0:
            depth = 0
    return out


def main():
    files = sorted(GAME.rglob("*.rpy"))      # ⛔ rglob 真递归（MEMORY 35t）
    if not files:
        print("❌ 未扫到任何 .rpy —— 这不是「合规」，是「没查」（MEMORY 35t）")
        return 2

    rows = []
    exempt = []
    for p in files:
        try:
            s = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        rel = str(p.relative_to(GAME))
        for i, line in enumerate(s.splitlines(), 1):
            if line.strip().startswith("#"):
                continue                      # 注释不算玩家面
            for m in RENDER.finditer(line):
                lit = m.group(1)
                for pat, kind in PATTERNS:
                    if re.search(pat, lit):
                        # ── 豁免登记（⛔ 不静默忽略：仍打印，但标注依据）──
                        why = _exempt_reason(rel, i, line)
                        if why:
                            exempt.append((p, i, kind, lit[:78], why))
                        else:
                            rows.append((p, i, kind, lit[:78]))
                        break

            # ── 2026-10-30：裸台词抽取面（台词专用窄表，⛔ 不套 UI 宽表）──
            for _i, _w, _t in scan_speech(rel, s.splitlines()):
                rows.append((p, _i, "台词系统腔（" + _w + "）", _t))

    print("扫过 %d 个 .rpy（rglob 真递归）" % len(files))
    print("=" * 86)
    print("零分母候选（玩家面计数/缺口表达）：%d 处" % len(rows))
    print("=" * 86)
    print("抽取面：① text／notify／textbutton／centered（4 种字面形态，套 PATTERNS）")
    print("        ② 裸台词（`char \"...\"` / `\"（旁白）\"`，2026-10-30 新增，"
          "套**台词专用窄表** %d 词，⛔ 不套上方宽表）" % len(SPEECH_TABOO))
    print("        ｜⛔ 仍未覆盖：数据字典值（`'text': ...`）、"
          "`[变量]` 拼接后的最终文本")
    print("        ⇒ 本器「0 处」≠ 玩家面全部干净（判据：先量抽取面，同族 35dd/35dk）")
    if not rows:
        print("  ✅ 无可渲染文本中的计数/缺口表达")
    else:
        for p, i, kind, lit in rows:
            print("  ⚠️  [%s] %s:%d" % (kind, p.relative_to(GAME), i))
            print("         %s" % lit)
        print("\n  ⚠️ 以上为**正则初筛**，⛔ 须逐条人工复核（参见文件头「已知假阳性」）。")

    if exempt:
        print()
        print("─" * 86)
        print("已登记豁免：%d 处（⛔ 非忽略——附依据，须主人裁定后方可登记）" % len(exempt))
        print("─" * 86)
        for p, i, kind, lit, why in exempt:
            print("  ⚪ [%s] %s:%d" % (kind, p.relative_to(GAME), i))
            print("         %s" % lit)
            print("         依据：%s" % why)

    # ── 阳性对照（MEMORY 35u：不做对照就不能信"✅"）──
    if "--no-probe" not in sys.argv:
        caught = self_test()
        print("\n" + "─" * 86)
        if caught:
            print("阳性对照: ✅ 能抓到已知违规形态 %s" % caught)
            print("          ⇒ 上面的结论可信")
        else:
            print("阳性对照: 🔴 抓不到任何已知违规 ⇒ **扫描器已失效，结论不可信！**")
            return 2
        # ── 阴性对照（2026-10-16 v3：⛔ 只验"抓得到"不验"不乱抓"＝判据可能过宽）──
        bad = negative_test()
        if bad:
            print("阴性对照: 🔴 判据**过宽**——下列叙事中文被误报：")
            for s, kind in bad:
                print("          · [%s] %s" % (kind, s))
            print("          ⇒ 判据收窄失效，本次候选列表不可信（同 35jg：假阳性必须收窄而非豁免）")
            return 2
        print("阴性对照: ✅ %d 条叙事中文（不定指/动宾结构/裸缺口动词）全部未被误报"
              % len(NEGATIVE_SAMPLES))
    return 1 if rows else 0


def main_wide():
    """宽抽取面筛查（`--wide`）：6 种形态（RENDER 4 ＋ 裸台词 ＋ 数据字典值）＋ 四道护栏。

    ⛔ 与门禁口径分开：本模式作为独立 screen 条目登记（`args: ["--wide"]`；`--gate-only` 不跑），
    定位＝「C3 全玩家面人工筛查器」。候选**不是失败**，须逐条人工判读（世界内语义≠系统进度）。
    """
    files = sorted(GAME.rglob("*.rpy"))
    if not files:
        print("❌ 未扫到任何 .rpy —— 这不是「合规」，是「没查」（MEMORY 35t）")
        return 2
    def _rel(q):
        return str(q.relative_to(GAME)).replace("\\", "/")
    skipped = [q for q in files if is_non_player_file(_rel(q))]
    files = [q for q in files if not is_non_player_file(_rel(q))]
    rows, exempt = [], []
    for q in files:
        try:
            s = q.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        rel = _rel(q)
        for i, line in enumerate(s.splitlines(), 1):
            if line.strip().startswith("#"):
                continue
            for tag, lit in extract_wide(line):
                for pat, kind in PATTERNS:
                    if re.search(pat, lit):
                        why = _exempt_reason(rel, i, line)
                        if why:
                            exempt.append((tag, q, i, kind, lit[:70], why))
                        else:
                            rows.append((tag, q, i, kind, lit[:70]))
                        break

    skipped_under = [q for q in skipped if q.name.startswith(SKIP_FILE_PREFIXES)]
    skipped_dev = [q for q in skipped if not q.name.startswith(SKIP_FILE_PREFIXES)]
    print("宽抽取面扫过 %d 个 .rpy（RENDER 4 形态 ＋ 裸台词 ＋ 数据字典值）" % len(files))
    print("⛔ 已跳过非玩家面文件 %d 个（探针/工具 %d ＋ 审计专用数据表 %d）：%s%s"
          % (len(skipped), len(skipped_under), len(skipped_dev),
             "、".join(x.name for x in skipped[:4]), "…" if len(skipped) > 4 else ""))
    print("=" * 86)
    print("宽面候选（⛔ 筛选用口径，不是门禁）：%d 处" % len(rows))
    print("=" * 86)
    if not rows:
        print("  ✅ 宽面亦无候选")
    for tag, q, i, kind, lit in rows:
        print("  ⚠️ [%s | %s] %s:%d" % (tag, kind, q.relative_to(GAME), i))
        print("         %s" % lit)
    if rows:
        print("\n  ⚠️ 宽面候选**不是失败**：⛔ 须逐条判「系统进度」还是「世界内语义」"
              "（判据 35ag；实例：案件数／线索条数＝世界内事实）。")

    if exempt:
        print()
        print("─" * 86)
        print("已登记豁免：%d 处" % len(exempt))
        print("─" * 86)
        for tag, q, i, kind, lit, why in exempt:
            print("  ⚪ [%s | %s] %s:%d" % (tag, kind, q.relative_to(GAME), i))
            print("         依据：%s" % why)

    if "--no-probe" not in sys.argv:
        caught, bad = wide_test()
        print("\n" + "─" * 86)
        if not caught:
            print("宽面阳性对照: 🔴 抓不到任何已知违规 ⇒ **宽抽取已失效，结论不可信！**")
            return 2
        print("宽面阳性对照: ✅ 抓到 %d 种形态（含裸台词／字典值两类形态）" % len(caught))
        if bad:
            print("宽面阴性对照: 🔴 **护栏失效**——下列噪声未被挡住：")
            for kind, lit in bad:
                print("          · [%s] %s" % (kind, lit))
            print("          ⇒ 拓宽前先修护栏（同 35jg：假阳性必须收窄，⛔ 不是加进豁免）")
            return 2
        print("宽面阴性对照: ✅ %d 条噪声（探针自检／内部字段／惯用法／世界内频率）全部被挡住"
              % len(WIDE_NEGATIVE_SAMPLES))
    return 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main_wide() if "--wide" in sys.argv else main())
