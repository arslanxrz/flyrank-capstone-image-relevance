import argparse
import json
import sys
from pathlib import Path

from app.config import CONF_THRESHOLD, GEMINI_EMBEDDING_MODEL, IMAGES_DIR, SIM_THRESHOLD
from app.repository import posts as posts_repo
from app.repository import vectors as vectors_repo
from app.repository.db import connect
from app.services.evaluation import PostCase, best_run, evaluate_post, summarize, sweep
from app.services.matching import rank_images

DATA_DIR = IMAGES_DIR.parent


def load_cases(eval_path: Path) -> tuple[list[PostCase], list[str]]:
    eval_set = json.loads(eval_path.read_text(encoding="utf-8"))
    cases, problems = [], []
    with connect() as conn:
        images = vectors_repo.images_with_vectors(conn, GEMINI_EMBEDDING_MODEL)
        names = {img["file_name"] for img in images}
        for key in sorted(eval_set, key=int):
            post_id, correct = int(key), eval_set[key]
            if correct is not None and correct not in names:
                problems.append(f"post {post_id}: image {correct} has no vector (typo in eval_set, or image not tagged and embedded)")
            post = posts_repo.get_post(conn, post_id)
            stored = vectors_repo.get_post_vector(conn, post_id) if post else None
            if post is None:
                problems.append(f"post {post_id}: not in the database (run seed_posts)")
            elif not post["expected_subject_key"]:
                problems.append(f"post {post_id}: no expected subject (run /jobs/subjects)")
            elif stored is None or stored["model"] != GEMINI_EMBEDDING_MODEL:
                problems.append(f"post {post_id}: no vector (run /jobs/embed)")
            else:
                cases.append(PostCase(post_id, post["expected_subject_key"], correct,
                                      rank_images(stored["vector"], images)))
    return cases, problems


def print_report(cases: list[PostCase], sim: float, conf: float) -> None:
    print(f"similarity threshold {sim:.2f}, confidence threshold {conf:.2f}\n")
    print(f"{'post':<5} {'expected':<12} {'correct':<14} {'answer':<14} {'sim':<6} result")
    outcomes = []
    for case in cases:
        o = evaluate_post(case, sim, conf)
        outcomes.append(o)
        sim_text = f"{o.answer_similarity:.3f}" if o.answer_similarity is not None else "-"
        print(f"{o.post_id:<5} {case.expected_subject:<12} {str(o.correct):<14} {str(o.answer):<14} {sim_text:<6} {o.kind}")
    s = summarize(outcomes)
    print()
    print(f"top-1 precision:  {s.correct}/{s.labeled} = {s.precision:.1%}   "
          f"(wrong image: {s.wrong_image}, no match: {s.missed})")
    print(f"correct refusals: {s.correct_refusals}/{s.unlabeled}   (false accepts: {s.false_accepts})")


def print_sweep(cases: list[PostCase], conf: float, start: float, stop: float, step: float) -> None:
    count = int(round((stop - start) / step)) + 1
    sims = [round(start + i * step, 4) for i in range(count)]
    results = sweep(cases, sims, conf)
    first = results[0][1]
    print(f"confidence threshold fixed at {conf:.2f}\n")
    print(f"{'sim':<6} {'correct':<9} {'wrong':<6} {'missed':<7} {'refused':<8} {'false_acc':<10} total")
    for sim, s in results:
        print(f"{sim:<6.2f} {s.correct:<9} {s.wrong_image:<6} {s.missed:<7} "
              f"{s.correct_refusals:<8} {s.false_accepts:<10} {s.total_correct}")
    best, low, high = best_run(results)
    print(f"\nmost posts correct: {best} of {first.labeled + first.unlabeled}, "
          f"at similarity {low:.2f} to {high:.2f}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the matching against the eval set. Read-only: no AI calls.")
    parser.add_argument("--sim", type=float, default=SIM_THRESHOLD)
    parser.add_argument("--conf", type=float, default=CONF_THRESHOLD)
    parser.add_argument("--eval-file", default=str(DATA_DIR / "eval_set.json"))
    parser.add_argument("--sweep", action="store_true", help="try a range of similarity thresholds")
    parser.add_argument("--from", dest="start", type=float, default=0.60)
    parser.add_argument("--to", dest="stop", type=float, default=0.95)
    parser.add_argument("--step", type=float, default=0.01)
    args = parser.parse_args()

    cases, problems = load_cases(Path(args.eval_file))
    if problems:
        print("Cannot evaluate yet:")
        for problem in problems:
            print("  -", problem)
        sys.exit(1)

    if args.sweep:
        print_sweep(cases, args.conf, args.start, args.stop, args.step)
    else:
        print_report(cases, args.sim, args.conf)


if __name__ == "__main__":
    main()