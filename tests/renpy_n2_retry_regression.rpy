# Copy into an isolated Ren'Py QA game/ only. Do not mix with player saves.
# Seed the two clues awarded consecutively by the preceding Day 7 scene;
# covers N2 choice/retry/ending, not acquisition of the clues.

label dot_n2_qa_entry:
    $ main_menu = False
    $ set_story_day(7)
    $ set_layer(1)
    $ add_clue("R05", category="R", silent=True)
    $ add_clue("R26", category="R", silent=True)
    jump node_n2

init 999 python:
    def dot_has_choice(caption):
        sc = renpy.get_screen("choice")
        return sc is not None and any(renpy.substitute(i.caption) == caption and i.action is not None for i in sc.scope.get("items", ()))

testsuite dot_n2_qa:
    testcase retry_unknown:
        run Start("dot_n2_qa_entry")
        advance until screen "notebook_3d_screen" timeout 16.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 15.0
        assert eval has("R05") and dot_has_choice("「……想让侦探看见这一切。」")
        run SetVariable("dot_clues",tuple(clue_order))
        click "「我不知道。」"
        advance until screen "ending_screen" timeout 15.0
        assert eval current_layer()==1 and tuple(clue_order)==dot_clues
        click "〔返回选择点〕"
        advance until screen "notebook_3d_screen" timeout 16.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 15.0
        assert eval tuple(clue_order)==dot_clues and dot_has_choice("「……想让侦探看见这一切。」")
        click "「……想让侦探看见这一切。」"
        advance until screen "genealogy_screen" timeout 15.0
        assert eval current_layer()==2 and tuple(clue_order)==dot_clues
        click "返回"
        advance until eval not renpy.get_screen("genealogy_screen") timeout 12.0

    testcase retry_stay_away:
        run Start("dot_n2_qa_entry")
        advance until screen "notebook_3d_screen" timeout 16.0
        click "合上手帐"
        advance until eval dot_has_choice("「想让侦探别来。」") timeout 15.0
        assert eval has("R05") and dot_has_choice("「……想让侦探看见这一切。」")
        run SetVariable("dot_clues",tuple(clue_order))
        click "「想让侦探别来。」"
        advance until screen "ending_screen" timeout 15.0
        assert eval current_layer()==1 and tuple(clue_order)==dot_clues
        click "〔返回选择点〕"
        advance until screen "notebook_3d_screen" timeout 16.0
        click "合上手帐"
        advance until eval dot_has_choice("「想让侦探别来。」") timeout 15.0
        assert eval tuple(clue_order)==dot_clues and dot_has_choice("「……想让侦探看见这一切。」")
        click "「……想让侦探看见这一切。」"
        advance until screen "genealogy_screen" timeout 15.0
        assert eval current_layer()==2 and tuple(clue_order)==dot_clues
        click "返回"
        advance until eval not renpy.get_screen("genealogy_screen") timeout 12.0

    testcase retry_blame_ito:
        run Start("dot_n2_qa_entry")
        advance until screen "notebook_3d_screen" timeout 16.0
        click "合上手帐"
        advance until eval dot_has_choice("「想嫁祸给伊都。」") timeout 15.0
        assert eval has("R05") and dot_has_choice("「……想让侦探看见这一切。」")
        run SetVariable("dot_clues",tuple(clue_order))
        click "「想嫁祸给伊都。」"
        advance until screen "ending_screen" timeout 15.0
        assert eval current_layer()==1 and tuple(clue_order)==dot_clues
        click "〔返回选择点〕"
        advance until screen "notebook_3d_screen" timeout 16.0
        click "合上手帐"
        advance until eval dot_has_choice("「想嫁祸给伊都。」") timeout 15.0
        assert eval tuple(clue_order)==dot_clues and dot_has_choice("「……想让侦探看见这一切。」")
        click "「……想让侦探看见这一切。」"
        advance until screen "genealogy_screen" timeout 15.0
        assert eval current_layer()==2 and tuple(clue_order)==dot_clues
        click "返回"
        advance until eval not renpy.get_screen("genealogy_screen") timeout 12.0

    testcase accept_ending:
        run Start("dot_n2_qa_entry")
        advance until screen "notebook_3d_screen" timeout 16.0
        click "合上手帐"
        advance until eval dot_has_choice("「我不知道。」") timeout 15.0
        assert eval has("R05") and dot_has_choice("「……想让侦探看见这一切。」")
        run SetVariable("dot_clues",tuple(clue_order))
        click "「我不知道。」"
        advance until screen "ending_screen" timeout 15.0
        assert eval current_layer()==1 and tuple(clue_order)==dot_clues

        click "〔就这样结束〕"
        advance until screen "genealogy_screen" timeout 20.0
        assert eval current_layer()==1 and tuple(clue_order)==dot_clues
        click "返回"
        advance until screen "main_menu" timeout 30.0
