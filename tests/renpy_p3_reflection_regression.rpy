# Isolated test profile only; the fixture does not exercise the full hidden ending.
label dot_p3_reflection_fixture:
    $ set_layer(3)
    "DOT_P3_REFLECTION_FIXTURE"
    return

testsuite dot_p3_fixture:
    testcase offline_reflection_does_not_reclassify_the_trap:
        run Start("dot_p3_reflection_fixture")
        advance until "DOT_P3_REFLECTION_FIXTURE" timeout 10.0
        assert eval hs_drive_state("P-P3") == "none"
        run Function(hs_submit_ui, "P-P3")
        assert eval hs_results.get("P-P3") == "thought" and not hs_reflect_fired.get("P-P3")
        $ set_layer(4)
        run Function(hs_submit_ui, "P-P3")
        assert eval not hs_reflect_fired.get("P-P3") and not has("C_动机之下的动机")
        $ add_clue("H30", category="H")
        $ add_clue("R10", category="R")
        assert eval has("R10")
        run Function(hs_submit_ui, "P-P3")
        assert eval hs_results.get("P-P3") == "thought"
        assert eval hs_reflect_fired.get("P-P3") and has("C_动机之下的动机")
        $ dot_count = len(hs_reflect_fired)
        run Function(hs_submit_ui, "P-P3")
        assert eval len(hs_reflect_fired) == dot_count
