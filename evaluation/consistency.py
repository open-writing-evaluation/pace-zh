"""Consistency of the grammar family across corrections of one sentence (Section 4.2 of the paper).

Usage: python evaluation/consistency.py DATA_DIR RUNS_DIR

Two corrections of a sentence can hold the same edit (same span, same replacement text) and
differ elsewhere. Every such pair of edits is compared. Punctuation edits, written-form edits
and the insertion halves of moves are left out. YACLC: minimal corrections. MuCGEC: all references.
"""
import collections
import itertools
import sys

from m2read import load_mucgec, load_yaclc

DATA, RUNS = sys.argv[1:3]


def pairs(name, sentences):
    c = collections.Counter()
    for refs in sentences:
        by_span = collections.defaultdict(list)
        for i, edits in enumerate(refs):
            for e in edits:
                if e.kind == "gram":
                    by_span[(e.s, e.e)].append((i, e))
        for lst in by_span.values():
            for (i, a), (j, b) in itertools.combinations(lst, 2):
                if i == j or a.cor != b.cor:
                    continue
                c["pairs"] += 1
                c["same"] += a.code == b.code
                if a.code not in ("none", "open") and b.code not in ("none", "open"):
                    c["resolved"] += 1
                    c["resolved same"] += a.code == b.code
    print(f"{name}: {c['pairs']} pairs, same family code in {100 * c['same'] / c['pairs']:.1f}% "
          f"(both open or both unassigned count as the same); both resolved in {c['resolved']} pairs, "
          f"same family in {100 * c['resolved same'] / c['resolved']:.1f}%")


pairs("YACLC minimal corrections", [[eds for eds, m in refs if m] for _, _, refs in load_yaclc(DATA, RUNS)])
pairs("MuCGEC references", [refs for _, _, refs in load_mucgec(DATA, RUNS)])
