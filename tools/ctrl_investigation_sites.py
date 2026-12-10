# -*- coding: utf-8 -*-
"""tools/ctrl_investigation_sites.py —— `tools/check_investigation_sites.py` 的阳性对照（2026-10-26 新建）

判据 29ey·补2（把「字段在场」升级成「内容对不对」）＋ 35dh④／35ek／35jg。

对照手法（⛔ 不碰真实工程文件）：把**全库 `.rpy`（391 个）**镜像进 OS 临时沙箱
（`ctrl_gate_common.sandbox_base`，判据 35je），只改沙箱副本，在沙箱里跑门禁。

⭐ 为什么要镜像**全部** `.rpy` 而不是几个文件：本器新判据要「全库 `^label ` 集合」
（599 个／391 文件）与「`image … =` 声明集」（1238 个）——只镜像站点数据文件 ⇒ 集合塌成空/极小
⇒ 基线就假红。镜像全库后沙箱基线＝真基线同形（PASS=5 FAIL=0）。

六枪，**一枪只打一条**（判据 35ek 注入互遮蔽：一条注入同时打红两条 ⇒ 期望 `PASS=5 FAIL=1` 消失）：

  ① `obs_candle` 的 x 0.621 → 1.42（热点飞出屏外）⇒ [①] 坐标判据红
  ② `on_click` 的 call 目标加 `_TYPO`（label 改名）⇒ [②] 存在性判据红
  ③ `closeup.image` 加 `_TYPO`（特写图名写错）⇒ [③] 声明集判据红
  ④ `contradiction_id` 加 `_X`（矛盾 id 漂移）⇒ [④] 键集判据红
  ⑤ `week_lock` 2 → 9（热点永不出现）⇒ [⑤] 值域判据红
  ⑥ `obs_candle` 挪到 `obs_head` 正上（两热点 120×120 命中区完全重合）⇒ [⑥] 重叠判据红
     （⭐ 2026-10-29 加：主器新增第 ⑥ 条「热点命中区不重叠」。⚠️ 注入必须让**恰好一对**变红
      ⇒ 只挪一个热点的坐标，⛔ 别同时造两对重叠，否则 `PASS=5` 消失＝互遮蔽自证失败。）

正/负两侧同证（判据 35jg）：
  · **正**：每枪的 `expect` 含该条自己的 ❌ 文案 ⇒ 必须出现；
  · **负**：每枪的 `expect` 还含 `PASS=5 FAIL=1`（＝六条里**恰一条**红，**其余五条没红**）；
    基线侧 `base_expect` 含 `PASS=6 FAIL=0`（＝干净语料下六条**全绿**）。
  ⛔ 若哪天一条注入同时打红两条 ⇒ `PASS=5` 不再出现 ⇒ 本对照立刻报红（互遮蔽自证）。

EOL：`data/investigation_sites.rpy` **实测为纯 LF**（2026-10-29 核：529 行／CRLF=0／裸 LF=529）。
    ⚠️ 本行原写「该文件是 CRLF（实测 491 CRLF／0 裸 LF）」——**该记载已过期**（文件在某次落盘时被转成 LF），
    但**注入锚仍一律单行**：单行锚在 LF/CRLF 两种行尾下都成立，且行尾仍交给
    `ctrl_gate_common._eol_fix` 对齐（多行锚跨行尾会 0 命中，判据 35je 前车）。
    ⇒ 纪律不变（单行锚＋_eol_fix），只是「为什么」的取证数字换了。

用法：python tools/ctrl_investigation_sites.py
退出码：0 ＝ 六枪全部对照成立。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # 判据 35hk：spawn 子进程须显式 UTF-8
from ctrl_gate_common import ROOT, run_control, needle  # noqa: E402

# 🔴 35nn（2026-10-18 批量补）：stdout/stderr UTF-8 护栏（GBK 管道下 ✅/❌ 会崩 ⇒ 假红）
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

GATE = "check_investigation_sites.py"
SITES = "YYZA/game/data/investigation_sites.rpy"

# 每枪：锚点（沙箱内须**恰好 1 次**命中）＋ 替换 ＋ 期望串（该条自己的 ❌ ＋ 互不遮蔽计数）
SHOTS = [
    dict(no="①", old='"id": "obs_candle", "x": 0.621, "y": 0.157,',
         new='"id": "obs_candle", "x": 1.42, "y": 0.157,',
         expect=["[①] 坐标越界/缺失：ossuary.obs_candle x=1.42"],
         note="obs_candle 的 x 0.621→1.42（热点飞出屏外）⇒ [①] 坐标判据须红"),
    dict(no="②", old='"call l4_contradiction_bloodstain"',
         new='"call l4_contradiction_bloodstain_TYPO"',
         expect=["[②] on_click 目标 label 不存在：ossuary.obs_bloodstain -> call l4_contradiction_bloodstain_TYPO"],
         note="on_click 目标 label 加 _TYPO（label 改名）⇒ [②] 存在性判据须红"),
    dict(no="③", old='"image": "cg_ossuary_hands_closeup"',
         new='"image": "cg_ossuary_hands_closeup_TYPO"',
         expect=["[③] closeup.image 未在 image 声明集：ossuary.obs_hands -> cg_ossuary_hands_closeup_TYPO"],
         note="closeup.image 加 _TYPO（特写图名写错）⇒ [③] 声明集判据须红"),
    dict(no="④", old='"contradiction_id": "L4_bloodstain_pattern"',
         new='"contradiction_id": "L4_bloodstain_pattern_X"',
         expect=["[④] contradiction_id 不在 HIDDEN_CONTRADICTIONS：ossuary.obs_bloodstain -> L4_bloodstain_pattern_X"],
         note="contradiction_id 加 _X（矛盾 id 漂移）⇒ [④] 键集判据须红"),
    dict(no="⑤", old='"week_lock": 2,',
         new='"week_lock": 9,',
         expect=["[⑤] week_lock 越界：ossuary.obs_bloodstain -> 9"],
         note="week_lock 2→9（热点永不出现）⇒ [⑤] 值域判据须红"),
    dict(no="⑥", old='"id": "obs_candle", "x": 0.621, "y": 0.157,',
         new='"id": "obs_candle", "x": 0.476, "y": 0.218,',
         expect=["[⑥] 热点命中区重叠：ossuary.obs_head ↔ ossuary.obs_candle（Δx=0.0 Δy=0.0 px"],
         note="obs_candle 挪到 obs_head 正上（命中区完全重合）⇒ [⑥] 重叠判据须红"),
]

# 负侧共用断言：五条里恰一条红 ⇒ 其余四条**没红**（判据 35jg）
NEG = needle("investigation_sites.neg")        # 判据 35lu·补3
BASE = needle("investigation_sites.base")      # 判据 35lu·补3


def rpy_inputs():
    """镜像输入＝`YYZA/game` 下全部 `.rpy`（运行期取，⛔ 不硬编码 391）。"""
    game = os.path.join(ROOT, "YYZA", "game")
    out = []
    for dp, _dns, fns in os.walk(game):
        for fn in fns:
            if fn.endswith(".rpy"):
                out.append(os.path.relpath(os.path.join(dp, fn), ROOT).replace("\\", "/"))
    return sorted(out)


def main():
    files = rpy_inputs()
    if SITES not in files:
        print("🔴 镜像输入里没有 %s —— 站点数据文件不存在？" % SITES)
        return 1
    print("镜像输入：%d 个 .rpy（含 %s）" % (len(files), SITES))

    # 注入锚自断言：每锚在真实文件里必须恰好 1 次（⛔ 别让 count 参数把"锚没命中"吞掉）
    real = None
    with open(os.path.join(ROOT, SITES), "rb") as f:
        real = f.read().decode("utf-8")
    bad_anchor = []
    for s in SHOTS:
        n = real.count(s["old"])
        print("  锚点自断言 第%s枪：%s 命中 %d 次（须 1）"
              % (s["no"], s["old"][:44], n))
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
            injections=[{"rel": SITES, "old": s["old"], "new": s["new"], "count": 1}],
            expect=s["expect"] + [NEG],
            base_rc=None, mut_rc=1, base_allow_fail=True,
            base_expect=[BASE],
            note="第%s枪：%s" % (s["no"], s["note"]),
        )
        print("第%s枪对照%s（rc=%d）\n" % (s["no"], "成立 ✅" if rc == 0 else "不成立 🔴", rc))
        rc_all = rc_all or rc
    return rc_all


if __name__ == "__main__":
    sys.exit(main())
