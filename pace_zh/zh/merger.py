"""Edit extraction for Chinese (the jp-errant merger interface).

Layer 1. prepare() gives the learner sentence and its corrections one word division (words.py)
and tags them again on these words; get_rule_edits() cuts the edits and links the moves
(edits.py, moves.py). The rules are listed in README.md.
"""
from pace_zh.edit import Edit
from pace_zh.zh.edits import extract
from pace_zh.zh.words import _cut, divide, is_function, kind, offsets

# Tags given words: a Stanza pipeline with tokenize_pretokenized=True, or the LTP parser
# (parsers.py); set by pace_zh.load()
nlp_pretokenized = None


def _words(doc):
    return [w.text for sent in doc.sentences for w in sent.words]


def _function(doc):
    return [is_function(w) for sent in doc.sentences for w in sent.words]


def _retag(doc, tokens):
    """doc tagged again on the given words, keeping its sentence breaks where they fall on a word
    boundary; doc itself when the words are unchanged."""
    words = [[w.text for w in sent.words] for sent in doc.sentences]
    if tokens == [w for sent in words for w in sent]:
        return doc
    ends, pos = set(), 0
    for sent in words[:-1]:
        pos += sum(map(len, sent))
        ends.add(pos)
    sentences, current, pos = [], [], 0
    for w in tokens:
        current.append(w)
        pos += len(w)
        if pos in ends:
            sentences.append(current)
            current = []
    if current:
        sentences.append(current)
    return nlp_pretokenized(sentences)


def prepare(orig, cors):
    """The learner sentence and its corrections with one word division, tagged again.
    Each pair of the learner sentence and one correction is divided on its own. With several
    corrections, the learner sentence that is written out takes every cut any pair needs; the
    edits of each pair are cut on that pair's own division and mapped onto it by character
    position (annotate()). Each correction keeps its pair's learner sentence as .pair_orig."""
    if not cors or nlp_pretokenized is None:
        return orig, cors
    S, S_function = _words(orig), _function(orig)
    divided = [divide(S, _words(c), S_function, _function(c)) for c in cors]
    cuts = {b for S1, _ in divided for _, b in offsets(S1)[:-1]}
    S_final = _cut(["".join(S)], cuts)
    final = _retag(orig, S_final)
    out = []
    for c, (S1, T1) in zip(cors, divided):
        cor = _retag(c, T1)
        cor.pair_orig = final if S1 == S_final else _retag(orig, S1)
        out.append(cor)
    return final, out


def _doc_words(doc):
    return [w for sent in doc.sentences for w in sent.words]


def _mapper(pair, final):
    """Token index in the pair's learner sentence -> token index in the written-out one. Every
    boundary of the pair's division is a boundary of the written-out one."""
    starts = [a for a, _ in offsets(pair)]
    final_starts = {a: k for k, (a, _) in enumerate(offsets(final))}
    total = len("".join(final))
    final_starts[total] = len(final)
    return lambda k: final_starts[starts[k] if k < len(pair) else total]


def annotate(orig, cor, classify):
    """The edits of one correction, labelled by classify, with their token positions in orig.
    Edits are cut on the pair's own division (cor.pair_orig, see prepare()), and the positions,
    with those of the move links (TO=, FROM=), are then mapped onto orig."""
    import re
    from types import SimpleNamespace
    pair = getattr(cor, "pair_orig", orig)
    edits = get_rule_edits(SimpleNamespace(orig=_doc_words(pair), cor=_doc_words(cor)))
    for e in edits:
        classify(e)
    if pair is orig:
        return edits
    k = _mapper([w.text for w in _doc_words(pair)], [w.text for w in _doc_words(orig)])
    for e in edits:
        e.o_start, e.o_end = k(e.o_start), k(e.o_end)
        e.comment = re.sub(r"(TO=)(\d+)", lambda m: m.group(1) + str(k(int(m.group(2)))), e.comment)
        e.comment = re.sub(r"(FROM=)(\d+):(\d+)",
                           lambda m: f"{m.group(1)}{k(int(m.group(2)))}:{k(int(m.group(3)))}", e.comment)
    return edits


# Input: An object with the token lists .orig and .cor (no token alignment is computed for Chinese)
# Output: A list of Edit objects
def get_rule_edits(alignment):
    S = [w.text for w in alignment.orig]
    T = [w.text for w in alignment.cor]
    spans, links = extract(S, T, [kind(w) for w in alignment.orig], [kind(w) for w in alignment.cor])
    edits = [Edit(alignment.orig, alignment.cor, span) for span in spans]
    for e in edits:
        e.S_words, e.T_words = alignment.orig, alignment.cor
    for n, (d, i) in enumerate(links, 1):
        edits[d].wo = f"WO=w{n};TO={edits[i].o_start}"
        edits[i].wo = f"WO=w{n};FROM={edits[d].o_start}:{edits[d].o_end}"
        edits[d].label_span = edits[i].label_span = (edits[i].c_start, edits[i].c_end)
    return edits
