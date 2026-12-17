"""The syllabus layer (layer 4): the grammar point and the levels of an edit, from GF 0025-2021.

It adds what the standard says about an edit that layers 1 to 3 have cut, labelled and coded, and
changes nothing they produced:

  GPOINT the grammar points of the code, as the form that decided it names them (grammar.py);
         for an open code, the points of all its options.
  GLEVEL the lowest level of those points.
  VLEVEL_ORIG, VLEVEL_COR  the vocabulary level of each learner word and each correction word
         ("beyond" if the vocabulary does not list it; a form it does not list whose parts it
         lists has the parts' levels joined by "+": 不会 1+1). A form listed more than once takes
         the entry of its class, else the lowest level. A learner form that is no word at all has "-";
         a run of letters or digits (KTV, 2010) has "na".
  CLEVEL for a written-form edit, the level of each intended character that changed ("beyond" if
         the character list does not have it; "na" for a character that is not a Chinese
         character: ３ -> 3).

A written-form edit (layer 2: ORTH) has VLEVEL_COR and CLEVEL only; a punctuation edit has none
of these fields.
"""
from pace_zh.zh.grammar import read, word_class
from pace_zh.zh.syllabus.tables import CHARACTERS, POINTS, VOCABULARY, lowest
from pace_zh.zh.words import is_han, is_letters, is_punct
from pace_zh.zh.written import changed_characters, is_word


# ---------------------------------------------------------------- levels
def _parts(text):
    """The text divided into words of the vocabulary list, longest first, or None if some part
    is not on the list."""
    out, i = [], 0
    while i < len(text):
        j = next((j for j in range(len(text), i, -1) if text[i:j] in VOCABULARY or text[i:j] + "儿" in VOCABULARY), None)
        if j is None:
            return None
        out.append(text[i:j])
        i = j
    return out


def vocabulary_level(text, cls=None):
    """The level of a word in the vocabulary list: of its entry with that class, else the
    lowest. A word the list does not have, but whose parts it lists (不会, 一个, 变得), has the
    levels of its parts joined by "+" (1+1); otherwise "beyond"."""
    entries = VOCABULARY.get(text) or VOCABULARY.get(text + "儿") or []
    if not entries:
        parts = _parts(text) if len(text) > 1 else None
        return "+".join(vocabulary_level(p) for p in parts) if parts and len(parts) > 1 else "beyond"
    match = [v for v in entries if cls in v.classes] if cls else []
    return lowest(v.level for v in (match or entries))


def _levels(words, coded=None, cls=None):
    """The vocabulary level of each word ("-" for a form that is no word at all)."""
    out = []
    for w in words:
        if is_punct(w.text):
            continue
        if is_letters(w.text):
            out.append("na")
            continue
        if not is_word(w.text):
            out.append("-")
            continue
        c = cls if coded is not None and w is coded else word_class(w)
        out.append(vocabulary_level(w.text, c))
    return ",".join(out)


# ---------------------------------------------------------------- one edit
def annotate(edit):
    """Add the layer-4 fields to edit.comment."""
    o, c = list(edit.o_toks), list(edit.c_toks)
    fields = [] if edit.comment == "-NONE-" else [edit.comment]
    if ":ORTH:" in edit.type:
        if not edit.type.endswith(":punc"):
            s, t = "".join(w.text for w in o), "".join(w.text for w in c)
            fields.append(f"VLEVEL_COR={_levels(c)}")
            if len(s) == len(t):
                fields.append("CLEVEL=" + ",".join(CHARACTERS.get(t[k], "beyond") if is_han(t[k]) else "na"
                                                   for k in changed_characters(s, t)))
        edit.comment = ";".join(fields) or "-NONE-"
        return edit
    reading = edit.reading if hasattr(edit, "reading") else read(edit)     # the grammar layer's reading
    if reading.codes and reading.points:                  # an open code: the points of all its options
        fields += ["GPOINT=" + ",".join(reading.points),
                   "GLEVEL=" + lowest(POINTS[p].level for p in reading.points)]
    if o:                                                 # a deletion: the coded word is the learner's
        fields.append(f"VLEVEL_ORIG={_levels(o, None if c else reading.coded, reading.cls)}")
    if c:
        fields.append(f"VLEVEL_COR={_levels(c, reading.coded, reading.cls)}")
    edit.comment = ";".join(fields)
    return edit
