"""Annotate a file of learner sentences with the package's own code, and check that every correction
can be rebuilt from its edits.

Input, one of:
  -tsv FILE          one sentence per line: id, learner sentence, then one or more corrections,
                     separated by tabs (the MuCGEC format). MuCGEC's markers are no correction
                     text and are not annotated: a correction that is 没有错误 (no error) or
                     无法标注 (cannot be annotated), or that holds [缺失成分] (something is
                     missing, with no words given), is skipped. A sentence left with no correction
                     is left out of the output and listed in OUT.skipped.txt; the numbers are reported.
  -orig FILE -cor FILE [FILE ...]   one sentence per line; a -cor line may hold several corrections
                     separated by tabs (as parallel_to_m2)

Usage:
  python scripts/batch_m2.py -tsv dev.txt -out dev.m2 [-tagger gsdsimp_charlm] [-ncor 1] [-layers 4]
                             [-tag_cache tags.jsonl]

-tagger: a Stanza tagger package (default gsdsimp_electra-large; gsdsimp_charlm is the fast one),
         or an LTP model (LTP/base1, LTP/small).
-ncor:   use the first N corrections of each sentence (default 0: all of them).
-tag_cache: keep the tagger's results in this file and reuse them in later runs. Tagging takes
         about 80% of the run time, so a rerun after a change to the rules is several times faster.
         Delete the file after changing the tagger or the word division.

Rebuild check: for each correction, the edits are applied to the learner sentence, and the result must
equal the correction (spaces ignored). Corrections that fail are listed on stderr and in OUT.rebuild.txt.
Stanza's models are read from its default folder (or $STANZA_RESOURCES_DIR); nothing is downloaded.
"""
import argparse
import collections
import functools
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import stanza  # noqa: E402

_P = stanza.Pipeline
stanza.Pipeline = functools.partial(_P, download_method=None, use_gpu=False, logging_level="ERROR")

import pace_zh  # noqa: E402
from pace_zh.commands.parallel_to_m2 import noop_edit  # noqa: E402


# MuCGEC's markers, which are no correction text: a correction that is one of these, or that holds
# [缺失成分], is not annotated.
MISSING = "[缺失成分]"                                     # a part is missing, with no words given
MARKERS = ("没有错误", "无法标注")                          # no error; cannot be annotated
skipped = collections.Counter()                           # marker -> corrections skipped
dropped = []                                              # (id, learner, markers) of sentences left with none


def marker(c):
    """The MuCGEC marker a correction is, or holds ([缺失成分]), or None."""
    return c if c in MARKERS else MISSING if MISSING in c else None


def read_input(args):
    """(learner, [corrections]) per line. A MuCGEC sentence whose corrections are all markers is not
    annotated: it is left out of the output and listed in OUT.skipped.txt."""
    if args.tsv:
        for line in open(args.tsv, encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1].strip():
                cors = [c.strip() for c in parts[2:] if c.strip()]
                marks = [marker(c) for c in cors if marker(c)]
                skipped.update(marks)
                kept = [c for c in cors if not marker(c)]
                if marks and not kept:
                    dropped.append((parts[0].strip(), parts[1].strip(), marks))
                    continue
                yield parts[1].strip(), kept
        return
    files = [open(p, encoding="utf-8") for p in [args.orig] + args.cor]
    for lines in zip(*files):
        if lines[0].strip():
            yield lines[0].strip(), [c.strip() for x in lines[1:] for c in x.rstrip("\n").split("\t") if c.strip()]


def rebuild(words, edits):
    """The learner words with the edits applied."""
    out, pos = [], 0
    for e in sorted(edits, key=lambda e: (e.o_start, e.o_end)):
        out += words[pos:e.o_start] + ([e.c_str.replace(" ", "")] if e.c_str else [])
        pos = max(pos, e.o_end)
    return "".join(out + words[pos:])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-tsv")
    ap.add_argument("-orig")
    ap.add_argument("-cor", nargs="+", default=[])
    ap.add_argument("-out", required=True)
    ap.add_argument("-tagger", default="gsdsimp_electra-large")
    ap.add_argument("-ncor", type=int, default=0)
    ap.add_argument("-layers", type=int, choices=[1, 2, 3, 4], default=4)
    ap.add_argument("-tag_cache", help="file that keeps the tagger's results for later runs (see parsers.TagCache)")
    args = ap.parse_args()
    if bool(args.tsv) == bool(args.orig):
        ap.error("give either -tsv or -orig with -cor")

    from pace_zh.zh import classifier
    from pace_zh.zh.parsers import LTPParser, StanzaParser
    def make():
        return LTPParser(args.tagger) if args.tagger.startswith("LTP") else StanzaParser({"pos": args.tagger})
    if args.tag_cache:
        from pace_zh.zh.parsers import STANZA_MODELS, TagCache
        name = args.tagger if args.tagger.startswith("LTP") else f"stanza:{STANZA_MODELS['tokenize']}+{args.tagger}"
        nlp = TagCache(make, args.tag_cache, name)
    else:
        nlp = make()
    annotator = pace_zh.load("zh", nlp=nlp)
    classifier.LAYERS = args.layers

    from pace_zh.zh.written import mostly_other_script
    t0, n_sent, n_cor, n_other, failed = time.time(), 0, 0, 0, []
    with open(args.out, "w", encoding="utf-8") as out:
        for learner, cors in read_input(args):
            if args.ncor:
                cors = cors[:args.ncor]
            n_other += mostly_other_script(learner)
            orig = annotator.parse(learner)
            cors = [None if orig.text.replace(" ", "") == c.replace(" ", "") else annotator.parse(c) for c in cors]
            orig, parsed = annotator.prepare(orig, [c for c in cors if c is not None])
            parsed = iter(parsed)
            cors = [None if c is None else next(parsed) for c in cors]
            words = [t.text for t in orig.iter_words()]
            out.write("S " + " ".join(words) + "\n")
            n_sent += 1
            for i, cor in enumerate(cors):
                n_cor += 1
                if cor is None:
                    out.write(noop_edit(i) + "\n")
                    continue
                edits = annotator.annotate(orig, cor)
                for e in edits:
                    out.write(e.to_m2(i) + "\n")
                target = "".join(t.text for t in cor.iter_words())
                if rebuild(words, edits) != target:
                    failed.append((n_sent, i, "".join(words), target, rebuild(words, edits)))
            out.write("\n")
    with open(args.out + ".rebuild.txt", "w", encoding="utf-8") as f:
        for n, i, s, t, r in failed:
            f.write(f"sentence {n}, correction {i}\n  learner: {s}\n  correct: {t}\n  rebuilt: {r}\n")
    print(f"{n_sent} sentences, {n_cor} corrections, {time.time() - t0:.0f} s; "
          f"{len(failed)} corrections not rebuilt from their edits", file=sys.stderr)
    if skipped:
        with open(args.out + ".skipped.txt", "w", encoding="utf-8") as f:
            for i, learner, marks in dropped:
                f.write(f"{i}\t{learner}\t{' '.join(marks)}\n")
        print("corrections skipped, MuCGEC markers: " + ", ".join(f"{m} {n}" for m, n in skipped.items())
              + f"; {len(dropped)} sentences left with no correction are not annotated "
              f"(listed in {args.out}.skipped.txt)", file=sys.stderr)
    if n_other:
        print(f"Warning: {n_other} learner sentences are mostly in traditional or Japanese characters. "
              "The dictionary holds simplified forms only, so they are divided and labelled less reliably.",
              file=sys.stderr)


if __name__ == "__main__":
    main()
