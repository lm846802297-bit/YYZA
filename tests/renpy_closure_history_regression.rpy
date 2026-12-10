# 隔离测试：用真实文书面板验证全新档和已有记录的读写。
label dot_closure_boot:
    $ persistent.closure_history = None
    call open_closure_report("L1")
    "已返回主线。"
    return

label dot_closure_existing:
    $ persistent.closure_history = [{"layer": "L3", "answers": {}}]
    call open_closure_report("L1")
    "已返回主线。"
    return

testsuite dot_closure_history:
    testcase reserve_with_uninitialized_history:
        run Start("dot_closure_boot")
        pause until screen "closure_report_screen" timeout 10.0
        assert eval persistent.closure_history is None
        click "我不完全认同，先记下"
        advance until "已返回主线。" timeout 24.0
        assert eval len(persistent.closure_history) == 1
        assert eval persistent.closure_history[-1] == {"layer": "L1", "answers": {}, "reserve": True}

    testcase submit_keeps_existing_records:
        run Start("dot_closure_existing")
        pause until screen "closure_report_screen" timeout 10.0
        click "斩首"
        pause 0.1
        click "演给在场众人看的"
        pause 0.1
        click "像搭好的舞台布景"
        pause 0.1
        click "写下这份解释"
        advance until "已返回主线。" timeout 24.0
        assert eval len(persistent.closure_history) == 2
        assert eval persistent.closure_history[0] == {"layer": "L3", "answers": {}}
        assert eval persistent.closure_history[1].get("layer") == "L1" and len(persistent.closure_history[1]["answers"]) == 3
