# Data files and their licenses

The code is under the Apache License 2.0 (`LICENSE`). The data files below are derived from other
sources and keep those sources' licenses.

| File | Source | License |
|---|---|---|
| `pace_zh/zh/words.txt` | CC-CEDICT, release of 2025-12-13 (https://www.mdbg.net/chinese/dictionary?page=cc-cedict) | CC BY-SA 4.0: this file may be shared and adapted with attribution, under the same license |
| `pace_zh/zh/strokes.txt` | pycorrector `stroke.txt` (https://github.com/shibing624/pycorrector) | Apache 2.0 |
| `pace_zh/zh/decomp.txt` | CJK Decomposition Data (https://github.com/amake/cjk-decomp) | Apache 2.0 |
| `pace_zh/zh/variants.txt` | OpenCC (https://github.com/BYVoid/OpenCC) | Apache 2.0 |
| `pace_zh/zh/radicals.txt` | Unicode Character Database 18.0 (`EquivalentUnifiedIdeograph.txt`, `CJKRadicals.txt`) | Unicode License v3 |
| `pace_zh/zh/syllabus/vocabulary.tsv` | GF 0025-2021, vocabulary list, digital copy from ivankra/hsk30 (https://github.com/ivankra/hsk30), checked against the printed standard | MIT (ivankra/hsk30) |
| `pace_zh/zh/syllabus/characters.tsv` | GF 0025-2021, character list, digital copy from elkmovie/hsk30 (https://github.com/elkmovie/hsk30, from Pleco), checked against the printed standard | MIT (elkmovie/hsk30) |
| `pace_zh/zh/syllabus/points.tsv`, `frames.tsv`, `wordlist.tsv`, `coverage.tsv` | GF 0025-2021 (国际中文教育中文水平等级标准, Ministry of Education of the People's Republic of China and State Language Commission, 2021), grammar appendix, transcribed by the authors | the levels and point numbers are those of the standard |
| `tests/cases.tsv` | sentences from the MuCGEC development set (https://github.com/HillZhang1999/MuCGEC) and made-up sentences | Apache 2.0 (MuCGEC repository) |

Not included: YACLC and MuCGEC themselves, and the Stanza or LTP models, which are downloaded
from their own sources.
