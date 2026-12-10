# -*- coding: utf-8 -*-
"""tools/ctrl_scene_semantics.py —— `tools/check_scene_semantics.py` 的阳性对照（2026-10-29 新建）

判据 **35xb**（画面语义标注表：把「文案所指物件是否真在该图上」变成可自动断言的第 ⑦ 条）
＋ 35dh④／35ek／35jg（一枪一条、互不遮蔽、正负同证）。

对照手法（⛔ 不碰真实工程文件）：把 `YYZA/game` 下**全部 `.rpy`** 镜像进 OS 临时沙箱
（`ctrl_gate_common.sandbox_base`，判据 35je），只改沙箱副本，在沙箱里跑门禁。

十枪，**一枪只打一条**（判据 35ek：一条注入同时打红两条 ⇒ 期望的「违规 1」消失）：

  ① 站点键改成 `estate_hall_TYPO`（站点改名）⇒ [①] 孤儿站点红
  ② 热点 id 改成 `amb_hall_clock_TYPO`（热点改名）⇒ [②] 孤儿热点红
  ③ 标注 `bg` 改成 `bg_hall_night`（换底图没跟标注）⇒ [③] bg 不一致红
  ④ `wants` 改成「落地钟」（画面清单里没有）⇒ [④] 核心断言红
  ⑤ `lb_blood` 的 `state` 改 `absent` ＋ `disposition` 改 `todo`（画面无此物却给非法处置）⇒ [⑤] 处置判据红
  ⑥ `verified` 改成 `2026/10/29`（日期格式非法）⇒ [⑥] 格式判据红
  ⑦ 标注表清空成 `{}`（扫描面异常）⇒ [⑦] 零候选守卫红

正/负两侧同证（判据 35jg）：
  · **正**：每枪的 `expect` 含该条自己的 ❌ 文案 ⇒ 必须出现；
  · **负**：每枪的 `expect` 还含 `scene_semantics.neg`（`违规 1`）＝七条里**恰一条**红；
    基线侧 `base_expect` 含 `scene_semantics.base`（`违规 0`）＝干净语料下零违规。

⚠️ 为什么必须有 ⑦ 这一枪：本器是**白名单式**（只断言已标注的部分）。
   若标注表被清空/读不到而器仍返回 0，就等于「什么都没查却说全绿」——
   那正是「清单完备性错觉」的原形（`game-bug-hunt` §六 第 1 问）。

EOL：`data/scene_semantics.rpy` 与 `data/investigation_sites.rpy` **均为纯 LF**；
   注入锚仍一律单行（单行锚在 LF/CRLF 下都成立），行尾交给 `ctrl_gate_common._eol_fix` 对齐。

用法：python tools/ctrl_scene_semantics.py
退出码：0 ＝ 十枪全部对照成立。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 判据 35hk：spawn 子进程须显式 UTF-8
from ctrl_gate_common import ROOT, run_control, needle  # noqa: E402

# 🔴 35nn：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATE = "check_scene_semantics.py"
SEM = "YYZA/game/data/scene_semantics.rpy"
SITES = "YYZA/game/data/investigation_sites.rpy"

SHOTS = [
    dict(no="①", rel=SEM, old='"estate_hall": {', new='"estate_hall_TYPO": {',
         expect=["[①] estate_hall_TYPO：`INVESTIGATION_SITES` 里没有这个站点"],
         note="站点键加 _TYPO（站点改名）⇒ [①] 孤儿站点须红"),
    dict(no="②", rel=SEM, old='"amb_hall_clock":    {"wants": "吊灯"',
         new='"amb_hall_clock_TYPO":    {"wants": "吊灯"',
         expect=["[②] estate_hall.amb_hall_clock_TYPO：该站点热点表里没有这个 id"],
         note="热点 id 加 _TYPO（热点改名）⇒ [②] 孤儿热点须红"),
    dict(no="③", rel=SEM, old='"bg": "bg_hall",',
         new='"bg": "bg_hall_night",',
         expect=["[③] estate_hall：标注 bg='bg_hall_night' 与数据面 cg='bg_hall' 不一致"],
         note="标注 bg 改成 bg_hall_night（换底图没跟标注）⇒ [③] 须红"),
    dict(no="④", rel=SEM, old='"amb_hall_clock":    {"wants": "吊灯",     "state": "present"}',
         new='"amb_hall_clock":    {"wants": "落地钟",   "state": "present"}',
         expect=["[④] estate_hall.amb_hall_clock：文案要 '落地钟'，但画面清单里没有"],
         note="wants 改成「落地钟」（画面清单无此物）⇒ [④] 核心断言须红"),
    # 🔴 2026-11-06 锚点更新（原锚已随并行会话改图而失效）：
    #   旧锚 `'"船底底板被尸体完全遮住，须改构图重画；旁白有原作 L5982 依据，⛔ 不删文案"},'`
    #   来自**注释里的旧文案**，该文案在 2026-10-29 重画闭环后已被改写 ⇒ 命中 0 次
    #   ⇒ 整个对照在锚点自断言处中止（第⑤枪 ⇒ rc=1），后面九枪根本没跑。
    #   新锚用**数据面唯一**的一行：lb_blood 的 `state` 现在是 present（画面已具承载面），
    #   原判据 [⑤] 只在 `state == "absent"` 分支触发 ⇒ 注入须**同时**改 state 与 disposition。
    #   ⚠️ 现状 `scene_semantics.rpy` 里 `"state": "absent"` 的热点数 = 0（present 62／inference 11）
    #   ⇒ 只改 disposition 打不出 [⑤] ⇒ 本枪必须把 state 一起改成 absent。
    dict(no="⑤", rel=SEM,
         old='"lb_blood": {"wants": "船板缝隙积血", "state": "present",',
         new='"lb_blood": {"wants": "船板缝隙积血", "state": "absent", "disposition": "todo",',
         expect=["[⑤] lake_boat.lb_blood：画面没有 '船板缝隙积血'，但 `disposition` 非法/缺失（'todo'）"],
         note="state 改 absent ＋ disposition 改 todo（画面无此物却给非法处置）⇒ [⑤] 须红"
              "（state 必须一起改：现状无 absent 热点，只改 disposition 走不到 [⑤] 分支）"),
    dict(no="⑥", rel=SEM, old='"visible": ["吊灯", "铠甲", "楼梯扶手", "尖拱门洞", "红沙发", "壁灯", "墙面挂画", "楼梯"],',
         new='"visible": ["吊灯", "铠甲", "楼梯扶手", "尖拱门洞", "红沙发", "壁灯", "墙面挂画", "楼梯"], "verified": "2026/10/29",',
         expect=["[⑥] estate_hall：`verified` 须为 YYYY-MM-DD，实为 '2026/10/29'"],
         note="verified 改成 2026/10/29（格式非法；⚠️ 本条锚点用门厅独有的 visible 行，"
              "因为 verified 全表 4 处重复 ⇒ 多行锚在 LF/CRLF 下都会失配，判据 35je 前车）⇒ [⑥] 须红"),
    # ⭐ [⑩] partial_kind（2026-10-29 主人 m00001「分批裁」新增）：不分类就没法分批处置
    dict(no="⑩", rel=SEM,
         old='"hs_h18":  {"wants": "门扉浮雕", "state": "present", "partial": True, "partial_kind": "detail_unprovable",',
         new='"hs_h18":  {"wants": "门扉浮雕", "state": "present", "partial": True, "partial_kind": "todo",',
         expect=["[⑩] hellgate.hs_h18：`partial=True` 必须给 `partial_kind`"],
         note="partial_kind 改成非法值 todo ⇒ [⑩] 须红"
              "（防「partial 只剩数字、没有出口」：不分类就无法判断该改文案还是登记接受）"),
    dict(no="⑦", rel=SEM, old='define SCENE_SEMANTICS = {',
         new='define SCENE_SEMANTICS = {}',
         expect=["[⑦] 零候选：读不到任何站点标注 ⇒ 扫描面异常"],
         note="标注表清空成 {}（`define SCENE_SEMANTICS = {}` ⇒ 后续原字典体变成未定义标识符的"
              "孤立字面量，但本器只取 define 那一处的配对内容=空 dict）⇒ [⑦] 零候选守卫须红"),
    # ⭐ 2026-10-29 扩面到 73/73 时新增两态 ⇒ 按「每新增一个族必须同步加对照」补两枪
    dict(no="⑧", rel=SEM, old='"basis": ["悬垂枯藤"]',
         new='"basis": ["画面里根本不存在的东西"]',
         # ⚠️ `%r` 作用在 list 上 ⇒ 输出带方括号（实测踩过：少写方括号 ⇒ 判「未命中」但人眼看两边一模一样）
         expect=["[⑧] greenhouse.amb_hyp_lily：推断句依附的实物 ['画面里根本不存在的东西'] 不在 visible 里"],
         note="推断句的 basis 改成画面里不存在的物件 ⇒ [⑧] 须红"
              "（防「推断句随便挂个 basis 就过」——那等于凭空空谈也有画面支点）"),
    dict(no="⑨", rel=SEM, old='"variant_bg": "bg_greenhouse_ruins",',
         new='"variant_bg": "",',
         expect=["[③] greenhouse no_bg 站点缺 variant_bg"],
         note="no_bg 站点的 variant_bg 清空 ⇒ [③] 须红"
              "（防「二周目变体站点不声明实际上屏图」⇒ 核验时拿错底图得假结论）"),
]

BASE = needle("scene_semantics.base")   # 判据 35lu·补3
NEG = needle("scene_semantics.neg")     # 判据 35lu·补3


def rpy_inputs():
    """镜像输入＝**门禁真正读的那两个数据文件**（最小输入集）。

    🔴 2026-10-29 为什么不用「全库 398 个 .rpy」：
      ① 本门禁只读 `investigation_sites.rpy`（取站点/热点/cg）与 `scene_semantics.rpy`，
         ⛔ 不读全库 `label`/`image` 集（那是 `check_investigation_sites.py` 才需要的）；
      ② 实测镜像 398 个文件 × 7 枪 > 300s 超时；
      ③ 镜像越多，撞上并行会话在写文件的概率越高（实测 `_ts_probe.rpy` 列目录后被删、
         `images_nohu_spr.rpy` md5 漂移 ⇒ 七枪全假红）。
      ⇒ 最小集＝更快、更稳，且**不降低射程**：门禁的判定面本来就只有这两个文件。
    """
    return [SITES, SEM]


def main():
    files = rpy_inputs()
    for need in (SEM, SITES):
        if need not in files:
            print("🔴 镜像输入里没有 %s —— 数据文件不存在？" % need)
            return 1
    print("镜像输入：%d 个 .rpy（含 %s）" % (len(files), SEM))

    # 锚点自断言：每锚在真实文件里必须恰好 1 次（⛔ 别让 count 参数把「锚没命中」吞掉）
    real = {}
    with open(os.path.join(ROOT, SEM), "rb") as f:
        real[SEM] = f.read().decode("utf-8")
    bad_anchor = []
    for s in SHOTS:
        n = real[s["rel"]].count(s["old"])
        shown = s["old"].replace("\n", "\\n")[:46]
        print("  锚点自断言 第%s枪：%s 命中 %d 次（须 1）" % (s["no"], shown, n))
        if n != 1:
            bad_anchor.append(s["no"])
    if bad_anchor:
        print("🔴 锚点不唯一/未命中：%s ⇒ 对照中止（⛔ 不许静默继续）" % bad_anchor)
        return 1

    rc_all = 0
    for s in SHOTS:
        rc = run_control(
            GATE,
            files=files,
            injections=[{"rel": s["rel"], "old": s["old"], "new": s["new"], "count": 1}],
            expect=s["expect"] + [NEG],
            base_rc=None, mut_rc=1, base_allow_fail=True,
            base_expect=[BASE],
            # 🔴 2026-10-29：本项目 flax 多会话并行，`images_nohu_spr.rpy` 等常在被写
            #   ⇒ 镜像后 md5 守卫会报「真实工程被改动」而让七枪全假红。
            #   按判据 35vd 降级为「仅验注入敏感性」：仍跑注入、仍断言标题命中，
            #   ⛔ 不是整条跳过（那等于没人证明它红得起来）。
            skip_on_dirty_base=True,
            note="第%s枪：%s" % (s["no"], s["note"]),
        )
        print("第%s枪对照%s（rc=%d）\n" % (s["no"], "成立 ✅" if rc == 0 else "不成立 🔴", rc))
        rc_all = rc_all or rc
    return rc_all


if __name__ == "__main__":
    sys.exit(main())
