# -*- coding: utf-8 -*-
"""统一探针启动层：`renpy.exe` 重试 + 退出码分类（2026-11-21 第二十刀）。

为什么要有这一层（实测，见 `.workbuddy/memory/2026-11-21.md` §第二十刀）：
  · `Start-Process` 直启：本机 5/5 都起得来（带不带 dummy 音频都起）；
  · `subprocess.run` + **stdout 重定向**：3 次里 1 次 `rc=3221225477 (0xC0000005)`、
    **stdout 0 字节** ⇒ 崩在「第一次输出之前」。
  ⇒ 崩溃是**早期随机访问违规**（SDL/GL 驱动层），既不是屏内容问题、也不是性能问题，
     ⛔ 不该被记到游戏账上，也不该用「无进程残留」去断言「游戏起不来」。

统一口径：
  ① 只对 `crash` / `timeout` 重试 —— `rc=1` 这种确定性失败重试只是白烧墙钟；
  ② 每次尝试的 stdout 落在同一个 log（`wb` 覆盖），失败时可 tail 判「有没有输出」；
  ③ 结果带 `kind`，调用方按 kind 分类记录（ENV / 崩溃 / 超时 / 真失败），⛔ 别混成一个 bool。

用法（库）：
    from run_with_retry import run_renpy
    res = run_renpy(DST, timeout=200, attempts=4, out_log=..., extra_env={"DLG_SHOT": "1"})
    if res.kind != "ok": ...

用法（命令行，手工验启动）：
    python tools/run_with_retry.py "C:\\...\\YYZA" run --timeout 30 --attempts 3
"""
import argparse
import os
import subprocess
import sys
import time
from collections import namedtuple

SDK_DEFAULT = r"C:\Renpy\renpy-8.5.3-sdk\renpy.exe"

#: Windows 访问违规（0xC0000005）以及 POSIX 段错误口径 —— 都按「早期崩溃」归类
CRASH_RCS = (3221225477, 3221225477 - 4294967296, -1073741819, -11, 139)

KIND_OK = "ok"
KIND_TIMEOUT = "timeout"
KIND_CRASH = "crash"
KIND_FAIL = "fail"
KIND_ENV = "env"
KIND_WINDOW = "window"   # 定时观察型探针：跑满整个观察窗（＝探针要的「稳」）
KIND_DONE = "done"       # 条件等待型探针：探针写出的结果文件命中关键字（＝探针要的成功态）

RunResult = namedtuple("RunResult", "rc kind attempts elapsed log_path log_tail")


def classify(rc):
    """退出码 → 四态标签。⛔ 别把它压成一个 bool。"""
    if rc == 0:
        return KIND_OK
    if rc is None:
        return KIND_TIMEOUT
    if rc in CRASH_RCS:
        return KIND_CRASH
    return KIND_FAIL


def _tail(path, n=1500):
    try:
        with open(path, "rb") as f:
            return f.read()[-n:].decode("utf-8", "replace")
    except Exception:
        return ""


def run_renpy(project_dir, args=("run",), sdk=None, timeout=200, attempts=4,
              out_log=None, extra_env=None, cwd=None, verbose=False):
    """起一次 Ren'Py，按需重试。返回 RunResult（rc=None 表示超时）。

    :param project_dir: 工程目录（含 game/ 的那一层，⛔ 不是 game/ 本身）
    :param args: 传给 renpy.exe 的子命令，默认 ("run",)
    :param sdk: renpy.exe 路径；None ⇒ SDK_DEFAULT
    :param timeout: 单次墙钟上限（秒）
    :param attempts: 最多尝试次数（含首次）
    :param out_log: stdout 落盘路径；None ⇒ 不落盘（仍捕获到内存供 tail）
    :param extra_env: 额外环境变量（如 DLG_SHOT=1）；SDK 目录不存在时按 ENV 返回
    :param cwd: 子进程工作目录；None ⇒ 工程目录的父目录（沙箱根），⛔ 不继承调用者 cwd
    """
    sdk = sdk or SDK_DEFAULT
    run_cwd = cwd or os.path.dirname(os.path.abspath(project_dir))
    if not os.path.exists(sdk):
        return RunResult(None, KIND_ENV, 0, 0.0, out_log, "SDK 不存在：%s" % sdk)

    env = dict(os.environ)
    # 音频设备初始化是本机早期崩溃的常见诱因；探针不测声音 ⇒ 默认给 dummy（可用 extra_env 覆盖）
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    if extra_env:
        env.update(extra_env)

    rc, used = None, 0
    t0 = time.time()
    for i in range(max(1, attempts)):
        used = i + 1
        try:
            if out_log:
                os.makedirs(os.path.dirname(out_log), exist_ok=True)
                with open(out_log, "wb") as lf:
                    proc = subprocess.run([sdk, project_dir] + list(args),
                                          stdout=lf, stderr=subprocess.STDOUT,
                                          timeout=timeout, env=env, cwd=run_cwd)
                rc = proc.returncode
            else:
                proc = subprocess.run([sdk, project_dir] + list(args),
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      timeout=timeout, env=env, cwd=run_cwd)
                rc = proc.returncode
        except subprocess.TimeoutExpired:
            rc = None
        kind = classify(rc)
        if kind == KIND_OK:
            break
        # 只在 crash / timeout 上重试：rc=1 之类是确定性失败，重试白烧墙钟
        if kind not in (KIND_CRASH, KIND_TIMEOUT):
            break
        if verbose and used < attempts:
            print("   [retry] kind=%s rc=%s → 第 %d 次" % (kind, rc, used + 1))
    kind = classify(rc)
    log_tail = _tail(out_log) if out_log else ""
    if out_log and os.path.exists(out_log) and os.path.getsize(out_log) < 1:
        ## 写后自检（判据 35wl / check_write_guard）：0 字节不是「没写」，而是判据——
        ## 本机 0xC0000005 的典型形态就是「崩在任何输出之前」，所以把它记进结果里。
        log_tail = "(stdout 0 字节：崩在首输出之前，非失败原因)"
    return RunResult(rc, kind, used, round(time.time() - t0, 2), out_log, log_tail)


def install_retry_patch(attempts=3, sdk_basename="renpy.exe"):
    """给**老探针**打运行时补丁：凡 `subprocess.run([<...>/renpy.exe, ...])` 的调用

      ① 崩溃（0xC0000005）自动重试，最多 attempts 次（超时**不重试**，原样抛给调用方）；
      ② `cwd=<SDK 目录>` 自动校正掉 —— 该 cwd 与「lint 在 SDK 目录连崩 3 次」同源。

    为什么用「打补丁」而不是逐个改文件：`tests/` 下 15 个老脚本各有各的 `run()`，
    手改要动几十处解包点；打补丁只加一行 `install_retry_patch()`，行为面最小。
    ⛔ 别在**新**脚本里用它 —— 新脚本直接用 `run_renpy()`。
    """
    import subprocess as _sp

    if getattr(_sp.run, "_yyza_retry_patched", False):
        return False

    _orig = _sp.run

    def _run(cmd, *a, **kw):
        try:
            is_renpy = (isinstance(cmd, (list, tuple)) and bool(cmd)
                        and os.path.basename(str(cmd[0])).lower() == sdk_basename.lower())
        except Exception:
            is_renpy = False
        if not is_renpy or len(cmd) < 2:
            return _orig(cmd, *a, **kw)

        cwd = kw.get("cwd")
        if cwd:
            try:
                sdk_dir = os.path.abspath(os.path.dirname(str(cmd[0])))
                if os.path.abspath(cwd) == sdk_dir:
                    kw.pop("cwd", None)     # 校正：回项目侧目录（日志/临时文件不再落 SDK 里）
            except Exception:
                pass

        res = None
        for _i in range(max(1, attempts)):
            res = _orig(cmd, *a, **kw)      # TimeoutExpired 不拦，保留原语义
            if classify(res.returncode) != KIND_CRASH:
                return res
        return res

    _run._yyza_retry_patched = True
    _sp.run = _run
    return True


def run_renpy_until(project_dir, done_file, marker="done", timeout=180, poll=0.5,
                    args=("run",), sdk=None, attempts=3, extra_env=None, cwd=None,
                    verbose=False):
    """**条件等待型**探针：起进程 → 轮询 `done_file` → 命中 `marker` 即终止。

    为什么单独一个 API：`rt_ep02_s07_visual`／`rt_s07_manor_chain` 的成功态既不是 `rc==0`、
    也不是「跑满窗口」，而是**探针自己写出结果文件**。`kind == KIND_DONE` ＝ 命中。
    启动前记录 done_file 内容、只认「内容发生变化且含 marker」为命中。
    """
    sdk = sdk or SDK_DEFAULT
    run_cwd = cwd or os.path.dirname(os.path.abspath(project_dir))
    if not os.path.exists(sdk):
        return RunResult(None, KIND_ENV, 0, 0.0, done_file, "SDK 不存在：%s" % sdk)

    env = dict(os.environ)
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    if extra_env:
        env.update(extra_env)
    # ⛔ 不删 done_file：有的探针**故意预先清空**该文件（删文件会踩宿主批量删除保护）。
    # 改用「启动前内容 vs 运行中内容」判新鲜度——旧残留含 marker 也不会被立刻判成功。
    try:
        pre_text = open(done_file, encoding="utf-8", errors="replace").read()
    except OSError:
        pre_text = ""

    t0 = time.time()
    res = None
    for i in range(max(1, attempts)):
        used = i + 1
        proc = subprocess.Popen([sdk, project_dir] + list(args), env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                cwd=run_cwd)
        t1 = time.time()
        hit = False
        while time.time() - t1 < timeout:
            if proc.poll() is not None:
                break
            if os.path.exists(done_file):
                try:
                    now_text = open(done_file, encoding="utf-8", errors="replace").read()
                    if marker in now_text and now_text != pre_text:
                        hit = True
                        break
                except OSError:
                    pass
            time.sleep(poll)
        survived = proc.poll() is None
        if survived:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        rc = proc.returncode
        if hit:
            return RunResult(rc, KIND_DONE, used, round(time.time() - t0, 2), done_file, "")
        res = RunResult(rc, KIND_TIMEOUT if survived else classify(rc),
                        used, round(time.time() - t0, 2), done_file, "")
        if survived or res.kind != KIND_CRASH:
            return res
        if verbose and used < attempts:
            print("   [retry] kind=%s rc=%s → 第 %d 次" % (res.kind, rc, used + 1))
    return res


def run_renpy_for(project_dir, seconds, args=("run",), sdk=None, attempts=4,
                  out_log=None, extra_env=None, cwd=None, verbose=False):
    """**定时观察型**探针：起进程 → 观察 `seconds` 秒 → 终止并杀；只对「窗口内早期崩溃」重试。

    为什么单独一个 API：`tests/` 里那批老探针不是「等进程自己退」，而是
    `Popen → time.sleep(N) → poll → terminate/kill`（实测 48 处调用**没有一处**流式读 stdout），
    语义是「它能不能稳稳跑满 N 秒」。所以成功态不是 `rc==0`，而是 `kind == "window"`。

    返回 RunResult；`kind == KIND_WINDOW` ＝ 活满整个观察窗（探针想要的「稳」）。
    """
    sdk = sdk or SDK_DEFAULT
    run_cwd = cwd or os.path.dirname(os.path.abspath(project_dir))
    if not os.path.exists(sdk):
        return RunResult(None, KIND_ENV, 0, 0.0, out_log, "SDK 不存在：%s" % sdk)

    env = dict(os.environ)
    env.setdefault("SDL_AUDIODRIVER", "dummy")
    if extra_env:
        env.update(extra_env)

    res = None
    t0 = time.time()
    used = 0
    for i in range(max(1, attempts)):
        used = i + 1
        kw = {"env": env, "cwd": run_cwd}
        if out_log:
            os.makedirs(os.path.dirname(out_log), exist_ok=True)
            kw["stdout"] = open(out_log, "wb")
            kw["stderr"] = subprocess.STDOUT
        else:
            kw["stdout"] = subprocess.DEVNULL
            kw["stderr"] = subprocess.DEVNULL
        proc = subprocess.Popen([sdk, project_dir] + list(args), **kw)
        t1 = time.time()
        while time.time() - t1 < seconds and proc.poll() is None:
            time.sleep(0.1)
        survived = proc.poll() is None
        if survived:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        rc = proc.returncode
        if isinstance(kw.get("stdout"), object) and hasattr(kw["stdout"], "close"):
            try:
                kw["stdout"].close()
            except Exception:
                pass
        # 写后自检（判据 35wl）：观察窗日志若 0 字节，说明这轮根本没输出（崩在首屏之前）
        zero_out = bool(out_log and os.path.exists(out_log) and os.path.getsize(out_log) < 1)
        res = RunResult(rc,
                        KIND_WINDOW if survived else classify(rc),
                        used, round(time.time() - t0, 2), out_log, "")
        if survived:
            return res
        if res.kind != KIND_CRASH:
            return res
        if verbose and used < attempts:
            print("   [retry] kind=%s rc=%s → 第 %d 次" % (res.kind, rc, used + 1))
        _ = zero_out
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description="renpy.exe 启动器（重试 + 退出码分类）")
    ap.add_argument("project", help="工程目录（含 game/）")
    ap.add_argument("renpy_args", nargs="*", default=[], help="传给 renpy 的参数，如 run / lint")
    ap.add_argument("--sdk", default=None)
    ap.add_argument("--timeout", type=int, default=200)
    ap.add_argument("--attempts", type=int, default=4)
    ap.add_argument("--log", default=None, help="stdout 落盘路径")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.project):
        print("ENV：工程目录不存在：%s" % args.project)
        return 3
    res = run_renpy(args.project, tuple(args.renpy_args) or ("run",), sdk=args.sdk,
                    timeout=args.timeout, attempts=args.attempts, out_log=args.log,
                    verbose=True)
    print("kind=%s rc=%s attempts=%d elapsed=%.2fs" % (res.kind, res.rc, res.attempts, res.elapsed))
    if res.log_tail.strip():
        print("---- stdout tail ----")
        print(res.log_tail)
    return 0 if res.kind == KIND_OK else (3 if res.kind == KIND_ENV else 1)


if __name__ == "__main__":
    sys.exit(main())
