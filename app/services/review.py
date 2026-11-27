def check_review(decision: str, guard_verdict: str, latest_decision: str | None) -> str:
    """Returns 'blocked', 'unchanged' or 'record'."""
    if decision == "approved" and guard_verdict != "accepted":
        return "blocked"
    if latest_decision == decision:
        return "unchanged"
    return "record"