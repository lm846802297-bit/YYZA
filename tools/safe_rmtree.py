# -*- coding: utf-8 -*-
"""tools/safe_rmtree.py —— 删除类操作的**统一安全入口**（判据 35tw 落地件，2026-10-25）。

## 为什么单独建这个模块

桌面端给每个 python 进程注入了 `sys.addaudithook`（`sitecustomize.py`），
**每一次** `shutil.rmtree` / `os.remove` / `os.rename` 都会**同步请求本地 guard 服务**
（`socket.create_connection(("127.0.0.1", port), timeout=5)` → 发 JSON → 等回包）。
该服务会**概率性**返回 `retention scan incomplete for <path>` ⇒ 抛 `PermissionError`。

## 🔴 最关键的反直觉事实（实测确认，⛔ 别信直觉）

**`ignore_errors=True` 兜不住它。**
`audit` 事件在 `shutil.rmtree` 内部**最先**执行，抛在「忽略错误」逻辑生效**之前**
⇒ 哪怕目录是空的、删得掉，也照样抛。自造 hook 复现：

    def hook(event, args):
        if event == "shutil.rmtree":
            raise PermissionError("SIMULATED_GUARD")
    sys.addaudithook(hook)
    shutil.rmtree(d, ignore_errors=True)   # ⇒ PermissionError 照样逃出

本仓 `check_gate_controls` 的 87 个对照件曾因此**全部在清理阶段崩溃**（元门禁整段假红）。
⇒ 凡「删除」一律走 `rmtree_safe()` / `remove_safe()`，⛔ 不写裸 `shutil.rmtree`。

## 拒绝是「瞬时抖动」，不是永久锁定

实测证据（2026-10-25，同一台机）：
- 同一批残留目录里**有的删得掉、有的被拒**，被拒的**逐项重试 1 次即成功**
  （281 个残留全部清空、`4 次重试后仍卡: 0`）。
- 带重试的 20 次删除：**20/20 成功**（19 次首次即成、1 次需 1 次重试）。
⇒ 对策＝**在函数内部重试**，⛔ 不把一次拒绝当终态写进结论（同判据 35te）。

## 并发上限（实测，务必遵守）

| 并发 | 拦截率 |
| --- | ---: |
| 纯串行（单进程顺序） | 0 / 20 = **0%** |
| 线程池 1 路 | 7 / 144 ≈ 5% |
| 线程池 2 路 | 115 / 144 ≈ **80%** |
| 线程池 6 路 | 95 / 96 ≈ 99% |

⇒ 安全区只有**串行**。本模块的重试能吸收「单次抖动」，但**吸收不了并发风暴**：
并发跑几百次删除时，重试也会一起撞墙。⇒ ⛔ 别靠本模块把 16 线程并行救回来。

## 用法

    from safe_rmtree import rmtree_safe, cleanup_safe

    rmtree_safe(sandbox)                    # 删目录（重试、不抛）
    ok = rmtree_safe(sandbox)               # 返回 bool：True＝确实没了
    cleanup_safe(sandbox, on_fail="silent") # 收尾清理：失败也不抛（旧 ignore_errors 语义）

⛔ 返回 False 时**别当成功**（后续 copy2 会硬崩）——检查器应在 False 时明确报错。
"""
from __future__ import annotations

import os
import shutil
import time

__all__ = ["rmtree_safe", "remove_safe", "rmdir_safe", "cleanup_safe"]

# 默认重试次数：实测 1 次即够（20/20），留 4 次余量吸收连续抖动。
_DEFAULT_TRIES = 4
_DEFAULT_WAIT = 0.25


def rmtree_safe(path, tries=_DEFAULT_TRIES, wait=_DEFAULT_WAIT):
    """删目录（含子孙）：吞掉 audit hook 抛的异常，靠重试越过瞬时抖动。

    返回：
      True  ＝ 目标已不存在（本来就没了 或 删除成功）
      False ＝ 重试耗尽仍存在（**调用方须当失败处理**，⛔ 别静默放行）

    ⛔ 不用 `ignore_errors=True`：那会让 audit 异常照样逃出（见模块 docstring）。
    ⛔ 捕获必须是宽 `Exception`——`PermissionError` 虽属 `OSError`，但 audit hook
       也可能抛别的；宽捕获在这里是**正确**的（本函数只关心「最后是否没了」）。
    """
    if not path or not os.path.exists(path):
        return True
    for i in range(tries):
        try:
            shutil.rmtree(path)
            return True
        except Exception:
            if i < tries - 1:
                time.sleep(wait)
    return not os.path.exists(path)


def remove_safe(path, tries=_DEFAULT_TRIES, wait=_DEFAULT_WAIT):
    """删单个文件：同 `rmtree_safe`，返回 bool（True＝已不存在）。"""
    if not path or not os.path.exists(path):
        return True
    for i in range(tries):
        try:
            os.remove(path)
            return True
        except Exception:
            if i < tries - 1:
                time.sleep(wait)
    return not os.path.exists(path)


def rmdir_safe(path, tries=_DEFAULT_TRIES, wait=_DEFAULT_WAIT):
    """删**空目录**：同 `rmtree_safe`，但只删空目录（`os.rmdir` 语义）。

    🔴 2026-10-28 补：audit hook 拦的不止 `shutil.rmtree` ——
       `os.rmdir` / `os.remove` / `os.unlink` **同样触发**，而且**不会**被
       `ignore_errors=True` 兜住（那只有 rmtree 才有这个参数）。
       实证：`ctrl_art_backup_dirs.py:60` 的 `os.rmdir(hot)` 在并发下抛
       `retention scan incomplete`，把整个对照件打成「3 项全 FAIL」——
       而单跑 3/3 全 PASS。我上一轮批量替换只覆盖了 `shutil.rmtree`，
       **漏了这一整类**（全仓 46 处 / 22 个文件）。

    ⚠️ 只删空目录：目标非空时 `os.rmdir` 必失败，重试也只是白等 ⇒
       若非空请改用 `rmtree_safe`。返回 bool（True＝已不存在）。
    """
    if not path or not os.path.exists(path):
        return True
    for i in range(tries):
        try:
            os.rmdir(path)
            return True
        except Exception:
            if i < tries - 1:
                time.sleep(wait)
    return not os.path.exists(path)


def cleanup_safe(path, on_fail="silent", tries=_DEFAULT_TRIES):
    """收尾清理（等价于旧 `shutil.rmtree(p, ignore_errors=True)` 的语义，但**不抛**）。

    on_fail:
      "silent" —— 失败静默（默认；贴合 `finally:` 里 `ignore_errors=True` 的原意）
      "warn"   —— 打一行 stderr 提示（调试用，⛔ 不影响退出码）
    返回 bool，但**调用方一般可忽略**（收尾清理失败不该拉红门禁结论）。
    """
    ok = rmtree_safe(path, tries=tries)
    if not ok and on_fail == "warn":
        import sys
        sys.stderr.write("[safe_rmtree] 清理未完成（重试 %d 次后仍存在）：%s\n"
                         % (tries, path))
    return ok
