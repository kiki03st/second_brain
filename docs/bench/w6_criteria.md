# Chats with an AI assistant: criteria (fixed before anything is measured on them)

## Why

`docs/bench/w4.md` and `w5.md` read all of LongMemEval with configurations chosen elsewhere. The final harness was not the
best one there: the stage 2 winner was, and sentence vectors, which did not help on the other sets, helped. In such chats the
harness mostly fails in one way: it finds the right conversation (0.82) and then puts the assistant's long reply before the
short sentence in which the user said it. So chats with an AI assistant get a choice of their own.

## Data

| | what | questions | right memories said by |
|---|---|---|---|
| LongMemEval_S (MIT) | about 48 sessions per question | 500 | user; for 56 questions mostly the assistant |
| BEAM 100K and 500K (CC BY-SA 4.0, arXiv 2510.27246) | 55 long chats, 270 to 1,420 turns | 1,090 | user; summaries and some facts: both or assistant |
| ConvoMem (CC BY-NC 4.0, arXiv 2511.10523) | 16 users, 20 chats per question | 480 | user, one kind in six: assistant |
| BEAM 1M | 35 longer chats | at most 700 | read at the end only |

`bench/w_chats.py` holds sources, sha256 checks and conversion. Nothing of the data is committed. No Korean set of chats with
an assistant that marks the right turns was found: whatever comes out of this is **not tested in Korean**.

**Halves.** One half to choose on, one to confirm on, read once at the end with committed configurations (`CHOOSE`,
`CONFIRM`). LongMemEval: sets with odd and with even numbers. BEAM: chats in sha256 order, by turns. ConvoMem: users in
sha256 order, by turns. Choosing 1,043 questions, confirming 1,027. The 1M chats of BEAM are a second confirmation.

**Not all of it is unseen.** Thirteen configurations have been read on all of LongMemEval, both halves, so its confirming half
is only fresh for what is new here. BEAM and ConvoMem are new: of their confirming halves only the numbers of questions per
kind have been read. In the choosing halves I read the wording of the questions, who said the right memory, how many days
lie between question and memory (LongMemEval), and the mistakes of the stage 2 winner on one set of LongMemEval.

## Measured

- `first`: a right memory stands first; questions with an answer. Rankings are chosen by it. **C3** is its mean over the three
  data sets, each counting the same.
- `right`: right after deciding to answer or to refuse; all questions. The decision is chosen by it.
- On the side: a right memory among the first five; the first memory said by the assistant; for LongMemEval, whether the
  first memory holds the words of the answer, whoever says it. The labels count an assistant's reply that repeats the user as
  wrong; the last number tells how much of a gain is only that.

Five folds by whole groups (question, chat, user). Whatever is fitted is fitted without the fold it is judged on. The choice
between configurations is made strictly inside the folds. Intervals: 95% cluster bootstrap over groups.

## Techniques

Alone, on the baseline (R1 final harness, no learning):

| name | in one line | from | guess, C3 |
|---|---|---|---|
| nohand | no score from a question to the reply after it. Among people the reply holds the fact, here it does not | | +0.03 |
| nodisc | no discount for words that are only asked about | | -0.005 |
| who | the question tells whose words are wanted ("you recommended", "our last chat": the assistant; else the user); turns of the other one count 0 to 0.75 | AdaMem routes by names, 2603.16496; MemRouter boosts a named speaker, 2605.00356 | +0.07 |
| role | control: the assistant's turns count less, whatever is asked | | +0.05 |
| frame | words about the talk itself ("remind me", "walk me through the order in which I brought up") leave the query | | +0.03 |
| words | each word weighs as much as such words are found in right memories, learned here | term necessity, Zhao and Callan 2010 | +0.03 |
| len | BM25's b 0.3, 0.75, 1 | | +0.02 |
| own | average length and idf counted per role | | -0.01 |
| pair | a user's turn and its reply are one text | D-ACR, 2612.01976 | -0.02 |
| lend | the reply's words count for the user's turn, 0.1 to 0.5 each | BM25F with the reply as a field | +0.01 |
| passage | the best 50 or 100 words of a turn | MaxP, Dai and Callan 2019 | +0.03 |
| segment | the best run of turns in a session (tau 0.6, theta 1) lifts its turns | D-ACR | +0.01 |
| session | BM25 of the whole session | EdgeMem, stage 1 | +0.01 |
| newest | among equal evidence the newest, for every question, not only for "now" | | +0.01 |
| when | "two weeks ago", "last Friday" as days | rules; LongMemEval does it with a language model | +0.005 |
| fact | how likely a turn is to answer anything, learned here | 2606.20954 | +0.03 |
| vec_blink, vec_bekko, vec_amgix, vec_shimmer | static vectors in the list | w5 | +0.02 each |
| read_hs, read_ms, read_lupe | a small free model reads question and turn together and orders 30 candidates | hs-rerank-1 (MIT, made for agent memory), ms-marco-MiniLM-L6-v2, lupe-multilingual-reranker-small (Apache-2.0) | +0.12, +0.05, +0.08 |
| read_a8m | the same with an encoder that reads them apart | w5 | +0.05 |

Ideas of our own, looked up before measuring:

| name | in one line | closest known work | guess, C3 |
|---|---|---|---|
| back | a reply that matches because it repeats the user hands its score back to the user's turn before it | Memory Echo (2610.17763) keeps one record per source, from links written when storing; here the source is read off the words | +0.05 |
| ack | an assistant opens by acknowledging what it was told ("Congratulations on finishing the 5K"). These first two sentences become an index entry of the user's turn | not found | +0.02 |
| echoed | words of the user that the reply takes up again count double: the listener shows what the turn was about | not found | +0.005 |
| said | how much of the question one first-person sentence of the user holds, questions and requests left out | fact extraction does it with a language model | +0.04 |
| twin | a turn loses when a later turn of the same speaker holds the same words of the question | the harness's rule for "now", made into a sign | +0.01 |

Learned rankers, fitted on the choosing halves:

| name | what | guess, C3 |
|---|---|---|
| trees_old | the trees of stage 2 with their own signs, fitted here | +0.12 |
| trees_new | with the signs above, no neural model | +0.17 |
| trees_read | with the reader's score too | +0.22 |
| linear | one weight per sign | +0.10 |

Candidates for readers and learned rankers: the 20 best turns of the user and the 10 best of the assistant by the sum of the
shares of BM25 and blink. A reader sees the best 150 words of a turn.

Then **all combinations** of the techniques that gained at least 0.005 (best setting of each), the ten best shown; and the
decision to answer (always; the harness's thresholds; the logistic model with the signs of the harness; with signs of roles
and reader).

## Finals and verdicts

Committed before the confirming halves are read: the best without learning, the best learned without a neural model, the
best of all. Compared with the baseline, the final harness and the **stage 2 winner, the best known so far for such chats**.

- Alone: *pass* if the 95% interval of the difference in C3 lies above 0 and no data set loses more than 0.01; *candidate* from
  +0.005 with the same floor; else *fail*.
- **A final earns its place** if on the confirming halves it beats the stage 2 winner in `first` with p < 0.05 (sign test over all
  three sets), its interval lies above 0 and no data set loses more than 0.01. The same for `right`.
- **Does it carry over?** The learned rankers are also fitted on two data sets and read on the third. A gain that holds only
  where the ranker has seen the same kind of data is reported as such: LongMemEval and ConvoMem are written by language
  models and have a style of their own.

## Expected

| | choosing | confirming |
|---|---|---|
| baseline, `first`: LongMemEval, BEAM, ConvoMem | 0.42, 0.45, 0.40 | same |
| stage 2 winner, C3 | 0.48 | 0.48 |
| best without learning, C3 | 0.55 | 0.54 |
| best learned without a neural model, C3 | 0.61 | 0.59 |
| best of all, C3 | 0.66 | 0.64 |
| best of all, mean of `right` | 0.62 | 0.60 |
| fitted on two sets, read on the third: share of the gain that is left | | two thirds |

## Added after the first results on the choosing halves (before any of it is measured)

The single techniques and the combinations without readers have been read on the choosing halves (`runs/w6/singles.json`,
`runs/w6/combos.json`), the confirming halves have not. `who` is the largest effect by far. Its mistakes were then read on
beam_a2, lme_01 and cm_a2, and the wording of the right memories behind requests in the choosing halves. What they show:

- **A new request is not a question about the past.** "Any suggestions for Denver?" wants what the user once wished for ("I
  love the music there", "Always give durations when I ask about wellness"), and the harness finds what the user once *asked*.
- A question about the state of things ("What is my current ...?") wants the turn that tells of the last change.
- A turn often leaves out what it is about, because the turn before named it.

So four more ideas of our own. A question is a *request* (wants something new), about the *past* ("did I say", "have we
discussed") or about the *state* of things (the rest), by rules (`brain/calc/w6/asks.py`).

| name | in one line | closest known work | guess, C3, on top of `who` |
|---|---|---|---|
| wish | for a request, turns in which the user states no wish, liking, habit or standing order count 1 - w (0.3, 0.5, 0.7) | MemFlow (2605.03312) sends a query to one of seven memory operations, one of them the profile, with a language model | +0.02 |
| askfor | the discount for words only asked about holds for requests, not for the past or the state | | +0.02, `nodisc` alone brings that |
| change | for a question about the state, turns that tell of no change ("moved to", "now", "instead") count 1 - w (0.2, 0.35, 0.5) | the harness's rule for "now" | +0.01 |
| carry | words of the user's turn before count w each (0.1, 0.25, 0.5) | context added when storing | +0.005 |

The same go to the learned rankers as signs: guess +0.02 for trees_new.

A reader takes part in the combinations as a last step: the 30 candidates are ordered by the shares of the rules' score and of
the reader's probability, w against 1 - w (0.3, 0.5, 0.7, 0.9).

`nodisc` failed alone (-0.0002) and gained on top of `who` (+0.0215 in C3, BEAM +0.0865, LongMemEval -0.0169); it was let into the
combinations for that reason. This is a choice made after a look, on the choosing halves only.

**A fourth final**: the best with a reader but with nothing fitted on these chats. It tells most about chats of another kind.
The four finals are the best without learning and without a reader, the best learned without a reader, the best with a reader and
nothing fitted here, the best of all. With four finals instead of three the bar for "earns its place" stays p < 0.05 for each; a
Bonferroni bar (0.0125) is reported next to it.

**Do BEAM's chats overlap?** Checked on texts and questions only: of the 90 chats of 100K, 500K and 1M no two share more than
one turn of twelve words or more, and one question stands in two chats (500K-23 and 1M-23). No two have the same seed. The
halves are independent.

**Measured so far (choosing halves).** On top of `who`: wish +0.014 (pass), askfor +0.020 (LongMemEval -0.017: fail), change and
carry nothing. trees_new with the new signs 0.579 instead of 0.565.

## Added after a look at the readers on the choosing halves (before any of it is measured)

hs and ms had been read on all choosing sets but beam_a1. The kinds they leave worst are requests and facts that changed. For
requests the right memory is often not among the 30 candidates (reach in BEAM 0.61); with the 10 best turns that state a wish it
is 0.87. For changed facts the readers prefer the older turn, which says it all, to the newer one, which says only what changed.

| name | in one line | guess, C3, on top of the rules with hs |
|---|---|---|
| wider | for a request the 10 best turns that state a wish are candidates too | +0.01 |
| reask | for a request the reader is asked what the user prefers or always wants about it, by a fixed sentence around the question; two wordings | +0.01 |
| fresh | for a question in the present or perfect tense ("do I", "have I", "what is my"), the newest among those within a share (0.5, 0.7, 0.9) of the best goes first | +0.015 |

## The finals (fixed before the confirming halves are read)

`runs/w6/finals.json`. C3 on the choosing half, cross-fitted (`runs/w6/choosing.json`), and my guess for the confirming half:

| final | what | `first`, choosing | guess, confirming | answers |
|---|---|---|---|---|
| rules | who 0, no discount for words asked about, wish 0.7, ack, echoed; in the list passage 0.8, bekko 0.4, shimmer 0.6, said 0.2 | 0.511 | 0.50 | always |
| learned | trees with all signs, no reader | 0.579 | 0.565 | always |
| rules and a reader | the same rules, then hs-rerank-1 orders the 10 best of them, weight 0.5, requests reworded | 0.573 | 0.565 | always |
| learned with readers | trees with all signs and the marks of hs-rerank-1 (reworded), ms-marco-MiniLM-L6-v2 and the encoder a8m | 0.627 | 0.61 | model with the readers' marks |

- How they were found: the sweep over all combinations of what gained alone gives the rules (`runs/w6/combos_readers.json`; all five
  folds choose the same nine). There a reader takes part with the weight that is best on the baseline, 0.9. On good rules 0.5 is
  better, and reading the 10 best does as well as reading all 31. Both were looked up afterwards on the choosing half, wish 0.7
  instead of 0.5 too. The numbers above flatter by that much.
- lupe is left out: on all choosing sets it is worse than hs-rerank-1 on the same rules and lowers the trees by 0.012 to 0.022.
- The four ways to answer or refuse were compared by `right`. The third final stays at "always", so that nothing in it is fitted here.
- Two more are read along and are no finals: the speaker rule alone, and five of the rules with the reader.
- BEAM 1M, `first`, guess: baseline 0.05, stage 2 winner 0.10, rules 0.36, learned 0.40, rules and a reader 0.41, learned with readers
  0.46.
- Fitted on two data sets and read on the third, guess for C3 on the confirming half: learned 0.45, learned with readers 0.47. The
  rules do not change.

## Added after the confirming halves were read, before BEAM 1M is

The finals with a reader read the best of at most 40 candidates, 20 turns of the user, 10 of the assistant and for a request 10 with a wish,
found by BM25 and one table of vectors (blink). Of the ten best turns by the rules themselves only 0.73 to 0.88 are among these. Whoever uses
the rules would simply let the reader read their ten best. So that is measured too, `runs/w6/direct.json`: five rules, no blink, the ten
best of all turns read, weight 0.5. On the choosing half C3 is 0.563 against 0.567 with the candidates (+2 -5 questions, p 0.45).

- It is no final. On the confirming halves it is a second look.
- BEAM 1M has not been read by any configuration. Guess there: 0.005 below "five rules and a reader".
