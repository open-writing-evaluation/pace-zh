"""Further measures for the case study.
A  F0.5 of one annotator's minimal correction against the other annotators' (each sentence weighs 1),
   and of the most frequent correction, split by whether another annotator gave the same correction.
B  coded edits per 1,000 sentences by grammar family and operation (human corrections weighted).
C  new words at level 7-9: share, count per 1,000 sentences, model minus annotator with paired
   95% bootstrap intervals over sentences.
D  the level 7-9 words that GPT-6.1 Sol brings in, and how many annotators of that sentence use them.
Run from the case-study folder: python scripts/extra.py HUMAN_M2 HUMAN_META"""
import sys, json, collections, re
import numpy as np
H_M2, H_META = sys.argv[1:3]
sys.path.insert(0, "scripts"); sys.argv = sys.argv[:1] + ["/tmp/f05_unused"] * 5
import case_study as cs
meta = [json.loads(l) for l in open(H_META, encoding="utf-8")]
human = cs.read_m2(H_M2); llm = cs.read_m2("runs/llm_minimal.m2"); N = len(meta)
srcs = ["".join(t) for t, _ in human]
empty = {(o, m, i) for o, m, i in (l.split() for l in open("data/llm_empty.tsv"))}
eset = lambda eds: {(e["cs"], e["ce"], e["cor"]) for e in eds}
def prf(t):
    tp, fp, fn = t; p = tp / (tp + fp) if tp + fp else 1; r = tp / (tp + fn) if tp + fn else 1
    return 100 * p, 100 * r, 100 * (1.25 * p * r / (0.25 * p + r) if p + r else 0)
def best(hyp, refs):
    b = None
    for ref in refs:
        tp = len(hyp & ref); fp = len(hyp - ref); fn = len(ref - hyp)
        if b is None or (tp, -(fp + fn)) > b[0]: b = ((tp, -(fp + fn)), (tp, fp, fn))
    return np.array(b[1], float)
rng = np.random.default_rng(2026)
# A
rows = []; split = {1: np.zeros(3), 2: np.zeros(3)}; nsplit = collections.Counter()
for k in range(N):
    refs = meta[k]["refs"]; mins = {i: r["minimal"] for i, r in enumerate(refs) if r["minimal"]}
    tot = sum(mins.values())
    if tot < 2: continue
    sets = {i: eset(human[k][1].get(i, [])) for i in mins}
    v = np.zeros(3)
    for b in mins:
        others = [sets[i] for i in mins if mins[i] - (i == b) > 0]
        v += best(sets[b], others) * mins[b] / tot
    rows.append(v)
    b = max(mins, key=lambda i: (mins[i], -i))
    g = 1 if mins[b] == 1 else 2
    split[g] += best(sets[b], [sets[i] for i in mins if mins[i] - (i == b) > 0]); nsplit[g] += 1
a = np.array(rows); idx = rng.integers(0, len(a), (1000, len(a)))
lo, hi = np.percentile([prf(s)[2] for s in a[idx].sum(1)], [2.5, 97.5])
print("A  one annotator vs the others: sentences %d  P %.1f R %.1f F0.5 %.1f [%.1f, %.1f]" % (len(a), *prf(a.sum(0)), lo, hi))
print("   most frequent correction given by one annotator: %d sentences F0.5 %.1f; by two or more: %d sentences F0.5 %.1f"
      % (nsplit[1], prf(split[1])[2], nsplit[2], prf(split[2])[2]))
# B
def ops(edits):
    c = collections.Counter()
    for e in edits:
        t, f = e["type"], e["f"]
        if ":ORTH:" in t or "FROM" in f: continue
        code = f.get("CODE")
        if code and code not in ("none", "?"):
            fam = cs.family(code); op = "move" if "WO" in f else {"M": "ins", "U": "del", "R": "rep"}[t[0]]
            c[(fam, op)] += 1
            if fam == "STR" and op == "del": c[("STR", "del_de")] += e.get("orig") == "的"
        c["edits"] += "TO" not in f
    return c
H = collections.Counter()
for k in range(N):
    refs = meta[k]["refs"]; tot = sum(r["minimal"] for r in refs)
    for i, r in enumerate(refs):
        if r["minimal"]:
            for key, v in ops(human[k][1].get(i, [])).items(): H[key] += v * r["minimal"] / tot
M = {m: sum((ops(llm[k][1].get(j, [])) for k in range(N)), collections.Counter()) for j, m in enumerate(cs.MODELS)}
print("B  per 1,000 sentences (human weighted) | " + " ".join(cs.MODELS))
for key in [("STR", "del"), ("STR", "del_de"), ("STR", "ins"), ("ASP", "ins"), ("ASP", "del"), ("PRON", "ins"), ("PRON", "del"),
            ("MOD", "ins"), ("MOD", "del"), ("LINK", "ins"), ("LINK", "del"), "edits"]:
    print("   %-16s %6.1f | " % (key, H[key]) + " ".join("%5d" % M[m][key] for m in cs.MODELS))
wo = collections.Counter()
for k in range(N):
    refs = meta[k]["refs"]; tot = sum(r["minimal"] for r in refs)
    for i, r in enumerate(refs):
        if r["minimal"]:
            for e in human[k][1].get(i, []):
                if e["type"] == "M:PRON" and e["cor"] == "我": wo["H"] += r["minimal"] / tot
    for j, m in enumerate(cs.MODELS):
        wo[m] += sum(e["type"] == "M:PRON" and e["cor"] == "我" for e in llm[k][1].get(j, []))
print("   我 inserted per 1,000:", {k: round(v, 1) for k, v in wo.items()})
# C
def l79(edits):
    n = x = 0
    for e in edits:
        t, f = e["type"], e["f"]
        if ":ORTH:" in t or "FROM" in f or "WO" in f: continue
        b = f.get("VLEVEL_COR", "")
        for y in (re.split("[,+]", b) if b else []):
            if y in cs.RANK: n += 1; x += y == "7-9"
    return n, x
Hc = np.array([sum((np.array(l79(human[k][1].get(i, []))) * r["minimal"] / sum(q["minimal"] for q in meta[k]["refs"])
                    for i, r in enumerate(meta[k]["refs"]) if r["minimal"]), np.zeros(2)) for k in range(N)])
idx = rng.integers(0, N, (2000, N))
print("C  level 7-9 new words: annotator share %.2f, per 1,000 sentences %.0f" % (100 * Hc[:, 1].sum() / Hc[:, 0].sum(), Hc[:, 1].sum()))
for j, m in enumerate(cs.MODELS):
    Mc = np.array([l79(llm[k][1].get(j, [])) for k in range(N)], float)
    d = [100 * (Mc[ix, 1].sum() / Mc[ix, 0].sum() - Hc[ix, 1].sum() / Hc[ix, 0].sum()) for ix in idx]
    dc = [Mc[ix, 1].sum() - Hc[ix, 1].sum() for ix in idx]
    print("   %-9s share %.2f  per 1,000 %.0f  diff %+.2f [%.2f, %.2f]  count diff per 1,000 %+.0f [%.0f, %.0f]" % (
        m, 100 * Mc[:, 1].sum() / Mc[:, 0].sum(), Mc[:, 1].sum(), 100 * (Mc[:, 1].sum() / Mc[:, 0].sum() - Hc[:, 1].sum() / Hc[:, 0].sum()),
        *np.percentile(d, [2.5, 97.5]), Mc[:, 1].sum() - Hc[:, 1].sum(), *np.percentile(dc, [2.5, 97.5])))
# D
g = cs.MODELS.index("gpt"); words = collections.Counter(); used = collections.Counter()
for k in range(N):
    hum = collections.Counter()
    for i, r in enumerate(meta[k]["refs"]):
        if r["minimal"]:
            for e in human[k][1].get(i, []): hum[e["cor"]] += r["minimal"]
    for e in llm[k][1].get(g, []):
        f = e["f"]
        if ":ORTH:" in e["type"] or "FROM" in f or "WO" in f: continue
        if f.get("VLEVEL_COR") == "7-9":
            words[(e.get("orig"), e["cor"])] += 1; used[(e.get("orig"), e["cor"])] += hum[e["cor"]]
print("D  GPT level 7-9 single words (orig -> new: times, annotators using the new word):")
print("   " + "; ".join("%s->%s %d/%d" % (o, n, c, used[(o, n)]) for (o, n), c in words.most_common(60)))
