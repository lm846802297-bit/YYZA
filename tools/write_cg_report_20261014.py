# -*- coding: utf-8 -*-
"""写上报文档（wb_io 第三次实战）"""
import io
import os
import sys

sys.path.insert(0, os.path.join(r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）", "tools"))
from wb_io import read_norm, write_checked

DOC = (r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\docs\03_质检与审计"
       r"\全库CG图鉴覆盖盘点_20261014.md")

text, eol, raw = read_norm(DOC) if os.path.exists(DOC) else ("", "\n", b"")

BODY = """# 全库 CG 图鉴覆盖盘点（2026-10-14 · EVA）

> **用途**：本文件是**可执行的任务清单**，不是结论通报。主人已裁定「让其他会话做」，
> 请按 §四 的清单逐条执行，执行完在 §五 回填结果。
>
> **证据文件**：`tests/results/cg_cross_check_20261014_v2.txt`（扫描原始输出）

---

## 一、TL;DR

全库 CG **581 张图**，其中：

| 类别 | 数量 | 状态 |
|---|---|---|
| 图 + 演出 + 画廊 齐备 | 65 | ✅ |
| 角色特写（`cg_角色_NN`，自动进画廊全开） | 376 | ✅ 不需要 scene 调用 |
| 派生图（`Transform()` / `cg_fit()` 定义，无独立文件） | 489 个定义 | ✅ 不会崩 |
| `cg_nohu_*`（《鸦》DLC 在途） | 46 | ⏸ 并行会话搬入中，⛔ 别动 |
| `cg_silhouette_*`（雾中人影） | 6 张在演出 | ⛔ **刻意不进画廊**（2026-09-13 主人裁定） |
| **真缺口：有演出、可进而未进画廊** | **6** | ⚠️ **本清单任务** |

🔴 **没有「演出引用但缺图」的崩溃项**（初筛的 2 个疑似，`cg_ossuary_dark` /
`cg_theater_tashima_clean`，实为 `Transform()`/`cg_fit()` 派生图，不需要独立文件）。

---

## 二、检查方法与口径（⛔ 必读，否则结论必错）

本次扫描**连错四次**才拿到可信数字。复用本方法或重跑前，先看清这些坑：

1. ⛔ **不能把字符串里的 `cg_` 前缀当资产** —— `store.cg_fullscreen_id`、`cg_gallery`
   这类**变量名**会被误判成 CG。只认 `scene/show/at <cg_xxx>` 语句形态。
2. ⛔ **不能把 `unlock_cg("cg_xxx")` 当「演出」** —— 它只是解锁埋点，画面可能在别处。
3. ⛔ **不能把 `cg_角色_NN` 当死资产** —— 角色特写由 `gallery.rpy` 按
   `^cg_([a-z]+)_(\\d{2})\\.jpg$` ＋ `PORTRAIT_NAMES`（20 个角色）**运行时动态并入**，
   本来就不用 scene 调用。376 张全是这类。
4. ⛔ **不能只查 `images/cg/*.jpg` 判「缺图」** —— `images_cg.rpy` 里有
   `image cg_xxx = Transform(...)` / `= cg_fit(...)` 的**派生图**，无独立文件但完全可用。

⭐ **阳性对照**（每次重跑必须全命中，否则扫描器漏形态、结论不可信）：
`cg_p18_spectator`、`cg_mastermind_vision`、`cg_shattered_mirror`、
`cg_p2_atmo_05_chapel_candle`、`cg_ossuary_body`（换稿条目，文件名≠逻辑名）。

⭐ **资产盘点必须先排除「已知有意的例外」**：silhouette（裁定不进）、nohu（在途）、
角色特写（自动并入）、过程图（Demo/底图）。否则数字必然虚高。

---

## 三、10 个候选的逐个体检（已看图 + 已查上下文）

| CG | 图况（已目视） | 剧本位置 | 归属 | 判定 |
|---|---|---|---|---|
| `cg_e3_chapel_candles` | 暖调烛火礼拜堂长景 | `n3_vote.rpy:392` | E3（附和）后事氛围 | ✅ 可进 |
| `cg_e3_manor_snow` | 雪夜苍鸦城外观 | `n3_vote.rpy:543` | E3 后事氛围 | ✅ 可进 |
| `cg_e3_candle_extinguish` | 熄烛特写（多熄一明） | `n3_vote.rpy:530` | E3 后事静物 | ✅ 可进 |
| `cg_k_art_chapel_cross` | 黑暗十字架＋烛阵 | `d1b_ch3.rpy:1090` ＋ `d8_l4_reveal.rpy:1798` | 跨两处，较通用 | ✅ 可进 |
| `cg_u_art_manor_sealed` | 封闭的洋馆（门窗钉板） | `d8_l4_reveal.rpy:1741` | `n4_unresolved_outro` 尾声 | ✅ 可进 |
| `cg_n3_empty_chapel` | 冷青空礼拜堂（散落纸张） | `n3_branch_unwritten.rpy:65` ＋ `n3_vote.rpy:343` | N3 节点，两处 | ✅ 可进 |
| `cg_e3_servant_cross` | **女仆装少女擦十字架** | `n3_vote.rpy:555` | E3 伏笔 | 🔴 **绝不进** |
| `cg_p10_prop_still_life` | 物证静物台（白粉/锁/头盔） | `epilogue.rpy:2333` | `pending_p10_anti_ending` | 🔴 **绝不进** |
| `cg_n3_beiyings_deep_coat` | 转场背影 | `n3_vote.rpy:355` | 过渡 | ⏸ 维持不进 |
| `cg_n3_beiyings_long_coat` | 转场背影 | `n3_vote.rpy:357` | 过渡 | ⏸ 维持不进 |

### 🔴 两个「绝不进」的理由（这是本次调查最重要的发现）

1. **`cg_e3_servant_cross`** —— `n3_vote.rpy:553` 源码注释原文：
   > `# 伏笔：家政妇照常干活，不给任何异常特写（防剧透）`

   这张图**本身就是防剧透设计的一环**（刻意维持常态、不给特写）。一旦进画廊，
   玩家会专门去盯这个"异常"人物，**反而放大了作者刻意压下的钩子**。
   ⭐ 判定 CG 能否入图鉴，⛔ 不能只看图好不好看 —— **必须先查该图在剧本里的
   「防剧透设计」与「所属分支/事件状态」**。

2. **`cg_p10_prop_still_life`** —— 位于 `label pending_p10_anti_ending`，
   **P10 是未解事件**（`pending_` 前缀＝尚无解答）。入画廊会让未推到该处的玩家
   提前看到物证组合（白粉＋锁＋头盔＋蜡烛），直接暴露 P10 的存在与内容方向。
   ⇒ 待 P10 有解答后再议。

---

## 四、执行清单（6 条，其他会话照此做）

### 共性说明

- 画廊表在 `YYZA/game/systems/gallery.rpy` 的 `CG_CATALOG`（dict，L24 起）。
- ⚠️ **`unlock_cg()` 只对已在 `CG_CATALOG` 的 id 生效**（实现是 `if cg_id in CG_CATALOG`）
  ⇒ **⛔ 不先进表，加了 unlock 也静默无效**（判据 35c）。
- ⚠️ **标题必须过玩家面四不**：⛔ 不剧透（分支名/层名/机制词）、⛔ 无开发者术语。
- ⚠️ 改 `.rpy` 后必跑 `tools/_verify_progress_doc.py`（判据 35z），
  `epilogue.rpy` 在行数基线内；`gallery.rpy` 不在基线内但改动后同样要 lint。
- ⚠️ 落盘建议用 `tools/wb_io.py` 的 `write_checked()`（自带 .bak＋行数/CRLF 校验＋失败回滚）。
- ⚠️ 提交时 pre-commit 门控 B 会自动跑「档1 行数基线」＋「档2 lint」，如实修不要 `--no-verify`。

### 条目

| # | cg_id | 建议标题 | 建议日期栏 | unlock 埋点位置（scene 之后） |
|---|---|---|---|---|
| 1 | `cg_e3_chapel_candles` | 烛火礼拜堂 | 尾声 | `n3_vote.rpy:392` 之后 |
| 2 | `cg_e3_manor_snow` | 雪夜苍鸦城 | 尾声 | `n3_vote.rpy:543` 之后 |
| 3 | `cg_e3_candle_extinguish` | 余烛 | 尾声 | `n3_vote.rpy:530` 之后 |
| 4 | `cg_k_art_chapel_cross` | 十字与烛阵 | ⚠️ 待核（跨 d1b_ch3/d8，建议「第八日」或「尾声」，按 `data/state_machine.json` 定） | `d8_l4_reveal.rpy:1798` 之后（后一处） |
| 5 | `cg_u_art_manor_sealed` | 封宅 | 尾声 | `d8_l4_reveal.rpy:1741` 之后 |
| 6 | `cg_n3_empty_chapel` | 空礼拜堂 | ⚠️ 待核（第九章，但该章正文未落盘，建议「尾声」） | `n3_vote.rpy:343` 之后 |

图片文件均在 `YYZA/game/images/cg/` 下，扩展名 **`.png`**（⛔ 别写成 .jpg）。

### 验收标准

1. `gallery.rpy` 的 `CG_CATALOG` 多 6 条，格式同既有条目：
   `"cg_xxx": ("标题", "日期栏", "cg_xxx.png"),`
2. 6 个 `unlock_cg("cg_xxx")` 埋点各就位（幂等，重复调无害）。
3. `renpy.exe "<YYZA目录>" lint` rc=0 且报告含 `Lint is not a substitute` 结尾句。
4. `python tools/_verify_progress_doc.py` EXIT=0（若改了 epilogue.rpy 行数，先同步基线）。
5. 真机或 `tools/test_wb_io.py` 不适用；**建议真机开一次图鉴页目视 6 张图能显示、标题正确**。

---

## 五、执行回填（其他会话填写）

| # | cg_id | 执行会话 | commit | 验收 |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |

---

## 六、⛔ 明确不做（避免其他会话重复劳动）

| 项 | 理由 |
|---|---|
| `cg_e3_servant_cross` 入画廊 | 源码注释明写「防剧透」，进画廊破坏刻意留白 |
| `cg_p10_prop_still_life` 入画廊 | P10 是未解事件，提前暴露 |
| `cg_n3_beiyings_deep_coat` / `long_coat` | 转场背影，收藏价值低 |
| `cg_ossuary_dark` / `cg_theater_tashima_clean` | 过程图（压暗底图／无血原版 Demo） |
| `cg_silhouette_*` 6 张 | 2026-09-13 主人裁定「不进档案」 |
| `cg_nohu_*` 46 个 | 《鸦》DLC 在途，归并行会话 |
| 角色特写 376 张 | 运行时自动并入并全开，不需要 scene |
| 删任何死资产 | 判据 28「死资产留着不删」（主人裁定） |

---

*生成：2026-10-14 · EVA · 依据 `tools/audit_cg_cross_v2_20261014.py` 全库扫描＋8 张图目视＋源码上下文核对*
"""

if text and "## 一、TL;DR" in text:
    print("文档已存在且含主体，跳过写入")
    raise SystemExit(0)

write_checked(DOC, BODY, eol if raw else "\n", backup_tag="cg_report",
              must_contain=("## 一、TL;DR", "cg_e3_servant_cross", "防剧透"),
              must_not_contain=())
print("完成")
