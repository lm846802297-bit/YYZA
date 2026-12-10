#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""tools/ctrl_art_backup_dirs.py —— `check_art_backup_dirs.py` 的阳性对照（判据 35tm／35mi）

用途：证明门禁**真的会红**、且**只在扫描面内**才红。
  ① 阳性：沙箱里造 `角色A/表情差分/_重出_20261023/x.png`（批次目录族、在扫描面内）⇒ 期望 rc=1 并点名该目录
  ② 阴性：同一沙箱再造 `角色A/表情差分/_新版全身/x.png`（`SKIP_SEG` 内）⇒ 期望仍只看①那一条，②不算高危
  ③ 阴性：把整个沙箱指到扫描面外（`--src` 指向别处）⇒ 期望 rc=0（不误报）
⛔ 全程只在 tempfile 里造目录，不触碰真实 `美术/`。

🔴 2026-11-07（判据 36bp 同族 · ⑤a 分诊）：被检器**契约里 rc=2 ＝「量不到」**
   （`checkers.json` 已登记 `env_rc:[2]`：缺 PIL／找不到导入器 ⇒ 环境不满足）。
   本对照原先只认 1/0 两态 ⇒ 缺 PIL 时三条全报 FAIL，元门禁 ⑤a 只能归「未分类」硬判。
   ⇒ 现补 ENV 分支：rc=2 时**把被检器的 ENV 原因原样透传**并退出 1，
   由 ⑤ 的 `env_miss` 识别器归 ENV（⛔ 不计 FAIL），⛔ 不把「缺库」冒充成对照成立。
   实测对照：主 python（缺 PIL）⇒ rc=1 但输出含 `No module named 'PIL'`（ENV）；
   带 PIL 的解释器 ⇒ 3/3 PASS。
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from safe_rmtree import cleanup_safe, rmdir_safe  # 判据 35tw：audit hook 会打断裸 rmtree，⛔ 别改回 shutil.rmtree

# 🔴 判据 35hk／check_encoding_guard：spawn 子进程前必须先给 UTF-8 环境，
#    否则子进程 stdout 落 GBK，被检器一 print「✅／⛔」即 UnicodeEncodeError（假红）。
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check_art_backup_dirs.py")
PY = sys.executable


def run(art, src):
    r = subprocess.run(
        [PY, CHECKER, "--art", art, "--src", src],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    if not os.path.exists(CHECKER):
        print("[ctrl] 缺被检器：%s" % CHECKER)
        return 2
    sandbox = tempfile.mkdtemp(prefix="ctrl_artbak_")
    try:
        face = os.path.join(sandbox, "角色A", "表情差分")
        hot = os.path.join(face, "_重出_20261023")
        safe = os.path.join(face, "_新版全身")
        os.makedirs(hot, exist_ok=True)
        os.makedirs(safe, exist_ok=True)
        for d in (hot, safe):
            with open(os.path.join(d, "x.png"), "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)

        rc1, out1 = run(sandbox, sandbox)
        # 🔴 rc=2 ＝ 被检器「量不到」（其契约：env_rc:[2]）⇒ 本对照无从判定。
        #    ⛔ 判「成立」＝放水；⛔ 判「不成立」＝把缺库冒充成真缺陷。
        #    ⇒ 透传 ENV 原因，交上层识别器归 ENV（判据 36bp／35st）。
        if rc1 == 2:
            _m = re.search(r"No module named '([A-Za-z0-9_.]+)'", out1)
            print("[ctrl] ⏭ ENV：被检器 rc=2（量不到，非布局违规）⇒ 本对照跳过")
            for _l in [x for x in out1.strip().splitlines() if x.strip()][-3:]:
                print("        | %s" % _l)
            print("[ctrl] ENV 原因：%s" % ("缺依赖 %s" % _m.group(1) if _m
                                           else "rc=2 未给模块名（见上行被检器输出）"))
            print("RESULT: ENV")
            return 1
        ok1 = (rc1 == 1 and "高危" in out1 and "_重出_20261023" in out1 and "_新版全身" not in out1.split("高危")[-1])
        print("[ctrl] ①阳性 rc=%d 期望1 ｜ 点名高危目录=%s ｜ SKIP_SEG 未误报=%s ｜ %s"
              % (rc1, "_重出_20261023" in out1, "_新版全身" not in out1.split("高危")[-1],
                 "OK" if ok1 else "FAIL"))

        # ② 把 `_重出_` 改名成 SKIP_SEG 内的名字 ⇒ 无高危（rc=0）
        hot2 = os.path.join(face, "_新版全身")
        shutil.move(os.path.join(hot, "x.png"), os.path.join(hot2, "y.png"))
        rmdir_safe(hot)   # 判据 35tw：os.rmdir 同样触发 audit hook（⛔ 无 ignore_errors 可兜）
        rc2, out2 = run(sandbox, sandbox)
        ok2 = (rc2 == 0 and "无高危" in out2)
        print("[ctrl] ②阴性（仅剩 SKIP_SEG 目录）rc=%d 期望0 ｜ %s" % (rc2, "OK" if ok2 else "FAIL"))

        # ③ 扫描面指到别处 ⇒ 沙箱内目录全部「扫描面外」⇒ rc=0
        other = tempfile.mkdtemp(prefix="ctrl_artbak_src_")
        try:
            rc3, out3 = run(sandbox, other)
            ok3 = (rc3 == 0)
            print("[ctrl] ③阴性（扫描面外）rc=%d 期望0 ｜ %s" % (rc3, "OK" if ok3 else "FAIL"))
        finally:
            cleanup_safe(other)

        allok = ok1 and ok2 and ok3
        print("RESULT: %s" % ("PASS" if allok else "FAIL"))
        return 0 if allok else 1
    finally:
        cleanup_safe(sandbox)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
