"""The grammar layer (layer 3): the class and the code of an edit.

It reads the edits and tags of layers 1 and 2 and never changes them. Its classes and codes are
those of the grammar list of GF 0025-2021 (the word list and the frames of syllabus/tables.py),
so it is not independent of the standard: it makes the decisions about an edit, and the syllabus
layer (layer 4, syllabus/layer.py) then looks up the grammar point and the levels. A written-form
edit (layer 2: ORTH) gets no class and no code: the learner chose the right word and wrote it
wrongly. For every other edit:

  The coded words: the inserted words, the new words of a replacement, the deleted words, or for
  a move the moved words as they stand in the correction.

  CLASS  the word's class in the syllabus. A word the grammar list or the vocabulary names takes
         one of the classes they give it: of the word list's classes, then of the vocabulary's,
         the first that the tagger's tag allows, in the tag's order (TAG_ALLOWS). If the tag
         allows none, a word of the word list keeps its first class in the vocabulary, else in
         the word list (the tagger is taken to be wrong); another word keeps a class printed in
         the standard, and a class of the former online list gives way to the tag. Other words
         take the class their tag stands for. X for several words.
  CODE   1. a pattern (complements and doubled words), by the forms the grammar list gives
            (pattern(): the complement rules are in its helpers);
         2. one word (for a move, its first word): its entries in the word list with its CLASS.
            A word that has a code or a point only with a partner (frames.tsv) has it when the
            partner is in the same clause or the next clause on that side; a classifier counts
            after a number or a demonstrative, a localizer after another word of its clause.
            Several codes left: the meaning decides, and the code is left open
            (CODE=?;OPTIONS=...);
         3. a word with no entry of its class takes the code of its class: every preposition
            PREP, conjunction LINK, pronoun PRON, numeral NUM, classifier after a number CLF;
            not when the class comes from the tag alone (去 tagged SCONJ);
         4. otherwise none.
         A replacement whose two sides differ in one part (不想 -> 想, 写完 -> 写好) is coded by
         that part, read as a word of its sentence (inside_code): the layer reads inside the
         edit without cutting it.

The form that decided the code also names its grammar points (of the entry's frame when its
partner was found, else of its word-class points when it has any, else the points the sentence
shows: not the points of a frame or format whose partner is missing, and a way to ask (提问的方法)
only in a question; for the 的 of 是…的, the 是…的 points 2.60 and 4.42; for a pattern, the points
that name its form; for an open code, the points of all its options). The
layer keeps them on the edit (edit.reading) for the syllabus layer, which prints them.
"""
from types import SimpleNamespace

from pace_zh.zh.parsers import CLASSIFIER_TAGS
from pace_zh.zh.syllabus.tables import ENTRIES, FRAMES, POINTS, VOCABULARY
from pace_zh.zh.words import CLAUSE_END, SENTENCE_END, WORDS


# The syllabus classes a UD tag allows, in order (the tagger follows UD Chinese GSD: aspect
# markers and the copula are AUX, localizers often ADP, adverbs such as 都 and 也 SCONJ)
TAG_ALLOWS = {
    "NOUN": ["NOUN", "CLF"], "PROPN": ["NOUN"], "VERB": ["VERB", "ADJ"], "AUX": ["VERB", "PART"],
    "ADJ": ["ADJ", "VERB"], "ADV": ["ADV"], "ADP": ["PREP", "NOUN"], "CCONJ": ["CONJ"],
    "SCONJ": ["CONJ", "ADV", "PART"], "PART": ["PART", "AFFIX", "ADV"], "PRON": ["PRON"],
    "DET": ["PRON"], "NUM": ["NUM"], "INTJ": ["INTJ", "ONOM"], "X": [], "SYM": [], "PUNCT": [],
}
CLASS_CODE = {"PREP": "PREP", "CONJ": "LINK", "PRON": "PRON", "NUM": "NUM", "CLF": "CLF"}
SHI_DE = {"2.60", "4.42"}
FRAME_ORDER = ["DEG", "LINK"]                             # codes a partner decides                                 # 是…的
ENDING = {w for w, es in ENTRIES.items() if any(e.code == "SFP" for e in es)}   # 语气助词

# Forms of the patterns, as the grammar list gives them: point -> words
RESULT = {"2.49": "错 懂 干净 好 会 清楚 完", "3.46": "到 住 走"}
DIRECTION = {"2.50": "来 去 上 下 进 出 起 过 回 开",
             "3.47": "出来 出去 过来 过去 回来 回去 进来 进去 起来 上来 上去 下来 下去",
             "4.37": "上 出 起 下", "5.34": "上 起来 下去 下来", "6.39": "下来 下去 起来 过来"}
DEGREE = {"3.49": "很 极 死", "5.36": "不得了 慌 厉害 坏 透", "7-9.086": "不行 要命 要死"}
VERBAL_CLASSIFIERS = set("遍 次 场 回 下 一下 一下儿".split())          # 动量词 (2.11)
# 时量词 (2.12), and the time nouns of the examples of 3.51 and 3.52 (半个多小时, 两个月, 一个星期)
TIME_MEASURES = set("分钟 年 天 周 小时 月 星期".split())
SMALL_AMOUNTS = set("一点儿 一点 一些 些".split())                     # 数量补语 2 (2.53)
_split = lambda table: {p: set(ws.split()) for p, ws in table.items()}
RESULT, DIRECTION, DEGREE = _split(RESULT), _split(DIRECTION), _split(DEGREE)
COMPLEMENTS = set().union(*RESULT.values(), *DIRECTION.values())
# Degree words that are also result complements after a verb (打死了, 弄坏了)
DEGREE_OR_RESULT = {"死", "坏", "透"}
# Demonstratives and question words that go before a classifier (指示代词, 疑问代词)
DEMONSTRATIVES = {w for w, es in ENTRIES.items() if len(w) == 1 and
                  any(e.code == "PRON" and any(POINTS[p].title in ("指示代词", "疑问代词") for p in e.points) for e in es)}
# Words that do not head a complement: the word list's modal verbs and negation words (MOD, NEG),
# and 是 and 有 (想去北京 and 没有回来 hold no complement)
NOT_HEADS = {w for w, es in ENTRIES.items() if any(e.code in ("MOD", "NEG") for e in es)} | {"是", "有"}
ASPECT_MARKERS = {"了", "过", "着"}
OBJECT_TAGS = ("NOUN", "PROPN", "PRON", "DET", "NUM")      # an object can start with a number or a demonstrative


# ---------------------------------------------------------------- context
def _at(words, k):
    return words[k] if 0 <= k < len(words) else None


def _text(w):
    return w.text if w is not None else None


def _is(w, *tags):
    return w is not None and w.upos in tags


def _span(words, a, b, ends):
    lo = a
    while lo > 0 and words[lo - 1].text not in ends:
        lo -= 1
    hi = b
    while hi < len(words) and words[hi].text not in ends:
        hi += 1
    return lo, hi


def clause(words, a, b):
    return _span(words, a, b, CLAUSE_END)


def _verb(w):
    return _is(w, "VERB")


def _after_number(words, k):
    prev = _at(words, k - 1)
    return prev is not None and (prev.upos == "NUM" or prev.text in DEMONSTRATIVES)


def partner_points(words, k, code):
    """The points of the frames whose partner of words[k] for `code` is on that side in its clause,
    or for a linking word (LINK) in its clause or the next clause on that side (frames.tsv);
    empty if there is none. A partner may be two words of the
    sentence (不是 as 不 是). The 的 of 是…的 ends its clause (是我的朋友 has no 是…的)."""
    lo, hi = clause(words, k, k + 1)
    before, after = lo, hi
    if code == "LINK":                                    # a linking word's partner may be in the next clause
        before = clause(words, lo - 1, lo)[0] if lo > 0 and words[lo - 1].text not in SENTENCE_END else lo
        after = clause(words, hi + 1, hi + 1)[1] if hi < len(words) and words[hi].text not in SENTENCE_END else hi
    found = []
    for f in FRAMES.get((words[k].text, code), []):
        span = range(before, k) if f.side == "before" else range(k + 1, after)
        if any(words[j].text == f.partner and _in_place(f, words, j, lo, hi) or
               j + 1 in span and words[j].text + words[j + 1].text == f.partner for j in span):
            found += f.points
    return list(dict.fromkeys(found))


PREDICATE = ("VERB", "ADJ", "ADV", "AUX")


def _in_place(f, words, j, lo, hi):
    """Is the partner words[j] where the frame's pattern puts it?
      - a compressed complex sentence (紧缩复句: 一…就, 不…也) is one clause;
      - a particle that closes the pattern (都…了, 是…的) ends its clause; 了 inside the pattern
        (…了…就) follows a verb;
      - 一 is followed by a classifier where the pattern says 一＋量词 (一…也不), otherwise by a
        verb or adjective (一…就: 一看就懂, not 一个苹果);
      - a one-character adverb (也, 就, 都, 不, 才) stands right before the predicate it modifies
        or a prepositional phrase before it (就在家看书, 都对人很好); adverbs the vocabulary also
        lists as verbs, 连 and 还, take a noun phrase or object."""
    titles = [POINTS[p] for p in f.points]
    if any("紧缩复句" in t.section or "紧缩复句" in t.title for t in titles) and not lo <= j < hi:
        return False
    nxt = _at(words, j + 1)
    if f.partner in ("的", "了"):
        if f.side == "after":
            return _ends(nxt)
        return _is(_at(words, j - 1), "VERB", "ADJ")
    if f.partner == "一":
        if any("量词" in t.title for t in titles):
            return nxt is not None and getattr(nxt, "xpos", None) in CLASSIFIER_TAGS
        return _is(nxt, *PREDICATE)
    classes = syllabus_classes(f.partner)
    if len(f.partner) == 1 and "ADV" in classes and not {"VERB", "CONJ"} & set(classes):
        return _is(nxt, *PREDICATE, "ADP")
    return True


# ---------------------------------------------------------------- class
def _tag_class(w):
    if getattr(w, "xpos", None) in CLASSIFIER_TAGS:
        return "CLF"
    allowed = TAG_ALLOWS.get(w.upos, [])
    return allowed[0] if allowed else "X"


def syllabus_classes(text):
    """The classes the syllabus gives a form: word list first, then vocabulary."""
    out = [e.cls for e in ENTRIES.get(text, []) if e.cls]
    for v in VOCABULARY.get(text, []) or VOCABULARY.get(text + "儿", []):
        out += list(v.classes)
    return list(dict.fromkeys(out))


def word_class(w):
    """CLASS of one word in its sentence: among the classes of the word list, then among those of
    the vocabulary, the first the tag allows, in the tag's order. If the tag allows none:
      - a word of the grammar word list (the standard's grammar points name it) keeps the
        syllabus's class: its first class in the vocabulary (its main use; the word list may name
        it for a rarer one, 来 as a numeral), else in the word list (the tagger is taken to be
        wrong);
      - any other word keeps a class printed in the standard's vocabulary list; a class of the
        former online list gives way to the tag (不再, VERB in the online list, tagged ADV is ADV).
    A tag that names no class (X, SYM) leaves the word's first class in the syllabus."""
    known = syllabus_classes(w.text)
    if getattr(w, "xpos", None) in CLASSIFIER_TAGS and "CLF" in known:
        return "CLF"
    allowed = TAG_ALLOWS.get(w.upos, [])
    grammar = [e.cls for e in ENTRIES.get(w.text, []) if e.cls]
    for group in (grammar, known):
        fit = next((c for c in allowed if c in group), None)
        if fit:
            return fit
    vocabulary = VOCABULARY.get(w.text, [])
    if not grammar and allowed and not any(v.source == "printed" for v in vocabulary):
        return _tag_class(w)
    classes = [c for v in vocabulary if v.source == "printed" or grammar for c in v.classes]
    return (classes or known or [_tag_class(w)])[0]


# ---------------------------------------------------------------- patterns
def _points(table, form):
    return [p for p, forms in table.items() if form in forms]


def _ends(w):
    """Does the verb phrase end before w: the clause ends, or a sentence-final particle follows?"""
    return w is None or w.text in CLAUSE_END or w.text in ENDING or w.text == "了"


def _head(h, comp, adjective=False):
    """Can the word h take the complement comp right after it? A verb (or, for the forms of 6.39,
    an adjective) that is not a modal verb, a negation word, 是 or 有, unless the two together are
    a word of the dictionary (想起, 想出: 想 is then not the modal verb)."""
    if h is None or not (h.upos == "VERB" or adjective and h.upos == "ADJ"):
        return False
    return h.text not in NOT_HEADS or (h.text + comp) in WORDS


def _closes(text, nxt):
    """Does a direction complement end its verb phrase? No verb follows it, and 来 and 去 take no
    object after them (去听, 去北京, 来中国学习: 去 and 来 are then verbs of their own). A result
    complement can take a verb phrase as its object (学会开车, 意识到发生了什么)."""
    if not _points(DIRECTION, text):
        return True
    if _is(nxt, "VERB"):
        return False
    if text in ("来", "去") and nxt is not None and \
            (nxt.upos in OBJECT_TAGS or getattr(nxt, "xpos", None) in CLASSIFIER_TAGS):
        return False
    return True


def _complement(words, a, b, text):
    """(codes, points) of a result or direction complement words[a:b], or None. Its form comes from
    the grammar point; the word before it (or before 得 or 不) heads it; it ends its verb phrase.
    The forms of 6.39 also go after an adjective, or after a 了 (安静了下来)."""
    prev, prev2, nxt = _at(words, a - 1), _at(words, a - 2), _at(words, b)
    if b - a == 1 and words[a].upos not in ("VERB", "ADJ"):       # not 过, 了, 会 (AUX), 上 (ADP)
        return None
    if not _closes(text, nxt):
        return None
    for table, code in ((DIRECTION, "COMP:direction"), (RESULT, "COMP:result")):
        pts = _points(table, text)
        if not pts:
            continue
        if _head(prev, text) or (_text(prev) in ("得", "不") and _head(prev2, text)):
            return [code], pts
        if "6.39" in pts and (_head(prev, text, True) or _text(prev) == "了" and _head(prev2, text, True)):
            return [code], ["6.39"]
    return None


def _potential(words, a, b, text):
    """(codes, points) of the 得 or 不 of a potential complement (听得懂, 做不了, 吃不得), or None.
    Before a listed complement or 了: COMP:potential (3.48). 得 or 不得 that ends its verb phrase:
    5.35. 不 before another verb or adjective (跑不快, but also 觉得不好): left open."""
    prev, prev2, nxt, nxt2 = _at(words, a - 1), _at(words, a - 2), _at(words, b), _at(words, b + 1)
    if text in ("得了", "不了") and _head(prev, "了"):
        return ["COMP:potential"], ["3.48"]
    if text == "了" and _text(prev) in ("得", "不") and _head(prev2, "了"):
        return ["COMP:potential"], ["3.48"]
    if text in ("得", "不得") and _head(prev, "得") and (nxt is None or nxt.text in CLAUSE_END or nxt.text in ENDING):
        return ["COMP:potential"], ["5.35"]                # 吃不得, 拿不得
    if text == "得" and _text(prev) == "不" and _head(prev2, "得") and (nxt is None or nxt.text in CLAUSE_END):
        return ["COMP:potential"], ["5.35"]
    if text not in ("得", "不") or not _head(prev, text):
        return None
    if _text(nxt) == "了":                                 # 做得了, 做不了
        return ["COMP:potential"], ["3.48"]
    neg = [p for e in ENTRIES.get("不", []) if e.code == "NEG" for p in e.points if POINTS[p].section.startswith("词类")]
    if _text(nxt) in COMPLEMENTS and _closes(nxt.text, nxt2):             # 听得懂, 听不懂
        if "ADJ" in syllabus_classes(nxt.text):           # 洗得干净 (or state), 写不好 (or 不 + adjective)
            return (["COMP:potential", "COMP:state"], ["3.48", "2.51"]) if text == "得" else \
                (["NEG", "COMP:potential"], neg[:1] + ["3.48"])
        return ["COMP:potential"], ["3.48"]
    if text == "不" and _is(nxt, "ADJ", "VERB"):          # 跑不快, 觉得不好: the meaning decides
        return ["NEG", "COMP:potential"], neg[:1] + ["3.48"]
    return None


def _degree(words, a, b, text):
    """(codes, points) of a degree complement, or None. It ends its clause (冷极了, 累得很); after a
    verb that is not an adjective, 死, 坏 and 透 may be results (打死了): the code is left open."""
    prev, prev2, nxt, nxt2 = _at(words, a - 1), _at(words, a - 2), _at(words, b), _at(words, b + 1)

    def coded(word, head):
        pts = _points(DEGREE, word)
        if word in DEGREE_OR_RESULT and _is(head, "VERB"):
            return ["COMP:degree", "COMP:result"], pts
        return ["COMP:degree"], pts

    if text == "得" and _is(prev, "VERB", "ADJ") and _points(DEGREE, _text(nxt)) and _ends(nxt2):
        return coded(nxt.text, prev)                          # 累得很
    if _text(prev) == "得" and _is(prev2, "VERB", "ADJ") and _points(DEGREE, text) and _ends(nxt):
        return coded(text, prev2)
    for one in ("得" + w for w in ("很", "不得了", "慌", "厉害", "不行", "要命", "要死")):
        if text == one and _is(prev, "VERB", "ADJ") and _ends(nxt):
            return coded(text[1:], prev)                      # one token: 得很
    if text in ("极", "死", "坏", "透") and _is(prev, "ADJ", "VERB") and _text(nxt) == "了" and _ends(nxt2):
        return coded(text, prev)
    if text in ("极了", "死了", "坏了", "透了") and _is(prev, "ADJ", "VERB") and _ends(nxt):
        return coded(text[0], prev)                           # one token: 极了
    if text == "了" and _text(prev) in ("极", "死", "坏", "透") and _is(prev2, "ADJ", "VERB") and _ends(nxt):
        return coded(prev.text, prev2)                        # the 了 of 冷极了
    return None


def _repeated_verb(words, a, b, lo):
    """Is words[a] the repeated verb of 3.59 (主语+动词+宾语+动词+补语: 他打篮球打得很好, 她游泳游得很快)?
    A verb before 得, 了 or a complement, right after its object, which comes right after the same
    verb; or right after a word of verb and object that begins with it (游泳游)."""
    if b - a != 1 or not _verb(words[a]):
        return False
    nxt, text = _at(words, b), words[a].text
    if not (_text(nxt) in ("得", "了") or _text(nxt) in COMPLEMENTS):
        return False
    prev = _at(words, a - 1)
    if a - 1 >= lo and _verb(prev) and len(prev.text) > len(text) and prev.text.startswith(text):
        return True
    j = a - 1
    while j >= lo and words[j].upos in ("NOUN", "PROPN", "PRON"):
        j -= 1
    return j < a - 1 and j >= lo and words[j].text == text


def pattern(words, a, b):
    """(codes, points) of the pattern formed by words[a:b] in its sentence, or None. Several codes
    when the meaning decides (洗得干净: can be washed clean, or was washed clean)."""
    lo, hi = clause(words, a, b)
    prev, nxt = _at(words, a - 1), _at(words, b)
    text = "".join(w.text for w in words[a:b])
    for rule in (_complement, _potential, _degree):
        found = rule(words, a, b, text)
        if found:
            return found
    if b - a == 1:                         # one token V得C or V不C, the potential form of the word VC
        for i in range(1, len(text) - 1):  # (听不懂 of 听懂, 买不到 of 买到; not 对不起, not 好不好)
            if text[i] in "得不" and text[i + 1:] in COMPLEMENTS and text[:i] + text[i + 1:] in WORDS \
                    and "VERB" in syllabus_classes(text[:i]) and text[:i] != text[i + 1:]:   # not 好不好
                virtual, k = _virtual(words, a, b, text[:i], text[i], text[i + 1:])
                virtual[k - 1].upos = "VERB"   # its first part is the verb, whatever the token's tag
                found = _potential(virtual, k, k + 1, text[i])
                if found:
                    return found
    if text == "得" and _is(prev, "VERB", "ADJ") and _is(nxt, "ADJ", "ADV", "VERB", "AUX") and \
            (prev.upos == "ADJ" or prev.text not in NOT_HEADS):   # 跑得快, 跑得很快, 高兴得跳起来
        return ["COMP:state"], ["2.51", "5.37"] if _is(prev, "VERB") else ["5.37"]
    if text == "个" and _verb(prev) and _text(nxt) in ("不", "没"):
        return ["COMP:state"], ["7-9.087"]
    if _repeated_verb(words, a, b, lo):
        return ["COMP:state"], ["3.59"]
    quantity = _quantity(words, a, b, lo, hi)
    if quantity:
        return ["COMP:quantity"], quantity
    redup = _redup(words, a, b)
    if redup:
        return ["REDUP"], redup
    return None


def _is_measure(w):
    return w is not None and (w.text in VERBAL_CLASSIFIERS or w.text in TIME_MEASURES or
                              getattr(w, "xpos", None) in CLASSIFIER_TAGS or w.text in ("多", "半", "个"))


def _quantity(words, a, b, lo, hi):
    """Points of a quantity complement: a number of times or a length of time after a verb (去过一次,
    学了两年, 等了半个多小时), or an amount after an adjective that is the predicate (大两岁,
    凉快一点儿). The quantity starts with a number (not 第, not a demonstrative: 这次, 每次), its
    verb is the nearest one before it with only aspect markers or an object between, and it ends
    the verb phrase: only the clause end, 了, 的, a sentence-final particle or a noun object may
    follow it, not a predicate (两年很长). 是 and 有 take no quantity complement."""
    q0, q1 = a, b
    while q0 > lo and words[q0 - 1].upos == "NUM":
        q0 -= 1
    while q1 < hi and (words[q1].upos == "NUM" or _is_measure(words[q1])):
        q1 += 1
    toks = [w.text for w in words[q0:q1]]
    if not all(w.upos == "NUM" or _is_measure(w) or w.text in SMALL_AMOUNTS for w in words[a:b]):
        return None
    single = q1 - q0 == 1 and toks[0] in SMALL_AMOUNTS | {"一下", "一下儿"}
    if not single and (words[q0].upos != "NUM" or toks[0].startswith("第") or q1 - q0 < 2):
        return None
    if _text(_at(words, q0 - 1)) == "第":
        return None
    after = _at(words, q1)
    if not (_ends(after) or _text(after) == "的" or (after is not None and after.upos in ("NOUN", "PROPN", "PRON"))):
        return None
    measures = [t for t in toks if t in VERBAL_CLASSIFIERS or t in TIME_MEASURES]
    j, has_object = q0 - 1, False
    while j >= lo and words[j].text in ASPECT_MARKERS:
        j -= 1
    while j >= lo and words[j].upos in ("NOUN", "PROPN", "PRON"):
        j, has_object = j - 1, True
    while j >= lo and words[j].text in ASPECT_MARKERS:
        j -= 1
    head = _at(words, j) if j >= lo else None
    object_after = after is not None and after.upos in ("NOUN", "PROPN", "PRON")
    if head is not None and _verb(head) and head.text not in NOT_HEADS:
        if measures and measures[-1] in VERBAL_CLASSIFIERS or single and toks[0] in ("一下", "一下儿"):
            return ["2.52", "3.50"] if has_object or object_after else ["2.52"]
        if measures and measures[-1] in TIME_MEASURES:
            return ["3.51", "3.52"]
    if head is not None and _is(head, "ADJ") and not has_object and q0 - 1 == j and _ends(after) and \
            not _verb(_at(words, j - 1)) and (single and toks[0] in SMALL_AMOUNTS or not single):
        return ["2.53"]
    return None


NUMERALS = set("一二两三四五六七八九十百千万几")


def _redup(words, a, b):
    """Points of a doubled verb, adjective or classifier (看看, 看一看, 高高兴兴, 个个), chosen by the
    word's class in the sentence (等等 -> 等 is not doubling), or of a doubled number and classifier
    (一排一排: 3.33)."""
    toks = [w.text for w in words[a:b]]
    prev, prev2, nxt, nxt2 = _at(words, a - 1), _at(words, a - 2), _at(words, a + 1), _at(words, a + 2)
    after, after2 = _at(words, b), _at(words, b + 1)
    if b - a == 2 and words[a].upos == "NUM" and _is_measure(words[a + 1]) and \
            ([_text(prev2), _text(prev)] == toks or [_text(after), _text(after2)] == toks):
        return ["3.33"]
    one = "".join(toks)                                    # 一排 as one word, or as 一 排
    if b - a == 1 and len(one) == 2 and one[0] in NUMERALS and "CLF" in syllabus_classes(one[1]) and \
            one in (_text(prev), _text(after), (_text(prev2) or "") + (_text(prev) or ""),
                    (_text(after) or "") + (_text(after2) or "")):
        return ["3.33"]
    if b - a == 2 and toks[0] in ("一", "了"):
        twin = _text(prev) == toks[1]
    elif b - a == 1:
        w = words[a]
        twin = w.text in (_text(prev), _text(after)) or \
            (_text(prev) in ("一", "了") and _text(prev2) == w.text) or \
            (_text(nxt) in ("一", "了") and _text(nxt2) == w.text)
    else:
        return None
    if not twin:
        return None
    w = words[a] if b - a == 1 else words[a + 1]
    form = "A" + toks[0] + "A" if b - a == 2 else "A一A" if "一" in (_text(prev), _text(nxt)) and \
        w.text not in (_text(prev), _text(after)) else "A了A" if "了" in (_text(prev), _text(nxt)) and \
        w.text not in (_text(prev), _text(after)) else "AA"
    return _doubling_points(form, [w])


# ---------------------------------------------------------------- word codes
def _counts(e, words, k):
    """Does words[k] count under entry e where the syllabus defines the use by position?"""
    if e.code == "CLF":
        return _after_number(words, k)
    if e.code == "NUM" and all(POINTS[p].title.startswith("概数表示法") for p in e.points):
        return any(_is(_at(words, j), "NUM") for j in (k - 1, k - 2))    # 十来个, 一年多, 三点左右
    if e.code == "LOC":
        lo, _ = clause(words, k, k + 1)
        return k > lo
    if e.use == "+":
        return bool(partner_points(words, k, e.code))
    if e.code == "SFP" and any(POINTS[p].title == "语气助词" for p in e.points):   # ends its clause
        nxt = _at(words, k + 1)
        final = nxt is None or nxt.text in CLAUSE_END or nxt.text in ENDING
        if words[k].text == "的":                          # 的2 after what it closes (我会去的, 是昨天来的);
            return final and _is(_at(words, k - 1), "VERB", "ADJ", "ADV", "AUX")   # 是我的 is 的1
        return final
    return True


def word_code(words, k):
    """(cls, codes, points) of words[k] as one word. Several codes: left open. When the tagger's
    tag allows none of the word's classes in the syllabus, all its entries are tried; those that
    fit give the class, which is left open ("?") if they differ."""
    w = words[k]
    cls = word_class(w)
    allowed = TAG_ALLOWS.get(w.upos, [])
    entries = [e for e in ENTRIES.get(w.text, []) if e.cls == cls]
    if cls not in allowed and getattr(w, "xpos", None) not in CLASSIFIER_TAGS:
        fit = [e for e in ENTRIES.get(w.text, []) if _counts(e, words, k)]
        if fit:                                   # the entries that fit decide the class
            entries = ENTRIES[w.text]
            classes = {e.cls for e in fit}
            cls = classes.pop() if len(classes) == 1 else "?"
    fits = [e for e in entries if _counts(e, words, k)]
    for code in FRAME_ORDER:                              # a partner decides the code first (比…还 is DEG)
        if any(e.code == code for e in entries) and partner_points(words, k, code):
            fits = [e for e in entries if e.code == code]
            return cls, [code], _entry_points(fits, words, k)
    known = syllabus_classes(w.text)
    if not fits and cls in CLASS_CODE and (cls != "CLF" or _after_number(words, k)) and (not known or cls in known):
        return cls, [CLASS_CODE[cls]], []                 # not for a class from the tag alone (去 tagged SCONJ)
    lo, _ = clause(words, k, k + 1)
    if w.text == "的" and "是" in [x.text for x in words[lo:k]]:   # 是…的: the 是 earlier in the clause decides
        shi_de = [e for e in fits if set(e.points) & SHI_DE]
        if shi_de:
            return cls, [shi_de[0].code], sorted(set(shi_de[0].points) & SHI_DE)
    codes = list(dict.fromkeys(e.code for e in fits))
    return cls, codes, _entry_points(fits, words, k)


def _entry_points(fits, words, k):
    """The points of the entries words[k] took: the word's own point, and the points of the
    constructions (把字句, 是…的, 一…也不) that the sentence shows (_shown). The word's own point is
    its word-class point (词类); a word the standard names in no word-class point has, as its
    own, the one point that names it, if there is only one (不如 2.58). When nothing in the
    sentence shows a construction, only the own point is given (把 3.27, not the six 把 points).
    When a frame's partner is found, the frame's points stand for the entry's other
    constructions (是…的, not 是字句)."""
    pts = []
    for e in fits:
        own = [p for p in e.points if POINTS[p].section.startswith("词类")] or \
            (list(e.points) if len(e.points) == 1 else [])
        if not own and not any(_testable(p, e, words, k) for p in e.points):
            own = list(e.points)       # only construction points, none with a test (叫, 让): all, as options
        found = partner_points(words, k, e.code)
        pts += own + (found or [p for p in e.points if p not in own and _shown(p, e, words, k)])
    return list(dict.fromkeys(pts))


def _question(words, k):
    """Is words[k] in a question: does its sentence end with a question mark?"""
    j = k
    while j < len(words) and words[j].text not in SENTENCE_END:
        j += 1
    return j < len(words) and words[j].text in ("？", "?")


def _a_not_a(words, k):
    """不 or 没 between a word and the same word (去不去, 好看不好看, 去没去)."""
    prev, nxt = _at(words, k - 1), _at(words, k + 1)
    return prev is not None and nxt is not None and (prev.text == nxt.text or nxt.text[:1] == prev.text[:1])


def _negations(words, k):
    lo, hi = clause(words, k, k + 1)
    return [j for j in range(lo, hi) if j != k and any(e.code == "NEG" for e in ENTRIES.get(words[j].text, []))]


# Points whose test is not a partner word: point -> test of words[k]
def _x_shi_x(words, k):
    """X是X in the clause before words[k] (好看是好看，就是有点儿贵)."""
    lo = clause(words, k, k + 1)[0]
    if lo == 0 or words[lo - 1].text in SENTENCE_END:
        return False
    a, b = clause(words, lo - 1, lo)
    return any(words[j].text == "是" and words[j - 1].text == words[j + 1].text for j in range(a + 1, b - 1))


CUES = {
    "1.48": _a_not_a,                                                    # 正反疑问: 去不去？
    "4.64": lambda words, k: bool(_negations(words, k)),                 # 双重否定: 不可能不参加
    "6.53": lambda words, k: any(words[j].text == words[k].text for j in _negations(words, k)),   # 不…不
    "2.56": lambda words, k: any(any(e.code == "LOC" for e in ENTRIES.get(x.text, []))      # 存现句: 桌子上放着
                                 for x in words[clause(words, k, k + 1)[0]:k]),
    "2.75": lambda words, k: _text(_at(words, k - 1)) in ("好", "可以", "行") and
                              clause(words, k - 1, k)[0] == k - 1,     # …，好吗？
    "3.68": _x_shi_x,                                                    # X是X，就是/不过
    "3.74": lambda words, k: not _question(words, k) and (words[k].text == "几" or
                              _is(_at(words, k + 1), "NUM")),         # 概数: 几本书, 大概两千块
    "1.36": lambda words, k: not _is(_at(words, k + 1), "VERB", "ADJ", "ADV", "AUX"),   # 是字句
    "3.77": lambda words, k: _is(_at(words, k + 1), "VERB", "ADJ", "ADV", "AUX"),       # 用"是"强调
}


def _one_sided(point, e, words, k):
    """Is point a complex-sentence point (复句) that names the linking word alone, with no partner
    (…，并且…; 为了…，…; …，否则…)? Not 3.68, which has its own test (X是X)."""
    return "复句" in POINTS[point].section and point not in CUES and \
        not any(point in f.points for f in FRAMES.get((words[k].text, e.code), []))


def _testable(point, e, words, k):
    """Has the construction point a formal test: a partner word, a test of its own, a question,
    or a second clause for a one-sided linking word?"""
    return any(point in f.points for f in FRAMES.get((words[k].text, e.code), [])) or point in CUES or \
        POINTS[point].section.startswith("提问的方法") or "反问" in POINTS[point].title or \
        _one_sided(point, e, words, k)


def _two_clauses(words, k):
    """Does the sentence of words[k] have more than one clause?"""
    return clause(words, k, k + 1) != _span(words, k, k + 1, SENTENCE_END)


def _shown(point, e, words, k):
    """Does the sentence show the construction point of entry e that words[k] took? A point of a
    frame or a format with a partner (虽然…可是, 在…中, 一…也不) only when its partner is there
    (checked by partner_points, so not here); a point with a test of its own (CUES) when the test
    holds; a way to ask (提问的方法) or a rhetorical question (反问) when the sentence is a
    question. Any other construction point is not shown by the sentence, so it is not given."""
    if any(point in f.points for f in FRAMES.get((words[k].text, e.code), [])):
        return False
    if point in CUES:
        return CUES[point](words, k)
    if POINTS[point].section.startswith("提问的方法") or "反问" in POINTS[point].title:
        return _question(words, k)
    if _one_sided(point, e, words, k):
        return _two_clauses(words, k)
    return False


def inside(old, new):
    """The part in which two sides of a replacement differ, when they share a beginning or
    an end: (shared beginning, old part, new part), or None."""
    i = 0
    while i < min(len(old), len(new)) and old[i] == new[i]:
        i += 1
    j = 0
    while j < min(len(old), len(new)) - i and old[-1 - j] == new[-1 - j]:
        j += 1
    if i == 0 and j == 0:
        return None
    return old[:i], old[i:len(old) - j], new[i:len(new) - j]


def _doubled(text):
    """The doubled form of a text written as one word ("AA", "A一A", "A了A", "AABB", "ABAB"), or None."""
    n = len(text)
    if n == 2 and text[0] == text[1]:
        return "AA"
    if n == 3 and text[0] == text[2] and text[1] in "一了":
        return "A" + text[1] + "A"
    if n == 4 and text[0] == text[1] and text[2] == text[3]:
        return "AABB"
    if n == 4 and text[:2] == text[2:]:
        return "ABAB"
    return None


# The doubled forms of each class (2.04, 2.08, 3.11)
DOUBLED_FORMS = {"VERB": ("2.04", {"AA", "A一A", "A了A", "ABAB"}), "ADJ": ("2.08", {"AA", "AABB"}),
                 "CLF": ("3.11", {"AA"})}


def _doubling_points(form, toks):
    """The point of a doubled form, chosen by the classes its words can have in the sentence: of
    the classes their tag allows, those the syllabus gives the word (天 -> 天天, tagged as a noun,
    is a doubled classifier; 等等 -> 等, tagged as a noun or particle, is not doubling)."""
    for t in toks:
        if any(e.code == "MOD" for e in ENTRIES.get(t.text, [])):
            continue                                       # modal verbs are not doubled (会会, 能能)
        allowed = TAG_ALLOWS.get(t.upos, []) + (["CLF"] if getattr(t, "xpos", None) in CLASSIFIER_TAGS else [])
        known = syllabus_classes(t.text) or syllabus_classes(t.text[:1])
        for c in [c for c in allowed if c in known] if known else allowed[:1]:
            point, forms = DOUBLED_FORMS.get(c, (None, ()))
            if form in forms:
                return [point]
    return None


def _base_of_doubled(old, new):
    """Is old the base of the doubled form new (看 -> 看看), or another doubled form of it?"""
    base = new[0] if len(new) in (2, 3) else new[0] + new[2] if new[0] == new[1] else new[:2]
    return old == base or (_doubled(old) is not None and old[0] == new[0])


def _taught_as_word(form, toks):
    """Is the form a word of the vocabulary list, used as that word here? Not when the tagger
    reads it as one token whose tag allows none of the word's classes (就是 tagged AUX, as 就 +
    是, though the vocabulary lists the conjunction 就是)."""
    entries = VOCABULARY.get(form)
    if not entries:
        return False
    classes = [c for v in entries for c in v.classes]
    if len(toks) != 1 or not classes:
        return True
    w = toks[0]
    return any(c in TAG_ALLOWS.get(w.upos, []) for c in classes) or \
        (getattr(w, "xpos", None) in CLASSIFIER_TAGS and "CLF" in classes)


# The UD tag that stands for each syllabus class (for the parts of a word read inside)
CLASS_TAG = {"NOUN": "NOUN", "VERB": "VERB", "ADJ": "ADJ", "ADV": "ADV", "PREP": "ADP", "CONJ": "CCONJ",
             "PART": "PART", "PRON": "PRON", "NUM": "NUM", "CLF": "NOUN", "INTJ": "INTJ", "ONOM": "INTJ",
             "AFFIX": "PART"}


def _piece(text, w):
    """A part of the word w as a word of its own: with w's tag if the syllabus allows that tag for
    the part (or does not know the part), else the tag of the part's first class (写 of 写好 stays
    a verb; 都 of 都会, tagged as a verb, is an adverb)."""
    classes = syllabus_classes(text)
    allowed = TAG_ALLOWS.get(w.upos, [])
    upos = w.upos if not classes or any(c in allowed for c in classes) else CLASS_TAG.get(classes[0], "X")
    return SimpleNamespace(text=text, upos=upos, xpos=None)


def _virtual(words, a, b, start, part, end):
    """The sentence with words[a:b] given as its parts (start, the changed part, end), each a word
    (_piece); and the index of the changed part. A changed part that the syllabus lists as a
    classifier, after a number or a demonstrative, is read as a classifier."""
    first, last = words[a], words[b - 1]
    pieces = ([_piece(start, first)] if start else []) + [_piece(part, last if end == "" else first)] + \
        ([_piece(end, last)] if end else [])
    out, k = list(words[:a]) + pieces + list(words[b:]), a + (1 if start else 0)
    if "CLF" in syllabus_classes(part) and _after_number(out, k):
        out[k].xpos = "NNB"                      # a classifier after its number (一条 -> 一道)
    return out, k


def inside_code(edit):
    """(cls, codes, points) of a replacement read inside, or None. A replacement is read inside when
    its longer side is not a word of the vocabulary list used as that word (the syllabus does not
    teach it as one word) and its two sides differ in one part. The changed part is then
    read as a word of its sentence:
      - a doubled form of the other side's word (看 -> 看看, 看看 -> 看一看, 看看 -> 看): REDUP;
      - a pattern of the grammar list (写完 -> 写好: COMP:result; 听不懂 -> 听得懂:
        COMP:potential; 累很 -> 累得很: COMP:degree);
      - a word the syllabus names, when the rest is a whole word on the other side (不想 -> 想,
        是 -> 就是), or, for a form not on the vocabulary list, itself a word of the word list
        (不能 -> 不会; 这种 -> 这个): its codes."""
    old = "".join(w.text for w in edit.o_toks)
    new = "".join(w.text for w in edit.c_toks)
    parts = inside(old, new)
    if not parts:
        return None
    longer, toks = (new, edit.c_toks) if len(new) >= len(old) else (old, edit.o_toks)
    if _taught_as_word(longer, toks):
        return None
    start, o_part, n_part = parts
    for base, twin in ((old, new), (new, old)):      # 看 -> 看看, or 看看 -> 看
        form = _doubled(twin)
        if form and _base_of_doubled(base, twin):
            doubled = _doubling_points(form, list(edit.o_toks) + list(edit.c_toks))
            if not doubled:
                break
            return word_class(toks[0]) if len(toks) == 1 else "X", ["REDUP"], doubled
    part = n_part or o_part
    if not part:
        return None
    if n_part:
        words, a, b, end = edit.T_words, edit.c_start, edit.c_end, new[len(start) + len(part):]
    else:
        words, a, b, end = edit.S_words, edit.o_start, edit.o_end, old[len(start) + len(part):]
    virtual, k = _virtual(words, a, b, start, part, end)
    found = pattern(virtual, k, k + 1)
    if found and found[0] != ["REDUP"]:          # doubling is read from the two sides above (画画 is not 画 doubled)
        return (word_class(virtual[k]),) + tuple(found)
    rest = start + end
    whole = rest in {w.text for w in edit.o_toks} | {w.text for w in edit.c_toks}
    if not syllabus_classes(part) or not whole and (rest not in ENTRIES or VOCABULARY.get(longer)):
        return None                              # 电光 -> 电能; 不但 -> 不仅 (both words) stays whole
    cls, codes, points = word_code(virtual, k)
    return (cls, codes, points) if codes else None


# ---------------------------------------------------------------- one edit
QUANTITY_PHRASE = "1.23"                                  # 数量短语


def _quantity_phrase(words, a, b):
    """(cls, codes, points) of a quantity phrase words[a:b], or None: numerals or a demonstrative
    followed by a classifier (一个, 这本, 十多个), as several words or one. It is coded by its
    classifier: CLASS=CLF, the classifier's code (CLF) and points, and point 1.23 (数量短语).
    这个 and 那个 have no rule of their own: the standard's demonstrative pronouns (1.06) do
    not include them, so they are quantity phrases too. A form the grammar word list names
    itself (这些, 那些) keeps its own code."""
    def opener(text):
        return all(ch in NUMERALS for ch in text) or text in DEMONSTRATIVES
    if "".join(w.text for w in words[a:b]) in ENTRIES:   # a word the grammar list names (这些: 1.06)
        return None
    if b - a >= 2:
        if not all(w.upos == "NUM" or opener(w.text) for w in words[a:b - 1]) or \
                "CLF" not in syllabus_classes(words[b - 1].text):
            return None
        virtual, k = list(words), b - 1
        virtual[k] = SimpleNamespace(text=words[k].text, upos=words[k].upos, xpos="NNB")
    elif b - a == 1:
        text = words[a].text
        if len(text) < 2 or not opener(text[:-1]) or "CLF" not in syllabus_classes(text[-1]):
            return None
        virtual, k = _virtual(words, a, b, text[:-1], text[-1], "")
        virtual[k].xpos = "NNB"
    else:
        return None
    _, codes, points = word_code(virtual, k)
    return "CLF", codes or ["CLF"], list(points) + [QUANTITY_PHRASE]


def read(edit):
    """The grammar layer's reading of an edit: its class, its codes (several when the meaning
    decides), the grammar points the deciding form names, and the word the class belongs to
    (None when the edit was read inside or holds several words). None for a written-form edit."""
    if ":ORTH:" in edit.type:
        return None
    o, c = list(edit.o_toks), list(edit.c_toks)
    op = "R" if o and c else "M" if c else "U"
    move = getattr(edit, "label_span", None)
    if move:
        words, (a, b) = edit.T_words, move
    elif op == "U":
        words, a, b = edit.S_words, edit.o_start, edit.o_end
    else:
        words, a, b = edit.T_words, edit.c_start, edit.c_end
    found = pattern(words, a, b)
    quantity = _quantity_phrase(words, a, b) if not found and not move else None
    inner = inside_code(edit) if op == "R" and not found and not quantity else None
    cls, codes, points = ("X" if b - a > 1 else word_class(words[a])), [], []
    if found:
        codes, points = found
    elif quantity:
        cls, codes, points = quantity
    elif inner:
        cls, codes, points = inner
    elif b - a == 1 or move:
        cls_k, codes, points = word_code(words, a)
        if b - a == 1:
            cls = cls_k
    coded = words[a] if b - a == 1 and not inner else None     # for a deletion, the learner's word
    return SimpleNamespace(cls=cls, codes=list(codes), points=list(points), coded=coded)


def annotate(edit):
    """Add the layer-3 fields (CLASS, CODE) to edit.comment, and keep the reading on the edit."""
    edit.reading = reading = read(edit)
    if reading is None:
        return edit
    fields = [] if edit.comment == "-NONE-" else [edit.comment]
    fields.append(f"CLASS={reading.cls}")
    if len(reading.codes) > 1:
        fields += ["CODE=?", "OPTIONS=" + ",".join(reading.codes)]
    else:
        fields.append(f"CODE={reading.codes[0] if reading.codes else 'none'}")
    edit.comment = ";".join(fields)
    return edit
