"""角色台词量基线（Ren'Py lint `--by-character` · 纯读数筛查器）。

为什么建：本仓 49 个命名角色（2026-11-15 lint --by-character 实测），此前「某角色台词是否被写少／某角色是否整章缺席」只能凭印象翻。
来源＝`参考资料/开源仓库借鉴清单_全游戏开发.md` §二十三·C·3（Ren'Py 官方 cli 文档 `--by-character`）。

🔴 本器是 screen（读数基线，⛔ 非门禁）：
  - 台词量多少是**创作／节奏选择**，不是错误 ⇒ 不设阈值、不硬判红。
  - ⛔ 唯一硬红＝扫描面空（lint 未加载到台词统计，判据 35ny：分母 0 恒绿最危险）。
  - 角色名形态是设计事实，⛔ 不得改剧本去迁就本器。

调用 Ren'Py 用 `check_lint.py` 同款（判据 36cg 同批）：
  - proj＝`YYZA`（**项目根**，不是 `YYZA/game`——传错会导致 charastats 全空，见借鉴清单 §二十三·C·3 取证）。
  - `SDL_VIDEODRIVER=offscreen`（本机无头，35lt·补4）。
  - 判 PASS 的凭据＝输出里出现 `Character Statistics` 且有非空 `* ` 行。

用法:
    python tools/check_char_dialogue_baseline.py            # 跑 lint --by-character 并打印基线
    python tools/check_char_dialogue_baseline.py --quiet    # 只报结论
    python tools/check_char_dialogue_baseline.py --raw      # 打印完整 lint 输出
    python tools/check_char_dialogue_baseline.py --top 20   # 只看前 N（默认 15）
"""
# 判据 35hz 同批：print 含非 GBK 字符（📋/✅/⏎），须给编码护栏防 GBK 管道自崩（check_lint.py 同款）。
# -*- coding: utf-8 -*-
import argparse
import ctypes
import os
import re
import subprocess
import sys
import tempfile
import time

from contextlib import contextmanager

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    import find_renpy as _fr  # noqa: E402  复用 RENPY_CANDIDATES（tools/ 在 sys.path）
except Exception:  # pragma: no cover
    _fr = None

RENPY_CANDIDATES = [
    r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe",
    r"C:\RenPy\renpy-8.5.3-sdk\renpy.exe",
]
# 🔴 proj＝项目根 YYZA（Ren'Py 自动定位其下 game/）；传 YYZA/game 会让 charastats 全空。
PROJ = "YYZA"
TIMEOUT = 300

# 一条角色行：`* <name> has <blocks> block(s) of dialogue, containing <words> words and <chars> characters.`
RENPY_LINT_MUTEX = "Local\\YYZA_renpy_lint"


@contextmanager
def renpy_lint_mutex(timeout_ms=180000):
    """串行化本仓所有 `renpy.exe lint` 调用（命名互斥量，跨进程）。"""
    if os.name != "nt":
        yield
        return
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    h = k32.CreateMutexW(None, False, RENPY_LINT_MUTEX)
    if not h:
        yield
        return
    try:
        rc = k32.WaitForSingleObject(h, timeout_ms)
        if rc not in (0x0, 0x80):  # WAIT_OBJECT_0 / WAIT_ABANDONED
            raise TimeoutError("renpy lint mutex timeout")
        yield
    finally:
        k32.ReleaseMutex(h)
        k32.CloseHandle(h)


CHAR_ROW = re.compile(
    r"\*\s+(?P<name>.+?)\s+has\s+(?P<blocks>[\d,]+)\s+blocks?\s+of\s+dialogue,\s+"
    r"containing\s+(?P<words>[\d,]+)\s+words\s+and\s+(?P<chars>[\d,]+)\s+characters\."
)


def find_renpy():
    if _fr is not None and hasattr(_fr, "find_renpy"):
        return _fr.find_renpy()
    for c in RENPY_CANDIDATES:
        if os.path.exists(c):
            return c
    return None


def parse_character_stats(out):
    """从 lint 输出解析角色台词量，返回 list[dict]（name/blocks/words/chars，按 blocks 降序）。

    返回空 list ⇒ 扫描面空（不可信，判据 35ny）。
    """
    rows = []
    for m in CHAR_ROW.finditer(out):
        rows.append({
            "name": m.group("name"),
            "blocks": int(m.group("blocks").replace(",", "")),
            "words": int(m.group("words").replace(",", "")),
            "chars": int(m.group("chars").replace(",", "")),
        })
    rows.sort(key=lambda r: (r["blocks"], r["words"]), reverse=True)
    return rows


def check(args):
    renpy = find_renpy()
    if not renpy:
        print("!! 找不到 renpy.exe —— 检查 RENPY_CANDIDATES")
        return 3
    quiet = getattr(args, "quiet", False)
    raw = getattr(args, "raw", False)
    topn = getattr(args, "top", 15) or 15

    env = dict(os.environ)
    env["SDL_VIDEODRIVER"] = "offscreen"
    # 🔴 单次 lint 偶发没有 Character Statistics（并行 Ren'Py 进程抢缓存所致）；
    #    空读数不等于基线为零，重试最多 3 次，只有持续空才判 FAIL。
    out = err = ""
    rows = []
    for attempt in range(1, 4):
        try:
            # The character scan also initializes Ren'Py save tokens.
            with renpy_lint_mutex(), tempfile.TemporaryDirectory(prefix="yyza-char-lint-", ignore_cleanup_errors=True) as saves:
                env["RENPY_PATH_TO_SAVES"] = saves
                r = subprocess.run([renpy, os.path.abspath(PROJ), "lint", "--by-character"],
                                   capture_output=True, timeout=TIMEOUT, env=env)
        except subprocess.TimeoutExpired:
            if attempt == 3:
                print("!! lint --by-character 超时（%ds）" % TIMEOUT)
                return 3
            time.sleep(1.0)
            continue
        except TimeoutError:
            print("!! 等待 renpy lint 互斥量超时")
            return 3
        out = (r.stdout or b"").decode("utf-8", "replace")
        err = (r.stderr or b"").decode("utf-8", "replace")
        rows = parse_character_stats(out)
        if rows or "Traceback" in out or "Traceback" in err:
            break
        if attempt < 3:
            time.sleep(1.0)
    if raw:
        print("=" * 78)
        print(out)
        if err.strip():
            print("--- stderr ---")
            print(err)
        print("=" * 78)
    if "Traceback" in out or "Traceback" in err:
        print("❌ lint --by-character 崩溃（Traceback）：")
        for l in (err or out).splitlines():
            if "Error" in l or "error" in l:
                print("   ", l.strip()[:100])
        return 1

    # 🔴 扫描面空 ⇒ 不可信（判据 35ny）：正常应有数十个角色；已重试 3 次仍空才到这里。
    if not rows:
        print("❌ FAIL —— Character Statistics 为空（lint 未加载到台词统计，不可信）")
        if "Character Statistics" not in out:
            print("   输出里没有 Character Statistics 段（--by-character 未生效？）")
        else:
            print("   段在但无 * 行 ⇒ 所有台词未落到任何角色（含 narrator）")
        print("   自检：本器 proj=%r（须为项目根，不是 game/）；SDL_VIDEODRIVER=offscreen" % PROJ)
        return 1
    if not quiet:
        total_blocks = sum(x["blocks"] for x in rows)
        named = [x for x in rows if x["name"] != "narrator"]
        narr = next((x for x in rows if x["name"] == "narrator"), None)
        print("📋 角色台词量基线（lint --by-character · 默认语言 · 共 %d 个统计对象）" % len(rows))
        if narr:
            print("   narrator（旁白）＝ %s blocks" % format(narr["blocks"], ","))
        print("   命名角色＝ %d 个 · 合计 %s blocks（含旁白总 %s）"
              % (len(named), format(sum(x["blocks"] for x in named), ","),
                 format(total_blocks, ",")))
        print("   —— Top %d（按 blocks 降序；读数随时点漂移，⛔ 引用须带时刻）——" % topn)
        for x in rows[:topn]:
            print("   %-22s %6d blocks  %6d words  %7d chars"
                  % (x["name"], x["blocks"], x["words"], x["chars"]))
        if len(rows) > topn:
            print("   …还有 %d 个（用 --top N 看，或 --raw 看全量）" % (len(rows) - topn))
    print("✅ PASS —— 角色台词量基线已取（%d 个统计对象，非空 ⇒ 可信）" % len(rows))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args()
    raise SystemExit(check(args))


if __name__ == "__main__":
    main()
