"""Run the known cases (cases.tsv) through the Chinese module and compare with the expected edits.
Each case also checks that every correction can be rebuilt from its edits. The summary counts
the cases taken from MuCGEC dev and the made-up ones apart.

Each case may name, in a fifth column, the taggers with which it is a known failure; the run
fails (exit status 1) only on a failure that is not known. An expected edit may end with fields
in brackets, which must equal the edit's: "insert 了 => M:* ASP [GPOINT=1.21;GLEVEL=1]".

Usage: python tests/run_tests.py [TOOL]
TOOL: stanza (default; stanza:PACKAGE uses another Stanza tagger, e.g. stanza:gsdsimp_charlm, faster),
or an LTP model (LTP/base1, LTP/small). See pace_zh/zh/parsers.py.
Stanza's models are read from $STANZA_RESOURCES_DIR, or ~/stanza_resources.
"""
import functools
import os
import re
import sys

import stanza

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
_P = stanza.Pipeline
stanza.Pipeline = functools.partial(_P, download_method=None, use_gpu=False, logging_level="ERROR")
import pace_zh  # noqa: E402


def describe(edit, edits):
    """'desc => label' as written in cases.tsv; None for the insertion half of a move."""
    code = re.search(r"CODE=([^;]+)", edit.comment)
    code = code.group(1) if code else None
    op, _, rest = edit.type.partition(":")
    if getattr(edit, "wo", None):
        if "FROM=" in edit.wo:
            return None
        return f"move {edit.o_str} => {rest} {code}"
    if op == "M":
        desc = f"insert {edit.c_str}"
    elif op == "U":
        desc = f"delete {edit.o_str}"
    else:
        desc = f"replace {edit.o_str} with {edit.c_str}"
    return f"{desc} => {edit.type}" + (f" {code}" if code else "")


def fields(edit):
    """The comment fields of an edit (CLASS, CODE, GPOINT, VLEVEL_COR, TO, ...) as a dict."""
    text = ";".join(x for x in (getattr(edit, "wo", "") or "", edit.comment) if x and x != "-NONE-")
    return dict(x.split("=", 1) for x in text.split(";") if "=" in x)


def matches(actual, expected, got):
    """actual 'desc => label' against expected 'desc => label [FIELD=value;...]'; the fields in
    brackets must equal those of the edit (got)."""
    want = {}
    m = re.search(r"\[(.*)\]\s*$", expected)
    if m:
        want = dict(x.split("=", 1) for x in m.group(1).split(";") if "=" in x)
        expected = expected[:m.start()]
    a_desc, a_lab = [x.strip() for x in actual.split("=>")]
    e_desc, e_lab = [x.strip() for x in expected.split("=>")]
    if a_desc.replace(" ", "") != e_desc.replace(" ", ""):
        return False
    pat = "^" + re.escape(e_lab).replace(r"\*", r"[^ ]+") + "$"
    return re.match(pat, a_lab) is not None and all(got.get(k, "") == v for k, v in want.items())


def known_for(column, tool):
    """Is the case a known failure with this tool? The column lists tools: stanza (any Stanza
    model), a Stanza model (gsdsimp_charlm), or an LTP model (LTP/base1)."""
    model = tool.partition(":")[2] or ("gsdsimp_electra-large" if tool == "stanza" else tool)
    names = {x.strip() for x in column.split(",") if x.strip()}
    return model in names or (tool.startswith("stanza") and "stanza" in names)


def main(tool="stanza"):
    from pace_zh.zh.parsers import LTPParser, StanzaParser
    tagger = tool.partition(":")[2]
    nlp = None if tool == "stanza" else StanzaParser({"pos": tagger}) if tool.startswith("stanza:") else LTPParser(tool)
    annotator = pace_zh.load("zh", nlp=nlp)
    n_ok = n = n_known = 0
    counts, unexpected, fixed = {}, [], []
    for line in open(os.path.join(HERE, "cases.tsv"), encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        learner, correction, expected, source, known = (line.rstrip("\n").split("\t") + ["", ""])[:5]
        known = known_for(known, tool)
        corrections = [c.strip() for c in correction.split(" || ")]
        expecteds = [x.strip() for x in expected.split(" || ")]
        orig, cors = annotator.prepare(annotator.parse(learner), [annotator.parse(c) for c in corrections])
        words = [t.text for t in orig.iter_words()]
        ok, report = True, []
        for i, (cor, exp_text) in enumerate(zip(cors, expecteds)):
            edits = annotator.annotate(orig, cor)
            pairs = [(d, fields(e)) for e in edits for d in [describe(e, edits)] if d]
            actual = [d for d, _ in pairs]
            exp = [] if exp_text == "-" else [x.strip() for x in exp_text.split(" ; ")]
            rebuilt = rebuild(words, edits) == "".join(t.text for t in cor.iter_words())
            good = rebuilt and len(actual) == len(exp) and all(matches(a, e, f) for (a, f), e in zip(pairs, exp))
            if not good:
                actual = [f"{d} [{';'.join(f'{k}={v}' for k, v in f.items() if k not in ('CLASS', 'CODE'))}]"
                          for d, f in pairs]
            ok = ok and good
            if not good:
                report.append(f"   expected: {' ; '.join(exp) or '-'}\n   actual:   {' ; '.join(actual) or '-'}" +
                              ("" if rebuilt else "\n   (the correction is not rebuilt from these edits)"))
        n += 1
        n_ok += ok
        counts.setdefault(source or "?", [0, 0])
        counts[source or "?"][0] += ok
        counts[source or "?"][1] += 1
        n_known += known
        if not ok:
            (unexpected if not known else []).append(learner)
            print(("KNOWN " if known else "FAIL ") + f"{learner} -> {correction}\n" + "\n".join(report))
        elif known:
            fixed.append(learner)
    print(f"{n_ok}/{n} cases pass (" + ", ".join(f"{k}: {a}/{b}" for k, (a, b) in sorted(counts.items())) + ")")
    print(f"{n_known} known failures with this tagger; {len(unexpected)} unexpected failures" +
          (f"; known failures that now pass: {', '.join(fixed)}" if fixed else ""))
    sys.exit(1 if unexpected else 0)


def rebuild(words, edits):
    """The learner words with the edits applied."""
    out, pos = [], 0
    for e in sorted(edits, key=lambda e: (e.o_start, e.o_end)):
        out += words[pos:e.o_start] + ([e.c_str.replace(" ", "")] if e.c_str else [])
        pos = max(pos, e.o_end)
    return "".join(out + words[pos:])


if __name__ == "__main__":
    main(*sys.argv[1:2])
