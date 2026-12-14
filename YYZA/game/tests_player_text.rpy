# -*- coding: utf-8 -*-
# ============================================================================
# tests_player_text.rpy —— 玩家面文本清洗回归（2026-12-14 · F03 补漏）
# ----------------------------------------------------------------------------
# 卡库（solution_cards.rpy）里同时存着研发口径，显示层由 hs_player_text 洗。
# 本轮实证仍有几类不漏：U2-W3「未裁定」／U2-W9「标注待定（下一批查证）」／
# U3-W3「标注待查」／U5-S6「上游判定为弱」。这里把「输入→上屏」的行为钉死，
# 防止以后改清洗规则时又把研发词放出去。
# ============================================================================

testsuite yyza_player_text:

    # ---- ① 上游口径 + 未裁定 ---------------------------------------------
    testcase upstream_and_verdict_words_stripped:
        assert eval "上游" not in hs_player_text("——上游多解并存，未裁定。")
        assert eval "裁定" not in hs_player_text("——上游多解并存，未裁定。")
        assert eval "尚无定论" in hs_player_text("——上游多解并存，未裁定。")

    # ---- ② 待定/待查 及其括注 ---------------------------------------------
    testcase pending_notes_removed:
        assert eval "下一批" not in hs_player_text("标注待定（下一批查证）。")
        assert eval "待定" not in hs_player_text("标注待定（下一批查证）。")
        assert eval "待查" not in hs_player_text("标注待查。")
        assert eval "尚无定论" in hs_player_text("标注待查。")

    # ---- ③ 「判定为弱」改成可读说法 ---------------------------------------
    testcase weak_judgement_readable:
        assert eval "判定为弱" not in hs_player_text("菅彦有作案机会，但上游判定为弱。")
        assert eval "未必充分" in hs_player_text("菅彦有作案机会，但上游判定为弱。")

    # ---- ④ 列表短标：研发分类不进 UI --------------------------------------
    testcase nature_short_label_is_neutral:
        assert eval "待补" not in hs_short_nature("⭕ 伪解答（孤儿待补）")
        # 括注不改变短标（⛔ 不锁死具体措辞，改词表时这行仍有效）
        assert eval hs_short_nature("⭕ 伪解答（孤儿待补）") == hs_short_nature("⭕ 伪解答")
        assert eval hs_short_nature("⭕ 伪解答") != ""

    # ---- ⑤ 摘掉卡号/层号后不留残句 ----------------------------------------
    testcase refs_removed_without_orphans:
        # P-P11 形态：支点：R11＋R12＋R13（L5 的全部证据／三把钥匙）
        assert eval "（的" not in hs_player_text("支点：R11＋R12＋R13（L5 的全部证据／三把钥匙）")
        assert eval "（ 的" not in hs_player_text("支点：R11＋R12＋R13（L5 的全部证据／三把钥匙）")
        assert eval "全部证据" in hs_player_text("支点：R11＋R12＋R13（L5 的全部证据／三把钥匙）")
        # U7-M1 形态：唯一有能力拆穿者——L5 的「最大受益者」
        assert eval "——的" not in hs_player_text("唯一有能力拆穿者——L5 的「最大受益者」")
        assert eval "—— 的" not in hs_player_text("唯一有能力拆穿者——L5 的「最大受益者」")
        assert eval "最大受益者" in hs_player_text("唯一有能力拆穿者——L5 的「最大受益者」")

    # ---- ⑥ 数学记号 / 研发括注 --------------------------------------------
    testcase math_marks_and_dev_parens:
        assert eval "≥" not in hs_player_text("需给出 ≥2 个明示支点")
        assert eval "至少 2" in hs_player_text("需给出 ≥2 个明示支点")
        assert eval "检验第" not in hs_player_text("并给出支点（防守条款／检验第 7 项）。")
        assert eval "防守条款" not in hs_player_text("并给出支点（防守条款／检验第 7 项）。")

    # ---- ⑦ 逻辑证明四段上屏后同样不留研发记号 -----------------------------
    #   proof 的 conclusion/symbols/axioms/derivation/steps 都直接上屏（见
    #   hypothesis_ui 的「看它的逻辑证明」区块），清洗函数与卡面不同 ⇒ 单独钉。
    testcase proof_surfaces_have_no_dev_marks:
        python:
            import io as _io
            import os as _os
            import re as _re
            _proof_bad = ("L\\d{3,5}", "§\\s*\\d", "classified", "boundary",
                          "Day\\s*\\d", "（\\s*的", "(——|—)\\s*的", "[≥≤]",
                          r"\bA-\d")
            _proof_hits = []
            for _pid, _pf in SOLUTION_PROOFS.items():
                _outs = [("conclusion", solution_proof_player_text(_pf.get("conclusion", "")))]
                for _k, _v in _pf.get("symbols", {}).items():
                    _outs.append(("symbol:" + str(_k), solution_proof_player_text(_v)))
                for _i, _a in enumerate(_pf.get("axioms", [])):
                    _outs.append(("axiom%d" % _i, solution_proof_player_text(_a)))
                for _i, _d in enumerate(_pf.get("derivation", [])):
                    _outs.append(("deriv%d" % _i, solution_proof_player_text(_d)))
                for _i, _s in enumerate(_pf.get("steps", [])):
                    _outs.append(("step%d" % _i, solution_proof_player_step(_s)))
                for _field, _o in _outs:
                    for _rx in _proof_bad:
                        if _re.search(_rx, _o):
                            _proof_hits.append((_pid, _field, _rx, _o[:60]))
            try:
                _ap = r"C:\Users\84680\Desktop\有翼之暗开发项目（副本）\tools\_proof_audit.txt"
                with _io.open(_ap, "w", encoding="utf-8") as _f:
                    for _h in _proof_hits:
                        _f.write(repr(_h) + "\n")
            except Exception:
                pass
        assert eval len(_proof_hits) == 0