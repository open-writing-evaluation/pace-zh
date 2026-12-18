# PACE: a toolkit for profiling the proficiency levels of corrections to learner Chinese

PACE (Proficiency-Aware Correction Explorer) annotates the edits between a learner sentence in Chinese and its correction, and links each edit to the national teaching standard, GF 0025-2021 (国际中文教育中文水平等级标准). It adds two layers to automatic edit extraction:

| Layer | Fields |
|---|---|
| 1. Edits | span; insertion (M), deletion (U) or replacement (R); linked halves of a moved word |
| 2. Generic labels | operation with part of speech (`M:AUX`), or a written-form subtype (`R:ORTH:phon`) |
| 3. Grammar | the standard's word class (`CLASS`); the grammar family (`CODE`), or `CODE=?` with `OPTIONS` when only the meaning can decide |
| 4. Syllabus | grammar points (`GPOINT`) and their lowest level (`GLEVEL`); vocabulary level of each word on both sides (`VLEVEL_ORIG`, `VLEVEL_COR`); level of the intended character (`CLEVEL`) |

The output is ERRANT's M2 format, with layers 3 and 4 in the comment field:

```
S 从 电力 的 发明 这 个 天然 的 现象 被 改变 了 。
A 0 1|||U:ADP||||||REQUIRED|||CLASS=PREP;CODE=PREP;GPOINT=1.15,2.24;GLEVEL=1;VLEVEL_ORIG=1|||0
A 4 4|||M:VERB|||使|||REQUIRED|||CLASS=VERB;CODE=CONST;GPOINT=5.42;GLEVEL=5;VLEVEL_COR=3|||0
```

The rules and the data are described in [`pace_zh/zh/README.md`](pace_zh/zh/README.md). PACE builds on the Chinese module of [jp-errant](https://github.com/open-writing-evaluation/jp_errant_bea) (Qiu et al., 2025) and is developed as a separate package (`pace-zh` on install, `pace_zh` in Python).

## Install

```
pip install git+https://github.com/open-writing-evaluation/pace-zh
```

or, from a copy of this repository, `pip install .` (add `.[viewer]` for the web viewer). Python 3.10 or later. The Stanza models are downloaded on first use; the default tagger is `gsdsimp_electra-large`, and `gsdsimp_charlm` is a faster one.

## Use

Command line, as in ERRANT (one learner sentence per line; a correction file may hold several corrections per line, separated by tabs):

```
python -m pace_zh.commands.parallel_to_m2 -lang zh -orig orig.txt -cor cor.txt -out out.m2
python -m pace_zh.commands.parallel_to_m2 -lang zh -layers 2 -orig orig.txt -cor cor.txt -out out.m2
```

A tab-separated file with several corrections per sentence (`id`, learner sentence, corrections), with a check that every correction can be rebuilt from its edits and an optional cache of the tagger's output:

```
python scripts/batch_m2.py -tsv data.tsv -out out.m2 [-tagger gsdsimp_charlm] [-tag_cache tags.jsonl]
python scripts/summarize.py out.m2          # how much was coded; families; grammar, vocabulary and character levels
python scripts/compare_m2.py a.m2 b.m2      # two annotations of the same sentences
```

Python:

```python
import pace_zh
a = pace_zh.load("zh")
o, [c] = a.prepare(a.parse(learner), [a.parse(correction)])
for e in a.annotate(o, c):
    print(e.to_m2())
```

Web viewer for teachers (also online at https://huggingface.co/spaces/mengyangq/pace-zh): paste a learner's sentence, up to three corrections and the learner's level, and each change is explained with its grammar point and levels, with anything above the learner's level flagged. A second tab compares the correctors in an M2 file.

```
pip install gradio
python app.py
```

## Repository

| Folder | Contents |
|---|---|
| `pace_zh/` | the package; the Chinese module and its data are in `pace_zh/zh/` |
| `scripts/` | `batch_m2.py`, `summarize.py`, `compare_m2.py`, `check_coverage.py` |
| `tests/` | known cases (`run_tests.py`, needs a tagger) and checks that need none (`test_layers.py`, `test_layer3.py`, `test_input.py`) |
| `evaluation/` | the scripts of the paper's evaluation: comparison with ChERRANT, coverage and consistency on YACLC and MuCGEC, and the two corpus profiles |
| `case_study/` | the scripts of the paper's case study: human and LLM corrections of YACLC |
| `app.py` | the web viewer |

## License

The code is released under the Apache License 2.0 (`LICENSE`). The data files keep the licenses of their sources, listed in [`DATA_LICENSES.md`](DATA_LICENSES.md); the dictionary file derived from CC-CEDICT is under CC BY-SA 4.0.

## Citation

```
Mengyang Qiu, Zihao Huang, and Jungyeul Park. 2026. PACE: A Toolkit for Profiling the Proficiency Levels of Corrections to Learner Chinese.
```
