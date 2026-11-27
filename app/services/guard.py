from dataclasses import dataclass

from app.config import CONF_THRESHOLD , SIM_THRESHOLD

UNSPECIFIED = "unspecified"

@dataclass(frozen=True)
class GuardResult:
    accepted : bool
    check : str | None
    reason : str

@dataclass(frozen=True)
class CheckOutcome:
    name: str
    passed: bool
    detail: str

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

    if expected == "other":
        return GuardResult(
            False, "subject",
            "Subject not covered: the post is about something the image library cannot identify",
        )
    if expected != UNSPECIFIED and detected != expected:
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


def explain_candidate(
    *,
    expected_subject: str,
    image_subject: str,
    similarity: float,
    image_confidence: float,
    sim_threshold: float = SIM_THRESHOLD,
    conf_threshold: float = CONF_THRESHOLD,
) -> list[CheckOutcome]:
    """Every check with its result, in guard order. Same rules as check_candidate."""
    expected = expected_subject.strip().lower()
    detected = image_subject.strip().lower()

    if expected == "other":
        subject = CheckOutcome("subject", False,
                               "Subject not covered: the post is about something the image library cannot identify")
    elif expected == UNSPECIFIED:
        subject = CheckOutcome("subject", True, "Skipped: the post names no specific species")
    elif detected != expected:
        subject = CheckOutcome("subject", False, f"Subject mismatch: expected {expected}, detected {detected}")
    else:
        subject = CheckOutcome("subject", True, f"Subject matches: {detected}")

    sim = CheckOutcome(
        "similarity", similarity >= sim_threshold,
        f"Similarity {similarity:.2f} against a threshold of {sim_threshold:.2f}",
    )
    conf = CheckOutcome(
        "confidence", image_confidence >= conf_threshold,
        f"Image confidence {image_confidence:.2f} against a threshold of {conf_threshold:.2f}",
    )
    return [subject, sim, conf]