# No ending is recorded or saved by this fixture: it exercises the screen stack.
label dot_ending_replay_nested_fixture:
    $ main_menu = False
    $ collected = ["H12", "H21", "R13"]
    $ clue_order = ["H12", "H30", "H21", "R13"]
    $ clue_meta = {"H12": {"title": "QA head", "text": "QA head text", "category": "H"}, "H30": {"title": "QA stale future clue", "text": "QA stale text", "category": "H"}, "H21": {"title": "QA ash", "text": "QA ash text", "category": "H"}, "R13": {"title": "QA original R13", "text": "QA original description", "category": "R"}}
    $ _qa_evidence_before_replay = (list(collected), list(clue_order), {cid: dict(info) for cid, info in clue_meta.items()})
    $ _qa_nested_replay_return = renpy.call_screen("ending_screen", layer=4, show_truth=False, branch="unspoken")
    "QA original ending returned."
    return

testsuite dot_ending_replay_nested:
    testcase nested_replay_returns_to_current_ending_without_writing_notes:
        run Start("dot_ending_replay_nested_fixture")
        pause until screen "ending_screen" timeout 12.0
        click "〔证据回放〕"
        pause until screen "replay_screen" timeout 10.0
        click "下一条 →"
        click "下一条 →"
        assert eval renpy.get_screen("replay_screen").scope["_rl_idx"] == 2
        assert eval replay_clue_display("R13", 4) == ("QA original", "QA original description")
        click "线索图"
        pause until screen "clue_graph_screen" timeout 10.0
        assert eval set(renpy.get_screen("clue_graph_screen").scope["_pos"]) == {"H12", "H21"}
        keysym "K_RIGHT"
        assert eval renpy.get_screen("clue_graph_screen").scope["_sel"] == "H12"
        assert eval renpy.get_screen("clue_graph_screen").scope["_rel"] == ["H21"]
        keysym "K_ESCAPE"
        pause until eval renpy.get_screen("clue_graph_screen") is None timeout 5.0
        assert eval renpy.get_screen("replay_screen").scope["_rl_idx"] == 2
        assert eval renpy.get_screen("replay_screen").scope["_rl_layer"] == 4
        click "合上"
        pause until eval renpy.get_screen("replay_screen") is None timeout 5.0
        assert eval renpy.get_screen("ending_screen").scope["branch"] == "unspoken"
        assert eval (collected, clue_order, clue_meta) == _qa_evidence_before_replay
        click "〔返回选择点〕"
        advance until "QA original ending returned." timeout 10.0
        assert eval _qa_nested_replay_return == "retry"
