"""Write M2 files with one correction per sentence, for the viewer's "Profile a corpus" tab:
the most frequent minimal correction of each YACLC sentence and the first reference of each
MuCGEC sentence.

    python evaluation/one_per_sentence.py DATA_DIR RUNS_DIR

Reads RUNS_DIR/yaclc_valid.m2, RUNS_DIR/mucgec_test.m2 and DATA_DIR/yaclc_valid.meta.jsonl.
Writes RUNS_DIR/yaclc_top.m2 and RUNS_DIR/mucgec_top.m2.
"""
import json
import os
import sys


def blocks(path):
    return open(path, encoding="utf-8").read().strip().split("\n\n")


def pick(block, index):
    """The sentence with the edits of one correction, renumbered as correction 0."""
    lines = block.split("\n")
    out = [lines[0]]
    for l in lines[1:]:
        p = l.split("|||")
        if p[-1].strip() == str(index):
            out.append("|||".join(p[:-1] + ["0"]))
    assert len(out) > 1, lines[0]
    return "\n".join(out)


def main(data, runs):
    yaclc = blocks(os.path.join(runs, "yaclc_valid.m2"))
    meta = [json.loads(l) for l in open(os.path.join(data, "yaclc_valid.meta.jsonl"), encoding="utf-8")]
    assert len(yaclc) == len(meta)
    top = []
    for block, m in zip(yaclc, meta):
        n = [r["minimal"] for r in m["refs"]]
        top.append(pick(block, max(range(len(n)), key=lambda i: (n[i], -i))))
    first = [pick(block, 0) for block in blocks(os.path.join(runs, "mucgec_test.m2"))]
    for name, out in (("yaclc_top.m2", top), ("mucgec_top.m2", first)):
        with open(os.path.join(runs, name), "w", encoding="utf-8") as f:
            f.write("\n\n".join(out) + "\n")
        print(name, len(out), "sentences")


if __name__ == "__main__":
    main(*sys.argv[1:3])
