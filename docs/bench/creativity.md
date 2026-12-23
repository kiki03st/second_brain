# Creative thinking: results

The criteria, the pass marks and the guesses were fixed before anything was measured: `creativity_criteria.md`. This
file says what came out. `runs/creative/` holds the raw numbers. Nothing of the data of people is in the repository.

"Works" and "original" of the blind ratings are the marks of two raters who saw one mixed list and did not know which
line came from where. Originality 0 is the mean of people's answers for the same object, 1 is their spread.

## In short

One process with four settings stands behind four things people do in tests of creativity: finding new uses for an
object, finding the one word that goes with three others, naming ten words that have nothing to do with each other, and
saying the first word that comes to mind. There is no language model in it, nothing paid, and nothing is sent anywhere.

- **It has ideas that work and are new.** On fifteen objects that nobody had read before, 80% of its ideas work and 53%
  work and are more original than the average answer of people. Of people's own answers these are 93% and 45%, of a
  fixed list of popular ideas 68% and 27%.
- **Its ideas belong to the object**, at 69% of what people reach. The first engine failed at this and was repaired.
- **It does more than repeat.** 37% of these ideas no text it read says of the object. They work a little less often
  (72%) and are the most original.
- **It judges originality much as people do**, at 0.50 and 0.56 on objects it did not learn from. The usual automatic
  score reaches 0.14 on the first of the two.
- **It connects what is far apart.** With all the time it wants it solves 92% of 144 remote associates problems. Its
  simulated people, who are held to the limits of people, solve 40% in half a minute, real people 54%. What is hard for
  people is hard for it (0.46).
- **Its people are like people.** They name ten words as far apart as real people do (78.5 against 78.1), are held up by
  a wrong start and come loose after a break, and their later ideas are more original, though only a little.
- **Not everything passes.** People name more of a plain list of popular ideas than of the engine's (C1, H3). Cutting
  the switch does not cost what it should (F3). The distances of first associations miss the mark by 0.001 (E1). With
  the engine in use the order effect does not show on the six objects of the first confirmation (F1); on 153 others it
  does.

## The first engine against people, read once

The confirming parts were read once, with the committed engine 8992aac. "Expected" was written down before.

| | what was measured | pass | expected | measured | |
|---|---|---|---|---|---|
| A1 | three cues, right answer first, 144 problems | 0.54 (people in 30 s) | 0.68 | **0.917** [0.875, 0.958] | passes |
| A2 | what is easy for people is easy for the model, rank correlation | 0.25 | 0.40 | **0.463** [0.319, 0.596] | passes |
| A3 | the commonest wrong answer of people is among its first ten guesses, 29 problems | 0.40 | 0.44 | **0.414** [0.241, 0.586] | passes, barely |
| B1 | how original people find an answer, five unseen objects, 3,390 answers | 0.40 | 0.40 | **0.503** [0.468, 0.535] | passes |
| B2 | the same, uses of a bowl from another laboratory, 3,379 answers | 0.35 | 0.35 | **0.402** [0.377, 0.425] | passes |
| B3 | valid against invalid answers, area under the curve | 0.70 | 0.70 | **0.828** [0.767, 0.884] | passes |
| C1 | of its first twenty ideas, named by people too | 0.40, and above the best single list on five of six | 0.42, second half fails | **0.500** [0.417, 0.608], best list 0.625, above it on 0 of 6 | half |
| C2 | blind rating: works; originality | 0.70; not below people | 0.74; +0.10 | **0.846** [0.771, 0.917]; **+0.15** [0.02, 0.28] | passes |
| D1 | ten words as different as possible: mean and spread | within 2 of 78.1 and 6.8, 0.90 of the words | passes | **78.5** and **5.9**, 0.94 of the words | passes |
| E1 | first word that comes to mind, nine groups and questions: mean error; order | 0.03; 0.80 | passes, close | **0.031**; 0.967 | fails by 0.001 |
| F1 | later ideas are more original: people; model | both above 0 | fails for people | **0.033** [0.015, 0.050]; **0.013** [0.009, 0.018] | passes |
| F2 | a break helps after a misleading start; without one | above 0; at most a third of that | passes | **+0.053** [0.044, 0.063]; 0 | passes |
| F3 | cutting a stage hurts its own measure most: search, judge, switch | all three | fails on switch | search and judge yes, **switch no** | fails |
| G1 | people who differ in four settings only: uses with apart, apart with link, uses with link | all above 0 | two of three | **0.15, 0.33, -0.04** (people 0.09, 0.11, -0.13) | fails, as people do |

For comparison on B1: the usual automatic score (semantic distance) reaches 0.14 on the same answers, an embedding model
0.28, T5 trained on ratings 0.47, and GPT-3 trained on ratings 0.60 to 0.63.

Why A1 came out so much higher than on the choosing part (0.73): the 144 are the classic problems, and they use commoner
compounds.

The blind rating of C2 is valid. Both raters agree with people's own ratings at 0.79.

| 367 lines on six unseen objects | works | original | works and more original than people's mean |
|---|---|---|---|
| the model's first twenty | 0.85 | +0.15 | 0.56 |
| answers of people | 0.91 | 0 | 0.45 |
| the best simple list | 0.85 | -0.17 | 0.33 |
| things picked at random | 0.13 | -1.05 | 0.07 |

## How the first engine was put together

All of it on the choosing parts. Guesses are in the criteria file.

**One at a time.**

| link: right first / in ten | | uses: named by people | | judge: correlation within objects | |
|---|---|---|---|---|---|
| compound | 0.48 / 0.84 | what similar things became | 0.64 | fits what the object can do | 0.30 |
| neighbours in books | 0.43 / 0.63 | what anything became | 0.57 | ridge on the meaning | 0.29 |
| association | 0.28 / 0.49 | memory | 0.34 | likeness to known uses | 0.28 |
| graph | 0.06 / 0.16 | property | 0.28 | how much is said | 0.27 |
| vector | 0.02 / 0.12 | vector | 0.26 | rarest word | 0.20 |
| | | action | 0.21 | distance, the usual score | 0.18 |
| | | material | 0.10 | concreteness | 0.07 |

**All combinations, the ten best.** Link, 31 combinations, right first / in ten:

| | | | |
|---|---|---|---|
| compound, association, books | 0.750 / 0.957 | compound, books | 0.704 / 0.951 |
| and vector | 0.737 / 0.954 | compound, books, graph | 0.697 / 0.941 |
| and graph | 0.727 / 0.954 | compound, books, graph, vector | 0.697 / 0.941 |
| all five | 0.727 / 0.951 | compound, association | 0.605 / 0.941 |
| compound, books, vector | 0.707 / 0.934 | compound, association, vector | 0.602 / 0.918 |

Uses, 127 combinations, and judge, 8,191 combinations, lie close together at the top (uses 0.530 to 0.523 of the ideas
named by people, judge 0.529 to 0.527 within objects). They are in `runs/creative/rounds.json`. The engine kept the
smallest set that was as good.

**Ideas of our own.** Eleven were tried, eight of them before a guess was written. Kept: directions of meaning for size,
wear, metal and glass; how easily a word comes to mind at all; what just came to mind brings what goes with it, for one
step only; a wrong idea keeps coming back until a break; what a very similar object became counts most; a common word
comes to mind because it is common, so that counts against it. Left out: changing the object first, popular words in
link, two ways at once, obscure traits.

## The flaw: the ideas did not depend on the object

The first engine passed half of C1 and all of C2, and it was still not what it should be. It gave nearly the same ideas
whatever it was asked about. C1 did not see it, because C1 was badly chosen (my mistake): a fixed list of what people
say most, the same for every object, passes it better than the engine.

| | choosing objects | six confirming objects |
|---|---|---|
| of the first twenty ideas, named by people for this object | 0.48 | 0.50 |
| the same ideas, named by people for the other objects | 0.48 | 0.42 |
| two lists of twenty have in common | 0.45 | 0.35 |
| one fixed list for every object, named | 0.57 | 0.63 |

Of people's own favourite answers 0.69 are named for this object by other people and 0.34 for another object, and two of
their lists have 0.12 in common.

## The repair

The measure is H1: named by people for this object minus named for the others. "Works", originality and "both" (works
and is new) come from the marks of blind raters where there are any (1,564 ideas) and from a model of these marks where
there are none. All of it is on the choosing objects, each left out of what is learned. The rows were made again with
the final memory and marks (`runs/creative/repair.json`), so they differ a little from what the choices were made on.

**The new knowledge.** 1,024 files of web text (C4, ODC-BY) were read as a stream for sentences such as "use X as a Y"
and "turn X into a Y". They gave 1,047,809 pairs of things (`brain/data/creative/served.tsv`).

**One at a time.**

| | in one line | H1 changes by | guess | works | both |
|---|---|---|---|---|---|
| nothing (H1 0.042) | | | | 0.65 | 0.50 |
| served | the text says that this object served as the thing | +0.046 | +0.08 | 0.73 | 0.53 |
| alike | the text says that things like this one did | +0.023 | +0.05 | 0.77 | 0.52 |
| hubs | compared with how strongly 400 everyday things lead to it | +0.014 | +0.04 | 0.65 | 0.49 |
| suits | the meanings are near, of a size, of a stuff | +0.011 | +0.08 | 0.64 | 0.50 |
| usual | what everything gets turned into counts less | +0.004 | +0.04 | 0.66 | 0.50 |
| trait | the strongest action that both share | -0.004 | +0.02 | 0.64 | 0.49 |

Every guess was too high.

**Together, 63 combinations, the ten best.** Guess for all six 0.17. They reach 0.114.

| | H1 | in common | works | both |
|---|---|---|---|---|
| served, alike, usual | 0.125 | 0.22 | 0.79 | 0.54 |
| served, alike, usual, trait | 0.124 | 0.22 | 0.79 | 0.53 |
| served, alike, usual, suits, trait | 0.121 | 0.21 | 0.79 | 0.54 |
| served, alike, usual, suits | 0.115 | 0.21 | 0.79 | 0.54 |
| all six | 0.114 | 0.21 | 0.79 | 0.54 |
| served, hubs | 0.111 | 0.24 | 0.75 | 0.53 |
| served, alike, usual, trait, hubs | 0.110 | 0.21 | 0.78 | 0.53 |
| served, trait, hubs | 0.107 | 0.23 | 0.73 | 0.53 |
| served, alike, usual, suits, hubs | 0.104 | 0.21 | 0.79 | 0.54 |
| served, alike, usual, hubs | 0.104 | 0.21 | 0.79 | 0.54 |

**Ideas of our own.** "Which object" is how well the idea alone tells which object people named a thing for (0.5 is
chance).

| | in one line | which object | guess | in the engine | |
|---|---|---|---|---|---|
| same job | two things are alike when they served as the same things, whatever they mean | 0.740 (by meaning alone 0.716) | 0.66 | H1 0.116 to 0.138, originality +0.02 (guess +0.1) | kept |
| what it takes | a direction of meaning learned from everything that served as the thing | 0.730, with same job 0.744 | none written | H1 to 0.161, works 0.79 to 0.83 | kept |
| contrast | every clue compared with the same clue for 400 everyday things | 0.740 | none written | H1 0.157, fewer ideas work and are new | left out |
| taken apart | the object is asked about as its stuff and its parts | 0.666 | 0.60 | as a way of its own no more original (guess +0.1), H1 0.138 to 0.127 | left out |
| gaps | a table of low rank expects uses that no text has | 0.708 | | of these ideas 0.58 work (guess 0.70), no more original than others (guess +0.3) | left out |
| artifact | things that people make serve better than what grows or lives | | | tells what works no better (guess +0.012) | left out |

**Two mistakes of mine, found on the way.** Names of two words had the frequency 0 and so counted as the rarest of all:
35% of the first twenty were such names. And among what the engine said for 463 everyday things was a car bomb, and for
the rope a noose. Explosives, instruments of execution and six more words are no longer things to make.

**The process.** With the new knowledge simulated people no longer got more original over time. Two things in the
process did not fit what is known, and both were changed: what was met twice as often now comes to mind twice as easily,
and a way through memory is left when a turn brings less than the turns before it did on average, which is how people
leave a patch of their memory (Hills, Jones and Todd 2012, 10.1037/a0027373). The six variants are in the criteria file.

**The last settings.** Among the settings whose share of ideas that work and are new is at most 0.02 below the best, the
one whose ideas belong most to the object. That is a pull of 0.4 and a strictness of 0.7, a close call against 0.3 and
0.7.

| choosing objects | named for this object | for the others | H1 | in common | works | originality | works and is new |
|---|---|---|---|---|---|---|---|
| the first engine | 0.51 | 0.43 | 0.079 | 0.43 | 0.78 | +0.39 | 0.48 |
| the engine in use | 0.40 | 0.18 | 0.221 | 0.11 | 0.89 | +0.37 | 0.62 |

Here the answers of both objects of a pair were left out of what the engines know. In the table of the flaw only those
of the object itself were, which helps the other one, so the numbers of the first engine differ.

## The repair on objects nobody had read

Fifteen new objects, 2,767 answers of people with ratings (`rebeaty/aut-multilingual`), read once with the committed
engine e239318. The first engine was run on them too, from its own commit and memory, to have something to compare with.

| | what was measured | pass | expected | measured | the first engine | |
|---|---|---|---|---|---|---|
| H1 | belongs to the object | half of what people reach (0.208 / 2) | 0.20 | **0.143** [0.065, 0.226] | 0.074 [-0.031, 0.189] | passes |
| H2 | two lists of twenty have in common | 0.20 at most | 0.13 | **0.094** | 0.31 | passes |
| H3 | named by people, against the fixed list | above it | 0.33 against 0.50, fails | **0.227** against 0.387 | 0.313 | fails |
| H4 | blind rating: works; originality; works and is new | 0.70; not below people; above the fixed list | 0.84; +0.30; 0.55 against 0.35 | **0.797** [0.71, 0.88]; **+0.42** [0.25, 0.59]; **0.533** against 0.267 | not rated | passes |
| H5 | the judge, correlation with people | 0.40 | 0.42 | **0.562** [0.536, 0.586] | the same judge | passes |

The engine reaches 69% of the difference that people reach. Fewer answers per object are known here (103 to 572), so all
"named" shares are lower than on the choosing objects, those of people too.

The blind rating is valid: both raters agree with people's own ratings at 0.72 and 0.74 (292 answers), and with each
other at 0.93.

| 736 lines on the fifteen objects | works | original | works and more original than people's mean |
|---|---|---|---|
| the engine's first twenty | 0.80 | +0.42 | 0.53 |
| answers of people | 0.93 | 0 | 0.45 |
| ten of the fixed list | 0.68 | +0.11 | 0.27 |

The engine's share of ideas that work and are new is 0.27 [0.19, 0.34] above that of the fixed list. It is weak where
the memory takes the word for something else: of its ideas for a football, which it takes for the sport ("goalkeeper",
"knuckleball"), 0.45 work.

**Does it only repeat what it read?** Looked at after the rating was known, so this is a description and no test. Of the
300 ideas 110 are said of the object by none of the 1,024 files of text. The engine carried them over from other things.

| texts that say the object served so | ideas | works | original | works and is new |
|---|---|---|---|---|
| none | 110 | 0.72 | +0.58 | 0.56 |
| one | 68 | 0.81 | +0.45 | 0.53 |
| 2 to 9 | 95 | 0.85 | +0.38 | 0.55 |
| 10 or more | 27 | 0.87 | -0.15 | 0.37 |

What was carried over works less often and is the most original. Among the best rated of these: a candle as an earring,
a mirror as a chandelier, a basket as a spaceship, a bucket as a cookie cutter, a hammer as a letter opener, a belt as a
tightrope.

## What the repair did to the rest

The confirming parts of the first round, read again with the engine in use. The judge, link, apart and free did not
change.

| | pass | first engine | engine in use | |
|---|---|---|---|---|
| C1 named by people; above the best single list | 0.40; on five of six | 0.50; 0 of 6 | **0.53**; 1 of 6 | half, as before |
| F1 later ideas are more original, model (people 0.033) | above 0 | 0.013 [0.009, 0.018] | **0.0007** [-0.002, 0.003] | **fails, passed before** |
| F2 a break after a misleading start; without one | above 0; a third | +0.053; 0 | the same | passes |
| F3 each cut hurts its own measure most | all three | not the switch | not the switch | fails, as before |
| G1 uses with apart, apart with link, uses with link | all above 0 | 0.15, 0.33, -0.04 | **0.56, 0.36, 0.65** | passes |

**F1, looked at again.** Six objects are few: from one to the next the slope runs from -0.010 to +0.030. The model's
side needs no answers of people, so it was measured on 153 everyday objects that nobody had used: **0.012** [0.010,
0.014] per place, above 0 on 81% of them. The effect is there. In people it is about three times as large, on another
scale of originality, so the two sizes can only be compared roughly.

**F3.** Without the switch a simulated person names as many kinds of things as with it. Each of the ways holds many
kinds, so staying on one costs nothing that this measure sees. It costs the ideal thinker: 0.55 of its ideas work and
are new without the switch, 0.61 with it.

**G1** passes by more than it should. In people the three correlations are 0.09, 0.11 and -0.13. Simulated people differ
in four numbers and in nothing else, no knowledge, no mood, no luck of the day, and their scores are averages of 20
problems and two objects. So their abilities hang together far more than those of people.

## How often to judge

Bringing things to mind takes time and so does judging. In 120 units of time a simulated person comes up with the most
ideas that work and are new when 33 to 50% of the time goes to bringing things to mind (1, 2, 2 and 5 things per judging
when a judging costs 1, 2, 4 and 8 of them). Judging after 40 things loses 68 to 91% of these ideas, judging after every
single one loses 0 to 26%. The first engine had its best point at 38 to 75%. This agrees with Chen and others (2025,
10.1038/s42003-025-07470-9), who found creativity highest in people whose default and control networks spend about as
much time apart as together, a weak relation that 3 of their 10 data sets show alone. It does not explain their other
finding, that more switches go with more creativity.

## Cuts in the structure

The role in the brain model says which connections each stage needs (`python -m brain create --cut A:B`). Ideal thinker,
choosing objects, first twenty ideas.

| cut | stages lost | named by a person | works | originality | works and is new |
|---|---|---|---|---|---|
| none | | 0.39 | 0.90 | +0.37 | 0.61 |
| `ctx-10d` - `ctx-10v` (medial prefrontal, ventral part) | value | 0.60 | 0.89 | -0.30 | 0.29 |
| `ctx-10r` - `ctx-10d` (medial to lateral prefrontal) | judge, value, switch | 0.54 | 0.88 | -0.48 | 0.25 |
| no single connection, the way back is the way there | switch | 0.42 | 0.91 | +0.23 | 0.55 |

What comes to mind first mostly works and is mostly what others say too. In this model the novelty comes from the choice
and not from the search. That is a property of the model and no finding about brains.

## What this does not show

- **It is about uses, words and associations.** It does not draw, compose, tell stories or solve problems of the world.
- **It carries over, it does not invent things.** Whatever it says, somebody made it out of something once. New is the
  pair of object and use. The one idea that was to go further, the gaps, gave ideas of which 0.58 work.
- **The raters are language models.** They agree with people's own ratings at 0.72 to 0.79 on the two confirming lists,
  which is above the mark set before and far from 1.
- **Whether an idea works was never tested on people.** Only the raters say so.
- **Korean is a demonstration.** Questions and answers are translated by a dictionary and by 919 names given by hand.
  Link in Korean runs on the compounds of the Korean dictionary. No public set of Korean problems with people's answers
  was found to check it.
- **The stages of the role are taken from studies of groups.** Which stage a connection carries is the document's
  reading of them. That a cut switches a stage off completely is a rule of the model; in people things get weaker.
- **One dispute is left open:** whether the default network adds the number of ideas or their originality.
