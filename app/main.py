from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.repository.migrate import run_migrations

@asynccontextmanager
async def lifespan(app:FastAPI):
    run_migrations()
    yield

app = FastAPI(title="Image Relevance Engine", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status":"Ok"}