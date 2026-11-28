# Design: AI Image Understanding & Content Matching Engine

## 1. Problem

Blog posts need the right image. Matching by filename or keyword fails: "red fox", "Vulpes vulpes" and "wild fox species" mean the same thing, while a wolf photo looks similar to a fox photo but is wrong for a fox article.

This system looks at an image library, tags every image with a vision model, and for each post suggests the best image by meaning. Before anything is shown, a **mismatch guard** checks the suggestion. If the best candidate is still wrong (for example, a wolf for a fox post), it is rejected with a readable reason. If no image is good enough, the system answers "no confident match" instead of guessing.

## 2. Non-goal

No frontend, no image generation, and no user accounts or multi-tenant logic. Review happens through API endpoints only. This is a small, trustworthy decision system, not an image search platform.

## 3. Corpus

- 40 images from Unsplash and Pexels only (free-license sites; license pages checked), resized to about 1024 px on the long side to keep the repo small. Originals are git-ignored.
- Mostly animals, with several images per species. Allowed `category` values: `animal`, `landscape`, `object`, `other`.
- Allowed `subject_key` values: `red fox`, `wolf`, `dog`, `bear`, `deer`, `jackal`, `other`.
- Wolf, jackal and dog are deliberate look-alikes for the fox, to test the guard.
- At least one deliberately hard image (`hard_01`, blurry with no clear subject) so low-confidence flagging can be demonstrated.
- 14 posts in `data/posts.json`. Twelve have one correct image in `data/eval_set.json`. Two have none (`null`): post 99 (penguins) and post 12 (a red fox in a desert, a scene no image shows).
- Source note: individual photographer credits were not recorded; both licenses allow free use without credit.

## 4. Data model

Tables are created by numbered SQL migrations in `migrations/`, applied automatically at startup and recorded in `schema_migrations`. Postgres runs in Docker.

| Table | Main columns | Notes |
|---|---|---|
| `images` | id, file_name (unique), created_at | one row per image |
| `image_metadata` | image_id (FK, unique), subject, subject_key, category, attributes, caption, confidence, status (`ok` / `low_confidence` / `failed`), error | unique `image_id` makes tagging idempotent |
| `image_vectors` | image_id (FK, primary key), model, vector `float8[]` | embedding model name stored |
| `posts` | id, title, body, expected_subject_key | ids come from `posts.json`. `expected_subject_key` is one of the `subject_key` values, `unspecified`, or `other` |
| `post_vectors` | post_id (FK, primary key), model, vector `float8[]` | |
| `suggestions` | id, post_id (FK), image_id (FK), similarity, verdict (`accepted` / `rejected`), reason, created_at | `UNIQUE (post_id, image_id)` |
| `reviews` | id, suggestion_id (FK), decision (`approved` / `rejected`), note, created_at | added in Phase 4 |
| `ai_calls` | id, kind (`vision` / `embedding` / `text`), model, image_id, post_id, input_tokens, output_tokens, cost_usd, ok, error, created_at | one row per AI call, including failed attempts |
| `jobs` | id, kind (`classify` / `embed` / `subjects`), status (`running` / `done` / `stopped` / `failed`), total, done, failed, note, started_at, finished_at | batch progress |

**Indexes:** every foreign key (`images.file_name` unique, `image_metadata.image_id` unique, `suggestions (post_id, image_id)` unique and `suggestions (image_id)`, `reviews (suggestion_id, id)`, `ai_calls (image_id)` and `(post_id)`), plus `image_metadata (status)`, `ai_calls (created_at)` and `jobs (kind, status)` for the "is a job already running" check.

**Vectors** are stored as `float8[]` columns (3072 numbers each, from `gemini-embedding-2`), together with the model name. Cosine similarity is computed in Python, since the corpus is about 40 images. No vector database or pgvector is needed.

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

- **Embedding model:** `gemini-embedding-2` for both posts and images, so the vectors are comparable. The model name is stored with every vector. This model embeds **one text per request**: sending several texts returns a single combined vector, so the service sends them one at a time and checks that one vector comes back.
- **Task format:** this model takes the task as a prefix inside the text, so the formats are fixed in one place in code and used for every text:
  - Post (the query): `task: search result | query: {title}. {body}`
  - Image (the document): `title: {subject} | text: {caption} Attributes: {attributes}`
- **Ranking:** cosine similarity between the post vector and every image vector, highest first.
- **Expected subject of a post:** found once with a structured-output text call that returns one value, validated against a fixed list, then stored in `posts.expected_subject_key`:
  - a `subject_key` from the species list when the post is mainly about that species
  - `unspecified` when the post names no specific species (for example "a wild canine")
  - `other` when the post is about a specific subject the library cannot identify (for example penguins)
  The post text is treated as data: the model is told to ignore any instructions inside it, and its answer must be one of the allowed values.
- **Idempotency:** a vector is only recreated if it is missing or was made by a different model. Editing a post clears its stored subject and vector, so they are rebuilt. Changing the text format requires clearing the vector tables by hand.

## 6. Mismatch guard

Each ranked candidate passes these checks, in order. The first failure rejects it, with a readable reason.

1. **Subject**, based on the post's expected subject:

   | Post subject | Meaning | Behaviour |
   |---|---|---|
   | a species key (`red fox`, ...) | specific and in the library | the image's `subject_key` must be equal |
   | `unspecified` | no specific species named | subject check is skipped |
   | `other` | specific, but not in the library | every candidate is rejected: "Subject not covered" |

   Example rejection: `Subject mismatch: expected red fox, detected gray wolf`.
2. **Similarity:** cosine similarity must be at least `SIM_THRESHOLD`.
3. **Confidence:** image confidence must be at least `CONF_THRESHOLD`.

If no candidate passes, the response is `no confident match`, listing why each top candidate failed (subject mismatch, similarity below threshold, low confidence).

`SIM_THRESHOLD` and `CONF_THRESHOLD` start as placeholders and are tuned in Phase 4 using the labeled eval set. In a first test, an unrelated dog image scored 0.657 against a fox post, and a matching fox image scored 0.861. Similarity alone separates species only a little, which is why the subject check comes first.

The guard lives in its own module (`app/services/guard.py`) with no database or HTTP code, so it can be tested alone.

## 7. Background processing and cost tracking

- Three batch jobs run in the background, never inside a request, each with its own `jobs` row: `classify` (vision tagging), `embed` (embeddings for images and posts) and `subjects` (expected subject per post). Only one job of each kind can run at a time (`409` otherwise).
- Each job is **idempotent**: items that already have a valid result are skipped, so a rerun makes no new AI calls. Failed items are retried on the next run.
- Retries: a schema failure is retried once. A `429` (rate limit) waits and retries once more, then the job stops with status `stopped`, so a closed quota does not burn calls. Server errors (`5xx`) are retried with growing waits. Other errors fail immediately.
- A **budget guard** stops a job when `MAX_CALLS` is reached.
- Every AI call, including failed attempts, is written to `ai_calls` with tokens and cost (cost may be 0 on the free tier). The calls are saved in their own transaction before the result, so a crash never loses the record of what was spent.
- Embedding token counts are an estimate (characters divided by 4), because the embedding API does not report them.
- A job still `running` when the server starts is marked `failed` ("interrupted by restart"), so it cannot block new jobs.

## 8. API surface

| Method | Path | Purpose | Phase |
|---|---|---|---|
| GET | `/health` | liveness check | 2 |
| POST | `/jobs/classify` | tag all untagged images | 2 |
| POST | `/jobs/embed` | embed all images and posts that have no vector yet | 3 |
| POST | `/jobs/subjects` | find the expected subject for each post | 3 |
| GET | `/jobs/{id}` | job progress | 2 |
| GET | `/costs` | per-call cost log | 2 |
| GET | `/posts/{id}/images` | ranked suggestions after the guard, or "no confident match" with reasons | 3 |
| POST | `/suggestions/{id}/approve` | human approves a suggestion | 4 |
| POST | `/suggestions/{id}/reject` | human rejects a suggestion | 4 |
| GET | `/suggestions/{id}/why` | why an image was chosen or refused | 4 |
| GET | `/suggestions/{id}/why` | explains a stored suggestion without any AI call: the post and its expected subject, the image's tags and confidence, the stored similarity, and each guard check as pass or fail. It shows the stored verdict next to a re-check with the current thresholds and tags, and warns when they disagree, or when an approved suggestion would now be rejected.

Bad input returns a clean 4xx (`400`, `404`, `422`), never a 500. Secrets (the Gemini API key) are read from the environment and never logged.

### Review rules

- A review is a human decision on one suggestion: `approved` or `rejected`, with an optional note of up to 500 characters.
- Reviews are a history. Each change of mind adds a row, and the latest one counts. Repeating the same decision adds nothing.
- A suggestion the guard rejected cannot be approved (`409`): a human cannot override the guard through this endpoint. Rejecting any suggestion is allowed.
- An unknown suggestion returns `404`.

## 9. Layers

```
HTTP    app/api          routes only, no SQL
Logic   app/services     vision, embeddings, post_subject, matching, guard, costs
Data    app/repository   all SQL and the migration runner
Jobs    app/jobs         batch jobs: classify, embed, subjects
```

```
Images --(classify job)--> Vision model --> validated tags --> image_metadata
                  |-- embed("title: subject | text: caption + attributes") --> image_vectors

Posts --(subjects job)--> text model --> expected_subject_key --> posts
Posts --(embed job)-----> embed("task: search result | query: title + body") --> post_vectors

GET /posts/{id}/images --> similarity ranking --> mismatch guard
                                                     |-- suggestion (ranked, explained)
                                                     |-- "no confident match" + reasons
                                              --> review: approve / reject
```

## 10. Evaluation plan

- 14 posts in `data/posts.json`. Twelve have one correct image in `data/eval_set.json`, and two have `null` (no suitable image). Posts are written with details that only one image has, because the library holds several images per species.
- **Metric:** top-1 precision, the share of the 12 labeled posts whose first accepted suggestion is the labeled image. The two `null` posts are checked separately: they must return "no confident match".
- The eval script (`scripts/eval.py`) prints the number, and the same number appears in the README.
- The eval set is used to tune `SIM_THRESHOLD` and `CONF_THRESHOLD`.
- **Known hard cases:**
  - Posts 4 and 11 share one image on purpose. Post 11 names no species, so it skips the subject check.
  - Posts 8 and 13 both involve a red fox in snow, and only the details separate them.
  - Post 12 (a fox in a desert) passes the subject check, because foxes exist in the library. Only the similarity threshold can reject it. If it cannot, that is recorded as a limitation.
- `scripts/eval.py` is read-only (no AI calls, no database writes). It takes the first image that passes the guard for each post and reports two numbers: **top-1 precision** over the labeled posts, and **correct refusals** over the posts with no correct image. Both must be reported, because precision alone ignores false accepts (an answer given for a post that has none). `--sweep` shows both numbers across a range of similarity thresholds, and `--sim` and `--conf` try single values.
- **Threshold tuning:** `SIM_THRESHOLD` is chosen with `scripts/eval.py --sweep` on the main eval set, then frozen and checked once on held-out posts (`data/heldout_posts.json`, `data/heldout_eval_set.json`). The held-out posts are new posts over the same image library, so they test new wording, not new images. The tuned value is reported with both numbers.


## 11. Stack and run

Python, FastAPI, Pydantic, Postgres in Docker, and Gemini on the free tier with no credit card. Three model roles, each configured in `.env`: a vision model (image tagging), `gemini-embedding-2` (embeddings), and a text model (post subjects, defaulting to the vision model). Each role sits behind one function (`describe_image`, `embed_text`, `extract_subject`), so a provider can be swapped by editing one file. Run with `docker compose up`, then the seed and job commands in the README.

## 12. Acceptance probes this design targets

1. The tagging job gives every image schema-valid output, and at least one low-confidence image (`hard_01`) is flagged.
2. A fox post (for example post 8) ranks a fox image first, with wolf and dog images lower.
3. Forcing a wolf image as a candidate for a fox post is rejected with a subject-mismatch reason.
4. A post with no suitable image (post 99, penguins) returns "no confident match" with reasons.
5. The eval script's precision matches the number in the README.
6. Every vision, embedding and text call has an `ai_calls` row.
