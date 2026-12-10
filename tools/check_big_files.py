#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""仓库卫生检查 —— 防「大文件 / 外发分享包」再次入库。

🔴 为什么需要它（2026-10-10 第四轮体检取证）：
    实测 `.git` **5.8 GB**（比工作区 6.2 GB 还大），pack 内 blob **6017 MB**，
    其中 `.png` 3776 MB / `.jpg` 1331 MB。
    ⭐ 更贵的是**已入库的外发产物**：
      · `design/视频过场需求包_修复版_20261004.md` **68.3 MB**
        —— 自述「包含外包需求文档 + 所有依赖素材（**base64 内联**）」
        「用途：**一键分享给 AI 视频生成服务**」⇒ **是外发产物，不是源**
      · `美术/有翼之暗_人物设定集.pdf` **73.0 MB** / `场景美术集.pdf` **38.9 MB**
        —— `%PDF-1.4 ReportLab Generated` ⇒ **生成产物**
    ⇒ 它们**永久留在 git 历史**（删了也还在），clone/备份/换机器都变慢。
    ⛔ 而 `.gitignore` **完全没有大文件防护规则** ⇒ 同类会**继续入库**。

⭐ 本检查器的定位（按「把自觉判据转成机器判据」）：
    **不阻断**（`screen` 类），只**报告 + 建议**——因为「哪些大文件该入库」是
    **主人裁定**，⛔ 不是检查器能决定的（35ba：不做未批准的顺带操作）。

判据：
    ① **已入库的 >SIZE_MB 文件** ⇒ ⚠️ 报告（附「是否可重生成」判断）
    ② **base64 内联的 .md**（`data:image/...;base64,` 出现 ≥N 次）⇒ ⚠️ 报告
       （判据：这类文件是**分享包**，源＝需求文档 + 素材目录）
    ③ **未跟踪的 >SIZE_MB 文件** ⇒ ℹ️ 提示（占磁盘，但不影响仓库）
    ④ **.gitignore 是否含大文件防护规则** ⇒ ⚠️ 若无需补

用法：
    python tools/check_big_files.py            # 全部检查
    python tools/check_big_files.py --tracked  # 只看已入库的
    python tools/check_big_files.py --json

退出码：0 = 无已入库大文件 ｜ 1 = 有（须裁定）｜ 2 = 环境问题
"""
import glob
import json
import os
import re
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

SIZE_MB = 10                     # 大文件阈值
B64_MIN = 5                      # base64 内联次数阈值（≥ 视为分享包）
B64_MAX_MB = 100                 # 检查 base64 的**上限**（避免读超大文件拖慢；超限者由①覆盖）
SKIP_DIRS = {".git", "node_modules", "dsh-runtimes", "__pycache__"}

# 已知「有意保留」的大文件（主人裁定过 / 属正式资产）——⛔ 白名单需留痕
WHITELIST = {
    # 例：正式美术资产（游戏运行时需要）
    "YYZA/game/fonts/SourceHanSerifSC-Regular.otf": "正式字体资产（游戏运行时需要）",
    "YYZA/game/fonts/SourceHanSerifSC-Light.otf": "正式字体资产（游戏运行时需要）",
    "YYZA/game/audio/bgm/bgm_dvorak_american.flac": "正式 BGM 资产",
    "YYZA/game/audio/bgm/bgm_mystery_escape.mp3": "正式 BGM 资产",
    "YYZA/game/audio/sfx/sfx_bird.wav": "正式音效资产",
    # 2026-10-14 补（REVIEW 处置）：以下 4 个 BGM 与上列同性质 —— 均为被 .rpy 真实引用的
    # 运行资产，非草稿/冗余。取证＝`git grep -l -- <名> -- YYZA` 命中 9/4/4/4 个文件：
    #   bgm_journey        → data/audio_map.rpy + script/d1_arrival.rpy / d4_sizuma.rpy /
    #                        d5_makkato.rpy / d7_church.rpy + systems/audio_system.rpy /
    #                        gallery.rpy（＋2 个 .rpy_bak_20261001_p07）
    #   bgm_schubert_tod   → audio_map.rpy + screens/evidence_chain.rpy / script/d6_kagamigi.rpy / gallery.rpy
    #   bgm_ultimate_confront → audio_map.rpy + script/epilogue.rpy / audio_system.rpy / gallery.rpy
    #   bgm_hall_gothic    → audio_map.rpy + script/d1_arrival.rpy / d3_amine.rpy / gallery.rpy
    "YYZA/game/audio/bgm/bgm_journey.mp3": "正式 BGM 资产（9 文件引用）",
    "YYZA/game/audio/bgm/bgm_schubert_tod.ogg": "正式 BGM 资产（4 文件引用）",
    "YYZA/game/audio/bgm/bgm_ultimate_confront.mp3": "正式 BGM 资产（4 文件引用）",
    "YYZA/game/audio/bgm/bgm_hall_gothic.mp3": "正式 BGM 资产（4 文件引用）",
    # 2026-12-11 主人「按建议做」裁定：正式环境音，audio_map AMBIENCE["rain"] 引用；
    #   10.2MB 属源文件体积，压缩会改音频指纹/响度表，故保留原件并登记。
    "YYZA/game/audio/sfx/ambience_rain.mp3":
        "正式环境音资产（audio_map AMBIENCE[\"rain\"] 引用；主人 2026-12-11 裁定保留原件）",
}


_TRACKED_SET = None


def _tracked_set():
    """一次取全表「已入库路径」（判据 35ss·补 · 慢器第三招：批量子进程）。

    旧实现每碰一个大文件就 spawn 一次 `git ls-files --error-unmatch` ——
    实测本仓 49 次子进程 ≈ 0.6s（profile：`CreateProcess` 50 次）。
    改单次 `git ls-files -z`（NUL 分隔、不转义非 ASCII）⇒ 1 次子进程。
    ⚠️ `git ls-files` 输出的是**相对当前目录**的路径（与下面 `os.walk(".")` 同口径）。
    """
    global _TRACKED_SET
    if _TRACKED_SET is None:
        try:
            out = subprocess.run(["git", "ls-files", "-z"],
                                 capture_output=True).stdout
            _TRACKED_SET = {x.decode("utf-8", "replace").replace("\\", "/")
                            for x in out.split(b"\0") if x}
        except OSError:
            _TRACKED_SET = set()
    return _TRACKED_SET


def is_tracked(p):
    ts = _tracked_set()
    if ts:
        return p in ts
    # 兜底：git 取不到全表（非 git 仓库／git 缺失）⇒ 回到逐条问，⛔ 别静默判「未入库」
    return subprocess.run(["git", "ls-files", "--error-unmatch", p],
                          capture_output=True).returncode == 0


def _has_b64_marker(p):
    """分块扫 `b"data:image/"` ＝ **超集预筛**（判据 35ss·补；⛔ 不改判定，正则仍跑全文）。

    本仓 1,101 个 `.md` 里绝大多数根本不含内联图，旧实现一律
    `open(...).read()` 全文解码 ＋ `re.findall` —— 实测其中还有 68 MB 的
    需求包 `.md`（B64_MAX_MB=100 放行）⇒ 纯属白掰。命中者才解码走原判据。
    """
    prev = b""
    try:
        with open(p, "rb") as fh:
            while True:
                chunk = fh.read(4 << 20)
                if not chunk:
                    return False
                if b"data:image/" in (prev + chunk):
                    return True
                prev = chunk[-16:]      # 跨块边界兜住（16 B > 标记长度 12 B）
    except OSError:
        return False


def scan():
    tracked_big, untracked_big, b64md = [], [], []
    # ⚠️ Windows 保留名文件（nul/con/aux…）会让 os.path.relpath 抛
    #    `ValueError: path is on mount '\\\\.\\nul'` ⇒ 必须先跳过
    #    （本项目实测存在 `nul`；见 windows-recycle-delete skill 的「保留名」节）
    RESERVED = {"nul", "con", "aux", "prn"} | {f"com{i}" for i in range(1, 10)} \
        | {f"lpt{i}" for i in range(1, 10)}
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f.lower() in RESERVED:
                continue                      # ⛔ 跳过保留名
            p = os.path.join(root, f)
            # ⭐ 判据 35ss·补：`os.walk(".")` 出来的 p 本就以 "./" 开头 ⇒ 直接切前缀即可
            #    得相对路径。旧实现每文件调一次 `os.path.relpath`（profile：31,882 次
            #    relpath → 318,820 次 normcase/LCMapStringEx，≈0.5s）纯属浪费。
            rel = p.replace("\\", "/")
            if rel.startswith("./"):
                rel = rel[2:]
            try:
                sz = os.path.getsize(p)
            except OSError:
                continue
            if sz > SIZE_MB * 1024 * 1024:
                (tracked_big if is_tracked(rel) else untracked_big).append((sz, rel))
            # base64 内联的 .md（分享包）
            # ⚠️ 判据演进（2026-10-10）：原先要求 `sz > 1MB` 才检查 ⇒
            #    **小的 base64 分享包会被漏掉**（实测沙盒 216 B 的分享包未被发现）。
            #    ✅ 改为：**只要含 base64 内联就检查**（大小阈值只用于「大文件」报告）。
            #    ⚠️ 但加**上限**（B64_MAX_MB）避免读超大文件拖慢：
            #       分享包通常几 MB~几十 MB；超过上限的**已由①大文件报告覆盖**。
            # ⚠️ 判据演进（2026-10-14 · 主人 m02578）：本段只报**已入库**的分享包
            #    —— ② 的标题与建议都是「已入库 ⇒ 永久留在历史 ⇒ 须裁定」，
            #    故必须 `is_tracked` 过滤。否则 `git rm --cached` 之后文件仍在磁盘，
            #    会被继续当成「已入库」报 ⇒ 永远清不掉（实测：需求包 untrack 后
            #    仍出现在 ②，rc 仍为 1）。未入库者已由 ③「未跟踪大文件」覆盖。
            #    ⚠️ 顺序要紧：先数 base64（纯内存），**确认是分享包之后**才调
            #    `is_tracked`（会 spawn `git`）—— 否则每个 .md 都要起一个 git 进程。
            if f.endswith(".md") and sz <= B64_MAX_MB * 1024 * 1024:
                # ⭐ 判据 35ss·补：先用**超集预筛**（分块扫 bytes）——命中才全文解码走原判据。
                #    本仓 1,101 个 .md 绝大多数不含内联图，旧实现却一律全文 decode＋
                #    re.findall（已知还有 68 MB 的需求包 .md）⇒ 白摔。
                try:
                    if not _has_b64_marker(p):
                        continue
                    t = open(p, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                n = len(re.findall(r"data:image/[a-z]+;base64,", t))
                if n >= B64_MIN and is_tracked(rel):
                    b64md.append((sz, rel, n))
    tracked_big.sort(reverse=True)
    untracked_big.sort(reverse=True)
    b64md.sort(reverse=True)
    return tracked_big, untracked_big, b64md


def gitignore_has_guard():
    if not os.path.exists(".gitignore"):
        return False, []
    t = open(".gitignore", encoding="utf-8", errors="replace").read()
    rules = [l.strip() for l in t.split("\n") if l.strip() and not l.strip().startswith("#")]
    guard = [r for r in rules if any(k in r for k in
             ("需求包", "外发包", "分享包", "_temp", "*.pdf", "assets_archive"))]
    return bool(guard), guard


def main():
    args = sys.argv[1:]
    tracked_big, untracked_big, b64md = scan()
    has_guard, guard_rules = gitignore_has_guard()

    if "--json" in args:
        print(json.dumps({
            "tracked_big": [{"mb": round(s / 1048576, 1), "path": p} for s, p in tracked_big],
            "untracked_big": [{"mb": round(s / 1048576, 1), "path": p} for s, p in untracked_big],
            "base64_md": [{"mb": round(s / 1048576, 1), "path": p, "n": n} for s, p, n in b64md],
            "gitignore_guard": guard_rules,
        }, ensure_ascii=False, indent=2))
        return 1 if tracked_big else 0

    print("=" * 92)
    print(f"仓库卫生检查（大文件阈值 {SIZE_MB} MB）")
    print("=" * 92)

    # ① 已入库大文件
    print(f"\n① 🔴 已入库的 >{SIZE_MB}MB 文件：{len(tracked_big)} 个"
          f"（⛔ 永久留在 git 历史）")
    actionable = []
    for s, p in tracked_big:
        wl = WHITELIST.get(p)
        tag = f"  ✅ 白名单：{wl}" if wl else "  ⚠️ 须裁定"
        if not wl:
            actionable.append((s, p))
        print(f"   {s/1048576:8.1f} MB  {p[:70]}{tag}")

    # ② base64 内联分享包
    print(f"\n② 🔴 base64 内联的 .md（分享包，源在别处）：{len(b64md)} 个")
    for s, p, n in b64md:
        print(f"   {s/1048576:8.1f} MB  内联 {n} 处  {p[:64]}")
    if b64md:
        print("   ⭐ 判据：文件头自述「一键分享给 AI 视频生成服务」⇒ **外发产物，非源**")
        print("      ⇒ 建议：源＝需求说明 md ＋ 素材目录；分享包可**按需重生成**")

    # ③ 未跟踪大文件
    if "--tracked" not in args:
        print(f"\n③ ℹ️ 未跟踪的 >{SIZE_MB}MB 文件：{len(untracked_big)} 个"
              f"（占磁盘，⛔ 不影响仓库）")
        for s, p in untracked_big[:12]:
            print(f"   {s/1048576:8.1f} MB  {p[:70]}")
        if len(untracked_big) > 12:
            print(f"   …还有 {len(untracked_big)-12} 个")

    # ④ .gitignore 防护
    print(f"\n④ .gitignore 大文件防护规则："
          f"{'✅ 有 ' + str(guard_rules) if has_guard else '❌ 无'}")
    if not has_guard:
        print("   ⚠️ 建议补规则（防同类再入库）：")
        print("      # 外发分享包（base64 内联素材，可按需重生成）")
        print("      design/视频过场需求包_修复版_*.md")
        print("      # 生成的大 PDF 画册（可重生成：美术/有翼之暗_人物cg/make_pdf.py ／ tools/make_scene_artbook.py）")
        print("      美术/*设定集*.pdf")
        print("      美术/*美术集*.pdf")
        print("      # 外部版权参考书（仅本地阅读，⛔ 不入库）")
        print("      脚本/原作/借鉴作品/*.pdf")
        print("      ⛔ 别用 `*外发包*.md` —— 会误伤 12KB 的")
        print("         design/art-bible/案发现场CG_外发包_v3_20260919.md（非大文件、须跟踪）")

    # 结论
    print()
    print("=" * 92)
    total_bad = len(actionable) + len(b64md)
    if total_bad or not has_guard:
        print(f"⚠️ 发现 {len(actionable)} 个已入库大文件 + {len(b64md)} 个分享包"
              f"；.gitignore 防护：{'有' if has_guard else '无'}")
        print("   ⛔ 本检查器**只报告不修改**（清理/改写历史属主人裁定范围，见 35ba）")
        print("   ⇒ 建议处置（按风险升序）：")
        print("      ① 补 .gitignore 规则（零风险，防未来）")
        print("      ② `git gc --aggressive` 收紧（中风险，不改历史）")
        print("      ③ `git filter-repo` 剔除历史大文件（高风险，**改写历史**）")
        return 1
    print("✅ 无已入库大文件，且 .gitignore 有防护")
    return 0


if __name__ == "__main__":
    sys.exit(main())
