# Creative thinking: results

The criteria, the pass marks and the guesses were fixed before anything was measured: `creativity_criteria.md`. This
file says what came out. `runs/creative/` holds the numbers. Nothing of the data of people is in the repository.

The work went in six rounds and the sections follow them. What one round found wrong, the next repaired and measured
again. "In short", the table after it and everything from "The sixth round" on are about the engine in use now. The
sections before give the numbers of the engine of their time, and "the engine in use" is there the one of that round.

"Works" and "original" of the blind ratings are the marks of two raters who saw one mixed list and were not told which
line came from where. The raters are language models. Originality 0 is the mean of people's answers for the same object,
1 is their spread.

## In short

One process stands behind five things people do in tests of creativity: finding new uses for an object, saying what a
thing is like, finding the one word that goes with three others, naming ten words that have nothing to do with each
other, and saying the first word that comes to mind. No language model runs in it, nothing is paid, and nothing is sent
anywhere. Language models had a part in making it. What it holds to be a use that works and a likeness that makes sense
was learned from 1,544 and 582 marks that they gave as blind raters.

Of the 20 criteria of the last round 16 are met, three are missed and one does not count.

- **Its uses work about as often as things people name.** For 25 objects 77% of its first ideas work, 78% of the bare
  things people named, 84% of people's whole answers and 64% of a fixed list of popular ideas.
- **They belong to the object.** The twenty things that 300 simulated people say most for an object cover 17% of what
  people say about it and 8% of what they say about others. That is about half of what a group of people knows about it,
  a little less than the mark that was set.
- **What people say of anything is still the better list.** The twenty most popular things cover 20% of the answers.
  Both lists together cover 24%, so the crowd knows something the popular list does not.
- **Works and is new.** On fifteen objects nobody had read before 53% of the third round's ideas worked and were more
  original than the average answer of people. Of people's own answers that was 45%, of the better half of them 65%, of
  the fixed list 27%. Of the 300 ideas it has for these objects now 235 are among those marked then, and 56% of them are
  of that kind. In the last round the raters' marks for originality agreed too little with people's to count, and
  people's own marks show no sure lead.
- **It does more than repeat.** 37% of the ideas marked then no text it read says of the object. 72% of these worked,
  against 84% of the others. Asked of another object, the share of its ideas that works fell from 79% to 46%, with
  people's ideas from 97% to 58%.
- **Every stage does its part, by people's own yardsticks.** Without the search the crowd says less of what people say,
  without the judge fewer ideas that people had, too, without the value or the switch ideas that people mark lower.
- **It likens things more as people do than any table it reads.** The shares of what the crowd says and of what people
  say have a cosine of 0.45. The best single table reaches 0.24. But only half of its likenesses make sense to the
  raters (49%), against 60% of the bare things people say, and what the topic adds is small.
- **It judges originality much as people do**, at 0.50 and 0.56 on objects it did not learn from. The usual automatic
  score reaches 0.14 on the first of the two.
- **It connects what is far apart.** With all the time it wants it solves 92% of 144 remote associates problems. Its
  simulated people, who are held to the limits of people, solve 40% in half a minute, real people 54%. What is hard for
  people is hard for it (0.46).
- **What the default network adds is disputed, and every side of it runs.** Take out a part that helps the search, and
  the command gives the ideas under each reading of the studies, side by side.
- **The good ideas are those of a thinker without limits.** Simulated people bring up a few things at a time and run out
  of time. 67% of their first ideas work.

## What was missed on the way, and what became of it

Six of the marks fixed for the first three rounds were missed. For the fourth and the fifth round I wrote that every
mark was met, and the review after them showed that three of these passes rested on terms that favoured the engine. This
table goes through all of them. The sixth round is the last word on each.

| | missed | why | now |
|---|---|---|---|
| H1 | ideas belong to the object by half of what people's do: 0.38 | one thinker without limits was held against what many people say. Asked of a crowd it seemed to pass with 0.53, on equal terms it was 0.39 | 0.496 where 0.50 was asked (U2). **Still missed**, by less than the test can tell |
| C1, H3, I2 | people name more of a fixed list than of the engine's ideas | what people say of anything is a strong list. The fourth round seemed to beat it, but that list came from another language | **still so**: the list of the same language covers 20% of people's answers, the crowd's 17%. Together they cover 24%, so the crowd adds what the list lacks (U3) |
| I4 | people find the thinker's ideas, where they had them, too, more original than their own | any thing that people named passed the first yardstick as well | +0.05 [-0.04, 0.14] above such a thing (U5). **Missed** |
| E1 | distance of first associations: 0.031 where 0.03 was asked | the memory held three links of one cue | repaired: 0.016 on the same data, which is no test |
| F1 | later ideas are more original. After the repair of the third round they were not: 0.0007 | the memory held people's answers for these objects. Without them it was 0.0045 | on the four objects for which people's order is known, the engine's own estimate rises neither in people nor in the crowd (O1). Experts see a rise in people |
| F3 | without the switch fewer kinds of things | one way of searching holds many kinds, so their number cannot show it | asked by people's marks: 0.022 [0.004, 0.043] lost without the switch (S4), passes |
| G1 | who is good at one task is a little better at the next: 0.15, 0.33, -0.04, after the repair 0.57, 0.32, 0.61 | simulated people took one mind to every task, people hardly do | a quarter of it goes with them now: 0.15, 0.04, 0.10. The middle one, ten words with links, is below people's interval [0.06, 0.12], the other two are inside. On data read before |
| L1 | a simulated person's first likeness is what a person said | one draw from what books compare did better by that yardstick | asked by a fairer one: the crowd says what people say more than any table it reads, and a little more than with another topic (L1, L2 of the sixth round), passes |

## The first engine against people, read once

The confirming parts were read once, with the committed engine 8992aac. "Expected" was written down before.

| | what was measured | pass | expected | measured | |
|---|---|---|---|---|---|
| A1 | three cues, right answer first, 144 problems | 0.54 (people in 30 s) | 0.68 | **0.917** [0.875, 0.958] | passes |
| A2 | what is easy for people is easy for the model, rank correlation | 0.25 | 0.40 | **0.463** [0.319, 0.596] | passes |
| A3 | the commonest wrong answer of people is among its first ten guesses, 29 problems | 0.40 | 0.44 | **0.414** [0.241, 0.586] | passes, barely |
| B1 | how original people find an answer, five unseen objects, 3,390 answers | 0.40 | 0.40, a coin toss | **0.503** [0.468, 0.535] | passes |
| B2 | the same, uses of a bowl from another laboratory, 3,379 answers | 0.35 | 0.35 | **0.402** [0.377, 0.425] | passes |
| B3 | valid against invalid answers, area under the curve | 0.70 | 0.70 | **0.828** [0.767, 0.884] | passes |
| C1 | of its first twenty ideas, named by people too | 0.40, and above the best single list on five of six | 0.42, second half fails | **0.500** [0.417, 0.608], best list 0.625, above it on 0 of 6 | fails, first half met |
| C2 | blind rating: works; originality | 0.70; not below people | 0.74; +0.10 | **0.846** [0.771, 0.917]; **+0.15** [0.02, 0.28] | passes |
| D1 | ten words as different as possible: mean and spread | within 2 of 78.1 and 6.8, 0.90 of the words | passes | **78.5** and **5.9**, 0.94 of the words | passes |
| E1 | first word that comes to mind, nine groups and questions: mean error; order | 0.03; 0.80 | a coin toss | **0.031**; 0.967 | fails by 0.001 |
| F1 | later ideas are more original: people; model | both above 0 | fails, because of the people | **0.033** [0.015, 0.050]; **0.013** [0.009, 0.018] | passes |
| F2 | a break helps after a misleading start; without one | above 0; at most a third of that | passes, by design | **+0.053** [0.044, 0.063]; 0 | passes, by design |
| F3 | cutting a stage hurts its own measure most: search, judge, switch | all three | fails on switch | search and judge yes, **switch no** | fails |
| G1 | people who differ in four settings only: uses with apart, apart with link, uses with link | all above 0 | passes | **0.15, 0.33, -0.04** (people 0.09, 0.11, -0.13) | fails |

For comparison on B1: the usual automatic score (semantic distance) reaches 0.14 on the same answers, an embedding model
0.28, T5 trained on ratings 0.47, and GPT-3 trained on ratings 0.60 to 0.63.

Why A1 came out so much higher than on the choosing part (0.73): the 144 are the classic problems, and they use commoner
compounds.

**What some of these numbers are worth**, looked at after the reading:

- **A3** passes only because either of two tied answers counts, in 5 of the 29 problems. By share it is 0.36, without
  the five 0.38. Both are below the mark.
- **B3** needs no judge. The number of words does it as well (0.85), because 25 of the 29 invalid answers are a single
  word. Among answers of one word the judge reaches 0.67 [0.58, 0.75]. When one of the two raters is enough to call an
  answer invalid (116 answers) it reaches 0.71 [0.67, 0.76].
- **D1** is what the simulated people were fitted to, on the other half of the 4,286 people. It shows that the fit
  holds.
- **E1** shows that people are stable, more than that the model is good. The numbers of the choosing half, with no model
  at all, miss by 0.020, one number for each of the three questions by 0.028. The model misses by 0.031 and is too far
  in all nine cells. The order comes from the choosing half too.
- **F1** holds in people when persons are drawn again and not when objects are: [-0.011, 0.056]. By object it is 0.055
  (paperclip), 0.057 (shovel), -0.008 (bottle) and -0.013 (pants), on the choosing objects 0.007 [-0.015, 0.029].
- **F2** cannot fail on its second half. With nothing held in mind a break changes nothing in this model.
- **G1:** it is open whether people pass. Over all 355 people who did both, uses with apart is 0.13 [0.03, 0.24] and
  uses with link -0.06 [-0.17, 0.04]. Apart with link is 0.10 [0.08, 0.12] in 7,541 people.
- **Half a minute** is 16 turns, a number set on the choosing problems. With 8 turns simulated people solve 27% of the
  144 and with 32 turns 52%.

The blind rating of C2 is valid. Both raters agree with people's own ratings at 0.79.

| 385 lines on six unseen objects | works | original | works and more original than people's mean |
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
named by people, judge 0.531 to 0.527 within objects). They are in `runs/creative/rounds.json`. For link the engine took
the best set. For uses it took the ways that people report (Gilhooly 2007, 10.1111/j.2044-8295.2007.tb00467.x), which
reach 0.523. Three ways alone do as well: memory, material and what anything became, 0.527. The judge has six signals
and reaches 0.520 within objects and 0.412 over all answers. The best sets, of nine or ten signals, reach 0.540 and
0.419.

**Ideas of our own.** Eleven were tried, eight of them before a guess was written. Kept: directions of meaning for size,
wear, metal and glass; how easily a word comes to mind at all; what just came to mind brings what goes with it, for one
step only; a wrong idea keeps coming back until a break; what a very similar object became counts most; a common word
comes to mind because it is common, so that counts against it. Left out: changing the object first, popular words in
link, two ways at once, obscure traits.

## The flaw: the ideas did not depend on the object

The first engine passed half of C1 and all of C2, and it was still not what it should be. It gave nearly the same ideas
whatever it was asked about. C1 did not see it, because C1 was badly chosen (my mistake): a fixed list of what people
say most, the same for every object, passes it better than the engine.

| | engine, 15 choosing objects | engine, six confirming | people, choosing | people, confirming |
|---|---|---|---|---|
| of twenty ideas, named by people for this object | 0.50 | 0.50 | 0.67 | 0.74 |
| the same ideas, named by people for the other objects | 0.50 | 0.42 | 0.35 | 0.34 |
| two lists of twenty have in common | 0.44 | 0.35 | 0.10 | 0.09 |
| one fixed list for every object, named | 0.60 | 0.63 | | |

People's lists are what one half of them says most, looked up in what the other half says.

## The repair

The measure is H1: named by people for this object minus named for the others. "Works", originality and "both" (works
and is new) come from the marks of blind raters where there are any (1,544 ideas) and from a model of these marks where
there are none. All of it is on the choosing objects, each left out of what is learned. The rows were made again with
the final memory and marks (`runs/creative/repair.json`), so they differ a little from what the choices were made on.

**The engine learned from these marks.** How much each clue counts for "works" and for "worth" was fitted to the 1,544
marks, and language models gave them. On the last of the lists behind them the raters agreed with people's own ratings
at 0.59 and 0.63 only. A rating of a confirming part is void below 0.60. So the engine's sense of what works is a
language model's sense. How far it carries only the blind ratings on unseen objects can say, and their raters are
language models too.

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
| H1 | belongs to the object | half of what people reach (0.208 / 2) | 0.20 | **0.143** [0.065, 0.226] | 0.074 [-0.028, 0.189] | passes as it was measured, **misses on equal terms** |
| H2 | two lists of twenty have in common | 0.20 at most | 0.13 | **0.094** | 0.31 | passes |
| H3 | named by people, against the fixed list | above it | 0.33 against 0.50, fails | **0.227** against 0.387 | 0.313 | fails |
| H4 | blind rating: works; originality; works and is new | 0.70; not below people; above the fixed list | 0.84; +0.30; 0.55 against 0.35 | **0.797** [0.71, 0.88]; **+0.42** [0.25, 0.59]; **0.533** against 0.267 | not rated | passes |
| H5 | the judge, correlation with people | 0.40 | 0.42 | **0.562** [0.536, 0.586] | the same judge | passes |

Fewer answers per object are known here (103 to 572), so all "named" shares are lower than on the choosing objects,
those of people too.

**H1 on equal terms.** As it was measured the engine reaches 69% of what people reach. But its ideas were looked up in
what all people said, and people's own ideas only in what the other half of them said. In the table every list is looked
up in the same half, for its own object and for the others, and the numbers are means over 200 ways to halve.

| twenty ideas for every object | for this object | for the others | difference | part of the first row |
|---|---|---|---|---|
| what people say most | 0.37 | 0.11 | 0.261 | |
| any answers of people | 0.39 | 0.12 | 0.271 | 1.04 |
| what most texts say of the object | 0.26 | 0.09 | 0.169 | 0.65 |
| the best rated answers of people | 0.18 | 0.07 | 0.110 | 0.42 |
| **the engine in use** | 0.15 | 0.05 | 0.098 | **0.38** |
| the first engine | 0.23 | 0.17 | 0.062 | 0.24 |
| the fixed list | 0.27 | 0.27 | 0 | 0 |

So H1 misses its mark. It reaches half in 1 of 200 halvings, and when people's lists come from a fifth of them it
reaches 45%. A plain list of what most texts say of the object does better. The table also shows what is wrong with H1:
it counts an idea that nobody else had as one that does not belong. The answers that people themselves rate best have
hardly more of it than the engine's ideas. The repair still did something, by this measure too: the engine in use is
0.069 [0.013, 0.130] above the first one when all answers are used, and 0.036 [-0.008, 0.083] by halves. It names less
for the other objects. H6 asks the question again in a way that is fair to new ideas.

The blind rating is valid: both raters agree with people's own ratings at 0.72 and 0.74 (292 answers), and with each
other at 0.93.

| 736 lines on the fifteen objects | works | original | works and more original than people's mean |
|---|---|---|---|
| the engine's first twenty | 0.80 | +0.42 | 0.53 |
| answers of people | 0.93 | 0 | 0.45 |
| of these, the half that people rate higher | 0.90 | +0.59 | 0.65 |
| of these, the quarter that people rate highest | 0.86 | +1.00 | 0.75 |
| ten of the fixed list | 0.68 | +0.11 | 0.27 |
| simulated people, partly expected | 0.81 | -0.09 | 0.36 |

The engine's share of ideas that work and are new is 0.27 [0.19, 0.34] above that of the fixed list. It is weak where
the memory takes the word for something else: of its ideas for a football, which it takes for the sport ("goalkeeper",
"knuckleball"), 0.45 work.

**Whose ideas these are.** The engine's twenty are the best that a thinker without limits finds: it weighs everything
its memory brings up and has all the time it wants. The answers of people are an even sample of what they said. So the
engine stands a little above the average answer of people and below the better half of them. Of its ideas more work and
are new by 0.11 [0.05, 0.17] on the six objects, 0.08 [-0.01, 0.19] on the fifteen and 0.04 [-0.07, 0.15] in the third
list, which is certain once in three times. Simulated people, with the limits of people, are below the average answer. A
quarter of their ideas stood in the blind list, for the others the number is what the marks of the other objects let
expect. By the same expectation alone the two are 0.39 and 0.55.

**Does it only repeat what it read?** Looked at after the rating was known, so this is a description and no test. Of the
300 ideas 110 are said of the object by none of the 1,024 files of text. The engine carried them over from other things.

| texts that say the object served so | ideas | works | original | works and is new |
|---|---|---|---|---|
| none | 110 | 0.72 | +0.58 | 0.56 |
| one | 68 | 0.81 | +0.45 | 0.53 |
| 2 to 9 | 95 | 0.85 | +0.38 | 0.55 |
| 10 or more | 27 | 0.87 | -0.15 | 0.37 |

What was carried over is more original than the rest, by 0.25 [0.01, 0.48], and seems to work less often, by 0.12
[-0.04, 0.25]. Among the best rated of these: a candle as an earring, a mirror as a chandelier, a basket as a spaceship,
a bucket as a cookie cutter, a hammer as a letter opener, a belt as a tightrope.

## Does an idea still work for another object?

H6 was written down, with what I expected, after the reviews and before the list was made (696f7b7, a381ca9). For each
of the fifteen objects the list holds eight ideas of the engine, eight of the first engine and eight answers of people.
Every idea stands in it twice, with its own object and with another of the fifteen. The engines' ideas are worded as
people word theirs. Two new raters marked the 678 lines. They were not told that ideas had been moved.

| 120 ideas each | works for its own object | works for another | the move costs | expected |
|---|---|---|---|---|
| the engine in use | 0.79 | 0.46 | **0.33** [0.20, 0.45] | 0.30 |
| people | 0.97 | 0.58 | 0.38 [0.28, 0.50] | 0.45 |
| the first engine | 0.70 | 0.61 | 0.09 [-0.02, 0.20] | 0.14 |

**H6 passes.** The move costs the engine 0.87 [0.55, 1.31] of what it costs people. Half was asked, and an interval
above 0. The first engine was in the list to see whether the test can tell. It loses 0.24 [0.11, 0.37] less than the
engine in use. So the repair did what it was for.

**H4 once more, with one wording for all.** It passes as it was set: 0.79 [0.71, 0.87] of the engine's ideas work, their
originality is +0.58 [0.37, 0.79], and 0.53 work and are new, against 0.48 of people's. That last lead is not certain:
0.04 [-0.07, 0.15].

The raters agree with people's own ratings at 0.67 and 0.69 (120 answers), and with each other at 0.90 (works) and 0.87
(originality). In the two lists before this one a look at the form ("a" or "an" and up to two words) tells engine and
people apart in 96% and 98% of the lines. In this one the best such rule is right in 75%, and saying "engine" every time
in 65%.

Best rated for their own object: a mirror as a chandelier, a fence as a stencil, a belt as a hammock, an umbrella as a
vase, cardboard as a rowboat. Marked as not working by both raters: a hammer as a knitting needle, a napkin as a
flowerpot, a football as a card game.

## What the repair did to the rest

The confirming parts of the first round, read again with the engine in use. The judge, link, apart and free did not
change.

**This second reading was not on unseen objects**, which I had claimed. Since the repair the memory also holds what
people said of the paperclip, the bottle, the pants, the spoon and the shovel, and these answers helped to choose the
last settings. An object's own answers are never used for its own ideas, but the others' are. So everything was measured
a third time with these 718 of 915,892 rows taken out of the memory. That is the number to go by.

| | pass | first engine | as read | without these answers | |
|---|---|---|---|---|---|
| C1 named by people; above the best single list | 0.40; on five of six | 0.50; 0 of 6 | 0.53; 1 of 6 | **0.53**; 1 of 6 | fails, first half met |
| F1 later ideas are more original, model (people 0.033) | above 0 | 0.013 [0.009, 0.018] | 0.0007 [-0.002, 0.003] | **0.0045** [0.002, 0.007] | failed as read, passes without |
| F2 a break after a misleading start; without one | above 0; a third | +0.053; 0 | the same | the same | passes, by design |
| F3 each cut hurts its own measure most | all three | not the switch | not the switch | not the switch | fails |
| G1 uses with apart, apart with link, uses with link | all above 0 | 0.15, 0.33, -0.04 | 0.56, 0.36, 0.65 | **0.57, 0.32, 0.61** | passes |

Without these answers the rule for the last settings would have picked a pull of 0.2 instead of 0.4. The fifteen objects
are not touched by this: nothing people said of them is in the memory, in the marks or in the settings.

**F1, looked at again.** Six objects are few. With 400 simulated people for each the slope runs from -0.010 to +0.007
from one object to the next. The model's side needs no answers of people, so it was measured on 153 everyday objects
that nobody had used: **0.012** [0.010, 0.014] per place, above 0 on 81% of them. The effect is there, but it is a step
and not a climb: 80% of the rise over twelve places lies between the second and the third idea, and from the third on it
is 0.003 per place. How large it is in people cannot be said from these data (see F1 above).

**F3.** Without the switch a simulated person names as many kinds of things as with it. Each of the ways holds many
kinds, so staying on one costs nothing that this measure sees. It costs the ideal thinker: 0.55 of its ideas work and
are new without the switch, 0.61 with it.

**G1** passes by more than it should. In people the three correlations are near 0.1, 0.1 and 0. Simulated people
differed in four numbers then and in nothing else, no knowledge, no mood, no luck of the day, and their scores were
averages of 20 problems and two objects. So their abilities hung together far more than those of people.

## How often to judge

Bringing things to mind takes time and so does judging. How many things should come to mind before one judges? That
follows from what a judging is assumed to cost, and what it costs people is not known. For a simulated person the best
share of the time for bringing things to mind is 91% when a judging costs a tenth of bringing up one thing, 50 to 67%
when it costs as much, because judging after every thing or after every second one comes out nearly the same, and 20% at
eight and at 32 times as much (engine in use now). At every cost judging only after 40 things loses much, 42 to 95% of
the ideas that work and are new.

I first took the middle of this range as agreement with Chen and others (2025, 10.1038/s42003-025-07470-9), who found
creativity highest in people whose default and control networks spend about as much time apart as together, a weak
relation that 3 of their 10 data sets show alone. It is none.

## The fourth round: a crowd against people in nine languages

What had failed compared one thinker, who has all the time in the world and weighs newness, with what most people say.
Held as like against like, 300 simulated people with three ideas each, the engine showed a real fault: what came to mind
most came far too often. Two simulated people said the same with a chance of 0.07, people with 0.015.

**Changed.** A count grows into strength less and less. What texts say of everything comes to mind less. What people
turned things into comes to mind more easily among what texts say, and the other way round. A fourth way of searching
goes through what people turn anything into and asks whether this object could be that; it is one of the four that
people report who think aloud (Gilhooly 2007). First associations without links are filled by meaning. The criteria file
has what was tried. The sixth round put one rule in the place of these numbers.

**Data.** Alternate uses with people's marks of originality, from a collection in many languages. Things were found in
an answer with word lists. They find one in 41% of the answers, in the German ones in 25%. The confirming part are 127
objects nobody had read and "book", which had been read in English: 145 cells of one object in one language with 15,499
answers that name a thing. 107 of the cells are Chinese, with 36% of the answers. One Polish cell alone (can) holds 21%
of them. Half of the cells have fewer than 46.

Every criterion that had been fixed was met. A second review then recomputed the numbers and found that some of the
terms had favoured the engine. The last column is what is left of each pass.

| | what was measured | pass | expected | measured | after the review |
|---|---|---|---|---|---|
| I1 | the crowd's twenty commonest things belong to the object, as a part of what people of another country reach | 0.75 | 0.8 | 0.82 (11 objects) | stands, but the interval is [0.48, 1.22] |
| I2 | the crowd names more of what people say than the fixed list does | above 0 | passes | +0.062 [0.039, 0.085] | **withdrawn.** The fixed list comes from English answers. Against one made the same way from the choosing part it is -0.003 [-0.026, 0.022], from that of the same language -0.031 [-0.055, -0.006] |
| H1 again | the same as I1 against the other half of the same people | 0.50 | 0.55 | 0.53 (17 objects) | **withdrawn.** The crowd's list was made from 900 ideas, people's from half of their answers. With as many on both sides it is 0.39 [0.23, 0.57] |
| I3 | lost without the search, in what people say | above 0 | passes | 0.078 [0.066, 0.090] | stands |
| | without the judge, in ideas that people had, too | above 0 | passes | 0.064 [0.058, 0.071] | stands |
| | without the value, in people's marks | above 0 | passes | 0.021 [0.011, 0.031] | stands |
| | without the switch, in people's marks | above 0 | two in three | 0.027 [0.011, 0.044] | stands |
| I4 | the thinker's ideas that people had, too, are marked above the average answer; above answers that name a thing | above 0, twice | +0.2; +0.15 | +0.21 [0.13, 0.30]; +0.10 [0.01, 0.19] | **withdrawn.** Any thing that people named, counted once, does as well (+0.22; +0.10). Above such a thing the thinker is by 0.041 [-0.053, 0.134] |
| I5 | later ideas are more original: people; the engine on 153 objects | above 0, twice | both | +0.055 a place [0.037, 0.074]; +0.0056 [0.0045, 0.0067] | stands, on one question to writers nobody knows |
| J1 | first words where the links are hidden, 1,000 cues: distance; people's answers among the first twenty | within 0.03; 0.35 | passes | 0.562 against 0.576; 0.41 | stands. Some of the cue's own answers were still in use. Without them it is 0.565 and 0.40, by nearness of meaning alone 0.27 |

The rise of I5 is a climb in people, from -0.32 at the first answer to +0.59 at the twelfth. But these are answers to
one question, what to do with a newspaper, in Chinese, and nobody knows who wrote which. From the fourth place on the
climb is no longer certain: +0.029 [-0.003, 0.062]. Where the writers are known nothing rises after the third idea:
-0.018 [-0.042, 0.005]. In the engine the rise was a step, from -0.22 to -0.16 after the second idea and hardly more
from there.

## The fifth round: likenesses

What is a slow train like, and what is red at all? People who make metaphors use the left angular gyrus, the dorsomedial
prefrontal and the posterior cingulate cortex and a flexible use of what they know (Benedek 2014,
10.1016/j.neuroimage.2013.12.046, abstract). The role runs through these parts already. So the same process does it,
with ways of searching of its own, a judge that asks whether the thing goes with this quality and no other, and a value.

**Data.** English metaphors with people's marks: "The slow train is...", finished by 45 to 79 people each. The
collection holds 86 English beginnings with 8,918 answers. 50 of them, with 3,261 answers, are a quality and a topic. 24
of these served to choose on, 26 were read once to confirm. A thing is found in 55% of the answers.

Here, too, every criterion was met, and the review showed how little some of them ask.

| | what was measured | pass | expected | measured | after the review |
|---|---|---|---|---|---|
| L1 | a simulated person's first likeness is what a person said, as a part of how often two people say the same; its own beginning against the others | 0.25; 20 of 26 | 0.38; 23 | 0.41 [0.26, 0.61]; 22 | **withdrawn.** One draw from what books compare reaches 0.75, from the association norms 0.73. The engine did better without the topic, by 0.07 [0.00, 0.21] |
| L2 | the judge tells what was said of this beginning from what was said of others, area under the curve | 0.70 | 0.74 | 0.77 [0.73, 0.80] | stands. Nearness to the quality alone reaches 0.74 |
| L3 | the farther from the topic, the higher people mark it, correlation | above 0 | +0.2 | +0.15 [0.07, 0.23] | stands, but the engine went by distance times the judge's sureness, and that went with no marks at all: -0.07 [-0.17, 0.01] |
| L4 | what books compare adds to L1 | above 0 | +0.08 | +0.05 [0.01, 0.11] | stands |
| L5 | without the search, the judge, the switch fewer that people had, too | above 0, three times | 0.03; 0.01; 0.01 | 0.027, 0.010, 0.009, no interval touches 0 | stands |

So the first engine for likenesses found things that go with the quality and paid no heed to the topic. Its likenesses
were no better than people's either. 35 of 260 were among people's short answers, and people marked those 1.2 points
lower than the others, give or take 0.8, on a scale from 10 to 50. Two of the crowd said the same with a chance of
0.055, two people with 0.022. The sixth round is about all this.

**What is never said.** Words that insult, sexual words, a few for cruelty and names of peoples are left out of every
answer. The command asks for no new uses of a person and likens no person to anything, because such likenesses belittle.
A likeness names nobody by sex, kin, people or faith. Ten of these names were found only after the reading and taken out
then. The numbers above change by 0.003 at most (`bench/creative_checks.py likenesses` of commit 9cb62e4), those of the review were made
before.

## The sixth round: the same terms for everybody

The review of rounds four and five showed what was wrong with the yardsticks, and fair yardsticks showed what was wrong
with the engine. Its likenesses paid no heed to the topic, and its people were too much of one mind. The criteria, the
changes and the numbers of the choosing part are in the criteria file. It was fixed beforehand that this is the last
round and that nothing is repaired after the reading. Only words on the screen were touched since. 26 more are never
said, 213 more have a Korean name, and `free` no longer answers with the name it was asked by. Of 400 objects and 240
qualities the engine says the same 6,317 things with the same values as before.

**The yardsticks** (`bench/creative_fair.py`). A list of twenty things is worth the share of people's answers that name
one of them, which does not hang on how many answers there are. Whoever knows less is an opponent: what people of the
same language name most for other objects, a thing picked by chance among all that people named, the engine with another
topic, each table the engine reads by itself. Whether a crowd says what people say is the cosine of the two shares.

**What changed in the engine.**

- *One rule of search* for uses and likenesses. How easily a thing comes to mind is the product of what its sources
  count, to the power 0.2, times a bump that favours what is neither the same nor unrelated. Two numbers take the place
  of seven.
- *Newness counts double* what the raters' marks had taught.
- *Likenesses.* The judge is learned from 582 marks of language models, and among what it lets pass only the distance
  from the topic counts.
- *Everybody has an opinion of their own* (`TASTE`). Chance moves what a simulated person thinks of a thing, once per
  person and thing, by one unit on the logistic scale. The basis: of three trained raters two marked every answer about
  a bowl, and the three pairs agree by 0.40, 0.28 and 0.23. So what two of them do not share spreads about one and a
  half times as much as what they do. The engine's own judgements spread 0.7 to 1.3 units, and one unit is the round
  number in between. It is a choice and was not measured in people.

**Data.** The 127 objects of the fourth round a second time, which proves less than a first reading. 53 beginnings of
likenesses that nobody had read, 50 of them Spanish; 38 have enough things in their answers to compare. 556 lists of
ideas for four objects in the order in which one person had them (Zenodo 23698633 and 6323426). Two blind ratings by two
different language models.

| | what was measured | pass | expected | measured | |
|---|---|---|---|---|---|
| U1 | the crowd's twenty commonest things cover more of the answers to their object than of those to others | above 0 | +0.10 | **+0.086** [0.072, 0.101], 17% against 8% | passes |
| U2 | the same as a part of what half of the people reach, in large cells | 0.50 | 0.42 | **0.496** [0.32, 0.69] | **misses** |
| U3 | the crowd's things on top of what is popular cover more | above 0 | +0.05 | **+0.034** [0.020, 0.049] | passes |
| U5 | people mark the thinker's ideas, where they had them, too, above any thing people named | above 0 | +0.10 | **+0.050** [-0.044, 0.143] | **misses** |
| S1 | lost without the search, in what people say | above 0 | 0.08 | **0.068** [0.056, 0.080] | passes |
| S2 | without the judge, in ideas that people had, too | above 0 | 0.05 | **0.035** [0.032, 0.039] | passes |
| S3 | without the value, in people's marks | above 0 | 0.02 | **0.016** [0.007, 0.025] | passes |
| S4 | without the switch, in people's marks | above 0 | 0.015 | **0.022** [0.004, 0.043] | passes |
| K1 | reading `number`: ideas left; distance left; originality lost | 0.66 to 0.81; above 0.98; below 0.02 | as built | **0.749**; **0.996**; **0.006** | passes |
| K2 | reading `originality`: distance left; ideas left | below 1; 0.97 to 1.03 | as built | **0.967** [0.963, 0.970]; **1.001** | passes |
| L1 | the crowd says what people say of a beginning more than each of the four tables does | above 0, four times | +0.2 | cosine **0.45** against 0.24, 0.19, 0.18 and 0.14, the smallest lead +0.21 [0.14, 0.29] | passes |
| L2 | and more than with the topic of another beginning | above 0 | +0.06 | **+0.032** [0.004, 0.072] | passes by little |
| L3 | people mark a likeness the higher, the more it is worth to the engine, correlation | above 0 | +0.15 | **+0.074** [0.013, 0.142] | passes, weak |
| L4 | people had the thinker's ten likenesses for this beginning more than for others | above 0 | +0.08 | **+0.118** [0.069, 0.169] | passes |
| O1 | how much more original every further idea is, by the engine's estimate | within people's interval | three in five | **+0.001**, people +0.003 [-0.001, 0.007] | passes, says little |
| O2 | how much more alike two ideas are that follow each other | within people's interval | even odds | **+0.011**, people +0.015 [0.004, 0.026] | passes |
| B1 | blind: the thinker's uses work | 0.70 | 0.80 | **0.77** [0.70, 0.84] | passes |
| B2 | blind: as original as people's answers, and more that work and are more original than their mean | 0 or more, twice | +0.3; +0.05 | +0.25; +0.05, but the raters agree with people's marks by 0.33 and 0.40 only | does not count |
| B3 | blind: the thinker's likenesses make sense | 0.50 | 0.60 | **0.49** [0.38, 0.60] | **misses** |
| B4 | the engine's own mean chance minus the share the raters find good, uses; likenesses | within 0.10, twice | both | **+0.05**; **+0.10** | passes, the second barely |

16 of 20 are met, three are missed and one does not count. That is as many as the chances written down before had let
expect.

| blind, 25 objects and 29 beginnings | uses that work | likenesses that make sense |
|---|---|---|
| people's whole answers | 0.84 | 0.74 |
| the bare things in them, or named by people | 0.78 | 0.60 |
| **the thinker's first ideas** | **0.77** | **0.49** |
| first ideas of simulated people | 0.67 | 0.36 |
| the fixed list | 0.64 | |

**What the misses mean.** *U2:* what the crowd knows about an object is about half of what a group of people knows about
it, and whether a little more or less the test cannot tell. *U5:* where people had the thinker's ideas, too, they do not
find them more original for sure than anything else that people named. *B3:* half of its likenesses make no sense. Three
beginnings gave 18 of the 59 that both raters turned down, and none of theirs was accepted: a high mountain (wages,
kidney), a wide ocean (pencil, valve) and an important meeting (hardware, oil). There the engine takes the quality as it
is said of anything, high as of wages, and not as it is said of a mountain. Best rated were a quiet street as a crypt or
a twilight, a short bridge as a haircut, heavy rain as a typewriter and tight jeans as a vise.

**What the passes do not say.** By itself the crowd's list is worse than what is popular: it covers 17% of the answers
where the twenty things that people of the same language name most of anything cover 20% (less by 0.035 [0.017, 0.052]).
O1 passes because on its four objects the engine's estimate rises neither for people nor for the crowd. On 155 everyday
objects it rises for the crowd by 0.005 with every idea [0.004, 0.006], most of it at the third (`bench/creative_own.py
order` of commit 9cb62e4). The two experts who marked people's ideas for a brick and a newspaper do see a rise, 0.025 of a standard
deviation with every idea [0.013, 0.037]. So the estimate misses something, and nobody has marked the crowd's ideas in
their order. L2 is small, because most of what makes a likeness fit comes from the quality: with no topic at all the
crowd still reaches 0.40.

**What the round changed.** The fifth round's engine by the same yardsticks on the same part:

| | fifth round's engine | now | people |
|---|---|---|---|
| uses, own minus other | +0.089 | +0.086 | |
| uses, cosine of crowd and people | 0.34 [0.31, 0.38] | 0.38 [0.35, 0.42] | |
| two of the crowd say the same use | 0.021 | 0.014 | 0.012 |
| likenesses, cosine of crowd and people | 0.23 [0.15, 0.32] | 0.45 [0.28, 0.59] | |
| the same against the best single table | 0.00 [-0.08, 0.07] | +0.21 [0.14, 0.29] | |
| the same against no topic at all | -0.05 [-0.10, -0.01] | +0.05 [0.01, 0.09] | |
| two of the crowd say the same likeness | 0.065 | 0.054 | 0.056 |

For uses the simpler rule does as well as the numbers it replaced, and the crowd is less of one mind. For likenesses the
crowd is about twice as much like people as before.

## What the default network adds: every side of the dispute

Two studies stimulated the brains of patients who were thinking of new uses, and disagree. In Shofty 2022
(10.1038/s41380-021-01403-8) nine patients had fewer ideas, 2.64 to 1.95 in a minute, and no less original ones. In
Bartoli 2024 (10.1093/brain/awae199) the ideas of nine moved closer to the object, 0.97 to 0.94, and were as many. The
role no longer picks one or waits for a choice. The hippocampus gives the material. The angular gyrus, the posterior
cingulate and the medial prefrontal cortex help, and what is lost without one of them is worked out under three
readings. The numbers are those of the engine in use, for 60 simulated people and a minute with each of the 127 objects:

| reading | what is lost | ideas in a minute | distance from the object | originality |
|---|---|---|---|---|
| nothing cut | | 22.4 | 0.712 | -0.09 |
| `number` (Shofty 2022) | in 26% of the turns nothing comes to mind | 16.8 | 0.709 | -0.09 |
| `originality` (Bartoli 2024) | nobody notices that an idea is new | 22.4 | 0.688 | -0.18 |
| `place` | the angular gyrus costs number, the two medial parts originality | as one or the other | | |

That the number falls to 0.75 says little, because the share of empty turns is taken from the study. What could have
failed is the second reading. Nothing in it is fitted to a number, and with newness not counted the ideas move closer to
the object: the distance falls to 0.967 of what it was, and the ideas stay as many (1.001). The study's 0.94 out of 0.97
is on another scale, so only the direction can be compared and not the size. A simulated person has 22 ideas in a minute
and the patients had 2.64. The model counts whatever comes to mind and passes the judge, not what somebody says aloud on
an operating table, so its numbers mean something only as parts of each other.

**The two studies may both be right.** The first stimulated the outer side of the hemisphere that has language, the
second mostly the medial prefrontal cortex. Magnetic pulses on the left angular gyrus, which lies on the outer side,
cost ideas as well (Thakral 2020, 10.1073/pnas.2003535117, abstract). Read by place, the outer side gives the number of
ideas and the medial side their originality. This is an inference from studies side by side. A search of PubMed found
none that compared the two places in the same people. The command shows all readings that differ, or one of them with
`--reading`. If one had to be picked, this would be it.

**The other four questions** are calculated as if nothing were lost, and the command says so. Neither study asked them.
Bartoli 2024 also looked at mind wandering, which did not change. What is known from elsewhere speaks for no loss. With
the left angular gyrus disturbed by magnetic pulses people named as many free associates as before (Thakral 2017,
10.1523/JNEUROSCI.1319-17.2017). Under weak currents meant to hold the angular gyrus down they gave more creative
answers to remote associates (Pick and Lavidor 2019, 10.1016/j.neuropsychologia.2019.04.010) and more new metaphors
(Lifshitz-Ben-Basat and Mashal 2021, 10.1007/s00221-020-06023-2). All three are known here from their abstracts. If
people do get better at these without it, the model misses that.

## Cuts in the structure

The role in the brain model says which connections each stage needs (`python -m brain create --cut A:B`). Ideal thinker,
choosing objects, first twenty ideas, the engine in use now. The marks of these objects taught the engine, so this shows
what a cut does and not how good the engine is.

| cut | stages lost | named by a person | works | originality | works and is new |
|---|---|---|---|---|---|
| none | | 0.38 | 0.86 | +0.49 | 0.63 |
| `ctx-10d` - `ctx-10v` (medial prefrontal, ventral part) | value | 0.69 | 0.93 | -0.36 | 0.28 |
| `ctx-10r` - `ctx-10d` (medial to lateral prefrontal) | judge, value, switch | 0.68 | 0.90 | -0.41 | 0.26 |
| no single connection, the way back is the way there | switch | 0.43 | 0.88 | +0.35 | 0.58 |

What comes to mind first mostly works and is mostly what others say too. In this model the novelty comes from the choice
and not from the search. That is a property of the model and no finding about brains.

## What this does not show

- **It is about uses, words, associations and likenesses.** It does not draw, compose, tell stories or solve problems of
  the world.
- **It carries over, it does not invent things.** Whatever it says, somebody made it out of something once. New is the
  pair of object and use. The one idea that was to go further, the gaps, gave ideas of which 0.58 work.
- **It does not take the object apart.** People who think aloud get their newest uses above all that way (Gilhooly
  2007). A way of searching through the parts was tried twice and gave nothing, because the memory knows the parts of
  few objects.
- **The raters are language models, and language models taught the engine what works and what makes sense.** The weights
  of the engine were fitted to marks of the same kind. A taste that all of them share would not show.
- **Whether an idea works was never tested on people.** Only the raters say so. How original it is was, where people had
  the idea, too. On the last two lists the raters agreed with people's marks for originality by 0.33 and 0.40 for uses
  and by 0.38 and 0.18 for likenesses, so there their marks for originality say nothing.
- **The good ideas come from the thinker without limits.** Simulated people are a model of how people differ and of what
  is hard for them. Their first ideas work less often than what people name (67% against 78%), and they have far too
  many of them: 22 in a minute.
- **How much opinions differ is a choice.** One unit was picked between two bounds and not measured in people.
- **It cannot tell the senses of one spelling apart.** A football is also a sport to it, and a ruler also someone who
  rules. In likenesses it takes a quality as it is said of anything. A high mountain is like wages to it, an important
  meeting like oil. The command names the other Korean words that are the same word in English, so that one can see it.
- **It falls silent where nothing convinces it.** Asked what a tasty meal is like it says nothing, and for new shoes it
  says "taxi" and no more.
- **Korean is a demonstration.** Questions and answers are translated by a dictionary and by 2,132 names given by hand.
  Link in Korean runs on the compounds of the Korean dictionary. No public set of Korean problems with people's answers
  was found to check it, and none of uses or likenesses.
- **The stages of the role are taken from studies of groups.** Which stage a connection carries is the document's
  reading of them. That a cut switches a stage off completely is a rule of the model; in people things get weaker.
- **It does not settle the dispute** whether the default network adds the number of ideas or their originality. It shows
  what follows from every side.

## What four reviews changed

Reviewers who had not seen the work read the code, ran the benches again and tried to break the command. Every finding
was measured again before it was believed.

**After the first three rounds** this no longer stood as it was first written:

- "Its ideas belong to the object, at 69% of what people reach." The two had been looked up on unequal terms. On equal
  terms it is 38% and H1 misses. H6 was made to ask the question fairly.
- "The six objects of the first confirmation taught the engine nothing." The memory held what people said of five of
  them. The second reading was done again without.
- It was not said that the weights for uses come from marks of language models, that the good ideas are those of the
  thinker without limits, and that "more original than people" means people's average answer.
- A3, B3, D1 and F2 were listed as passed, and the order in E1 as good, without saying how little that asks.
- "The effect is about three times as large in people" (F1), "fails, as people do" (G1) and "this agrees with Chen and
  others" have no ground and are gone.
- "The engine kept the smallest set that was as good" was true of link and the judge, not of uses.
- The numbers of the table of the flaw, the count of rated lines (385, not 367) and one range (0.531, not 0.529) were
  wrong, and "expected" was not in every row what had been written down last.
- The command said things it had no ground for. It printed a chance of 1.00 with the judge cut, took a Korean word for
  another object without a word about it, gave the object itself as its own use, and counted a cue said twice as two.
  Twelve such faults are repaired in 87c1616. The engine itself was not touched: its lists for 229 objects came out the
  same.

**After rounds four and five** two more reviewers did the same. One recomputed the numbers from the answers. No number
had been read wrongly, but the terms were not the same for everybody, and I had written that every mark was met. What no
longer stands:

- "H1 passes at the second try." The crowd's list came from more answers than people's. On equal terms it is 39% and H1
  is still missed.
- "The crowd says more of what people say than a fixed list does." The list came from English answers. One of the same
  language does better than the crowd.
- "People find the thinker's ideas more original." So they find any thing that people named, counted once each.
- "It likens things as people do, 41% as often as two people agree." One draw from the books' counts reaches 75% by that
  yardstick.
- "The farther from the topic, the better, and that is what the engine goes by." It went by distance times the judge's
  sureness, which went with no marks at all.
- "People go on climbing to the twelfth idea." These were answers to one question by writers nobody knows. Where the
  writers are known nothing climbs after the third.
- "128 objects nobody had read." It is 127. "Ideas in two minutes" were ideas in one. "Most answers are Chinese" was
  true of the objects and not of the answers.
- "The studies asked for new uses only." Bartoli 2024 also looked at mind wandering.

The other tried to break the command and found 20 faults. It likened persons and peoples to things when they were asked
about by another road, gave a slur as a Korean name, refused harmless things, did not know everyday nouns, took wrong
senses, and accepted broken role data. With the judge cut it stopped weighing the dispute. Some of the tests could not
notice a fault at all. Everything is repaired and tested. Then 155 places of the new code were broken one at a time. The
tests noticed all but two, which were left on purpose.
