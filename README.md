# Image Relevance Engine

A backend that matches blog posts to the right image **by meaning**, not by filename or keyword, and **refuses to guess** when no image is a good enough match.

A red-fox post gets a red-fox photo. A similar-looking wolf is rejected with a readable reason. A post about something the library does not contain gets "no confident match" instead of the least-bad image.

A vision model tags every image with validated, structured metadata. Embeddings rank the images against a post. A **mismatch guard** then checks each candidate (right subject, similar enough, confident enough) before a human sees it, and a review API lets a human approve, reject or inspect each decision.

## How it works

```
Images --(classify job)--> Vision model --> validated tags --> image_metadata
                  |-- embed("title: subject | text: caption + attributes") --> image_vectors

Posts --(subjects job)--> text model --> expected_subject_key --> posts
Posts --(embed job)-----> embed("task: search result | query: title + body") --> post_vectors

GET /posts/{id}/images --> similarity ranking --> mismatch guard
                                                     |-- ranked suggestions + why
                                                     |-- "no confident match" + reasons
                                              --> review: approve / reject / why
```

The guard checks every ranked candidate in this order, and the first failure rejects it with a readable reason:

| Check | Rule | Example rejection |
|---|---|---|
| Subject | the image's species must equal the post's expected subject. A post that names no species skips this check. A post about something the library cannot identify rejects every candidate | `Subject mismatch: expected red fox, detected wolf` |
| Similarity | cosine similarity at least `SIM_THRESHOLD` (0.79) | `Similarity 0.77 is below the threshold 0.79` |
| Confidence | the image's tag confidence at least `CONF_THRESHOLD` (0.60) | `Image confidence 0.10 is below the threshold 0.60` |

Similarity alone cannot tell a fox from a wolf, because both are canines and their vectors sit close together. In this library a wolf scored 0.667 against a fox post, above the placeholder threshold, so only the subject check stops it.

Full design: [docs/design.md](docs/design.md). Proof for every requirement: [EVIDENCE.md](EVIDENCE.md). How AI was used while building, and where it was wrong: [BUILDLOG.md](BUILDLOG.md).

## Run it

**Requirements:** Docker Desktop, and a free Gemini API key from Google AI Studio (no credit card).

**1. Clone and configure**

```bash
git clone https://github.com/arslanxrz/flyrank-capstone-image-relevance.git
cd flyrank-capstone-image-relevance
cp .env.example .env        # Windows Command Prompt: copy .env.example .env
```

Open `.env` and set `GEMINI_API_KEY` to your own key and `POSTGRES_PASSWORD` to any password. Never commit `.env`. Every other value has a working default (see [Configuration](#configuration)).

**2. Run (one command)**

```bash
docker compose up --build -d
```

This builds the API and starts it with PostgreSQL. The database tables are created automatically at startup from the numbered files in `migrations/`. The API is at http://localhost:8000 and the interactive docs are at http://localhost:8000/docs.

**3. Seed (one command)**

```bash
docker compose run --rm api python -m scripts.prepare
```

This loads the 40 images and 14 posts, tags every image with the vision model, finds each post's expected subject, and embeds everything. It makes about 110 AI calls and takes **several minutes**, because the free tier is rate-limited.

If the free tier or the call budget (`MAX_CALLS`) stops it, it prints a message and exits with an error. **Run the same command again.** Finished work is never repeated, so it continues where it stopped.

**4. Check it works**

```bash
curl http://localhost:8000/health
docker compose exec api python -m scripts.smoke
```

The smoke check reads `capstone.yaml` and calls each listed endpoint. It should print `OK` on every line.

To stop: `docker compose down` (your data is kept). `docker compose down -v` also deletes the database.

On Windows PowerShell, type `curl.exe` instead of `curl`.

## Try the probes

| What | Command | Expect |
|---|---|---|
| Find a post | `curl http://localhost:8000/posts` | the posts with their expected subject |
| Fox post ranks a fox first | `curl http://localhost:8000/posts/8/images` | `fox_01.jpg` is the first suggestion. Wolves and the jackal are in `rejected` |
| Wolf forced onto the fox post | `curl "http://localhost:8000/posts/8/images?force_image=wolf_06.jpg"` | `no_confident_match`, `Subject mismatch: expected red fox, detected wolf` |
| No suitable image | `curl http://localhost:8000/posts/99/images` | `no_confident_match`, a reason per candidate |
| Why was it chosen or refused | `curl http://localhost:8000/suggestions/1/why` | each guard check as pass or fail |
| Evaluation | `docker compose run --rm api python -m scripts.eval` | the precision numbers below |
| Costs | `curl http://localhost:8000/costs` | one row per AI call |

The seed command already ran the tagging job, so `POST /jobs/classify` afterwards finds nothing to do. That is by design: every job is idempotent.

## Evaluation

The labeled set is `data/eval_set.json`: 14 posts, where 12 have one correct image and 2 have none. For each post, `scripts/eval.py` takes the first image that passes the guard and compares it with the label. It makes no AI calls and writes nothing.

```
docker compose run --rm api python -m scripts.eval
```

| Set | Top-1 precision | Correct refusals |
|---|---|---|
| Main set (14 posts), thresholds tuned on it | **12/12 = 100.0%** | 2/2 |
| Held-out set (5 posts), scored once after the threshold was frozen | HELD_OUT_PRECISION | HELD_OUT_REFUSALS |

To reproduce the held-out row (the seed command loads only the main set):

```bash
docker compose run --rm api python -m scripts.seed_posts --posts data/heldout_posts.json --eval data/heldout_eval_set.json
curl -X POST http://localhost:8000/jobs/subjects
curl -X POST http://localhost:8000/jobs/embed
docker compose run --rm api python -m scripts.eval --eval-file data/heldout_eval_set.json
```

Both numbers matter. Precision alone is blind to a wrong answer given for a post that has no correct image, which is the main failure this system exists to prevent.

**How the threshold was chosen.** `scripts/eval.py --sweep` showed that all 14 posts are right for a similarity threshold between 0.77 and 0.80. Below it, a fox-in-a-desert post (no such image exists) is accepted, because its best wrong match scores 0.769. Above it, the weakest correct match (0.808) is lost. I chose 0.79, about 0.02 from each edge, and committed it before looking at the held-out posts. The 100% on the main set is therefore optimistic. The held-out row is the honest number.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness check |
| GET | `/posts` | list posts with their expected subject |
| GET | `/posts/{id}/images` | ranked suggestions after the guard, or "no confident match" with reasons. `?limit=` sets how many, and `?force_image=<file name>` or `?force_image_id=<id>` judges one specific image (it still goes through the guard) |
| POST | `/suggestions/{id}/approve` | approve a suggestion (`409` if the guard rejected it) |
| POST | `/suggestions/{id}/reject` | reject a suggestion, with an optional note |
| GET | `/suggestions/{id}/why` | explain a decision: tags, similarity, each guard check, and the review history |
| POST | `/jobs/classify` | tag images that have no tags yet (idempotent) |
| POST | `/jobs/subjects` | find each post's expected subject |
| POST | `/jobs/embed` | embed images and posts that have no vector yet |
| GET | `/jobs/{id}` | job progress |
| GET | `/costs` | log of every AI call with tokens and cost |

Bad input always returns a clean `4xx` with `{"error": ...}`, and an unreachable database returns `503`. Nothing returns a traceback.

## Configuration

All settings are environment variables, listed in `.env.example`.

| Variable | Meaning | Default |
|---|---|---|
| `GEMINI_API_KEY` | your Gemini API key | required |
| `GEMINI_VISION_MODEL` | vision model that tags images | set in `.env.example` |
| `GEMINI_EMBEDDING_MODEL` | embedding model (`gemini-embedding-2`) | set in `.env.example` |
| `GEMINI_TEXT_MODEL` | text model that reads each post's subject | the vision model |
| `POSTGRES_PASSWORD` | password for the local database | required |
| `DATABASE_URL` | used by scripts run outside Docker. Compose sets it for the API | see `.env.example` |
| `MAX_CALLS` | budget guard: a job stops after this many AI calls | 150 |
| `CALL_DELAY_SECONDS` | pause between images, to stay under the rate limit | 4 |
| `EMBED_DELAY_SECONDS` | pause between embedding calls | 1 |
| `EMBED_BATCH_SIZE` | keep at 1: this embedding model returns one combined vector for several texts | 1 |
| `SIM_THRESHOLD` | minimum similarity for the guard | 0.79 |
| `CONF_THRESHOLD` | minimum tag confidence for the guard | 0.60 |
| `PRICE_PER_1M_INPUT`, `PRICE_PER_1M_OUTPUT` | prices used for the cost log (0 on the free tier) | 0 |

## Tests

```bash
docker compose run --rm api python -m pytest tests -q
```

The tests cover the guard rules, cosine ranking, schema validation of model output, retry behaviour, the review rules, the explanation endpoint's logic, the evaluation maths and the error responses. None of them call the AI or need a database.

## Project layout

```
app/api/            HTTP routes only, no SQL
app/services/       vision, embeddings, post subject, ranking, guard, review rules, evaluation, costs
app/repository/     all SQL, and the migration runner
app/jobs/           the three batch jobs: classify, subjects, embed
app/errors.py       one error format for the whole API
migrations/         numbered SQL files, applied automatically at startup
scripts/            prepare (seed), eval, smoke, and small test scripts
data/               images, posts, eval sets
tests/              unit tests
docs/design.md      design document
capstone.yaml       run, seed, test and the endpoints to probe
```

## Limitations

- **The threshold was tuned on a small set.** The window where every post is right is only about 0.03 wide (0.77 to 0.80). A new image or post could fall outside it, and the held-out set has only 5 posts.
- **Right species, wrong scene is handled only by the similarity threshold.** A fox-in-a-desert post passes the subject check, because foxes exist in the library, and is rejected only because its best match scores below 0.79.
- **A post that names no species** is protected only by the similarity and confidence checks, since there is no subject to compare.
- **The model's confidence is self-reported.** In this library only 1 of 40 images (the blurry street lights) scored low, so confidence is a weak quality signal.
- **The species list is closed.** An animal outside it (for example a coyote) is tagged `other`.
- **Free-tier limits.** Tagging all images takes several runs of the seed command on a busy day, and model names and limits can change.
- **Jobs run inside the API process.** A restart during a job stops it. On startup the job is marked failed and a rerun continues.
- **Embedding token counts are estimates**, because the embedding API does not report them. Costs are 0 on the free tier either way.
- **Similarity is computed in Python.** That is fine for 40 images and would not scale to a large library.
- **Changing the embedded text format** requires clearing the vector tables by hand.
- **No user interface and no accounts**, by design.
- Photographer credits were not recorded. Both image sources allow free use without credit.

## License

MIT, see [LICENSE](LICENSE).