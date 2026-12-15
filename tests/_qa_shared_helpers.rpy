# 共享 QA 辅助函数（2026-12-15 新增）
# 由 tools/run_yyza_tests.py 自动注入到隔离工程的 game/_injected_regression/，
# 因此单文件注入任意用到 dot_has_choice 的套件都不会再报 NameError。
# ⛔ 本文件不得定义 testsuite，也不得触碰玩家存档。

init 999 python:
    def dot_has_choice(caption):
        """当前 choice 屏是否存在指定文案的可点选项。"""
        sc = renpy.get_screen("choice")
        if sc is None:
            return False
        return any(renpy.substitute(i.caption) == caption and i.action is not None
                   for i in sc.scope.get("items", ()))