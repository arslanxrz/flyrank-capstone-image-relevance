from dataclasses import dataclass

from app.services.matching import Candidate
from app.services.suggest import evaluate_ranked


@dataclass(frozen=True)
class PostCase:
    post_id: int
    expected_subject: str
    correct: str | None            # labeled image file name, or None
    ranked: list[Candidate]


@dataclass(frozen=True)
class PostOutcome:
    post_id: int
    correct: str | None
    answer: str | None             # first image that passed the guard
    answer_similarity: float | None

    @property
    def kind(self) -> str:
        if self.correct is None:
            return "correct_refusal" if self.answer is None else "false_accept"
        if self.answer is None:
            return "missed"
        return "correct" if self.answer == self.correct else "wrong_image"


@dataclass(frozen=True)
class Summary:
    labeled: int
    correct: int
    wrong_image: int
    missed: int
    unlabeled: int
    correct_refusals: int
    false_accepts: int

    @property
    def precision(self) -> float:
        return self.correct / self.labeled if self.labeled else 0.0

    @property
    def total_correct(self) -> int:
        return self.correct + self.correct_refusals


def evaluate_post(case: PostCase, sim: float, conf: float) -> PostOutcome:
    evaluated = evaluate_ranked(case.expected_subject, case.ranked, sim, conf)
    first = next((e for e in evaluated if e.guard.accepted), None)
    return PostOutcome(
        case.post_id,
        case.correct,
        first.candidate.file_name if first else None,
        first.candidate.similarity if first else None,
    )


def summarize(outcomes: list[PostOutcome]) -> Summary:
    kinds = [o.kind for o in outcomes]
    return Summary(
        labeled=sum(1 for o in outcomes if o.correct is not None),
        correct=kinds.count("correct"),
        wrong_image=kinds.count("wrong_image"),
        missed=kinds.count("missed"),
        unlabeled=sum(1 for o in outcomes if o.correct is None),
        correct_refusals=kinds.count("correct_refusal"),
        false_accepts=kinds.count("false_accept"),
    )


def sweep(cases: list[PostCase], sims: list[float], conf: float) -> list[tuple[float, Summary]]:
    """Ranking is computed once per post, so trying many thresholds is cheap."""
    return [(sim, summarize([evaluate_post(c, sim, conf) for c in cases])) for sim in sims]


def best_run(results: list[tuple[float, Summary]]) -> tuple[int, float, float]:
    """The longest stretch of thresholds that all give the best total. Returns (best, first, last)."""
    best = max(s.total_correct for _, s in results)
    runs, current = [], []
    for sim, s in results:
        if s.total_correct == best:
            current.append(sim)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    longest = max(runs, key=len)
    return best, longest[0], longest[-1]