#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""驱动鸦 DLC 音频探针（2026-10-25）。

为什么要这个驱动器而不是直接跑 renpy.exe：
  ① Windows 下 renpy.exe 是 GUI 程序，直接调用拿不到 stdout；
  ② 必须同时设 `RENPY_SKIP_MAIN_MENU=1`，否则引擎停在主菜单、`start` 根本不执行
     （2026-10-25 实测：只传 YYZA_NOHU_AUDIO_PROBE 时 rc=0 且零产物）；
  ③ 必须用 subprocess 的 env 精确传变量（bash export 在 renpy.exe 上不生效）。
"""
import io
import os
import subprocess
import sys
import time

PROJ = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\YYZA"
SDK = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"
SDK_DIR = r"C:\Renpy\renpy-8.5.3-sdk"
OUT = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）"
RESULT = os.path.join(OUT, "_nohu_audio_probe.txt")
LOG = os.path.join(OUT, "outputs", "_nohu_audio_probe_run.log")

# 清旧产物（⛔ 别让上一轮的 PASS 冒充本轮）
# 说明：这是「先删后跑」的探针产物复位，不是文本写盘 ⇒ 不适用 wb_io.write_checked。
#   产物由探针（Ren'Py 侧 python 块）用 io.open 直接写，故此处只负责删旧。
for f in (RESULT,):
    try:
        os.remove(f)
    except OSError:
        pass

env = dict(os.environ)
env["YYZA_NOHU_AUDIO_PROBE"] = "1"
env["RENPY_SKIP_MAIN_MENU"] = "1"

os.makedirs(os.path.dirname(LOG), exist_ok=True)
t0 = time.time()
# 用 PIPE 接子进程输出，再由下面的 write_checked 落盘（⛔ 不用 open(..., "wb")：
# 判据 35hz/35ia 要求脚本写盘过 wb_io 校验；直接 open wb 会让 check_write_guard 判红）
proc = subprocess.Popen([SDK, PROJ], cwd=SDK_DIR, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, env=env)
try:
    out, _ = proc.communicate(timeout=420)
    rc = proc.returncode
except subprocess.TimeoutExpired:
    proc.kill()
    out, _ = proc.communicate()
    rc = -1
    print("!! 探针超时（420s）", file=sys.stderr)
dt = time.time() - t0
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wb_io import write_checked
log_text = (out or b"").decode("utf-8", "replace")
# 🔴 2026-10-26 修：Windows 下 renpy.exe 是 GUI 程序，stdout 本就为空 ⇒
#   `write_checked` 会判「写入了空内容」并 RuntimeError 回滚，**即使探针已成功产出 RESULT**。
#   实证：本轮 09:38／09:45 两次都拿到 40KB 产物且 RESULT=PASS，却被这里的异常盖掉。
#   ⇒ 空日志改写成一行占位说明（仍走 wb_io 校验，保持判据 35hz/35ia 的写盘纪律）。
if not log_text.strip():
    log_text = "[空] renpy.exe 为 GUI 程序，stdout 无输出属正常；以 RESULT 产物为准。"
write_checked(LOG, log_text, "\n", backup_tag="nohuprobe")

print("renpy rc=%s  用时 %.1fs" % (rc, dt))
if os.path.exists(RESULT):
    print("产物: %s" % RESULT)
    size = os.path.getsize(RESULT)
    print("大小: %d 字节" % size)
    sys.exit(0)
else:
    print("!! 无产物，查 %s" % LOG, file=sys.stderr)
    try:
        with io.open(LOG, "r", encoding="utf-8", errors="replace") as f:
            tail = f.read()[-3000:]
        print("---- 日志尾 ----\n" + tail, file=sys.stderr)
    except OSError:
        pass
    sys.exit(1)
