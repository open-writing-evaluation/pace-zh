"""Reproduce the Level 3 grammar-warning counts in the PACE demonstration paper.

Run with Python 3.8+ on the aligned YACLC validation files, e.g.
    python level_warnings.py runs/yaclc_valid_electra.m2 data/yaclc_valid.meta.jsonl \
        --systems runs/llm_minimal.m2

Use the full four-layer M2 export in the original reference order, including
fluency-only references. Metadata give each reference's annotator counts.
With --systems, the same rule is applied to an M2 file with one correction per
system and sentence. No corpus files are included with the paper.
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

ABOVE_LEVEL_3 = {"4", "5", "6", "7-9"}


def warned_corrections(block: str) -> dict:
    """Map each correction index in an M2 block to whether it triggers the warning."""
    warned = {}
    for row in block.splitlines()[1:]:
        _, label, _, _, comment, index = row.split("|||")
        i = int(index)
        warned.setdefault(i, False)
        if label == "noop":
            continue
        fields = dict(part.split("=", 1) for part in comment.split(";") if "=" in part)
        if "TO" in fields:  # Use the insertion half of a move, as in the viewer.
            continue
        # GLEVEL is the minimum across all point candidates, including open families.
        if fields.get("GLEVEL") in ABOVE_LEVEL_3:
            warned[i] = True
    return warned


def summarize(m2_path: Path, metadata_path: Path) -> Counter:
    blocks = m2_path.read_text(encoding="utf-8").strip().split("\n\n")
    metadata = metadata_path.read_text(encoding="utf-8").splitlines()
    totals = Counter()
    if len(blocks) != len(metadata):
        raise ValueError("M2 and metadata must have the same number of sentences")
    for block, line in zip(blocks, metadata):
        record = json.loads(line)
        refs = record["refs"]
        warned = warned_corrections(block)
        if set(warned) != set(range(len(refs))):
            raise ValueError(f"Check reference alignment for sentence {record['id']}")
        flags = {i: warned[i] for i, ref in enumerate(refs) if ref["minimal"] > 0}
        if not flags:
            raise ValueError(f"No minimal correction for sentence {record['id']}")
        totals["sentences"] += 1
        totals["minimal"] += len(flags)
        totals["all" if all(flags.values()) else "mixed" if any(flags.values()) else "none"] += 1
        # One annotator's correction: weight each correction by its share of the annotators.
        annotators = sum(refs[i]["minimal"] for i in flags)
        totals["weighted"] += sum(refs[i]["minimal"] for i, flag in flags.items() if flag) / annotators
    return totals


def summarize_systems(m2_path: Path) -> dict:
    blocks = m2_path.read_text(encoding="utf-8").strip().split("\n\n")
    counts = defaultdict(int)
    for block in blocks:
        for i, flag in warned_corrections(block).items():
            counts[i] += flag
    return {i: (counts[i], len(blocks)) for i in sorted(counts)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("m2", type=Path)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("--systems", type=Path, help="M2 file with one correction per system")
    args = parser.parse_args()
    result = summarize(args.m2, args.metadata)
    for key in ("sentences", "minimal", "none", "mixed", "all"):
        print(f"{key}: {result[key]}")
    print(f"one annotator's correction: {100 * result['weighted'] / result['sentences']:.1f}%")
    if args.systems:
        for i, (count, sentences) in summarize_systems(args.systems).items():
            print(f"system {i}: {count} of {sentences} sentences ({100 * count / sentences:.1f}%)")
