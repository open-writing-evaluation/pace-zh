"""Run ChERRANT (written for ltp 4.1) with ltp 4.2: the same seg/pos calls on the LTP small model."""
from ltp import LTP as _LTP


class LTP:
    def __init__(self, *a, **k):
        self.m = _LTP("LTP/small")
        self.words = []

    def add_words(self, words, max_window=None):
        self.words += words
        self.m.add_words(words)

    def seg(self, inputs, is_preseged=False):
        out = self.m.pipeline(inputs, tasks=["cws", "pos"])
        return out.cws, out.pos

    def pos(self, hidden):
        return hidden
