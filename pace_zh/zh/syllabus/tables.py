"""The tables of layers 3 and 4 (GF 0025-2021).

  VOCABULARY  form -> [Vocab(level, number, classes, source)] in list order; classes: the class
              printed in the standard (source "printed", 142 rows), else the class of the former
              online list (source "online", 9,607 rows; several for a word listed with several),
              else none (source "", 1,361 rows)
  CHARACTERS  character -> level
  POINTS      point id (1.01, 7-9.086) -> Point(level, section, title)
  ENTRIES     word -> [Entry(code, cls, use, points)] in list order (the grammar word list)
  FRAMES      (word, code) -> [Frame(side, partner, points)]: the syllabus's paired words; the
              partner comes before ("before") or after ("after") the word in the sentence
"""
import collections
import csv
import os

_DIR = os.path.dirname(os.path.abspath(__file__))
LEVELS = ["1", "2", "3", "4", "5", "6", "7-9"]

Vocab = collections.namedtuple("Vocab", "level number classes source")
Point = collections.namedtuple("Point", "level section title")
Entry = collections.namedtuple("Entry", "code cls use points")
Frame = collections.namedtuple("Frame", "side partner points")


def _rows(name):
    with open(os.path.join(_DIR, name), encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


VOCABULARY = collections.defaultdict(list)
for _r in _rows("vocabulary.tsv"):
    VOCABULARY[_r["form"]].append(Vocab(_r["level"], int(_r["number"]),
                                        tuple((_r["printed_class"] or _r["online_class"]).split()),
                                        "printed" if _r["printed_class"] else "online" if _r["online_class"] else ""))

CHARACTERS = {_r["character"]: _r["level"] for _r in _rows("characters.tsv")}

POINTS = {_r["id"]: Point(_r["level"], _r["section"], _r["title"]) for _r in _rows("points.tsv")}

ENTRIES = collections.defaultdict(list)
for _r in _rows("wordlist.tsv"):
    ENTRIES[_r["word"]].append(Entry(_r["code"], _r["class"], _r["use"], tuple(_r["points"].split())))

FRAMES = collections.defaultdict(list)
for _r in _rows("frames.tsv"):
    FRAMES[(_r["word"], _r["code"])].append(Frame(_r["side"], _r["partner"], tuple(_r["points"].split())))


def lowest(levels):
    """The lowest of some levels ("1" ... "7-9"); None if there are none."""
    levels = [lv for lv in levels if lv in LEVELS]
    return min(levels, key=LEVELS.index) if levels else None
