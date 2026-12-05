"""Create fixed contiguous record windows from normalized Currier files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create fixed contiguous windows from normalized Currier files."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path("transliteration"),
        help="Directory containing normalized Currier files.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("transliteration/windows"),
        help="Directory for window files and the manifest.",
    )
    parser.add_argument(
        "--window-records",
        type=int,
        default=100,
        help="Number of source records per window (default: 100).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow writing into a nonempty output directory.",
    )
    return parser.parse_args()


def word_count(lines: list[str]) -> int:
    return sum(len(line.split()) for line in lines)


def main() -> int:
    args = parse_args()
    if args.window_records < 1:
        raise SystemExit("--window-records must be positive")

    input_files = sorted(args.input_dir.glob("currier_normalized*.tra"))
    if not input_files:
        raise SystemExit(f"No normalized Currier files found in {args.input_dir}")

    if args.output_dir.exists() and any(args.output_dir.iterdir()) and not args.overwrite:
        raise SystemExit(
            f"Output directory is not empty: {args.output_dir}. "
            "Use --overwrite to write there."
        )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "input_directory": str(args.input_dir),
        "output_directory": str(args.output_dir),
        "window_records": args.window_records,
        "window_type": "fixed contiguous source-record windows",
        "variants": {},
    }

    for input_path in input_files:
        lines = input_path.read_text(encoding="utf-8").splitlines()
        variant = input_path.stem
        variant_dir = args.output_dir / variant
        variant_dir.mkdir(parents=True, exist_ok=True)

        windows = []
        for window_number, start in enumerate(range(0, len(lines), args.window_records)):
            end = min(start + args.window_records, len(lines))
            selected = lines[start:end]
            output_path = variant_dir / f"window_{window_number:04d}.tra"
            output_path.write_text("\n".join(selected) + "\n", encoding="utf-8")
            windows.append(
                {
                    "window": window_number,
                    "file": str(output_path),
                    "start_record": start,
                    "end_record_exclusive": end,
                    "record_count": len(selected),
                    "word_count": word_count(selected),
                    "character_count": sum(len(line) for line in selected),
                }
            )

        manifest["variants"][variant] = {
            "source_file": str(input_path),
            "record_count": len(lines),
            "windows": windows,
        }
        print(f"{input_path}: {len(lines)} records, {len(windows)} windows")

    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
