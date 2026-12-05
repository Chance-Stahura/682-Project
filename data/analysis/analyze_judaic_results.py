#!/usr/bin/env python3
"""Summarize Judaic classifier logs and bootstrap class-level accuracy.

The Perl classifier emits one RESULT line per aggregated class test file.  The
bootstrap therefore resamples the seven class-level outcomes, not individual
documents or tokens.  This is intentionally reported as a descriptive
uncertainty interval for this experiment, not as a document-level CI.
"""

from __future__ import annotations

import argparse
import random
import re
from pathlib import Path


RESULT = re.compile(
    r"^RESULT:\s+judaic_tests/(?P<actual>[^.]+)\.tes\s+"
    r"judaic_languages/(?P<predicted>[^.]+)\.tra\s+"
)


def read_predictions(path: Path) -> list[tuple[str, str]]:
    predictions = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = RESULT.match(line)
        if match:
            predictions.append((match.group("actual"), match.group("predicted")))
    if len(predictions) != 7:
        raise ValueError(f"{path}: expected 7 RESULT lines, found {len(predictions)}")
    return predictions


def percentile(values: list[float], q: float) -> float:
    values = sorted(values)
    position = (len(values) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(values) - 1)
    fraction = position - lower
    return values[lower] + fraction * (values[upper] - values[lower])


def bootstrap(predictions: list[tuple[str, str]], iterations: int, seed: int) -> tuple[float, float]:
    rng = random.Random(seed)
    outcomes = [actual == predicted for actual, predicted in predictions]
    samples = []
    for _ in range(iterations):
        draw = [rng.choice(outcomes) for _ in outcomes]
        samples.append(sum(draw) / len(draw))
    return percentile(samples, 0.025), percentile(samples, 0.975)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--unigram", type=Path, required=True)
    parser.add_argument("--pattern", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    rows = []
    summaries = []
    for method, path in (("unigram", args.unigram), ("pattern", args.pattern)):
        predictions = read_predictions(path)
        correct = sum(actual == predicted for actual, predicted in predictions)
        low, high = bootstrap(predictions, args.iterations, args.seed)
        summaries.append((method, correct, len(predictions), correct / len(predictions), low, high))
        rows.extend((method, actual, predicted, actual == predicted)
                     for actual, predicted in predictions)

    lines = [
        "# Judaic validation rerun",
        "",
        "The original Perl classifier was rerun on the pinned document-level split.",
        "Bootstrap resampling is over seven aggregated class outcomes per method.",
        "It is not a document-level confidence interval.",
        "",
        "| Method | Correct | Accuracy | 95% bootstrap percentile interval |",
        "|---|---:|---:|---:|",
    ]
    for method, correct, total, accuracy, low, high in summaries:
        lines.append(f"| {method} | {correct}/{total} | {accuracy:.1%} | {low:.1%}–{high:.1%} |")
    lines += ["", "## Predictions", "", "| Method | Actual | Predicted | Correct |", "|---|---|---|---|"]
    lines.extend(f"| {method} | {actual} | {predicted} | {'yes' if correct else 'no'} |"
                 for method, actual, predicted, correct in rows)
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
