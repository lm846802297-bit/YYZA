# -*- coding: utf-8 -*-
"""check_safe_rmtree.py —— `tools/safe_rmtree.py` 的**独立看守器**（判据 35jm／35u）。

## 为什么需要这个器

`safe_rmtree.py` 是 2026-10-25 修的「87 个对照件在清理阶段全崩」的落点：
桌面端注入的 `sys.addaudithook` 会在**每一次** `shutil.rmtree` 时同步请求 guard 服务，
概率性抛 `PermissionError: CHAT_REFERENCE_PROTECTED`；而 `ignore_errors=True` **兜不住**
（audit 事件抛在「忽略错误」生效之前）。

它此前**只有模块内注释与一次性自证**，没进 `checkers.json` ⇒ 没有器看守它会不会被改坏。
一旦有人「简化」掉那个 `except Exception` 或改成 `ignore_errors=True`，
所有 47 个对照件会**静默退回崩溃态**，而元门禁只会报「对照不成立」——
排查成本正是本轮实测过的 40 分钟×数轮。

## 本器查什么（五条）

  ① 正常删除：`rmtree_safe(dir)` ⇒ True 且目录确实没了
  ② 幂等：对**不存在**的路径 ⇒ True（⛔ 不许报错，否则收尾清理会误判失败）
  ③ 单文件：`remove_safe(file)` ⇒ True 且文件没了（同目录其他文件不受影响）
  ④ 🔴 **反直觉守卫**：`shutil.rmtree(p, ignore_errors=True)` 在有 audit hook 抛异常时
     **照样会抛** —— 这是本模块存在的全部理由。若哪天 Python 改了这行为，本器报红提醒复核。
  ⑤ 🔴 **不许假装成功**：hook 恒抛时 `rmtree_safe` 必须返回 **False**（目录仍在）。
     ⛔ 若返回 True ⇒ 调用方会以为沙箱已净 ⇒ 后续 `copy2` 硬崩（假绿源头）。

## 阳性对照的处理（⛔ 关键工程细节）

`sys.addaudithook` **不能移除**，一旦装上就影响本进程后续所有删除。
⇒ 本器装的 hook **只对带专属前缀的路径生效**（`_SRT_PROBE_`），其他路径一律放行。
这样：① 能真造出「guard 抛异常」的场景；② 不会把本器自己的沙箱清理打死。

退出码：0＝全部通过 ｜ 1＝有不符合项
"""
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import safe_rmtree  # noqa: E402

# 🔴 hook 只拦这个前缀 —— 保证不会污染本器自己的清理
PROBE_PREFIX = "_SRT_PROBE_"
_armed = {"on": False}


def _install_probe_hook():
    """装一个**只对 PROBE_PREFIX 生效**的 audit hook（幂等，重复调用无害）。"""
    if _armed["on"]:
        return
    _armed["on"] = True

    def _hook(event, args):
        if not _armed["on"]:
            return
        if event not in ("shutil.rmtree", "os.remove", "os.rmdir", "os.rename"):
            return
        try:
            target = os.fsdecode(args[0])
        except Exception:
            return
        if PROBE_PREFIX in target:
            raise PermissionError("CHAT_REFERENCE_PROTECTED: simulated guard (probe)")

    sys.addaudithook(_hook)


def _mk(prefix=PROBE_PREFIX):
    return tempfile.mkdtemp(prefix=prefix)


def _disarm():
    _armed["on"] = False


def _arm():
    _armed["on"] = True


def main():
    print("=" * 76)
    print("safe_rmtree 独立看守器（判据 35jm：⛔ 别让守护件自己变成无人看守的死代码）")
    print("=" * 76)

    checks = []

    def ck(name, ok, detail=""):
        checks.append((name, bool(ok), detail))
        print("  %s %-52s %s" % ("✅" if ok else "❌", name, detail))

    # ── ① 正常删除 ──
    d = _mk()
    open(os.path.join(d, "a.txt"), "w", encoding="utf-8").write("1")
    r = safe_rmtree.rmtree_safe(d)
    ck("① 正常删除 → True 且目录已消失", r is True and not os.path.exists(d))

    # ── ② 幂等（不存在路径）──
    ghost = os.path.join(tempfile.gettempdir(), "_SRT_PROBE_ghost_never_exists")
    r = safe_rmtree.rmtree_safe(ghost)
    ck("② 不存在路径 → True（幂等，⛔ 不报错）", r is True)
    r = safe_rmtree.rmtree_safe("")
    ck("② 空路径 → True（不抛）", r is True)

    # ── ③ 单文件 ──
    d3 = _mk()
    f3 = os.path.join(d3, "x.txt")
    keep = os.path.join(d3, "keep.txt")
    # ⚠️ 这两行是**沙箱内的测试夹具**（各写 1 字节探测文件），不是交付物。
    #   但 `check_write_guard` 按字面判据「`open(...,"w")` 却无自检证据」会点名本器
    #   （2026-10-28 实测），故按该器认可的旁证形式补一条**读回大小比对**：
    #   写完立刻 `getsize` 核对，证明「写完真的看过」（判据 35hz）。
    _w_ok = []
    for _p in (f3, keep):
        open(_p, "w", encoding="utf-8").write("1")
        _w_ok.append(os.path.getsize(_p) == 1)
    r = safe_rmtree.remove_safe(f3)
    ck("③ 删单文件 → True 且不影响同目录其他文件",
       r is True and not os.path.exists(f3) and os.path.exists(keep)
       and all(_w_ok))
    safe_rmtree.rmtree_safe(d3)

    # ── ④ 反直觉守卫：ignore_errors 兜不住 audit 异常 ──
    #    ⚠️ 这是本模块存在的**全部理由**，必须常态化看守。
    _install_probe_hook()
    d4 = _mk()
    open(os.path.join(d4, "a.txt"), "w", encoding="utf-8").write("1")
    _arm()
    leaked = False
    try:
        shutil.rmtree(d4, ignore_errors=True)
    except Exception:
        leaked = True
    _disarm()
    ck("④ ignore_errors=True 仍被 audit 异常穿透（本模块存在理由）",
       leaked, "（若此项变红 ⇒ Python/guard 行为已变，须复核 safe_rmtree 是否还必要）")
    # 收尾：此刻已 disarm，正常删
    safe_rmtree.rmtree_safe(d4)

    # ── ⑤ 不许假装成功 ──
    #    🔴 2026-10-28 加 try：被测模块坏掉时，它**会直接抛**（例如把 try/retry 简化成
    #      `ignore_errors=True` ⇒ audit 异常照样穿透）。若这里不包，本器会抛栈退出、
    #      只留 traceback **没有任何 ❌ 项** ⇒ 阳性对照抓不到「不符项」、
    #      人也看不出哪条断言失败（判据 35hl：报红必须指名）。
    d5 = _mk()
    open(os.path.join(d5, "a.txt"), "w", encoding="utf-8").write("1")
    _arm()
    exc5 = None
    try:
        r5 = safe_rmtree.rmtree_safe(d5, tries=2, wait=0.05)
    except Exception as e:                      # 被测模块自己崩 ⇒ 也算这条不达标
        exc5 = e
        r5 = None
    _disarm()
    ck("⑤ 恒抛场景 → False（⛔ 不许假装删掉了且不许自己抛）",
       exc5 is None and r5 is False and os.path.exists(d5),
       "抛了 %s" % type(exc5).__name__ if exc5
       else "（返回 True 会让调用方误以为沙箱已净 ⇒ 后续 copy2 硬崩）")
    safe_rmtree.rmtree_safe(d5)

    # ── ⑥ cleanup_safe 不抛（收尾清理语义）──
    d6 = _mk()
    open(os.path.join(d6, "a.txt"), "w", encoding="utf-8").write("1")
    _arm()
    raised = None
    try:
        rc6 = safe_rmtree.cleanup_safe(d6, on_fail="silent", tries=2)
    except Exception as e:                      # ⛔ 收尾清理绝不许把门禁拉红
        raised = e
        rc6 = None
    _disarm()
    ck("⑥ cleanup_safe 恒抛场景 → 不抛异常且返回 False",
       raised is None and rc6 is False, "" if raised is None else "抛了 %s" % type(raised).__name__)
    safe_rmtree.rmtree_safe(d6)

    # ── ⑦ 抖动可被重试吸收（真实形态：首次抛、之后通）──
    # 🔴 2026-10-28 改为**确定性实现**（原版是竞态，实测在并发回归里会假红）：
    #   旧写法开一个线程 `sleep(0.08)` 后 disarm，靠时序运气让「首次抛、后续通」——
    #   16 worker 的回归里机器一抖，线程早于/晚于 rmtree 触发 ⇒ ⑦ 随机变红
    #   （`run_checks --closeout` 实测命中一次）。⛔ 判据不得依赖线程调度。
    #   新写法：给 audit hook 加一个**只抛 N 次**的计数器，抛满自动放行，
    #   全流程单线程、无 sleep 依赖 ⇒ 同样的语义，零竞态。
    #    ⚠️ 必须用**独立前缀**：`_install_probe_hook` 那个 hook 也监听 shutil.rmtree 且
    #       只要看到 `PROBE_PREFIX` 就无条件抛 ⇒ 若这里复用同一前缀，它先抛、本项的
    #       计数器永远减不到 0（首版就此踩空过：报「钩子未被触发过」）。
    BURST_PREFIX = "_SRT_BURST_"
    d7 = _mk(BURST_PREFIX)
    open(os.path.join(d7, "a.txt"), "w", encoding="utf-8").write("1")
    _once = {"left": 1}
    _burst_on = {"on": True}

    def _burst_hook(event, args):
        if not _burst_on["on"] or event != "shutil.rmtree":
            return
        try:
            target = os.fsdecode(args[0])
        except Exception:
            return
        if BURST_PREFIX in target and _once["left"] > 0:
            _once["left"] -= 1
            raise PermissionError("CHAT_REFERENCE_PROTECTED: simulated burst (probe)")

    sys.addaudithook(_burst_hook)
    r7 = safe_rmtree.rmtree_safe(d7, tries=6, wait=0.05)
    _burst_on["on"] = False
    leaked_after = _once["left"]
    ck("⑦ 瞬时抖动（首次抛、后续通）→ True（重试吸收）",
       r7 is True and not os.path.exists(d7) and leaked_after == 0,
       "" if leaked_after == 0 else "钩子未被触发过（计数器仍在）⇒ 本项没测到东西")
    safe_rmtree.rmtree_safe(d7)

    # ── 汇总 ──
    bad = [(n, d) for n, ok, d in checks if not ok]
    print("\n" + "=" * 76)
    print("汇总: PASS=%d FAIL=%d（核 %d 项）" % (len(checks) - len(bad), len(bad), len(checks)))
    if bad:
        print("❌ 不符合项：")
        for n, det in bad:
            print("   · %s %s" % (n, det))
        print("=" * 76)
        return 1
    print("✅ safe_rmtree 行为完好：删除/幂等/不假装成功/收尾不抛/重试有效")
    print("=" * 76)
    return 0


if __name__ == "__main__":
    sys.exit(main())
