"""Write the two held-out corpora as TSV files for scripts/batch_m2.py (id, learner sentence,
corrections), and the input for ChERRANT.

Usage: python evaluation/prep_data.py YACLC_VALID_JSONL MUCGEC_TEST_M2 DATA_DIR

Writes into DATA_DIR:
  yaclc_valid.tsv         every distinct correction of each sentence
  yaclc_valid.meta.jsonl  for each correction, the number of annotators who gave it as a minimal
                          and as a fluency correction
  yaclc_top.tsv           id, learner sentence, the most frequent minimal correction
  mucgec_test.tsv         the references of each sentence (the T lines of the M2 file)
"""
import json
import os
import sys

YACLC, MUCGEC, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)
norm = lambda s: s.replace(" ", "").replace("\ufeff", "").strip()

n = corrections = 0
with open(os.path.join(OUT, "yaclc_valid.tsv"), "w", encoding="utf-8") as tsv, \
        open(os.path.join(OUT, "yaclc_valid.meta.jsonl"), "w", encoding="utf-8") as meta, \
        open(os.path.join(OUT, "yaclc_top.tsv"), "w", encoding="utf-8") as top:
    for l in open(YACLC, encoding="utf-8"):
        d = json.loads(l)
        s = norm(d["sentence_text"])
        texts, info = [], {}
        for a in d.get("sentence_annos", []):
            t = norm(a["correction"]) or s
            if t not in info:
                texts.append(t)
                info[t] = {"minimal": 0, "fluency": 0}
            info[t]["minimal" if a["is_grammatical"] == 1 else "fluency"] += a["annotator_count"]
        if not texts:
            continue
        n += 1
        corrections += len(texts)
        tsv.write("\t".join([str(d["sentence_id"]), s] + texts) + "\n")
        meta.write(json.dumps({"id": d["sentence_id"], "total": d["total_annotators"],
                               "refs": [info[t] for t in texts]}, ensure_ascii=False) + "\n")
        k = max(range(len(texts)), key=lambda i: (info[texts[i]]["minimal"], -i))
        top.write("\t".join([str(d["sentence_id"]), s, texts[k]]) + "\n")
print(f"YACLC validation: {n} sentences, {corrections} distinct corrections")

blocks = open(MUCGEC, encoding="utf-8").read().strip().split("\n\n")
references = 0
with open(os.path.join(OUT, "mucgec_test.tsv"), "w", encoding="utf-8") as tsv:
    for i, b in enumerate(blocks, 1):
        lines = b.split("\n")
        s = norm(lines[0][2:])
        refs = []
        for l in lines[1:]:
            head = l.split(" ", 1)[0]
            if l.startswith("T") and head.endswith("-A0"):       # one T line per reference
                refs.append(norm(l.split(" ", 1)[1]) if " " in l else s)
            elif l.startswith("T") and "-A" not in head:           # a marker, such as 没有错误
                refs.append(norm(l.split(" ", 1)[1]))
        references += len(refs)
        tsv.write("\t".join([str(i), s] + refs) + "\n")
print(f"MuCGEC test: {len(blocks)} sentences, {references} reference lines (markers included)")
