#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""驱动鸦 DLC 音频探针（2026-10-25；2026-12-25 QA246 修基线保护）。

为什么要这个驱动器而不是直接跑 renpy.exe：
  ① Windows 下 renpy.exe 是 GUI 程序，直接调用拿不到 stdout；
  ② 必须同时设 `RENPY_SKIP_MAIN_MENU=1`，否则引擎停在主菜单、`start` 根本不执行
     （2026-10-25 实测：只传 YYZA_NOHU_AUDIO_PROBE 时 rc=0 且零产物）；
  ③ 必须用 subprocess 的 env 精确传变量（bash export 在 renpy.exe 上不生效）。

QA246（2026-12-25）修：
  原实现启动前 `os.remove(RESULT)`，而 `_nohu_audio_probe.txt` 已入库 ⇒
  Ren'Py 启动失败就会删掉历史基线。现在改为「快照 → 运行 → 比对字节 → 还原」：
  ① 不再删基线；探针没写出新内容（启动失败/超时/旧产物）⇒ rc=1、基线不动；
  ② 只有新写出的内容末条 `RESULT=` 为 PASS 才算成功（原实现只看文件存在，FAIL 也 rc=0）；
  ③ 新结果另存 outputs/_nohu_audio_probe_latest.txt（忽略目录），基线按原字节还原；
  ④ 文本落盘走 wb_io.write_checked，写入后读回核验。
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
LATEST = os.path.join(OUT, "outputs", "_nohu_audio_probe_latest.txt")


def _read_bytes(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def _restore_bytes(path, data):
    """把入库基线按原字节恢复（不走文本规范化）；写完读回比对。"""
    tmp = path + ".restore.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    if _read_bytes(path) != data:
        raise RuntimeError("基线还原读回不一致: %s" % path)


def _result_verdict(before, after):
    """返回 (ok, reason, text)：after 为 None 或与 before 字节相同都算未产出新结果。"""
    if after is None:
        return False, "no_output", ""
    if before is not None and after == before:
        return False, "stale", after.decode("utf-8", "replace")
    text = after.decode("utf-8", "replace")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("RESULT=")]
    if not lines:
        return False, "no_result_line", text
    last = lines[-1]
    return last == "RESULT=PASS", ("PASS" if last == "RESULT=PASS" else last), text


def main():
    baseline = _read_bytes(RESULT)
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
    try:
        write_checked(LOG, log_text, "\n", backup_tag="nohuprobe")
        after = _read_bytes(RESULT)
        ok, reason, text = _result_verdict(baseline, after)
        if text.strip() and after is not None and (baseline is None or after != baseline):
            write_checked(LATEST, text, "\n", backup_tag="nohuprobe")
        print("renpy rc=%s  用时 %.1fs" % (rc, dt))
        if ok:
            print("判定: RESULT=PASS  新产物: %s（%d 字节）" % (LATEST, len(after or b"")))
            print("基线: %s（已保持/恢复原字节，未改动）" % RESULT)
            return 0
        print("!! 探针未产出新的 PASS 结果（reason=%s），基线未动；查 %s" % (reason, LOG),
              file=sys.stderr)
        try:
            with io.open(LOG, "r", encoding="utf-8", errors="replace") as f:
                tail = f.read()[-3000:]
            print("---- 日志尾 ----\n" + tail, file=sys.stderr)
        except OSError:
            pass
        return 1
    finally:
        # 无论成功/失败，只要探针改写了入库基线，就按原字节还原（避免跑一次脏一次仓库）
        if baseline is not None and _read_bytes(RESULT) != baseline:
            _restore_bytes(RESULT, baseline)


if __name__ == "__main__":
    sys.exit(main())
