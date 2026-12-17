"""Count the grammar points the tool can output, against the points the scheme codes.

A point can be output when
  - an entry of the word list lists it as the word's own point (its word-class point, or the
    entry's only point), or as a construction point with a test (CUES) or a question point
    or a one-sided complex-sentence point (shown by a second clause); an entry with only
    construction points, none with a test, gives them all (叫, 让: 3.57 and 5.42)
    (grammar._entry_points, grammar._shown); other construction points of an entry are not output;
  - a frame lists it (frames.tsv: printed when the partner is found);
  - the grammar layer names it for a pattern (a point id written in pace_zh/zh/grammar.py).
Usage: python scripts/check_coverage.py
"""
import csv
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
TABLES = os.path.join(HERE, "..", "pace_zh", "zh", "syllabus")


def rows(name):
    with open(os.path.join(TABLES, name), encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


points = {r["id"]: r for r in rows("points.tsv")}
coverage = {r["point"]: r for r in rows("coverage.tsv")}
grammar = open(os.path.join(HERE, "..", "pace_zh", "zh", "grammar.py"), encoding="utf-8").read()
cues = set(re.findall(r'^\s+"(\d\.\d\d|7-9\.\d{3})":', grammar.split("CUES = {")[1].split("\n}")[0], re.M))
out = defaultdict(set)                       # point -> how it can be output
framed = defaultdict(set)                    # (word, code) -> points of its frames
for r in rows("frames.tsv"):
    for p in r["points"].split():
        out[p].add("frame")
        framed[(r["word"], r["code"])].add(p)


def question(p):
    return points[p]["section"].startswith("提问的方法") or "反问" in points[p]["title"]


def one_sided(p, r):
    return "复句" in points[p]["section"] and p not in cues and p not in framed[(r["word"], r["code"])]


for r in rows("wordlist.tsv"):              # grammar._entry_points and grammar._shown
    pts = r["points"].split()
    own = [p for p in pts if points[p]["section"].startswith("词类")] or (pts if len(pts) == 1 else [])
    if not own and not any(p in framed[(r["word"], r["code"])] or p in cues or question(p) or
                           one_sided(p, r) for p in pts):
        own = pts                            # only construction points, none with a test (叫, 让)
    for p in pts:
        if p in own:
            out[p].add("word")
        elif p in cues:
            out[p].add("test")
        elif question(p):
            out[p].add("question")
        elif one_sided(p, r):
            out[p].add("second clause")
for p in re.findall(r'"(\d\.\d\d|7-9\.\d{3})"', grammar):
    out[p].add("pattern")

coded = [p for p, r in coverage.items() if r["code"]]
reached = [p for p in coded if p in out]
print(f"points in the standard: {len(points)}")
print(f"points the scheme codes (coverage.tsv): {len(coded)}")
print(f"of these, points the tool can output: {len(reached)}")
print("coded but never output:", " ".join(sorted(set(coded) - set(out))) or "none")
print("output but not coded:", " ".join(sorted(set(out) - set(coded))) or "none")
