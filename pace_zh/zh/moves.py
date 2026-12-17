"""Moves: a deletion and an insertion of the same words in one sentence.

  1. Words deleted in one place and inserted in another in the same form are linked in the M2
     comment field (WO=w1;TO=<position> on the deletion, WO=w1;FROM=<start>:<end> on the
     insertion, in learner token positions). Moved blocks are found first, longest first and
     then nearest first, among the changed words of different stretches, by their characters
     (so a block divided differently on the two sides still matches); a moved block stays one
     edit. A single word moves only within its clause in the learner sentence (learners often
     leave out commas that the correction adds); a block of several words may move anywhere in
     the sentence. Words that change while they move are not linked, and neither is
     punctuation.
  2. When two neighbouring parts trade places (A B -> B A), one of them is shown as moved:
       a. the part that is, or begins with, a function word, if only one part does;
       b. otherwise the part with fewer words (single characters that together form a
          dictionary word count as one);
       c. if both have as many words, the later part, moved forward.
"""
from pace_zh.zh.words import CLAUSE_END, _join_singles, is_punct, regions


def _n_words(part):
    """Words in a part, counting single characters that form a dictionary word as one."""
    return len(_join_singles(list(part)))


def _swap(S, T, pairs, function):
    """One neighbouring swap whose moved part must change by rule 2, applied to the unchanged
    pairs; None if there is none. function(k): whether S[k] is a function word."""
    regs = regions(S, T, pairs)
    t_of = dict(pairs)
    for k0, k1, m0, m1 in regs:
        if m0 != m1:
            continue
        for a0, a1, c0, c1 in regs:
            words = [m for m in range(c0, c1) if not is_punct(T[m])]     # leaving out added punctuation
            if a0 != a1 or S[k0:k1] != [T[m] for m in words]:
                continue
            if k1 <= a0:            # D X, with the insertion after X
                x = list(range(k1, a0))
                ok = x and all(k in t_of for k in x) and [t_of[k] for k in x] == list(range(m0, c0))
                first, second, d_first = list(range(k0, k1)), x, True
            elif a0 <= k0:          # X D, with the insertion before X
                x = list(range(a0, k0))
                ok = x and all(k in t_of for k in x) and [t_of[k] for k in x] == list(range(c1, m0))
                first, second, d_first = x, list(range(k0, k1)), False
            else:
                continue
            if not ok:
                continue
            begins = [function(p[0]) for p in (first, second)]
            n_first, n_second = (_n_words([S[k] for k in p]) for p in (first, second))
            if begins[0] != begins[1]:
                moved_second = begins[1]
            elif n_first != n_second:
                moved_second = n_second < n_first
            else:
                moved_second = True
            if moved_second == d_first:          # X is the part to show as moved
                return sorted([p for p in pairs if p[0] not in x] + list(zip(range(k0, k1), words)))
    return None


def apply_swaps(S, T, pairs, function=lambda k: False):
    """The unchanged pairs after rule 2. function(k): whether S[k] is a function word."""
    for _ in range(len(S) + 1):
        new = _swap(S, T, pairs, function)
        if new is None:
            return pairs
        pairs = new
    return pairs


def find_moves(S, T, regs):
    """Moved blocks as (l0, l1, c0, c1) token spans: the same characters, changed on both sides,
    in different stretches, ending at word boundaries on both sides (心满意足 against 心|满意|足);
    longest first, then nearest first. A single word does not move across a clause mark of the
    learner sentence that lies between the deleted word and the stretch it moves into."""
    keep = regs
    l_reg = {k: n for n, (k0, k1, _, _) in enumerate(keep) for k in range(k0, k1)}
    c_reg = {m: n for n, (_, _, m0, m1) in enumerate(keep) for m in range(m0, m1)}
    used_l, used_c, out = set(), set(), []

    def match(i, j):
        """Longest common block from S[i] and T[j]: (characters, l_end, c_end) or None."""
        best, a, b, sa, sb = None, i, j, "", ""
        while True:
            if len(sa) <= len(sb):
                if a not in l_reg or l_reg[a] != l_reg[i] or a in used_l or is_punct(S[a]):
                    break
                sa, a = sa + S[a], a + 1
            else:
                if b not in c_reg or c_reg[b] != c_reg[j] or b in used_c or is_punct(T[b]):
                    break
                sb, b = sb + T[b], b + 1
            if not (sa.startswith(sb) or sb.startswith(sa)):
                break
            if sa == sb:
                best = (len(sa), a, b)
        return best
    while True:
        best = None
        for i in l_reg:
            for j in c_reg:
                if i in used_l or j in used_c or l_reg[i] == c_reg[j] or S[i][0] != T[j][0]:
                    continue
                m = match(i, j)
                if m:
                    p0, p1 = keep[c_reg[j]][:2]            # the insertion's stretch, in the learner sentence
                    between = S[m[1]:p0] if p0 >= m[1] else S[p1:i]
                    if _n_words(S[i:m[1]]) == 1 and any(w in CLAUSE_END for w in between):
                        continue
                    key = (m[0], -abs(i - keep[c_reg[j]][0]))
                    if best is None or key > best[0]:
                        best = (key, i, m[1], j, m[2])
        if best is None:
            return sorted(out)
        _, i, a, j, b = best
        out.append((i, a, j, b))
        used_l.update(range(i, a))
        used_c.update(range(j, b))
