#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""tools/check_eol_corruption.py —— 行尾双重转换污染门禁（判据 35hz）

## 为什么需要它

事故形态：写盘函数对**已含 CRLF 的文本**又做 replace("\n", "\r\n")
 ⇒ 每个 \r\n 变 \r\r\n。Python 通用换行把 \r\r\n 读成**两个换行**
 ⇒ 按行号取证的一切工具读到**翻倍的行数**。

2026-10-15 实证：3 个 .rpy（manor／epilogue／d1b_ch3）被污染 ⇒
 · `_verify_progress_doc.py` 假漂移 10 处（行号全部"恰好翻倍"，如 R11 1005→2001）
 · `check_doc_vs_impl`／`check_observation_actions`／`check_my_text_style` 三器连带假红
 ⇒ 一修（归一回 LF）四处全绿。**四个红灯＝一个根因**。
 ⛔ Ren'Py 仍照常跑（不崩）⇒ lint 与运行时都抓不到，只能靠字节扫描。

## 判据

文件内容出现 **连续两个回车字节 b"\r\r"** ⇒ 违规（正常文本不会出现）。
 ⛔ 扫的是**字节**不是文本 ⇒ 文档里字面写的 `\r\r\n`（反斜杠+r，如本文件 docstring）
 **不会**被误判（那是 0x5C 0x72，不是 0x0D）。
 ⛔ **二进制载荷除外**：文件若含 NUL 字节（b"\x00"）⇒ 判为二进制 ⇒ 跳过。
   2026-10-17 实证：`tools/_prof_clue.json` **实为 pickle**（未跟踪、`.gitignore:144` 忽略），
   其 `BINFLOAT` 的 8 字节负载天然出现 `\r\r` ⇒ 本器假红（真因不是行尾事故）。
   跳过数以 `⏭️ 跳过二进制 N 个` **显式披露**（判据 35gw 族：盲区须披露，⛔ 不静默放过）。

## 已知「非源码产物」瞬时红（2026-10-25 记 · 判据 35hz 补）

`tools/_*_probe_result.txt` 等**探针运行产物**（`.gitignore:148` 的 `tools/_*.txt` 已忽略、
非源码、行号取证不适用）若被某次探针的写盘路径污染，本器会报红。
**2026-10-25 实证**：`tools/_framevar8_probe_result.txt`（mtime 06:51）曾报 `\r\r`，
同一文件被并行会话重写后**自行消失**（同日复测本器 0 违规）⇒ 属**瞬时**红，
⛔ 不是源码事故。处置顺序：① 等写盘方重写后复测（多为瞬时）；② 若长期复发 ⇒
**先修写盘方**（探针应走 `wb_io.write_checked`）；③ 实在无法修才按上例**逐条点名**
进 `SKIP_RELS`（⛔ 不写宽 glob，35gw）。本轮据此判定「不改判据面」。

## 用法

    python tools/check_eol_corruption.py            # 扫仓库根
    python tools/check_eol_corruption.py <root>     # 扫指定根（阳性对照沙箱用）

输出：违规行 `FAIL ①行尾双重转换污染 <相对路径>（\r\r = N 处）`，末行 `RESULT: PASS|FAIL`。
退出码＝违规文件数（0＝干净）。
⛔ 只读，绝不改工作区（判据 35fw）。
"""
import io
import os
import sys

# 🔴 35hk：GBK 控制台下 print ⛔／✅ 会 UnicodeEncodeError ⇒ 门禁自崩被判 CRASH。
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

EXTS = (".rpy", ".py", ".md", ".txt", ".json", ".csv", ".cfg", ".ini", ".toml",
        ".yaml", ".yml", ".gitattributes", ".gitignore", ".editorconfig")
# 资源／二进制／沙箱目录：只按目录名跳过（⛔ 不用宽 glob，避免误伤同名目录）
SKIP_DIRS = {".git", "__pycache__", "_st_ctrl", "_stale", "probes_archive",
             ".trash", "node_modules", "images", "audio", "video", "fonts",
             # 2026-10-26（主人 m01476 裁定）：agent 临时草稿区，写盘方不是本仓库
             # 的会话（实测 .box-agent-scratch/clraw.txt 13 处 \r\r）⇒ 逐条点名排除。
             ".box-agent-scratch"}
# ⛔ 生成物／归档副本：**逐条点名**排除（判据 35gw：排除过滤器最易误伤 ⇒ 白名单点名，
#    ⛔ 不写宽 glob）。这些是 Ren'Py 运行时缓存或历史导出，非源码，写盘方不是本仓库的会话。
#    2026-10-15 实测：shaders.txt 系列含 \r\r 系 Ren'Py 自身生成，修了也会被重写 ⇒ 只排除。
#    2026-10-16 补：探针目录（tests/_*_probe|_*_sweep）用 shutil.copytree 克隆主项目
#    ⇒ 其内 YYZA/game/cache 就是主项目 cache 的副本（同源同病）⇒ 逐条点名豁免
#    （判据 35ik：并行在途产物⛔不动——修了下次跑探针会被 Ren'Py 重写）。
SKIP_RELS = {
    "YYZA/game/cache",
    "YYZA/game/data/cache",
    "tools/_verify",
    "outputs",
    # 2026-10-20：`tools/_verify/*` 两个镜像副本按其陈旧状态归档至
    # `tools/_archive_bak_20261020/`（移动非删除）⇒ 镜像内的 Ren'Py 运行时
    # cache（game/cache/shaders.txt，\r\r 系引擎自身生成）随之外带；
    # 与上面 `tools/_verify` 条目同源同理，逐条点名豁免（⛔ 不写宽 glob）。
    # ⚠️ 今后若再有归档目录带入镜像/产物副本，按此先例点名补一行。
    "tools/_archive_bak_20261020",
    # 探针克隆副本（同源同病：Ren'Py 运行时 cache，见上注）
    # 2026-11-10：`tools/_nohu_map_shot` 是 `tools/run_nohu_map_shot.py`（探针）
    # 用 copytree 克隆主项目后的截图沙箱，其内 `YYZA/game/cache/shaders.txt`
    # 由 Ren'Py 引擎自身写出（7 处 \r\r）⇒ 写盘方是引擎、修了下次跑探针必然重写，
    # 按上文先例逐条点名豁免（判据 35ik/35gw，⛔ 不写宽 glob）。
    "tools/_nohu_map_shot/YYZA/game/cache",
    "tests/_ep_func_probe/YYZA/game/cache",
    "tests/_fin_jump_probe/YYZA/game/cache",
    "tests/_screen_sweep/YYZA/game/cache",
    "tests/_transform_sweep/YYZA/game/cache",
    # 2026-11-22：rt_d1／rt_tab 沙箱的 shaders.txt 同源（Ren'Py 引擎写出 \r\r），
    #   写盘方是引擎、修了下次跑探针必然重写 ⇒ 按上文先例逐条点名（35ik/35gw）。
    "tests/_rt_d1/YYZA/game/cache",
    "tests/_rt_tab/YYZA/game/cache",
}
# 2026-11-16：`YYZA/log.txt` 是 Ren'Py lint 每次重写的引擎产物（实测 `\r\r\n`），
#   写盘方是引擎、修了下次跑 lint 必然重写 ⇒ 按上文生成物先例逐条点名排除。
#   ⛔ 只排这一个文件，⛔ 不写宽 glob（35gw）。
SKIP_FILES = {
    "YYZA/log.txt",
}


def scan_bytes(data):
    """纯内存判定（供阳性对照／单测直接调用）：返回 \r\r 出现次数。"""
    return data.count(b"\r\r")


def looks_binary(data):
    """含 NUL 字节 ⇒ 二进制载荷（⛔ 文本行尾规则不适用）。

    2026-10-17 立：`tools/_prof_clue.json`（实为 pickle）内含 BINFLOAT 的 8 字节
    负载 ⇒ 天然出现 b"\x00" 与 b"\r\r" ⇒ 本器假红。
    """
    return b"\x00" in data


def scan_root(root):
    """扫 root 下文本文件，返回 [(相对路径, \r\r 次数), ...]（已排序 · 兼容旧接口）。"""
    return scan_root_stats(root)[0]


def scan_root_stats(root):
    """同 scan_root，另返回跳过的二进制文件数 ⇒ (hits, n_binary_skipped)。"""
    hits = []
    n_bin = 0
    skip_abs = set(os.path.normpath(os.path.join(root, r)) for r in SKIP_RELS)
    for base, dirs, files in os.walk(root):
        # 🔴 2026-10-29 补：**探针克隆沙箱按前缀跳过**。
        #   真机探针 tests/_lakeboat_v2_probe* 用 copytree 克隆主项目，Ren'Py 运行后会在
        #   YYZA/game/cache/ 写出双重转换污染的 shaders.txt（引擎自身生成，修了下次跑会被重写）。
        #   沙箱名历史上带时间戳（跑 N 次留 N 个）⇒ 无法逐条点名，故按前缀判。
        #   ⚠️ 只匹配 tests/ 下以 _lakeboat_v2_probe 开头的目录，⛔ 不放宽到任意下划线前缀。
        #   同理由见 SKIP_RELS 里 tests/_*_probe/YYZA/game/cache 那几条（判据 35ik/35gw）。
        dirs[:] = [d for d in dirs
                   if d not in SKIP_DIRS
                   and not (d.startswith(("_lakeboat_v2_probe", "_storage_shot", "_rt_keyboard"))
                            and base.rstrip("/\\").endswith("tests"))
                   and os.path.normpath(os.path.join(base, d)) not in skip_abs]
        if os.path.normpath(base) in skip_abs:
            continue
        for fn in files:
            if not fn.lower().endswith(EXTS):
                continue
            p = os.path.join(base, fn)
            rel = os.path.relpath(p, root).replace("\\", "/")
            if rel in SKIP_FILES:
                continue
            try:
                with open(p, "rb") as f:
                    data = f.read()
            except OSError:
                continue
            if looks_binary(data):
                n_bin += 1
                continue
            n = scan_bytes(data)
            if n:
                hits.append((os.path.relpath(p, root).replace("\\", "/"), n))
    return sorted(hits), n_bin


def main(argv):
    root = argv[1] if len(argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not os.path.isdir(root):
        print("FAIL ①扫描根不存在：%s" % root)
        print("RESULT: FAIL")
        return 1
    hits, n_bin = scan_root_stats(root)
    for rel, n in hits:
        print("FAIL ①行尾双重转换污染 %s（\\r\\r = %d 处；判据 35hz：写盘前须先归一 \\r\\n→\\n，"
              "或直接用 tools/wb_io.py 的 write_checked）" % (rel, n))
    print("扫描根：%s ｜ 违规文件 %d 个 ｜ 跳过二进制 %d 个" % (root, len(hits), n_bin))
    print("RESULT: %s" % ("FAIL" if hits else "PASS"))
    return len(hits)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
