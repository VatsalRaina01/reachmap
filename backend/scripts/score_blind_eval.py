"""Compute Cohen's kappa and held-out Precision@5 / NDCG@5 from independent blind rater labels.

This script intentionally ships without synthetic "human" ratings: run it only after
independent human reviewers label held-out CVs vs. candidate startups (`relevant` 0/1/2).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def compute_cohens_kappa(labels_a: list[int], labels_b: list[int]) -> float:
    if len(labels_a) != len(labels_b) or not labels_a:
        raise ValueError("labels_a and labels_b must be non-empty and equal length")
    n = len(labels_a)
    cats = sorted(set(labels_a) | set(labels_b))
    observed = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
    expected = sum(
        (labels_a.count(c) / n) * (labels_b.count(c) / n)
        for c in cats
    )
    if expected >= 1.0:
        return 1.0 if observed >= 1.0 else 0.0
    return round((observed - expected) / (1.0 - expected), 4)


def evaluate_blind_annotations(payload: dict) -> dict:
    ratings = payload.get("ratings") or []
    if not ratings:
        raise ValueError("No blind human annotations provided in payload['ratings']")

    for row in ratings:
        if row.get("rater_a") is None or row.get("rater_b") is None:
            raise ValueError(
                f"Unfilled human annotation for cv_id={row.get('cv_id')} item={row.get('startup_id')}; "
                "independent reviewers must populate integer ratings (0, 1, or 2) before scoring."
            )

    labels_a = [1 if int(r["rater_a"]) >= 1 else 0 for r in ratings]
    labels_b = [1 if int(r["rater_b"]) >= 1 else 0 for r in ratings]
    kappa = compute_cohens_kappa(labels_a, labels_b)

    by_cv: dict[str, list[dict]] = {}
    for row in ratings:
        by_cv.setdefault(str(row["cv_id"]), []).append(row)

    p5_scores: list[float] = []
    ndcg5_scores: list[float] = []
    for _cv_id, rows in by_cv.items():
        ranked = sorted(rows, key=lambda r: int(r["model_rank"]))[:5]
        # Binary consensus relevance requires both independent raters >= 1
        gains = [1 if (int(r["rater_a"]) >= 1 and int(r["rater_b"]) >= 1) else 0 for r in ranked]
        p5_scores.append(sum(gains) / 5.0)
        dcg = sum(g / math.log2(i + 2) for i, g in enumerate(gains))
        ideal_gains = sorted(gains, reverse=True)
        idcg = sum(g / math.log2(i + 2) for i, g in enumerate(ideal_gains))
        ndcg5_scores.append(dcg / idcg if idcg > 0 else 0.0)

    return {
        "cv_count": len(by_cv),
        "pair_count": len(ratings),
        "cohens_kappa_binary": kappa,
        "mean_precision_at_5": round(sum(p5_scores) / len(p5_scores), 4),
        "mean_ndcg_at_5": round(sum(ndcg5_scores) / len(ndcg5_scores), 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score held-out independent human blind evaluations")
    parser.add_argument("annotations_json", type=Path, help="Path to human annotation JSON file")
    args = parser.parse_args()
    data = json.loads(args.annotations_json.read_text(encoding="utf-8"))
    print(json.dumps(evaluate_blind_annotations(data), indent=2))


if __name__ == "__main__":
    main()
