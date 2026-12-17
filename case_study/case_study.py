"""Case study: human and LLM corrections of YACLC validation, annotated by PACE.

Inputs
  HUMAN_M2   PACE's output on yaclc_valid.tsv (all distinct corrections per sentence)
  HUMAN_META yaclc_valid.meta.jsonl (per correction: the number of annotators who gave it as a minimal correction)
  LLM_DIR    llm_minimal.m2 (corrections 0-4: claude, deepseek, gpt, mistral, qwen)
  EMPTY      llm_empty.tsv (model corrections that were empty; left out)
  OUT        output folder

Correctors compared (minimal corrections):
  human      each distinct human correction weighted by its annotators / all annotators of that
             kind for the sentence, so that every sentence weighs 1 (one human correction per sentence)
  majority   (minimal only) the correction most annotators gave
  each model one correction per sentence

Measures (ratios of sums over sentences; 95% bootstrap intervals over sentences, 1,000 draws):
  edits      edits per sentence (a move counted once; punctuation included)
  unchanged  % of sentences left unchanged
  chars      character edit distance per sentence (learner sentence to correction)
  coded      % of grammar and vocabulary edits with a code or options (no punctuation, written form, or insertion half of a move)
  higher     one-word replacements, both words with one level: % where the new word is higher
  lower      same: % where the new word is lower
  adv_new    % of new words (insertions and replacements, not moves) at level 7-9 or beyond the list
  l79_new    % of new words at level 7-9; beyond_new: % of new words beyond the list
  g3         % of coded edits with GLEVEL 3 or above
Also: family profiles (decided codes, COMP kinds merged), and recall of shared human edits by family.
"""
import collections, json, os, random, re, sys

HUMAN_M2, HUMAN_META, LLM_DIR, EMPTY, OUT = sys.argv[1:6]
MODELS = ["claude", "deepseek", "gpt", "mistral", "qwen"]
NAMES = {"claude": "Claude Sonnet 5.5", "deepseek": "DeepSeek V4 Pro", "gpt": "GPT-6.1 Sol",
         "mistral": "Mistral Medium 3.5", "qwen": "Qwen3.8"}
RANK = {x: k for k, x in enumerate(["1", "2", "3", "4", "5", "6", "7-9", "beyond"])}
os.makedirs(OUT, exist_ok=True)


def lev(a, b):
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def read_m2(path):
    """List of (tokens, {cor_index: [edit dict]}) per sentence, in file order."""
    out = []
    for block in open(path, encoding="utf-8").read().strip().split("\n\n"):
        lines = block.split("\n")
        toks = lines[0][2:].split(" ")
        offs = [0]
        for t in toks:
            offs.append(offs[-1] + len(t))
        eds = collections.defaultdict(list)
        for l in lines[1:]:
            f = l[2:].split("|||")
            i = int(f[-1])
            if f[1] == "noop":
                eds[i]
                continue
            s, e = map(int, f[0].split())
            fields = dict(p.partition("=")[::2] for p in f[4].split(";")) if f[4] != "-NONE-" else {}
            eds[i].append({"type": f[1], "cs": offs[s], "ce": offs[e], "orig": "".join(toks[s:e]),
                           "cor": f[2].replace(" ", ""), "f": fields})
        out.append((toks, eds))
    return out


def apply(src, edits):
    s = src
    for e in sorted(edits, key=lambda e: (e["cs"], e["ce"]), reverse=True):
        s = s[:e["cs"]] + e["cor"] + s[e["ce"]:]
    return s


def family(code):
    return code.split(":")[0]


def stats(edits, src):
    """Per-correction counts (numerators and denominators) for the measures."""
    c = collections.Counter()
    c["n"] = 1
    real = [e for e in edits if "TO" not in e["f"]]            # a move counted once (its insertion half)
    c["edits"] = len(real)
    c["unchanged"] = int(not edits)
    c["chars"] = lev(src, apply(src, edits))
    for e in edits:
        t, f = e["type"], e["f"]
        if ":ORTH:" in t or "FROM" in f:
            continue
        move = "WO" in f
        c["gv"] += 1
        code = f.get("CODE")
        if code and code != "none":
            c["coded"] += 1
        if code and code not in ("none", "?"):
            c["fam:" + family(code)] += 1
            c["decided"] += 1
            gl = f.get("GLEVEL")
            if gl:
                c["glev"] += 1
                c["g3"] += int(gl not in ("1", "2"))
        if move:
            continue
        a, b = f.get("VLEVEL_ORIG", ""), f.get("VLEVEL_COR", "")
        if t.startswith("R:") and a in RANK and b in RANK:
            c["rep"] += 1
            c["higher"] += RANK[b] > RANK[a]
            c["lower"] += RANK[b] < RANK[a]
        for x in re.split("[,+]", b) if b else []:
            if x in RANK:
                c["new"] += 1
                c["adv_new"] += x in ("7-9", "beyond")
                c["l79_new"] += x == "7-9"
                c["beyond_new"] += x == "beyond"
    return c


MEASURES = [("edits", "n", 1), ("unchanged", "n", 100), ("chars", "n", 1), ("coded", "gv", 100),
            ("higher", "rep", 100), ("lower", "rep", 100), ("adv_new", "new", 100), ("g3", "glev", 100),
            ("l79_new", "new", 100), ("beyond_new", "new", 100)]


def summarize(per_sent, draws=1000, seed=2026):
    """per_sent: list of Counters (one per sentence, already weighted). Ratios with bootstrap CIs."""
    import numpy as np
    tot = sum(per_sent, collections.Counter())
    keys = sorted({m for m, _, _ in MEASURES} | {d for _, d, _ in MEASURES})
    a = np.array([[c[k] for k in keys] for c in per_sent], dtype=float)
    idx = np.random.default_rng(seed).integers(0, len(per_sent), size=(draws, len(per_sent)))
    sums = a[idx].sum(axis=1)
    col = {k: i for i, k in enumerate(keys)}
    res = {}
    for m, d, k in MEASURES:
        v = k * tot[m] / tot[d] if tot[d] else float("nan")
        with np.errstate(invalid="ignore", divide="ignore"):
            bs = k * sums[:, col[m]] / sums[:, col[d]]
        lo, hi = np.nanpercentile(bs, [2.5, 97.5])
        res[m] = (v, lo, hi)
    res["_tot"] = tot
    return res


def weighted(cs):
    """Sum of (weight, Counter) pairs."""
    out = collections.Counter()
    for w, c in cs:
        for k, v in c.items():
            out[k] += w * v
    return out


def main():
    meta = [json.loads(l) for l in open(HUMAN_META, encoding="utf-8")]
    human = read_m2(HUMAN_M2)
    assert len(human) == len(meta) == 1000
    srcs = ["".join(t) for t, _ in human]
    empty = {(o, m, i) for o, m, i in (l.split() for l in open(EMPTY))}
    llm = {o: read_m2(f"{LLM_DIR}/llm_{o}.m2") for o in ("minimal",)}
    for o in llm:
        assert ["".join(t) for t, _ in llm[o]] == srcs, o
    report = {}
    rows = []
    for obj in ("minimal",):
        keep = [k for k in range(1000) if sum(r[obj] for r in meta[k]["refs"]) > 0]
        corr = {}
        # humans
        per = []
        maj = []
        for k in keep:
            refs = meta[k]["refs"]
            w = sum(r[obj] for r in refs)
            per.append(weighted((r[obj] / w, stats(human[k][1].get(i, []), srcs[k]))
                                for i, r in enumerate(refs) if r[obj]))
            if obj == "minimal":
                best = max(range(len(refs)), key=lambda i: (refs[i]["minimal"], -i))
                maj.append(stats(human[k][1].get(best, []), srcs[k]))
        corr["Human (weighted)"] = per
        if maj:
            corr["Human (majority)"] = maj
        for j, m in enumerate(MODELS):
            corr[NAMES[m]] = [stats(llm[obj][k][1].get(j, []), srcs[k]) for k in keep
                              if (obj, m, str(meta[k]["id"])) not in empty]
        for name, per_sent in corr.items():
            r = summarize(per_sent)
            report[(obj, name)] = r
            rows.append([obj, name, len(per_sent)] + [f"{r[m][0]:.2f} [{r[m][1]:.2f}, {r[m][2]:.2f}]"
                                                      for m, _, _ in MEASURES])
    with open(f"{OUT}/measures.tsv", "w", encoding="utf-8") as f:
        f.write("\t".join(["objective", "corrector", "sentences"] + [m for m, _, _ in MEASURES]) + "\n")
        for r in rows:
            f.write("\t".join(map(str, r)) + "\n")
    # family profiles (share of decided codes)
    fams = sorted({k[4:] for r in report.values() for k in r["_tot"] if k.startswith("fam:")})
    with open(f"{OUT}/families.tsv", "w", encoding="utf-8") as f:
        f.write("objective\tcorrector\tdecided\t" + "\t".join(fams) + "\n")
        for (obj, name), r in report.items():
            t = r["_tot"]
            f.write(f"{obj}\t{name}\t{t['decided']:.1f}\t" +
                    "\t".join(f"{100 * t['fam:' + x] / t['decided']:.2f}" for x in fams) + "\n")
    # recall of shared human minimal edits (made by at least half of the minimal annotators)
    shared = []
    for k in range(1000):
        refs = meta[k]["refs"]
        tot = sum(r["minimal"] for r in refs)
        if not tot:
            continue
        cnt = collections.Counter()
        info = {}
        for i, r in enumerate(refs):
            if not r["minimal"]:
                continue
            for e in human[k][1].get(i, []):
                key = (e["cs"], e["ce"], e["cor"])
                cnt[key] += r["minimal"]
                info[key] = e
        for key, c in cnt.items():
            if 2 * c >= tot:
                shared.append((k, key, info[key]))
    rec = collections.defaultdict(collections.Counter)
    for j, m in enumerate(MODELS):
        for obj in ("minimal",):
            mine = {}
            for k, (_, eds) in enumerate(llm[obj]):
                mine[k] = {(e["cs"], e["ce"], e["cor"]) for e in eds.get(j, [])}
            for k, key, e in shared:
                code = e["f"].get("CODE")
                fam = ("punct" if e["type"].endswith("ORTH:punc") else "written" if ":ORTH:" in e["type"]
                       else "none" if not code or code == "none" else "open" if code == "?" else family(code))
                rec[(obj, NAMES[m], fam)]["n"] += 1
                rec[(obj, NAMES[m], fam)]["hit"] += key in mine[k]
                rec[(obj, NAMES[m], "all")]["n"] += 1
                rec[(obj, NAMES[m], "all")]["hit"] += key in mine[k]
    with open(f"{OUT}/shared_recall.tsv", "w", encoding="utf-8") as f:
        f.write("objective\tmodel\tfamily\tshared_edits\tmade_by_model\t%\n")
        for (obj, name, fam), c in sorted(rec.items()):
            f.write(f"{obj}\t{name}\t{fam}\t{c['n']}\t{c['hit']}\t{100 * c['hit'] / c['n']:.1f}\n")
    print(open(f"{OUT}/measures.tsv").read())
    print("shared human minimal edits:", len(shared))


if __name__ == "__main__":
    main()
