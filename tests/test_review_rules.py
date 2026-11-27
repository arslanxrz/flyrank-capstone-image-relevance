from app.services.review import check_review


def test_cannot_approve_a_guard_rejected_suggestion():
    assert check_review("approved", "rejected", None) == "blocked"


def test_can_reject_a_guard_rejected_suggestion():
    assert check_review("rejected", "rejected", None) == "record"


def test_approve_an_accepted_suggestion():
    assert check_review("approved", "accepted", None) == "record"


def test_repeating_the_same_decision_changes_nothing():
    assert check_review("approved", "accepted", "approved") == "unchanged"


def test_changing_your_mind_is_recorded():
    assert check_review("rejected", "accepted", "approved") == "record"


def test_block_wins_over_unchanged():
    assert check_review("approved", "rejected", "approved") == "blocked"