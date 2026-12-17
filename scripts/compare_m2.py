"""Compare two M2 files of the same sentences (two taggers, or two versions of a rule).
Edits are matched by correction, place in the learner sentence (in characters) and new text;
for the shared edits, the type field and the code are compared.
Usage: python scripts/compare_m2.py A.m2 B.m2 [N] [--show K]
  N: how many label differences of each kind to list; --show K: list K sentences whose edits differ"""
import re
import sys
from collections import Counter


def read(path):
    """Per sentence: (text, {(correction, start, end, new text): (type, code)})."""
    out = []
    for block in open(path, encoding="utf-8").read().strip().split("\n\n"):
        lines = block.split("\n")
        S = lines[0][2:].split(" ")
        pos = [0]
        for w in S:
            pos.append(pos[-1] + len(w))
        edits = {}
        for line in lines[1:]:
            f = line[2:].split("|||")
            if f[1] == "noop":
                continue
            a, b = map(int, f[0].split())
            code = re.search(r"CODE=([^;]+)", f[4])
            edits[(f[5], pos[a], pos[b], f[2].replace(" ", ""))] = (f[1], code.group(1) if code else "-")
        out.append(("".join(S), " ".join(S), lines[1:], edits))
    return out


def main():
    args = [a for a in sys.argv[1:]]
    show = 0
    if "--show" in args:
        k = args.index("--show")
        show = int(args[k + 1])
        del args[k:k + 2]
    a_path, b_path = args[:2]
    n_show = int(args[2]) if len(args) > 2 else 8
    A, B = read(a_path), read(b_path)
    assert len(A) == len(B) and all(x[0] == y[0] for x, y in zip(A, B)), "not the same sentences"
    c, tags, codes, differ = Counter(), Counter(), Counter(), []
    for x, y in zip(A, B):
        ea, eb = x[3], y[3]
        c["sentences"] += 1
        same = set(ea) == set(eb)
        c["sentences with the same edits"] += same
        if not same:
            differ.append((x, y))
        c["edits in A"] += len(ea)
        c["edits in B"] += len(eb)
        for key in set(ea) & set(eb):
            (ta, ca), (tb, cb) = ea[key], eb[key]
            c["shared edits"] += 1
            c["  same type field"] += ta == tb
            c["  same code"] += ca == cb
            if ta != tb:
                tags[(ta, tb)] += 1
            if ca != cb:
                codes[(ca, cb)] += 1
    for k, v in c.items():
        base = c["shared edits"] if k.startswith("  ") else c["edits in A"] if k == "shared edits" else \
            c["sentences"] if k.startswith("sentences with") else None
        print(f"{k}\t{v}" + (f"\t{100 * v / base:.1f}%" if base else ""))
    for name, counts in (("type field", tags), ("code", codes)):
        print(f"\nmost frequent {name} differences (A -> B):")
        for (x, y), v in counts.most_common(n_show):
            print(f"  {v}\t{x} -> {y}")
    for x, y in differ[:show]:
        print("\nA S " + x[1])
        for line in x[2]:
            print("  " + line)
        print("B S " + y[1])
        for line in y[2]:
            print("  " + line)


if __name__ == "__main__":
    main()
