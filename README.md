# Image Relevance Engine

A backend that matches blog posts to the right image **by meaning**, not by filename or keyword, and **refuses to guess** when no image is a good enough match.

A vision model tags each image, embeddings rank images against a post, and a mismatch guard rejects wrong-but-similar results (for example, a wolf photo for a fox article) with a readable reason.

> **Status:** Phase 1 (design) complete. Implementation starts in Phase 2.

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

## Planned stack

Python, FastAPI, Pydantic, PostgreSQL in Docker, Gemini (vision and embeddings, free tier).

## Data

- About 40 images from Unsplash and Pexels (free-license sites), resized to about 1024 px.
- Several animal species, including deliberate look-alikes (fox, wolf, jackal, dog) to test the guard, plus a few hard images (blurry, unclear subject).
- `data/posts.json`: posts written for the corpus.
- `data/eval_set.json`: the one correct image for each post, or `null` when none exists.

## Project layout

```
docs/design.md      design document
data/               images, posts, eval set
app/                API, services, repository (added in Phase 2 and later)
migrations/         SQL schema files (added as needed)
scripts/            seed and eval scripts (added later)
```

## Run it

Not available yet. Setup, seed and run commands are added once the pipeline works (Phase 2 onward).

## Limitations

To be written at the end of the project, from real observations.

## License

MIT, see [LICENSE](LICENSE).