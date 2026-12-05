"""Download and preprocess the Currier transliteration.

This combines the previous ``load_currier.py`` and ``process_currier.py``
steps.  It downloads the ``cd`` configuration from the Ched-ai Voynich
transliterations dataset, removes IVTFF annotations, preserves digits and
unknown-character markers, converts word boundaries to whitespace, and writes
one processed line per source record.

The output uses the requested ``.tra`` filename, but it is still ciphertext
for the purposes of ``langid_probdist.pl`` and should be supplied with ``-c``.

Install the dependency with::

    pip install datasets
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path


DATASET_ID = "Ched-ai/voynich-transliterations"
DATASET_CONFIG = "cd"
DATASET_SPLIT = "train"

# These are IVTFF annotations or boundary markers, not Currier symbols.
ANNOTATION_RE = re.compile(r"^<%>|<\$>$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download and preprocess Currier transliteration."
    )
    
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("transliteration"),
        help="Directory for the processed transliteration (default: transliteration).",
    )
    parser.add_argument(
        "--output-raw",
        default="currier_raw.tra",
        help="Output filename (default: currier_raw.tra).",
    )
    parser.add_argument(
        "--output-normal",
        default="currier_normalized.tra",
        help="Output filename (default: currier_normalized.tra).",
    )
    parser.add_argument(
        "--output-no-digits",
        default="currier_normalized_no_digits.tra",
        help="Output filename (default: currier_normalized_no_digits.tra).",
    )
    parser.add_argument(
        "--output-no-qmark",
        default="currier_normalized_no_qmark.tra",
        help="Output filename (default: currier_normalized_no_qmark.tra).",
    )
    parser.add_argument(
        "--output-no-digit-qmark",
        default="currier_normalized_no_digit_qmark.tra",
        help="Output filename (default: currier_normalized_no_digit_qmark.tra).",
    )
    parser.add_argument(
        "--revision",
        default="main",
        help="Hugging Face dataset revision or commit (default: main).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace existing Currier output files.",
    )
    return parser.parse_args()


def normalize_text(text: str) -> str:
    """Apply the repository's existing Currier preprocessing rules."""

    text = unicodedata.normalize("NFC", text)
    text = ANNOTATION_RE.sub("", text)
    text = text.replace("<->", ".").replace("<~>", ".")
    text = text.replace(".", " ")
    return " ".join(text.split())


def load_currier(revision: str):
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "The 'datasets' package is required. Install it with: pip install datasets"
        ) from exc

    return load_dataset(
        DATASET_ID,
        DATASET_CONFIG,
        split=DATASET_SPLIT,
        revision=revision,
    )


def main() -> int:
    args = parse_args()
    dataset = load_currier(args.revision)

    raw_path = args.output_dir / args.output_raw
    normal_path = args.output_dir / args.output_normal
    no_digit_path = args.output_dir / args.output_no_digits
    no_qmark_path = args.output_dir / args.output_no_qmark
    no_digit_qmark_path =args.output_dir / args.output_no_digit_qmark
    existing = [path for path in (
                    raw_path, 
                    normal_path, 
                    no_digit_path,
                    no_qmark_path,
                    no_digit_qmark_path
                ) if path.exists()]

    if existing and not args.overwrite:
        raise SystemExit(
            "Currier output already exist. Use --overwrite to replace them"
        )

    processed_lines = []
    raw_lines = []

    for row in dataset:
        text = row.get("text_raw")
        if text:
            raw_lines.append(text)
            processed = normalize_text(text)
            if processed:
                processed_lines.append(processed)
    

    raw_path.write_text(
        "\n".join(raw_lines) + "\n", 
        encoding="utf-8"
    )

    normal_path.write_text(
        "\n".join(processed_lines) + "\n", 
        encoding="utf-8"
    )

    no_digit = []
    for line in processed_lines:
        # remove digits
        line = "".join(char for char in line if not char.isdigit())
        # append to list
        no_digit.append(line)
    
    no_digit_path.write_text(
        "\n".join(no_digit) + "\n",
        encoding="utf-8"
    )

    no_qmark = []
    for line in processed_lines:
        # remove ?s
        line = line.replace("?", "")
        # append to list
        no_qmark.append(line)
    
    no_qmark_path.write_text(
        "\n".join(no_qmark) + "\n",
        encoding="utf-8"
    )
    
    no_digit_qmark = []
    for line in no_qmark:
        line = "".join(char for char in line if not char.isdigit())
        no_digit_qmark.append(line)

    no_digit_qmark_path.write_text(
        "\n".join(no_digit_qmark) + "\n",
        encoding="utf-8"
    )

    manifest = {
        "dataset": DATASET_ID,
        "config": DATASET_CONFIG,
        "split": DATASET_SPLIT,
        "revision": args.revision,
        "source_records": len(dataset),
        "processed_records": len(processed_lines),
        "raw_output": str(raw_path),
        "normalized_output": str(normal_path), 
        "no_digit_output": str(no_digit_path),
        "no_qmark_output": str(no_qmark_path),
        "no_digit_qmark_output": str(no_digit_qmark_path),
        "processing": {
            "removed_annotations": ["<%>", "<$>"],
            "boundary_markers_replaced_with_spaces": [".", "<->", "<~>"],
            "digits_preserved": True,
            "unknown_marker_preserved": "?",
        },
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

  

    print(f"Wrote {raw_path} ({len(raw_lines)} records)")
    print(f"Wrote {normal_path} ({len(processed_lines)} records)")
    print(f"Wrote {no_digit_path} ({len(no_digit)} records)")
    print(f"Wrote {no_qmark_path} ({len(no_qmark)} records)")
    print(f"Wrote {no_digit_qmark_path} ({len(no_digit_qmark)} records)")
    print(f"Wrote {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
