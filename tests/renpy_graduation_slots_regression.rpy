# Run in an isolated test profile (graduation success writes an achievement).
testsuite dot_grad:
    testcase correct_and_reassign_fragment:
        run Start("graduation_intro")
        advance until screen "rules_graduation_screen" timeout 38.0
        assert eval grad_slots == [[], [], []] and grad_cursor == 0
        pause 0.65
        click "选择规则二"
        assert eval grad_cursor == 1
        click "你读到的一切，都经过香月之手"
        assert eval grad_slots[1] == ["narrator_pen"] and not grad_slots[0]
        click "真相只在最后一刻才会自己显现"
        assert eval "fake_end" in grad_slots[1]
        click "选择规则一"
        click "真相只在最后一刻才会自己显现"
        assert eval not any("fake_end" in slot for slot in grad_slots)
        click "死者是谁、哪天死、什么死法——从不改变"
        click "每一具尸体对应哪部奎因——从不改变"
        click "选择规则三"
        click "每个答案背后，都有一个写下答案的人"
        assert eval grad_all_ok()
        click "提交我归纳的三条规则"
        advance until "（原来如此……从不改变的是现象，被借走的是眼睛，而写答案的人，一路推到了你。）" timeout 18.0
        assert eval "graduated" in persistent.unlocked_achievements
