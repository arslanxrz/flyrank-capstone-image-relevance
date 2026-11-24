from dataclasses import dataclass

from app.config import CONF_THRESHOLD , SIM_THRESHOLD

@dataclass(frozen=True)
class GuardResult:
    accepted : bool
    check : str | None
    reason : str

def check_candidate(
    *,
    expected_subject: str,
    image_subject : str,
    similarity : float,
    image_confidence : float,
    sim_threshold: float = SIM_THRESHOLD,
    conf_threshold: float = CONF_THRESHOLD,     
) -> GuardResult:
    expected = expected_subject.strip().lower()
    detected = image_subject.strip().lower()

    if expected != "other" and detected !=expected:
        return GuardResult(
            False, "subject",
            f"Subject mismatch: expected {expected}, detected {detected}",
        )

    if similarity < sim_threshold:
        return GuardResult(
            False, "similarity",
            f"Similarity {similarity:.2f} is below the threshold {sim_threshold:.2f}",
        )

    if image_confidence < conf_threshold:
        return GuardResult(
            False,"confidence",
            f"Image confidence {image_confidence:.2f} is below the threshold {conf_threshold:.2f}",
        )
    return GuardResult(True, None, "Accepted: subject, similarity and confidence checks passed")