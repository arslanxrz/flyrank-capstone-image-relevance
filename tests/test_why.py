from app.services.why import build_why


def row(**overrides):
    base = dict(
        id=1, post_id=8, image_id=20, similarity=0.88, verdict="accepted",
        reason="Accepted: subject, similarity and confidence checks passed", created_at=None,
        post_title="A Red Fox on a Snowy Ridge", expected_subject_key="red fox",
        file_name="fox_01.jpg", subject="red fox", subject_key="red fox", category="animal",
        caption="A fox on snow.", attributes=["snow"], confidence=0.98, image_status="ok",
    )
    base.update(overrides)
    return base


def why(r, reviews=(), sim=0.60, conf=0.60):
    return build_why(r, list(reviews), sim, conf)


def test_accepted_suggestion_passes_all_three_checks():
    result = why(row())
    assert [c["name"] for c in result["current_check"]["checks"]] == ["subject", "similarity", "confidence"]
    assert all(c["passed"] for c in result["current_check"]["checks"])
    assert result["current_check"]["verdict"] == "accepted"
    assert result["warnings"] == []


def test_wolf_fails_only_the_subject_check():
    result = why(row(subject_key="wolf", verdict="rejected", reason="Subject mismatch"))
    assert [c["passed"] for c in result["current_check"]["checks"]] == [False, True, True]
    assert result["warnings"] == []


def test_stricter_threshold_flags_a_stale_verdict():
    result = why(row(similarity=0.70), sim=0.80)
    assert result["current_check"]["verdict"] == "rejected"
    assert "Stored as accepted" in result["warnings"][0]


def test_approved_but_now_rejected_is_flagged():
    reviews = [{"id": 1, "decision": "approved", "note": None, "created_at": None}]
    result = why(row(similarity=0.70), reviews=reviews, sim=0.80)
    assert any("was approved, but the guard would now reject" in w for w in result["warnings"])


def test_post_with_cleared_subject_has_no_current_check():
    result = why(row(expected_subject_key=None))
    assert result["current_check"] is None
    assert "post text changed" in result["warnings"][0]


def test_unspecified_post_skips_the_subject_check():
    result = why(row(expected_subject_key="unspecified", subject_key="wolf"))
    assert result["current_check"]["checks"][0]["passed"] is True
    assert "Skipped" in result["current_check"]["checks"][0]["detail"]