"""Show the edits and the correction's words with their tags, for sentence pairs.
Usage: python tests/show.py [TOOL] "learner|correction" ...   (TOOL as in run_tests.py)"""
import functools
import os
import sys

import stanza

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_P = stanza.Pipeline
stanza.Pipeline = functools.partial(_P, download_method=None, use_gpu=False, logging_level="ERROR")
import pace_zh  # noqa: E402
from pace_zh.zh.parsers import LTPParser, StanzaParser  # noqa: E402

args = sys.argv[1:]
nlp = None
if args and "|" not in args[0]:
    tool, args = args[0], args[1:]
    nlp = StanzaParser({"pos": tool.partition(":")[2]}) if tool.startswith("stanza:") else LTPParser(tool)
ann = pace_zh.load("zh", nlp=nlp)
for pair in args:
    learner, correction = pair.split("|")
    orig, cors = ann.prepare(ann.parse(learner), [ann.parse(correction)])
    edits = ann.annotate(orig, cors[0])
    for name, doc in (("learner", orig), ("correction", cors[0])):
        print(f"{name}: " + " ".join(f"{w.text}/{w.upos}" for s in doc.sentences for w in s.words))
    for e in edits:
        print("  ", e.to_m2(0))
