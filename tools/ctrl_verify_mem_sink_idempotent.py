# -*- coding: utf-8 -*-
"""ctrl_verify_mem_sink_idempotent.py —— `_verify_mem_sink_idempotent.py` 的**阳性对照**。

⭐ 为什么需要（判据 35u／35jm「恒绿不可信」）：
   `_verify_mem_sink_idempotent.py` 验的是「mem_sink 幂等守卫真的生效」。
   但如果**测试本身失效**（断言写松、比对逻辑写错、或根本没跑起来），它照样全绿 —— 那就白测了。

   ⇒ 本对照做的事：把 `mem_sink.occupancy()` 换成**坏版本**（永远不判「编号已占用」），
     再跑一遍同一个 `_verify`，确认它**必须变红**。
     若换坏了仍全绿 ⇒ 说明那套断言没咬住幂等失效 ⇒ `_verify` 的绿是假的。

判据（两条，缺一不可）：
   ① 原版 `_verify` ⇒ **必须 rc=0**（说明它当前真在验，不是恒红）
   ② 坏版本（`occupancy` 恒返回 `[]`）⇒ **必须 rc≠0**（说明它真能抓到幂等失效）

⛔ 只读：只在内存里替换 `mem_sink.occupancy` 引用，⛔ 不写任何真实记忆文件
   （`_verify` 自己在系统临时目录建沙箱；本器全程不碰 `.workbuddy/memory/`）。
   ⚠️ 注意 `occupancy` 是 `apply()` 内部按**模块全局名**调用的 ⇒ 打补丁打在
      `mem_sink` 模块属性上才生效（⛔ 不是打个局部变量就算数）。
"""
import importlib.util
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import mem_sink  # noqa: E402

VERIFY = os.path.join(HERE, "_verify_mem_sink_idempotent.py")


def _load_verify():
    """每次重新加载一份 `_verify` 模块（⛔ 不复用，避免模块级状态串味）。"""
    spec = importlib.util.spec_from_file_location("_verify_idem_under_test", VERIFY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _run_verify():
    """跑一遍 `_verify`，返回它的退出码。"""
    m = _load_verify()
    try:
        return int(m.main() or 0)
    except SystemExit as e:
        return int(e.code or 0)


def main():
    print("=" * 74)
    print("ctrl_verify_mem_sink_idempotent —— 幂等验证的**阳性对照**")
    print("=" * 74)

    if not os.path.exists(VERIFY):
        print("\U0001f534 被对照的 _verify 不存在：%s" % VERIFY)
        return 1

    results = []

    # ① 原版必须全绿 —— 若这里就红了，说明 `_verify` 本身坏了（不是本对照的错）
    print("\n【①】原版 `_verify`（期望 rc=0）")
    rc_orig = _run_verify()
    ok1 = (rc_orig == 0)
    results.append(("原版 rc=0", ok1, rc_orig))
    print("  %s rc=%d" % ("✅" if ok1 else "❌", rc_orig))

    # ② 坏版本必须变红 —— 这是本器存在的全部意义
    print("\n【②】坏版本：`occupancy()` 恒返回 []（＝永不判「编号已占用」）")
    print("      这是幂等失效的最典型形态：重跑会把同一节叠写第二遍。")
    orig_occ = mem_sink.occupancy
    try:
        mem_sink.occupancy = lambda *a, **k: []
        rc_bad = _run_verify()
    finally:
        mem_sink.occupancy = orig_occ          # ⛔ 必须还原，否则污染同进程后续调用
    ok2 = (rc_bad != 0)
    results.append(("坏版本 rc≠0", ok2, rc_bad))
    print("  %s rc=%d（期望 ≠0）" % ("✅" if ok2 else "❌", rc_bad))

    # ③ 还原自证：补丁必须真的撤了（⛔ 防「一次运行污染后续」的隐性缺陷）
    print("\n【③】还原自证：`occupancy` 已恢复原样（期望 rc=0）")
    rc_after = _run_verify()
    ok3 = (rc_after == 0)
    results.append(("还原后 rc=0", ok3, rc_after))
    print("  %s rc=%d" % ("✅" if ok3 else "❌", rc_after))

    # ── 汇总 ──
    fails = [name for name, ok, _ in results if not ok]
    print("\n" + "=" * 74)
    if fails:
        print("OVERALL: FAIL  （%s）" % "；".join(fails))
        if "坏版本 rc≠0" in fails:
            print("   ⚠️ 换坏 `occupancy` 后 `_verify` 仍全绿 ⇒ 那套断言**没咬住幂等失效**，")
            print("      说明 `_verify_mem_sink_idempotent.py` 的绿是假的，须补强用例。")
        if "原版 rc=0" in fails:
            print("   ⚠️ 原版就红了 ⇒ `_verify` 本身坏了（或被并行会话改坏），先修它。")
        print("=" * 74)
        return 1

    print("OVERALL: PASS  （原版全绿 · 坏版本被抓到 · 还原干净 ⇒ 测试有效）")
    print("⛔ 真实记忆文件未被触碰（全程沙箱）。")
    print("=" * 74)
    return 0


if __name__ == "__main__":
    sys.exit(main())
