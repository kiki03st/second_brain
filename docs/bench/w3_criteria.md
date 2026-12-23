# Stage 3: ideas of our own: criteria (fixed before any of them is measured)

Data, measure, baseline and verdicts are those of `docs/bench/w1_criteria.md`. Code:
`brain/calc/w3/` (formulas), `bench/w_new.py` (arms and signs), `bench/w_rules.py` (rules),
`bench/w_run.py` (`window`), `bench/w_techniques.py` (`STAGE3`), `bench/w_novel.py` (on top of stage 2).

## Where the ideas come from

Stages 1 and 2 weigh evidence better. They treat a question as a bag of words. The mistakes that are left
are mostly not about weights. A question has parts with different jobs, and a memory search that knows
the job of a word can do more with it:

- **topic** words say what it is about and should be in the memory,
- **slot** words name the gap ("the name of", 시점, 금액) and are often not in the memory,
- **cues** (yesterday, last, now) say which one of several memories is meant,
- **predicates** change from telling to telling.

The brain makes the same split. It predicts what it is about to see and is surprised by what is
missing (predictive coding), it rejects a wrong memory by recalling the one that contradicts it (recall
to reject), and a cue works less the more memories hang on it (cue overload).

## The ideas

"Closest known work" is the nearest thing found in two rounds of web search and in what I knew. "Not
found" means not found, not proven new.

| # | idea | in one line | closest known work | tested as |
|---|---|---|---|---|
| 1 | prediction error | learn without labels which words of a question its memory holds, and refuse on surprise | term necessity prediction (Zhao and Callan 2010; Le Zhao's thesis also uses a term's history), with relevance labels and for ranking. As a sign for refusing: not found | expect_rank, expect_gate |
| 2 | blank check | the sentence that matches must hold something new to put in the gap, a number or a time | expected answer types in question answering | blank_rank, blank_gate |
| 3 | recall to reject | a missing question word whose opposite is there is evidence against | the antonym category of SQuAD 2.0; entailment models that reject answers. A dictionary as a sign for refusing: not found | opposite_gate |
| 4 | asked before | a reply to a turn that asked the same holds the answer, and the turn before that question did not | doc2query writes such questions with a neural model; the harness hands a question's evidence to its reply. The second half: not found | echo |
| 5 | given and new | a turn carries the words of the turns before it, and counts by how much new it adds | decayed history in conversational search; the TREC novelty track; the given-new contract (Haviland and Clark) | given_new |
| 6 | end of a series | "the last time" means the newest memory that shares the topic, where topic leaves out cue, predicate and slot | stores that link versions when they write (MemStrata, MEMOIR, Supersede). Choosing at question time by topic: not found | series |
| 7 | name tag | a first memory that only says what somebody is called is a key, not an answer | two-hop search. **Third version of the hop that earlier rounds removed**; new is the trigger | nametag |
| 8 | time as a cue | a time window is worth what it leaves out, like the idf of a word; its own words leave the query | temporal language models (Li and Croft; Berberich et al. 2010); cue overload (Watkins and Watkins 1975). The window's idf: not found | window |
| 9 | pattern separation | count a word's rarity among the ten best candidates, not in the store | re-ranking inside the first results; the idea itself only in neuroscience | split |
| 10 | vote | refuse when the arms disagree about the first memory | query performance prediction for fusion. For refusing: not found | votes_gate |
| 11 | first mention | a word belongs to the memory that brought it up | MemoryBank starts a memory's strength at its first mention. For ranking: not found | first |
| 12 | self-quiz | the store asks itself its own sentences, with and without the memory, and learns when to refuse | not found | not tested: it replaces labels, it does not raise accuracy where labels exist |
| 13 | swapped twin | ask the same about the other speaker; the better match owns the fact | in stage 1 as the sign `contrast` | already in gate_all |
| 14 | error and erasure | a contradiction costs twice a gap (coding theory) | errors-and-erasures decoding | through 3 and `clash` |
| 15 | power index | the share of term subsets a memory wins (Banzhaf) | RankSHAP | the sign `stable` is close |
| 16 | random match | the chance that a stranger matches as well, corrected for relatives (forensic genetics) | Balding and Nichols | the tail signs are close |
| 17 | scenes | cut a talk where the topic changes and search scenes | text segmentation | not tested: the session arms lost in stage 1 |
| 18 | triangulation | date an undated statement by what was said around it | - | not tested: every memory here has a date |
| 19 | two processes | familiarity and recollection as separate signs | dual-process theory | `rem` and `sentence` are such a pair |
| 20 | hollow turns | small talk gets less | - | inside 5 |
| 21 | overwriting | the newest of equal evidence wins without any cue | MemStrata | not tested: in a talk equal evidence is often one shared word |
| 22 | kin | a rival that is the neighbour or a copy of the first memory is no rival | - | not tested: two dozen questions at most |
| 23 | lag curve | how much evidence spreads to turns further away | the temporal context model of memory | the trees read the turns before and after; 5 goes three back |

## What had been seen

The ideas were chosen after reading mistakes on the selection sets, so gains there are partly hindsight.
The fresh sets and the nested choice are the check. Seen by then:

- The mistakes of rank_trees + gate_all on the selection sets, by kind of question. combo2: 38 answerable
  questions refused, 28 wrong first memories, 17 of 45 no-answer questions answered. LoCoMo: 148, 270, 83
  of 223. KorQuAD: 1, 354. News: 28, 13, 44 of 257. KLUE: 72, 12, 199 of 263.
- combo2: the missed "latest" questions have the newest memory of a series at rank 2 to 8. No multihop
  question is right, and the first memory is often a name tag. In four of six missed questions with a
  window the right memory is the closest in meaning inside it. "4월" left a "4" that matched "주 4일제".
- LoCoMo: of 403 missed answerable questions, 45 have the right turn two after the first one, 29 two
  before. The turn between often asks what the question asks.
- KLUE: the answered no-answer questions lack slot nouns (분야, 이름, 금액) and real signals alike. About 8 of
  26 read hold an opposite. The learner's dictionary lacks some of those pairs, so
  `brain/calc/w3/opposite.py` adds 164 everyday ones from general knowledge. Six of them (판매/구매, 허용/금지,
  옹호/비판, 승리/패배, 처음/마지막, 시작/끝) were noticed missing while reading.
- What the rules act on was looked at without labels: 25 name tags in combo2, 51 questions for the
  latest there and 32 in LoCoMo, the opposites found per set. No accuracy of any idea was computed.
- combo2 test, LoCoMo test and Ko-RealtimeQA 09..11 have been reported in stages 1 and 2 for other
  techniques. None of the new ideas has been run on them.

## Definitions

- **expect.** r(t) is the probability that question word t is in the memory BM25 finds first. A logistic
  regression reads the word's class, its place, and whether it closes the question or stands next to the
  question word (16 features). The word's own past in other questions is mixed in with weight 4. No label
  is read. A question's fold is left out; a test set uses what its selection set taught. expect_rank:
  BM25 with the Robertson and Sparck Jones weight idf + logit r, or idf x r. expect_gate: sum of -ln(1 - r)
  over the missing words, the share of that sum avoided, the largest single one, and the z-score of the
  number of words found.
- **blank.** Number questions (몇, 얼마, how many, or a closing amount noun) and time questions (언제, when, or a
  closing time noun). The share of the question covered by the best sentence that holds a number or time
  the question does not name itself. A "when" is left alone in stores with dates, where every memory has
  its own. blank_gate: whether the question has such a blank, that coverage over the best sentence's, and
  whether a number stands before the word that is counted.
- **opposite_gate.** The question's weight on words that the first memory lacks and whose opposite it holds:
  in the memory, and in its best sentence.
- **echo.** For a reply: the question's weight found in the question it answers, or at half in the
  replier's turn before that; times 1 if the kinds of question agree (when, who, how many, ...), else 0.5.
  `stale` is the same for the turn before the question and is subtracted.
- **given_new.** Coverage with words of the three turns before, faded by 0.5 per turn, times n / (n + median n)
  for the idf mass n of a turn's words that neither the question nor the two turns before hold.
- **series.** Questions with 지금, 최근, 바뀌다, now, latest and so on (the harness's cues) or 마지막, last time, most
  recent; stores with dates only. Topic words are weighted by idf + logit r. Among the memories with at
  least a share of the best topic coverage the newest is put first.
- **nametag.** If the first memory is one short sentence that gives a name and the question does not ask for
  one, the best memory that holds the name is put first. The two together count for coverage.
- **window.** A window that holds every memory is dropped. *strip*: the words of the time leave the query.
  *sense*: and inside the window memories rank by BM25 share plus closeness in meaning. *cue*: and the
  window counts like a matched word with idf ln((n - w + 0.5) / (w + 0.5) + 1), n memories, w inside.
- **split.** BM25 with the idf counted among the k best memories; only those get it.
- **votes_gate.** The share of 13 arms whose best memory is the first one, and the share of its best rival.
- **first.** The share of the question's weight on words a memory was the first to hold.

## Tests

1. **Alone**, on the baseline, as in stage 1: 13 entries, 29 settings, the setting chosen per fold on the
   others.
2. **On top of the stage 2 winner** (rank_trees + gate_all, M5 0.7412). An arm is one more thing the trees
   read, a sign joins the refusal model, `window` comes before the ranking, `series` and `nametag` after
   it. `series` and `window` keep the setting that was best on all folds in test 1. Measured: every idea by
   itself, all together, all but one, and 1792 combinations in all (`bench/w_novel.py`).
3. **Choice.** *best* and *simple* as in stage 2, chosen for each fold on the other four; *simple* is the
   fewest ideas within 0.002 of *best*.
4. **Fresh sets**, read once after the finals are committed: t3_kq, t3_kl, t3_talk. Finals: the stage 2
   winner; *best* and *simple* chosen on all folds; and, on top of the stage 2 winner, up to five single
   ideas that pass or are candidates there, best first.
5. **combo2 test** is the only check for series, nametag and window, which act on notes with dates. It is
   reported as seen before, though not for these ideas.

Verdicts for tests 2 and 3 use the same thresholds with the stage 2 winner in place of the baseline.
The final harness of the search is *best* if its nested difference to the stage 2 winner is a pass or a
candidate and its mean on the fresh sets is not below that winner's; otherwise the stage 2 winner stays.

## Expected effects

M5 differences, guessed now. The gates alone include what `gate` gave in stage 1 (+0.0024).

| idea | alone, against the baseline | on top, against the stage 2 winner | where it should show |
|---|---|---|---|
| expect_rank | +0.002 | +0.001 | KorQuAD |
| expect_gate | +0.006 | +0.003 | KLUE, news |
| blank_rank | +0.001 | 0.000 | KorQuAD |
| blank_gate | +0.003 | +0.001 | news, KLUE |
| opposite_gate | +0.003 | +0.001 | KLUE |
| echo | +0.003 | +0.002 | LoCoMo, +0.015 there alone |
| given_new | +0.002 | +0.001 | LoCoMo |
| series | +0.003 | +0.003 | combo2, +0.015 there |
| nametag | +0.005 | +0.005 | combo2, +0.025 there |
| window | +0.003 | +0.003 | combo2, +0.015 there |
| split | +0.001 | 0.000 | KorQuAD |
| votes_gate | +0.005 | +0.002 | KLUE, news |
| first | +0.001 | 0.000 | LoCoMo |

| what | expected |
|---|---|
| all ideas on top of the stage 2 winner | +0.012 |
| nested *best* against the stage 2 winner | +0.010 |
| nested *best* against the baseline | +0.031 |
| mean over the fresh sets, *best* against the baseline | +0.024 |
| mean over the fresh sets, *best* against the stage 2 winner | +0.002 (they hold no notes) |
| combo2 test, *best* against the stage 2 winner | +0.03 |

## Deviations

1. **A second round was added** after tests 1 and 2 (`runs/w3/stage3_alone.json`, `stage3_top.json`) and
   before any fresh set or the combo2 test was read. Its criteria are below and were committed before it
   was measured.
2. **Which choice of round 2 becomes the candidate**, decided after round 2 was measured and before a
   fresh set or the combo2 test was read. *best* has the higher nested M5 (0.7683 against 0.7622 in round 1)
   but loses 0.0052 on the news, 4 questions of 770, and the floor is 0.005. The rules did not say what then.
   The floor stands. The candidate is the choice with the highest nested M5 among those that pass: *simple* of
   round 2 (0.7651, +0.0239 [+0.0134, +0.0349]). It joins the finals, and so does the smallest set that
   explains most of the gain on the notes, series + nametag + source_gate (second versions). *best* of round 2 is
   run and reported all the same.

## Round 2

What round 1 showed, and what follows from it. The mistakes of the round 1 winner on combo2 and every move of
the series rule on combo2 and LoCoMo were read for this.

| seen | so |
|---|---|
| On top of the stage 2 winner the name tag answers 11 of 17 multihop questions, and the refusal model lets 8 more no-answer questions through (28 to 20 of 45). A rule brings a right memory with little coverage, and the model learns to trust little coverage. With votes_gate the loss is gone: few arms vote for what a rule brings, so the model can tell the two apart. | **source_gate**: tell the refusal model which rule, if any, put the first memory there. This is source monitoring, how a mind judges a memory by how it came. Closest known: typed memories with provenance (MEMIR). The path of a retrieval as a sign for refusing: not found. |
| The series rule moved 18 first memories in LoCoMo and was right once. 11 of 32 questions for the latest name a date ("recently in May 2022"). Most of the others moved to a turn with less than half of the topic. | **series**, second version: not when the question names a date; members hold at least half of the topic. |
| Two of the missed multihop questions ask about a change (바뀌다), so only the series rule looked at them and it stopped at a name tag. | **nametag**, second version: tried after the series rule too. |
| echo and given_new are empty on the notes and still moved combo2 by -0.023 and -0.017: one set of trees serves all sets, and any new column reshuffles its splits. Differences of single ideas on top of the trees below about 0.005 say nothing. | **committee**: eight tree models, each fitted on questions drawn with replacement and shown half of the columns per split, answer with their mean. Known: bagged boosted trees for ranking (Ganjisaffar, Caruana and Lopes 2011). |

Measured (`python -m bench.w_novel` with `runs/w3/round2_settings.json`): the arms of stage 3 all or none x window
x committee x (no rule; series, nametag or both, each with and without source_gate) x any subset of the
four sign groups = 2 x 2 x 2 x 7 x 16 = 896 combinations, chosen from and judged as in test 3. Share 0.6 and
window `strip` stay as round 1 chose them. The floor of one half and the committee of eight have no other
setting.

| what, in M5 against the stage 2 winner | round 1 | expected in round 2 |
|---|---|---|
| committee alone | - | +0.003 |
| all ideas together | +0.0206 | +0.026 |
| the same without source_gate | - | 0.002 less than with it |
| the same without the committee | - | 0.003 less than with it |
| nested *best* | +0.0210 | +0.025 |
| LoCoMo, both rules only | -0.0041 | 0.000 |

Finals, in place of those named above: the stage 2 winner; *best* and *simple* of round 1; *best* of round 2;
and series, nametag and window (round 1) alone on top of the stage 2 winner. The final harness of the search is
the round 2 *best* if its nested M5 is at least that of round 1, otherwise the round 1 *best*; the rule for
staying with the stage 2 winner holds as written above.
