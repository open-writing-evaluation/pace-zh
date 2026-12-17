# Chinese module

This module annotates the edits between a learner text and its correction. The input is
simplified Chinese: a learner text (a sentence or a short paragraph) with its corrections, one
text per line as in ERRANT; text in traditional characters should be converted first. It works in
four layers. Each layer adds labels and never changes what the layers below produced.

| Layer | What it gives | What it uses |
|---|---|---|
| 1. Edits | where each edit starts and ends (insertion M, deletion U, replacement R), and the links between the two halves of a move | the tagger's words and tags; CC-CEDICT; the written-form test of layer 2, to keep a misspelling over several words as one edit |
| 2. Generic labels | the written-form test with its subtype, or the operation with the UD tag | CC-CEDICT; character data (variants, strokes, components, sound) |
| 3. Grammar layer | the word's class and the code: which grammatical function the edit concerns, left open where only the meaning can decide | the word list and the frames built from the grammar points of the national syllabus GF 0025-2021; the output of layers 1 and 2 |
| 4. Syllabus layer | the grammar point and its level, the vocabulary levels, the character level | GF 0025-2021: grammar points, vocabulary, characters |

Layers 1 and 2 use no word list of our own and nothing from the syllabus, so they can be used
for any purpose and compared directly with other edit-typing tools (ChERRANT, the jp-errant
modules for other languages). Layers 3 and 4 use the syllabus tables, the output of layers 1
and 2 (with the tagger's tags), and the dictionary's word list. The edits are the same with or without them. Layer 3 makes the decisions about
an edit; its classes and codes are those of the standard's grammar list, so it is not
independent of the standard. Layer 4 looks up what the standard says about the edit: the
grammar point and the levels.

## Use

```
python -m pace_zh.commands.parallel_to_m2 -lang zh -orig orig.txt -cor cor.txt -out out.m2
python -m pace_zh.commands.parallel_to_m2 -lang zh -layers 2 -orig orig.txt -cor cor.txt -out out.m2
```

A line of the correction file may hold several corrections separated by tabs.
`scripts/batch_m2.py` also reads the MuCGEC format (id, learner sentence, corrections) and checks
that every correction can be rebuilt from its edits. MuCGEC's markers are no correction text, so
they are not annotated: a correction that is 没有错误 (no error, 55 on dev) or 无法标注 (cannot be
annotated, 3), or that holds [缺失成分] (something is missing, with no words given, 5), is
skipped. A sentence left with no correction (61 on dev) is left out of the M2 file and listed,
with its id, in OUT.skipped.txt. The numbers skipped are reported. For Chinese, the edits are cut by the rules
below only: `-lev` and `-merge` are refused, and no token alignment is computed. A warning is
printed when learner sentences are mostly in traditional or Japanese characters, since the
dictionary holds simplified forms only.

`-layers N` writes layers 1 to N: `-layers 1` the edits alone (the type field is `M`, `U` or
`R`), `-layers 2` adds the generic labels, `-layers 3` the grammar layer, and the default,
`-layers 4`, the syllabus layer. In Python, `pace_zh.zh.classifier.LAYERS = 2` does the same.

The words and their tags come from Stanza 1.15 (by default) or LTP 4.2, the tool ChERRANT uses
(`parsers.py`). With Stanza, the word-division model is `gsdsimp_charlm` and the tagger
`gsdsimp_electra-large`; `{"pos": "gsdsimp_charlm"}` is a tagger about ten times faster.
These are the module's only trained models. Every other decision is made by the rules below.

```python
import pace_zh
from pace_zh.zh.parsers import LTPParser, StanzaParser
annotator = pace_zh.load("zh")                                       # Stanza, default models
annotator = pace_zh.load("zh", nlp=StanzaParser({"pos": "gsdsimp_charlm"}))
annotator = pace_zh.load("zh", nlp=LTPParser())                      # LTP Base1
```

## Taggers

Stanza is the supported tagger: every rule and test case was written with it, and the default
`gsdsimp_electra-large` is the model the results are reported with. LTP 4.2 can be used in
its place (it needs `transformers` older than 4.47, so it is installed in an environment of its
own), but its word division differs from Stanza's in ways that change the edits:

- it keeps 都会, 就会 and 一个 as one word and divides 得很 and 极了 into two. The code is
  then often the same while the edit differs (累很 → 累得很 is "insert 得", not "replace 很
  with 得很"; 一个 → 一本 is "replace 一个 with 一 本");
- when two neighbouring parts trade places, its division can change which part is shown as
  moved (都他们 → 他们都 shows 他们 as moved);
- its tags differ: 半天 is a numeral (no COMP:quantity), 等等 a particle (coded SFP), 吸烟 a
  verb, so an inserted 会 after it is read as a result complement.

On the 116 test cases (`tests/cases.tsv`), Stanza passes 111 with either model, LTP Base1
101; the failures are listed in the file as known failures of that tagger, and
`tests/run_tests.py` fails only on any other. LTP passes the four cases that Stanza fails.
The Stanza models differ in one case each: `gsdsimp_charlm` tags 在 in 也 → 在
as an adverb; `gsdsimp_electra-large` tags 快要 as AUX, so 快 → 快要 is read as 快 + 要.

The other tests need no tagger: `tests/test_layer3.py` (25 hand-tagged
cases, CLASS and CODE), `tests/test_layers.py` (5 sentences at each of the four layer
settings), and `tests/test_input.py` (reading MuCGEC files: markers, identical corrections, empty
lines).

## Output

```
S 从 电力 的 发明 这 个 天然 的 现象 被 改变 了 。
A 0 1|||U:ADP||||||REQUIRED|||CLASS=PREP;CODE=PREP;GPOINT=1.15,2.24;GLEVEL=1;VLEVEL_ORIG=1|||0
A 4 4|||M:VERB|||使|||REQUIRED|||CLASS=VERB;CODE=CONST;GPOINT=5.42;GLEVEL=5;VLEVEL_COR=3|||0
```

- The type field (layer 2) is `M`, `U` or `R` with the UD tag, or a written-form type such as
  `R:ORTH:shape`.
- The comment field holds the move links (layer 1), then the fields of the grammar layer
  (layer 3: CLASS, CODE) and of the syllabus layer (layer 4: GPOINT, GLEVEL, VLEVEL_ORIG,
  VLEVEL_COR, CLEVEL), separated by `;`. With layers 1 and 2 only, it is `-NONE-` unless the
  edit is part of a move.

What each kind of edit carries:

| Edit | Layer 2 | Layer 3 | Layer 4 |
|---|---|---|---|
| punctuation | `M/U/R:ORTH:punc` | nothing | nothing |
| spelling (a non-word replaced by a word) | `R:ORTH:<subtype>` | nothing: the learner chose the right word and wrote it wrongly | VLEVEL_COR of the intended word; CLEVEL of each changed character |
| a grammar word or pattern | operation and UD tag | CLASS and CODE | GPOINT, GLEVEL, vocabulary levels |
| a content-word choice | operation and UD tag | CLASS; CODE=none | vocabulary levels |

## Layer 1: edits

### Words

- A *word* is a single simplified character, a CC-CEDICT word of two or more characters
  (`words.txt`), or a run of letters or digits that are not Chinese characters (KTV, 2010).
- A *function word* is a word the tagger tags as an adposition (ADP), auxiliary (AUX),
  conjunction (CCONJ, SCONJ) or particle (PART), or as a classifier (Stanza NNB, LTP q). These
  are the words that mark grammatical relations. Pronouns, numerals and determiners are not
  function words here: they stand for or count things, and when they are kept apart, words the
  tagger divides wrongly are split (一生 becomes 一 + 生, 每一 becomes 每 + 一). Adverbs are not
  function words either: when they are, the tagger's divisions split words such as 很多 and
  不利 (MuCGEC dev, 100 of 1,134 sentences changed, about as many for the worse as for the
  better; with one-character adverbs only, 68 sentences, with the same mix).

The tags are the tagger's own. Stanza follows UD Chinese GSD, which tags 都 and 也 as SCONJ, so
these are function words.

### One division for both sentences

The tagger divides the learner sentence and the correction separately, so the same unchanged
words can be divided differently on the two sides. The two sides are given one division
(`words.py`):

1. Punctuation and symbols are tokens of their own (哈尔滨,黑龙 → 哈尔滨 | , | 黑龙), also
   inside a number (3.5 → 3 | . | 5; a known limit).
2. A run of letters or digits stays whole. In the correction, a token that is no word is
   divided into words, longest first (唱得 → 唱 | 得). In the learner sentence, a token that
   is no word stays as the tagger gave it (真致), since it is usually one misspelled word; it is
   cut only by step 5, or by step 6 when it is unchanged.
3. The two sentences are aligned character by character: identical characters, as many as
   possible, then in as few unbroken stretches as possible, then with as many characters as
   possible at the same place in identical words. These are compared in this order, with no
   weights.
4. Inside a stretch of aligned characters, the learner sentence takes the correction's
   division (the characters are the same).
5. Inside an edit, a word is cut in two cases only:
   - (a) it is no word at all, at the edges of its unchanged characters;
   - (b) two of its characters stay but are apart in the other sentence, in different words
     there (吸烟 → 吸过烟 gives "insert 过"; 真的 → 真实的 gives "replace 真 with 真实").

   A cut is kept only if it takes unchanged words out of an edit (做业 → 作业 stays one
   replacement; 我吸 → 我抽 gives "replace 吸 with 抽"; 真致 → 甚至 stays one replacement, and
   its learner level is `-`). Known limit: when the tagger joins two real words and none of
   their characters stays (我吸 → 他抽), they stay one replacement. A word whose characters stay together is not cut, even when part of it
   changes (不想 → 想 is "replace 不想 with 想"); layer 3 reads the change inside it.
6. Inside a changed stretch:
   - the learner's words are taken from the dictionary, longest first (中 | 文字 → 中文 | 字),
     since the tagger divides learner forms least reliably; but two neighbouring tokens that
     the tagger tags as function words are not joined (都 | 会 stays two words, not 都会
     "metropolis");
   - in the correction, neighbouring single characters that form a word are joined when one
     of them is changed and neither is a function word (汉 | 字 → 汉字), with no limit on
     the length of the word;
   - the words of a part shown as moved (below) keep their division (我 | 小 | 时候 →
     小 | 时候 | 我 is one move);
   - an unchanged token that is no word is divided into words, longest first, on both sides
     (完吗 → 完 | 吗).

Steps 3 to 6 are repeated until the division no longer changes. Both sentences are then tagged
again on these words.

With several corrections, each pair of the learner sentence and one correction is divided on its
own, and its edits are cut on that division. The learner sentence written in the M2 file takes
every cut any pair needs, and each pair's edits are mapped onto it by character position.

A clause ends at ， 。 ； ： ！ ？ and their ASCII forms, at ． and at an ellipsis (… …… ...); a
sentence ends at 。 ！ ？ ； . ． and their ASCII forms. 、, quotation marks and brackets end
neither.

### Edits

Unchanged words (the same word, aligned character by character) are anchors, and an edit never
contains one. Between two anchors (`edits.py`), the words of the two sides are first lined up
in order: as few words as possible are left unpaired, then as many pairs as possible share a
character. These are compared in this order, with no weights. Then:

1. Moved words are found first (below).
2. Punctuation is never paired with a word. Neighbouring inserted (or deleted) punctuation marks
   are one edit.
3. Every closed-class word is an edit of its own: function words, pronouns, determiners,
   numerals and classifiers (the tagger's PRON, DET, NUM and classifier tags). Closed classes
   are a standard grammatical distinction, and a learner who adds or drops 他 or 这 makes a
   separate error. A word is paired only with a word of its own kind (function words are one
   kind, each other closed class is one, and open-class words are one), unless the two share
   a character or the stretch is one word on each side. This stops pairs such as "replace 做
   with 一". The closed classes decide edits only: the word division above uses function words
   alone, so no dictionary word is split by this rule. Exceptions, each stated below: a
   misspelling over several learner words (rule 5), a quantity phrase (rule 6), and a word the
   dictionary joins from several tokens (step 6 of the division).
4. Of the other words:
   - one word on each side is a replacement;
   - words on one side only are one insertion or one deletion;
   - with several words on one side or both, a learner word is paired with a correction word
     only when it is part of it, that is, when the learner wrote the word in part (喜 → 很喜欢
     is "insert 很" plus "replace 喜 with 喜欢"). Words that only share a character are not
     paired (打响 → 吹响 is one replacement). The rest between pairs is one replacement.
5. When one correction word replaces several learner words, they are one replacement if none
   of them is a closed-class word, or if together they misspell the correction word: the joined
   string passes the written-form test of layer 2 (拉 圾 → 垃圾, 或 着 → 或者, 发过 → 发达). A
   learner string made of words in place is not merged (生 了 → 生下 is "replace 生 with 生下"
   and "delete 了": the 了 is an error of its own).
6. A numeral or determiner and the classifier after it are one edit, as is a run of numerals
   (insert 一个, 十多个); a quantity phrase deleted and another inserted at the same place are
   one replacement (有的 → 一个, 这 → 一本). The standard treats 数量短语 as one unit (point
   1.23). Symbols such as % are never joined.
7. An insertion never falls inside a replacement or deletion: it is placed before or after it,
   as in the correction, so the correction can always be rebuilt from the edits.

### Moves

Words deleted in one place and inserted in another in the same form are linked (`moves.py`):
`WO=w1;TO=<position>` on the deletion and `WO=w1;FROM=<start>:<end>` on the insertion, in
learner token positions.

- Moved blocks are found by their characters, so a block divided differently on the two sides
  still matches; longest first, then nearest first. A moved block is one edit.
- A single word deleted in one place and inserted in the same form in another is linked as a
  move only when no clause mark (，。；：！？ and the like) of the learner sentence lies between
  the two places. A block of two or more words is linked anywhere in the sentence. Words that
  change while they move are not linked, and neither is punctuation. Known limit: a common
  word such as 的 or 了 deleted and inserted within one clause may be two separate errors, and
  it is still shown as a move. A distance limit would be a number of our own, so there is none.
- When two neighbouring parts trade places (A B → B A), the one shown as moved is:
  - (a) the part that is, or begins with, a function word, if only one part does;
  - (b) otherwise the part with fewer words;
  - (c) otherwise the later part, moved forward.

Character-level edits are not offered for now. The alignment is already by character, so they
can be added if a use comes up.

## Layer 2: generic labels

`labels.py`, `written.py`, `shape.py`.

**Written form.** Punctuation-only edits are `M:ORTH:punc`, `U:ORTH:punc` or `R:ORTH:punc`.
A replacement of a non-word by one word of the same length is a written-form edit,
`R:ORTH:<subtype>`, if it differs in one of these ways (the first that fits):

| Subtype | Test | Example |
|---|---|---|
| variant | each changed character is a traditional or Japanese form of the new one (OpenCC), or its full-width or half-width form, in either direction | 時候 → 时候, ３ → 3 |
| order | the same characters in another order, unless the learner's string holds a dictionary word of two or more characters (不听懂 → 听不懂 holds 听懂, so it goes on to layers 3 and 4) | 么什 → 什么, 一分二为 → 一分为二 |
| phon | each changed character sounds like the new one: the same toneless syllable, or differing only in zh/z, ch/c, sh/s, n/l or -ng/-n (any reading of the learner's character) | 做业 → 作业 |
| shape | each changed character looks like the new one (below) | 坏境 → 环境 |
| complex | each changed character is like the new one in sound or shape, and the edit is neither phon only nor shape only (also when every character is alike in both) | 亚州 → 亚洲 |

Two characters look alike when:
- their strokes are the same or differ by one stroke, inserted, deleted or changed (未/末,
  人/入, 已/己);
- one is the other with one component added (州/洲, 包/抱); or
- they have the same structure and the same second part and differ only in the first part,
  which is a radical in both (根/跟, 清/请). A radical is a character that Unicode lists as a
  radical or a radical form (`radicals.txt`: 亻, 氵, 讠, 艹, ⻊, ...). Sharing only a radical is
  not enough (谈/说).

A real word replaced by another real word (做 → 坐) is never a written-form edit: the learner
wrote a word, and which word is a question of grammar or meaning. Nor is an edit in which the
learner wrote a dictionary word of two or more characters (太 | 不好 → 不太好 is a plain
replacement: the two forms mean different things). Known limits: a change of order that the
dictionary does not decide stays a plain replacement or an order error as the words fall
(是真 → 真是).

**Otherwise** the type is the operation with the tagger's UD tag: of the inserted or deleted
word; for a replacement, of the new word; X for several words (`M:AUX`, `U:SCONJ`, `R:VERB`,
`R:X`). Both halves of a move take the tag of the moved words as they stand in the
correction.

## Layers 3 and 4: the grammar layer and the syllabus layer

`grammar.py` (layer 3), `syllabus/layer.py` (layer 4), `syllabus/tables.py`.

### Tables

Built from GF 0025-2021:

| File | Contents |
|---|---|
| `vocabulary.tsv` | the vocabulary list (§6): 11,092 entries, with level, number, form, word class, pinyin, phrase and separable-word flags; one line per form (an entry with a variant, 爸爸｜爸, has a line for each). The word class has two sources, kept in two columns: `printed_class`, printed in the standard (142 lines), and `online_class`, from the former online version of the list (via ivankra/hsk30; 9,607 lines); 1,361 lines have neither |
| `characters.tsv` | the character list (§5): 3,000 characters with level and handwriting list |
| `points.tsv` | the grammar points (Appendix A): 572 points with level, section and title |
| `wordlist.tsv` | the words the grammar points name, each with its code, class, use and points |
| `coverage.tsv` | each grammar point with the code it takes, if any |
| `wordlist_by_family.md` | the words of each grammar family, by level |
| `frames.tsv` | the words that have a code or a point only with a partner (一…就, 越…越, 比…还, 要…了, 难道…吗): word, code, side of the partner, partner, points |

Five words are recoded when the tables are built, each by the point that names it: 在, 正, 正在
(time adverbs, 1.11) take ASP, because 进行态 (1.42) is 在／正在＋动词; 了2 (a modal particle,
1.22) takes ASP, because 变化态 (1.40) reads "用动态助词了2表示"; 比 (a preposition) takes DEG,
because 比较句 (1.38) is "A比B＋形容词". One frame is added: 还 after 比 takes DEG, because
比较句2 (2.58) is "A比B＋更／还＋形容词".

### Fields

Layer 3:

| Field | Meaning |
|---|---|
| CLASS | the word's class in the syllabus: NOUN, VERB, ADJ, NUM, CLF, PRON, ADV, PREP, CONJ, PART, INTJ, ONOM, AFFIX; X for several words. Modal verbs are verbs. |
| CODE | the family or pattern; `CODE=?;OPTIONS=…` when the uses left differ only in meaning; `none` otherwise |

Layer 4:

| Field | Meaning |
|---|---|
| GPOINT | the grammar point(s), in the syllabus's numbering (`1.15`, `7-9.083`): a word's own point (its word-class point), and a construction point only when the sentence shows the construction; or the points of all the options of an open code |
| GLEVEL | the level of the point (the lowest if several) |
| VLEVEL_ORIG, VLEVEL_COR | the vocabulary level of each learner word and each correction word; for a word the list does not have but whose parts it lists, the parts' levels joined by `+` (不会 `1+1`); `beyond` for a word the list does not have; `-` for a form that is no word; `na` for a run of letters or digits |
| CLEVEL | for a written-form edit, the level of each intended character that changed |

A written-form edit has no layer-3 fields and, in layer 4, VLEVEL_COR and CLEVEL only. A
punctuation edit has none of these fields.

### Which words are coded

The inserted words, the new words of a replacement, the deleted words, or, for a move, the
moved words as they stand in the correction.

### CLASS (layer 3)

A word the word list or the vocabulary names takes one of the classes they give it. The word
list's classes are tried first, then the vocabulary's; of each, the word takes the first, in the
order below, that the tagger's tag allows (`TAG_ALLOWS`). So 了 tagged AUX is a particle (the
word list names it as one), and 并 tagged SCONJ a conjunction rather than an adverb. If the tag
allows none:

- a word of the word list (the standard's grammar points name it) keeps the syllabus's class:
  the tagger is taken to be wrong, and the word takes its first class in the vocabulary list,
  its main use (the word list may name a word for a rarer use: 来 as a numeral), else in the
  word list;
- any other word keeps a class printed in the standard; a class from the online list only
  gives way to the tag (不再, a verb in the online list, tagged ADV is ADV). Such a class, taken
  from the tag alone, gives no class code (step 3 below): 去 tagged SCONJ is CONJ with
  `CODE=none`, not LINK.

Other words take the class their tag stands for. The tag allows these classes, in order:

| UD tag | Classes |
|---|---|
| NOUN | NOUN, CLF |
| PROPN | NOUN |
| VERB | VERB, ADJ |
| AUX | VERB, PART (Stanza tags aspect markers and the copula AUX) |
| ADJ | ADJ, VERB |
| ADV | ADV |
| ADP | PREP, NOUN (Stanza tags localizers such as 上 and 里 ADP) |
| CCONJ | CONJ |
| SCONJ | CONJ, ADV, PART (Stanza tags 都 and 也 SCONJ) |
| PART | PART, AFFIX, ADV |
| PRON, DET | PRON |
| NUM | NUM |
| INTJ | INTJ, ONOM |

A word tagged as a classifier takes CLF when the syllabus lists it as one.

### CODE (layer 3)

Tried in this order:

1. **A pattern** the grammar points give by its form.

   Complements follow four rules:
   (1) the form comes from the grammar point;
   (2) the word before it (or before the 得 or 不 of a potential complement) heads it, and must
   be a verb that can take a complement: not a modal verb or negation word of the word list
   (MOD, NEG), nor 是 or 有, unless the two together are a dictionary word (想起, 想出);
   (3) a direction complement ends its verb phrase: no verb follows it, and 来 and 去 take no
   object after them, whether the object starts with a noun, a pronoun, a number, a
   demonstrative or a classifier (想去北京, 决定去中国学习, 是去听: 去 is then a verb of its
   own; a result complement can take a verb phrase as its object: 意识到发生了什么);
   (4) where the standard's own forms overlap, the code is left open.

   | Code | Form | Points |
   |---|---|---|
   | COMP:result | 错 懂 干净 好 会 清楚 完; 到 住 走, right after its verb | 2.49, 3.46 |
   | COMP:direction | 来 去 上 下 进 出 起 过 回 开 and their compounds, right after its verb; 下来 下去 起来 过来 also after an adjective, or after a 了 (安静了下来, 6.39 only) | 2.50, 3.47, 4.37, 5.34, 6.39 |
   | COMP:potential | 得 or 不 between a verb and a result or direction complement (听得懂, 听不懂) or 了 (做得了, 做不了); 得了, 不了 after a verb. Also a one-word potential form whose first part the syllabus lists as a verb and whose form without 得 or 不 is a word (听不懂 of 听懂; not an A-not-A form such as 好不好). Open: 得 before a complement the syllabus also lists as an adjective (洗得干净: COMP:potential or COMP:state); 不 before such a complement or before any other verb or adjective (写不好, 跑不快, but also 觉得不好: NEG or COMP:potential) | 3.48 |
   | COMP:potential | 得 or 不得 right after a verb, ending its clause (吃不得, 拿不得) | 5.35 |
   | COMP:degree | 很 极 死 (3.49), 不得了 慌 厉害 坏 透 (5.36), 不行 要命 要死 (7-9.086) after 得; 极了, 死了, 坏了, 透了; also written as one word (得很, 极了). The verb phrase must end after it: the clause ends, or 了 or a sentence-final particle follows (跑得很快 is a state complement). After a verb that is not an adjective, 死, 坏 and 透 can be results (打死了): open between COMP:degree and COMP:result | 3.49, 5.36, 7-9.086 |
   | COMP:state | 得 after a verb or adjective, followed by an adjective, adverb or verb (跑得快, 跑得很快); 个 between a verb and 不 or 没 | 2.51, 5.37, 7-9.087 |
   | COMP:state | the repeated verb of 主语+动词+宾语+动词+补语: a verb before 得, 了 or a complement, right after its object, which comes right after the same verb (打篮球打得很好), or right after a word of verb and object that begins with it (游泳游得很快) | 3.59 |
   | COMP:quantity | a number with a verbal classifier or a length of time (时量词 of 2.12, and 小时, 月, 星期 from the examples of 3.51 and 3.52) after a verb (去过一次, 学了两年, 等了半个多小时); 3.50 only with a noun or pronoun object next to the quantity (找了他两次, 去过两次上海) | 2.52, 3.50, 3.51, 3.52 |
   | COMP:quantity | an amount after an adjective that is the predicate: no verb right before the adjective, and the clause ends after the amount (大两岁, 凉快一点儿) | 2.53 |
   | REDUP | a doubled verb (看看, 看一看, 看了看, 介绍介绍), adjective (高高兴兴) or classifier (个个, 天天), chosen by the classes the word can have in its sentence: of the classes its tag allows, those the syllabus gives it (等等 → 等 is not doubling; modal verbs are not doubled: 会会) | 2.04, 2.08, 3.11 |
   | REDUP | a doubled number and classifier (一排一排, 一天一天) | 3.33 |

   For a quantity: it starts with a number (not 第 or a demonstrative: 第一次, 这次, 每次 are
   not quantity complements); its verb is the nearest one before it, with only aspect markers
   (了, 过, 着) or an object between; and it ends its verb phrase: only the clause end, 了, 的,
   a sentence-final particle or a noun object may follow it, not a predicate (我觉得两年很长).
   是 and 有 take no quantity complement (rule 2).

   **A quantity phrase** (numerals or a demonstrative with a classifier: 一个, 这本, 十多个,
   as one word or several) is coded by its classifier: CLASS=CLF, the classifier's code (CLF)
   and points, and point 1.23 (数量短语). 这个 and 那个 have no rule of their own: the
   standard's demonstrative pronouns (1.06) do not include them. A form the word list names
   itself (这些, 那些: 1.06) keeps its own code.

2. **One word** (for a move, its first word): its entries in the word list that have its CLASS.
   - A word of a frame (虽然…但是, 一…就) takes LINK on its own only if the standard lists it
     as a conjunction (vocabulary list) or as a linking word in its word-class points (关联副词,
     连词). Any other frame word (27 words: 一, 先, 又, 都, 才, 越, 连, 首先, 其次, 宁可,
     那么, …; `wordlist.tsv` marks them `+`) has LINK only with its partner, in the same clause
     or the next clause on that side; elsewhere it keeps its own code. A word of a one-sided
     frame (……，并且……) has no partner and is a linking word. A partner may be two words of the
     sentence (不是 as 不 是). A partner decides first (比…还 is DEG). The formats whose title
     names a word and its partner are frames too: 要/快要/就要…了 (2.81: 了 and 要 take the
     point only together), 不是/难道…吗 (3.76) and 何必/何苦…呢 (7-9.129): 吗 and 呢 take the
     point only with the partner; 快要, 就要 (TEMP), 难道, 何必 and 何苦 (ATT) always have it.
   - Where the syllabus defines a use by position, the position is checked: a classifier counts
     after a number or a demonstrative; a word of an approximate number (来, 多, 左右, 前后)
     after a numeral, one or two words back (十来个, 一年多); a localizer after another word of
     its clause; a
     sentence-final particle (语气助词) at the end of its clause (the 的 of 我会去的 after a
     verb, adjective or adverb; the 的 of 是我的 is the structural one). SFP also covers the
     syllabus's other particles (其他助词: 的话, 等, 似的, 也好), which have no fixed position.
   - 是…的: a 的 that can be the sentence-final one, with 是 earlier in its clause, is the 的
     of 是…的 (SFP, points 2.60 and 4.42): 是 decides, as a partner does.
   - With several codes left, the meaning decides, and the code is left open:
     `CODE=?;OPTIONS=…`.
   - When the tag allows none of the word's classes, all its entries are tried; those that fit
     give CLASS, which is left open (`?`) if they differ (还是 tagged AUX is a conjunction,
     LINK).
3. **A word with no entry of its class** takes the code of its class: every preposition PREP,
   conjunction LINK, pronoun PRON, numeral NUM, classifier after a number CLF.
4. Otherwise `none`.

**Reading inside an edit.** Layer 3 never cuts an edit, but it may read inside a replacement.
It does so when the two sides differ in one part (of any length) and the longer side is not a
vocabulary word used as that word: it is not on the vocabulary list, or the
tagger's tag for it allows none of its classes there (是 → 就是 with 就是 tagged as an
auxiliary, that is 就 + 是, although the list has the conjunction 就是). The changed part is
then read as a word of its sentence, with the same rules as any other word:

- a doubled form of the other side's word (看 → 看看, 看看 → 看一看, 看看 → 看): REDUP;
- a pattern (写完 → 写好: COMP:result; 听不懂 → 听得懂: COMP:potential; 累很 → 累得很:
  COMP:degree);
- a word the syllabus names, when the rest is a whole word on the other side (不想 → 想: NEG;
  是 → 就是: open between SCOPE, ATT and LINK), or, for a form not on the vocabulary list,
  itself a word of the word list (不能 → 不会: MOD; 这种 → 这个: CLF, a classifier after its
  demonstrative).

The parts keep the tag of the word they come from when the syllabus allows that tag for them,
and otherwise take the tag of their first class in the syllabus (写 of 写好 stays a verb; 都 of
都会, tagged as a verb, is an adverb). CLASS is then the class of the part that was read.

### GPOINT and GLEVEL (layer 4)

- For a word: its own point, and the points of the constructions it is part of (把字句,
  比较句, 是…的, 一…也不) only when the sentence shows them. Its own point is its word-class
  point (the points under 词类); a word the standard names in no word-class point has, as its
  own, the one point that names it, if there is only one (不如: 2.58). When nothing in the
  sentence shows a construction, only the own point is given: 把 gets 3.27, not the six points
  of 把 sentences, and a word with several construction points and no own point (有) gets none
  unless a test picks one (2.56). A word whose points are all construction points, none with a
  test, receives them all as options: 叫 and 让 get 3.57 and 5.42 (兼语句1 and 兼语句3, the
  same frame 叫/让 + noun + verb, told apart only by meaning). A construction is shown by:
  - a construction with a partner word (`frames.tsv`: the frames of linking words, the formats
    要…了, 不是…吗, 何必…呢, and the formats whose title or examples pair the word with
    another, 是…的, 在…中, 在…方面, 从…起, 对…来说, 为了…而, 再也不, 一…也不, 比…更) only when
    the partner is there, where the pattern puts it: in the same clause, or for a linking word
    also in the next clause on that side; a compressed complex sentence (紧缩复句: 一…就,
    不…也) in one clause; a particle that closes the pattern (都…了, 是…的) at the end of its
    clause, and 了 inside a pattern (…了…就) after a verb; 一 before a classifier where the
    pattern says 一＋量词 (一…也不), and otherwise before a verb or adjective (一看就懂, not
    一个苹果就…); a one-character adverb (也, 就, 都, 不, 才) right before its predicate or before a prepositional phrase that comes before it (就在家看书). When
    the partner is found, the frame's points stand for the word's other constructions (是…的,
    not also 是字句);
  - a one-sided complex-sentence point, which names the linking word alone (…，并且…; 为了…，…;
    …，否则…), when the sentence has more than one clause;
  - a construction with a test of its own (`grammar.CUES`): 正反疑问 (1.48) when 不 or 没
    stands between two forms of one word (去不去); 3.68 (…X是X，就是/不过…) when the clause
    before has X是X (好看是好看，就是有点儿贵); 双重否定 (4.64) with a second negation word
    in the clause; 不…不 (6.53) with a second 不; 存现句 (2.56) after a localizer in the clause;
    好吗/可以吗/行吗 (2.75) after 好, 可以 or 行 that opens its clause; 概数 (3.74) for 几
    outside a question and for 大概 before a number; 是字句 (1.36) when 是 comes before a noun
    phrase, 用"是"强调 (3.77) when it comes before a verb, adjective or adverb;
  - a way to ask (提问的方法) or a rhetorical question (反问) only when the sentence ends with a
    question mark (我们走吧。 does not get 用"吧"提问).
- For the 的 of 是…的: the 是…的 points (2.60, 4.42), when a 是 stands earlier in its clause
  and the 的 ends the clause, also when it is the partner of 是 (他是我的朋友 has no 是…的).
  Only 的 takes them this way: a second 是 in the clause does not.
- For a pattern: the points that name its form.
- For an open code (`CODE=?`): the points of all its options.
- GLEVEL is the lowest level of those points.

**Coverage.** `scripts/check_coverage.py` counts the points the tool can output: of
the 572 points of the standard, the scheme codes 399 (`coverage.tsv`), and the tool can output
377 of these in GPOINT. The other 22 are 3.07 (疑问代词的非疑问用法: no word to look for), 4.40
(存现句2: a sentence type with no marker word), and points that the edited word alone does not
tell apart: the types of 把, 被 and 有 sentences, 比较句1 (1.38), the aspect constructions (1.40,
1.41, 1.42, 2.70, 2.71), and emphasis with 就 and 可 (2.74, 5.58). Their words still receive
their code and their own point. This is a count of what the rules can give, not of what a tagger lets them give (左右 and
前后 as approximate numbers, 3.74, are tagged as adpositions by Stanza and so are never coded).

The points are those the form that decided the code names: layer 3 keeps them with its reading
of the edit, and layer 4 prints them with their level.

### Vocabulary and character levels (layer 4)

- VLEVEL_ORIG and VLEVEL_COR: the level of each word in the vocabulary list. A form listed more than once
  takes the entry of its class, else the lowest level. A form not listed is looked up with 儿
  added (一点 → 一点儿). A form the list does not have, but whose parts it lists (taken
  longest first), has the parts' levels joined by `+` (不会 `1+1`, 变得 `2+2`), since the
  dictionary makes one word of what the syllabus teaches as two. `beyond` if the list does not
  have it or its parts; `-` for a learner form that is no word at all. The class used is that of
  the reading of layer 3 for the coded word (also for a deletion), and the tag's elsewhere.
- CLEVEL: for a written-form edit of the same length, the level of each intended character
  that changed (`beyond` if the character list does not have it; `na` for a character that is
  not a Chinese character: ３ → 3).

## Known limits

Each is a case the rules do not handle, kept as a limit because a rule for it would not be
general or would need a number of our own.

- **Taggers.** Every word division and tag comes from the tagger; the rules do not correct
  them, except that a word of the grammar list keeps its syllabus class (CLASS, above). The
  test cases Stanza fails: 中文字 → 汉字 (字 tagged as a classifier, so 汉 | 字 is not joined),
  学习在学校 → 在学校学习 (在 tagged as a verb, so 学习 is shown as moved), 有名种名样 →
  有各种各样 (有名 one word), 要女朋友 → 要给女朋友 (给 tagged as a verb, not coded PREP).
- **Edits.** A number with a point is cut at the point (3.5 → 3 | . | 5), and the point then
  counts as the end of a sentence. Two real words joined
  by the tagger with no character kept stay one replacement (我吸 → 他抽). A common word such
  as 的 or 了 deleted and inserted within one clause is shown as one move even when it is two
  errors. A change of order that the dictionary does not decide stays a plain replacement or
  an order error as the words fall (是真 → 真是; 太不好 → 不太好 is a plain replacement). The
  dictionary's longest-first division can make a wrong word of two tokens the tagger kept
  apart when one of them is not a function word (人 | 才 → 人才).
- **Codes.** A word the tag reads as another word than the vocabulary's (就是 or 快要 tagged
  AUX) is read inside, as its parts. A result complement and a modal verb of the same form
  (会) are told apart by the word before it only.
- **Points.** 22 coded points cannot be output (see Coverage). A construction point is given only when the sentence
  shows the construction, so a learner sentence too broken to show it gets the word's own point
  alone, and 了 gets both of its own points (了1 1.21 and 了2 1.22) since the tool does not tell
  the two apart. A frame partner in the place its pattern gives can still be there by chance;
  the frames with the most common partners (一…就, 一…也, 也…也, 不…也, 都…了, …了…就,
  是…还是) are the most exposed to this.
- **Data.** MuCGEC's markers 没有错误, 无法标注 and [缺失成分] are no correction text and are
  skipped by `scripts/batch_m2.py`; a sentence marked correct (没有错误) is therefore not in the
  output at all, rather than written with a no-edit line.

## Files

| File | What it does |
|---|---|
| `words.py` | dictionary, function words, character alignment, word division (layer 1) |
| `edits.py` | edits between unchanged words (layer 1) |
| `moves.py` | linked moves and which part is shown as moved (layer 1) |
| `labels.py` | the type field (layer 2) |
| `written.py`, `shape.py` | the written-form test and similarity in shape (layer 2) |
| `grammar.py` | the grammar layer: class and code (layer 3) |
| `syllabus/layer.py` | the syllabus layer: grammar point and levels (layer 4) |
| `syllabus/tables.py` | the tables built from the standard, read by layers 3 and 4 |
| `parsers.py` | the Stanza models used, and LTP in place of Stanza |
| `merger.py`, `classifier.py` | the jp-errant interface |
| `words.txt`, `strokes.txt`, `decomp.txt`, `variants.txt`, `radicals.txt` | dictionary and character data (sources below) |

## Data sources

| Source | Used for | License |
|---|---|---|
| Stanza 1.15 (`gsdsimp_charlm`, `gsdsimp_electra-large`), or LTP 4.2 | word division and tags | Apache 2.0 |
| CC-CEDICT (release of 2025-12-13) | words | CC BY-SA 4.0 |
| OpenCC | traditional and Japanese forms | Apache 2.0 |
| pycorrector (`stroke.txt`) | strokes | Apache 2.0 |
| CJK Decomposition Data | components | Apache 2.0 |
| Unicode Character Database 18.0 (`EquivalentUnifiedIdeograph.txt`, `CJKRadicals.txt`) | radicals | Unicode License v3 |
| pypinyin | readings | MIT |
| GF 0025-2021 (国际中文教育中文水平等级标准) | layers 3 and 4 | standard |
| ivankra/hsk30 | the vocabulary list in digital form | MIT |
| elkmovie/hsk30 (from Pleco) | the character list in digital form | MIT |

Each list was checked against the PDF (the scanned standard, without a text layer):

- **Vocabulary.** Of the 9,237 entries our own reading of the pages could be matched with, 88
  differed from the digital list; in all 88 the page agrees with the list (our reading was
  wrong).
- **Characters.** All 4,200 entries (3,000 characters and the 1,200 of the handwriting lists)
  were compared with the page: 3,895 by matching the printed character against drawings of the
  listed one, the other 305 by eye. No entry differs from the page.
- **Grammar points.** Our reading of the appendix was compared with the digital copy of
  ivankra/hsk30 where the two could be aligned (415 points). Of the 8 differences, 5 were our
  misreadings, corrected in `parse_syllabus.py` (十 read as 千 in 1.07; the dash of four affix
  points read as 一); in the other 3 the page agrees with our reading.
