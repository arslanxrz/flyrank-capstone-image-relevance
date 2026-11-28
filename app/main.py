from contextlib import asynccontextmanager

from fastapi import FastAPI
from app.errors import register_error_handlers

from app.api import costs, jobs
from app.repository import jobs as jobs_repo
from app.api import costs, jobs, posts
from app.repository.db import connect
from app.repository.migrate import run_migrations
from app.api import costs, jobs, posts, suggestions
import logging

logging.basicConfig(level=logging.INFO)

@asynccontextmanager
async def lifespan(app: FastAPI):
    run_migrations()
    with connect() as conn:
        jobs_repo.fail_stale(conn)
    yield

app = FastAPI(title="Image Relevance Engine", lifespan=lifespan)
register_error_handlers(app)
app.include_router(jobs.router)
app.include_router(costs.router)
app.include_router(posts.router)
app.include_router(suggestions.router)

@app.get("/health")
def health():
    return {"status":"ok"}