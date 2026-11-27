from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.repository import reviews as reviews_repo
from app.repository import suggestions as suggestions_repo
from app.repository.db import connect
from app.schemas import ReviewIn
from app.services.review import check_review
from app.config import CONF_THRESHOLD, SIM_THRESHOLD
from app.services.why import build_why

router = APIRouter()


def _review(suggestion_id: int, decision: str, body: ReviewIn | None):
    note = body.note if body else None
    with connect() as conn:
        suggestion = suggestions_repo.get_suggestion(conn, suggestion_id)
        if suggestion is None:
            return JSONResponse(status_code=404,
                                content={"error": f"Suggestion {suggestion_id} not found"})

        latest = reviews_repo.latest_review(conn, suggestion_id)
        outcome = check_review(decision, suggestion["verdict"],
                               latest["decision"] if latest else None)

        if outcome == "blocked":
            return JSONResponse(status_code=409, content={
                "error": "The guard rejected this suggestion, so it cannot be approved",
                "guard_reason": suggestion["reason"],
            })

        if outcome == "unchanged":
            review, changed = latest, False
        else:
            review, changed = reviews_repo.add_review(conn, suggestion_id, decision, note), True

    return {
        "suggestion_id": suggestion["id"],
        "post_id": suggestion["post_id"],
        "image_id": suggestion["image_id"],
        "guard_verdict": suggestion["verdict"],
        "decision": review["decision"],
        "note": review["note"],
        "changed": changed,
        "reviewed_at": review["created_at"],
    }


@router.post("/suggestions/{suggestion_id}/approve", summary="Approve a suggestion")
def approve(suggestion_id: int, body: ReviewIn | None = None):
    return _review(suggestion_id, "approved", body)


@router.post("/suggestions/{suggestion_id}/reject", summary="Reject a suggestion")
def reject(suggestion_id: int, body: ReviewIn | None = None):
    return _review(suggestion_id, "rejected", body)

@router.get("/suggestions/{suggestion_id}/why",
            summary="Explain why an image was chosen or refused")
def why(suggestion_id: int):
    with connect() as conn:
        row = suggestions_repo.get_suggestion_detail(conn, suggestion_id)
        if row is None:
            return JSONResponse(status_code=404,
                                content={"error": f"Suggestion {suggestion_id} not found"})
        reviews = reviews_repo.list_reviews(conn, suggestion_id)
    return build_why(row, reviews, SIM_THRESHOLD, CONF_THRESHOLD)