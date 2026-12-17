"""Edit labels for Chinese (the jp-errant classifier interface). LAYERS says how many of the
four layers are written: layer 1 (the edits and the move links, merger.py) always; layer 2, the
generic labels (labels.py); layer 3, the grammar layer (grammar.py); layer 4, the syllabus layer
(syllabus/layer.py). Each layer only adds to the ones below it."""
from pace_zh.zh.labels import label, operation

nlp = None          # set by pace_zh.load(); not used
LAYERS = 4          # write layers 1 to LAYERS


def classify(edit):
    label(edit)
    if LAYERS < 2:
        edit.type = operation(edit)             # the edit alone: M, U or R
        return edit
    if LAYERS >= 3:
        from pace_zh.zh.grammar import annotate as grammar
        grammar(edit)
    if LAYERS >= 4:
        from pace_zh.zh.syllabus.layer import annotate as syllabus
        syllabus(edit)
    return edit
