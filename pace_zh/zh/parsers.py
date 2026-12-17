"""Word division and tags from Stanza (the default) or LTP.

The module reads each sentence as a list of words, each with its text, a UD tag (upos) and the
tool's own tag (xpos). Stanza gives these directly. LTP 4.2 (the tool ChERRANT
uses; by default its Base1 model, the most accurate in LTP's own tests) gives words with tags
of the 863 tag set, converted here to UD (direction nouns such as 上, 里 and 最后 become NOUN,
as the guideline classes them). Classifiers are read from the tool's own tag (Stanza: NNB;
LTP: q).

    import pace_zh
    from pace_zh.zh.parsers import LTPParser
    annotator = pace_zh.load("zh", nlp=LTPParser())     # LTPParser("LTP/small") is faster
"""
import re
from types import SimpleNamespace

# Stanza 1.15's Chinese models: the word-division model that also reads a character language
# model (Stanza's "accurate" choice; better than the default one on the UD test set) and the
# transformer tagger (ELECTRA-large; {"pos": "gsdsimp_charlm"} is about ten times faster)
STANZA_MODELS = {"tokenize": "gsdsimp_charlm", "pos": "gsdsimp_electra-large"}

CLASSIFIER_TAGS = {"NNB", "q"}

# The 863 tag set as UD tags
LTP_TO_UD = {
    "n": "NOUN", "nl": "NOUN", "nt": "NOUN", "j": "NOUN",          # nouns, place, time, abbreviations
    "nh": "PROPN", "ni": "PROPN", "ns": "PROPN", "nz": "PROPN",    # names
    "nd": "NOUN",                                                  # direction nouns (上, 里, 最后, 面前)
    "q": "NOUN",                                                   # classifiers
    "v": "VERB", "a": "ADJ", "b": "ADJ", "z": "ADJ",               # verbs, adjectives, 区别词, 状态词
    "d": "ADV", "p": "ADP", "c": "CCONJ", "u": "PART", "k": "PART",
    "m": "NUM", "r": "PRON", "e": "INTJ", "o": "INTJ",
    "wp": "PUNCT", "i": "X", "ws": "X", "h": "X", "g": "X", "x": "X",
}
_MAX = 500                 # characters per piece (LTP reads at most 512 tokens)


def _word(text, tag):
    """A word with the fields jp-errant reads (no lemma, as with Stanza without a lemmatizer)."""
    upos = LTP_TO_UD.get(tag, "X")
    return SimpleNamespace(text=text, upos=upos, pos=upos, xpos=tag, lemma=None)


class _Document:
    """The parts of a Stanza Document that jp-errant reads."""

    def __init__(self, sentences, text):
        self.sentences = [SimpleNamespace(words=words) for words in sentences]
        self.text = text

    def iter_words(self):
        return (w for s in self.sentences for w in s.words)


class StanzaParser:
    """Stanza with one tagger in memory: words from Stanza's word-division model, tags from its
    tagger on those words (the same result as one Stanza pipeline). Called like LTPParser.
    models: Stanza packages to use in place of STANZA_MODELS, e.g. {"pos": "gsdsimp_electra-large"};
    kw: passed to stanza.Pipeline."""

    def __init__(self, models=None, **kw):
        import stanza
        self.stanza = stanza
        models = dict(STANZA_MODELS, **(models or {}))
        self.split = stanza.Pipeline("zh", package=None, processors={"tokenize": models["tokenize"]}, **kw)
        self.tag = stanza.Pipeline("zh", package=None, processors=models, tokenize_pretokenized=True, **kw)

    def batch(self, texts):
        """Documents for a list of texts, processed together."""
        divided = self.split([self.stanza.Document([], text=t) for t in texts])
        sentences = [[w.text for w in s.words] for d in divided for s in d.sentences]
        tagged = iter(self.tag(sentences).sentences if sentences else [])
        return [_Document([next(tagged).words for _ in d.sentences], t) for t, d in zip(texts, divided)]

    def __call__(self, text):
        if isinstance(text, str):
            return self.batch([text])[0]
        return _Document([s.words for s in self.tag(text).sentences], "".join(w for words in text for w in words))


class LTPParser:
    """Call with a text (divided into words and tagged) or with a list of sentences, each a list
    of words (tagged as given), like a Stanza pipeline with or without tokenize_pretokenized."""

    def __init__(self, model="LTP/base1"):
        from ltp import LTP, StnSplit
        self.ltp, self.split = LTP(model), StnSplit()

    def _pieces(self, text):
        """Sentences of the text, each at most _MAX characters (cut at clause marks if longer)."""
        out = []
        for sent in self.split.split(text):
            while len(sent) > _MAX:
                cut = max((m.end() for m in re.finditer(r"[，；：,;:]", sent[:_MAX])), default=_MAX)
                out.append(sent[:cut])
                sent = sent[cut:]
            out.append(sent)
        return [p for p in out if p.strip()]

    def batch(self, texts):
        """Documents for a list of texts, processed together."""
        pieces = [self._pieces(t) for t in texts]
        flat = [p for ps in pieces for p in ps]
        cws, pos = [], []
        for k in range(0, len(flat), 64):
            result = self.ltp.pipeline(flat[k:k + 64], tasks=["cws", "pos"])
            cws, pos = cws + result.cws, pos + result.pos
        tagged = iter(zip(cws, pos))
        docs = []
        for text, ps in zip(texts, pieces):
            sentences = []
            for _ in ps:
                words, tags = next(tagged)
                sentences.append([_word(w.strip(), t) for w, t in zip(words, tags) if w.strip()])
            got = "".join(w.text for s in sentences for w in s)
            if got != re.sub(r"\s", "", text):
                raise ValueError(f"LTP changed the text: {text!r} -> {got!r}")
            docs.append(_Document(sentences, text))
        return docs

    def _tag(self, words):
        """Tags for given words: one sentence at a time, because LTP 4.2 mis-tags the last word
        of a shorter sentence when sentences of different lengths are tagged together; a long
        sentence in parts of at most _MAX characters."""
        tags, part, size = [], [], 0
        for k, w in enumerate(words + [None]):
            if w is None or (size + len(w) > _MAX and part):
                tags += self.ltp.pipeline(part, tasks=["pos"]).pos if part else []
                part, size = [], 0
            if w is not None:
                part.append(w)
                size += len(w)
        assert len(tags) == len(words)
        return tags

    def __call__(self, text):
        if isinstance(text, str):
            return self.batch([text])[0]
        sentences = [[_word(w, t) for w, t in zip(words, self._tag(list(words)))] for words in text]
        return _Document(sentences, "".join(w for words in text for w in words))


class TagCache:
    """A parser (StanzaParser or LTPParser) whose results are kept in a file, so that later runs
    on the same sentences skip the tagger. The file holds one JSON line per call: the tagger's
    name, the input (a text, or sentences of given words) and the words with their tags. A rerun
    after a change to the rules then gives the same output much faster. Delete the file after
    changing the tagger or the word division.

        nlp = TagCache(StanzaParser, "tags.jsonl", "stanza:gsdsimp_charlm+gsdsimp_electra-large")

    nlp: the parser, or a function that makes it; a function is called only when a sentence is not
    in the file, so a run with every sentence in the file does not load the tagger at all.
    """

    def __init__(self, nlp, path, name):
        import json
        self._nlp, self.path, self.name, self.json = nlp, path, name, json
        self.memo = {}
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    r = json.loads(line)
                    if r["tagger"] == name:
                        self.memo[(r["kind"], r["input"])] = (r["sentences"], r["text"])
        except FileNotFoundError:
            pass
        self.out = open(path, "a", encoding="utf-8")
        self.hits = self.misses = 0

    @property
    def nlp(self):
        if not hasattr(self._nlp, "batch"):
            self._nlp = self._nlp()
        return self._nlp

    def _keep(self, kind, key, doc):
        sentences = [[[w.text, w.upos, getattr(w, "xpos", None), getattr(w, "lemma", None)] for w in s.words]
                     for s in doc.sentences]
        self.memo[(kind, key)] = (sentences, doc.text)
        self.out.write(self.json.dumps({"tagger": self.name, "kind": kind, "input": key, "sentences": sentences,
                                        "text": doc.text}, ensure_ascii=False) + "\n")
        self.out.flush()

    def _doc(self, kind, key):
        sentences, text = self.memo[(kind, key)]
        return _Document([[SimpleNamespace(text=t, upos=u, pos=u, xpos=x, lemma=l) for t, u, x, l in s]
                          for s in sentences], text)

    def batch(self, texts):
        new = [t for t in dict.fromkeys(texts) if ("text", t) not in self.memo]
        self.hits += len(texts) - len(new)
        self.misses += len(new)
        for t, doc in zip(new, self.nlp.batch(new) if new else []):
            self._keep("text", t, doc)
        return [self._doc("text", t) for t in texts]

    def __call__(self, text):
        if isinstance(text, str):
            return self.batch([text])[0]
        key = "\n".join("\t".join(words) for words in text)
        if ("words", key) in self.memo:
            self.hits += 1
        else:
            self.misses += 1
            self._keep("words", key, self.nlp(text))
        return self._doc("words", key)
