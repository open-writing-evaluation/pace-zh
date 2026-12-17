"""Generic labels (layer 2): the M2 type of each edit.

  - a written-form edit (written.py): R:ORTH:<subtype>, or M/U/R:ORTH:punc;
  - otherwise the operation (M insertion, U deletion, R replacement) with the tagger's UD tag of
    the inserted or deleted word, or of the new word of a replacement; X for several words.
The two halves of a move both take the tag of the moved words as they stand in the correction,
and keep their links (WO=) in the comment field. The tags are the tagger's own, unchanged.
"""
from pace_zh.zh.written import written_form


def operation(edit):
    return "R" if edit.o_toks and edit.c_toks else "M" if edit.c_toks else "U"


def tagged_words(edit):
    """The words whose tag the label carries."""
    move = getattr(edit, "label_span", None)
    if move:                                       # a move: the moved words, in the correction
        return edit.T_words[move[0]:move[1]]
    return edit.o_toks if operation(edit) == "U" else edit.c_toks


def label(edit):
    """Set edit.type and edit.comment (layer 2)."""
    op = operation(edit)
    s, t = "".join(w.text for w in edit.o_toks), "".join(w.text for w in edit.c_toks)
    sub = written_form(op, s, t, len(edit.c_toks), [w.text for w in edit.o_toks])
    if sub:
        edit.type = f"{op}:ORTH:{sub}"
    else:
        words = tagged_words(edit)
        edit.type = f"{op}:{words[0].upos if len(words) == 1 else 'X'}"
    edit.comment = getattr(edit, "wo", None) or "-NONE-"
    return edit
