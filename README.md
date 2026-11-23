# Image Relevance Engine

A backend that matches blog posts to the right image **by meaning**, not by filename or keyword, and **refuses to guess** when no image is a good enough match.

A vision model tags each image, embeddings rank images against a post, and a mismatch guard rejects wrong-but-similar results (for example, a wolf photo for a fox article) with a readable reason.

> **Status:** Phase 1 (design) complete. Implementation starts in Phase 2.

> **Status:** Phase 2 (image understanding) complete: all 40 images are tagged and every AI call is logged with its cost. Embeddings, ranking and the mismatch guard come in Phase 3.

## How it works

```
Images --(batch job)--> Vision model --> validated tags --> image_metadata
                                           |-- embed(caption + subject + attributes) --> image_vectors
Posts  ----------------> embed(title + body) ---------------------------------------> post_vectors

GET /posts/{id}/images --> similarity ranking --> mismatch guard
                                                     |-- ranked suggestion
                                                     |-- "no confident match" + reasons
                                              --> review: approve / reject
```

Full design: [docs/design.md](docs/design.md)

## stack

Python, FastAPI, Pydantic, PostgreSQL in Docker, Gemini (vision and embeddings, free tier).

## Run it

Requirements: Docker Desktop, and a free Gemini API key from Google AI Studio.

```bash
cp .env.example .env        # Windows Command Prompt: copy .env.example .env
```

Open `.env` and set:

| Variable | Meaning |
|---|---|
| `GEMINI_API_KEY` | your own API key (never commit `.env`) |
| `GEMINI_VISION_MODEL` | a current Gemini model that accepts images, taken from Google's models page |
| `POSTGRES_PASSWORD` | any password for the local database |
| `MAX_CALLS` | the batch job stops after this many AI calls (budget guard) |
| `CALL_DELAY_SECONDS` | pause between images, to stay under the free-tier rate limit |
| `CONF_THRESHOLD` | images with confidence below this are flagged `low_confidence` |

Then start the stack, load the images, and tag them:

```bash
docker compose up --build -d
docker compose run --rm api python -m scripts.seed
curl -X POST http://localhost:8000/jobs/classify
```

Check progress with `curl http://localhost:8000/jobs/<job_id>`, and see every AI call with `curl http://localhost:8000/costs`. API docs are at http://localhost:8000/docs.

The job is **idempotent**: images that already have a valid result are skipped, so running it again makes no new AI calls. Images that failed are retried. If the API answers `429` (rate limit), the job can be started again later and continues with the images that are left.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness check |
| POST | `/jobs/classify` | start the image tagging job (`409` if one is already running) |
| GET | `/jobs/{id}` | job progress: total, done, failed, status |
| GET | `/costs` | log of every AI call with tokens and cost |

The ranking and review endpoints are added in Phases 3 and 4.

## Data

- About 40 images from Unsplash and Pexels (free-license sites), resized to about 1024 px.
- Several animal species, including deliberate look-alikes (fox, wolf, jackal, dog) to test the guard, plus one hard image (blurry, unclear subject).
- `data/posts.json`: posts written for the corpus.
- `data/eval_set.json`: the one correct image for each post, or `null` when none exists.

## Project layout

```
docs/design.md       design document
data/                images, posts, eval set
app/api/             HTTP routes only
app/services/        vision call, cost calculation
app/repository/      all SQL and the migration runner
app/jobs/            the batch classification job
migrations/          numbered SQL schema files, applied automatically at startup
scripts/             seed script and small test scripts
BUILDLOG.md          how AI was used, and where it was wrong
EVIDENCE.md          proof for each requirement
```

## Limitations

- The free tier rate-limits requests, so tagging all images can take several runs.
- The model's confidence is self-reported.

More limitations are added as the project grows.

## License

MIT, see [LICENSE](LICENSE).