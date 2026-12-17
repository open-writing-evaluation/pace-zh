"""Paired bootstrap interval for the difference between two systems in new Level 7-9 words per 1,000 sentences.

    python l79_pair.py runs/llm_minimal.m2 2 3

The two numbers are the systems' correction indices in the M2 file (here GPT and Mistral).
Counting follows the L7-9 measure of the case study: insertions and replacements, without moves,
punctuation and written-form edits. 2,000 samples of sentences, seed 2026.
"""
import re
import sys

import numpy as np

path, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
blocks = open(path, encoding="utf-8").read().strip().split("\n\n")
counts = np.zeros((len(blocks), 2))
for k, block in enumerate(blocks):
    for row in block.splitlines()[1:]:
        _, label, _, _, comment, index = row.split("|||")
        if label == "noop" or int(index) not in (a, b):
            continue
        fields = dict(part.split("=", 1) for part in comment.split(";") if "=" in part)
        if ":ORTH:" in label or "FROM" in fields or "WO" in fields:
            continue
        levels = re.split("[,+]", fields.get("VLEVEL_COR", ""))
        counts[k, 0 if int(index) == a else 1] += sum(level == "7-9" for level in levels)
diff = counts[:, 0] - counts[:, 1]
rng = np.random.default_rng(2026)
samples = diff[rng.integers(0, len(diff), (2000, len(diff)))].sum(1)
low, high = np.percentile(samples, [2.5, 97.5])
scale = 1000 / len(blocks)
print(f"system {a}: {counts[:, 0].sum() * scale:.0f} per 1,000 sentences")
print(f"system {b}: {counts[:, 1].sum() * scale:.0f} per 1,000 sentences")
print(f"difference: {diff.sum() * scale:.0f} [{low * scale:.0f}, {high * scale:.0f}]")
