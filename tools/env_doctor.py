#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""env_doctor.py —— 一键环境自检（给任何 agent / 新会话 10 秒摸清本机开发环境）

为什么存在
----------------------------------------------------------------------------
并行 agent 干活时反复踩两个环境坑：
  ① 撞到 ModuleNotFoundError 就盲目 `pip install`——把已有库重复装，
     或装进另一个 Python 运行时（装了也白装）；
  ② 找不到 Ren'Py SDK 位置，或用 `python renpy.py` 被 SDK 拒绝
     （SDK 只认 renpy.exe / renpy.sh，见「You may be using a system install of python」）。
本脚本一次报全：Python 解释器路径、Ren'Py SDK 位置与 lint 正确姿势、
本机 TTS、12 个常用库的可用性与缺失影响面（复用 check_deps.py 的权威输出）。

⛔ 本器原本非 checkers.json 门禁（纯环境探测）；2026-10-19 主人授权登记为 **screen**
   —— 只因它【5】段的 aux 清单是硬编码的，若被削会静默少报 ⇒ 射程自检（判据 35ny）失败时返回 1。
✅ 只读探测，零写入，秒级返回。

用法：python tools/env_doctor.py
退出码：0 = 正常 ｜ 1 = 射程自检失败（硬编码 aux/probe 清单被削，判据 35ny）
"""
import glob
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 🔴 判据 35ny（2026-10-19）射程自检：本器【5】段的辅助解释器清单是**硬编码**的
#   （不在任何登记表里）⇒ 若被删，env_doctor 会静默少报，而没人发现清单本身被削。
#   ⇒ 三道闸：① 清单条目数 ≥ MIN_AUX ② 锚点 env 逐个在位 ③ 探测模块数 ≥ MIN_PROBE。
#   ⚠️ 本器**非 checkers.json 门禁**（纯探测，无 PASS/FAIL 语义），此处只打印自检行，
#       ⛔ 不改变退出码（探针失败也不许 raise）。
ANCHOR_AUX = {
    r"C:\Users\84680\.workbuddy\binaries\python\envs\wm\Scripts\python.exe": "去水印族（旧 env，仅保留兼容）",
    r"C:\Users\84680\.workbuddy\binaries\python\envs\ocr\Scripts\python.exe": "OCR族（旧 env，仅保留兼容）",
    r"C:\yyza_tts\.venv\Scripts\python.exe": "TTS 现役 env（2026-12-23 QA228 纳入锚点）",
}
ANCHOR_AUX_LABEL = "辅助解释器"
_ANCHOR_UNLABELED = "未分类"
MIN_AUX = 3
MIN_PROBE = 5
PROBE_MODULES = ("numpy", "cv2", "PIL", "scipy", "reportlab")


def self_check(aux_paths, probe_modules, is_real_repo, anchors=None,
               min_aux=None, min_probe=None):
    """纯函数（⛔ 无 I/O、无 argv、无全局副作用）—— 射程自检（判据 35ny）。
    返回 (fails, line)；line 为机器可读行。沙箱侧返回 ([], None) ⇒ 调用方跳过。"""
    if not is_real_repo:
        return [], None
    a = ANCHOR_AUX if anchors is None else anchors
    mna = MIN_AUX if min_aux is None else min_aux
    mnp = MIN_PROBE if min_probe is None else min_probe
    fails = []
    if len(aux_paths) < mna:
        fails.append("辅助解释器清单条目数塌到 %d（下限 %d）" % (len(aux_paths), mna))
    for p in a:
        if p not in aux_paths:
            fails.append("锚点环境不在清单 %d 个：%s: %s"
                         % (1, _label_of(a, p), p))
    if len(probe_modules) < mnp:
        fails.append("探测模块数塌到 %d（下限 %d）" % (len(probe_modules), mnp))
    line = ("射程自检（判据 35jm 恒绿不可信）：aux %d（≥%d）｜锚点 %d/%d｜probe %d（≥%d）"
            % (len(aux_paths), mna, len(a),
               sum(1 for p in a if p in aux_paths), len(probe_modules), mnp))
    return fails, line


def _label_of(anchors, name):
    """返回锚点条目的类别标签；非 dict 或缺 key ⇒ 「未分类」（⛔ 不假装知道）。"""
    if not isinstance(anchors, dict):
        return _ANCHOR_UNLABELED
    v = anchors.get(name)
    return v if isinstance(v, str) else _ANCHOR_UNLABELED


def main():
    print("=" * 78)
    print("环境自检（env_doctor）｜项目根:", ROOT)
    print("=" * 78)

    # 🔴 射程自检（判据 35ny）：【5】段的 aux 清单是本器硬编码的，⛔ 无登记表保护。
    #    这里先把清单抽成变量以便喂给 self_check。
    aux = [
        (r"C:\Users\84680\.workbuddy\binaries\python\envs\wm\Scripts\python.exe",
         "WorkBuddy 去水印 env（cv2+numpy+PIL+reportlab 就位）"),
        (r"C:\Users\84680\.workbuddy\binaries\python\envs\imgproc\Scripts\python.exe",
         "WorkBuddy 图像处理 env"),
        (r"C:\Users\84680\.workbuddy\binaries\python\envs\ocr\Scripts\python.exe",
         "WorkBuddy OCR env"),
        (r"C:\Users\84680\.workbuddy\binaries\python\envs\default\Scripts\python.exe",
         "WorkBuddy 默认 env"),
        (r"C:\yyza_tts\.venv\Scripts\python.exe", "TTS env（numpy/scipy/sklearn）"),
    ]
    _real = not os.path.abspath(ROOT).startswith(os.path.abspath(
        os.path.join(os.path.expanduser("~"), "AppData", "Local", "Temp")))
    _fails, _line = self_check([p for p, _ in aux], PROBE_MODULES, _real)
    _self_ok = True
    if _line:
        print(_line)
        _self_ok = not _fails
        print("✅ PASS 射程自检（判据 35ny）" if _self_ok
              else "❌ FAIL 射程自检（判据 35ny） | " + " ｜ ".join(_fails))

    # ① Python 解释器
    print("\n【1】Python 解释器（⛔ pip 必须用它装；装错运行时＝白装）")
    print("    " + sys.executable)
    print("    版本:", sys.version.split()[0])
    print('    正确安装姿势: "{}" -m pip install <包名>'.format(sys.executable))

    # ② Ren'Py SDK
    print("\n【2】Ren'Py SDK（lint／真机验证用）")
    sdk_exe = None
    fixed = r"C:\RenPy\renpy-8.5.3-sdk\renpy.exe"
    if os.path.isfile(fixed):
        sdk_exe = fixed
    else:
        hits = sorted(glob.glob(r"C:\RenPy\renpy-*\renpy.exe"))
        if hits:
            sdk_exe = hits[-1]
    if sdk_exe:
        print("    ✅ 找到:", sdk_exe)
        game = os.path.join(ROOT, "YYZA", "game")
        print("    lint 命令（PowerShell，约 30–60 秒，正常有错也 exit 0，只看 report 行）:")
        print('      & "{}" --lint "{}"'.format(sdk_exe, game))
        print("    ⛔ 别用 `python <SDK>\\renpy.py`——SDK 会拒绝系统 Python（提示改用 renpy.exe）。")
    else:
        print("    ❌ C:\\RenPy\\ 下未找到 renpy.exe——请向主人确认 SDK 实际位置，⛔ 别全盘乱搜")

    # ③ 本机 TTS
    print("\n【3】本机 TTS（IndexTTS2）")
    tts = r"C:\yyza_tts"
    print(("    ✅ 在: " if os.path.isdir(tts) else "    ❌ 不在: ") + tts)

    # ④ 库可用性 —— 复用 check_deps.py 的权威输出（含缺失包影响面反查）
    print("\n【4】常用库可用性（复用 tools/check_deps.py 的完整报告）")
    cd = os.path.join(ROOT, "tools", "check_deps.py")
    try:
        # ⛔ 子进程必须继承 PYTHONIOENCODING=utf-8（判据 35hk）：
        #    否则 check_deps 在 GBK 控制台下以 GBK 编码写 stdout，这里再按 utf-8 读/打印会撞 UnicodeEncodeError。
        child_env = dict(os.environ, PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, cd], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=child_env)
        out = (r.stdout or "") + (r.stderr or "")
        for line in out.splitlines():
            if line.strip():
                print("    " + line)
    except Exception as e:  # noqa: BLE001 — 探针自身不许崩
        print("    ⚠️ check_deps 调用失败:", e)

    # ⑤ 辅助解释器 —— 某些库只装在特定 env 里（2026-10-14 立 · 判据 35hx）
    print("\n【5】辅助解释器（⛔ 别急着重装：先看库是不是已经装在别的 env 里了）")
    aux_found = 0
    for exe, label in aux:
        if not os.path.isfile(exe):
            continue
        probe = ("import sys;"
                 "m=[]\n"
                 "for n in ('numpy','cv2','PIL','scipy','reportlab'):\n"
                 "    try:\n"
                 "        __import__(n); m.append(n)\n"
                 "    except Exception: pass\n"
                 "print(sys.version.split()[0], ','.join(m))")
        try:
            # 同 35hk：给子进程 UTF-8 环境（防 GBK 回退）
            child_env = dict(os.environ, PYTHONIOENCODING="utf-8")
            r = subprocess.run([exe, "-c", probe], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=60,
                               env=child_env)
            info = (r.stdout or "").strip() or "（探测失败）"
        except Exception as e:  # noqa: BLE001 — 探针自身不许崩
            info = "（探测异常: %s）" % e
        aux_found += 1
        print("    ✅ %s" % exe)
        print("       %s → py %s" % (label, info))
    if not aux_found:
        print("    （未发现已知辅助解释器；如某库在本机装过但主解释器 import 不到，")
        print("      用 `Get-ChildItem C:\\ -Directory -Recurse -Filter cv2` 找它落在哪个 env）")

    print("\n⛔ 铁律：装库前先看【4】（缺哪个装哪个，不必全装）；"
          "已列「✅ 可用」的库再报 import 错＝运行时不对，回看【1】换对解释器，"
          "⛔ 不要重复 pip install。")
    print("⭐ 先看【5】：库**已装在别的 env**时，正确动作是**用那个解释器跑**"
          "（例：cv2/PIL 走 TTS env，见【5】），⛔ 不是往主解释器再装一份。")

    # 退出码（判据 35ny）：0 = 正常 ｜ 1 = 射程自检失败（硬编码清单被削）。
    # ⛔ 探针探测失败不 raise、不改退出码；只有自检失败才红（让「清单被削」被 screen 抓到）。
    return 0 if _self_ok else 1


if __name__ == "__main__":
    sys.exit(main())
