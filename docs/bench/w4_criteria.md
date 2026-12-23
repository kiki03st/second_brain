# Outside check on LongMemEval: criteria (fixed before the data is read)

## Why

Three quarters of what stage 3 gained come from two rules that act on dated notes, and those notes were written by
this project. The rules may hold on such notes only. LongMemEval (Wu et al., ICLR 2025) has dated chats and questions
made by others, with a kind of question that asks for the latest state (knowledge-update) and one without an answer.

**Nothing is chosen on it.** The harness of the search stays what `docs/bench/w3.md` says, whatever comes out.

## Data

- `longmemeval_s_cleaned.json` from the official dataset page
  (https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned, MIT). Its sha256 is taken from the official file list and
  written into `bench/w_data.py` before the file is parsed. The file is not committed.
- 500 questions, each with a history of its own of about 40 to 50 sessions. One store per question, one memory per turn,
  the day of the session as its date, the date of the question as "now".
- A right memory is a turn the data marks with `has_answer`. **For knowledge-update only the marked turns of the newest
  marked session count**: the older ones hold what no longer holds. This is stricter than the recall of the paper and is a
  choice made here. A few of these questions ask for the earlier state and will be counted wrong.
- Questions with an id ending in `_abs` have no answer. A question without a marked turn is left out and counted.

## What is measured

Code: `bench/w_outside.py`, configurations `runs/w4/outside_finals.json`.

1. **first**: the first memory is a right one. Questions with an answer only, no decision involved. This is the clean number
   for the rules.
2. **right**: the harness is right after deciding to answer or to refuse. The decision is the one fitted on LoCoMo, unchanged.
   LoCoMo has 23% questions without an answer, LongMemEval 6%, so a loss here is expected for every configuration alike.

Reported for all questions, for each kind, and for the questions that carry a cue for the latest state.

| configuration | why |
|---|---|
| baseline | R1 final harness |
| baseline + series, baseline + nametag | each rule (second version) without anything learned |
| stage 2 winner | rank_trees + gate_all |
| final harness | `simple, round 2` of stage 3 |
| final harness without the rules, without the window | what each part brings |
| best, round 2 | the runner-up with source_gate and blank_gate |

## Verdicts

- **A rule holds outside** if it moves at least five first memories to or from a right one and more become right than wrong;
  it is *confirmed* with p < 0.05 (exact sign test), it *fails* if it breaks as many as it fixes, and it is *not tested* with
  fewer than five.
- **The final harness holds outside** if its `first` over all answerable questions is above that of the baseline with
  p < 0.05, and not below that of the stage 2 winner.

## Expected

| what | guess |
|---|---|
| baseline, `first`, answerable questions | 0.42 |
| final harness against the baseline, `first` | +0.03 |
| final harness against the stage 2 winner, `first` | +0.01 |
| series, on knowledge-update | +0.04, about 3 of 72 questions; most of these questions carry no cue, so the rule stays silent |
| nametag | 0, chats rarely hold one-line name tags |
| window, on temporal-reasoning | +0.01 |
| final harness against the baseline, `right`, no-answer questions | +0.10 |
| final harness against the baseline, `right`, all questions | +0.02 |
