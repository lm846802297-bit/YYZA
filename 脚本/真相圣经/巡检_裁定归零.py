#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《有翼之暗》真相圣经 —— 裁定归零巡检脚本
用法: python3 巡检_裁定归零.py [文档路径]
默认路径: 与本脚本同目录的「有翼之暗_真相圣经_开发版.md」

退出码: 0=全清 / 1=有残留 / 2=运行故障(路径缺失/不可读)
          —— 2026-09-19 C14 扩域修复：运行故障不再静默跳过。

每条裁定配一组"应归零的旧关键词"。命中即疑似残留。
合法命中：命中行属于"更正说明自身"（即该行同时含 NEW 标记或日期标记）。

关键词两种写法:
  · 裸串         —— 子串匹配（原行为）
  · "re:<正则>"  —— 正则匹配（2026-09-19 加，用于收窄易误报的宽短语，如 C01）

跨文件扩域（2026-09-19 加）: 除真相圣经内部 C/D 规则外，另按 F 系列规则扫描
  代码／信息投放表／美术执行单／CG 包提示词／重写草案，
  把 story-fact 层的归因残留（H15 自刎/救赎、花边帽、缎带、拉丁十字）纳入归零。
  规则分类与关键词见 docs/03_质检与审计/裁定归零_扩域规则与关键词映射_20260919.md
"""
import sys, re, os, glob

# ---- 路径基线（2026-09-19 修复：原硬编码 /data/workspace/… 在 Windows 下永不解析）----
HERE    = os.path.dirname(os.path.abspath(__file__))      # 脚本/真相圣经
SCRIPTS = os.path.dirname(HERE)                           # 脚本
ROOT    = os.path.dirname(SCRIPTS)                        # 项目根（含 YYZA/ design/ outputs/）

DOC    = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '有翼之暗_真相圣经_开发版.md')
MATRIX = os.path.join(SCRIPTS, '嫌疑人矩阵', '有翼之暗_嫌疑人矩阵_设计稿.md')

# 运行故障登记（路径缺失/文件不可读）→ 退出码 2，不再静默跳过
FAULTS = []


def kw_hit(kw, line):
    """裸串＝子串匹配；'re:' 前缀＝正则匹配。"""
    if kw.startswith('re:'):
        return re.search(kw[3:], line) is not None
    return kw in line


def kw_match_at(kw, line):
    """返回命中串在 line 内的起点索引（未命中返 -1）。
    供「负向语境」「rpy 注释降级」两种精化判定用（2026-09-19 Q-13）。"""
    if kw.startswith('re:'):
        m = re.search(kw[3:], line)
        return m.start() if m else -1
    return line.find(kw)

# (编号, 裁定摘要, [应归零的旧关键词], 备注)
RULES = [
 ("C01","L5 挂科单元应为 U-1/U-7（非 U-5）",
   ["re:(L5 挂科|挂科处).{0,20}U-5", "re:挂科.{0,10}同 U-5",
    "U-5／U-7", "U-5/U-7", "挂科处①（案发时他在京都"],
   "16.1 裁定；2026-09-19 收窄：原裸串『同 U-5』误命中母题交叉引用（映射稿 §五，误报已于本轮消除）"),
 ("C02","香月 U-1 在京都（非在场）",
   ["香月** | M／=／执行 | ✅", "无 alibi | ✅ **可行**"], "16.2 硬约束；⚠️ 仅 U-1 语境（U-5 香月 ✅ 合法）"),
 ("C03","宫古＝定时装置（非共谋者）",
   ["证证证", "宫古是共犯", "宫古＝受益者"], "走 C 裁定"),
 ("C04","F1-a/b/c 已撤回（路径④不成立）",
   ["F1-a/b/c（角色四分）", "香月＝叙述者｜日纱位＝设计者｜夕颜＝执行者｜宫古＝受益者"], "违反岗位检验"),
 ("C05","二信「同时寄出」归属 L3（非 L4）",
   ["L4 推断", "L4 推断为几乎同时寄出"], "L7896＝木更津第九章"),
 ("C06","L2＝第七章（非第八章）",
   ["N2（**第八章", "L2（第八章"], "22.8 更正"),
 ("C07","无 N5／N6，只有 N5′／N6′",
   ["N1–N6", "N5 门槛", "N5 没有选项", "### G.6 N6 ", "抵达 N6 后", "N6 触发", "N6 的设计原则", "N6 是否统计", "N5 新增说明"], "D.2 更正"),
 ("C08","L3＝42 步（比拟 23＋密室 19，非 22）",
   ["L3（22步", "L3（**22", "L3 22步", "**22** | N3", "83 步", "L3 22／", "L3 比拟杀人 | **22**"], "H.0.4b 新建"),
 ("C09","雾绘/夕颜结识在第 1 天＝第三章（非第 2 天）",
   ["第四章雾绘登场", "第 2 天**…结识夕颜"], "§1.2 0.1 更正"),
 ("C10","香月仅'表明近日将结婚'（婚礼未发生）",
   ["香月与夕颜结婚", "后与夕颜结婚"], "L8576 只到'将要'"),
 ("C11","LP 无 A／B 面标注",
   ["B 面＝", "B 面德沃夏克", "A 面舒伯特"], "原作无此标注"),
 ("C12","箭眼无'数厘米'尺寸",
   ["箭眼**仅数厘米", "数厘米见方"], "原作无尺寸"),
 ("C13","二信是'同时送到'（非'寄出'）",
   ["二信**同时寄出", "两封信**同时寄出"], "L1953＝送到"),
 ("C14","H15 自刎＝L3 结论（非现象）",
   ["雾绘自刎", "自刎＝"], "L8186/8188；⚠️ 合法例外：已带『自刎＝L3 结论』注者"),
 ("C15","砒霜＝H32（非 H16）",
   ["H16（砒霜", "H16 砒霜"], "H16＝断头台"),
 ("C16","H31＝静马第一发现人（非畝傍）",
   ["夕颜是**畝傍**躯体", "畝傍躯体**的第一发现人"], "L4739 指静马"),
 ("C17","R 系列 26 条（非 17／25／24）",
   ["R 系列：读法 Flag 全表（17", "17 条 R"], "R18–R25 追加"),
 ("C18","六个结局（非五个）",
   ["**五个结局", "五个**结局"], "D.9＝六层结案陈词"),
 ("C19","三级递归（非六级）",
   ["**六级递归", "六级递归**"], "附 E 第4句＝三级"),
 ("C20","「三条坐标轴」已删（引用改 #1＋#8）",
   ["三条坐标轴", "坐标轴**不得移动", "坐标轴不得移动"], "拆分并入 #1/#8；✅ 豁免：§0.1《已删除的条目（勿恢复）》表内必须出现原名"),
 ("C21","14.7 待复核清单已空",
   ["需查证：正文是否给出年龄", "绢代 90 岁｜推定"], "14.8 已闭合"),
 ("C22","行号不可公式换算（分辨法已证伪）",
   ["不可换算"], "0.2 已改"),
 ("C23","S 不是门槛（是收据数据源）",
   ["N6 的专属触发条件"], "1.6.6"),
 ("C24","空白 5 次（非 6 次）",
   ["**六次**空白", "六次空白时间"], "U-1 香月在京都"),
 ("C25","L3 门槛含 R25（R06＋R07＋R25）",
   ["R06 & R07 --> L3", "L3 ＋ **R06 ＋ R07**"], "R25 已登记"),
 ("C26","宫古 U-2＝✅（非 ⚠）",
   ["| **12 宫古** | ⚠ | ✅ | ⚠", "U-2 原标 ⚠ **有误"], "22.2 已改"),
 ("C27","0.2 物证 19 条（禁区保护 18）",
   ["共 16 条", "实际保护 15 条"], "恢复 2＋补 1"),
 ("C28","禁区 2 保护'存在'不保护'证明'",
   ["物证的**物理状态**不可更改", "物理状态不可更改"], "24.1 物证会撒谎"),
 ("C29","裁定号已迁出 R 空间（用 D-##，非 R##）",
   ["裁定-R20", "裁定-R23", "**R20｜P3", "R20 已裁定", "（R20 · 用户裁定）",
    "修订（R10）", "回填 R8／R9／R10", "**R8｜22.2", "**R9｜", "**R10｜M-17"],
   "2026-09-12 全库迁移：R20→D-20 / R23→D-23 / R8,R9,R10→D-08,D-09,D-10"),
 ("C30","Flag R20／R23 定义仍在（迁移不得误删）",
   [], "正向校验：C.2 表中 R20＝香月为夕颜制造 alibi、R23＝闭幕需要观众 必须存在"),

 # ===== D 类：导航层（目录／导航表／检查清单）——改正文时永远不会被顺手更新的位置 =====
 ("D01","目录 §2.6 应含 H.0.4b（L3 密室子链）",
   ["H.0.4 第三层逻辑链（L3 · 木更津 · 雾绘） · H.1"], "2026-09-12 补入"),
 ("D02","目录 §2.5 H 系列应为 52 条",
   ["H 系列：现象层硬 Flag 全表（30 条）", "C.1 H 系列：现象层硬 Flag 全表（30"], "H31/H32 追加"),
 ("D03","目录 §2.5 R 系列应为 26 条",
   ["读法 Flag 全表（17", "R 系列…（17 条）"], "R18-R25 追加"),
 ("D04","目录 §2.8 应为 N6′（非 N6）",
   ["G.6 N6 "], "D.2 已更正；✅ 豁免：同行含'⛔ 无 N5／N6'的更正说明"),
 ("D05","卷4 六层总表 L3 应含密室篇",
   ["第三层｜比拟杀人", "L3（比拟杀人"], "22.9 已改"),
 ("D06","卷4 第九章栏应含 R25",
   ["比拟对应（R06）"], "R25 已登记"),
 ("D07","卷4 六层总表 L3 密室应为降达摩＋神经再生（非覆灰）",
   ["三｜比拟 ＋ **密室（覆灰）"], "覆灰＝L4 的 R09"),
 ("D08","导航 268 行 L3 步数应为 42",
   ["L1 18／L2 20／**L3 22", "L3 22／L4 23"], "H.0.4b 新建"),
 ("D09","目录结局数应为六（非五）",
   ["**五个结局"], "D.9 六层陈词"),
 ("D10","变更表顺序说明存在（越往下越新）",
   [], "正向校验：表头须有排列顺序注"),
]

# 合法命中判定：行内含这些标记之一 → 视为"更正说明自身"
SAFE_MARKS = ["2026-09-12", "2026-09-11", "🔴 **2026-", "⛔ 原写", "⛔ 旧写",
              "旧写", "原写", "更正", "已撤回", "已作废", "已改", "已修正", "修正", "已同步", "残留错误", "已删除", "勿恢复",
              "⏸", "✅ **已裁定", "~~", "（⚠️", "⛔ **删除**"]


# ==================== 跨文件校验（真相圣经 ↔ 嫌疑人矩阵） ====================
# 起因：矩阵核对时发现的 15 处错误里，12 处是"真相圣经改了、矩阵没跟"。
# 现有 C/D 类只扫真相圣经内部，扫不到外部件。
# 2026-09-19：MATRIX 改由 __file__ 解析（原硬编码 Linux 路径 → Windows 下静默跳过校验）。

# (编号, 说明, 在真相圣经中的权威值, 在矩阵中应出现的形态)
CROSS = [
    ("X01", "22.2 宫古 U-2＝✅（D-08）",
     "| **12 宫古** | ⚠ | ✅ |", ["| **12 宫古** | ⚠ | ✅ |", "宫古 U-2 应为 ✅"]),
    ("X02", "22.2 椎月全 ❌（D-23）",
     "| **9 椎月** | ❌地牢 |", ["**0**<br>🔴 **2026-09-12（D-23）**", "（D-23）", "❌ 地牢受限"]),
    ("X03", "H31＝静马第一发现人（非畝傍）",
     "夕颜是**静马**尸体的第一发现人", ["静马**尸体的第一发现人", "**畝傍躯体**的第一发现人"]),
    ("X04", "R 系列条数：矩阵声明 == 圣经 C.2 节标题（动态比对）",
     None, None),
    ("X05", "H 系列条数：矩阵声明 == 圣经 C.1 节标题（动态比对）",
     None, None),
    ("X09", "H 系列：C.1 节标题声明值 == 实际编号数（且无缺号）",
     None, None),
    ("X10", "R 系列：C.2 节标题声明值 == 实际编号数（且无缺号）",
     None, None),
    ("X11", "H 系列：C.1 正文段落计数 == 节标题声明值（防正文漂移）",
     None, None),
    ("X06", "裁定号用 D-##（非裸 R##）",
     "D-01–D-28", ["D-01–D-28", "**D-##**"]),
    ("X07", "L5 挂科＝U-1／U-7（非 U-5）",
     "U-1、U-7", ["U-1、U-7", "U-1／U-7"]),
    ("X08", "P3＝陷阱（D-20），不得作并列解",
     "陷阱", ["陷阱", "误导"]),
]

def _declared_counts(t):
    """提取圣经内所有「C.1／C.2 节标题声明的条目数」（目录 185 行 ＋ 各节标题）。
    返回 (H 声明值列表, R 声明值列表)。声明值本身可能是错的——X09／X10 负责与实际编号数比对。"""
    h = [int(x) for x in re.findall(r"C\.1 H 系列：现象层硬 Flag 全表（\*\*(\d+)\*\* 条）", t)]
    r = [int(x) for x in re.findall(r"C\.2 R 系列：读法 Flag 全表（\*\*(\d+)\*\* 条）", t)]
    return h, r


def _actual_counts(t, series):
    """实际编号数＝正文出现的唯一 H##／R## 编号集合最大值，并回报缺号。
    用于发现两类漂移：① 声明值落后（H52 立号后声明停在 51）② 幽灵引用（引用了未定义的编号）。"""
    pat = r"(?<![A-Za-z0-9]){}(\d{{1,2}})(?![0-9])".format(series)
    nums = sorted(set(int(x) for x in re.findall(pat, t)))
    if not nums:
        return None, []
    return max(nums), sorted(set(range(1, max(nums) + 1)) - set(nums))


def _check_counts(cid, mat, bible, decl_h, decl_r):
    """X04–X10：三层计数互锁——实际编号数 ↔ 节标题声明值 ↔ 矩阵声明串。

    起因（2026-09-19）：X04／X05 原把期待条数**硬编码**在规则里（R 25 条／H 32 条），
    H52 于 09-17 立号后规则立刻假报 57 条「矩阵未检出」。同批查出的另一形态：
    C/D 类只禁旧写串、不验正确值，计数过期时永远「归零」——假绿。
    改为三层互锁后，任一层漂移都会被抓到，且增条目不再无声失效。"""
    if cid in ("X05", "X09"):
        decl, tag = decl_h, "H"
        mat_pat = ["H 系列 **{}** 条", "现象层 H**（{} 条）", "H 系列 {} 条"]
    elif cid in ("X04", "X10"):
        decl, tag = decl_r, "R"
        mat_pat = ["R 系列 **{}** 条", "读法 R**（{} 条）", "R 系列 {} 条"]
    else:
        print("{}  ❌内部错误    _check_counts 收到未处理的规则号".format(cid))
        return 1
    actual, gaps = _actual_counts(bible, tag)
    if cid in ("X09", "X10"):
        if not decl:
            print("{}  ⚠️跳过      未从节标题提取到 {} 声明值".format(cid, tag))
            return 1
        if len(set(decl)) > 1:
            print("{}  ❌不一致    {} 系列节标题多处声明互相矛盾：{}".format(
                cid, tag, sorted(set(decl))))
            return 1
        if actual is None:
            print("{}  ⚠️跳过      未提取到 {} 实际编号".format(cid, tag))
            return 1
        if decl[0] == actual and not gaps:
            print("{}  ✅一致      {} 节标题声明 {} 条 == 实际编号 {} 条（无缺号）".format(
                cid, tag, decl[0], actual))
            return 0
        print("{}  ❌不一致    {} 节标题声明 {} 条 vs 实际编号 {} 条{}".format(
            cid, tag, decl[0], actual, "（缺号 {}）".format(gaps) if gaps else ""))
        return 1
    if not decl:
        print("{}  ⚠️跳过      未从节标题提取到 {} 声明值".format(cid, tag))
        return 1
    target = decl[0]
    if any(p.format(target) in mat for p in mat_pat):
        print("{}  ✅一致      {} 系列 {} 条（矩阵声明与圣经节标题一致）".format(cid, tag, target))
        return 0
    print("{}  ❌不一致    {} 系列应为 {} 条——矩阵未检出一致声明（疑旧计数残留）".format(
        cid, tag, target))
    return 1


def _check_body_x11(bible, actual_h):
    """X11：扫描 C.1 节正文，检测「这 N 条」类陈述句的 N 是否与节标题一致。
    
    起因（2026-09-23）：H52 立号后 C.1 节标题已更正为 52，
    但正文段落（L3632）「这 51 条都成立」仍存活——X09 只验节标题不验正文。
    此类漂移需单独规则捕获。
    
    算法：
    1. 找到 C.1 节开始位置（含节标题声明值 decl_h[0]）
    2. 扫描到下一个 ### 标题为止
    3. 匹配模式：这 **N** 条都成立 / 这 N 条成立 / 共 N 条 / 全 N 条 等
    4. 与 actual_h 对比，不一致则报 ❌
    """
    lines = bible.split(chr(10))
    # 找 C.1 节开始
    c1_start = None
    decl = None
    for i, ln in enumerate(lines):
        if '### C.1' in ln:
            c1_start = i
            # 从节标题提取声明值
            m = re.search(r'全表（\*\*(\d+)\*\* 条）', ln)
            if m:
                decl = int(m.group(1))
            break
    if c1_start is None or decl is None:
        return 0, []  # 无法定位 C.1，跳过
    # 找 C.1 节结束（下一个 ### 或文件结束）
    c1_end = len(lines)
    for i in range(c1_start + 1, len(lines)):
        if lines[i].startswith('### ') and i > c1_start + 1:
            c1_end = i
            break
    # 扫描 C.1 正文段，找「这 N 条」类陈述
    body_lines = lines[c1_start:c1_end]
    pattern = re.compile(r'这\s+\*\*?(\d+)\*\*?\s*条都(成立|有效|存在|正确)')
    issues = []
    for i, ln in enumerate(body_lines):
        line_no = c1_start + i + 1  # 1-based
        m = pattern.search(ln)
        if m:
            stated = int(m.group(1))
            if stated != actual_h:
                issues.append((line_no, stated, decl, ln.strip()[:80]))
    return len(issues), issues


def cross_check():
    if not os.path.exists(MATRIX):
        print("\n❌ FATAL：未找到嫌疑人矩阵 → {}".format(MATRIX))
        print("   跨文件校验（真相圣经 ↔ 嫌疑人矩阵）无法执行，不再静默跳过。")
        FAULTS.append("MATRIX 缺失：{}".format(MATRIX))
        return 1
    bible = open(DOC, encoding="utf-8").read()
    mat = open(MATRIX, encoding="utf-8").read()
    print("\n" + "=" * 78)
    print("跨文件校验：真相圣经 ↔ 嫌疑人矩阵")
    print("=" * 78)
    bad = 0
    decl_h, decl_r = _declared_counts(bible)
    actual_h, _ = _actual_counts(bible, "H")
    for cid, desc, bible_kw, mat_oks in CROSS:
        if cid in ("X04", "X05", "X09", "X10"):
            bad += _check_counts(cid, mat, bible, decl_h, decl_r)
            continue
        if cid == "X11":
            if actual_h is None:
                print(f"{cid}  ⚠️跳过      未提取到 H 实际编号"); continue
            n_issues, issues = _check_body_x11(bible, actual_h)
            if n_issues:
                print(f"{cid}  ❌残留 {n_issues}处   {desc}")
                for line_no, stated, decl, preview in issues[:10]:
                    print(f"     L{line_no}: 「这 **{stated}** 条」 vs 节标题 **{decl}** 条 → {preview}")
                if len(issues) > 10:
                    print(f"     …另 {len(issues)-10} 处")
            else:
                print(f"{cid}  ✅归零   0处   {desc}")
            bad += n_issues
            continue
        has_bible = bible_kw in bible
        ok = any(k in mat for k in mat_oks)
        # X03 特殊：矩阵里若仍出现"畝傍躯体的第一发现人"且无更正标记 → 残留
        if cid == "X03":
            still_old = "**畝傍躯体**的第一发现人" in mat and "2026-09-12 更正" not in mat
            if still_old:
                print(f"{cid}  ❌残留      矩阵仍写「畝傍躯体的第一发现人」"); bad += 1; continue
            print(f"{cid}  ✅一致      {desc}"); continue
        if not has_bible:
            print(f"{cid}  ⚠️跳过      真相圣经未检得权威值「{bible_kw[:24]}」"); continue
        if ok:
            print(f"{cid}  ✅一致      {desc}")
        else:
            print(f"{cid}  ❌不一致    {desc}——矩阵未检出任何应出现形态"); bad += 1
    print("-" * 78)
    print(f"跨文件不一致：{bad} 处 / {len(CROSS)} 条")
    return bad


def run():
    if not os.path.exists(DOC):
        print("❌ FATAL：未找到真相圣经文档 → {}".format(DOC))
        FAULTS.append("DOC 缺失：{}".format(DOC))
        return 1
    text = open(DOC, encoding='utf-8').read()
    lines = text.split('\n')
    total_hits = 0
    print(f"{'编号':<5}{'状态':<6}{'命中':<5}裁定")
    print("─" * 78)
    dirty = []
    for cid, desc, kws, note in RULES:
        hits = []
        for i, ln in enumerate(lines, 1):
            # 跳过《裁定归零巡检表》自身的行——它们本就是列旧关键词的地方
            if re.match(r'^\|\s*\*\*[CD]\d{2}\*\*\s*\|', ln):
                continue
            for kw in kws:
                if kw_hit(kw, ln):
                    # 窗口判定：本行 ±2 行内若出现"更正说明标记"，视为已处理
                    ctx = "\n".join(lines[max(0,i-3):i+2])
                    # 向上找最近的小节标题，判断是否在豁免节内
                    sect = ""
                    for j in range(i-1, -1, -1):
                        if lines[j].startswith('#'):
                            sect = lines[j]; break
                    safe = (any(m in ln for m in SAFE_MARKS)
                            or ("自刎" in ctx and "L3" in ctx)
                            or any(m in ctx for m in SAFE_MARKS)
                            or "勿恢复" in sect
                            or "已删除的条目" in sect
                            or "三次删除" in sect
                            or "删除各删了" in sect
                            or "裁定归零巡检表" in sect)
                    hits.append((i, kw, safe))
                    break
        real = [h for h in hits if not h[2]]
        total_hits += len(real)
        if real:
            dirty.append((cid, desc, real, note))
            print(f"{cid:<5}{'❌残留':<6}{len(real):<5}{desc[:44]}")
        else:
            print(f"{cid:<5}{'✅归零':<6}{'0':<5}{desc[:44]}")
    print("─" * 78)
    m30 = check_c30()
    if m30:
        print("\n🔴 正向校验失败（Flag 定义被误删）：")
        for m in m30:
            print("   ", m)
    else:
        print("\n✅ 正向校验通过：Flag R20／R23 定义仍在（迁移未误伤）")
    print(f"应清理残留合计：{total_hits} 处 / {len(RULES)} 条裁定")
    if dirty:
        print("\n【明细】")
        for cid, desc, real, note in dirty:
            print(f"\n{cid}　{desc}　（{note}）")
            for i, kw, _ in real[:12]:
                print(f"   L{i}: …{lines[i-1].strip()[:88]}")
            if len(real) > 12:
                print(f"   …另 {len(real)-12} 处")
    return total_hits

def check_c30():
    """正向校验：迁移不得误删 Flag R20 / R23 的定义"""
    text = open(DOC, encoding='utf-8').read()
    miss = []
    if "香月为夕颜制造不在场证明" not in text:
        miss.append("Flag R20（香月为夕颜制造 alibi）定义丢失")
    if "闭幕需要观众" not in text:
        miss.append("Flag R23（闭幕需要观众）定义丢失")
    return miss

# ==================== 跨文件扩域扫描（2026-09-19 加 · F 系列）====================
# 起因：H15 归因残留大量落在 代码／执行单／CG 包／草案 —— 原脚本只扫真相圣经，漏网。
# 分类与关键词见 docs/03_质检与审计/裁定归零_扩域规则与关键词映射_20260919.md
#   注意：真相圣经本体不在此重复扫（已由 run() 的 C/D 规则覆盖）。

CROSS_RULES = [
 ("F01", "H15 现象层：只有「横卧断头台／右手握砍刀／头颅被斩下／表情安宁祥和」；「自杀／自刎／救赎」属归因·解释层",
   ["雾绘自刎", "雾绘在断头台上自杀", "用断头台自刎", "断头台上的救赎"],
   "全库（clues／投放表／执行单／CG 包／草案）"),
 ("F02", "花边帽＝今镜夕颜专属；雾绘无帽",
   ["re:雾绘[^\\n]{0,12}花边帽", "re:花边帽[^\\n]{0,12}雾绘"],
   "同上（英文提示词 lace hat 需人工另查）"),
 ("F03", "有马头颅：帽子戴到眼眉上（非缎带）",
   ["帽子的缎带", "re:缎带[^\\n]{0,6}眼眉"],
   "同上（英文负向词 ribbon on eyes）"),
 ("F04", "礼拜堂十字架＝俄罗斯东正教十字；「磔台」是同物异称，非拉丁十字",
   ["金色磔台（拉丁十字",
    "re:(礼拜堂|菅彦)[^\\n]{0,40}拉丁十字", "re:拉丁十字[^\\n]{0,40}(礼拜堂|菅彦)"],
   "art-bible／CG 包／草案／世界观"),
 ("F05", "H14 手帐 title 应为「十字架上的菅彦」（现象命名，非「神」）",
   ["十字架上的神"],
   "全库；2026-09-19 Q-11 已订正 d7/clues/草案"),
]

# F 系列（跨文件）专用豁免 —— 2026-09-19 Q-12b 收窄（team-lead 授权 · 文策渊 §五收窄原则）
# 目的：把「纠错追踪 / 引文勘误」行与「否定式约束」行判为非残留；
#       ⛔ 不吞真残留——凡「正向断言」仍报（如 CG包执行单:161「金色磔台（拉丁十字）」、
#       CG缺口清单:519/523「帽子的缎带／帽缎带压眼眉」）。
# 说明：本表只作用于 cross_scan()（经 _is_safe_ctx），不改 run() 的 C/D 内部判定。
CROSS_SAFE_MARKS = SAFE_MARKS + [
    # (a) 纠错/勘误/追踪类行（如 外发包_v3 追踪表「文档已纠错但…未同步」、执行单「🔴 纠错」行）
    "纠错", "勘误", "已纠错", "引文勘误", "未同步",
    # (a2) 2026-09-19 Q-13 补：「引用旧文以更正」的其余标记词（映射稿 §8.4 豁免 A）
    #      ⛔ 刻意未收录「裁定」：本项目文档中「裁定」作章节/条目前缀极常见
    #      （如「Q-05 裁定」「裁定口径」），纳入会把正向断言的真残留误豁免。
    "原写", "旧写", "初版写", "已订正", "追踪", "撤销",
    # (b) 否定式约束行的硬编码兜底；动态判定见 _is_safe_ctx 的「负向语境」分支。
    "非拉丁十字", "不得画成拉丁", "不得为凑",
]

# 2026-09-19 Q-13（映射稿 §8.4 豁免 B）：命中串「前 6 字」含以下任一词＝负向约束语境。
# 例：外发包_v3:189「（非「T 型十字架」、非拉丁十字）…⛔不得…画成拉丁/丁字十字」
#     这是"禁止如此"的正向约束，不是"如此＝错误认定"，故降级为非残留。
NEG_CUE_WORDS = ("非", "不得", "勿", "禁", "不画", "不许", "⛔")

# 纳入扫描（相对项目根）；排除 备份/临时/运行副本/归档（见映射稿 §二）
SCAN_GLOBS = [
    '脚本/信息投放表/*.md',
    'YYZA/game/data/clue*.rpy',
    'YYZA/game/script/d*.rpy',
    'YYZA/game/_graph_probe.rpy',
    'design/art-bible/*.md',
    'design/script/重写草案/*.md',
    'docs/04_CG与美术/*.md',   # 2026-09-19 Q-13 补：首轮漏扫 3 处真残留（映射稿 §8.3）
    'tools/*gen*.py',          # 2026-09-19 Q-13 补：CG 生成脚本的 prompt 亦属外发规格源
    # CG 包按用途分层（2026-09-19 主人裁定）：只扫 01_文档/*.md —— 那是给外部看的说明文档，
    # 必须与 live 源（docs/04_CG与美术/、design/art-bible/）保持同步。
    # zip / _base64.md / _part*.md 是「分发件·归档冻结」：发出去即定版，重发走新版本包名、
    # 不覆盖旧包、不纳入扫描（否则冻结件会长期产生假残留）。
    # 包内标注见 outputs/CG包/_归档说明_20260919.md
    'outputs/CG包/**/01_文档/*.md',
]
SCAN_EXCLUDE_MARKERS = ('.bak', '/_bak/', 'docs_backup_', '/tests/', 'tools/_q', '_grep.txt', '_base64', '_part')


def _excluded(path):
    p = path.replace('\\', '/')
    return any(m in p for m in SCAN_EXCLUDE_MARKERS)


def _collect_scan_files():
    out, seen = [], set()
    for g in SCAN_GLOBS:
        pat = os.path.join(ROOT, g.replace('/', os.sep))
        for f in glob.glob(pat, recursive=True):
            if not os.path.isfile(f) or f in seen or _excluded(f):
                continue
            seen.add(f)
            out.append(f)
    return sorted(out)


def _is_rpy_comment(fp, ln, idx):
    """rpy 注释语境判定（2026-09-19 Q-13 · 映射稿 §8.4 降级 C）。
    命中点之前的片段：整行以 # 开头（纯注释行），或 # 出现且其后引号已闭合
    （行尾注释）→ 判为注释。code 内的 text="…" 不匹配（引号未闭合）。
    注释不豁免、只降级为 WARN——注释是下一版作者的输入，静默豁免会让
    错误认定在注释里悄悄复活。"""
    if not fp.lower().endswith('.rpy') or idx is None or idx < 0:
        return False
    pre = ln[:idx]
    if pre.lstrip().startswith('#'):
        return True
    h = pre.find('#')
    return h >= 0 and pre[:h].count('"') % 2 == 0


def _is_safe_ctx(lines, i, idx=-1):
    """i＝1-based 行号；idx＝命中串起点（-1＝未提供）。
    与 run() 同口径的豁免判定（更正说明自身／口径注／勿恢复节）。"""
    ln = lines[i - 1]
    # 豁免 B：命中串「前 6 字」含否定词＝负向约束语境（映射稿 §8.4）
    if idx is not None and idx >= 0:
        pre6 = ln[max(0, idx - 6):idx]
        if any(n in pre6 for n in NEG_CUE_WORDS):
            return True
    ctx = "\n".join(lines[max(0, i - 3):i + 2])
    sect = ""
    for j in range(i - 1, -1, -1):
        if lines[j].startswith('#'):
            sect = lines[j]
            break
    # 豁免标记只判「命中行本身」（不判窗口）——否则上一行的「🔴 纠错」会误吞下一行真残留
    # （2026-09-19 Q-12b 实测：CG包执行单:161「金色磔台（拉丁十字）」曾被上一行纠错注误吞）。
    return (any(m in ln for m in CROSS_SAFE_MARKS)
            or ("自刎" in ctx and "L3" in ctx)
            or "勿恢复" in sect
            or "已删除的条目" in sect
            or "三次删除" in sect
            or "删除各删了" in sect
            or "裁定归零巡检表" in sect)


def cross_scan():
    print("\n" + "=" * 78)
    print("跨文件扩域扫描（F 系列 · story-fact 层）")
    print("=" * 78)
    files = _collect_scan_files()
    contents = {}
    for fp in files:
        try:
            contents[fp] = open(fp, encoding='utf-8').read().split('\n')
        except Exception as e:
            FAULTS.append("{} 不可读：{}".format(fp, e))
    total = 0
    warn_total = 0
    for cid, desc, kws, note in CROSS_RULES:
        hits, warns = [], []
        for fp, lines in contents.items():
            for i, ln in enumerate(lines, 1):
                for kw in kws:
                    if kw_hit(kw, ln):
                        idx = kw_match_at(kw, ln)
                        if not _is_safe_ctx(lines, i, idx):
                            if _is_rpy_comment(fp, ln, idx):
                                warns.append((fp, i, kw, ln.strip()))
                            else:
                                hits.append((fp, i, kw, ln.strip()))
                        break
        total += len(hits)
        warn_total += len(warns)
        if hits or warns:
            print("{}  ❌残留 {}处 ／ ⚠️注释降级 {}处  {}".format(
                cid, len(hits), len(warns), desc[:32]))
        else:
            print("{}  ✅归零  0处   {}".format(cid, desc[:40]))
        for fp, i, kw, ln in hits[:20]:
            print("     {}:{}  {}".format(os.path.relpath(fp, ROOT), i, ln[:88]))
        if len(hits) > 20:
            print("     …另 {} 处".format(len(hits) - 20))
        for fp, i, kw, ln in warns[:20]:
            print("     ⚠️WARN {}:{}  {}".format(os.path.relpath(fp, ROOT), i, ln[:72]))
        if len(warns) > 20:
            print("     …另 {} 处".format(len(warns) - 20))
    print("-" * 78)
    print("跨文件扩域命中合计：{} 处 ／ ⚠️注释降级 {} 处 ／ 扫描文件 {} 个".format(
        total, warn_total, len(contents)))
    return total


if __name__ == '__main__':
    rc = run()
    rc += cross_check()
    rc += cross_scan()
    if FAULTS:
        print("\n⛔ 运行故障（退出码 2）：")
        for m in FAULTS:
            print("   ", m)
        sys.exit(2)
    sys.exit(0 if rc == 0 else 1)
