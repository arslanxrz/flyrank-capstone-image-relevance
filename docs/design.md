# Design: AI Image Understanding & Content Matching Engine

## 1. Problem

Blog posts need the right image. Matching by filename or keyword fails: "red fox", "Vulpes vulpes" and "wild fox species" mean the same thing, while a wolf photo looks similar to a fox photo but is wrong for a fox article.

This system looks at an image library, tags every image with a vision model, and for each post suggests the best image by meaning. Before anything is shown, a **mismatch guard** checks the suggestion. If the best candidate is still wrong (for example, a wolf for a fox post), it is rejected with a readable reason. If no image is good enough, the system answers "no confident match" instead of guessing.

## 2. Non-goal

No frontend, no image generation, and no user accounts or multi-tenant logic. Review happens through API endpoints only. This is a small, trustworthy decision system, not an image search platform.

## 3. Corpus

- images across categories, from Unsplash and Pexels only (free-license sites; license pages checked).
- Categories: ["animal", "landscape", "object", "food", "other"].
- Animal subjects: [red fox, gray wolf, dog, bear, deer]. Wolf and dog are deliberate confusers for the fox.
- 2 to 3 deliberately hard images (blurry, two subjects, unclear subject) so low-confidence flagging can be demonstrated.
- Images are resized to about 1024 px on the long side (JPEG) before committing, to keep the repo small. Originals are git-ignored.
- Source note: individual photographer credits were not recorded; both licenses allow free use without credit.

## 4. Data model

Tables are created by numbered SQL migrations in `migrations/`, each when first needed (Phase 2 to 4). Postgres runs in Docker.

| Table | Main columns | Notes |
|---|---|---|
| `images` | id, file_name (unique), created_at | one row per image |
| `image_metadata` | image_id (FK, unique), subject, subject_key, category, attributes, caption, confidence, status (`ok` / `low_confidence` / `failed`) | unique `image_id` makes the batch job idempotent |
| `image_vectors` | image_id (FK, unique), model, vector `float8[]` | embedding model name stored |
| `posts` | id, title, body, expected_subject_key | |
| `post_vectors` | post_id (FK, unique), model, vector `float8[]` | |
| `suggestions` | id, post_id (FK), image_id (FK), similarity, verdict (`accepted` / `rejected`), reason, created_at | |
| `reviews` | id, suggestion_id (FK), decision (`approved` / `rejected`), note, created_at | |
| `ai_calls` | id, kind (`vision` / `embedding`), model, image_id or post_id, input_tokens, output_tokens, cost_usd, ok, created_at | one row per AI call |
| `jobs` | id, kind, status, total, done, failed, started_at, finished_at | batch progress |

**Indexes:** all foreign keys, `suggestions(post_id)`, `reviews(suggestion_id)`, `image_metadata(status)`, `ai_calls(created_at)`.

**Vectors** are stored as `float8[]` columns. At about 40 images, cosine similarity is computed in Python; no vector database or pgvector is needed.

### Image metadata schema (validated with Pydantic)

| Field | Type | Rules |
|---|---|---|
| `subject` | string | non-empty, lowercased, free text for display |
| `subject_key` | fixed list | closed list of species/subjects, plus `other` |
| `category` | fixed list | closed list of categories, plus `other` |
| `attributes` | list of strings | at least one non-blank item, lowercased |
| `caption` | string | non-empty, one sentence |
| `confidence` | float | between 0.0 and 1.0 |

Every vision response is validated against this model, even when the model is asked for structured output. An invalid response is retried; if it still fails, the image is marked `failed` and never accepted.

A **low-confidence** image is one whose `confidence` is below `CONF_THRESHOLD`. It is stored with status `low_confidence`, flagged for review, and not used as a confident match. The threshold is tuned in Phase 4.

**Why `subject_key` exists:** `subject` is free text ("red fox", "fox", "orange fox"), which cannot be compared reliably. Embedding similarity is also risky for this check, because fox and wolf vectors sit close together, which is exactly the confusion the guard must catch. A closed `subject_key` list gives an exact, explainable comparison.

## 5. Matching strategy

- **Image text embedded:** caption + subject + attributes, joined into one string.
- **Post text embedded:** title + body.
- **One embedding model for both**, so vectors are comparable. The model name is stored with each vector.
- **Ranking:** cosine similarity between the post vector and every image vector, highest first.
- **Expected subject of a post:** found once, when the post is ingested, with one structured-output call that returns a `subject_key` from the same closed list. The result is validated and stored in `posts.expected_subject_key`. A post that names no specific subject (for example "wild canines") gets `other`.

## 6. Mismatch guard

Each ranked candidate passes these checks, in order. The first failure rejects it, with a readable reason.

1. **Subject:** if the post's `expected_subject_key` is not `other`, the image's `subject_key` must be equal. Otherwise: `REJECTED: subject mismatch, expected fox, detected wolf`.
2. **Similarity:** cosine similarity must be at least `SIM_THRESHOLD`.
3. **Confidence:** image confidence must be at least `CONF_THRESHOLD`.

If the post's expected subject is `other`, check 1 is skipped and the decision rests on checks 2 and 3.

If no candidate passes, the response is `no confident match`, listing why each top candidate failed (subject mismatch, similarity below threshold, low confidence).

`SIM_THRESHOLD` and `CONF_THRESHOLD` are not guessed. They are tuned in Phase 4 using the labeled eval set.

The guard lives in its own module (`app/services/guard.py`) with no database or HTTP code, so it can be tested alone.

## 7. Background processing and cost tracking

- Image classification runs as a **batch job**, never inside a request. Progress is tracked in `jobs`.
- Each image has a retry limit with a short wait between attempts, and rate-limit errors are retried with backoff.
- The job is **idempotent**: images that already have valid metadata are skipped, so a rerun does not repeat calls.
- Every vision and embedding call writes a row to `ai_calls` with tokens and cost, even on the free tier (cost may be 0).
- A **budget guard** stops the job when a configured call or cost limit is reached.

## 8. API surface

| Method | Path | Purpose |
|---|---|---|
| POST | `/jobs/classify` | start the batch classification job |
| GET | `/jobs/{id}` | job progress |
| GET | `/posts/{id}/images` | ranked suggestions after the guard, or "no confident match" with reasons |
| POST | `/suggestions/{id}/approve` | human approves a suggestion |
| POST | `/suggestions/{id}/reject` | human rejects a suggestion |
| GET | `/suggestions/{id}/why` | why an image was chosen or refused |
| GET | `/costs` | per-call cost log |

Bad input returns a clean 4xx (`400`, `404`, `422`), never a 500. Secrets (the Gemini API key) are read from the environment and never logged.

## 9. Layers

```
HTTP    app/api          routes only, no SQL
Logic   app/services     vision, embeddings, matching, guard, costs
Data    app/repository   all SQL
Jobs    app/jobs         batch classification
```

```
Images --(batch job)--> Vision model --> validated tags --> image_metadata
                                          |-- embed(caption + subject + attributes) --> image_vectors
Posts  ----------------> embed(title + body) ----------------------------------------> post_vectors

GET /posts/{id}/images --> similarity ranking --> mismatch guard
                                                     |-- suggestion (ranked, explained)
                                                     |-- "no confident match" + reasons
                                              --> review: approve / reject
```

## 10. Evaluation plan

- At least 10 posts in `data/posts.json`, each with one correct image in `data/eval_set.json`. Posts are written specifically enough that exactly one image fits.
- At least one post has no suitable image (`null`) to test "no confident match".
- **Metric:** top-1 precision, the share of posts with a labeled image whose first accepted suggestion is the labeled one. Null posts are checked separately: they must return "no confident match".
- The eval script (`scripts/eval.py`) prints the number, and the same number appears in the README.
- The eval set is used to tune `SIM_THRESHOLD` and `CONF_THRESHOLD`.

## 11. Stack and run

Python, FastAPI, Pydantic, Postgres in Docker, Gemini Flash for vision, and a Gemini embedding model, all on free tiers with no credit card. The model call sits behind one function per task (`describe_image`, `embed_text`) so a provider can be swapped by editing one file. Run with `docker compose up`, then a seed step for the corpus and posts.
