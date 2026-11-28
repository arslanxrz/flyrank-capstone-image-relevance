from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from app.config import CONF_THRESHOLD, GEMINI_EMBEDDING_MODEL, SIM_THRESHOLD
from app.repository import posts as posts_repo
from app.repository import suggestions as suggestions_repo
from app.repository import vectors as vectors_repo
from app.repository.db import connect
from app.services.matching import rank_images
from app.services.suggest import evaluate_ranked, select

router = APIRouter()


def _item(ev, suggestion_id: int) -> dict:
    c = ev.candidate
    return {
        "suggestion_id": suggestion_id,
        "rank": ev.rank,
        "image_id": c.image_id,
        "file_name": c.file_name,
        "subject_key": c.subject_key,
        "confidence": c.confidence,
        "similarity": round(c.similarity, 4),
        "verdict": "accepted" if ev.guard.accepted else "rejected",
        "reason": ev.guard.reason,
    }


def _save(conn, post_id: int, ev) -> dict:
    suggestion_id = suggestions_repo.save_suggestion(
        conn, post_id, ev.candidate.image_id, ev.candidate.similarity,
        "accepted" if ev.guard.accepted else "rejected", ev.guard.reason,
    )
    return _item(ev, suggestion_id)


@router.get("/posts/{post_id}/images",
            summary="Ranked image suggestions, checked by the mismatch guard")
def suggest_images(post_id: int,
                   limit: int = Query(3, ge=1, le=10),
                   force_image_id: int | None = None,
                   force_image: str | None = Query(None, max_length=200)):
    with connect() as conn:
        post = posts_repo.get_post(conn, post_id)
        if post is None:
            return JSONResponse(status_code=404, content={"error": f"Post {post_id} not found"})

        post_vector = vectors_repo.get_post_vector(conn, post_id)
        images = vectors_repo.images_with_vectors(conn, GEMINI_EMBEDDING_MODEL)
        ready = bool(
            post["expected_subject_key"] and images and post_vector
            and post_vector["model"] == GEMINI_EMBEDDING_MODEL
        )
        if not ready:
            return JSONResponse(status_code=409, content={
                "error": f"Post {post_id} is not ready: run /jobs/subjects and /jobs/embed first"})

        evaluated = evaluate_ranked(
            post["expected_subject_key"], rank_images(post_vector["vector"], images))
        
        forced = force_image_id is not None or force_image is not None
        if forced:
            chosen = [e for e in evaluated
                      if e.candidate.image_id == force_image_id or e.candidate.file_name == force_image]
            if not chosen:
                return JSONResponse(status_code=404, content={
                    "error": "Image not found or not embedded"})
                    
            accepted = [e for e in chosen if e.guard.accepted]
            rejected = [e for e in chosen if not e.guard.accepted]
        else:
            accepted, rejected = select(evaluated, limit)

        accepted_items = [_save(conn, post_id, e) for e in accepted]
        rejected_items = [_save(conn, post_id, e) for e in rejected]

    return {
        "post_id": post["id"],
        "post_title": post["title"],
        "expected_subject": post["expected_subject_key"],
        "forced": forced,
        "status": "match" if accepted_items else "no_confident_match",
        "message": None if accepted_items else
                   "No confident match: no image passed the guard. See the reasons below.",
        "thresholds": {"similarity": SIM_THRESHOLD, "confidence": CONF_THRESHOLD},
        "suggestions": accepted_items,
        "rejected": rejected_items,
    }

@router.get("/posts", summary="List posts with their expected subject")
def list_posts():
    with connect() as conn:
        rows = posts_repo.list_posts(conn)
    return [{"id": r["id"], "title": r["title"], "expected_subject": r["expected_subject_key"]}
            for r in rows]