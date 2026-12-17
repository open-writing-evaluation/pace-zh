"""Write the five models' YACLC corrections as MuCGEC-style TSV, one file per prompt:
id, learner sentence (as in yaclc_valid.tsv), then the corrections of
claude, deepseek, gpt, mistral, qwen in that order. An empty correction is written as the
learner sentence and listed in data/llm_empty.tsv (left out of the analysis)."""
import json, os, sys
RAW, SRC = sys.argv[1], sys.argv[2]
MODELS = ["claude", "deepseek", "gpt", "mistral", "qwen"]
norm = lambda s: s.replace(" ", "").replace("﻿", "").strip()
src = {}
for l in open(SRC, encoding="utf-8"):
    p = l.rstrip("\n").split("\t"); src[p[0]] = p[1]
os.makedirs("data", exist_ok=True)
empty = open("data/llm_empty.tsv", "w")
for obj in ["minimal"]:
    cor = {m: {} for m in MODELS}
    for m in MODELS:
        for l in open(f"{RAW}/{m}__{obj}.jsonl", encoding="utf-8"):
            r = json.loads(l); cor[m][r["item_id"][1:]] = norm(r["correction"] or "")
    with open(f"data/llm_{obj}.tsv", "w", encoding="utf-8") as out:
        for i, s in src.items():
            row = []
            for m in MODELS:
                c = cor[m].get(i, "")
                if not c: empty.write(f"{obj}\t{m}\t{i}\n"); c = s
                row.append(c)
            out.write("\t".join([i, s] + row) + "\n")
    print(obj, len(src), "sentences")
