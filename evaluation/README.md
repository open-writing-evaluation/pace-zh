# Evaluation on two held-out corpora

The scripts behind Section 4 of the paper: the comparison with ChERRANT, the coverage of the
grammar families, and their consistency across corrections of one sentence. The last step gives
the two corpus profiles of Section 2.2. The corpora are not included:

- YACLC: `valid.jsonl` from https://github.com/blcuicall/YACLC (non-commercial research only).
- MuCGEC test references: `MuCGEC/v1-NAACL22/mucgec.test.m2` from https://github.com/SUDA-LA/CGECData (shared for academic research under that repository's data sharing agreement).
- ChERRANT: `scorers/ChERRANT` in https://github.com/HillZhang1999/MuCGEC.

Run the steps from the top of this repository. `data/` and `runs/` can be any two folders.

1. `python evaluation/prep_data.py valid.jsonl mucgec.test.m2 data` writes the corpora as TSV files (`id`, learner sentence, corrections): `yaclc_valid.tsv` with every distinct correction, `yaclc_valid.meta.jsonl` with the number of annotators behind each correction, `yaclc_top.tsv` with the most frequent minimal correction of each sentence, and `mucgec_test.tsv`.
2. Annotate both corpora with the default tagger:

   ```
   python scripts/batch_m2.py -tsv data/yaclc_valid.tsv -out runs/yaclc_valid.m2
   python scripts/batch_m2.py -tsv data/mucgec_test.tsv -out runs/mucgec_test.m2
   ```

   `batch_m2.py` applies the edits of every correction to the learner sentence and lists any correction it cannot rebuild in `OUT.rebuild.txt`. Both lists are empty. MuCGEC's markers (没有错误, 无法标注, [缺失成分]) are no correction text, and the 578 sentences that have nothing else are listed in `runs/mucgec_test.m2.skipped.txt`.
3. `python evaluation/coverage.py data runs` prints the corpus counts and the coverage of the grammar families by operation (Table 3).
4. `python evaluation/consistency.py data runs` prints how often an edit shared by two corrections of a sentence receives the same family code.
5. Run word-level ChERRANT on `yaclc_top.tsv`. The command is run in ChERRANT's folder, with the paths of your `data/` and `runs/`:

   ```
   python parallel_to_m2.py -f data/yaclc_top.tsv -o runs/yaclc_top.cherrant.m2 -g word
   ```

   ChERRANT asks for ltp 4.1. We ran it with ltp 4.2 and the LTP small model through `ltp_shim.py`: copy that file next to `parallel_to_m2.py` and change the first line of ChERRANT's `modules/tokenizer.py` to `from ltp_shim import LTP`.
6. `python evaluation/cherrant.py data runs runs/yaclc_top.cherrant.m2` prints the comparison.
7. `python evaluation/one_per_sentence.py data runs` writes `runs/yaclc_top.m2` and `runs/mucgec_top.m2`, with one correction per sentence. Upload each file in the viewer's *Profile a corpus* tab to see its profile (Table 1).

## Figures in the paper

| Script | Output | Paper |
|---|---|---|
| `coverage.py` | YACLC: 1,000 sentences, 10,675 distinct corrections, 8,926 of them minimal. MuCGEC: 5,422 sentences, 12,514 references, 578 sentences left out | Sections 4 and 5.1 |
| `coverage.py` | a family or alternatives for 57.1% of 2,749 edits (YACLC) and 57.7% of 17,254 (MuCGEC), by operation; 5.4% and 5.9% of these are open | Table 3 |
| `consistency.py` | same family code in 98.6% of 32,157 pairs (YACLC) and 99.2% of 14,456 (MuCGEC); 99.3% and 99.7% when both are resolved | Section 4.2 |
| `cherrant.py` | 47.6% of PACE's edits have the same span and replacement text in ChERRANT, and 38.2% lie inside a longer ChERRANT edit | Section 4.1 |
| `cherrant.py` | multiword edits without a single word class: 19.4% of ChERRANT's edits, 5.1% of PACE's | Section 4.1 |
| `cherrant.py` | 99 matched ChERRANT `M:AUX` insertions: ASP 60, STR 27, SFP 7, COMP 2, DEG 1, open 2 | Section 4.1 |
| `one_per_sentence.py` and the viewer | YACLC and MuCGEC: 3.28 and 3.79 changes per sentence, 33.1% and 33.2% of replacements with a harder word, 4.2% and 4.7% of new words at Level 7-9, 14.8% and 18.6% of grammar points at Level 3 or above, and the shares of the most frequent grammar families | Table 1 |

## Definitions

**One correction per sentence.** For YACLC, the minimal correction that most annotators gave, and the first listed on a tie. For MuCGEC, the first reference.

**Coverage.** Punctuation and written-form edits are left out, and a move counts once. An edit is covered when it has a grammar family or a set of alternatives (`CODE=?`).

**Consistency.** Two edits form a pair when they come from different corrections of one sentence and have the same span and the same replacement text. Punctuation edits, written-form edits and the insertion halves of moves are left out. Two open codes, or two edits without a family, count as the same.

**Comparison with ChERRANT.** Edits are compared by their character offsets in the learner sentence and their replacement text, since the two tools divide words differently. A ChERRANT edit has no single word class when its label is `OTHER` or names several classes. A PACE edit has none when its label ends in `X`.
