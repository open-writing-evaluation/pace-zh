# Case study: human and LLM corrections of YACLC

The scripts of the paper's case study. The corpus and the model answers are not included:

- YACLC: `valid.jsonl` from https://github.com/blcuicall/YACLC (non-commercial research only).
- The five models' minimal corrections (GPT-6.1 Sol, Claude Sonnet 5.5, Qwen3.8, DeepSeek V4 Pro, Mistral Medium 3.5): released with Qiu et al. (2026), arXiv:2612.08502, as `data/raw/yaclc/<model>__minimal.jsonl`.

Work in an empty folder with these scripts in `scripts/` and the subfolders `data/`, `runs/` and `out/`.

1. Steps 1 and 2 of `evaluation/README.md` write the human corrections as `yaclc_valid.tsv` (`HUMAN_TSV`), with the number of annotators behind each correction in `yaclc_valid.meta.jsonl` (`HUMAN_META`), and annotate them into `yaclc_valid.m2` (`HUMAN_M2`).
2. `python scripts/prep_llm.py RAW_DIR HUMAN_TSV` writes `data/llm_minimal.tsv` (corrections of claude, deepseek, gpt, mistral, qwen, in that order) and lists empty answers in `data/llm_empty.tsv`.
3. Annotate the TSV file with `batch_m2.py` into `runs/llm_minimal.m2`.
4. `python scripts/case_study.py HUMAN_M2 HUMAN_META runs data/llm_empty.tsv out` writes `measures.tsv` (with 95% bootstrap intervals), `families.tsv` and `shared_recall.tsv`.
5. `python scripts/f05.py HUMAN_M2 HUMAN_META runs data/llm_empty.tsv` prints edit-level F0.5 for each model.
6. `python scripts/extra.py HUMAN_M2 HUMAN_META` prints one annotator's F0.5 against the others, edits per 1,000 sentences by grammar family and operation, the level 7-9 share with paired intervals, and the level 7-9 words of GPT-6.1 Sol.
7. `python scripts/level_warnings.py HUMAN_M2 HUMAN_META --systems runs/llm_minimal.m2` applies the viewer's Level 3 grammar warning to every distinct minimal correction. It prints the number of sentences whose human corrections differ on the warning, the rate for one annotator's correction, and the rate for each model.
8. `python scripts/l79_pair.py runs/llm_minimal.m2 2 3` prints the paired bootstrap interval for the difference between two models in new Level 7-9 words per 1,000 sentences. The two numbers are the models' correction indices in the M2 file (here GPT and Mistral).

## Measures

**Human baseline.** Within a sentence, a correction supplied by k of n annotators contributes k/n of its counts. The weighted counts are summed across sentences before any ratio is computed.

**Edit matching and F0.5.** An edit matches if its start and end character offsets and its replacement text match. The two halves of a move are scored separately. For each correction, the reference with the most matching edits is selected, and ties go to the reference with the fewest unmatched edits on both sides combined. When an annotator's correction is scored, that annotator is held out, and a reference remains available if another annotator supplied it. Precision, recall and F0.5 are computed from corpus totals.

**Counts.** Edits per sentence include punctuation and count each move once. Counts by grammar family exclude moves. One DeepSeek output was empty. It is left out of the averages and scores and contributes no edits to totals over 1,000 sentences.

**Vocabulary.** The share of replacements at a higher level is the percentage of one-word replacements that raise the vocabulary level. Both words must have a single rank, and words outside the standard's list rank above the 7-9 band. The share of new words at Levels 7-9 counts word tokens in that band as a percentage of all new tokens in insertions and replacements. Words outside the list count only in the denominator. Both measures exclude moves, punctuation and written-form edits.

**Grammar warning.** A correction triggers the Level 3 grammar warning if any of its edits has a lowest candidate level above 3, including edits with open alternatives. Deletions are checked as well as insertions and replacements, and a move is checked on its insertion half. The rate for one annotator's correction weights each correction by its annotators. The rate for a model is the share of the 1,000 sentences whose correction triggers the warning.

**Shared edits.** An edit is shared if at least half of the human annotators made it in their minimal corrections.

**Intervals.** All intervals are 95% bootstrap intervals over the 1,000 sentences. The paired differences between correctors (`extra.py` part C and `l79_pair.py`) use 2,000 samples. The intervals in `measures.tsv`, those of `f05.py` and that of `extra.py` part A use 1,000 samples.
