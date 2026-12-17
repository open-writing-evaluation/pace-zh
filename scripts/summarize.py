"""Summarize an M2 file written by the Chinese module (all four layers).

For each edit it reads the type (layer 2) and the comment fields (layers 1, 3 and 4) and prints:
  1. how much was decided: the code (one, open, none) and the grammar point (one, several, none),
     by operation and for all edits;
  2. edits by code family, with how many of them are open;
  3. coded edits by grammar level (GLEVEL);
  4. vocabulary levels: of the new words (VLEVEL_COR) and of the old words (VLEVEL_ORIG), and for
     replacements of one word by one word whether the new word is lower, the same or higher;
  5. written-form edits by subtype, and the levels of their intended characters (CLEVEL).
Only the first correction of each sentence is read, unless -all is given. A word level of the
form 1+1 (a form not on the vocabulary list whose parts are) counts each part. Punctuation edits
are counted apart from written-form edits, and moved words are left out of the vocabulary levels.

Usage: python scripts/summarize.py FILE.m2 [OUT_DIR] [-all]
With OUT_DIR, each table is also written there as a TSV file.
"""
import collections
import re
import os
import sys

LEVELS = ["1", "2", "3", "4", "5", "6", "7-9", "beyond", "-", "na"]
ALL = False


def edits(path):
    """Edit records (type, operation, fields) of the first correction of each sentence."""
    for block in open(path, encoding="utf-8").read().strip().split("\n\n"):
        for line in block.split("\n")[1:]:
            f = line[2:].split("|||")
            if f[1] == "noop" or not ALL and f[-1].strip() != "0":
                continue
            fields = {}
            for part in f[4].split(";") if f[4] != "-NONE-" else []:
                key, _, value = part.partition("=")
                fields[key] = value
            op = "W" if "WO" in fields else f[1].split(":")[0]
            yield f[1], op, fields


def table(title, header, rows, out_dir, name):
    print(f"\n{title}")
    print("\t".join(header))
    for r in rows:
        print("\t".join(map(str, r)))
    if out_dir:
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write("\t".join(header) + "\n" + "".join("\t".join(map(str, r)) + "\n" for r in rows))


def pct(n, total):
    return f"{100 * n / total:.1f}" if total else "-"


def main(path, out_dir=None):
    records = list(edits(path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    punct = [(t, op, f) for t, op, f in records if t.endswith(":ORTH:punc")]
    written = [(t, op, f) for t, op, f in records if ":ORTH:" in t and not t.endswith(":ORTH:punc")]
    other = [(t, op, f) for t, op, f in records if ":ORTH:" not in t and "FROM" not in f]

    # 1. how much was decided
    def status(f):
        code = f.get("CODE")
        return "open" if code == "?" else "none" if code in (None, "none") else "one"

    def points(f):
        n = len(f["GPOINT"].split(",")) if f.get("GPOINT") else 0
        return "none" if n == 0 else "one" if n == 1 else "several"
    rows = []
    for op in ["M", "U", "R", "W", "all"]:
        sel = [f for _, o, f in other if op in ("all", o)]
        c = collections.Counter(status(f) for f in sel)
        p = collections.Counter(points(f) for f in sel if status(f) == "one")
        rows.append([op, len(sel), c["one"], c["open"], c["none"], pct(c["one"] + c["open"], len(sel)),
                     p["one"], p["several"]])
    table("1. Code and grammar point (punctuation, written-form edits and the insertion half of moves left out)",
          ["operation", "edits", "code", "open", "none", "% coded or open", "one point", "several points"],
          rows, out_dir, "decided.tsv")
    print(f"punctuation edits: {len(punct)} of {len(records)}; written-form edits: {len(written)}")

    # 2. code families
    fam = collections.Counter()
    opened = collections.Counter()
    for _, _, f in other:
        if status(f) == "one":
            fam[f["CODE"]] += 1
        elif status(f) == "open":
            for code in f.get("OPTIONS", "").split(","):
                opened[code] += 1
    rows = [[c, fam[c], opened[c]] for c in sorted(set(fam) | set(opened), key=lambda c: -fam[c] - opened[c])]
    table("2. Code families (an open edit counts once for each option)", ["code", "decided", "among options"],
          rows, out_dir, "families.tsv")

    # 3. grammar levels
    lv = collections.Counter(f["GLEVEL"] for _, _, f in other if f.get("GLEVEL"))
    total = sum(lv.values())
    table("3. Coded edits by grammar level", ["level", "edits", "%"],
          [[x, lv[x], pct(lv[x], total)] for x in LEVELS if lv[x]], out_dir, "grammar_levels.tsv")

    # 4. vocabulary levels
    new, old = collections.Counter(), collections.Counter()
    for _, op, f in other:
        if op == "W":                                     # a moved word is neither old nor new
            continue
        new.update(re.split("[,+]", f["VLEVEL_COR"]) if f.get("VLEVEL_COR") else [])
        old.update(re.split("[,+]", f["VLEVEL_ORIG"]) if f.get("VLEVEL_ORIG") else [])
    table("4a. Vocabulary levels of the words in the edits", ["level", "old words", "new words"],
          [[x, old[x], new[x]] for x in LEVELS if old[x] or new[x]], out_dir, "vocabulary_levels.tsv")
    rank = {x: k for k, x in enumerate(LEVELS[:8])}
    cmp = collections.Counter()
    for t, op, f in other:
        a, b = f.get("VLEVEL_ORIG", ""), f.get("VLEVEL_COR", "")
        if op == "R" and a in rank and b in rank:
            cmp["lower" if rank[b] < rank[a] else "same" if rank[b] == rank[a] else "higher"] += 1
    table("4b. One word replaced by one word: the new word's level against the old word's",
          ["new word", "edits"], [[k, cmp[k]] for k in ("lower", "same", "higher")], out_dir, "replacements.tsv")

    # 5. written form
    sub = collections.Counter(t.split(":")[2] for t, _, _ in written)
    chars = collections.Counter(x for _, _, f in written for x in f.get("CLEVEL", "").split(",") if x)
    table("5a. Written-form edits by subtype", ["subtype", "edits"], sub.most_common(), out_dir, "written.tsv")
    table("5b. Levels of the intended characters", ["level", "characters"],
          [[x, chars[x]] for x in LEVELS if chars[x]], out_dir, "character_levels.tsv")


if __name__ == "__main__":
    ALL = "-all" in sys.argv
    main(*[a for a in sys.argv[1:] if a != "-all"][:2])
