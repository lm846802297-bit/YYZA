# Isolated Ren'Py QA only. Copy this file and renpy_n2_retry_regression.rpy
# into a separate QA game directory. Never point its saves at a player profile.
# Run test dot_n2_save::write_slots first, then run a fresh process per
# cold_* testcase with that same isolated save root. rollback_from_wrong
# is an independent test; it uses PageUp rather than the ending Retry action.
# The fixture seeds the three normal-route clues; it does not test acquisition.
default dot_n2_start_clues = ()
init 999 python:
    def dot_n2_clean():
        return tuple(clue_order) == dot_n2_start_clues and all(clue_order.count(x) == 1 for x in ("R05", "R26", "R27"))
    def dot_n2_log(msg):
        renpy.log("N2-SAVE-QA " + msg)

label dot_n2_save_entry:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(1)
    $ add_clue("R05", category="R", silent=True)
    $ add_clue("R26", category="R", silent=True)
    $ add_clue("R27", category="R", silent=True)
    $ dot_n2_start_clues = tuple(clue_order)
    "QA before checkpoint"
    jump node_n2

testsuite dot_n2_save:
    testcase write_slots:
        run Start("dot_n2_save_entry")
        advance until screen "notebook_3d_screen" timeout 18.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval dot_n2_clean() and current_layer()==1 and renpy.can_load("checkpoint-n2")
        run Function(save_with_meta, "dot-n2-before")
        assert eval renpy.can_load("dot-n2-before")
        click "「我不知道。」"
        advance until screen "ending_screen" timeout 18.0
        assert eval dot_n2_clean() and current_layer()==1
        run Function(save_with_meta, "dot-n2-wrong")
        assert eval renpy.can_load("dot-n2-wrong")
        click "〔返回选择点〕"
        advance until screen "notebook_3d_screen" timeout 18.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval dot_n2_clean() and current_layer()==1 and dot_has_choice("「……想让侦探看见这一切。」")
        run Function(save_with_meta, "dot-n2-retry")
        assert eval renpy.can_load("dot-n2-retry")
        click "「……想让侦探看见这一切。」"
        advance until screen "genealogy_screen" timeout 18.0
        assert eval dot_n2_clean() and current_layer()==2
        run Function(save_with_meta, "dot-n2-correct")
        assert eval renpy.can_load("dot-n2-correct")
    testcase cold_before:
        run Function(renpy.load, "dot-n2-before")
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval dot_n2_clean() and current_layer()==1 and not renpy.get_screen("ending_screen")
        assert eval dot_has_choice("「……想让侦探看见这一切。」")
    testcase cold_wrong:
        run Function(renpy.load, "dot-n2-wrong")
        advance until screen "ending_screen" timeout 18.0
        assert eval dot_n2_clean() and current_layer()==1
        click "〔就这样结束〕"
        advance until screen "genealogy_screen" timeout 22.0
        assert eval dot_n2_clean() and current_layer()==1
        click "返回"
        advance until screen "main_menu" timeout 30.0
    testcase cold_retry:
        run Function(renpy.load, "dot-n2-retry")
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval dot_n2_clean() and current_layer()==1 and not renpy.get_screen("ending_screen")
        click "「……想让侦探看见这一切。」"
        advance until screen "genealogy_screen" timeout 18.0
        assert eval dot_n2_clean() and current_layer()==2
    testcase cold_correct:
        run Function(renpy.load, "dot-n2-correct")
        advance until screen "genealogy_screen" timeout 18.0
        assert eval dot_n2_clean() and current_layer()==2
        click "返回"
        advance until eval not renpy.get_screen("genealogy_screen") timeout 18.0
    testcase cold_checkpoint:
        run Function(renpy.load, "checkpoint-n2")
        advance until screen "notebook_3d_screen" timeout 18.0
        assert eval dot_n2_clean() and current_layer()==1
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        assert eval dot_has_choice("「……想让侦探看见这一切。」")
    testcase rollback_from_wrong:
        run Start("dot_n2_save_entry")
        advance until screen "notebook_3d_screen" timeout 18.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 16.0
        click "「我不知道。」"
        advance until "（他不再说话。门厅里只剩下吊灯轻轻晃动的声音。）" timeout 10.0
        keysym "K_PAGEUP"
        pause 0.35
        keysym "K_PAGEUP"
        pause 0.35
        keysym "K_PAGEUP"
        pause 0.35
        assert eval dot_has_choice("「我不知道。」") and dot_n2_clean() and current_layer()==1
        click "「……想让侦探看见这一切。」"
        advance until screen "genealogy_screen" timeout 18.0
        assert eval dot_n2_clean() and current_layer()==2
