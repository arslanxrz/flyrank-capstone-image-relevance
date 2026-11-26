from app.services.matching import Candidate
from app.services.suggest import evaluate_ranked, select


def cand(image_id, name, subject, similarity, confidence=0.95):
    return Candidate(image_id, name, subject, confidence, similarity)


RANKED = [
    cand(1, "wolf_01.jpg", "wolf", 0.90),       # most similar, wrong animal
    cand(2, "fox_01.jpg", "red fox", 0.85),
    cand(3, "fox_02.jpg", "red fox", 0.80),
    cand(4, "dog_01.jpg", "dog", 0.70),
]


def test_wolf_is_rejected_even_though_it_ranks_first():
    evaluated = evaluate_ranked("red fox", RANKED)
    assert evaluated[0].guard.accepted is False
    assert evaluated[0].guard.check == "subject"
    assert evaluated[0].rank == 1


def test_best_fox_is_the_first_suggestion():
    accepted, _ = select(evaluate_ranked("red fox", RANKED), limit=3)
    assert [e.candidate.file_name for e in accepted] == ["fox_01.jpg", "fox_02.jpg"]
    assert accepted[0].rank == 2


def test_limit_caps_accepted_results():
    accepted, _ = select(evaluate_ranked("red fox", RANKED), limit=1)
    assert len(accepted) == 1


def test_rejected_list_is_capped_and_ordered_by_similarity():
    _, rejected = select(evaluate_ranked("red fox", RANKED), limit=3, rejected_limit=1)
    assert [e.candidate.file_name for e in rejected] == ["wolf_01.jpg"]


def test_post_about_uncovered_subject_gets_no_suggestions():
    accepted, rejected = select(evaluate_ranked("other", RANKED), limit=3)
    assert accepted == []
    assert rejected[0].guard.reason.startswith("Subject not covered")


def test_unspecified_post_accepts_any_subject_above_thresholds():
    accepted, _ = select(evaluate_ranked("unspecified", RANKED), limit=3)
    assert accepted[0].candidate.file_name == "wolf_01.jpg"