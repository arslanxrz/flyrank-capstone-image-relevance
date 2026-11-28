from dataclasses import dataclass

from app.services.guard import GuardResult, check_candidate
from app.services.matching import Candidate
from app.config import CONF_THRESHOLD, SIM_THRESHOLD


@dataclass(frozen=True)
class Evaluated:
    rank: int            # position in the similarity ranking, 1 = best
    candidate: Candidate
    guard: GuardResult


def evaluate_ranked(
    expected_subject: str,
    ranked: list[Candidate],
    sim_threshold: float = SIM_THRESHOLD,
    conf_threshold: float = CONF_THRESHOLD,
) -> list[Evaluated]:
    """Run the guard on every ranked candidate."""
    return [
        Evaluated(
            rank,
            c,
            check_candidate(
                expected_subject=expected_subject,
                image_subject=c.subject_key,
                similarity=c.similarity,
                image_confidence=c.confidence,
                sim_threshold=sim_threshold,
                conf_threshold=conf_threshold,
            ),
        )
        for rank, c in enumerate(ranked, start=1)
    ]


def select(evaluated: list[Evaluated], limit: int, rejected_limit: int = 5):
    """Best accepted candidates, plus the best-scoring rejected ones (shown so the reasons are visible)."""
    accepted = [e for e in evaluated if e.guard.accepted][:limit]
    rejected = [e for e in evaluated if not e.guard.accepted][:rejected_limit]
    return accepted, rejected