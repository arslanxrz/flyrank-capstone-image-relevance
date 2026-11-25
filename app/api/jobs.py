from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import JSONResponse

from app.jobs.subjects import run_subject_job
from app.repository import posts as posts_repo

from app.jobs.batch import run_classify_job
from app.repository import images as images_repo
from app.repository import jobs as jobs_repo
from app.repository.db import connect

from app.jobs.embed import pending_work, run_embed_job

router = APIRouter()


@router.post("/jobs/classify", status_code=202, summary="Start the image tagging batch job")
def start_classify(background_tasks: BackgroundTasks):
    with connect() as conn:
        if jobs_repo.running_job(conn , "classify"):
            return JSONResponse(status_code=409, content={"error": "a classify job is already running"})
        total = len(images_repo.pending_images(conn))
        job_id = jobs_repo.create_job(conn, "classify", total)
    background_tasks.add_task(run_classify_job, job_id)
    return {"job_id": job_id, "total": total, "status": "running"}

@router.post("/jobs/embed", status_code=202, summary="Embed all images and posts")
def start_embed(background_tasks: BackgroundTasks):
    with connect() as conn:
        if jobs_repo.running_job(conn, "embed"):
            return JSONResponse(status_code=409, content={"error": "an embed job is already running"})
        total = len(pending_work(conn))
        job_id = jobs_repo.create_job(conn, "embed", total)
    background_tasks.add_task(run_embed_job, job_id)
    return {"job_id": job_id, "total": total, "status": "running"}

@router.get("/jobs/{job_id}", summary="Progress of a job")
def get_job(job_id: int):
    with connect() as conn:
        job = jobs_repo.get_job(conn, job_id)
    if job is None:
        return JSONResponse(status_code=404, content={"error": f"Job {job_id} not found"})
    return job

@router.post("/jobs/subjects", status_code=202, summary="Find the expected subject of each post")
def start_subjects(background_tasks: BackgroundTasks):
    with connect() as conn:
        if jobs_repo.running_job(conn, "subjects"):
            return JSONResponse(status_code=409, content={"error": "a subjects job is already running"})
        total = len(posts_repo.posts_needing_subject(conn))
        job_id = jobs_repo.create_job(conn, "subjects", total)
    background_tasks.add_task(run_subject_job, job_id)
    return {"job_id": job_id, "total": total, "status": "running"}