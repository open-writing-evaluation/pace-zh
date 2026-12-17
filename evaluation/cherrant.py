"""PACE's edits against ChERRANT's on the most frequent minimal correction of each YACLC
sentence (Section 4.1 of the paper).

Usage: python evaluation/cherrant.py DATA_DIR RUNS_DIR CHERRANT_M2

CHERRANT_M2 is ChERRANT's word-level output on DATA_DIR/yaclc_top.tsv. Edits are compared by
their character offsets in the learner sentence and their replacement text. The insertion half
of a PACE move is left out, so a move counts once.
"""
import collections
import os
import sys

from m2read import load_yaclc, most_frequent

DATA, RUNS, CHERRANT = sys.argv[1:4]
Ed = collections.namedtuple("Ed", "cs ce new label edit")


def offsets(words):
    o = [0]
    for w in words:
        o.append(o[-1] + len(w))
    return o


pace = []
for sid, words, refs in load_yaclc(DATA, RUNS):
    off = offsets(words)
    pace.append(("".join(words), [Ed(off[e.s], off[e.e], e.cor.replace(" ", ""), e.type, e)
                                  for e in refs[most_frequent(refs)][0] if e.kind != "movein"]))

cherrant = []
for block in open(CHERRANT, encoding="utf-8").read().strip().split("\n\n"):
    lines = block.split("\n")
    words = lines[0][2:].split(" ")
    off = offsets(words)
    edits, first = [], True
    for l in lines[1:]:
        if l.startswith("T"):                       # keep the first edit sequence of the correction
            first = l.startswith("T0") and l.split(" ", 1)[0].endswith("-A0")
            continue
        if not l.startswith("A ") or not first:
            continue
        p = l[2:].split("|||")
        s, e = map(int, p[0].split())
        if p[1] == "noop" or s < 0 or p[-1].strip() != "0":
            continue
        new = p[2].replace(" ", "")
        edits.append(Ed(off[s], off[e], "" if new == "-NONE-" else new, p[1], None))
    cherrant.append(("".join(words).replace("\ufeff", ""), edits))

assert len(pace) == len(cherrant)
assert all(a == b for (a, _), (b, _) in zip(pace, cherrant)), "the two files hold different sentences"

n_pace = sum(len(e) for _, e in pace)
n_ch = sum(len(e) for _, e in cherrant)
print(f"edits: PACE {n_pace}, ChERRANT {n_ch}")

same = longer = 0
matched = []
for (_, ep), (_, ec) in zip(pace, cherrant):
    by_key = {(y.cs, y.ce, y.new): y for y in ec}
    for x in ep:
        y = by_key.get((x.cs, x.ce, x.new))
        if y:
            same += 1
            matched.append((x, y))
        elif sum(1 for y in ec if y.cs >= x.cs and y.ce <= x.ce and (y.cs, y.ce) != (x.cs, x.ce)) >= 2:
            pass                                      # split into several edits by ChERRANT
        elif any(y.cs <= x.cs and y.ce >= x.ce and (y.cs, y.ce) != (x.cs, x.ce) for y in ec):
            longer += 1
print(f"PACE edits with the same span and replacement text in ChERRANT: {100 * same / n_pace:.1f}%")
print(f"PACE edits inside a longer ChERRANT edit: {100 * longer / n_pace:.1f}%")


def no_single_class(label):
    """ChERRANT: OTHER, or a label that names several word classes."""
    return "OTHER" in label or " " in label.split(":", 1)[-1].strip()


c = sum(1 for _, e in cherrant for y in e if no_single_class(y.label))
p = sum(1 for _, e in pace for x in e if x.label.endswith(":X"))
print(f"multiword edits without a single word class: ChERRANT {c} ({100 * c / n_ch:.1f}%), "
      f"PACE {p} ({100 * p / n_pace:.1f}%)")

for label in ("M:AUX",):
    fam = collections.Counter(x.edit.code.split(":")[0] for x, y in matched
                              if y.label == label and x.edit.kind == "gram")
    print(f"matched ChERRANT {label} edits: {sum(fam.values())}; PACE families: "
          + ", ".join(f"{k} {v}" for k, v in fam.most_common()))
