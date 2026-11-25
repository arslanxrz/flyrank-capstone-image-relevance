from app.services.guard import UNSPECIFIED, check_candidate


def run(**overrides):
    args = dict(
        expected_subject="red fox",
        image_subject="red fox",
        similarity=0.80,
        image_confidence=0.95,
        sim_threshold=0.60,
        conf_threshold=0.60,
    )
    args.update(overrides)
    return check_candidate(**args)


def test_accepts_a_good_match():
    result = run()
    assert result.accepted
    assert result.check is None


def test_rejects_wolf_for_fox_post():
    result = run(image_subject="wolf", similarity=0.90)
    assert not result.accepted
    assert result.check == "subject"
    assert "expected red fox" in result.reason
    assert "detected wolf" in result.reason


def test_rejects_low_similarity():
    result = run(similarity=0.40)
    assert not result.accepted
    assert result.check == "similarity"


def test_rejects_low_image_confidence():
    result = run(image_confidence=0.10)
    assert not result.accepted
    assert result.check == "confidence"


def test_subject_check_runs_first():
    result = run(image_subject="dog", similarity=0.10, image_confidence=0.10)
    assert result.check == "subject"


def test_unspecific_post_skips_subject_check():
    result = run(expected_subject=UNSPECIFIED, image_subject="wolf")
    assert result.accepted


def test_unspecific_post_still_checks_similarity():
    result = run(expected_subject=UNSPECIFIED, image_subject="wolf", similarity=0.30)
    assert result.check == "similarity"


def test_specific_post_rejects_image_tagged_other():
    result = run(image_subject="other")
    assert result.check == "subject"


def test_threshold_boundary_is_accepted():
    result = run(similarity=0.60, image_confidence=0.60)
    assert result.accepted

def test_post_about_uncovered_subject_rejects_everything():
    result = run(expected_subject="other", image_subject="other", similarity=0.95)
    assert not result.accepted
    assert result.check == "subject"