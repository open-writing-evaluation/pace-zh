"""Read PACE's M2 output together with the corpus files written by prep_data.py."""
import collections
import json
import os
import re


class Edit:
    __slots__ = ("s", "e", "type", "cor", "f", "ref")

    def __init__(self, line):
        p = line[2:].split("|||")
        self.s, self.e = map(int, p[0].split())
        self.type, self.cor, self.ref = p[1], p[2], int(p[-1])
        self.f = {}
        if p[4] != "-NONE-":
            for part in p[4].split(";"):
                k, _, v = part.partition("=")
                self.f[k] = v

    @property
    def op(self):
        """M (insertion), U (deletion), R (replacement) or W (move)."""
        return "W" if "WO" in self.f else self.type.split(":")[0]

    @property
    def kind(self):
        """punc, written (a written-form edit), movein (the insertion half of a move) or gram."""
        if self.type.endswith(":ORTH:punc"):
            return "punc"
        if ":ORTH:" in self.type:
            return "written"
        if "FROM" in self.f:
            return "movein"
        return "gram"

    @property
    def code(self):
        """The grammar family, "open" for CODE=? and "none" for no family."""
        c = self.f.get("CODE")
        return "open" if c == "?" else "none" if c in (None, "none") else c

    def key(self):
        return (self.s, self.e, self.cor.replace(" ", ""))


def read_m2(path):
    """[(words, {correction index: [Edit]})] in file order."""
    out = []
    for block in open(path, encoding="utf-8").read().strip().split("\n\n"):
        lines = block.split("\n")
        refs = collections.defaultdict(list)
        for l in lines[1:]:
            ed = Edit(l)
            refs[ed.ref]
            if ed.type != "noop":
                refs[ed.ref].append(ed)
        out.append((lines[0][2:].split(" "), refs))
    return out


MARKERS = ("没有错误", "无法标注")


def kept(corrections):
    """The corrections scripts/batch_m2.py annotates: MuCGEC's markers are no correction text."""
    return [c for c in corrections if c not in MARKERS and "[缺失成分]" not in c]


def load(tsv, m2):
    """Join the TSV rows (id, learner sentence, corrections) with the M2 sentences. A row whose
    corrections are all markers is not in the M2. Returns [(id, words, [edits of each correction])]."""
    sents = read_m2(m2)
    out, i = [], 0
    for l in open(tsv, encoding="utf-8"):
        r = l.rstrip("\n").split("\t")
        k = kept(r[2:])
        if not k:
            continue
        words, refs = sents[i]
        assert "".join(words) == re.sub(r"\s", "", r[1]), (r[0], "".join(words), r[1])
        i += 1
        out.append((r[0], words, [refs.get(j, []) for j in range(len(k))]))
    assert i == len(sents)
    return out


def load_yaclc(data, runs):
    """[(id, words, [(edits, annotators who gave the correction as a minimal one)])]"""
    meta = {}
    for l in open(os.path.join(data, "yaclc_valid.meta.jsonl"), encoding="utf-8"):
        d = json.loads(l)
        meta[str(d["id"])] = [r["minimal"] for r in d["refs"]]
    out = []
    for sid, words, refs in load(os.path.join(data, "yaclc_valid.tsv"), os.path.join(runs, "yaclc_valid.m2")):
        assert len(meta[sid]) == len(refs)
        out.append((sid, words, list(zip(refs, meta[sid]))))
    return out


def load_mucgec(data, runs):
    return load(os.path.join(data, "mucgec_test.tsv"), os.path.join(runs, "mucgec_test.m2"))


def most_frequent(refs):
    """Index of the minimal correction most annotators gave (the first listed, on a tie)."""
    return max(range(len(refs)), key=lambda i: (refs[i][1], -i))
