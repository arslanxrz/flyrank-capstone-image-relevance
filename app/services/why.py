from dataclasses import asdict

from app.services.guard import explain_candidate


def build_why(row: dict, reviews: list[dict], sim_threshold: float, conf_threshold: float) -> dict:
    warnings: list[str] = []
    current = None

    if row["expected_subject_key"] is None:
        warnings.append(
            "The post text changed after this suggestion was stored, so its subject must be "
            "read again (run /jobs/subjects). The current check is unavailable."
        )
    else:
        checks = explain_candidate(
            expected_subject=row["expected_subject_key"],
            image_subject=row["subject_key"],
            similarity=row["similarity"],
            image_confidence=row["confidence"],
            sim_threshold=sim_threshold,
            conf_threshold=conf_threshold,
        )
        verdict = "accepted" if all(c.passed for c in checks) else "rejected"
        current = {"verdict": verdict, "checks": [asdict(c) for c in checks]}
        if verdict != row["verdict"]:
            warnings.append(
                f"Stored as {row['verdict']}, but with the current thresholds and tags it would be "
                f"{verdict}. Request the post's suggestions again to refresh it."
            )

    latest = reviews[-1] if reviews else None
    if latest and latest["decision"] == "approved" and current and current["verdict"] == "rejected":
        warnings.append("This suggestion was approved, but the guard would now reject it. Review it again.")

    return {
        "suggestion_id": row["id"],
        "post": {
            "id": row["post_id"],
            "title": row["post_title"],
            "expected_subject": row["expected_subject_key"],
        },
        "image": {
            "id": row["image_id"],
            "file_name": row["file_name"],
            "subject": row["subject"],
            "subject_key": row["subject_key"],
            "category": row["category"],
            "caption": row["caption"],
            "attributes": row["attributes"],
            "confidence": row["confidence"],
            "tag_status": row["image_status"],
        },
        "similarity": round(row["similarity"], 4),
        "thresholds": {"similarity": sim_threshold, "confidence": conf_threshold},
        "stored_verdict": {
            "verdict": row["verdict"],
            "reason": row["reason"],
            "decided_at": row["created_at"],
        },
        "current_check": current,
        "reviews": reviews,
        "latest_review": latest,
        "warnings": warnings,
    }