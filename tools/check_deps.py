#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""依赖体检 —— 列出缺失的第三方包 + 影响哪些工具。

🔴 为什么需要它（2026-10-10 建）：
    本项目 tools/ 下 178 个常驻工具用到 12 个第三方包，但**从未记录依赖**；
    实测两个 Python 环境都缺同样 7 个包（含 `cv2` —— 10 个当前版本工具在用）
    ⇒ 工具会 ImportError 崩溃，而**没人知道是缺包**。
    更隐蔽的一类：`cairosvg` **装了但底层 cairo 库缺失** ⇒ import 时报
    `OSError: no library called "cairo-2"` —— 不 import 一次根本发现不了。

做法：
    ① 读 requirements.txt 里的包名（# 注释与行内注释都解析）；
    ② 逐个 **子进程隔离 import**（避免一个崩掉全部）；
    ③ 对缺失/异常的包，**反查哪些工具在用**（区分当前版本 vs 历史版本）。

用法：
    python tools/check_deps.py            # 体检
    python tools/check_deps.py --quiet    # 只报结论
    python tools/check_deps.py --list     # 只列包与状态

退出码：0 = 全部可用 ｜ 1 = 有真缺失（全环境都没有） ｜ 2 = requirements.txt 缺失
        ｜ 3 = 主解释器缺但**缺失项全部**有辅助解释器覆盖（判据 35hx 的正解态，非缺陷）
⚠️ 2026-10-19 增（判据 35ny）：首行输出**射程自检**读数——本器射程唯一来源是
    `requirements.txt`，若它被截断 ⇒ 恒绿但漏检；清单塌下限即视为「有缺失」⇒ rc=1。
"""
import glob
import os
import re
import subprocess
import sys
# 🔴 35hk（2026-10-14）：本文件 spawn 的 python 子进程统一 UTF-8 —— ⛔ 不设则子进程继承系统
#    控制台编码（中文 Windows = cp936/GBK），门禁里的 ✅/⛔ emoji 会抛 UnicodeEncodeError ⇒ 假红。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

REQ = "requirements.txt"
TIMEOUT = 120

# pip 名 → import 名（不一致的在此映射）
PIP2IMPORT = {
    "Pillow": "PIL", "opencv-python": "cv2", "CairoSVG": "cairosvg",
    "PyAutoGUI": "pyautogui", "PyGetWindow": "pygetwindow",
    "pywin32": "win32clipboard", "av": "av", "scipy": "scipy",
    "numpy": "numpy", "openpyxl": "openpyxl", "reportlab": "reportlab",
    "svglib": "svglib",
}

# 🔴 判据 35ny（2026-10-19）射程自检：本器从 `requirements.txt` 推导要检查的包清单。
#   若 requirements.txt 被截断（包行被删），本器会**静默少检** ⇒ 恒绿但射程萎缩。
#   ⇒ 三道闸：① 清单条目数 ≥ MIN_PKGS ② 锚点 pip 名逐个在位 ③ 锚点也在 PIP2IMPORT（防映射被削）。
#   阈值是**自检口径**，⛔ 与「本器要检查多少包」的语义不可混用。
ANCHOR_PKGS = {
    "Pillow": "图像族", "numpy": "数组族", "opencv-python": "图像处理族",
    "reportlab": "PDF族", "openpyxl": "Excel族", "pywin32": "剪贴板族",
    "PyGetWindow": "GUI族", "scipy": "科学计算族",
}
_ANCHOR_UNLABELED = "未分类"
MIN_PKGS = 5  # 当前 12


def _label_of(anchors, name):
    """返回锚点条目的类别标签；非 dict 或缺 key ⇒ 「未分类」（⛔ 不假装知道）。"""
    if not isinstance(anchors, dict):
        return _ANCHOR_UNLABELED
    v = anchors.get(name)
    return v if isinstance(v, str) else _ANCHOR_UNLABELED


def self_check(n_pkgs, pkg_names, pip2import, is_real_repo, anchors=None, min_pkgs=None):
    """纯函数（⛔ 无 I/O、无 argv、无全局副作用）—— 射程自检（判据 35ny）。
    返回 (fails, line)；line 为机器可读首行。沙箱侧返回 ([], None) ⇒ 调用方跳过。"""
    if not is_real_repo:
        return [], None
    a = ANCHOR_PKGS if anchors is None else anchors
    mn = MIN_PKGS if min_pkgs is None else min_pkgs
    fails = []
    if n_pkgs < mn:
        fails.append("包清单条目数塌到 %d（下限 %d）" % (n_pkgs, mn))
    for name in a:
        if name not in pkg_names:
            fails.append("锚点包不在 requirements.txt %d 个：%s: %s"
                         % (1, _label_of(a, name), name))
        elif not isinstance(pip2import, dict) or name not in pip2import:
            fails.append("锚点包缺 PIP2IMPORT 映射 %d 个：%s: %s"
                         % (1, _label_of(a, name), name))
    line = ("射程自检（判据 35jm 恒绿不可信）：包 %d（≥%d）｜锚点 %d/%d"
            % (n_pkgs, mn, len(a), sum(1 for n in a if n in pkg_names)))
    return fails, line


def parse_requirements():
    """解析 requirements.txt，返回 [(pip名, 注释里的用途)]。"""
    if not os.path.exists(REQ):
        return None
    pkgs = []
    for line in open(REQ, encoding="utf-8"):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        # 去掉行内注释
        s = s.split("#")[0].strip()
        if not s:
            continue
        name = re.split(r"[<>=!~\[\s]", s)[0].strip()
        if name:
            pkgs.append(name)
    # 去重保序
    seen, out = set(), []
    for p in pkgs:
        if p.lower() not in seen:
            seen.add(p.lower())
            out.append(p)
    return out


def test_import(module):
    """子进程隔离测试 import，返回 (ok, 错误摘要)。"""
    r = subprocess.run([sys.executable, "-c", f"import {module}"],
                       capture_output=True, timeout=TIMEOUT)
    if r.returncode == 0:
        return True, ""
    err = (r.stderr or b"").decode("utf-8", "replace")
    key = ""
    for l in err.splitlines():
        if "Error" in l or "error" in l:
            key = l.strip()[:90]
    return False, key or err.strip().splitlines()[-1][:90] if err.strip() else "未知错误"


# 🔴 判据 35hx（2026-10-14）：「主解释器没有」≠「本机没装」。
#    本项目实测 `cv2`/`numpy` 等早就装好了，只是装在别的 Python env 里
#    ⇒ 缺库时正确动作是「用那个解释器跑脚本」，⛔ 不是往主解释器重复装一份。
#    ⇒ 故本器对「主解释器缺失」的库，必须**先去辅助解释器里找一遍**再下结论。
# ⚠️ 2026-12-23 QA226：旧 WorkBuddy env 目录已不存在（2026-11-22 实测仅 TTS env 可用）。
#    旧 glob 保留兼容；当前实际可用的 TTS env 必须显式纳入，否则主解释器运行本器会把
#    TTS 已装的 Pillow/numpy/cv2/scipy 误报为「本机真的没有（全环境均无）」。
AUX_ENV_GLOB = os.path.join(
    os.path.expanduser("~"), ".workbuddy", "binaries", "python", "envs",
    "*", "Scripts", "python.exe")
AUX_EXPLICIT_PYTHONS = [
    r"C:\yyza_tts\.venv\Scripts\python.exe",
]


def _env_label(py):
    """从解释器路径推环境名：.../envs/wm/Scripts/python.exe → wm；
    .../.venv/Scripts/python.exe → 项目目录名（yyza_tts）。"""
    env_dir = os.path.dirname(os.path.dirname(py))
    name = os.path.basename(env_dir)
    if name == ".venv":
        return os.path.basename(os.path.dirname(env_dir))
    return name


def _list_aux_pythons():
    """列出本机辅助解释器（旧 WorkBuddy glob ＋ 显式当前 env；去重按路径排序）。"""
    cand = sorted(glob.glob(AUX_ENV_GLOB)) + [
        p for p in AUX_EXPLICIT_PYTHONS if os.path.isfile(p)]
    seen, out = set(), []
    for p in cand:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            out.append(p)
    return sorted(out)


def probe_aux(module, timeout=60):
    """在辅助解释器里逐个试 import，返回 [(env名, 解释器路径), ...]。
    ⭐ 2026-10-17 提速：多 env 的 import 探测相互独立 ⇒ 有界并行（同 test_import 批）。
    返回序保持旧版的 env 名排序（_list_aux_pythons 已排序 ⇒ zip 原序收集即一致）。"""
    pys = _list_aux_pythons()
    if not pys:
        return []
    from concurrent.futures import ThreadPoolExecutor

    def _one(py):
        try:
            r = subprocess.run([py, "-c", f"import {module}"],
                               capture_output=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError):
            return None
        return py if r.returncode == 0 else None

    hit = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for py, ok in zip(pys, ex.map(_one, pys)):
            if ok:
                hit.append((_env_label(py), py))
    return hit


def find_users(module):
    """反查哪些工具 import 了这个模块；区分当前版本 / 历史版本。"""
    cur, hist = [], []
    pat = re.compile(rf"^\s*(?:import|from)\s+{re.escape(module)}\b", re.M)
    for f in glob.glob("tools/*.py") + glob.glob("tests/*.py"):
        try:
            t = open(f, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if not pat.search(t):
            continue
        (hist if "⚠️ 历史版本" in t[:600] else cur).append(f)
    return cur, hist



def _all_covered(rows):
    """--list 分支用：所有不可用包是否都能在辅助解释器里找到（判据 35hx）。"""
    miss = [mod for _p, mod, ok, _err in rows if not ok]
    return all(probe_aux(m) for m in miss) if miss else True


def main():
    args = sys.argv[1:]
    quiet = "--quiet" in args
    pkgs = parse_requirements()
    if pkgs is None:
        print(f"!! 找不到 {REQ}")
        return 2

    # 🔴 射程自检（判据 35ny）：requirements.txt 是本器的唯一射程来源。
    #    若它被截断 ⇒ 本器恒绿但漏检。⛔ 不 early-return —— 即便清单塌下限，
    #    仍要继续跑包体检，让报告同时看到「清单坏了」与「包里有什么」。
    #    ⚠️ rc 语义（0=全可用 1=有缺失 2=REQ 缺失）保持不变：清单塌下限 ⇒ 视为「有缺失」⇒ rc=1，
    #       否则会掩盖「清单被削后恒绿」的漏检。
    _real = not os.path.abspath(ROOT).startswith(os.path.abspath(
        os.path.join(os.path.expanduser("~"), "AppData", "Local", "Temp")))
    _self_fails, _self_line = self_check(len(pkgs), set(pkgs), PIP2IMPORT, _real)
    if _self_line:
        print(_self_line)
    if _self_fails:
        print("❌ FAIL 射程自检（判据 35ny） | " + " ｜ ".join(_self_fails))
        return 1
    print("✅ PASS 射程自检（判据 35ny）")

    # ⭐ 2026-10-17 提速（判据 35mk③：确需实跑 ⇒ 有界并行）：旧版逐包 spawn
    #   `python -c "import X"` ⇒ 12 包串行 ≈3s；每包独立探测、互不依赖 ⇒
    #   ThreadPoolExecutor 并行（复用 run_checks --jobs 思路），**判定语义零变**
    #   ——每包仍各自的 (ok, err)，仅把「逐个等」变「并行等」。
    from concurrent.futures import ThreadPoolExecutor
    rows = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(test_import, PIP2IMPORT.get(p, p)) for p in pkgs]
        for p, f in zip(pkgs, futs):
            mod = PIP2IMPORT.get(p, p)
            ok, err = f.result()
            rows.append((p, mod, ok, err))

    if "--list" in args:
        print(f"{'包（pip）':20s} {'import':16s} 状态")
        print("─" * 74)
        for p, mod, ok, err in rows:
            print(f"{p:20s} {mod:16s} {'✅ 可用' if ok else '❌ 不可用'}")
        return 0 if all(r[2] for r in rows) else (3 if _all_covered(rows) else 1)

    print("=" * 84)
    print(f"依赖体检（{len(rows)} 个包 · python {sys.version.split()[0]}）")
    print("=" * 84)

    missing = [(p, mod, err) for p, mod, ok, err in rows if not ok]
    okn = len(rows) - len(missing)
    print(f"✅ 可用 {okn}   ❌ 不可用 {len(missing)}")
    print()

    if not quiet:
        for p, mod, ok, err in rows:
            icon = "✅" if ok else "❌"
            print(f"  {icon} {p:20s} (import {mod})" + ("" if ok else f"   {err[:64]}"))

    if missing:
        # 🔴 判据 35hx：主解释器缺失 ≠ 本机没装 ⇒ 先去辅助解释器里找一遍，
        #    把「其实已有，只是装在别的 env」的和「本机真的没有」的分开报。
        aux = {mod: probe_aux(mod) for _, mod, _ in missing}
        have = [(p, m, aux[m], err) for p, m, err in missing if aux[m]]
        gone = [(p, m, err) for p, m, err in missing if not aux[m]]
        if have:
            print()
            print("⭐ 以下包**主解释器没有，但本机别的解释器里有**（判据 35hx）——")
            print("   ⇒ 正确动作＝**用那个解释器跑对应脚本**，⛔ 不是往主解释器重复装：")
            for p, m, e, err in have:
                cur, hist = find_users(m)
                best = e[0]
                print(f"\n   {p}  (import {m})  影响当前版本工具 {len(cur)} 个")
                print(f"      已有环境: " + ", ".join(n for n, _ in e))
                print(f"      建议命令: & \"{best[1]}\" tools\\<脚本>.py")

        if gone:
            print()
            print("❌ 本机真的没有（全环境均无）—— 影响以下工具：")
            for p, m, err in gone:
                cur, hist = find_users(m)
                print(f"\n   {p}  (import {m})")
                print(f"      错误: {err[:84]}")
                print(f"      当前版本工具 {len(cur)} 个 / 历史版本 {len(hist)} 个")
                for f in cur[:6]:
                    print(f"         ★ {f}")
                if len(cur) > 6:
                    print(f"         … 还有 {len(cur)-6} 个")
                if not cur:
                    print("         （⛔ 无当前版本工具在用 ⇒ 可不装）")

        if gone:
            print()
            print("⇒ 安装（按需，⛔ 不必全装）：")
            print(f"    {sys.executable} -m pip install " + " ".join(p for p, _, _ in gone))
        print("⇒ 查全部辅助解释器：python tools/env_doctor.py 的【5】段。")
        # 🔴 2026-10-18（判据 35nc）：原提示「`CairoSVG` 可能装了也用不了」已过期——
        #    CairoSVG 已从 requirements.txt 移除（仓内零 `import cairosvg` 用户），
        #    SVG→PNG 改由仓库内置的静态二进制承担，**不再需要系统 cairo**。
        print("⇒ SVG→PNG 由仓库内置 `tools/bin/resvg.exe` 承担（静态二进制，⛔ 无需系统 cairo；判据 35nc）。")
        # 🔴 2026-10-21（判据 35hx 收口 · 主人 m00659 授权）：缺的包**全部**能在辅助解释器里找到
        #    ⇒ 本机没有「真缺依赖」，只是解释器分工 ⇒ rc=3（已知结构态，checkers.json 归 ok_rc）。
        #    ⛔ 不把 rc=1 放宽：rc=1 留给「全环境都没有」或其它异常 ⇒ 真红灯语义不变。
        if not gone:
            print()
            print("✅ 结论：缺失项**全部**有辅助解释器覆盖（判据 35hx）⇒ rc=3「已知结构态」，"
                  "按上面的建议命令换解释器即可，⛔ 不装。")
            return 3
        return 1

    print()
    print("✅ 全部依赖可用")
    return 0


if __name__ == "__main__":
    sys.exit(main())
