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