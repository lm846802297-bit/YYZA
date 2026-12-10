# -*- coding: utf-8 -*-
"""《有翼之暗》开发进度看板生成器。

扫描游戏内资产目录 + 剧本章节 + 跑 check_rpy.py 质检，
更新 docs/00_看板与总览/开发进度.md 的**机器段数字**。

🔴 2026-10-03 行为变更（主人裁定「让脚本能安全只更数字」）：

    本脚本原本对看板做**全量覆写**（整份 open(...,"w")），
    而看板已长到 3400+ 行／近 290 个人工章节 —— 跑一次＝把全部历史
    章节清成脚本里写死的 HUMAN_BLOCK（约 90 行）。这是「音频 600／CG 505」
    两行数陈旧数十天的**真根因**：机器段事实上早已停用，谁也不敢跑。

    现在：
      默认（merge）＝ 只读回现有看板，**只替换白名单里那一格数字**，
                   其余逐字保留；改不动的（括注里嵌着数字的单元格）
                   一律 ⚠ 跳过并打印，绝不硬改。
      --full       ＝ **dry-run 预览（2026-10-08 主人点名「按你建议」后改的）**：
                   只把整份产物与现看板逐行 difflib、把 diff 打 stdout，⛔ **不写盘**。
                   原因：render_full 的产物已与现看板脱节（实测 4204 行看板 → 产物 40 行），
                   旧的整份覆写会一次删光 100+ 章历史账。保留预览只为「看一眼会差多少」。
                   ⛔ 预览路径不跑 check_rpy（它写 _check_rpy_latest.md），零文件副作用。

用法：
    python tools/progress_report.py        # 增量（默认，安全，唯一会写看板的路径）
    python tools/progress_report.py --full # 预览 diff（⛔ 不写盘、不起子进程）

机器自动段（资产计数 / 章节文件 / 质检）每次刷新即重写；
人工维护段（内容缺口 / 待拍板 / 待办清单）写死在下方 HUMAN_BLOCK，
merge 模式下原样保留。
"""
import os
import re
import sys
import glob
import subprocess
import datetime
import difflib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, "YYZA", "game")
IMAGES = os.path.join(GAME, "images")
TOOLS = os.path.join(ROOT, "tools")
DOC_OUT = os.path.join(ROOT, "docs", "00_看板与总览", "开发进度.md")

# 资产目标值。🔴 10-03（主人「按你建议」）：bg/cg 的旧目标 424／59 是 2026-09-14
# 的口径，实测 BG 440 ／ CG 511 早已远超，目标值已失去「达成度」意义（而且看板 §一
# 又写了个没有代码出处的 425，与 424 自相矛盾），故归 None —— 只显示实测，
# 不再判 ✅/❌。旧值留在此注释里作历史锚点。
#   旧值：bg=424（09-14 主声明 369+55）｜cg=59（09-14 雾中人影版 21 + 角色/场景 38）
#   spr 口径 2026-10-07 定 267（spr 96 ＋ spr/expr 154 ＋ spr/cl 17 ＝ 267，与 _verify_progress_doc.py:358 一致）；28/56/133 方案已于 2026-09-15 划掉，无需目标值
TARGET = {"bg": None, "spr": 267, "cg": None}

AUDIO_EXTS = {".ogg", ".wav", ".mp3", ".opus", ".flac"}
CG_EXTS = {".jpg", ".png", ".jpeg"}


def count_ext(folder, exts):
    if not os.path.isdir(folder):
        return 0
    return sum(1 for f in os.listdir(folder)
               if os.path.splitext(f)[1].lower() in exts)


def count_ext_recursive(folder, exts):
    """递归统计（素材库文件分布在多级子目录中）。"""
    if not os.path.isdir(folder):
        return 0
    n = 0
    for _, _, files in os.walk(folder):
        for f in files:
            if os.path.splitext(f)[1].lower() in exts:
                n += 1
    return n


def run_qa():
    """返回 ((fatal, warn, info), err)。"""
    try:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        out = subprocess.run(
            [sys.executable, os.path.join(TOOLS, "check_rpy.py"), GAME],
            capture_output=True, text=True, timeout=180,
            encoding="utf-8", env=env,
        ).stdout
    except Exception as e:  # noqa
        return None, "check_rpy 执行失败: %s" % e
    m = re.search(r"FATAL=(\d+)[^\d]*WARN=(\d+)[^\d]*INFO=(\d+)", out, re.S)
    if not m:
        return None, "无法解析 check_rpy 输出"
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))), None


def status(ok):
    return "✅" if ok else "❌"


def goal_status(cur, goal):
    """有目标就判 ✅/❌；目标为 None（旧目标已废）就显示「—」，不再硬判。

    🔴 10-03：bg/cg 目标置 None 后，直接 `cur >= None` 会抛 TypeError，
    故收敛到这一个函数，别在别处再裸写 `>= TARGET[...]`。
    """
    if goal is None:
        return "—"
    return "✅" if cur >= goal else "❌"


# ---------------------------------------------------------------- 人工维护段
# ⚠ 只在 --full（整份重写）时使用。merge 模式下这些章节由脚本逐行保留，
#   HUMAN_BLOCK 改动不会传播到看板 —— 要改看板正文请直接改 .md。
HUMAN_BLOCK = """
## 四、内容缺口（人工维护）

- 🔴 **原作第三～六章尚未改编**：剧本目前覆盖 序章 + 七/八章 + 九/十章 + 尾声，
  中段（一～六章）断档，剧情链路在 N1 后直跳第七章。
- ✅ **真透明底立绘 267 张已接入**（2026-10-07 口径收口：`spr` 96 ＋ `spr/expr` 154 ＋ `spr/cl` 17 ＝ 267；28/56/133 三套方案已于 2026-09-15 划掉）。角色特写 CG 仍缺（原 380 张改走 spr）。
- ⚠️ **UI 切图 / 音频** 美术缺口未补（UI 代码暗调皮肤 2026-09-11 已落地：gui.rpy 暗金调色 + notebook 五屏暗遮罩/暗金描边，可玩待切图）。
- ✅ **CG 首批已就位**：雾中人影版 21 张（R01-R21）2026-09-12 从 bg 迁出至 `images/cg/`，`images_cg.rpy` 声明，映射表 `design/art-bible/cg_命名映射表.csv`。角色特写 CG 仍缺（原 380 张改走 spr）。

## 五、待办清单（按阻塞优先级）

- [x] 立绘方案定档 —— 2026-09-15 划接 28/56/133，真透明底 267 张（96+154+17）已全量接入；余项仅切图/命名规范回填，不阻塞
- [ ] 原作三～六章改编（补内容 / 幕间衔接跳章）
- [x] CG 首批（雾中人影版 21 张）导入 `game/images/cg/`（2026-09-12）
- [ ] 角色特写 CG 抽取并导入 `game/images/cg/`（原 380 张改走 spr，按需回溯）
- [ ] UI 美术切图（代码暗调皮肤已就位；按 `docs/02_系统设计/UI切图规格清单.md` 逐条生产并接入）
- [ ] 音频资源接入
- [ ] 真机回归：每改 screen/脚本后 `renpy lint` + `launch_test.py`

## 六、已知风险与铁律

- Ren'Py 两静默坑已规避（子目录声明 / `declare_image` 只查根），靠 `images_bg.rpy` 别名机制。
- UI 唯一归属 `systems/notebook.rpy`（B 套）；A 套四件已停用 `.bak`，禁复活第二套。
- 禁用文件改名 `.bak` 同时需改同名 `.rpyc`，否则残留 `.rpyc` 仍加载。
- 空白时间/倒带系统已主动删除（主人裁定提升过显），勿复活。
"""


# ---------------------------------------------------------------- merge 段
def build_merge_specs(m):
    """白名单：[行首标识, split('|')列号, 新值, 旧值正则(or None), 片段正则(or None)]。

    🔴 铁律：只有当该格当前内容与判定正则对得上才替换；对不上就 ⚠ 跳过，绝不硬改。

    · 判定用 fullmatch（整格对上）＝ 整格替换；
    · 判定用 search + sub_re（第 5 项）＝ **只替换格内一段**，括注原样保留
      （适合「**FATAL=0 / WARN=9 / INFO=3**（2026-09-16 …历史轨迹…）」这种数字
      嵌在粗体块里、后面还挂长括注的格）。

    ⛔ 10-03 首跑曾误改、现明确**不进白名单**的一条（留人工）：
      · `| CG（雾中人影版）|`(§一)：看板那格是「雾中人影版批次 21/21」，脚本那格是
        「CG 总数 / 旧目标 59」—— 同名不同义，整格替换会把 21/21 冲掉。
      · `| CG（雾中人影版）|`(§一)：看板那格是「雾中人影版批次 21/21」，脚本那格是
        「CG 总数 / 旧目标 59」—— 同名不同义，整格替换会把 21/21 冲掉。

    ✅ `| 真透明底立绘 |`(§一) 已于 **2026-10-08 解禁进白名单**：原格是 `**267 张（…中文括注…）**`，
    粗体块里塞中文，纯数字粗体正则匹配不到才被排除；10-08 已把看板那格拆成「数字归数字、括注归括注」，
    正则立刻吃得下，走片段替换只换数字、括注原样保留。权威口径 **267** ＝ `spr`(96)＋`expr`(154)＋`cl`(17)，
    与 `images_spr_png.rpy` 声明数、`_verify_progress_doc.py:358` 基线一致；递归另有 **307**（再叠
    `outline/` 20 张剪影 ＋ `outline/_bak_` 20 张备份）——⛔ 两套口径并存不是冲突，剪影与 _bak_ 都不参与扫描。

    行首标识必须写到足够长（含路径反引号），避免误伤同前缀的别的行。
    """
    num_pure = r"\*\*[\d,]+\*\*"        # 形如 **505**
    num_bare = r"[\d,]+"                # 形如 376
    return [
        # ---- §一 总览 ----
        # 两条都是「数字嵌在粗体块里、后面挂长括注」，走片段替换只换数字
        ("| 背景 BG |", 2, "**%d**" % m["bg"], None, r"\*\*[\d,]+\*\*"),
        ("| 立绘（伪·无 alpha）|", 2, "%d 张" % m["spr_jpg"], None, r"[\d,]+ 张"),
        # ⚠ 字符类必须含字母 **且含等号**：段内是 WARN= / INFO= 三段英文带 =
        # ✅ 2026-10-08 解禁：§一 真透明底已拆成纯数字粗体块 -> 片段替换吃得下
        ("| 真透明底立绘 |", 2, "**%d**" % m["spr_png"], None, r"\*\*[\d,]+\*\*"),
        ("| 工程质检 |", 2, "**%s**" % m["qa_line"], None, r"\*\*FATAL=[A-Za-z\d =/]+\*\*"),
        # ---- §二 资产明细 ----
        ("| BG 背景 | `game/images/bg/`", 3, "**%d**" % m["bg"], num_pure, None),
        ("| 立绘（伪·无 alpha JPG）|", 3, str(m["spr_jpg"]), num_bare, None),
        ("| 真透明底立绘（PNG-24）|", 3, "**%d**" % m["spr_png"], num_pure, None),
        ("| CG | `game/images/cg/`", 3, "**%d**" % m["cg"], num_pure, None),
        ("| B 类人物特写 CG（转正）|", 3, str(m["cg_b"]), num_bare, None),
        ("| UI 切图 |", 3, "0", num_bare, None),
        ("| 音频 | `game/audio/bgm`", 3, m["audio_cell"], r"\*\*[\d,]+（[^）]*）\*\*", None),
        ("| 立绘素材库（原始）|", 3, str(m["lib_total"]), num_bare, None),
    ]


def merge_into_existing(existing_lines, m):
    """增量合并：只改白名单格子。返回 (new_lines, 报告行列表)。"""
    report = []
    out = list(existing_lines)
    todo = build_merge_specs(m)

    # 1) 时间戳（可选：没有就跳过，不强改）
    stamp = "> 最后刷新：**%s**" % m["now"]
    hit = [i for i, ln in enumerate(out) if ln.startswith("> 最后刷新：")]
    if hit:
        i = hit[0]
        if out[i] != stamp:
            out[i] = stamp
            report.append("  ✅ 时间戳 → %s" % m["now"])
    else:
        report.append("  ⚠ 未找到「> 最后刷新：」行，时间戳未改（看板已有自己的版头）")

    # 2) 白名单格子
    for prefix, idx, new, old_re, sub_re in todo:
        found = False
        for i, ln in enumerate(out):
            if ln.startswith(prefix) and ln.count("|") >= idx + 1:
                cols = ln.split("|")
                cur = cols[idx].strip()
                if sub_re is not None:
                    # 只换格内一段（数字嵌在粗体块里），括注保留
                    if re.search(sub_re, cur) is None:
                        report.append("  ⚠ %s 第%d列：找不到片段 %s，跳过" %
                                      (prefix.strip(), idx, sub_re))
                    else:
                        new_cur = re.sub(sub_re, new, cur)
                        if new_cur == cur:
                            report.append("  · %s 第%d列 已是 %s（无变化）" %
                                          (prefix.strip(), idx, new[:50]))
                        else:
                            cols[idx] = " " + new_cur + " "
                            out[i] = "|".join(cols)
                            report.append("  ✅ %s 第%d列：只换数字 → %s" %
                                          (prefix.strip(), idx, new_cur[:60]))
                elif re.fullmatch(old_re, cur):
                    if cur == new:
                        report.append("  · %s 第%d列 已是 %s（无变化）" %
                                      (prefix.strip(), idx, cur))
                    else:
                        cols[idx] = " " + new + " "
                        out[i] = "|".join(cols)
                        report.append("  ✅ %s 第%d列：%s → %s" %
                                      (prefix.strip(), idx, cur, new))
                else:
                    report.append("  ⚠ %s 第%d列：格式对不上（%r），跳过，请手工核" %
                                  (prefix.strip(), idx, cur[:40]))
                found = True
                break
        if not found:
            report.append("  ❌ %s 未找到该行，跳过" % prefix.strip())

    return out, report


# ---------------------------------------------------------------- 整份重写
def render_full(m):
    chs = m["chs"]
    md = []
    md.append("# 《有翼之暗》开发进度看板")
    md.append("")
    md.append("> 最后刷新：**%s** ｜ 自动段由 `tools/progress_report.py` 生成，人工段见下。" % m["now"])
    md.append("")
    md.append("## 一、总览")
    md.append("")
    md.append("| 维度 | 指标 | 状态 |")
    md.append("|---|---|---|")
    md.append("| 背景 BG | %d | %s |" % (m["bg"], goal_status(m["bg"], TARGET["bg"])))
    md.append("| 立绘（伪·无 alpha 已导入）| %d 张 | ✅ |" % m["spr_jpg"])
    md.append("| 真透明底立绘 | %d（口径已定 267 ＝ spr 96 ＋ spr/expr 154 ＋ spr/cl 17）| ✅ |" % m["spr_png"])
    # 🔴 10-08：原名「| CG（雾中人影版）|」是**同名不同义**——脚本算的是 CG 总数，而看板那格是雾中人影版批次 21/21。这与 :149-153 白名单里点名禁止的那条是同一形态，只因 merge 碰不到才没出事。改名让口径直接写在名字上。
    md.append("| CG（脚本口径 · 总数）| %d | %s |" % (m["cg"], goal_status(m["cg"], TARGET["cg"])))
    # 🔴 10-08：旧版写死「（ch01–ch03）」却用 len(chs) 当数 → 自相矛盾（ch01/02/03 三个文件早已不存在，脚本自己在 :317 都写了「别再信 ch0*.rpy」）。改为按真实扫描结果。
    md.append("| 剧本章节 | %d 个（%s ~ %s，按日切片）| ⚠️ 中段缺 |"
              % (len(chs), chs[0] if chs else "—", chs[-1] if chs else "—"))
    md.append("| 工程质检 | %s | %s |" % (m["qa_line"], status(m["qa_ok"])))
    md.append("")
    md.append("## 二、资产明细（机器扫描）")
    md.append("")
    md.append("| 资产 | 落位 | 当前数 | 目标 | 状态 |")
    md.append("|---|---|---|---|---|")
    md.append("| BG 背景 | `game/images/bg/` | %d | 旧目标 424（09-14 主声明 369+55，实测已超 16） | %s |" %
              (m["bg"], goal_status(m["bg"], TARGET["bg"])))
    md.append("| 立绘（伪·无 alpha JPG）| `game/images/spr/` | %d | 376 | ✅ 已导入，待真透明底 |" % m["spr_jpg"])
    # 🔴 TARGET["spr"] 的唯一消费者＝紧随其后的「目标」列（此前是写死的 267）。
    #    ⛔ 别改成 goal_status 硬判 ✅/❌：267 是**口径**不是**目标**——
    #    bg/cg 正是 10-03 主人裁定「旧目标已失去达成度意义」而置 None 的，
    #    接进 goal_status 后，以后删掉任何一张立绘都会让看板跳 ❌。
    md.append("| 真透明底立绘（PNG-24）| `game/images/spr/` | %d | %d | ✅ |" % (m["spr_png"], TARGET["spr"]))
    md.append("| CG | `game/images/cg/` | %d | 旧目标 59（09-14 雾中人影版 21 + 角色/场景 38，实测已超） | %s 1920x1080 场景类 CG（顶层口径，递归 1904 个文件含 QC 副产物） |" %
              (m["cg"], goal_status(m["cg"], TARGET["cg"])))
    md.append("| 音频 | `game/audio/bgm`+`sfx`+`voice` | %d（bgm %d + sfx %d + voice %d）| 92 旧口径 | ✅ |" %
              (m["audio_total"], m["bgm"], m["sfx"], m["voice"]))
    md.append("| 立绘素材库（原始）| `立绘/` | %d | — | 原料仓（当前目录已不存在 → 0）|" % m["lib_total"])
    md.append("")
    md.append("## 三、剧本章节（机器扫描）")
    md.append("")
    md.append("| 文件 | 覆盖原作 | 状态 |")
    md.append("|---|---|---|")
    # 🔴 10-08：旧版硬写 ch01/ch02/ch03 三行幻影（文件早已不存在）。改为按真实扫描结果生成；
    #   「覆盖原作」一列留 —，⛔ 脚本不臆造内容。
    for _f in chs:
        md.append("| `%s` | — | — |" % _f)
    md.append("")
    md.append("> ⛔ 覆盖原作一列需人工填，脚本不臆造（历史注记：旧表写死的 ch01/ch02/ch03 已作废）。")
    md.append("")
    md.append("> 扫描到章节文件：%s" % (", ".join(chs) if chs else "无"))
    md.append(HUMAN_BLOCK)
    md.append("---")
    md.append("")
    md.append("刷新命令：`python tools/progress_report.py`（增量）／`--full`（整份重写，⚠ 会清掉人工章节）")
    md.append("")
    return md


def _preview_full(m):
    """🔴 10-08：--full 的 dry-run 预览。

    只把 render_full 的产物与现看板逐行 difflib、把 diff 打 stdout。
    ⛔ 绝不写盘、不起 check_rpy 子进程（不生成 _check_rpy_latest.md）。
    """
    print("🔍 --full 预览模式：只打 diff，⛔ 不写盘、不起 check_rpy（不生成 _check_rpy_latest.md）")
    cur = []
    if os.path.exists(DOC_OUT):
        with open(DOC_OUT, "r", encoding="utf-8-sig", newline="") as f:
            cur = f.read().replace("\r\n", "\n").split("\n")
    preview = render_full(m)
    print("   现看板 %d 行 ｜ 预览产物 %d 行" % (len(cur), len(preview)))
    op = difflib.SequenceMatcher(None, cur, preview, autojunk=False).get_opcodes()
    keep = sum(i2 - i1 for tag, i1, i2, _, _ in op if tag == "equal")
    print("   逐行原样存活 %d 行 ｜ 会被删 %d 行 ｜ 会新增 %d 行"
          % (keep, len(cur) - keep, len(preview) - keep))
    for tag, i1, i2, j1, j2 in op:
        if tag == "equal":
            continue
        for l in cur[i1:i2]:
            print("      [-] %s" % l[:110])
        for l in preview[j1:j2]:
            print("      [+] %s" % l[:110])
    print("✅ 预览结束，未写盘。要真正更新数字请跑 `python tools/progress_report.py`（merge 增量）。")


def main():
    full = "--full" in sys.argv[1:]

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    bg = count_ext(os.path.join(IMAGES, "bg"), {".jpg", ".jpeg"})
    spr_jpg = count_ext(os.path.join(IMAGES, "spr"), {".jpg", ".jpeg"})  # 伪立绘(无alpha)
    # 🔴 真透明底必须与 `images_spr_png.rpy` 的声明数同口径（实测 267 ＝ 96＋154＋17）：
    #    只数顶层会漏掉 expr/（154）与 cl/（17）两个子目录 → 只算出 96，是错的。
    #    verify 用的就是 spr + expr + cl 三目录求和，这里对齐它。
    #    另有 20 个 spr_*_outline.png（未声明的剪影）与 20 个
    #    outline/_bak_20261001_before_rebake/ 备份不计入。
    spr_png = (count_ext(os.path.join(IMAGES, "spr"), {".png"})
               + count_ext(os.path.join(IMAGES, "spr", "expr"), {".png"})
               + count_ext(os.path.join(IMAGES, "spr", "cl"), {".png"}))
    cg = count_ext(os.path.join(IMAGES, "cg"), CG_EXTS)                   # 非递归，与 verify 口径一致
    lib_png = count_ext_recursive(os.path.join(ROOT, "立绘"), {".png"})
    lib_jpg = count_ext_recursive(os.path.join(ROOT, "立绘"), {".jpg"})
    # 🔴 别再信 ch0*.rpy：章节早已按日切片，现在叫 manor / d8_l4_reveal /
    #    d1_arrival …，旧 glob 恒返回 0（CH=0 就是这么来的）。改为扫整个 script/。
    chs = sorted(os.path.basename(f) for f in
                 glob.glob(os.path.join(GAME, "script", "*.rpy"))
                 if not f.endswith(".bak"))
    bgm = count_ext_recursive(os.path.join(GAME, "audio", "bgm"), AUDIO_EXTS)
    sfx = count_ext_recursive(os.path.join(GAME, "audio", "sfx"), AUDIO_EXTS)
    voice = count_ext_recursive(os.path.join(GAME, "audio", "voice"), AUDIO_EXTS)
    audio_total = bgm + sfx + voice

    # 🔴 2026-10-08 主人点名「按你建议」：--full 由「整份覆写」降级为 **dry-run 预览（零副作用）**。
    #   render_full 的产物已与现看板脱节（实测 4204 行看板 → 产物 40 行，会删光 100+ 章历史账），
    #   裸跑一次＝把整份账清成脚本写死的 HUMAN_BLOCK。
    #   ⚠ 本分支必须在 run_qa() **之前** return —— run_qa() 会起 check_rpy 子进程、
    #   并写 docs/03_质检与审计/_check_rpy_latest.md；预览既不写看板，也不该产生任何文件写入。
    if full:
        m = {
            "now": now, "bg": bg, "spr_jpg": spr_jpg, "spr_png": spr_png,
            "cg": cg, "cg_b": 376, "lib_total": lib_png + lib_jpg,
            "chs": chs, "qa_line": "（--full 预览：未跑 check_rpy）",
            "qa_line_full": "—", "qa_ok": None,
            "bgm": bgm, "sfx": sfx, "voice": voice, "audio_total": audio_total,
            "audio_cell": "**%d（bgm %d + sfx %d + voice %d）**" % (audio_total, bgm, sfx, voice),
        }
        _preview_full(m)
        return 0

    qa_res, qa_err = run_qa()

    qa_line = ("FATAL=%d / WARN=%d / INFO=%d" % qa_res) if qa_res else ("质检异常: %s" % qa_err)
    qa_ok = qa_res is not None and qa_res[0] == 0

    m = {
        "now": now, "bg": bg, "spr_jpg": spr_jpg, "spr_png": spr_png,
        "cg": cg, "cg_b": 376, "lib_total": lib_png + lib_jpg,
        "chs": chs, "qa_line": qa_line, "qa_line_full": "**%s**" % qa_line,
        "qa_ok": qa_ok,
        "bgm": bgm, "sfx": sfx, "voice": voice, "audio_total": audio_total,
        "audio_cell": "**%d（bgm %d + sfx %d + voice %d）**" % (audio_total, bgm, sfx, voice),
    }

    # ---------- 合并模式（默认，安全）----------
    if not full:
        if not os.path.exists(DOC_OUT):
            print("⚠ 看板不存在，退化为整份重写")
            lines = render_full(m)
        else:
            # 🔴 newline=""：保留原样换行符，下面自己判原文件的行尾风格
            with open(DOC_OUT, "r", encoding="utf-8", newline="") as f:
                raw = f.read()
            nl = "\r\n" if "\r\n" in raw else "\n"
            existing = raw.replace("\r\n", "\n").split("\n")
            before = len(existing)
            lines, report = merge_into_existing(existing, m)
            print("[merge] 白名单合并结果：")
            for r in report:
                print(r)
            print("[merge] 行数 %d → %d（人工章节逐字保留）" % (before, len(lines)))
            if len(lines) != before:
                print("🔴 行数意外变化！未写盘，请人工排查")
                return 1
    else:
        # 🔴 10-08：--full 已在上方走 _preview_full() 并 return，这里不可达；
        #   保留分支只为结构完整（真要落盘得先由主人显式改回）。
        lines = render_full(m)

    # 🔴 写盘必须保住原文件的行尾风格：文本模式默认会把 \n 翻成 \r\n
    #    （Windows newline=None → os.linesep），把整篇看板 EOL 一改，
    #    git diff 会整文件飘红、真实改动被盖住。10-03 已经踩过一次。
    os.makedirs(os.path.dirname(DOC_OUT), exist_ok=True)
    out_txt = "\n".join(lines)
    # 原文件是 CRLF 就回 CRLF，是 LF 就回 LF（merge / full 两种模式一视同仁）
    nl = "\n"
    if os.path.exists(DOC_OUT):
        with open(DOC_OUT, "rb") as _f:
            _head = _f.read(65536)
        if b"\r\n" in _head:
            nl = "\r\n"
    if nl == "\r\n":
        out_txt = out_txt.replace("\n", "\r\n")
    with open(DOC_OUT, "w", encoding="utf-8", newline="") as f:
        f.write(out_txt)
    print("已写入: %s" % DOC_OUT)
    print("BG=%d  SPR_JPG=%d  SPR_PNG=%d  CG=%d  AUDIO=%d(bgm%d+sfx%d+voice%d)  CH=%d  QA=%s" %
          (bg, spr_jpg, spr_png, cg, audio_total, bgm, sfx, voice, len(chs), qa_line))
    return 0


if __name__ == "__main__":
    sys.exit(main())
