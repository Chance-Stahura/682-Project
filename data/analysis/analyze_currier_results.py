"""Summarize Currier language-identification result logs.

The script reads the unchanged Perl result logs and reports full-corpus
distances, Hebrew rank/margins, and variation across fixed resampled windows.
"""

from __future__ import annotations

import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path


RESULT_RE = re.compile(
    r"^RESULT:\t(?P<input>[^\t]+)\t(?P<winner>[^\t]+)\t"
    r"(?P<best_distance>[^\t]+)\t",
    re.MULTILINE,
)
RANK_RE = re.compile(
    r"^\s*RANK (?P<rank>\d+):\t"
    r"candidate_languages/train/(?P<language>[^.]+)\.tra\s+"
    r"(?P<distance>\S+)",
    re.MULTILINE,
)


def parse_result(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    result = RESULT_RE.search(text)
    if result is None:
        raise ValueError(f"No RESULT line found in {path}")

    rankings = []
    for match in RANK_RE.finditer(text):
        rankings.append(
            {
                "rank": int(match.group("rank")),
                "language": match.group("language"),
                "distance": float(match.group("distance")),
            }
        )
    rankings.sort(key=lambda item: item["rank"])
    hebrew = next(item for item in rankings if item["language"] == "hebrew")
    winner = rankings[0]
    competitor = rankings[1] if hebrew["rank"] == 1 else winner

    input_path = Path(result.group("input"))
    variant = (
        input_path.parent.name
        if input_path.parent.parent.name == "resampled"
        else input_path.stem
    )

    return {
        "file": str(path),
        "input": result.group("input"),
        "variant": variant,
        "winner": winner["language"],
        "best_distance": winner["distance"],
        "hebrew_rank": hebrew["rank"],
        "hebrew_distance": hebrew["distance"],
        "hebrew_vs_best_difference": hebrew["distance"] - winner["distance"],
        "hebrew_vs_nearest_competitor": competitor["language"],
        "hebrew_margin_to_nearest_competitor": abs(
            hebrew["distance"] - competitor["distance"]
        ),
        "rankings": rankings,
    }


def full_corpus_files(results_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in results_dir.glob("currier_normalized_*.txt")
        if "resampled" not in path.name
    )


def resampled_files(results_dir: Path) -> list[Path]:
    return sorted((results_dir / "resampled").glob("*.txt"))


def write_report(output: Path, full: list[dict], resampled: list[dict]) -> None:
    lines = [
        "# Currier Language-Identification Analysis",
        "",
        "Distances are the values reported by the original Perl pipeline.",
        "Hebrew rank is one-based. Hebrew's difference from the best candidate",
        "is `Hebrew distance - best distance`; zero means Hebrew was ranked first.",
        "",
        "## Full-corpus results",
        "",
        "| Result file | Method | Hebrew rank | Hebrew distance | Winner | Best distance | Hebrew − best | Nearest competitor | Difference |",
        "|---|---:|---:|---:|---|---:|---:|---|---:|",
    ]
    for row in full:
        method = "pattern" if row["file"].endswith("_pattern.txt") else "unigram"
        lines.append(
            f"| `{Path(row['file']).name}` | {method} | {row['hebrew_rank']} | "
            f"{row['hebrew_distance']:.10f} | {row['winner']} | "
            f"{row['best_distance']:.10f} | {row['hebrew_vs_best_difference']:.10f} | "
            f"{row['hebrew_vs_nearest_competitor']} | "
            f"{row['hebrew_margin_to_nearest_competitor']:.10f} |"
        )
        lines.append("")
        lines.append(f"### {Path(row['file']).name}: all candidate distances")
        lines.append("")
        lines.append("| Rank | Candidate | Distance |")
        lines.append("|---:|---|---:|")
        for item in row["rankings"]:
            lines.append(
                f"| {item['rank']} | {item['language']} | {item['distance']:.10f} |"
            )
        lines.append("")

    grouped = defaultdict(lambda: defaultdict(list))
    for row in resampled:
        method = "pattern" if row["file"].endswith("_pattern.txt") else "unigram"
        grouped[row["variant"]][method].append(row)

    lines.extend(
        [
            "## Resampled-window variation",
            "",
            "These are fixed contiguous record windows, not independent bootstrap samples.",
            "",
            "| Variant | Method | Windows | Winner counts | Hebrew rank counts | Mean Hebrew rank | Hebrew top-two |",
            "|---|---|---:|---|---|---:|---:|",
        ]
    )
    for variant in sorted(grouped):
        for method in ("unigram", "pattern"):
            rows = grouped[variant].get(method, [])
            if not rows:
                continue
            winner_counts = Counter(row["winner"] for row in rows)
            rank_counts = Counter(row["hebrew_rank"] for row in rows)
            lines.append(
                f"| {variant} | {method} | {len(rows)} | "
                f"{dict(sorted(winner_counts.items()))} | "
                f"{dict(sorted(rank_counts.items()))} | "
                f"{sum(row['hebrew_rank'] for row in rows) / len(rows):.3f} | "
                f"{sum(row['hebrew_rank'] <= 2 for row in rows)}/{len(rows)} |"
            )

    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_resampled_distances(output: Path, rows: list[dict]) -> None:
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["variant", "window", "method", "candidate", "rank", "distance"]
        )
        for row in rows:
            method = "pattern" if row["file"].endswith("_pattern.txt") else "unigram"
            window = Path(row["input"]).stem
            for item in row["rankings"]:
                writer.writerow(
                    [
                        row["variant"],
                        window,
                        method,
                        item["language"],
                        item["rank"],
                        f"{item['distance']:.12g}",
                    ]
                )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/currier_analysis_summary.md"),
    )
    parser.add_argument(
        "--resampled-distances-output",
        type=Path,
        default=Path("results/currier_resampled_distances.csv"),
    )
    args = parser.parse_args()

    full_paths = full_corpus_files(args.results_dir)
    resampled_paths = resampled_files(args.results_dir)
    full = [parse_result(path) for path in full_paths]
    resampled = [parse_result(path) for path in resampled_paths]
    if not full:
        raise SystemExit("No full-corpus Currier result files found")
    if not resampled:
        raise SystemExit("No resampled Currier result files found")

    write_report(args.output, full, resampled)
    write_resampled_distances(args.resampled_distances_output, resampled)
    print(f"Read {len(full)} full-corpus logs and {len(resampled)} resampled logs")
    print(f"Wrote {args.output}")
    print(f"Wrote {args.resampled_distances_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
