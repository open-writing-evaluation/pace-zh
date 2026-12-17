"""Corpus counts and grammar family coverage by operation (Table 3 of the paper).

Usage: python evaluation/coverage.py DATA_DIR RUNS_DIR

DATA_DIR holds the files written by prep_data.py. RUNS_DIR holds PACE's output on them,
yaclc_valid.m2 and mucgec_test.m2. Coverage uses one correction per sentence: the most frequent
minimal correction in YACLC and the first reference in MuCGEC. Punctuation and written-form
edits are left out, and a move counts once.
"""
import collections
import sys

from m2read import load_mucgec, load_yaclc, most_frequent

DATA, RUNS = sys.argv[1:3]
yaclc = load_yaclc(DATA, RUNS)
mucgec = load_mucgec(DATA, RUNS)

print(f"YACLC validation: {len(yaclc)} sentences, {sum(len(r) for _, _, r in yaclc)} distinct corrections, "
      f"{sum(1 for _, _, r in yaclc for _, m in r if m)} of them minimal")
rows = sum(1 for _ in open(f"{DATA}/mucgec_test.tsv", encoding="utf-8"))
print(f"MuCGEC test: {len(mucgec)} sentences with {sum(len(r) for _, _, r in mucgec)} references; "
      f"{rows - len(mucgec)} sentences with no usable correction text left out")


def table(name, edits):
    print(f"\n{name}: {len(edits)} grammatical and lexical edits")
    print("operation\tedits\tfamily\topen\tnone\t% family or open")
    names = {"M": "Insertion", "U": "Deletion", "R": "Replacement", "W": "Move", "all": "All"}
    for op in ("M", "U", "R", "W", "all"):
        c = collections.Counter("open" if e.code == "open" else "none" if e.code == "none" else "family"
                                for e in edits if op in ("all", e.op))
        n = sum(c.values())
        print(f"{names[op]}\t{n}\t{c['family']}\t{c['open']}\t{c['none']}\t{100 * (c['family'] + c['open']) / n:.1f}")
        if op == "all":
            print(f"open among edits with a family or alternatives: {100 * c['open'] / (c['family'] + c['open']):.1f}%")


table("YACLC, most frequent minimal correction",
      [e for _, _, refs in yaclc for e in refs[most_frequent(refs)][0] if e.kind == "gram"])
table("MuCGEC, first reference", [e for _, _, refs in mucgec for e in refs[0] if e.kind == "gram"])
