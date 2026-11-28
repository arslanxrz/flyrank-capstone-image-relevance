   # Build Log

   How an AI assistant (Claude) was used on this project: where it helped, where it was wrong, and what I changed.

   ## Phase 1: Design

   **Where AI helped**
   - Proposed the repo layout, the four phases and the design document outline.
   - Suggested a `subject_key` field with a fixed species list, so the mismatch guard can compare subjects exactly instead of comparing free text or embeddings.
   - Reviewed my schema: it added bounds on `confidence`, fixed lists for category and subject, and text cleaning.
   - Checked my posts against the images.

   **What I caught or changed**
   - The eval set had filename typos (`beer`, `wold`) and missing `.jpg` extensions.
   - One image named `wolf_06.jpg` was really a golden jackal. I renamed it `jackal_01.jpg` and added a jackal value to the species list.
   - I found duplicate image files and removed them.
   - One fox post mentioned snow and pouncing, but the matching image showed two foxes at a pond in autumn. I rewrote the post to match the image.

   ## Phase 2: Image understanding

   **Where AI helped**
   - Wrote the first versions of the migration runner, the vision call with schema validation, cost logging, the seed script and the batch job.

   **Where it was wrong**
   1. **Field name mismatch.** The saving code read `analysis.attributes`, but my schema class had a field called `attribute`. The model copied that name into its JSON, validation passed, and every job crashed with `AttributeError` when saving. I found it by running one image through a small `try_call` script and reading the raw output.
      - Fix: renamed the field to `attributes`.
   2. **Retry design.** Each image was retried five times with growing waits. When the API kept answering `429`, this wasted many calls without tagging anything.
      - Fix: I ran the job in small batches (`MAX_CALLS` and a longer `CALL_DELAY_SECONDS`) until all images were tagged.
   3. **Hidden error.** The job stored only the exception class name, so `AttributeError` told me nothing, and the traceback was not logged.
      - Fix: debugged with a single-image script and the server log.
   4. **Model names.** The documentation showed different model names on different pages, so I took the model name from Google's models page and put it in `.env`.

   **What I observed about the model**
   - All 40 images were tagged, none failed, and the batch is idempotent: a rerun makes no new calls.
   - Only one image, the blurry street lights (`hard_01`), was marked `low_confidence` (confidence 0.1). Every other image got 0.88 to 0.99, so the model's self-reported confidence barely separates good images from questionable ones.
   - The golden jackal was tagged `jackal`, not `red fox`.
   - Many logged calls were failed `429` attempts, which are recorded in `ai_calls`.

   ## Phase 3: Matching engine

   **Where AI helped**
   - Proposed the guard design: three ordered checks (subject, similarity, image confidence), kept in a module with no database or HTTP code so it can be tested directly.


   **Where it was wrong**
   - **Batching.** The first embedding service sent several texts in one request and expected one vector per text. With `gemini-embedding-2`, three texts came back as a single vector, apparently combined into one. The service had a check that the number of vectors matches the number of texts, so it failed immediately with a clear message instead of storing identical vectors for different texts.
   - Fix: one text per request. This costs more calls (about 54 for 14 posts and 40 images), which is acceptable.
   - I kept `gemini-embedding-2` and did not switch to `gemini-embedding-001`, because the test showed the model itself works well with one text per request.
   - **One value for two situations.** The first guard design used `other` both for a post that names no species and for a post about something the library lacks. A penguin post would then have skipped the subject check and relied on similarity alone. Unrelated images score around 0.6 against a post, so one could have passed. I split it into `unspecified` (skip the subject check) and `other` (reject everything) and added a test.


   **What I observed**
   - First test, using a post-style query and two image-style descriptions: the fox image scored 0.861 and the dog image scored 0.657. Vector size is 3072.
   - The dog score is above the placeholder similarity threshold of 0.60, so similarity alone would not reject a dog for a fox post. This is why the subject check comes first. The real threshold is tuned in Phase 4 with the eval set.
   - Ranking put the correct image first for all 12 labeled posts, with scores from 0.808 to 0.895.
  - Look-alikes rank high. A wolf appeared at rank 4 for a dog post, and four foxes ranked 2nd to 5th for the jackal post. Only the subject check removes wrong species, because a wolf's similarity to a fox post (0.667) was above the placeholder threshold.
   - The best wrong score for post 12 (0.769) is below the lowest correct score (0.808), so the threshold has room to separate them, but the gap is only about 0.04 on a small sample.
   - A post that names no species (`unspecified`) is only protected by the similarity and confidence checks. A bear scored 0.704 against the wolf post, so it would pass if more results were requested.

   **Limitation**
   - The embedding API response does not report token usage, so `input_tokens` in `ai_calls` for embeddings is an estimate (characters divided by 4). Cost is 0 on the free tier either way.

   ## Phase 4: Production layer

   **Where AI helped**
   - Wrote the review endpoints and their rules, the explanation endpoint, the read-only evaluation script with a threshold sweep, the error handlers, and the one-command seed script.
   - Suggested keeping 5 held-out posts out of the threshold tuning, and reporting both precision and correct refusals.

   **Where it was wrong, caught by the final review**
   1. **The design said every foreign key was indexed, and three were not** (`suggestions.image_id`, `ai_calls.image_id`, `ai_calls.post_id`). I found it by comparing the design with the real index list. Fix: migration `006_indexes.sql`.
   2. **A fresh seed left the system unusable.** Tagging, subject extraction and embedding were three separate calls, so after the seed a request for suggestions returned `409 not ready`. Fix: one `scripts.prepare` command that runs all three jobs, safe to rerun.
   3. **Forcing a wolf by database id does not work on another machine**, because ids depend on seeding order. Fix: `?force_image=<file name>`.
   4. **Background jobs had retries but no failure alert**, which the brief requires. Fix: a `JOB ALERT` error log whenever a job ends stopped, failed, or with failed items.
   5. **Several documents were out of date after the code changed** (the guard section of the design doc, the endpoint tables, a test count in the evidence file). I re-read each one against the real code before submitting.

   **What I decided myself**
   - Chose the similarity threshold (0.79) from the sweep and committed it before scoring the held-out posts, so the held-out number is not tuned.
   - Reported precision and correct refusals together, because 100% precision hid the failure on the fox-in-a-desert post until the refusal line was added.
   - Left the guard's rejection text as "Subject mismatch" instead of the brief's "category mismatch", because my schema already uses "category" for a different field (animal, landscape, ...). The wording still names the expected and detected subject.

   **What I observed**
   - The held-out result is in EVIDENCE.md. - On the 5 held-out posts the tuned threshold gave 4/4 correct and 1/1 correct refusal, the same as on the main set. Five posts is too few to call that general, and the held-out posts reuse the same image library, so they test new wording but not new images.
   - The window where every post is right is narrow (0.77 to 0.80), which is why the Limitations section says the threshold may not generalize.