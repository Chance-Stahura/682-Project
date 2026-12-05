"""Download Judaic corpora and record document-level train/test provenance.

Requires datasets and huggingface_hub. Run with --overwrite to back up and
replace existing outputs. Defaults match make_judaic_train_test.py's categories,
70/30 split, seed 42, and word caps. Sorted document IDs make ordering explicit;
this is a new experiment, not guaranteed to reproduce the older split.

Output is wrapped at 100 words for distribution comparisons. Line boundaries
can affect other tools' bigram models. The legacy Hebrew-letter regex is retained:
diacritics act as separators (they are not stripped and rejoined). HTML content
is not specially parsed. Review the metadata and preprocessing before inference.
"""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import re
import shutil
import tempfile

DATASET = "NHLOCAL/judaic-texts-corpus"
ROOT = Path(__file__).resolve().parents[2]
GROUPS = (
    "biblical_hebrew", "rabbinic_hebrew", "babylonian_talmud",
    "jerusalem_talmud", "targum_aramaic", "zohar_aramaic", "later_hebrew",
)


def classify(category):
    if category in ("תנך/תורה", "תנך/נביאים", "תנך/כתובים"):
        return "biblical_hebrew"
    for prefix, group in (
        ("משנה/סדר ", "rabbinic_hebrew"),
        ("תלמוד בבלי/סדר ", "babylonian_talmud"),
        ("תלמוד ירושלמי/סדר ", "jerusalem_talmud"),
    ):
        if category.startswith(prefix):
            return group
    if any(name in category for name in (
        "תרגום אונקלוס", "תרגום יונתן", "תרגום ירושלמי", "תרגום ניאופיטי",
    )):
        return "targum_aramaic"
    if category == "קבלה/זהר":
        return "zohar_aramaic"
    if category.startswith(("הלכה/אחרונים", "שות/אחרונים")):
        return "later_hebrew"
    return None


def prepare(rows, staging, seed, train_cap, test_cap):
    """Scan metadata and spool selected documents to disk to limit memory use."""
    docs = defaultdict(dict)
    fields, categories, releases, id_fields = (Counter() for _ in range(4))
    missing_metadata = 0
    total = 0
    for index, row in enumerate(rows):
        total += 1
        metadata = row.get("metadata") or {}
        if isinstance(metadata, str):
            metadata = json.loads(metadata)
        if not isinstance(metadata, dict):
            raise ValueError(f"Row {index}: metadata must be an object")
        missing_metadata += not bool(metadata)
        fields.update(key for key, value in metadata.items() if value)
        category = metadata.get("category") or ""
        categories[category] += 1
        releases[str(metadata.get("github_release") or "unknown")] += 1
        group = classify(category)
        if group is None:
            continue
        identity_field = next((key for key in ("source_path", "book_name", "title")
                               if metadata.get(key)), "row_index")
        identity = str(metadata.get(identity_field) or f"row_{index}")
        id_fields[identity_field] += 1
        document = docs[group].setdefault(identity, {
            "id": identity, "identity_field": identity_field,
            "source_rows": [], "metadata": [], "available_words": 0,
        })
        document["source_rows"].append(index)
        document["metadata"].append(metadata)
        spool = staging / hashlib.sha256(f"{group}\0{identity}".encode()).hexdigest()
        document["spool"] = spool
        with spool.open("a", encoding="utf-8") as out:
            for match in re.finditer(r"[\u05D0-\u05EA]+", row.get("text") or ""):
                document["available_words"] += 1
                # No split can consume more than this many words per document.
                if document["available_words"] <= max(train_cap, test_cap):
                    out.write(match.group() + "\n")
        if total % 100 == 0:
            print(f"Scanned {total} rows", flush=True)

    scan = dict(rows=total, missing_metadata_rows=missing_metadata,
                populated_metadata_fields=dict(fields), categories=dict(categories),
                upstream_releases=dict(releases), document_id_sources=dict(id_fields))
    deficient = [g for g in GROUPS if sum(d["available_words"] > 0
                 for d in docs[g].values()) < 2]
    if deficient:
        raise ValueError("Fewer than two nonempty documents for: " + ", ".join(deficient)
                         + ". Check category mappings for this revision. Categories: "
                         + json.dumps(dict(categories), ensure_ascii=False))
    rng = random.Random(seed)
    manifests = {"train": {}, "test": {}}
    for group in GROUPS:
        items = [d for _, d in sorted(docs[group].items()) if d["available_words"]]
        rng.shuffle(items)
        cut = max(1, min(int(len(items) * 0.7), len(items) - 1))
        for split, assigned, cap, suffix in (
            ("train", items[:cut], train_cap, "tra"),
            ("test", items[cut:], test_cap, "tes"),
        ):
            path = staging / f"{group}.{suffix}"
            used, count = [], 0
            with path.open("w", encoding="utf-8") as out:
                for doc in assigned:
                    take = min(doc["available_words"], cap - count)
                    if take <= 0:
                        break
                    with doc["spool"].open(encoding="utf-8") as source:
                        for _ in range(take):
                            word = source.readline().strip()
                            count += 1
                            out.write(word + ("\n" if count % 100 == 0 else " "))
                    used.append({**{k: v for k, v in doc.items() if k != "spool"},
                                 "words_written": take})
                out.write("\n")
            manifests[split][group] = {
                "file": path.name, "assigned_document_ids": [d["id"] for d in assigned],
                "assigned_documents": len(assigned), "contributing_documents": len(used),
                "words": count, "word_cap": cap, "documents": used,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        assert not (set(manifests["train"][group]["assigned_document_ids"])
                    & set(manifests["test"][group]["assigned_document_ids"]))
    return scan, manifests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="main")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-words", type=int, default=500_000)
    parser.add_argument("--test-words", type=int, default=150_000)
    parser.add_argument("--train-dir", type=Path, default=ROOT / "judaic_languages")
    parser.add_argument("--test-dir", type=Path, default=ROOT / "judaic_tests")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if min(args.train_words, args.test_words) < 1:
        parser.error("word limits must be positive")
    if args.train_dir.resolve() == args.test_dir.resolve():
        parser.error("train and test directories must differ")
    targets = [(args.train_dir, "tra"), (args.test_dir, "tes")]
    existing = [directory / name for directory, suffix in targets
                for name in [*(f"{g}.{suffix}" for g in GROUPS), "manifest.json"]
                if (directory / name).exists()]
    if existing and not args.overwrite:
        parser.error("Outputs exist. Use --overwrite to back up and replace them.")
    from datasets import load_dataset
    from huggingface_hub import HfApi
    revision = HfApi().dataset_info(DATASET, revision=args.revision).sha
    print(f"Downloading {DATASET} at {revision}", flush=True)
    dataset = load_dataset(DATASET, revision=revision, split="train")
    with tempfile.TemporaryDirectory(prefix="judaic-preprocessing-") as temp:
        staging = Path(temp)
        scan, manifests = prepare(dataset, staging, args.seed, args.train_words, args.test_words)
        common = {
            "dataset": DATASET, "requested_revision": args.revision, "revision": revision,
            "source_split": "train", "seed": args.seed, "train_ratio": 0.7,
            "preprocessing": "Legacy regex [א-ת]+; no diacritic removal or HTML parsing",
            "ordering": "GROUPS order; sorted document IDs; seeded shuffle",
            "words_per_line": 100, "scan": scan,
            "limitations": "IDs disjoint within class; duplicate passages/editions not audited. "
                          "row_index fallback does not establish source-document independence.",
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        }
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        for split, (directory, suffix) in zip(("train", "test"), targets):
            directory.mkdir(parents=True, exist_ok=True)
            for old in existing:
                if old.parent == directory:
                    backup = directory / "backups" / stamp
                    backup.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(old, backup / old.name)
            for group in GROUPS:
                shutil.copyfile(staging / f"{group}.{suffix}", directory / f"{group}.{suffix}")
                result = manifests[split][group]
                print(f"{split} {group}: {result['words']} words, "
                      f"{result['contributing_documents']} contributing documents")
            (directory / "manifest.json").write_text(json.dumps(
                {**common, "split": split, "languages": manifests[split]},
                ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
