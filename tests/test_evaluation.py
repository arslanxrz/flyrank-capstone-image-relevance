from app.services.evaluation import (
    PostCase, Summary, best_run, evaluate_post, summarize, sweep,
)
from app.services.matching import Candidate


def c(name, subject, sim, conf=0.95):
    return Candidate(1, name, subject, conf, sim)


def case(post_id, subject, correct, ranked):
    return PostCase(post_id, subject, correct, ranked)


def test_correct_when_first_accepted_is_the_labeled_image():
    o = evaluate_post(case(8, "red fox", "fox_01.jpg", [c("fox_01.jpg", "red fox", 0.88)]), 0.6, 0.6)
    assert o.kind == "correct"


def test_wrong_species_is_skipped_by_the_guard():
    ranked = [c("wolf_01.jpg", "wolf", 0.90), c("fox_01.jpg", "red fox", 0.80)]
    o = evaluate_post(case(8, "red fox", "fox_01.jpg", ranked), 0.6, 0.6)
    assert o.answer == "fox_01.jpg"
    assert o.kind == "correct"


def test_wrong_image_when_another_accepted_image_ranks_first():
    ranked = [c("fox_02.jpg", "red fox", 0.90), c("fox_01.jpg", "red fox", 0.85)]
    o = evaluate_post(case(8, "red fox", "fox_01.jpg", ranked), 0.6, 0.6)
    assert o.kind == "wrong_image"


def test_missed_when_nothing_passes():
    o = evaluate_post(case(8, "red fox", "fox_01.jpg", [c("fox_01.jpg", "red fox", 0.50)]), 0.6, 0.6)
    assert o.kind == "missed"


def test_post_with_no_correct_image_is_refused():
    o = evaluate_post(case(99, "other", None, [c("fox_01.jpg", "red fox", 0.95)]), 0.6, 0.6)
    assert o.kind == "correct_refusal"


def test_false_accept_becomes_a_refusal_with_a_stricter_threshold():
    desert = case(12, "red fox", None, [c("fox_05.jpg", "red fox", 0.77)])
    assert evaluate_post(desert, 0.60, 0.6).kind == "false_accept"
    assert evaluate_post(desert, 0.80, 0.6).kind == "correct_refusal"


def test_summary_counts_and_precision():
    cases = [
        case(1, "red fox", "a.jpg", [c("a.jpg", "red fox", 0.9)]),            # correct
        case(2, "red fox", "b.jpg", [c("x.jpg", "red fox", 0.9)]),            # wrong_image
        case(3, "red fox", "d.jpg", [c("d.jpg", "red fox", 0.3)]),            # missed
        case(4, "other", None, [c("a.jpg", "red fox", 0.9)]),                 # correct_refusal
        case(5, "red fox", None, [c("a.jpg", "red fox", 0.9)]),               # false_accept
    ]
    s = summarize([evaluate_post(k, 0.6, 0.6) for k in cases])
    assert (s.labeled, s.correct, s.wrong_image, s.missed) == (3, 1, 1, 1)
    assert (s.unlabeled, s.correct_refusals, s.false_accepts) == (2, 1, 1)
    assert s.precision == 1 / 3
    assert s.total_correct == 2


def test_higher_threshold_trades_false_accepts_for_misses():
    cases = [
        case(1, "red fox", "fox_01.jpg", [c("fox_01.jpg", "red fox", 0.80)]),
        case(2, "red fox", None, [c("fox_05.jpg", "red fox", 0.77)]),
    ]
    totals = [s.total_correct for _, s in sweep(cases, [0.70, 0.78, 0.82], 0.6)]
    assert totals == [1, 2, 1]


def test_best_run_takes_the_longest_stretch():
    def s(total):
        return Summary(total, total, 0, 0, 0, 0, 0)

    results = [(0.70, s(1)), (0.71, s(2)), (0.72, s(2)), (0.73, s(1)), (0.74, s(2))]
    assert best_run(results) == (2, 0.71, 0.72)