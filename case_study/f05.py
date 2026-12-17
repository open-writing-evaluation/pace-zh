"""Edit-level F0.5 of each model against the human corrections of YACLC validation.
Edits come from the toolkit (layer 1): an edit is (char start, char end, new text).
Per sentence the reference (one distinct human correction of the same kind) giving the
most true positives, then fewest false positives + false negatives, is chosen (as in ERRANT).
Precision/recall/F0.5 are over all sentences; 95% bootstrap intervals over sentences."""
import sys, json, collections
import numpy as np
sys.path.insert(0, "scripts")
sys.argv = sys.argv[:1] + sys.argv[1:] + ["/tmp/f05_unused"] * (6 - len(sys.argv))
HUMAN_M2, HUMAN_META, LLM_DIR, EMPTY = sys.argv[1:5]
import case_study as cs
def eset(eds):
    return {(e["cs"], e["ce"], e["cor"]) for e in eds}
meta = [json.loads(l) for l in open(HUMAN_META, encoding="utf-8")]
human = cs.read_m2(HUMAN_M2)
empty = {(o, m, i) for o, m, i in (l.split() for l in open(EMPTY))}
out = []
for obj in ("minimal",):
    llm = cs.read_m2(f"{LLM_DIR}/llm_{obj}.m2")
    for j, m in enumerate(cs.MODELS):
        rows = []
        for k in range(1000):
            refs = [i for i, r in enumerate(meta[k]["refs"]) if r[obj]]
            if not refs or (obj, m, str(meta[k]["id"])) in empty:
                continue
            hyp = eset(llm[k][1].get(j, []))
            best = None
            for i in refs:
                ref = eset(human[k][1].get(i, []))
                tp = len(hyp & ref); fp = len(hyp - ref); fn = len(ref - hyp)
                key = (tp, -(fp + fn))
                if best is None or key > best[0]:
                    best = (key, (tp, fp, fn))
            rows.append(best[1])
        a = np.array(rows, float)
        def f(s):
            tp, fp, fn = s
            p = tp / (tp + fp) if tp + fp else 1.0; r = tp / (tp + fn) if tp + fn else 1.0
            return p, r, 1.25 * p * r / (0.25 * p + r) if p + r else 0
        p, r, f5 = f(a.sum(0))
        idx = np.random.default_rng(2026).integers(0, len(a), (1000, len(a)))
        bs = np.array([f(s)[2] for s in a[idx].sum(1)])
        lo, hi = np.percentile(bs, [2.5, 97.5])
        out.append(f"{obj}\t{cs.NAMES[m]}\t{len(a)}\t{100*p:.1f}\t{100*r:.1f}\t{100*f5:.1f}\t[{100*lo:.1f}, {100*hi:.1f}]")
print("objective\tmodel\tsentences\tP\tR\tF0.5\tCI")
print("\n".join(out))

# Human reference point (minimal): each sentence's majority correction, scored against the
# corrections of the other annotators (one annotator of that correction left out).
rows = []
for k in range(1000):
    refs = meta[k]["refs"]
    if not sum(r["minimal"] for r in refs):
        continue
    b = max(range(len(refs)), key=lambda i: (refs[i]["minimal"], -i))
    others = [i for i, r in enumerate(refs) if r["minimal"] - (i == b) > 0]
    if not others:
        continue
    hyp = eset(human[k][1].get(b, []))
    best = None
    for i in others:
        ref = eset(human[k][1].get(i, []))
        tp = len(hyp & ref); fp = len(hyp - ref); fn = len(ref - hyp)
        key = (tp, -(fp + fn))
        if best is None or key > best[0]:
            best = (key, (tp, fp, fn))
    rows.append(best[1])
a = np.array(rows, float)
p, r, f5 = f(a.sum(0))
idx = np.random.default_rng(2026).integers(0, len(a), (1000, len(a)))
lo, hi = np.percentile([f(s)[2] for s in a[idx].sum(1)], [2.5, 97.5])
print("totals", a.sum(0), file=sys.stderr); print(f"minimal\tHuman (majority, leave one out)\t{len(a)}\t{100*p:.1f}\t{100*r:.1f}\t{100*f5:.1f}\t[{100*lo:.1f}, {100*hi:.1f}]")
