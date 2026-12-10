
label dot_n3_none_end:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = []
    $ set_layer(2)
    jump node_n3

label dot_n3_none_unwritten:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = []
    $ set_layer(2)
    jump node_n3

label dot_n3_none_nobody:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = []
    $ set_layer(2)
    jump node_n3

label dot_n3_agree:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = ["R06","R07","R25"]
    $ set_layer(2)
    jump node_n3

label dot_n4_low_unresolved:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = []
    $ set_layer(4)
    jump node_n4

label dot_n4_low_killed:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = []
    $ set_layer(4)
    jump node_n4

label dot_n4_ex:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = ["R08","R09","R10"]
    $ set_layer(4)
    jump node_n4

label dot_n4_stop:
    $ main_menu = False
    $ set_story_day(7)
    $ persistent.achieved_endings = []
    $ persistent.l3_variants = None
    $ persistent.l4_variants = None
    $ persistent.n4_prev_missed = False
    $ _n4_prejudged = True
    $ collected = ["R08","R09","R10","R11"]
    $ set_layer(4)
    jump node_n4

testsuite dot_votes:
    testcase n3_none_end:
        run Start("dot_n3_none_end")
        advance until screen "dual_opposition_panel" timeout 25.0
        click "×"
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "〔就这样结束〕"
        advance until screen "ending_screen" timeout 35.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 2
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
    testcase n3_none_unwritten:
        run Start("dot_n3_none_unwritten")
        advance until screen "dual_opposition_panel" timeout 25.0
        click "×"
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "还有一条，我始终没能握在手里"
        advance until screen "ending_screen" timeout 60.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3
        assert eval persistent.l4_variants in (None, [])
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
        assert eval 'unwritten' in persistent.l3_variants
    testcase n3_none_nobody:
        run Start("dot_n3_none_nobody")
        advance until screen "dual_opposition_panel" timeout 25.0
        click "×"
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "我谁的话，都不信"
        advance until screen "ending_screen" timeout 60.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3
        assert eval persistent.l4_variants in (None, [])
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
        assert eval 'nobody' in persistent.l3_variants
    testcase n3_agree:
        run Start("dot_n3_agree")
        advance until screen "dual_opposition_panel" timeout 25.0
        click "×"
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "附和。"
        advance until screen "ending_screen" timeout 35.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 3
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
    testcase n4_low_unresolved:
        run Start("dot_n4_low_unresolved")
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "低下头，装作什么都没察觉"
        advance until screen "ending_screen" timeout 60.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 4
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
        assert eval 'unresolved' in persistent.l4_variants
    testcase n4_low_killed:
        run Start("dot_n4_low_killed")
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "忍不住往那边多看了一眼"
        advance until screen "ending_screen" timeout 60.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 4
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
        assert eval 'killed' in persistent.l4_variants
    testcase n4_ex:
        run Start("dot_n4_ex")
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "「……香月。」"
        advance until screen "ending_screen" timeout 35.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 0
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
    testcase n4_stop:
        run Start("dot_n4_stop")
        advance until screen "notebook_3d_screen" timeout 25.0
        click "合上手帐"
        advance until screen "choice" timeout 35.0
        click "〔就这样结束〕"
        advance until screen "ending_screen" timeout 35.0
        assert eval renpy.get_screen("ending_screen").scope["layer"] == 4
        click "〔就这样结束〕"
        advance until screen "main_menu" timeout 60.0
        assert eval main_menu
