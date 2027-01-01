# Creative thinking: criteria (fixed before anything is measured)

## What is built

A model of human creative thinking inside the brain model. No language model, nothing paid, no network at run time.
An idea counts as creative when it is new and it works. That is the usual definition, and the tests below score both.

One process, taken from what is known about the brain (`docs/brain-roles.md` gets the sources):

| stage | what it computes | where the evidence puts it |
|---|---|---|
| search | activation spreads from the cue through a network of concepts and uses; a gain decides how closely it follows the strongest links | default mode network, hippocampus |
| combine | something found is joined with the cue: a shared property, a shared action, a part or material | default mode network with the control network |
| judge | does it work, is it new, what is it worth | control network, default mode network, reward system |
| switch | a field that no longer pays is left, what was just said is held down | salience network |

The same memory and the same four settings (gain, hold-down, strictness, patience) serve every test. A test that needs
its own trick does not count as creative thinking.

## Data

Nothing of the data is committed. `S` is the source, all read as data only.

| test | S | what | choose on | confirm on, read once at the end |
|---|---|---|---|---|
| link: three cues, one answer that goes with all | 466 compound remote associates (repo `Compound-Remote-Associates-Task`); 144 of Bowden and Jung-Beeman with solving rates of people at 2, 7, 15 and 30 s (repo `cra_network_analysis`) | 304 items that are not in the 144 and share at most one cue with any of them | the 144 |
| judge: how original is this use | ocsai1 (MIT), 20 thousand uses rated by people | 16 objects, 16,731 answers | the published split of five unseen objects (paperclip, bottle, pants, spoon, shovel; 3,390 answers); uses of a bowl from another laboratory (Cambridge AUT, CC BY-NC-ND, 3,380 answers) |
| uses: new uses for a thing | the same answers, as a list of what people come up with | 16 objects, each left out in turn | the five objects and the bowl |
| apart: ten words as far apart as possible | 8,572 people (repo `DAT_GPT`), scored with GloVe 840B as published | every other person in sha256 order | the other people |
| free: first word that comes to mind, asked for a common, any or an uncommon one | 98 people: artists, scientists, comparison (repo `big-c-semantic-fluency`) | 12 of the 24 cue words | the other 12 |

Knowledge the model may use: ConceptNet 5.7 (CC BY-SA 4.0), WordNet 3.0, feature norms of 4,436 concepts (Buchanan 2019,
GPL-3), affordance norms of 2,825 things (Maxwell 2024), free association norms (USF, Edinburgh), concreteness, age of
acquisition and word frequency norms, two lists of frequent word pairs (Apache-2.0, MIT), GloVe 840B (PDDL), the Korean basic
dictionary with its English equivalents (CC BY-SA 2.0 KR). Not used although at hand: the compound database that comes with
the 466 items, because it was made to write such items, and SWOW-EN, because its licence forbids derived works.

What I have read of the confirming parts: the numbers of answers per object, the solving rates of people averaged over the
144, and the scores of the published judges on the five objects (below). Not their single answers.

## People and published systems

| | |
|---|---|
| link, 144 items, share solved by people | 0.08 in 2 s, 0.23 in 7 s, 0.31 in 15 s, 0.54 in 30 s |
| judge, correlation with people on the five unseen objects | semantic distance 0.14; an embedding model 0.28; T5 base trained on ratings 0.47; GPT-3 trained on ratings 0.60 to 0.63 |
| apart, all people | mean 78.2, standard deviation 6.8 |

## Measured, pass marks and guesses

| | measure | pass | guess |
|---|---|---|---|
| A1 | link: right answer first, 144 items | 0.54, people in 30 s | 0.60 |
| A2 | link: rank correlation of the model's ease with the share of people who solved the item in 15 s | 0.25 | 0.35 |
| A3 | link: wrong answers. Share of items where the commonest wrong answer people typed is among the model's first ten guesses (30 items of the 144 with typed answers) | 0.40 | 0.45 |
| B1 | judge: correlation with people on the five unseen objects | 0.40 | 0.45 |
| B2 | judge: correlation with people on the bowl | 0.35 | 0.40 |
| B3 | judge: tells valid from invalid answers, bowl, area under the curve | 0.70 | 0.72 |
| C1 | uses: of the first 20 things the model turns the object into, the share that a person also named; mean of six unseen objects | 0.40, and above the best single list on five of six | 0.45 |
| C2 | uses: blind rating, mixed with answers of people: share that works; originality against the mean of people's answers | 0.70; not lower | 0.65; +0.1 |
| D1 | apart: mean and spread as people, words people also use | mean within 2, spread within 2, 0.90 of the words | passes |
| E1 | free: one gain per condition and group, fitted on 12 cues, gives the mean distance of people's answers on the other 12 | mean error at most 0.03, the order of the nine cells kept (rank correlation 0.8) | passes |
| F1 | later ideas are more original, in people and in the model | both slopes above 0, interval without 0 | passes |
| F2 | a break helps after a misleading start and does not help without one (people: Vul and Pashler 2007) | gain with misleading start above 0, without it no more than a third of that | passes |
| F3 | cutting a stage hurts what it should hurt: search, number of ideas; judge, share that works; switch, number of different fields | each its own the most | passes |
| G1 | simulated people who differ only in the four settings: the three correlations between uses, apart and link are above 0, as in people | all three above 0 | two of three |

**The blind rating.** Two fresh raters (language models that do not know the project) get one mixed list: ideas of the model,
answers of people whose human rating is known, ideas of a simple baseline. The rating is void when a rater's scores of the
people's answers correlate below 0.60 with the human ratings. This is a measuring tool only, no part of the model.

**A hit in C1** is strict. From an answer of a person the thing named as a role is taken ("door stop", "use it as a weapon",
"make a boat out of it"), in singular; the model's thing must be the same word. A verb phrase ("hold down a tarp") gives no
thing, so the measure cannot see it. The same count for a person's own answers against all other people is reported as the
ceiling.

## First round: one at a time

Link, evidence that a word goes with a cue:

| name | in one line | guess, right first on the choosing items |
|---|---|---|
| pairs | how often the two words stand next to each other (comRAT-C, Olteteanu and Falomir 2015) | 0.40 |
| compound | the two form an entry in WordNet or ConceptNet, as one word or two | 0.45 |
| assoc | one makes people say the other | 0.15 |
| graph | any other relation in ConceptNet | 0.12 |
| vector | the two are near in GloVe | 0.05 |

Link, how guesses arise, judged by A2 and A3: `all` cues at once, or `one` cue at a time (Smith, Huber and Vul 2013). Guess:
`one` is nearer to people.

Judge, features:

| name | in one line | guess, correlation, each object left out |
|---|---|---|
| dist | distance between object and answer (the usual automatic score) | 0.15 |
| known | likeness to what the object is known to be for | 0.20 |
| broad | how often people name the same thing for other objects | 0.15 |
| long | how much is said | 0.25 |
| rare | how rare the words are | 0.25 |
| near | ratings of the most similar rated answers | 0.35 |
| ridge | weights on the meaning vector of the answer | 0.42 |

Uses, ways to find a thing the object could stand in for (memory, property, disassembly and broad use are the strategies people
report, Gilhooly 2007):

| name | in one line | guess, hits in 20 on the choosing objects |
|---|---|---|
| memory | what people say goes with the object | 0.15 |
| property | shares telling properties with the object | 0.15 |
| action | what one does with that thing can also be done with the object, though it is not what the object is for | 0.15 |
| material | is made of the same stuff or has the same part | 0.10 |
| broad | what people turn other things into | 0.35 |
| case | what people turned similar things into | 0.40 |
| vector | near in GloVe | 0.15 |

## Second round

Every combination of the ways above, for each of the three tests, chosen on the choosing part only. The ten best of each are
listed, whether they make sense or not.

## Third round

Ideas of our own, looked up and written into this file with a guess before they are measured.

The first eight were measured before a guess was written, so they say nothing about how well I guess.

| idea | in one line | outcome on the choosing part |
|---|---|---|
| change the object first | melt it, cut it, make it larger, then look for uses | no gain, left out |
| popular words | a word that goes with everything counts less in link | no gain, left out |
| body | directions of meaning for size, softness, metal and glass, learned from a few words each | kept |
| ease | how strongly other words make people think of a word is its strength before any cue | kept, A2 rises to 0.56 |
| pull | what just came to mind brings what goes with it, for one step only | kept |
| held | a wrong idea put in one's head keeps coming back until a break | kept, F2 rests on it |
| similar objects | what people turned a very similar object into counts most (likeness times 8, in the exponent) | kept |
| availability | a common word comes to mind because it is common, not because it works: its frequency counts against it | kept, share that works 0.72 to 0.78 |

These three were written down with a guess first (commit 7110a68) and measured afterwards (`bench/creative_own.py` of commit 9cb62e4).

| idea | in one line | guess | measured |
|---|---|---|---|
| two ways at once | an idea that two or more ways lead to is a better one (Koestler's bisociation) | tells what works at 0.60 (area, alone), adds 0.01 to the clues in use | 0.67 alone, adds nothing (0.838 to 0.836). Counting it raises the hits (0.50 to 0.56) and lowers the originality: what many ways lead to is obvious. Left out |
| obscure traits | in `shares`, a trait hardly anybody names for the object counts more (McCaffrey's obscure features) | originality of what `shares` finds +0.10, hits of the whole -0.01 | +0.06 at best, hits of the whole unchanged. Left out |
| how often to switch | every thing that comes to mind takes time and so does every judging. Judge after each thing, or after many? People who switch between the two networks a middling number of times are the most creative (Chen 2025; misread, see below) | the number of ideas that are new and work is highest in the middle, at 3 to 8 things per judging, and falls by more than a quarter at both ends (1 and 40) | highest at 3 to 5 whatever a judging costs (1, 2, 4 or 8 things). At 40 it falls by 71 to 84%, at 1 by 16, 38, 56 and 63%. Holds but for the cheapest judging |

Correction (after measuring): Chen 2025 does not say that a middling number of switches is best. In their 2,433 people
more switches go with more creativity (a small, rising relation). The inverted U is over the balance: people whose two
networks spend as much time apart as together score highest. The simulation agrees with the balance, not with the number
of switches. It does best when 38 to 75% of the time goes to bringing things to mind (75, 71, 56 and 38% when a judging
costs 1, 2, 4 and 8 things) and poorly when nearly all or little of it does.

**Added after the confirming part was read.** The role in the brain model has a step of its own for the value (new and
working in one), so the process can now be cut there too: the first thing that works is said and not the best one. Nothing
else changes. What a cut in the structure costs is measured on the choosing objects with the ideal thinker, first twenty
ideas, by the marks of the blind raters. Guess, written before measuring: without the value the share that works falls from
0.78 to 0.65 and the originality from +0.27 to 0. Without judge, value and switch (a cut between the medial and the lateral
prefrontal cortex) the share that works falls to 0.45 and the originality to -0.2. The named ones fall too, from 0.50 to 0.40
without the value and to 0.30 without all three.

Measured (`bench/creative_own.py cuts` of commit 9cb62e4): the direction of the originality was right, its size and the rest were not.

| cut | stages lost | works | originality | new and works | named by a person |
|---|---|---|---|---|---|
| none | | 0.78 | +0.27 | 0.40 | 0.50 |
| medial prefrontal, ventral part (`ctx-10d` - `ctx-10v`) | value | 0.76 (guess 0.65) | +0.16 (0) | 0.30 | 0.56 (0.40) |
| medial to lateral prefrontal (`ctx-10r` - `ctx-10d`) | judge, value, switch | 0.72 (0.45) | 0.00 (-0.2) | 0.16 | 0.64 (0.30) |

What comes to mind first is mostly workable and mostly what others say too. So with fewer stages more ideas are ones a
person named, and fewer are new. In this model the novelty comes from the choice and not from the search.

## How the choice is made

By the choosing part alone. With objects: each left out in turn. Differences between two configurations are judged with a
cluster bootstrap over items or objects (2,000 draws, 95%). The confirming parts are read once, at the end, with committed
configurations. If something has to be repaired after that, it is reported as repaired, with both numbers.

## Changes before the confirming part was read

Everything here was decided on the choosing part. Of the confirming parts only counts were read (answers per object, how
many problems have rates or typed answers) and the scores of the published judges.

**Data.** The two lists of frequent word pairs knew too few pairs (alone 0.05 right first). Two-word counts of Google Books
(one million books, CC BY 3.0) took their place.

**Process.** The setting `patience` is gone. `reach` took its place: how many things come to mind in one turn. Time is
counted in turns, 8 turns are 15 seconds. The ways are taken in turn. Three rules for leaving a way were tried (always, only
when it brought nothing, when it brought less than the average): hits 0.520, 0.487, 0.513. The first was kept.

**Knowledge.** A space of 218 actions was learned from the affordance norms: for each action a direction of meaning that
tells which things it is done with. Uses and judge both draw on it. It was tried before a guess was written.

**Judge.** Kept are distance, likeness to known uses, how much is said, how concrete it is, what the object is good for anyway,
and the ridge. `suits`, a chance that the idea was meant for this object at all, was added for B3. An answer counts as invalid when both
raters gave 0. Answers with split marks are reported apart.

**Uses.** One clue, what people turned similar objects into, replaced `broad` and `case` and is one of the four ways. The weights were
chosen on the choosing objects, first among 800 and then among 320 weightings, by the marks of raters who did not know
which line came from where (657 marked ideas). Chosen with each object left out, the share that works stays above the old one.

**People.** The population is fitted to one thing, the scores of the choosing half in the ten-words test.

**Blind rating.** In the rehearsal the raters agreed with people's own ratings at 0.70 and 0.71. For the confirming part both raters are again
of the same kind, get fifteen rated answers as an example of the scale, and thirty answers of people per object. Rude answers are left out of the list.

**What I expect now.**

| | pass | choosing part | expected |
|---|---|---|---|
| A1 | 0.54 | 0.73 | 0.68 |
| A2 | 0.25 | 0.56 | 0.40 |
| A3 | 0.40 | 0.44 | 0.44 |
| B1 | 0.40 | 0.41 with the object left out | 0.40, a coin toss |
| B2 | 0.35 | none | 0.35 |
| B3 | 0.70 | none | 0.70 |
| C1 | 0.40 and above the best list | 0.50, below the best list (0.64) | 0.42, because these objects have fewer answers. Fails on the second half |
| C2 | 0.70 and not lower | 0.78 (partly predicted) and +0.15 | 0.74 and +0.1 |
| D1 | within 2, 2, 0.90 | 78.5 against 78.3, 5.9 against 6.7, 0.93 | passes |
| E1 | 0.03, 0.8 | 0.027, 0.90 | a coin toss |
| F1 | both above 0 | model 0.013, people 0.007 with 0 inside the interval | fails, because of the people |
| F2 | above 0, a third | 0.034 and 0.000 | passes, by design |
| F3 | each its own the most | search and judge do, switch does not | fails on switch |
| G1 | all three above 0 | 0.18, 0.26, 0.08 | passes |

## Repair: ideas that belong to the object (written before the repair was measured)

**The flaw.** The engine gives nearly the same ideas whatever it is asked about. C1 did not see it, because C1 was badly
chosen: a list that never looks at the object passes it. The numbers, all from parts that had been read before:

| | sixteen choosing objects | six confirming objects |
|---|---|---|
| of the first twenty ideas, named by people for this object | 0.48 | 0.50 |
| the same ideas, named by people for the other objects (mean) | 0.48 | 0.42 |
| two lists of twenty have in common | 0.45 | 0.35 |
| one fixed list of the twenty commonest things for every object: named | 0.57 (object left out) | 0.63 |

People, one half against the other: the twenty things named most for an object are named by the other half at 0.69 for
this object and at 0.34 for another one. Two of their lists have 0.12 in common.

**New data for a clean confirmation.** `rebeaty/aut-multilingual` on Hugging Face, uses of 176 things in several languages with
people's ratings. Fifteen of the things have at least a hundred English answers and were never read here: barrel, basket,
belt, brush, bucket, candle, cardboard, fence, football, hammer, marble, mirror, napkin, pen, umbrella. So far only their
numbers of answers were counted. They are read once, with a committed engine. The set has no licence tag, so nothing of
it is committed.

**New knowledge.** What things served as in earnest, out of web text: sentences like "use X as a Y", "X can be used as a Y",
"turn X into a Y", "X doubles as a Y", "make a Y out of X", "X makes a great Y". The text is a part of C4 (ODC-BY). A
small program reads it as a stream and keeps pairs of known things only. No language model is involved. Seen when this
was written: with 15 files read, people named 60% of the things the text gives at least twice for an object, 34% of those
given once, and 4% of the rest.

**Measures.**

| | measure | pass | guess |
|---|---|---|---|
| H1 | belongs to the object: named by people for this object minus named for the other fourteen | half of what people reach, one half against the other | passes, 0.18 |
| H2 | two lists of twenty have in common | 0.20 at most | passes, 0.15 |
| H3 | named by people for this object, against the fixed list of the 21 objects read before | above it | a coin toss |
| H4 | blind rating with the fixed list in it: share that works; originality against people's mean; share that works and is new | 0.70; not lower; above the fixed list | 0.75; +0.15; 0.42 against 0.33, passes |
| H5 | the judge again: correlation with people's ratings of the fifteen objects | 0.40 | 0.42 |

What the uses engine changes elsewhere (C1, F1, F2, F3, G1) is measured again and reported with the old number beside it.

**First round, one repair at a time**, on the choosing objects, each object left out of what is learned. The guess is what
it does to H1's measure, which is 0.00 now.

| name | in one line | guess |
|---|---|---|
| served | the text says that this object served as the thing | +0.08 |
| alike | the text says that things like this one did | +0.05 |
| usual | what everything gets turned into counts less | +0.04 |
| suits | the meanings are near, of a size, of a stuff | +0.08 |
| trait | the strongest action that object and thing share | +0.02 |
| hubs | how strongly a way leads to the thing is compared with how strongly it does from 400 everyday things | +0.04 |

**Second round.** All 64 combinations, the ten best listed. Guess: all six together reach 0.17, the best without `trait` and
`hubs` 0.16.

**Third round.** Ideas of our own, written here with a guess first. Seen when this was written: the clues `served`, `alike`,
`usual` and what the raters' marks make of them, on 300 to 415 of the 1,024 files. Not seen: anything of the three below.

| name | in one line | guess |
|---|---|---|
| same job | Two things are alike when they served as the same things, whatever they mean: brick and book both held doors open. What one served as is passed on to the other. | tells which object a thing was named for at 0.66 (`alike` 0.69); with `alike` +0.01; the first twenty more original by 0.1 |
| taken apart | The object is asked about as its stuff and its parts: not "tire" but rubber, tread, wheel, and what these served as. | tells which object at 0.60; adds nothing to the value; as a way of its own it makes the first twenty more original by 0.1 and costs 0.03 of what works |
| gaps | A table of low rank is laid through what served as what. Where it expects a pair that no text has, there is a use nobody wrote down. | of such ideas 0.70 work (0.83 of the others), and they are more original by 0.3 |

**A lean in the measure, found on the way.** On the choosing objects the list for an object is made without what people said
about it, but with what they said about the others. So what was named for the other object is helped and what was named for
this one is not, and the difference of H1 comes out too small. The fair way is to leave out both objects of every pair, and
the second and third round use it. The old engine is measured again that way, so that all numbers of the table can be
compared. The fifteen new objects are not in the memory, so there is no lean there.

**A bug of mine, found on the way.** The frequency table holds single words only. A name of two words ("picture frame",
"musical instrument") had the frequency 0 and so counted as the rarest of all, and the clue `common` pushed it into nearly
every list: 35% of the first twenty were such names, and the share that works was expected at 0.73 and measured at 0.64. Now
a name of two words gets its count in books, on the scale of the other table. Everything of the third round that is
compared from here on is measured after this fix.

**Two more ideas of our own, tried before a guess was written.** They say nothing about how well I guess.

| name | in one line | on the choosing objects |
|---|---|---|
| what it takes | For every thing a direction of meaning is learned from everything that served as it. It tells how much an object has what it takes to be a doorstop, also when no text says so. | kept: tells which object a thing was named for at 0.717 alone and 0.728 with `same job`; the difference of H1 0.145 to 0.161 |
| contrast | Every clue is compared with the same clue for 400 everyday things: does this work better here than elsewhere? | left out: the difference of H1 rises to 0.179, but fewer ideas are new and work (0.635 to 0.599), the same exchange as any stronger pull towards the object |

**One more idea, with a guess.** `artifact`: things that people make serve better than what grows, lives or flows. A brick can
be a bookend, it can hardly be a hedgehog. WordNet says of every noun to what field it belongs. Seen when this was
written: in the raters' marks 70% of the ideas whose word is first of all an artifact work, 37% of the animals, 39% of the
stuffs, 33% of the foods. Guess: the area for what works rises from 0.863 to 0.875 on objects left out. Of the first
twenty ideas 0.83 work and not 0.80. The originality falls by 0.05, because animals are funny.

Measured: wrong. The area does not rise (0.863 to 0.862, five readings of the field between 0.860 and 0.862), because the
other clues know it already. Left out. One thing is taken from it as a rule and not as a clue: a word that means nothing
but a kind of person ("princess", "clown") is no thing an object can stand in for. Two of twenty such ideas worked, and
they are 1% of what the engine says. [Correction: until the fifteen objects had been read the second example here was
"goalkeeper". The rule does not catch that word, and the engine said it of the football.]

**The fifteen new objects: which answers count.** The set mixes languages. An answer counts as English when the memory knows
every word of it and none is a small word of another language ("de", "und", "som"). This is the rule by which the objects
were picked, so the counts are the same: pen 572, mirror 270, barrel 192, fence 180, cardboard 179, hammer 174, umbrella 164,
basket 157, brush 147, football 141, belt 139, bucket 136, napkin 107, candle 106, marble 103.

**The blind list for H4.** For each of the fifteen objects the first twenty ideas of the model, ten drawn from the fixed list
and twenty answers of people, all mixed. No random things this time, because the raters told them apart without effort the
last time. If a rater's marks of people's answers correlate with people's own ratings below 0.60, the comparison with
people's mean is void. The comparison with the fixed list stands, since both sides are marked by the same rater in one list.

**What the ideal thinker is.** For uses it has `strict` 0.6 (0.7 in the end, see below), since `strict` is now the least chance
to work and no longer the least worth. The people keep theirs (0.5, spread 0.1).

**The last settings: how they are chosen.** Written after all 1,024 files of the text were counted and before the raters of the
next list were read. So far 58% of what the engine says for the choosing objects was never seen by a rater and is only
predicted. Two new raters get 448 lines: what nobody has marked of the engine's first twenty ideas at three settings (as it
is; a stricter judge, 0.7; no extra pull to the object and a milder judge, 0.5), three ideas per object out of the
gaps, thirty lines that were marked before, and 89 answers of people. The marks go on one scale through the thirty lines.
Then the weights are learned once more, and pull (0 to 0.5) and strictness (0.5, 0.6, 0.7) are chosen by this rule: among the
settings whose share of ideas that work and are new is at most 0.02 below the best, the one whose ideas belong most to the
object.

What the marks so far let expect of the new lines:

| unmarked lines | works | originality | works and is new |
|---|---|---|---|
| the engine as it is, 174 | 0.78 | +0.62 | 0.59 |
| stricter, 170 | 0.82 | +0.52 | 0.57 |
| milder and without the pull, 183 | 0.73 | +0.73 | 0.61 |
| gaps, 45 | 0.38, my guess above was 0.70 | -0.05, my guess was +0.3 above the others | 0.28 |

**What the raters said, and the settings by the rule.** Raters against people 0.59 and 0.63, against each other 0.89 (works) and
0.92 (originality). The engine's new lines came out as expected: 0.81 work (expected 0.78), originality +0.49 (+0.62), 0.59 work
and are new (0.59). Of the gaps 0.58 work: more than the marks let expect, less than my guess of 0.70, and they are not
more original than the others. Left out. After the weights were learned again the best share of ideas that work and are
new is 0.624. Ten settings lie within 0.02 of it. Among them the ideas belong most to the object at a pull of 0.3 and a
strictness of 0.7: 0.89 work, originality +0.40, 0.62 work and are new, the difference of H1 is 0.215.

**A repair of the process, found in the rehearsal.** With the new knowledge the order effect was gone: a simulated person's
later ideas were no more original than the first (-0.0009 per place, before the repair +0.013). Two things in the process
did not fit what is known, and both were changed. Six variants were measured on the choosing objects, 3,000 lists each:

| strength of a memory | the next turn takes another way | slope | named by people | originality |
|---|---|---|---|---|
| logarithm of the count | always | -0.0009 | 0.47 | -0.16 |
| logarithm | when nothing came | -0.0003 | 0.46 | -0.15 |
| logarithm | when less came than on average so far | 0.0008 | 0.47 | -0.13 |
| the count | always | 0.0010 | 0.55 | -0.20 |
| the count | when nothing came | 0.0024 | 0.56 | -0.24 |
| **the count** | **when less came than on average so far** | **0.0064** [0.0053, 0.0076] | 0.56 | -0.17 |

What was met twice as often comes to mind twice as easily (before the setting `gain`), and a way is left when it brings less than the turns did
on average. The second is how people leave a patch in memory (marginal value theorem, Hills, Jones and Todd 2012, 10.1037/a0027373).
Both now hold for every kind of creative thinking. Seen on the way: a person with one thing in mind at a time gets more
original over time, one with many starts with the best. Beaty and Silvia (2012, 10.1037/a0029171) found that of intelligence.

The rule for leaving also changes what the ideal thinker says. Guess, written before measuring: it stays longer where more is
to be had, so the share that works and is new rises by 0.02, two lists have more in common (0.13 to 0.15), and the
difference of H1 falls by 0.01. Then pull and strictness are chosen again by the same rule.

Measured: the share rises by 0.01, two lists have as much in common as before, the difference of H1 stays (0.21).

**What nobody should be told to make.** Among what the engine said for 463 everyday things were a car bomb and, for the rope, a
noose. Explosives, instruments of execution (WordNet's kinds) and six words by hand are no longer things an object can be
turned into, 26 of 8,890. Every table was made again without them. One mark of the raters went with them (rope, noose).

**The last settings.** After both changes the weights were learned once more and the rule was applied again. It gives a pull of 0.4
and a strictness of 0.7. It was a close call: 0.4 lies 0.019 below the best share and belongs by 0.221, the 0.3 of before lies
at the best share and belongs by 0.214. On the choosing objects: 0.89 work, originality +0.37, 0.62 work and are new.

**What I expect now.** Written with the final engine, before the fifteen objects are read. The six objects of the first confirmation
were read long ago and taught the engine nothing, but I looked at what the final engine says for them while writing this:
0.53 are named by people, the difference of H1 is 0.33 (people 0.41), two lists have 0.14 in common. [Correction: "taught
the engine nothing" is wrong. Since the repair the memory holds what people said of five of them, and it helped to choose
the pull. See the last section.]

| | pass | choosing part | expected |
|---|---|---|---|
| H1 belongs | half of what people reach | 0.19, people 0.33 | 0.20, passes |
| H2 in common | 0.20 at most | 0.13 | 0.13, passes |
| H3 against the fixed list | above it | 0.39 against 0.64 | 0.33 against 0.50, fails |
| H4 works; originality; works and is new | 0.70; not below people; above the fixed list | 0.89; +0.37; 0.62, partly predicted | 0.84; +0.30; 0.55 against 0.35, passes |
| H5 the judge | 0.40 | 0.46 | 0.42, passes |
| C1 again | 0.40, and above the best list on five of six | 0.39 against 0.63 | 0.53 (seen); fails on the second half |
| F1 again | both slopes above 0 | people 0.007, model 0.008 | people 0.033 as before, model 0.010, passes |
| F2 again | above 0, a third | 0.034 and 0 | 0.053 and 0 as before, passes |
| F3 again | each its own the most | search and judge do, switch does not | fails on the switch |
| G1 again | all three above 0 | 0.59, 0.29, 0.71 | 0.5, 0.3, 0.5, passes |

H3 will fail and says little: the list of what people say most for anything is, of course, what people say most. What the engine
adds must show in H1 and H4.

**After the reading: the order effect once more.** F1 failed on the six objects. The slope of the model is 0.0007
[-0.002, 0.003] there, where 0.010 was expected. The interval counts simulated people and not objects, and by object the
slope runs from -0.010 to +0.030 [correction: to +0.010], so six objects say little either way. The model's side of F1 needs no answers of people and
can be measured on any object. Taken are all words that the memory knows about as well as the objects in use: the
first meaning is something made (WordNet), one word, concreteness 4.7 or more, frequency 2 or more, no larger than the
largest of the objects in use by the memory's own sense of size, used as at least 60 different things in the text, and none of
the 36 objects used so far. These are 306. They are cut in two by the hash of their names. The first half is measured now, the
second is kept in case something has to be repaired. Forty simulated people for each object, twelve ideas each, the
interval over the objects.

Guess: the slope is 0.004, its interval does not hold 0, and 60% of the objects have one above 0. Whatever comes out, F1 on the
six objects stays failed.

Measured (`bench/creative_own.py order` of commit 9cb62e4): 0.0119 [0.0099, 0.0140] on 153 objects, 81% of them above 0. More than I guessed. The
effect is there and small: from one object to the next it differs as much as it is large. Nothing is repaired, and the second half stays
unmeasured.

## After two reviews

Everything above was written before the reading it speaks of, apart from the corrections in square brackets. Two reviewers
who had not seen the work went through the code, the readings and the write-up. What they found of the measures:

- **H1 looked things up on unequal terms.** The engine's twenty were looked up in what all people named, people's twenty in what
  the other half of them named. On equal terms the engine reaches about a third of what people reach, and H1 misses its mark.
- **H1 leans against new ideas.** An idea that nobody else had counts as if it did not belong to the object. People's twenty are
  the ones most people had, the engine's are chosen for being new.
- **C1, F1, F3 and G1 were read the second time on objects the engine knew something about.** Since the repair the memory holds what
  people said of the paperclip, the bottle, the pants, the spoon and the shovel. Only the object asked about is left out.
- **A rater could see where a line came from.** An idea of the engine is "a doorstop", an answer of people is often a sentence.

`bench/creative_checks.py` of commit 9cb62e4 measures again on fair terms what had been read before. That is a check and no test.

**One more test, H6: does an idea still work when it is moved to another object?** It asks what H1 was meant to ask, and it is
fair to new ideas. Written before the list was made. The engine is the one that read the fifteen objects, unchanged.

- Three sources for each of the fifteen objects: eight of the first twenty ideas of the engine in use, eight of the first engine
  (its lists are in `runs/creative/first_engine.json`), and eight answers of people as they wrote them, spread evenly over their
  ratings. Answers that name the object are left out, because they cannot be moved.
- Every idea stands in the list twice, once with its own object and once with another of the fifteen, drawn so that every object gets
  as many as it gives.
- The engines' ideas are worded as people word theirs. In 89% of the cases that is the bare name, "doorstop", else "as a doorstop" or
  "use it as a doorstop".
- Two new raters mark all lines as before, without knowing that ideas were moved.
- What the move costs is the share that works for the own object minus the share that works for the other.

| | pass | expected |
|---|---|---|
| H6 what the move costs the engine | half of what it costs people's ideas, and the interval above 0 | 0.80 to 0.50, so 0.30; people 0.90 to 0.45, so 0.45; passes |
| the first engine, to see that the test can tell | less than the engine in use | 0.72 to 0.58, so 0.14 |
| H4 again, worded like people: works; originality; works and is new | 0.70; not below people; above people | 0.79; +0.40; 0.52 against 0.45 |

Where the numbers for the engines come from: the engine's own judge expects 0.85 to 0.50 for the engine in use and 0.71 to 0.58 for the
first one.

Changed before any line was rated: at first every line was to be the bare name of a thing, also for people. That broke their
answers ("a fishing", "a puke") and would have helped the engine, so people's answers stay as they were written.

## Fourth round: a crowd of simulated people against people in ten languages

Written before any answer of the confirming part was read. Looked at were the names of its objects, how many answers there are, and how
many of them name a thing.

**What had failed, and why** (all on parts already read):

- *C1, H1, H3, the engine names other things than people do.* The tests compared the thinker who has all the time in the world and
  weighs newness with what most people say. Like must be held against like: 300 simulated people, three ideas each. Seen so, the engine
  had a real fault. What came to mind most came far too often: two simulated people said the same with a chance of 0.07, people with
  0.015. "Gift" and "tool" made up a sixth of all answers.
- *E1, distance of first words.* The whole error came from one cue, "hairdresser", which the norms never asked anybody about. The memory had
  three links for it.
- *F3, without switching fewer kinds of things.* One way of searching holds many kinds by itself, so the number of kinds cannot show
  whether the thinker switched.
- *G1, ties between three tasks in one person.* Simulated people took one mind to all tasks. People hardly do.

**What was changed:**

- A count grows into strength less and less, and what texts say of everything comes to mind less. What people turned things into comes
  to mind more easily among what texts say, and the other way round.
- A fourth way of searching: go through what people turn anything into and see whether this object could be that. Gilhooly 2007
  (abstract) found four strategies in people who thought aloud: uses known before, properties, broad uses, taking apart. The first
  three are in the engine now.
- Where the norms have nothing, words near in meaning come to mind, those first that come to mind easily anyway.
- A quarter of what sets a person apart goes with them from task to task.

What was tried for the strength of ideas, one thing at a time and then together, on 26 objects with answers from nine languages (I1 with the
lists of small groups still in it, order is the slope of originality over the first twelve ideas on 35 English objects):

| | I1 part | H1 part | above the fixed list | overlap | order |
|---|---|---|---|---|---|
| **other way 0.2, fan 0.15, broad uses 0.5: taken** | 0.90 | 0.54 | +0.12 | 0.242 | +0.0042 |
| the same, fan 0.2 | 0.94 | 0.54 | +0.10 | 0.236 | +0.0038 |
| the same, fan 0.1 | 0.91 | 0.53 | +0.14 | 0.247 | +0.0029 |
| the same, own evidence 0.45 | 0.87 | 0.54 | +0.13 | 0.246 | +0.0042 |
| the same and taking apart | 0.89 | 0.53 | +0.12 | 0.241 | +0.0040 |
| other way 0.2 without broad uses | 0.91 | 0.55 | +0.12 | 0.242 | +0.0014 |
| other way 0.25 | 0.86 | 0.54 | +0.12 | 0.244 | +0.0018 |
| other way 0.35 without broad uses | 0.84 | 0.50 | +0.12 | 0.249 | -0.0011 |
| broad uses alone | 0.88 | 0.51 | +0.06 | 0.224 | +0.0055 |
| taking apart alone | 0.88 | 0.53 | +0.05 | 0.220 | +0.0024 |
| none of these, only the flatter counts | 0.85 | 0.49 | +0.04 | 0.219 | +0.0019 |

Taking apart (what the object's stuff and its parts serve as) gave nothing on top and was left out. The memory knows parts of
few objects.

**Data.** Answers to the alternate uses task with people's marks in the release of MuCE that covers many languages. Things are found in an
answer with word lists from ConceptNet and no translation by a model (`bench/cr_abroad.py`). The choosing part are the objects whose
English answers had been read in the rounds before: 26 objects, nine languages, 14,356 answers that name a thing. The confirming part are
all others: 128 objects, most of them asked in Chinese only. A cell is one object in one language, with at least 25 answers that name a
thing. Where a list of what people say most is needed, it is made from at least 100 such answers. In smaller groups most things
were said once, and a list of them is no yardstick: against one the engine would have passed without deserving it.

**What a simulated person lacks when the search is weakened (K).** The survey calls it disputed what the default network adds, and the
role now holds three readings. Shofty 2022 found fewer ideas, 2.64 to 1.95. Bartoli 2024 found less distant ones, 0.97 to 0.94, and no fewer.
In the first reading 26% of the turns bring nothing. That share is taken from the study, so the number of ideas has to come out right and
says little. What can fail is that nothing else changes. In the second nobody notices whether an idea is new. Nothing in it is
fitted to a number.

| | pass | choosing part | expected |
|---|---|---|---|
| I1 The crowd's twenty commonest things: own share minus share for other objects, against the same for people of another country | 0.75 of it | 0.79 | 0.8, close to the mark |
| I2 The crowd's own share above that of the list of twenty things people say most of anything | interval over objects above 0 | +0.12 [0.07, 0.17] | passes |
| H1 again: own minus other in cells of 100 answers and more, against the other half of the same people, both looked up in the same half | half of it | 0.56 | 0.55, close to the mark |
| I3 Every stage gives what it is there for, by people's yardsticks: without the search less overlap with what people say; without the judge fewer ideas that people had, too; without the value and without switching people find the ideas less original | each of the four intervals above 0 | 0.083, 0.090, 0.030, 0.034, all above 0 | the first three pass, switching two times in three |
| I4 The thinker's first twenty ideas: how original people find those that they had, too | above the average answer and above answers that name a thing, intervals above 0 | +0.30, +0.23 | +0.2, +0.15, less than before because small groups mark with much noise |
| I5 Later ideas are more original: people by the place of the answer (newspaper, Chinese, 1,718 answers with a number), the engine on the 153 objects kept back | both intervals above 0 | people +0.10 a place, engine +0.0062 | both pass, the engine at 0.006 |
| J1 First words where the links are hidden, 1,000 new cues: mean distance; people's answers among the first twenty | within 0.03; 0.35 | 0.570 against 0.580; 0.41 | passes |
| K fewer: ideas left; distance and originality | in 0.66 to 0.81; change by less than 0.02 | 0.746; -0.002, -0.006 | passes |
| K plainer: distance left; ideas left | 0.95 to 0.99; 0.97 to 1.03 | 0.970; 0.996 | passes |

I3 replaces F3. The yardsticks were chosen after a look at twelve of them on the choosing part. The two that speak against a stage there:
without the value the crowd says a little *more* of what people say (+0.010), because people's common answers are not the ones worth most,
and without switching it says more in the same time (54 ideas in two minutes for 46).

Two repairs of what was read before. They are no tests: E1 on its confirming part (expected 0.016, limit 0.03; it was seen while the number of
words was set), and G1 as J3, ties inside the 95% intervals of people: three of three on the half that `SHARED` was chosen on, two of three
expected on the other.

**Measured on the confirming part, read once** (`runs/creative/crowd_confirm.json`; 128 objects, 145 cells, 15,499 answers that name a
thing). Every criterion that had been fixed is met. (The sixth round shows that H1, I2 and I4 were met on unequal terms only.)

| | pass | measured | | as expected? |
|---|---|---|---|---|
| I1 | 0.75 | 0.816 (16 cells of 11 objects; crowd 0.306 own, 0.127 other; another country 0.361, 0.142) | passes | yes |
| I2 | above 0 | +0.062 [0.039, 0.085], above on 82 of 128 objects | passes | half of what the choosing part gave |
| H1 again | 0.50 | 0.527 (20 cells of 17 objects; crowd 0.385, 0.080; people 0.662, 0.084) | passes | a little less |
| I3 search | above 0 | 0.078 [0.066, 0.090] | passes | yes |
| I3 judge | above 0 | 0.064 [0.058, 0.071] | passes | yes |
| I3 value | above 0 | 0.021 [0.011, 0.031] | passes | yes |
| I3 switch | above 0 | 0.027 [0.011, 0.044] | passes | yes, this was the uncertain one |
| I4 | above 0, twice | +0.21 [0.13, 0.30]; +0.10 [0.01, 0.19] | passes | yes; the second by little |
| I5 | above 0, twice | people +0.055 a place [0.037, 0.074]; engine +0.0056 [0.0045, 0.0067] | passes | engine yes, people half as steep |
| J1 | 0.03; 0.35 | 0.562 against 0.576; 0.414 [0.399, 0.429] | passes | yes |
| K fewer | 0.66 to 0.81; 0.02 | 0.749; distance -0.003, originality -0.003 | passes | yes |
| K plainer | 0.95 to 0.99; 0.97 to 1.03 | 0.965; 1.004 | passes | yes |

The repairs: E1 0.0156 (limit 0.03, largest error 0.045). J3 two of three. The tie between uses and links is 0.064 and people's interval,
from two objects and twenty problems, ends at 0.017.

What the numbers do not say:

- Two simulated people still say the same more often than two people do, 0.021 against 0.012.
- The parts differ by language. In the three English cells, all small (81, 75 and 33 answers), the crowd's things were no more this
  object's than any other's (0.100 against 0.115). In the 107 Chinese ones they were (0.246 against 0.139).
- I4 rests on the 488 of 2,900 ideas that people had, too. About the others people's marks say nothing.
- The slope of the engine and the slope of people are on different scales and are not to be compared.

## Fifth round: likenesses

Written before any answer of the confirming half was read. Looked at were the names of its beginnings and how many answers there are.

**What is built.** A fifth kind of question for the same process: what is a slow train like (`like slow train`), and what is red at all
(`like red things`). Making metaphors goes with the left angular gyrus, the dorsomedial prefrontal and the posterior cingulate cortex,
and with a flexible use of what the memory knows (Benedek 2014, abstract). These are the parts the role already runs through, so the role stays as it
is. New are only four ways of searching, a judge and a value (`brain/calc/creative/liken.py`):

- *said*: the quality makes people think of it, or it makes them think of the quality. *known*: people describe it so. *books*: books compare with it,
  "as slow as a snail". *near*: it means nearly the same as the quality.
- The judge asks whether the thing goes with this quality rather than with another one. Its six numbers were learned on the choosing half.
- The value is that chance times the distance of meaning from the topic, because people mark a likeness the higher the farther it is.

The new memory for it is a count of comparisons in the five-word sequences of Google Books (`tools/count_similes.py`): 54,540 pairs of
3,637 qualities. Every other table of the memory is the same as before, so nothing measured in the rounds before changes.

**What is left out.** Words that insult are never said, in no kind of question (`unsaid.txt`). A likeness names nobody by sex, kin, people or
faith. The command likens no person to anything, and it asks for no new uses of one. The measurement is not touched by that: two
beginnings are about a person (child, baby) and are calculated like the others.

**Data.** The English metaphors of MuCE, "The slow train is...", finished by 45 to 79 people each, every answer with people's mark of its
originality. A hash of the beginning's text halves them: 24 beginnings with 1,525 answers to choose on, 26 to confirm. A reader of 60 lines
takes the thing out of an answer ("a snail in the snow" is a snail) and finds one in 58% of them. The instances ("name something red") are
five concepts and three, too few for a mark. They are reported only. MuCE says of itself that the conditions of its sources go on
to apply, so no answer and no table of answers is committed.

**What was tried on the choosing half**, by the part of L1:

| | part |
|---|---|
| **as built** | 0.44 |
| names of two words come to mind by meaning, too | 0.42; they are 16% of what the crowd says and 4% of what people say |
| nothing comes to mind by meaning alone | 0.49, but the crowd says the same things over and over, and rare qualities have nothing |
| without what is nearly the topic itself | 0.43; people say it, too, though they mark it low |
| without what books compare | 0.33 |

| | pass | choosing half | expected |
|---|---|---|---|
| L1 The crowd's first likeness (300 simulated people, a minute each) is what a random person said, against how often two people say the same; and its own beginning against the others | 0.25 of it; own above the others on 20 of 26 | 0.44 [0.27, 0.63]; 22 of 24 | 0.38; 23 |
| L2 The judge tells what people said of this beginning from what they said only of others, area under the curve | 0.70 | 0.757 [0.728, 0.783], beginnings left out 0.757 | 0.74 |
| L3 People mark a short answer the higher the farther its thing is from the topic, correlation within a beginning | interval above 0 | +0.23 [0.12, 0.35] | +0.2 |
| L4 What books compare adds to L1 | interval above 0 | +0.11 [0.03, 0.21] of it | +0.08, two times in three |
| L5 Without the search, without the judge and without switching fewer of the crowd's likenesses are among those people had | each of the three intervals above 0 | 0.035, 0.011, 0.009 | 0.03, 0.01, 0.01; the first is safe, the others four times in five |

The value has no mark. Without it the crowd names a little more of what people had (-0.003 lost) and people like these a little less (0.024
[-0.009, 0.054] of a standard deviation). That is about even odds on 26 beginnings, and a test that passes by luck says nothing.

**Measured on the confirming half, read once** (`runs/creative/like_confirm.json`). Every criterion that had been fixed is met. (The sixth
round withdraws L1.)

| | pass | measured | | as expected? |
|---|---|---|---|---|
| L1 | 0.25; 20 of 26 | 0.414 [0.260, 0.614] (crowd and a person 0.0090, two people 0.0217, other beginnings 0.0006); 22 of 26 | passes | yes |
| L2 | 0.70 | 0.769 [0.732, 0.801], the lowest beginning 0.48 | passes | a little better |
| L3 | above 0 | +0.153 [0.074, 0.231], 630 short answers | passes | yes, weaker |
| L4 | above 0 | +0.052 [0.009, 0.113] | passes | by little, half of what the choosing half gave |
| L5 search | above 0 | 0.027 [0.017, 0.039] | passes | yes |
| L5 judge | above 0 | 0.010 [0.006, 0.015] | passes | yes |
| L5 switch | above 0 | 0.009 [0.005, 0.014] | passes | yes |

Without a mark: without the value the crowd names as much of what people had (-0.002 lost [-0.005, 0.000]), and people like it less by 0.032
[0.003, 0.061] of a standard deviation. The three instances give a part of 0.46 [0.16, 0.85].

What the numbers do not say:

- Two of the crowd say the same with a chance of 0.055, two people with 0.022. The crowd is still too much of one mind here.
- The thinker's likenesses are no better than people's. 35 of 260 were among people's short answers, and people marked those 1.2 points
  lower than the others, with a standard error of 0.8. About the 225 that nobody had the marks say nothing.
- People mark a thing the lower the better it goes with the quality (-0.18 [-0.28, -0.07]). The judge asks for exactly that, so it
  keeps out nonsense and does not look for what people admire.
- Everything was measured in English. The Korean questions go through a dictionary and a table made by hand.

**Repaired after the reading.** Ten names of persons by sex, kin, people or faith had been missed and still came up in likenesses, "hag" for
an old book. They are taken out now. The same half once more, which is a check of the repair and no test: L1 0.413 [0.258, 0.615], 22 of 26;
L2 0.769; L3 +0.153; L4 +0.050 [0.007, 0.111]; L5 0.027, 0.010, 0.009 (`bench/creative_checks.py likenesses` of commit 9cb62e4).

## Sixth round: the same terms for everybody, and people nobody had read

Written before anything of the parts to confirm on was read with these yardsticks. **It is the last round.** Whatever comes out is
reported, and nothing is repaired afterwards.

**Why another round.** A second review recomputed rounds four and five from the answers. It found no fault in the reading, but several
passes rest on terms that were not the same for everybody. All of that was reproduced.

| what was said | what holds |
|---|---|
| H1 again passes with 0.527 | The crowd's list was made from 900 ideas, the people's from half of their answers. With as many answers on both sides it is 0.388 [0.23, 0.57]. **H1 is still missed.** |
| I2: the crowd names more than the fixed list, +0.062 | The fixed list comes from English answers to 21 objects. Against a list made the same way from the choosing part it is -0.003 [-0.026, 0.022], against that of the same language -0.031 [-0.055, -0.006]. **Withdrawn.** |
| I4: people find the thinker's ideas more original, +0.21 and +0.10 | Any thing that people named gives +0.22 and +0.10, because the commonest answers, which are marked lowest, count once each. Against such a thing the thinker has +0.041 [-0.053, 0.134]. **Withdrawn.** |
| I1 passes with 0.816 | True of 16 cells of 11 objects, but the interval is [0.48, 1.22]. |
| I5: people's later ideas are more original | They are the answers to one question by writers nobody knows. From the fourth place on it is +0.029 [-0.003, 0.062], and where the writers are known nothing rises after the third idea. |
| L1 passes with 0.414 | One draw from what books compare reaches 0.745 by that yardstick, one from the association norms 0.730. Without the topic the engine did better than with it. **Withdrawn.** |
| L2 passes with 0.769 | Nearness of meaning to the quality alone reaches 0.737. The judge adds 0.031 [0.018, 0.046]. |
| 128 objects nobody had read | 127. "Book" had been read in English. |

**The yardsticks now** (`bench/creative_fair.py`).

- A list of twenty things is worth the share of people's answers that name one of them. That does not hang on how many answers there are.
- Whoever knows less is an opponent: what people of the same language name most for other objects, a thing picked by chance among all
  that people named, the engine with another topic, and each table the engine reads by itself.
- Whether the crowd says what people say is the cosine of the two shares. It is 1 when both say the same things equally often, and it
  falls when the crowd is too much of one mind.
- Every number has a 95% interval over objects or beginnings.

**What was changed in the engine, on the choosing part only.** The engine of the fifth round was measured by the same yardsticks
(`bench/creative_before.py`).

- *One rule of search* for uses and likenesses. How easily a thing comes to mind is the product of what its sources count, to the power
  0.2, times a bump that favours what is neither the same nor unrelated. Two numbers take the place of seven.
- *Newness counts double* what the raters' marks had taught.
- *Likenesses.* The judge is learned from 582 marks of language models on the choosing half, and among what it lets pass only the
  distance from the topic counts. Before, the judge's own sureness was a factor of the value and worked against people's marks.
- *Everybody has an opinion of their own.* Chance moves what a simulated person thinks of a thing, once per person and thing, by one unit on
  the logistic scale. The basis: two trained raters of the same answers for a bowl agree by 0.40, 0.28 and 0.23, so that what they do
  not share spreads about 1.5 times as much as what they do. The engine's own judgements spread 0.7 to 1.3 units. One unit is the round
  number in between. Without it two of the crowd said the same likeness with a chance of 0.129, with it 0.042, people 0.025.
- *Never said* are now also names of peoples, more insults and names for persons.

| choosing part | fifth round's engine | now |
|---|---|---|
| U1 covers more of its own object's answers than of others' | +0.113 [0.086, 0.144] | +0.109 [0.077, 0.145] |
| U2 the same as a part of what half of the people reach | 0.548 [0.435, 0.648] | 0.550 [0.426, 0.664] |
| the crowd's list against the popular list | -0.001 [-0.029, 0.027] | +0.016 [-0.016, 0.047] |
| U4 cosine of crowd and people | 0.378 [0.342, 0.415] | 0.422 [0.381, 0.464] |
| U5 the thinker's ideas against a thing picked by chance among all that people named | +0.111 [-0.009, 0.216] | +0.189 [0.080, 0.291] |
| L1 cosine of crowd and people, likenesses | 0.296 [0.201, 0.386] | 0.534 [0.367, 0.683] |
| the same, more than with another topic | -0.018 [-0.063, 0.029] | +0.095 [0.025, 0.169] |
| the same, more than the best single table | +0.036 [-0.015, 0.082] | +0.274 [0.161, 0.363] |

So the search for uses is simpler and about as good as before, and the likenesses are much better.

**Tried and left out: taking the object apart.** Gilhooly 2007 ties new uses above all to that. On the choosing part, ideas that only a
part of the object can serve as are 8% of people's answers, and people mark them 0.11 of a standard deviation higher [-0.02, 0.25]. A
way of searching through the parts the memory knows changed nothing for sure (U1 0.105, U2 0.54, U5 +0.22 [0.09, 0.37]) and took the
ideas that people had, too, from 27% to 20%. The memory knows the parts of few objects. This is a limit of the engine.

**Data to confirm on.**

- *Uses:* the 127 objects of the fourth round in their nine languages and English. They are **read a second time**, and the numbers in the
  first table above were seen. The engine was changed on the choosing part only, but a second reading proves less than a first.
- *Likenesses:* 53 beginnings nobody had read, 50 of them Spanish with 3,390 answers, and "boring class", "bad movie", "messy room" in
  English. No beginning is one of the 50 read before. Single words are: eleven qualities (clean, dark, empty, fast, full, long, slow,
  smooth, strong, wet, young) and three topics (car, train, tree) occur in the choosing half. The Spanish reader takes the noun after
  "como un" or else the first one. It was written on 40 made-up answers.
- *One idea after the other:* what is known here is who wrote what in which order. A brick and a newspaper, 166 people each, in Spanish,
  marked by two experts ([Zenodo 23698633](https://zenodo.org/records/23698633)). Tin cans, 123 people, and cardboard boxes, 101, in English
  ([Zenodo 6323426](https://zenodo.org/records/6323426)), where the numbers next to the answers are distances a program counted and no
  marks of people. While the file was opened, the first letters of about 35 answers for tin cans were printed (watches, earrings,
  plant pots, stencils). The opinions (fourth point above) were put into the engine after that. Nothing about cans was looked at for them.
- *Two blind ratings* (`bench/blind_rating.py`, `bench/blind_likes.py`) by two different language models that see only the lines, fifteen
  lines with people's marks and no word about where a line comes from. Uses: 25 of the 127 objects drawn by chance, for each the thinker's
  first eight ideas, eight answers of people spread over their marks and put into English word for word, four first ideas of simulated
  people, four things people named, and four of the fixed list, all things worded alike. Likenesses: the 26 beginnings of the
  fifth round's confirming half and the three unread English ones, for each the thinker's first six, six answers of people, the bare
  things in them, and four of simulated people. As before, the raters' marks for originality count only if each of the two agrees with
  people's marks by 0.60 or more. On the choosing half of the likenesses they did not (0.48 and 0.37).

| | pass | choosing part | expected, and how likely a pass is |
|---|---|---|---|
| U1 The crowd's twenty commonest things cover more of the answers to their object than of those to the others of the language | interval above 0 | +0.109 [0.077, 0.145] | +0.10; certain |
| U2 The same as a part of what half of the people reach, in cells of 100 answers and more. The mark is the one H1 had from the start | 0.50 | 0.550 [0.426, 0.664] | 0.42; one in three |
| U3 What the crowd says and what is popular together cover more than what is popular alone | interval above 0 | +0.071 [0.051, 0.092] | +0.05; certain |
| U5 Those of the thinker's twenty ideas that people had, too, are marked higher than a thing picked by chance among all that people named | interval above 0 | +0.189 [0.080, 0.291] | +0.10; two in three |
| S1 With one way of searching in place of four the crowd's ideas overlap less with people's | interval above 0 | 0.080 [0.057, 0.108] | 0.08; certain |
| S2 Without the judge fewer of them were had by people | interval above 0 | 0.043 [0.034, 0.054] | 0.05; certain |
| S3 Without the value people find them less original | interval above 0 | 0.033 [0.018, 0.049] | 0.02; four in five |
| S4 Without switching, too | interval above 0 | 0.016 [-0.008, 0.041] | 0.015; two in three |
| K1 The reading "number": ideas left; distance left; originality lost | 0.66 to 0.81; above 0.98; below 0.02 | 0.747; 0.997; 0.004 | the same; certain |
| K2 The reading "originality": distance left; ideas left | interval below 1; 0.97 to 1.03 | 0.969 [0.965, 0.974]; 0.995 | the same; certain |
| L1 The crowd says what people say more than each of the four tables does by itself | four intervals above 0 | +0.34, +0.28, +0.33, +0.27, the lowest bound 0.15 | +0.2; nine in ten |
| L2 And more than it does with the topic of another beginning | interval above 0 | +0.095 [0.025, 0.169] | +0.06; three in four |
| L3 People mark a likeness the higher the more it is worth to the engine | interval above 0 | +0.23 [0.10, 0.35] | +0.15; nine in ten |
| L4 The thinker's twenty likenesses (a slip of the pen: ten, then and now, `creative_like.TOP`) are ones people had for this beginning rather than for others | interval above 0 | +0.113 [0.059, 0.179] | +0.08; certain |
| O1 How much more original every further idea is, by the engine's estimate: simulated people within the interval of people | inside | -0.002, people -0.003 [-0.015, 0.010] | three in five |
| O2 How much more alike two ideas are that follow each other than two that stand farther apart: the same | inside | +0.012, people +0.001 [-0.022, 0.025] | even odds |
| B1 Uses, blind: the thinker's ideas work | 0.70 | 0.83 by its own judge | 0.80; nine in ten |
| B2 They are as original as people's answers; more of them than of people's work and are more original than people's mean | difference of 0 or more, twice | | +0.3, +0.05; two in three, if the marks count, which is even odds |
| B3 Likenesses, blind: the thinker's make sense | 0.50 | 0.68 | 0.60; nine in ten |
| B4 The engine knows how sure it can be: its own mean chance minus the share the raters find good, for uses and for likenesses | within 0.10, twice | likenesses -0.05 | four in five each |

If the chances are right, about 16 of the 20 are met. What a miss would mean: U2, that the crowd knows less than half as much about an
object as a group of people does. U5, that the thinker's ideas are no more original than whatever people come up with. S4, that switching
adds no originality. L2, that the crowd looks for the quality and forgets the topic. O1 and O2, that the course of its thinking is
not people's.

Reported without a mark: U4 and the crowd's own list against the popular one (the crowd is not made to know what people of one
language say most), the older engine by the same yardsticks, single languages, and what the raters say of the other sources.

**Measured on the confirming part, read once** (`runs/creative/fair_confirm.json`, `rating_abroad.json`, `rating_likes_confirm.json`). 16 of the 20 criteria
are met, three are missed and one does not count. Nothing was changed in the engine afterwards.

| | pass | measured | | as expected? |
|---|---|---|---|---|
| U1 | above 0 | +0.086 [0.072, 0.101] (112 of 127 objects above 0; 16.9% of the answers to its own object, 8.3% of those to others) | passes | yes |
| U2 | 0.50 | 0.496 [0.321, 0.686] (16 cells of 14 objects; crowd 0.110, half of the people 0.222) | **misses** | better than expected, and short by 0.004 |
| U3 | above 0 | +0.034 [0.020, 0.049] (20.3% to 23.7%, 123 objects) | passes | a little less |
| U5 | above 0 | +0.050 [-0.044, 0.143] (449 ideas for 122 objects) | **misses** | half of what was expected |
| S1 | above 0 | 0.068 [0.056, 0.080] | passes | yes |
| S2 | above 0 | 0.035 [0.032, 0.039] | passes | yes |
| S3 | above 0 | 0.016 [0.007, 0.025] | passes | yes |
| S4 | above 0 | 0.022 [0.004, 0.043] | passes | yes, this was the uncertain one |
| K1 | 0.66 to 0.81; above 0.98; below 0.02 | 0.749; 0.996; 0.006 | passes | yes |
| K2 | interval below 1; 0.97 to 1.03 | 0.967 [0.963, 0.970]; 1.001 | passes | yes |
| L1 | four intervals above 0 | +0.21 [0.14, 0.29], +0.27 [0.17, 0.36], +0.30 [0.19, 0.40], +0.25 [0.15, 0.35] (crowd 0.446; 38 beginnings) | passes | yes |
| L2 | above 0 | +0.032 [0.004, 0.072] | passes | half of what was expected |
| L3 | above 0 | +0.074 [0.013, 0.142] (1,024 answers) | passes | half of what was expected |
| L4 | above 0 | +0.118 [0.069, 0.169] | passes | yes |
| O1 | inside | +0.0007, people +0.0027 [-0.0009, 0.0070] | passes | yes |
| O2 | inside | +0.011, people +0.015 [0.004, 0.026] | passes | yes |
| B1 | 0.70 | 0.772 [0.696, 0.839] (197 ideas for 25 objects; bare things people named 0.783, people's whole answers 0.844, the fixed list 0.640) | passes | yes |
| B2 | 0 or more, twice | the raters agree with people's marks by 0.33 and 0.40, so theirs do not count. By them it would be +0.25 [0.01, 0.46] and +0.05 [-0.06, 0.15] | **does not count** | even odds had been given |
| B3 | 0.50 | 0.490 [0.379, 0.599] (145 likenesses; for 2 of the 29 beginnings the thinker had none; bare things people named 0.600, people's whole answers 0.738) | **misses** | no, a pass was called nine in ten. Short by 0.010 |
| B4 | within 0.10, twice | uses +0.046 [-0.024, 0.126], likenesses +0.099 [-0.004, 0.201] | passes, the second barely | yes |

What the numbers do not say:

- **The crowd's own list is worse than what is popular.** The twenty things that people of a language name most for other objects cover 20.3% of the
  answers, the crowd's twenty 16.8%, less by 0.035 [0.017, 0.052]. On the choosing part it had been above by 0.016. What the crowd
  adds is U3.
- In the two English cells, both small, the crowd's things are named more for the other objects (4.7% against 10.9%).
- **O1 is a weak pass.** By the engine's estimate nothing rises, in people or in the crowd. The two experts who marked the bricks and
  newspapers do see a rise in people, 0.025 of a standard deviation with every idea [0.013, 0.037]. The engine's estimate misses what they
  see, and nobody has marked the crowd's ideas in their order.
- L2 is small. With no topic at all the crowd still reaches 0.40 of the 0.45. Most of what makes a likeness fit comes from the quality.
- Two of the crowd say the same use with a chance of 0.0139, two people with 0.0118. For likenesses it is 0.054 and 0.056.
- **The likenesses that make no sense.** Three beginnings gave 18 of the 59 that both raters turned down, and none of theirs was accepted. They
  are a high mountain (wages, kidney), a wide ocean (pencil, valve) and an important meeting (hardware, oil). The engine takes the quality there
  as it is said of anything, high as of wages, and not as it is said of a mountain. The raters were stricter here than on the choosing
  half, with people's answers too (0.74 for 0.84). Against bare things of people the thinker is short by 0.12 [0.00, 0.25].
- For uses the raters find the thinker's ideas as good as the bare things people named (-0.01 [-0.12, 0.09]). The first ideas of simulated
  people work less often (0.67).

**The fifth round's engine by the same yardsticks**, on the same part (`fair_before.json`):

| | fifth round's engine | now |
|---|---|---|
| U1 | +0.089 [0.075, 0.104] | +0.086 [0.072, 0.101] |
| U2 | 0.494 [0.324, 0.692] | 0.496 [0.321, 0.686] |
| U3 | +0.032 [0.015, 0.049] | +0.034 [0.020, 0.049] |
| the crowd's list against the popular list | -0.047 [-0.065, -0.028] | -0.035 [-0.052, -0.017] |
| U4 cosine of crowd and people | 0.342 [0.309, 0.379] | 0.384 [0.349, 0.422] |
| two of the crowd say the same use (people 0.012) | 0.021 | 0.014 |
| U5 | +0.040 [-0.056, 0.138] | +0.050 [-0.044, 0.143] |
| L1 cosine of crowd and people, likenesses | 0.231 [0.151, 0.319] | 0.446 [0.285, 0.587] |
| the same, more than the best single table | -0.004 [-0.077, 0.066] | +0.211 [0.135, 0.285] |
| the same, more than with another topic | +0.028 [-0.007, 0.067] | +0.032 [0.004, 0.072] |
| the same, more than with no topic | -0.054 [-0.105, -0.008] | +0.046 [0.010, 0.092] |

For uses the simpler rule does as well as the seven numbers it replaced, and the crowd is less of one mind. For likenesses the crowd is about twice
as much like people as before.

## Seventh round: what was missed is repaired, and asked of answers nobody had read

Written before anything of the parts to confirm on was read, except where it says so.

**The rule that is broken here.** The sixth round was announced as the last, with nothing to be repaired after it. Three
of its criteria were missed and one did not count, so what it was all for, an engine that comes up with ideas as people
do, was not shown. This round repairs the engine and asks again. The record of the sixth stays as it is: 16 of 20 met.
Nothing below turns one of its misses into a pass. Whoever tries again gets another chance to pass by luck. Against that
the yardsticks and the marks stay the same, what was missed is asked of answers nobody had read (U5 only in part, see
below), and everything is read once.

**What was wrong**, found on the choosing part and on what the rounds before had read.

| | sixth round | what was wrong | what was done |
|---|---|---|---|
| U2 the crowd knows half as much about an object as people do | 0.496 for 0.50 | A count grew into strength to the power 0.2, so that what everybody turns an object into came to mind hardly sooner than what one in a hundred does. The memory knew only what people had said of the choosing objects | What people would turn 1,476 things into (ATOMIC 2020) takes the place of these answers. Counts go into strength by their geometric mean to the power 0.75 |
| U5 the thinker's ideas are marked higher than any thing people named | +0.05 [-0.04, 0.14] | Its sense of what is original knew distances, but not what kind of idea people find original | It is learned from people's marks again, and what the idea means is a sign itself. The value of a use is how original it is, less when people turn anything into that |
| B2 as original as people's answers | does not count | Language models do not mark originality as people do (0.33 and 0.40) | A published judge that was trained on people's marks, Ocsai 1 (Organisciak and others 2023, 10.1016/j.tsc.2023.101356), says how original an idea is. It agrees with people's marks within an object by 0.70, on 3,030 answers it was not trained on. The raters say whether an idea works |
| B3 the thinker's likenesses make sense | 0.490 for 0.50 | "High wages" stand in books, so wages were high as a mountain is | What texts on the web liken, "as high as a kite", takes the place of the words that stand side by side in books. The judge is learned from 2,124 marks and from 717 likenesses of Fig-QA with their opposites |
| O1 later ideas are more original | passed, but nothing rose in anybody | The search never left the strongest links | From the first find on it spreads out with every switch. See below |

**A course of thought that people have and the engine did not.** Where it is known who wrote what in which order,
people's later ideas are more original (Wang and others 2017, 10.1016/j.neuropsychologia.2017.03.001; Hass and Beaty
2018, 10.3389/fpsyg.2018.02327), by little and in groups rather than in every person (Barbot 2026,
10.3390/jintelligence14060100). They also begin alike. Two people say the same in the first place far more often than in
the sixth: 8.7, 3.4, 2.1, 1.9, 1.8 and 1.6% at places one to six for uses (mean of five objects), and the same falls in
the lists of 4,286 people who named ten words. The crowd agreed by 0.8 to 1.0% at every place, and does by 5.2, 4.1,
1.8, 1.3, 1.0 and 0.9% now. Search starts at the strongest links and, once something was found, spreads out with every
switch, as attention looks farther afield when a task pays less (Aston-Jones and Cohen 2005,
10.1146/annurev.neuro.28.061604.135709). How fast it does so, how strongly a word pulls the next one and how far people
are apart, six numbers in all, were fitted to three things the lists of ten words show and to nothing about uses. At
first search spread out from the start. Then simulated people solved 25% of the 144 link problems in half a minute, and
their wrong answers were less like people's. Who has found nothing yet is not getting less than before, so now nothing
spreads until then, and they solve 34% (the sixth round's engine 40%, people 54%). The rise was found on people's
answers for a fork, a brick, a newspaper, tin cans and boxes. These served to choose, so O1 and O2 are asked of others.

**Something the crowd said and nobody else.** One idea in thirteen of the crowd was a gift, of people one in three
hundred. Of the seven ways in which the reader of the web heard that a thing serves as another, one had brought it:
every fourth "X makes a great Y" says "gift". That way is dropped. The text was read again, all 1,024 files, with the
six others and a seventh ("hold X like a Y"), which now also hear "used as decoration" and "a back scratcher" for what
the memory knows as one word. It tells 1,383,416 pairs of things now and told 912,042 before. 1.3% of the crowd's ideas
are still gifts, of people's 0.3%.

**Changed besides.**

- *The thinker* is as strict with likenesses as with uses, 0.65 for 0.7. At 0.7 it was silent for 62 of 334 beginnings
  of Fig-QA, at 0.65 for 31.
- *What works* is learned from 3,427 ideas for 121 objects, among them 600 for sixty objects nobody was asked about.
- *A turn that brings no more than all turns so far did on average*, itself included, is the last one along its way.
- *What is original* is told better than before where nothing was learned from: by 0.60 for 0.54 within the fifteen
  objects of another set, and better in eight of nine other languages. For the bowl of the first rounds it is told
  worse, 0.345 for 0.402, which is just under the 0.35 that had been asked for then.

**Tried and left out.** Spreading out with every turn and not only with every switch (switching and value then did less
by people's marks). More signs for the judge of likenesses (that a thing is there to make others so, as soap is for
clean; how common and how concrete the thing and the quality are; in how many texts they stand together; what the thing
is best known for): all within chance. For the topic to count more in likenesses: what it makes people think of, what it
has in common with the thing, nearness counted twice (none made L2 larger). What people themselves do was looked at in
591 similes out of books and 288 of Fig-QA. There nearness of meaning to the topic tells the thing by little in the
first and not at all in the second, so L2 is a small effect in people, too. Ten more ways to hear that something serves
as something ("X becomes a Y", "X as a Y", "make a Y with X", "use X for a Y" and others brought nothing or did harm).
What texts say of everything counting less (no better once the gift was gone).

On the choosing part, both engines by the same yardsticks:

| | the sixth round's engine | now |
|---|---|---|
| U1 | +0.108 [0.076, 0.145] | +0.121 [0.094, 0.151] |
| U2 | 0.550 [0.425, 0.664] | 0.559 [0.456, 0.652] |
| U3 | +0.071 [0.051, 0.092] | +0.087 [0.070, 0.102] |
| U5 | +0.189 [0.080, 0.291] | +0.399 [0.262, 0.490] |
| L1, how like people, 23 beginnings | 0.534 | 0.520 |
| L1, 334 beginnings of Fig-QA | 0.141 | 0.143 |
| L2 | +0.095 [0.025, 0.169] | +0.102 [0.047, 0.166] |
| L4, 23 beginnings | +0.113 [0.059, 0.178] | +0.159 [0.101, 0.218] |
| L4, 334 beginnings of Fig-QA | +0.062 [0.037, 0.089] | +0.080 [0.053, 0.111] |

So by these yardsticks the thinker gained much and the crowd little. That more of the thinker's likenesses make sense
showed in two blind lists made on the way: 0.64 and, after the judge had learned from it, 0.76 (people's own things 0.79
and 0.73).

**Data to confirm on.** Nobody had read any of these answers. The engine, its numbers and the benches were finished
before.

- *Uses* (`bench/cr_fresh.py`). 201 students and ten objects, two minutes each, unmarked (Dumas and Dunbar 2016,
  10.1371/journal.pone.0142567). A brick and a paperclip, 220 people, one rater
  ([files](https://github.com/rebekap01/aut-utility-prediction)). A belt, a book and a stick, 34 people, and a tin can,
  338, in Dutch with two raters (same place). How the students' answers are parted was made on those to the fork, so
  nine objects count. The memory knows no such thing as sandals, so they are asked about as a sandal, as the command
  does. Of the students a part was asked to answer as a poet or as a librarian would.
- *Some of the objects are not new, the answers are.* From other people the brick, the paperclip, the book, the table,
  the pants, the shovel and the belt had been read in English, the trumpet and the table in German, the hammer in
  English and Italian, the can in other languages. The thinker's ideas for a truck had been rated, no answers to it
  read. Carrot, sandal and stick were never read or rated.
- *Likenesses:* every fifth pair of Fig-QA ([files](https://huggingface.co/datasets/nightingal3/fig-qa)), 141
  beginnings. Only their number was looked at. There are one to three likenesses of people for each, too few to see what
  the topic adds. So L2 and L3 are asked once more of the 38 beginnings of the sixth round. That is a second reading for
  L2 and a third for L3. Of three of these beginnings (class, movie, room) the raters' marks were learned from.
- *Everything the sixth round had confirmed on* is measured once more and reported beside.
- *Three blind lists*, two raters each, two different language models. `strangers`: 25 objects no idea had been rated
  for, 22 of them out of the two parts of ATOMIC that the engine does not know. `judged`: the 20 objects of the
  published judge. `likes fresh`: 40 beginnings out of the unread fifth of Fig-QA. In all of them stand the first ideas
  of the thinker and those of the sixth round's engine, eight or for likenesses six each. Beside them stand, in
  `strangers`, four ideas of simulated people, four things of a fixed list and eight answers of people for the three
  objects that have any; in `judged`, twelve answers of people; in `likes fresh`, four ideas of simulated people, a
  thing somebody found so and one that somebody took for the opposite.

**What is measured otherwise than in the sixth round.**

- The crowd has 1,000 people for 300, against chance.
- U5, S3 and S4 rest on marks, and only six of the fresh cells have any. They are decided on these six and on the cells
  of the sixth round together. The latter are no fresh data. While repairing the engine I looked at them again and
  again, and by now U5 is +0.21 [0.13, 0.28] on what had been read in other languages. So the open part of U5 is the
  six. Their estimate alone must lie above 0, too, and its interval is reported with the chance that as many things
  picked at random among those people named are marked as high. Six objects are few: of the thinker's ideas for them
  some thirty will be among people's, so that neither would come out clearly more than about every second time even if
  the engine is as good there as elsewhere. S3 and S4 had not been measured on the old cells with the new engine.
- The intervals of O1 and O2 are over objects and the lists within them. The sixth round had drawn lists only, which
  makes an interval too narrow. Being inside is easier now, so this is added: where the interval over lists lies above 0
  in people, it has to in the crowd.
- L1 and L4 are asked of the unread beginnings. With one to three likenesses of people for each the first is the chance
  that somebody of the crowd says a person's own, against the root of the chance that two of the crowd agree.
- The judge of B2 is the published one. While the engine was being chosen I saw that by this judge the thinker's first
  eight ideas for these objects are more original than people's things (3.22 against 2.68 of 5). So the first half of B2
  is no open question, the second is.

| | pass | choosing part | expected, and how likely a pass is |
|---|---|---|---|
| U1 the crowd covers its own object's answers more than others' | interval above 0 | +0.121 [0.094, 0.151] | +0.14, 0.99 |
| U2 as a part of what half of the people cover, cells of 100 answers and more | 0.50 | 0.559 [0.456, 0.652]; read before, English 0.75, other languages 0.51 | 0.65, 0.90 |
| U3 crowd and popular list together more than the popular alone | above 0 | +0.087 [0.070, 0.102] | +0.09, 0.95 |
| U5 the thinker's ideas marked higher than any thing people named | above 0, on the six fresh cells the estimate | +0.399 [0.262, 0.490] | +0.21, on the six +0.2, 0.92 |
| S1 covered less without three of four ways to search | above 0 | 0.073 [0.049, 0.102] | 0.08, 0.98 |
| S2 fewer ideas that people had without the judge | above 0 | 0.049 [0.041, 0.058] | 0.05, 0.98 |
| S3 marked lower without the value | above 0 | 0.029 [0.014, 0.044] | 0.025, 0.93 |
| S4 marked lower without the switch | above 0 | 0.038 [0.015, 0.061] | 0.03, 0.93 |
| K1 `number`: ideas left; distance left; originality lost | 0.66 to 0.81; above 0.98; below 0.02 | 0.757; 0.994; 0.012 | the same, 0.95 |
| K2 `originality`: distance left; ideas left | interval below 1; 0.97 to 1.03 | 0.976 [0.971, 0.982]; 1.014 | the same, 0.95 |
| L1 the crowd more like people than each of four tables | four intervals above 0 | Fig-QA +0.07, +0.11, +0.10, +0.07 [0.04, 0.09] | the same with wider intervals, 0.95 |
| L2 and more than with another beginning's topic | above 0 | +0.102 [0.047, 0.166] | +0.05, 0.75 |
| L3 marks go with what the engine goes by | above 0 | +0.234 [0.103, 0.351] | +0.07 as before, 0.95 |
| L4 the thinker's likenesses are ones people had for this beginning rather than another | above 0 | Fig-QA +0.080 [0.053, 0.111] | +0.08, 0.97 |
| O1 rise of originality with every idea: the crowd inside people's interval, and above 0 where people are | as said | +0.006, people +0.008 [-0.001, 0.027] (all lists read before) | +0.006, 0.80 |
| O2 likeness of neighbouring ideas: the same | as said | +0.009, people +0.012 [-0.002, 0.024] (all lists read before) | +0.009, 0.88 |
| B1 blind: the thinker's uses work | 0.70 | 0.73 on the list the judge learned from | 0.79, 0.93 |
| B2 as original as people's answers by the published judge; and more that work and are more original than people's mean | both differences 0 or more | first half +0.54 of 5 | +0.7 spreads; +0.15; 0.96 |
| B3 blind: the thinker's likenesses make sense | 0.50 | 0.76 on the second list on the way | 0.74, 0.99 |
| B4 how sure the engine is, less the share found good, uses and likenesses | both within 0.10 | likenesses +0.01 | +0.02 and +0.03, 0.83 |

Taken together I expect 18 or 19 of the 20 to pass. That all twenty do has a chance of one in five. The weakest are L2,
whose effect is small in people, too, O1, B4 and O2.

What a miss would mean is as in the sixth round. New are: O1 and O2, that the course of its thinking is not people's
although it was built for that; B2, that its ideas are new at the price of working less often than people's.

Reported without a mark: U4, the crowd's list against the popular one, the engine of the sixth round by the same
yardsticks and in the same blind lists, single sets of answers, and what the raters say of the other sources.

**Measured, read once** (`runs/creative/fair_fresh.json`, `fair_marked.json`, `fair_again.json`, `rating_strangers.json`,
`rating_judged.json`, `rating_likes_fresh.json`). 16 of the 20 criteria are met and four are missed: U5, L1, L2 and O2. That is
no more than in the sixth round, and fewer than the 18 or 19 expected. Of the four sore points of the sixth round U2, B2 and B3
are met on answers nobody had read, U5 is missed again. Nothing was changed in the engine afterwards.

| | pass | measured | | as expected? | the sixth round's engine on the same |
|---|---|---|---|---|---|
| U1 | above 0 | +0.180 [0.148, 0.211] (14 of 14 objects above 0; 25.3% of the answers to its own object, 7.3% of those to others) | passes | better | +0.141 [0.104, 0.179] |
| U2 | 0.50 | 0.597 [0.518, 0.674] (14 cells of 13 objects; crowd 0.171, half of the people 0.287) | passes | a little less | 0.452 [0.358, 0.546] |
| U3 | above 0 | +0.134 [0.094, 0.174] (16.1% to 29.5%, 14 objects) | passes | better | +0.094 [0.059, 0.135] |
| U5 | above 0, on the six fresh cells the estimate | all marked cells +0.110 [0.030, 0.189] (394 ideas for 108 objects); the six alone -0.010 [-0.207, 0.112] (29 ideas for 5 objects, as high by chance in 52 of 100 draws) | **misses** | no, +0.2 was expected on the six | all +0.034 [-0.057, 0.121], the six -0.176 [-0.445, 0.048] |
| S1 | above 0 | 0.066 [0.055, 0.077]; fresh 0.147 [0.109, 0.188] | passes | yes | |
| S2 | above 0 | 0.035 [0.031, 0.039]; fresh 0.077 [0.057, 0.096] | passes | yes | |
| S3 | above 0 | 0.019 [0.014, 0.025] (132 objects, above 0 for 94); fresh 0.032 [0.014, 0.050] | passes | yes | |
| S4 | above 0 | 0.039 [0.018, 0.062] (132 objects, above 0 for 88); fresh 0.074 [0.027, 0.116] | passes | yes | |
| K1 | 0.66 to 0.81; above 0.98; below 0.02 | 0.753; 0.991; 0.019 | passes, the last barely | yes | |
| K2 | interval below 1; 0.97 to 1.03 | 0.975 [0.964, 0.985]; 1.010 | passes | yes | |
| L1 | four intervals above 0 | +0.05 [0.03, 0.07], +0.06 [0.03, 0.09], +0.07 [0.04, 0.10], and against what texts call so 0.003 [-0.034, 0.035] (crowd 0.080 [0.053, 0.113]; 141 beginnings) | **misses** | no, a pass was called 0.95 | +0.03, +0.04, +0.06, -0.01 [-0.05, 0.03] |
| L2 | above 0 | +0.014 [-0.012, 0.042] (38 beginnings, the second reading) | **misses** | it was the weakest | +0.032 [0.004, 0.072] |
| L3 | above 0 | +0.074 [0.013, 0.142] (1,024 answers, the third reading) | passes | yes | the same, the value of a likeness did not change |
| L4 | above 0 | +0.119 [0.069, 0.175] | passes | better | +0.053 [0.017, 0.095] |
| O1 | inside, above 0 where people are | +0.022, people +0.021 [0.009, 0.036]; over lists people [0.016, 0.026], crowd [0.021, 0.024] (9 objects, 729 lists) | passes | the rise is three times what was expected, in both | |
| O2 | the same | +0.013, people +0.040 [0.026, 0.053]; over lists people [0.031, 0.051], crowd [0.012, 0.015] (9 objects, 610 lists) | **misses** | no, people's was expected at +0.012 | |
| B1 | 0.70 | 0.743 [0.66, 0.82] (200 ideas for 25 objects) | passes | less, 0.79 was expected | 0.847 [0.79, 0.90] |
| B2 | 0 or more, twice | +0.86 [0.68, 1.05]; +0.14 [0.05, 0.23] (55% work and are more original than people's mean, of people's answers 41%) | passes | yes | +0.91; +0.22 [0.14, 0.29] |
| B3 | 0.50 | 0.746 [0.671, 0.810] (167 likenesses for 40 beginnings; things people found so 0.838, the opposite 0.163) | passes | yes | 0.644 [0.549, 0.733] |
| B4 | within 0.10, twice | uses -0.016 [-0.090, 0.065], likenesses -0.004 [-0.066, 0.068] | passes | yes | uses -0.141 |

What was confirmed on in the sixth round, once more and with nothing at stake: U1 +0.110 [0.098, 0.123], U2 0.538 [0.384,
0.731], U3 +0.048 [0.033, 0.063], U5 +0.119 [0.039, 0.200], L1 all four above 0 (crowd 0.450, the best table 0.253), L4
+0.181 [0.122, 0.244], O1 and O2 inside.

What the numbers do not say:

- **The thinker's uses work less often than those of the sixth round's engine**, by 0.110 [0.047, 0.178] in the list of 25 objects. Both
  raters say so. The reason was looked for afterwards in both lists of uses. The older engine said few things for many objects: 164
  different ones of 350, planter for 20 objects, paintbrush for 14, birdhouse for 14. What it said for four objects and more works in
  92 of 100 cases, what it said for one or two in 75 of 100. The engine now says 204 different ones, and those for one or two objects
  work in 75 of 100 cases, too. So ideas that belong to the object work as often as before, and what is lost is the general ones,
  which were made to count less. The rest are words that the larger table of texts brought and that no body can stand in for, or that
  are said in another sense: hotspot (0 of 4 work), springboard, filter, streamer, playlist.
- **U5 on the six fresh cells says little.** 29 ideas for five objects with the marks of one or two raters: the belt +0.39, the book -0.70,
  the can -0.03, the brick -0.04, the paperclip +0.10. It had been written before that neither outcome would be sure there. It is a miss all
  the same.
- **L1 was asked of too few beginnings, and the crowd is worse there.** On the 334 beginnings read before it had 0.143, on these 141 it has
  0.080, while the table of the texts stays at 0.08.
- **O2: people's neighbouring ideas are three times as alike as had been known.** In the ten lists read before it was 0.012, in the lists of
  these students 0.040. How strongly one idea pulls the next was fitted to lists of ten words that are meant to be as different as possible.
- The crowd's own list beats the popular one for the first time, by +0.092 [0.050, 0.134]. On the 127 objects read before it does not,
  -0.028 [-0.047, -0.008].
- The topic adds nothing to a likeness on Fig-QA, +0.001 [-0.006, 0.008].

## Eighth round: what was missed is repaired again, and asked of people nobody had read

Written before anything of the parts to confirm on was read, except where it says so.

**Why once more.** The seventh round met 16 of its 20 criteria and missed U5, L1, L2 and O2. That record stays as it is, and
nothing below turns one of its misses into a pass. This round looks for what was wrong in the engine, repairs it and asks
again. The yardsticks and the marks stay the same, but L1 has become harder: the engine reads one more table, and the crowd
has to beat that, too. This is the third try after a miss, and each is another chance to pass by luck. So all twenty are
asked, not only the four, and of people nobody had read.

**What was wrong**, found on the choosing part and on what the rounds before had read.

| | seventh round | what was wrong | what was done |
|---|---|---|---|
| U5 the thinker's ideas are marked higher than any thing people named | all marked cells +0.110 [0.030, 0.189], the six fresh ones -0.010 | It says the most original of all that it holds for good enough. That picks out what it is wrong about: in a blind list made on the way it had expected 77 of 100 ideas to work, and 66 did. And its judge was a sum, so what speaks for a thing spoke for it with every object | The judge learns which side of the object's meaning goes with which side of the thing's. It is taught by 3,826 blind marks for 193 objects (3,427 for 121 before), those of two such lists among them. An idea needs a chance of 0.75 to be said (0.65 before), and it is worth a little less the more easily any object does as it |
| L1 the crowd is more like people than each table | against what texts call so 0.003 [-0.034, 0.035] | All counts grew into strength alike, and the memory did not know what a topic is likened to | The same 1,024 files were read for what they liken 9,525 topics to, 353,819 pairs. What people liken anything to at all, a dog or a knife, was counted in 35,992 sentences from Reddit (SCOPE, Chakrabarty and others 2020). How much each count says was learned from what people had said to the beginnings read before |
| L2 and more than with another beginning's topic | +0.014 [-0.012, 0.042] | The topic had a say only at the end, where what is far from it is preferred | It is a second way to search: what it is likened to, and what is near it |
| O2 neighbouring ideas are as alike as people's | +0.013, people +0.040 [0.026, 0.053] | How strongly an idea pulls the next was fitted to lists of ten words that are meant to be as different as possible | Among uses the pull is 80, no longer 30. That was fitted to all lists of uses read so far, where people's own value lies between +0.010 and +0.040 from study to study |

**How much the thinker overrates its ideas.** Two lists of 360 lines each were made to learn from, thirty objects in each that no
idea had been rated for. In the first 0.665 [0.598, 0.733] of its ideas worked, and it had expected 0.773. After learning from these, and stricter,
it was 0.742 [0.685, 0.794] of 0.817 in the second. By now it has learned from both. What looks best out of hundreds looks
better than it is. When marks are drawn from the judge itself, and a judge is taught by those and picks, it overrates its
uses by 0.04, by 0.25 in odds. In the two lists it was 0.54 and 0.44 in odds. So of a use that it picked the engine now says
0.4 less in odds than its judge finds. For likenesses the same simulation gives 0.007, because they are picked by their
distance, and these are said as the judge finds them.

**Tried and left out.** For whether an idea works: less trust where little was learned (the spread of a Gaussian process); how
large things are (Scott and others 2019, 10.3758/s13428-018-1099-3); how original the idea is; the sum of both meanings beside
their product; fewer sides of meaning. For what an idea is worth: chance times originality. For likenesses: what is said of
similar qualities; quality and topic working together along both ways; a third way for set phrases; one direction of meaning
from a quality to its things; people's own likenesses as a second teacher of the judge; the topic as a sign of sense. A
smaller step in two strengths looked better in a simplified copy of the engine and was no better in the engine itself. The
likenesses of Fig-QA themselves as one more source brought nothing at any strength, and the popular things did harm when they
counted more than now, because the crowd then says them whatever the topic. No fixed list of shares, however mixed from the
tables, came as close to what people write as the process does.

On the choosing part, both engines by the same yardsticks:

| | the seventh round's engine | now |
|---|---|---|
| U1 | +0.121 [0.094, 0.151] | +0.127 [0.101, 0.156] |
| U2 | 0.559 [0.456, 0.652] | 0.584 [0.487, 0.669] |
| U3 | +0.087 [0.070, 0.102] | +0.094 [0.074, 0.111] |
| U5 | +0.399 [0.262, 0.490] | +0.321 [0.151, 0.491] |
| L1, how like people, 23 beginnings that many finished | 0.520 | 0.610 |
| L1, 490 sentences | 0.132 | 0.137 |
| L2 | +0.076 [0.009, 0.143] | +0.138 [0.065, 0.217] |
| L4, 23 beginnings | +0.159 [0.101, 0.218] | +0.118 [0.082, 0.156] |
| L4, 490 sentences | +0.085 [0.061, 0.110] | +0.089 [0.065, 0.116] |

The crowd's likenesses gained, those for beginnings that many finished by much and those for single sentences by little. Its
uses gained a little. The thinker gained nothing here, U5 and one half of L4 are even lower. What it gained shows in the blind lists,
and in what the sixth and the seventh round had read: U5 there is +0.33 for +0.29 in English and +0.21 for +0.21 in the other languages.

**Data to confirm on** (`bench/cr_unread.py`). 16,815 answers in English to twelve objects and 8,718 in Dutch to four, two of which are among the twelve; 13,938 of
them name a thing. 2,360 people's endings of ten sentences, 1,490 of which name a thing, and 134 more sentences. Only names, numbers and
counts were looked at before this was written.

- *Uses in English.* 109 people and a tire, a button, a key, a pencil and a shoe
  ([files](https://github.com/cssai-research/MuseScorer), Bangash and others 2025). 241 people and a brick, a bucket, a knife, a pencil and a sock
  ([files](https://github.com/rebeaty/simulacrea)). 279 people and a book, a fork and a tin can
  ([files](https://github.com/SilasKal/CreativityofLLMs)), by their names and objects the answers of Stevenson and others 2022.
- *Uses in Dutch*, put into English: a brick, a fork, a paperclip and a towel, 8,718 answers of three studies, each marked
  by two raters ([files](https://github.com/surabhisnath/Creative_Process)).
- *Likenesses.* 236 people finish ten sentences like "The strong wind is" (simulacrea). Speakers of Hindi, Indonesian, Javanese,
  Kannada, Sundanese, Swahili and Yoruba wrote sentences like "The house is as cold as a cave", which were put into English
  ([files](https://github.com/simran-khanuja/Multilingual-Fig-QA), Kabra and others 2023). 134 beginnings of these can be read.
- *The people are new, the objects and the ten sentences are not.* What others say of them had been read, and the engine was
  made while looking at such answers. How much the popular things count was even chosen by what others had said to these very
  ten sentences and to 48 more. No judge learned from marks for these fourteen objects or for the ten qualities. For
  about half of the Dutch answers somebody else had given the same one before.
- *Lists in the order they were written:* 5,451 for 13 objects. Of a belt, a stick, a can and two more Dutch studies the answers had
  been read, but not their order.
- *Two faults of the files.* In one Dutch file the dots of twenty numbers are lost, in another the answers were sorted apart from
  the numbers beside them. Both were found by comparing numbers, and the two raters' marks are now joined by the number
  of the answer. Where one number stands for several answers these get no mark: two numbers in the second of these files, three in
  that of the can.
- *Three blind lists*, two raters each, two different language models. `unrated`: 25 objects no idea had been rated for. `unread`: eight of the
  fourteen objects. `likes unread`: 40 beginnings of the sentences out of seven languages. In all of them stand the first ideas of
  the thinker and those of the seventh round's engine, eight or for likenesses six each, beside ideas of simulated people, things of a
  fixed list and what people said, as in the seventh round.

**What is measured otherwise than in the seventh round.**

- *L1* faces five tables for four. What texts liken the topic to is the new one. What people liken anything to at all is
  no table of its own there, because the engine uses it as a hint in both ways of searching, as it does how easily a word comes to mind. By
  itself it reaches 0.012 on the sentences of the choosing part, where the tables have 0.013 to 0.064, and 0.08 on the beginnings that many
  had finished, where they have 0.19 to 0.33.
- *L1 and L4* are asked of all 144 beginnings in one, the sentences and the ten that many finished, by the measure the seventh round had
  for single sentences: the chance that somebody of the crowd says what a person wrote, against the root of the chance that two
  of the crowd agree. The ten alone would be too few. In redraws of ten beginnings read before, all five tables lay below for sure in one
  case of two.
- *Sentences meant the other way round* count now. Who writes that a train is as slow as a rocket takes a rocket for something
  fast, and where the ending that follows says "it is fast", that is a likeness, too. On 208 such beginnings read before
  the crowd stands above every table (0.09 against 0.01 to 0.05), as it does with the others. On the choosing part both engines are
  measured with them.
- *L2* is asked of the ten, and each topic is held against all nine others, a ninth of the crowd for each. The seventh round took one
  other topic for each beginning.
- *L3* has no new marks. The value of a likeness is its distance from the topic, as in the sixth round, so on the same marks it
  can only come out as it did there. It is listed because the twenty are, and shows nothing new.
- *U5, S3 and S4* rest on marks and are decided on all marked cells, and U5 also by its estimate on the four Dutch cells nobody
  had read. That is the rule of the seventh round.
- *B4* goes by how sure the engine says it is. For uses that is less than its judge finds, as told above. This was changed with B4
  in sight, after two lists had shown that it expected too much.
- *The judge of sense* had seen marks for some of the qualities in the 134 sentences, though for none of the ten. That does not
  decide L1: with a judge that never saw a mark for the quality the crowd reaches 0.136 for 0.137 on the sentences of the choosing part.
- *How hard the marks are for people* was tried on the lists read before. When half of the people take the place of the
  crowd, they pass O1 in 99 and O2 in 97 of 100 ways to halve. So a miss there is no fault of the yardstick.

| | pass | choosing part | expected, and how likely a pass is |
|---|---|---|---|
| U1 the crowd covers its own object's answers more than others' | interval above 0 | +0.127 [0.101, 0.156] | +0.17, 0.99 |
| U2 as a part of what half of the people cover, cells of 100 answers and more | 0.50 | 0.584 [0.487, 0.669]; read before, English 0.78, other languages 0.52 | 0.70, 0.97 |
| U3 crowd and popular list together more than the popular alone | above 0 | +0.094 [0.074, 0.111] | +0.10, 0.98 |
| U5 the thinker's ideas marked higher than any thing people named | above 0, on the four unread cells the estimate | +0.321 [0.151, 0.491] | +0.22, on the four +0.3, 0.93 |
| S1 covered less without three of four ways to search | above 0 | 0.078 [0.053, 0.106] | 0.12, 0.99 |
| S2 fewer ideas that people had without the judge | above 0 | 0.046 [0.036, 0.056] | 0.06, 0.98 |
| S3 marked lower without the value | above 0 | 0.028 [0.018, 0.040] | 0.02, 0.97 |
| S4 marked lower without the switch | above 0 | 0.049 [0.024, 0.072] | 0.04, 0.97 |
| K1 `number`: ideas left; distance left; originality lost | 0.66 to 0.81; above 0.98; below 0.02 | 0.757; 0.993; 0.013 | the same, 0.96 |
| K2 `originality`: distance left; ideas left | interval below 1; 0.97 to 1.03 | 0.982 [0.977, 0.988]; 1.024 (on the nine objects that are among the fourteen, too, 1.016) | the same, 0.95 |
| L1 the crowd more like people than each of five tables | five intervals above 0 | sentences +0.07 [0.05, 0.09], +0.10, +0.10, +0.07 [0.05, 0.10], +0.12 | the smallest lead +0.06, 0.70 |
| L2 and more than with another beginning's topic | above 0 | +0.138 [0.065, 0.217]; the ten, by what others had said of them, +0.105 [0.025, 0.207] | +0.10, 0.93 |
| L3 marks go with what the engine goes by | above 0 | +0.234 [0.103, 0.351] | +0.074 as before, certain |
| L4 the thinker's likenesses are ones people had for this beginning rather than another | above 0 | sentences +0.089 [0.065, 0.116] | +0.09, 0.98 |
| O1 rise of originality with every idea: the crowd inside people's interval, and above 0 where people are | as said | -0.001, people -0.001 [-0.014, 0.011] | +0.015, 0.90 |
| O2 likeness of neighbouring ideas: the same | as said | +0.023, people +0.001 [-0.021, 0.033]; in all lists read before people +0.026 | +0.02, 0.80 |
| B1 blind: the thinker's uses work | 0.70 | 0.742 in the second list on the way | 0.78, 0.93 |
| B2 as original as people's answers by the published judge; and more that work and are more original than people's mean | both differences 0 or more | seventh round +0.86; +0.14 | the same, 0.95 |
| B3 blind: the thinker's likenesses make sense | 0.50 | 0.746 in the seventh round | 0.75, 0.99 |
| B4 how sure the engine is, less the share found good, uses and likenesses | both within 0.10 | second lists on the way, +0.075 before the change and +0.011 | +0.02 and +0.01, 0.96 |

Taken together I expect 19 of the 20 to pass. That all twenty do has a chance of a little more than one in four. The weakest are L1 and
O2. L1 would pass in 94 of 100 redraws if the new sentences are like all those read before, and in half of them if they are like
those the seventh round had read.

The whole reading was run once on scrambled answers, dealt out anew over the objects and the beginnings, to see that the code gets
through. It did not: the measure of the order broke where only some answers to an object are marked. That is repaired, and nothing
in the engine was changed since the choosing part was measured.

What a miss would mean is as in the rounds before. For the four that had been missed: U5, that its sense of what is original does not
carry over to people it has not heard; L1, that the process adds nothing to the best of the lists it reads; L2, that it does not listen
to the topic; O2, that its thoughts do not follow each other as people's do.

Reported without a mark: U4, the crowd's list against the popular one, the seventh round's engine by the same yardsticks and in the
same blind lists, what the sixth and the seventh round had confirmed on once more, single sets of answers, and what the raters
say of the other sources.

**Measured, read once** (`runs/creative/fair_unread.json`, `fair_marks.json`, `rating_unrated.json`, `rating_unread.json`,
`rating_likes_unread.json`). 17 of the 20 criteria are met and three are missed: U5, L2 and O1. That is one more than in the sixth
and the seventh round and two fewer than the 19 expected. L1 and O2, missed in the seventh round, are met by people nobody had read. U5 is
missed for the third time and L2 for the second. O1 had been met twice and is missed by 0.0002. Nothing was changed in the engine afterwards.

| | pass | measured | | as expected? | the seventh round's engine on the same |
|---|---|---|---|---|---|
| U1 | above 0 | +0.190 [0.149, 0.236] (14 of 14 objects above 0; 27.1% of the answers to its own object, 8.1% of those to others) | passes | yes | +0.180 [0.141, 0.223] |
| U2 | 0.50 | 0.593 [0.491, 0.707] (16 cells of 14 objects; crowd 0.191, half of the people 0.323) | passes | less, 0.70 was expected | 0.565 [0.468, 0.669] |
| U3 | above 0 | +0.124 [0.081, 0.169] (19.4% to 31.8%, 14 objects) | passes | better | +0.129 [0.091, 0.169] |
| U5 | above 0, on the four unread cells the estimate | all marked cells +0.137 [0.043, 0.224] (459 ideas for 123 objects); the four alone -0.006 [-0.240, 0.134] (29 ideas, as high by chance in 51 of 100 draws) | **misses** | no, +0.3 was expected on the four | all +0.115 [0.039, 0.190], the four +0.196 [0.073, 0.313] |
| S1 | above 0 | 0.190 [0.156, 0.233] | passes | better | |
| S2 | above 0 | 0.073 [0.054, 0.090] | passes | yes | |
| S3 | above 0 | 0.015 [0.008, 0.022] (133 objects, above 0 for 86); the four alone 0.042 | passes | yes | |
| S4 | above 0 | 0.054 [0.032, 0.078] (133 objects, above 0 for 92); the four alone 0.074 | passes | yes | |
| K1 | 0.66 to 0.81; above 0.98; below 0.02 | 0.760; 0.993; 0.011 | passes | yes | |
| K2 | interval below 1; 0.97 to 1.03 | 0.984 [0.976, 0.991]; 1.020 | passes | yes | |
| L1 | five intervals above 0 | +0.09 [0.05, 0.12], +0.12 [0.08, 0.16], +0.12 [0.08, 0.16], +0.08 [0.04, 0.12], +0.12 [0.07, 0.17] (crowd 0.151; 144 beginnings) | passes | better, +0.06 was expected for the smallest | +0.08, +0.11, +0.11, +0.07 [0.03, 0.11], +0.11 |
| L2 | above 0 | +0.056 [-0.010, 0.116] (the ten; its own topic above the others in 10 of 10) | **misses** | half of the +0.10 expected | +0.050 [-0.036, 0.137] |
| L3 | above 0 | +0.074 [0.013, 0.142] (1,024 answers, the fourth reading) | passes, shows nothing new | yes | the same |
| L4 | above 0 | +0.034 [0.007, 0.066] | passes | a third of the +0.09 expected | +0.114 [0.067, 0.167] |
| O1 | inside, above 0 where people are | +0.0259, people +0.0167 [0.0034, 0.0257]; over lists people [0.015, 0.019], crowd [0.025, 0.027] (13 objects, 3,371 lists) | **misses** | no, +0.015 was expected | |
| O2 | the same | +0.021, people +0.023 [0.015, 0.031]; over lists people [0.019, 0.026], crowd [0.021, 0.022] (13 objects, 2,885 lists) | passes | yes | |
| B1 | 0.70 | 0.765 [0.713, 0.815] (200 ideas for 25 objects) | passes | yes | 0.765 [0.688, 0.834] |
| B2 | 0 or more, twice | +0.48 [0.29, 0.64]; +0.18 [0.02, 0.32] (66% work and are more original than people's mean, of people's answers 48%) | passes | yes | +0.38; +0.13 |
| B3 | 0.50 | 0.820 [0.752, 0.874] (217 likenesses for 40 beginnings; things people found so 0.738, the opposite 0.238) | passes | better | 0.812 |
| B4 | within 0.10, twice | uses -0.005 [-0.054, 0.046], likenesses -0.050 [-0.104, 0.017] | passes | yes | uses -0.058 |

What was confirmed on before, once more and with nothing at stake. On the sixth round's part: U1 +0.114 [0.101, 0.128], U2 0.557 [0.407,
0.745], U3 +0.051 [0.036, 0.067], U5 +0.164 [0.066, 0.246], L1 all five above 0 (crowd 0.504, the best table 0.253), L2 +0.072
[0.022, 0.129], L4 +0.143 [0.091, 0.202], O1 and O2 inside. On the seventh round's: U1 +0.174 [0.142, 0.208], U2 0.573 [0.485, 0.656], U3
+0.124 [0.086, 0.165], O1 and O2 inside, but U5 on its five cells -0.048 [-0.499, 0.532], L1 above four tables and level with that of the
texts (+0.03 [0.00, 0.05]), and K1 at 0.752; 0.989; 0.020, where below 0.02 is asked.

What the numbers do not say:

- **The sense of what is original carries over in part.** Thing by thing within an object the engine's estimate goes with people's marks
  by 0.49 on the four unread cells and by 0.27 on all 199 read ones. Of the spread of the marks 0.60 to 0.81 belongs to the
  thing, by answers of one group that name the same one. What the thinker says comes from the top of a long list, though, and there two things pull the other
  way: ideas that surely work are the less original ones, and what an idea is worth goes down the more easily anything does as it. So on
  the ideas that people had, too, it gained little.
- **The topic tells, but little.** Over the 144 single sentences the crowd is nearer to people with its own topic than with another by +0.014
  [0.001, 0.027], over the ten by +0.056. Two people who are given the same quality and different topics name the same thing in 4.4 of 100 pairs, so
  people themselves say much whatever the topic. Ten beginnings were too few to show such a difference.
- **Search widens too fast for uses.** The crowd's originality rises half again as fast as people's. How fast it widens was fitted to lists of
  ten words and never to uses.
- **The thinker's likenesses are said by people less often than those of the seventh round's engine**, 4.0 of 100 for 11.8 on the 144
  beginnings. More of them make sense by the raters' marks, 82 for 81 of 100, so they are not worse as likenesses. They are farther
  from what people write.
- **K1 is met by a margin that is not wide.** Fewer ideas in the same time also means that search has widened less, and so the ideas are a
  little less original. The faster it widens the more.


## Ninth round: a memory of one's own, and a judge that has heard more

Written before anything of the parts to confirm on was read, except where it says so.

**Why once more.** The eighth round met 17 of its 20 criteria and missed U5, L2 and O1. That record stays as it is, and nothing
below turns one of its misses into a pass. This round looks for what was wrong in the engine, repairs it and asks again. The
yardsticks and the marks stay the same. This is the fourth try after a miss, and each is another chance to pass by luck. So all
twenty are asked, not only the three, and of answers nobody had read.

**What was wrong**, found on the choosing part and on what the rounds before had read.

| | eighth round | what was wrong | what was done |
|---|---|---|---|
| U5 the thinker's ideas are marked higher than any thing people named | all marked cells +0.137 [0.043, 0.224], the four unread ones -0.006 | Its judge of originality had learned from people's marks for nine objects. What the raters of the blind lists found original was not used, because their marks agree with people's by 0.45 only | Now it learns from both, 3,781 marks of raters for 215 objects among them, each weighed by how many raters gave it. The more often people had marked a thing the more it counts |
| L2 the crowd is more like people with the beginning's own topic than with another | +0.056 [-0.010, 0.116] | Along the way that starts at the quality nothing was heard of the topic. With another topic in its place the crowd's likenesses stayed 0.83 alike, people's 0.61 | What the topic is likened to, by itself and by the hundred topics most like it, and what goes with both weighs along both ways. How much each count says was learned once more |
| O1 the rise of originality with every idea | crowd +0.0259, people +0.0167 [0.0034, 0.0257] | Many people have the same first idea and few the same second one. Two people say the same thing at the first place in 4.8 of 100 pairs, at the second in 2.0, at the third in 1.5, two of the crowd in 8.9, 4.8 and 2.3. All simulated people shared one memory, so they said the commonest things for longer and got to the rarer ones all at once | Everybody has a memory of their own: how easily each thing comes to mind is drawn once for every person, one spread is a factor of e. How long they stay with a thought and how far they reach was fitted again to the lists of ten words, which come out as before (off by 2.25 for 2.2) |

That everybody has a memory of their own was found in the lists. Afterwards I looked whether others had seen it. Morais and others
2013 (10.1111/cogs.12013, abstract only) mapped the associations of single people over six weeks and found properties in them that
the sum over many does not show.

**Tried and left out.** For the rise of originality: other ways for the search to widen, a stronger pull from one use to the next
(110 for 100), personal memories that differ less or more (a spread of 0.7 or of 1.2). For the judge of originality: what people
and texts name for the object as further signs; the raters' marks at half and at twice their weight; only the marks of ideas that
work. For likenesses: other mixtures of the strengths. For what an idea is worth: how much less it is for being something that any
object does as. With 0.1 for 0.15 there the thinker's ideas would be marked a little higher (+0.17 for +0.16 on all cells with
marks read so far). But it comes to say the same few things of nearly every object, a wreath for nine of 21 and a chandelier for
eight. Of its first eight ideas for each of these objects 0.57 are different ones there and 0.64 now. Of the eight ideas that
people were marked highest for 0.86 are, of the eight that most people have 0.61.

**A trial of likenesses out of books.** Two raters marked 376 lines for forty beginnings of the half of the books that may be
read. Of the thinker's likenesses 0.744 [0.673, 0.810] make sense, and it had expected 0.764. Of what the books themselves said
0.49 makes sense outside its sentence, of what they said of something else 0.18. The judge of sense has learned from these marks
since, 3,058 for 292 questions now.

On the choosing part, both engines by the same yardsticks:

| | eighth engine | ninth engine |
|---|---|---|
| U1 the crowd covers its own object's answers more | +0.127 [0.101, 0.156] | +0.128 [0.100, 0.159] |
| U2 as a part of what half of the people cover | 0.584 [0.487, 0.669] | 0.585 [0.483, 0.678] |
| U3 crowd and popular list more than the list alone | +0.094 [0.074, 0.111] | +0.088 [0.067, 0.106] |
| U5 marked higher than any thing people named | +0.321 [0.151, 0.491] | +0.261 [0.128, 0.385] |
| L1 likeness to people, 23 beginnings that many finished | 0.610 | 0.651 |
| L1 the same, 490 sentences one by one | 0.137 | 0.120 |
| L2 more than with another topic, the 23 | +0.138 [0.065, 0.217] | +0.195 [0.094, 0.322] |
| the same for the 490 | +0.0034 [-0.0019, 0.0086] | +0.0008 [-0.0075, 0.0094] |
| L4 the thinker's likenesses, the 23 | +0.118 [0.082, 0.156] | +0.109 [0.070, 0.150] |
| L4 the same, the 490 | +0.089 [0.065, 0.116] | +0.085 [0.062, 0.110] |
| O1 rise of originality | -0.0005, people -0.0007 [-0.0136, 0.0112] | +0.0102, people +0.0007 [-0.0205, 0.0185] |
| O2 likeness of neighbours | +0.0229, people +0.0012 [-0.0208, 0.0333] | +0.0252, people +0.0012 [-0.0208, 0.0333] |

**Data to confirm on** (`bench/cr_left.py`, `bench/cr_books.py`). Only names, numbers and counts were looked at before this was
written.

- *Uses.* 3,660 answers to a box and a rope out of MuCE
  ([files](https://huggingface.co/datasets/CNCL-Penn-State/MuCE-ORACL-Gemma-Full)), whose words stand in no collection read
  before, and the lists of 42 of the 114 people of Hass 2017 for a bottle and a brick, 354 answers that share less than half
  with any list read before. All of them are marked, and 1,612 name a thing.
- *They are the rarer uses.* MuCE holds every text once, and the commonest had been read elsewhere. When the same was done to
  answers that had been read, U2 went from 0.67 to 0.44, from 0.76 to 0.49 and from 0.82 to 0.72 for three sets of bricks, from
  0.58 to 0.51 for a box, from 0.62 to 0.57 and from 0.61 to 0.79 for two of knives and from 1.09 to 1.12 for a rope. U1 stayed
  above 0 everywhere. By the published judge the rarer answers are as original as all different ones (0.00 spreads apart for 21
  objects).
- *The people are new, the four objects are not.* The engine was made while looking at what others say of them. No judge learned
  from marks for them.
- *Lists in the order they were written:* 3,420 for ten objects, five studies that somebody put into one file
  ([file](https://github.com/jordanleewei/open-aut-data-analysis-jl)) and four Polish ones of a brick, a can and a rope
  ([files](https://zenodo.org/records/12574141), Zielińska and others 2023). The answers of most of them had been read, in what
  order they came had not. In the first round it was asked of many of these lists whether marks rise with the place. That the
  engine's own estimate rises, or that neighbours are alike, was not.
- *Likenesses out of books and exams.* Every "is as so as" in the 28,752 books of PG-19
  ([files](https://huggingface.co/datasets/emozilla/pg19)), all printed before 1919, half of the books to choose on and half to
  confirm. And two tables of similes, one out of questions people had made for exercises and one out of newer texts
  ([files](https://github.com/Abbey4799/PLMs-Interpret-Simile), He and others 2022). Beginnings that anybody had read are left
  out. 2,449 are left, with 694 qualities and 1,284 topics, for which people wrote 2,613 likenesses.
- *Three blind lists*, two raters each, two different language models. `unasked`: 25 objects no idea had been rated for. `left`:
  the four objects. `likes books`: 40 beginnings of the books and exams. In all of them stand the first ideas of the thinker and
  those of the eighth round's engine beside ideas of simulated people, things of a fixed list and what people said.

**What is measured otherwise than in the eighth round.**

- *L1, L2 and L4* are asked of 2,449 sentences, by the measure for single sentences. No beginning that many people had finished
  was left that nobody had read. In the eighth round L1 and L4 were asked of 144 beginnings, L2 of ten that many had finished.
  For so many beginnings 300 simulated people have to do, not 1,000.
- *For L2 this is another question.* Ten beginnings with many endings show how much the topic counts, thousands of sentences by
  one writer each show whether it counts at all. On the choosing half of the books the crowd is as like people as 0.149 with the
  beginning's own topic and as 0.129 with others'. People's own choice hangs on it by far more: two books that say how cold one
  and the same thing is liken it to the same in 23 of 100 pairs, two that speak of two things in 9. On the beginnings that many
  had finished the own topic adds +0.195 [0.094, 0.322] (choosing), +0.070 [-0.003, 0.157] (sixth round's) and +0.269 [0.055,
  0.504] (eighth round's), on the sentences of Fig-QA nothing (+0.001 and +0.009). The numbers of the earlier rounds' parts are
  from before the last marks were learned. If L2 is met, the crowd listens to the topic in sentences like these. It does not
  follow that it does so as much as people, or everywhere.
- *K1 and K2* need no answers of people. They are asked of 29 objects, the four and the 25 of the list `unasked`, which was made
  for that before this was pushed. Nobody had marked it. With the four alone chance would decide K1: of 3,000 draws of four
  objects read before 8 in 100 would miss it, of 25 none.
- *U1, U3, S1 and S2* rest on four objects, *U2* on two, because fewer than 100 answers to the bottle and to the brick name a
  thing. Of 1,000 draws of four English objects read before all would pass U1 and S1, 948 U3 and 961 S2. Two would pass U2 in 83
  of 100 draws.
- *U5, S3 and S4* rest on marks and are decided on all marked cells, U5 also by its estimate on the four cells nobody had read,
  as in the eighth round.
- *L3* has no new marks and shows nothing new. It is listed because the twenty are.
- *O1 and O2* are asked of 3,420 lists for ten objects.
- *B2* has four objects for eight, and 24 ideas and 48 answers for each, not 8 and 16.
- *B3*: what books say of something else takes the place of what somebody took for the opposite. It shows whether a rater can
  tell sense from nonsense.
- *How hard O1 and O2 are for people.* The lists read so far fall into four parts, by other people about other objects. Were the
  people of one part put in the crowd's place against those of another, they would pass O1 in 7 of 12 cases and O2 in 4. The
  crowd, asked about each part's own objects, passes both in all four.
- *A slip in the tables above.* Beside S3 and S4 the seventh and the eighth round's tables named 94, 88, 86 and 92 objects.
  Those are the ones where something was lost. Measured were 132 and 133. The tables say both now, and the values stay as they
  were.

| | pass | choosing part | expected, and how likely a pass is |
|---|---|---|---|
| U1 the crowd covers its own object's answers more than others' | interval above 0 | +0.128 [0.100, 0.159] | +0.15, 0.99 |
| U2 as a part of what half of the people cover, cells of 100 answers and more | 0.50 | 0.585 [0.483, 0.678]; objects like the two, thinned out as they are, 0.5 to 1.1 | 0.75, 0.90 |
| U3 crowd and popular list together more than the popular alone | above 0 | +0.088 [0.067, 0.106] | +0.12, 0.93 |
| U5 the thinker's ideas marked higher than any thing people named | above 0, on the four unread cells the estimate | +0.261 [0.128, 0.385]; all cells read so far +0.161 [0.073, 0.234] | +0.16, on the four +0.2, 0.90 |
| S1 covered less without three of four ways to search | above 0 | 0.076 [0.051, 0.105] | 0.13, 0.99 |
| S2 fewer ideas that people had without the judge | above 0 | 0.049 [0.039, 0.060] | 0.06, 0.96 |
| S3 marked lower without the value | above 0 | 0.035 [0.022, 0.048]; all cells read so far 0.014 [0.008, 0.021] | 0.015, 0.98 |
| S4 marked lower without the switch | above 0 | 0.041 [0.017, 0.065]; all cells read so far 0.043 [0.020, 0.068] | 0.045, 0.98 |
| K1 `number`: ideas left; distance left; originality lost | 0.66 to 0.81; above 0.98; below 0.02 | 0.757; 0.993; 0.012 | 0.755; 0.992; 0.014, 0.98 |
| K2 `originality`: distance left; ideas left | interval below 1; 0.97 to 1.03 | 0.984 [0.979, 0.988]; 1.018 | 0.983; 1.015, 0.98 |
| L1 the crowd more like people than each of five tables | five intervals above 0 | books +0.10 [0.09, 0.10], +0.12 [0.11, 0.13], +0.13 [0.12, 0.14], +0.04 [0.03, 0.05], +0.12 [0.11, 0.13] | the smallest lead +0.04, 0.99 |
| L2 and more than with another beginning's topic | above 0 | books +0.0195 [0.0137, 0.0254]; the 23 that many finished +0.195 [0.094, 0.322] | +0.02, 0.98 |
| L3 marks go with what the engine goes by | above 0 | +0.234 [0.103, 0.351] | +0.074 as before, certain |
| L4 the thinker's likenesses are ones people had for this beginning rather than another | above 0 | books +0.094 [0.084, 0.105] | +0.09, 0.99 |
| O1 rise of originality with every idea: the crowd inside people's interval, and above 0 where people are | as said | +0.0102, people +0.0007 [-0.0205, 0.0185]; what the eighth round read +0.022, people +0.018 | +0.02, 0.93 |
| O2 likeness of neighbouring ideas: the same | as said | +0.0252, people +0.0012 [-0.0208, 0.0333]; what the eighth round read +0.024, people +0.023 | +0.025, 0.90 |
| B1 blind: the thinker's uses work | 0.70 | 0.765 for the 25 objects of the eighth round, by the engine before | 0.75, 0.97 |
| B2 as original as people's answers by the published judge; and more that work and are more original than people's mean | both differences 0 or more | against answers read before +0.55; with how sure the engine is in place of the raters, +0.10 | the same, 0.92 |
| B3 blind: the thinker's likenesses make sense | 0.50 | 0.744 in the trial on books | 0.74, 0.99 |
| B4 how sure the engine is, less the share found good, uses and likenesses | both within 0.10 | eighth round, uses -0.005; trial on books, likenesses +0.020 | +0.01 and +0.02, 0.96 |

Taken together I expect 19 of the 20 to pass. That all twenty do has a chance of 0.45 if they hang together no more than by
accident. The weakest are U2, U5, O2 and B2.

The whole reading was run on scrambled answers first, dealt out anew over the objects and the beginnings, to see that the code
gets through. It did. Nothing in the engine was changed since the choosing part was measured.

What a miss would mean is as in the rounds before. For the three that had been missed: U5, that its sense of what is original does
not carry over to people it has not heard; L2, that it does not listen to the topic; O1, that its search does not get to the
original as people's does. A fourth miss of U5 or a third of L2 would say that the way this engine does it does not work.

Reported without a mark: U4; the crowd's list against the popular one; how different the thinker's ideas are from object to
object, beside people's; the engine of the eighth round by the same yardsticks and in the same blind lists; everything the sixth,
the seventh and the eighth round had confirmed on, once more; books and exams each by themselves; and what the raters say of the
other sources.

**Measured, read once** (`runs/creative/fair_left.json`, `fair_ninth_marked.json`, `rating_unasked.json`, `rating_left.json`,
`rating_likes_books.json`). 19 of the 20 criteria are met and one is missed: O1. That is what was expected in number, and it is
the most of any round, but O1 is not one of the four that were thought the weakest. U5 is met for the first time after three
misses, L2 for the first time after two. O1 is missed for the second time. Nothing was changed in the engine afterwards.

| | pass | measured | | as expected? |
|---|---|---|---|---|
| U1 | above 0 | +0.194 [0.123, 0.269] (4 of 4 objects above 0; 28.5% of the answers to its own object, 9.1% of those to others) | passes | better |
| U2 | 0.50 | 0.802 [0.801, 0.803] (2 cells of 2 objects; crowd 0.143, half of the people 0.179) | passes | yes |
| U3 | above 0 | +0.113 [0.105, 0.122] (21.3% to 32.7%, 4 objects) | passes | yes |
| U5 | above 0, on the four unread cells the estimate | all marked cells +0.166 [0.079, 0.242] (526 ideas for 125 objects, as high by chance in none of 10,000 draws); the four alone +0.345 [0.106, 1.299] (15 ideas for 3 objects) | passes | yes |
| S1 | above 0 | 0.153 [0.066, 0.248] | passes | yes |
| S2 | above 0 | 0.038 [0.014, 0.069] | passes | less, 0.06 was expected |
| S3 | above 0 | 0.015 [0.008, 0.021] (136 objects, above 0 for 91); the four alone 0.030 | passes | yes |
| S4 | above 0 | 0.041 [0.020, 0.065] (136 objects, above 0 for 88); the four alone 0.021 [-0.062, 0.104] | passes | yes |
| K1 | 0.66 to 0.81; above 0.98; below 0.02 | 0.752; 0.992; 0.013 (29 objects) | passes | yes |
| K2 | interval below 1; 0.97 to 1.03 | 0.987 [0.983, 0.990]; 1.001 | passes | yes |
| L1 | five intervals above 0 | +0.10 [0.09, 0.11], +0.14 [0.13, 0.15], +0.14 [0.13, 0.15], +0.04 [0.03, 0.05], +0.14 [0.13, 0.15] (crowd 0.168; 2,449 beginnings) | passes | yes |
| L2 | above 0 | +0.0181 [0.0120, 0.0251] (the same beginnings) | passes | yes |
| L3 | above 0 | +0.074 [0.013, 0.142] (1,024 answers, the marks of the sixth round) | passes, shows nothing new | yes |
| L4 | above 0 | +0.128 [0.115, 0.141] | passes | better |
| O1 | inside, above 0 where people are | +0.0327, people +0.0152 [-0.0040, 0.0284]; over lists people [0.011, 0.020], crowd [0.032, 0.034] (10 objects, 1,751 lists) | **misses** | no, +0.02 was expected |
| O2 | the same | +0.0232, people +0.0277 [0.0204, 0.0372]; over lists people [0.022, 0.034], crowd [0.022, 0.024] (10 objects, 1,426 lists) | passes | yes |
| B1 | 0.70 | 0.808 [0.760, 0.853] (200 ideas for 25 objects) | passes | better |
| B2 | 0 or more, twice | +0.93 [0.63, 1.35]; +0.24 [0.14, 0.31] (68% work and are more original than people's mean, of people's answers 44%) | passes | better |
| B3 | 0.50 | 0.769 [0.700, 0.839] (182 likenesses for 40 beginnings; what the books said themselves 0.575, what they said of something else 0.213) | passes | yes |
| B4 | within 0.10, twice | uses -0.056 [-0.106, -0.005], likenesses -0.004 [-0.073, 0.064] | passes | yes |

The eighth round's engine stood in the same blind lists. 0.755 [0.690, 0.815] of its uses work, 0.747 of its likenesses make
sense, and by the published judge its uses are above people's answers by +1.02, with +0.23 more that work and are more original
than people's mean. By the yardsticks against people, on the same answers (`fair_before.json`, added later the same day):

| | the engine of the eighth round | the engine of this round |
|---|---|---|
| U1 | +0.222 [0.123, 0.345] | +0.194 [0.123, 0.269] |
| U2 | 0.814 [0.780, 0.833] | 0.802 [0.801, 0.803] |
| U3 | +0.134 [0.092, 0.198] | +0.113 [0.105, 0.122] |
| U5, all marked cells; the four unread ones alone | +0.151 [0.053, 0.244]; +0.740 [0.424, 0.995] | +0.166 [0.079, 0.242]; +0.345 [0.106, 1.299] |
| L1, the smallest of the five leads | +0.033 [0.018, 0.046] | +0.039 [0.026, 0.052] |
| L2 | +0.007 [0.002, 0.012] | +0.018 [0.012, 0.025] |
| L4 | +0.123 [0.111, 0.136] | +0.128 [0.115, 0.141] |

**On these answers the engine before would have met U5 and L2, too.** That they are met now is owed to other and more answers at
least as much as to the repairs. L2 had been asked of 144 beginnings in the eighth round and is asked of 2,449 here. The topic does
count for more than before, 0.018 for 0.007. By U5 the two engines cannot be told apart. The crowd's uses cover a little less of
people's answers than those of the engine before.

What was confirmed on before, once more and with nothing at stake (`fair_ninth_unread.json`, `fair_ninth_fresh.json`,
`fair_ninth_confirming.json`). On the parts that the eighth, the seventh and the sixth round had read all criteria are met but for
four cases where few answers speak: U5 on the four marked objects of the eighth round's part, +0.166 [-0.011, 0.448], and on the
six of the seventh's, +0.211 [-0.136, 0.501], and L2 on the 38 beginnings of the sixth's, +0.077 [-0.001, 0.174], and on the 193
sentences of the seventh's, +0.010 [-0.008, 0.032]. O1 is met on all three (crowd +0.022, +0.024 and +0.007, people +0.018, +0.021
and +0.001) and so is O2. For the 127 objects of the sixth round the crowd's list is still no better than the popular one, -0.018
[-0.038, 0.001].

What the numbers do not say:

- **Why O1 is missed.** The crowd's originality rises twice as fast with the place as people's. The reason was looked for
  afterwards, on the lists of all five parts. Every simulated person takes the four ways to search in one and the same order and
  begins with what the object serves as in texts. People do not. By an estimate from how likely each way brings each thing their
  first ideas come by that way in 32 of 100 cases, by what people have turned such things into in 23, by things of the same make
  in 6 and by what people turn anything into in 30, and over whole lists it is much the same. That everybody begins with uses
  known before goes back to Gilhooly and others 2007 (10.1111/j.2044-8295.2007.tb00467.x, abstract only), who listened to 40
  people thinking aloud. Lists of thousands do not bear it out for these four ways.
- **The yardstick of O1 is not even.** Many of people's answers name no thing ("hit somebody with it"), and they leave gaps in
  the numbers of a list. The lists of the crowd have none. So the same rise counts as a smaller one per place with people. Put
  at the places where people named a thing the crowd's would be +0.023 here, inside people's interval. That was found after the
  miss, by 400 simulated people for each object, and does not turn it into a pass. The next round has to ask both.
- **By object the crowd does not follow people.** Of ten objects people's ideas get more original with a bottle (+0.067) and the
  crowd's do not (-0.030). With a book it is the other way round (-0.007 and +0.023). Over half of the lists are about a brick.
- **What the crowd says of a book and a knife is odd.** Among the first three things for a book 18 of 100 of the crowd have a
  guide, 16 a journal, 14 paper and 12 a gift. People have a paperweight (16), a doorstop (16), a weight (9) and a weapon (8).
  For a knife 55 of 100 of the crowd have a weapon there, and of people 6. People's commonest is a mirror (13).
- **L2 is met by little.** The crowd is nearer to what people wrote with the beginning's own topic than with others', by 0.018
  of a likeness of 0.168. For the writers of books the topic counts for far more. Two who say how something is of one and the
  same topic liken it to the same thing in 36 of 100 pairs, of two topics in 6.
- **The four objects lend U2 little weight.** It rests on a box and a rope, and the commonest of their uses are missing from the
  answers, as was said above.
- **The thinker is now less sure than it might be of its uses**, by 0.056. The correction for looking best out of hundreds had
  been taken from two trials of the engine before.
- **The thinker repeats itself.** Of its first eight ideas for each of the 25 objects 0.64 are different ones, of the engine's
  before 0.65. A musical instrument comes for eight of the objects, a chime for seven, a flowerpot for six. Of the eight ideas
  that people were marked highest for 0.86 are different ones, for 21 objects.

## Tenth round: simulated people go the ways that people go

Written before anything of the parts to confirm on was read, except where it says so. The engine is that of commit f9bb02c.

**Why once more.** The ninth round met 19 of its 20 criteria and missed O1, for the second time. That record stays as it is, and
nothing below turns the miss into a pass. A miss of O1 was said beforehand to mean that the engine's search does not get to the
original as people's does. So this round looks at the search. This is the fifth try after a miss, and each is another chance to
pass by luck.

**What was wrong**, found on 6,411 lists for 27 objects that the rounds before had read.

- *Everybody in the crowd went the four ways to a use in one and the same order.* The first idea of 91 in 100 came out of what
  the object served as in texts, the second of 91 in 100 out of what people have turned such things into. In people's lists all
  ways stand at every place. Which way an idea came by cannot be seen, but it can be worked out from how likely each way brings
  each thing (`python bench/creative_settings.py ways`, a hidden Markov model). By that estimate people's first ideas come by
  the four in 32, 23, 6 and 30 of 100 cases, those of the crowd in 82, 15, 1 and 2. (The ways are what the object served as in
  texts, what people have turned such things into, things of the same make, and what people turn anything into.) Over whole
  lists it is 27, 20, 8 and 31 with people and 28, 31, 20 and 21 with the crowd. 14 of 100 things that people name come by none
  of them.
- *People go on along one way more often.* Two ideas in a row came by the same one in 40 of 100 cases, where 23 would be chance.
  In the crowd it was 28, where 25 would be.
- *That made the crowd's rise too steep.* The way it began with brings the least original uses.
- *With the ways drawn by chance the switch was worth nothing.* Then a simulated person who cannot switch stays on whichever way
  came first and says as original things as the others: S4 was +0.009 [-0.001, 0.019] on the choosing part, and with search that
  starts closer to the strongest links +0.003 [-0.007, 0.013] on all cells with marks. So S4 passed in the fifth to the ninth
  round in good part because everybody began with the least original way and those without the switch never got off it. Those
  passes stand as they were read, but they said less than I took them to say.
- *No way ever ran dry.* The rule for leaving a way is the one for a patch whose yield falls. People who named animals for three
  minutes left a patch of their memory once it was depleted (Hills, Jones and Todd 2012, 10.1037/a0027373, abstract only). In
  the engine the yield never fell. What had been said was taken out of memory, and the next best came up as fast. In people the
  pace does fall. 220 people who had ten minutes for each of two objects wrote 2.5 uses in the first half minute, 1.2 in the
  fifth and 0.6 in the tenth (answers with times, Nath, Dayan and Stevenson 2024, read in the ninth round). Those who were still
  writing after eight minutes wrote 2.0, 1.0 and 0.65, so it is not only that some stop. What people recall freely, from
  episodes or from what they know, adds up ever more slowly towards a limit (Wixted and Rohrer 1994, 10.3758/BF03200763,
  abstract only). Drawing again and again from the same things, those drawn before among them, gives such a curve.

**What was done.** Three things, all of them for uses and all of them only where chance has a part.

| | before | now | why this |
|---|---|---|---|
| which way comes next | the four in turn, the same order for everybody | drawn, 0.33, 0.15, 0.11 and 0.41 for the four, and it may be the same again | with these the uses of simulated people come by the four ways in 33, 21, 9 and 37 of 100 cases, people's in 32, 23, 9 and 36 when the things that come by none are left out. The same way comes twice in a row in 45 of 100 cases, where 30 would be chance |
| what was said or thrown out | gone from every way | it keeps coming to mind and takes its turn for nothing | so a way runs dry, and who cannot leave it soon says little |
| the pull of one use on the next | 100 | 130 | two uses in a row are as much more alike than others as in people's lists: over the 5,790 lists read before it is +0.025 with people. With the crowd it is, one after another and at people's places, +0.024 and +0.022 with 115, +0.026 and +0.024 with 130, +0.028 and +0.025 with 145. With 130 the two lie most evenly about people's value |

**What did not change.** The thinker works without chance and looks at all there is, so its uses are the same to the last digit.
Likenesses, the word that goes with three others, ten words apart and first words take no part in this either. All of them were
compared, 64 likenesses and 64 uses of the thinker and what forty simulated people each say to eight beginnings, five problems and
so on. On the choosing part `thinker`, `likes` and `figures` of the bench give the numbers of the ninth round to the last digit.
So L1 to L4 and B1 to B4 stand as the ninth round read them and are not asked again. The memory is the same file. Twenty-one
Korean names of things were mended on the way, a cardinal had been the churchman and not the bird. They are only printed.

**Tried and left out.**

- Search that starts closer to the strongest links and leaves them faster (1.8 for 1.6, and 0.30 for 0.22). Without ways that
  run dry the rise of originality came out right only in that way. With them the numbers of the ten words, which were there
  before, fit best.
- That the first idea of all is special, or that one only says what is better than what one has said so far. Both made the lists
  less like people's.
- How much each count weighs, learned from the lists themselves. It brought nothing.
- That one stays longer along a way after a good idea. People do not: +0.0006 [-0.0025, 0.0042] by their own marks.

**Rehearsed on what had been read** (`python bench/creative_fair.py`, then with `--part` and `confirming`, `fresh`, `unread`,
`left` and `control`). Bold is a miss. This shows only that the engine fits what it was fitted to: the chances of the ways, the
running dry and the pull were chosen on these very lists. All of it was measured twice. The first time the pull was 115. It had
been set on a rough sample of simulated lists, and by the bench's own measure it was too weak. So it was set to 130 and everything
was measured again. With 115 the same criterion missed on the same part, O2 on the seventh round's, and in both ways.

| | the choosing part | the sixth round's | the seventh's | the eighth's | the ninth's | the 92 people |
|---|---|---|---|---|---|---|
| U1 | +0.128 [0.096, 0.160] | +0.114 [0.102, 0.127] | +0.178 [0.133, 0.226] | +0.190 [0.151, 0.236] | +0.186 [0.127, 0.260] | +0.263 [0.221, 0.300] |
| U2 | 0.583 [0.464, 0.676] | 0.571 [0.427, 0.747] | 0.571 [0.473, 0.665] | 0.596 [0.493, 0.706] | 0.810 [0.776, 0.868] | 0.736 [0.623, 0.844] |
| U3 | +0.086 [0.063, 0.107] | +0.057 [0.043, 0.070] | +0.133 [0.093, 0.175] | +0.130 [0.091, 0.174] | +0.115 [0.105, 0.124] | +0.135 [0.096, 0.173] |
| O1, one after another | +0.0108, people +0.0007 [-0.0205, 0.0185] | +0.0055, people +0.0012 [-0.0059, 0.0246] | +0.0168, people +0.0211 [0.0083, 0.0362] | +0.0168, people +0.0176 [0.0033, 0.0262] | +0.0245, people +0.0152 [-0.0040, 0.0284] | +0.0136, people +0.0123 [0.0018, 0.0242] |
| O1, at people's places | +0.0071 [0.0037, 0.0105] | +0.0047 [0.0038, 0.0056] | +0.0126 [0.0115, 0.0138] | +0.0113 [0.0109, 0.0117] | +0.0192 [0.0183, 0.0201] | +0.0115 [0.0098, 0.0133] |
| O2, one after another | +0.0262, people +0.0012 [-0.0208, 0.0333] | +0.0217, people +0.0153 [-0.0002, 0.0283] | +0.0275, people +0.0403 [0.0260, 0.0534] | +0.0279, people +0.0225 [0.0150, 0.0313] | +0.0275, people +0.0277 [0.0204, 0.0372] | +0.0267, people +0.0318 [0.0179, 0.0457] |
| O2, at people's places | +0.0295 [0.0243, 0.0351] | +0.0202 [0.0179, 0.0227] | **+0.0241 [0.0221, 0.0262]** | +0.0245 [0.0236, 0.0254] | +0.0255 [0.0241, 0.0269] | +0.0247 [0.0223, 0.0273] |

On the choosing part S1 is 0.076 [0.050, 0.106], S2 0.047 [0.037, 0.058], S3 0.020 [0.009, 0.030], S4 0.041 [0.019, 0.062], K1
0.761; 0.994; 0.010, K2 0.983 [0.977, 0.988]; 0.980 [0.972, 0.988]. On the 92 S1 is 0.142 [0.130, 0.154] and S2 0.066 [0.048,
0.082]. On all cells with marks that had been read S1 is 0.070 [0.059, 0.082], S2 0.037 [0.033, 0.042], S3 0.017 [0.011, 0.024]
(136 objects, above 0 for 92) and S4 0.030 [0.018, 0.044] (136 objects, above 0 for 93).

**Data to confirm on** (`bench/cr_tenth.py`). Only names, numbers and counts were looked at before this was written.

- *English:* 100 students of acting and 104 professional actors, ten objects each, one use after the other (Dumas, Doherty and
  Organisciak 2020, 10.1371/journal.pone.0240728; [data](https://zenodo.org/records/3899579)). 16,849 answers, 7,177 of which
  name a thing. Nobody marked single answers. The 92 people of the same study who do not act had been read in the first rounds.
  They serve to rehearse (`control`).
- *Chinese:* 214 people, three minutes for each of five objects (Liu, Li, Zhou, Teng and Hao 2026;
  [data](https://zenodo.org/records/23674034)). 6,675 answers, 2,539 of which name a thing, all of them with the marks of five
  raters.
- *How new they are.* The people are new, and most of the objects are not: others had been read on all of them. No judge learned
  from marks for these answers. Of the Chinese answers many are short, and the same words stand in what was read before, a
  balloon's in 117 of 628 different ones, a bottle's in 453 of 854. Of those of five signs and more hardly any.
- *Is the order of the Chinese answers the order they were written in?* The file does not say so. It numbers them through,
  person after person. They are not sorted by text, by length or by what they were counted as.

**What is measured otherwise than in the ninth round.**

- *O1 and O2 have to be met in two ways.* Every idea of the crowd is a thing. Many answers of people are none ("hit somebody
  with it"), and they leave gaps in the numbers of a list, so the same rise counts as a smaller one per place with people. That
  was found after the ninth round's miss. So the simulated lists are now held against people's in both ways: as many ideas as
  the person named things, one after another, as in the rounds before, and the ideas at the very places where the person named a
  thing. A criterion counts as met only if both are.
- *How hard that is.* Of 1,500 draws of 14 objects out of the lists read before, some hundred lists each, the engine as it is
  now would meet O1 in both ways in 94 of 100 and O2 in 89 of 100, both of them in 84. But ten of the 14 objects come from the
  study of the actors, and in the 92 of its people who had been read two ideas in a row are more alike (+0.032) than in all
  lists together (+0.025). If the others are as these were, it is 93, 82 and 76 of 100. *For O1 the test is not sharp.* The
  engine of the ninth round, whose rise is known to be too steep, would meet it in 67 of 100 draws of the first kind and in 76
  of the second. So the ninth round's engine writes lists for the same people, too, and the record will say which of the two
  comes nearer (`bench/creative_before.py`).
- *U5* rests on the thinker, which is the one of the ninth round. So the cells that nobody had read before it was made are now
  nine, four of the ninth round's and the five Chinese ones. It is met if the interval over all marked cells is above 0 and the
  estimate over these nine is, too. The five alone are reported.
- *S3 and S4* are decided on all marked cells, as before, 163 cells of 137 objects now. Only adhesive tape is a new object, the
  other four Chinese cells add answers to objects that had marks.
- *K1 and K2* need no answers. They are asked of the 14 objects of this round and of the 25 of the list `unasked`, as in the
  ninth.

**What is asked, what counts as a pass and what is expected.** The marks are those of the ninth round.

| | pass | read before | expected, and how likely a pass is |
|---|---|---|---|
| U1 the crowd covers its own object's answers more than others' | interval above 0 | +0.128 [0.096, 0.160]; the 92 +0.263 [0.221, 0.300] | +0.21, 0.99 |
| U2 as a part of what half of the people cover, cells of 100 answers and more | 0.50 | 0.583 [0.464, 0.676]; the 92 0.736 [0.623, 0.844]; the sixth round's part, most of it Chinese, 0.571 [0.427, 0.747] | 0.68, 0.96 |
| U3 crowd and popular list together more than the popular alone | above 0 | +0.086 [0.063, 0.107]; the 92 +0.135 [0.096, 0.173] | +0.11, 0.98 |
| U5 the thinker's ideas marked higher than any thing people named | above 0, on the nine cells unread when it was made the estimate | as in the ninth round, all marked cells +0.166 [0.079, 0.242], its four unread ones +0.345 | +0.16, on the nine +0.2, 0.93 |
| S1 covered less without three of four ways to search | above 0 | 0.076 [0.050, 0.106]; the 92 0.142 [0.130, 0.154] | 0.12, 0.99 |
| S2 fewer ideas that people had without the judge | above 0 | 0.047 [0.037, 0.058]; the 92 0.066 [0.048, 0.082] | 0.06, 0.99 |
| S3 marked lower without the value | above 0 | 0.020 [0.009, 0.030]; all cells read so far 0.017 [0.011, 0.024] | 0.017, 0.98 |
| S4 marked lower without the switch | above 0 | 0.041 [0.019, 0.062]; all cells read so far 0.030 [0.018, 0.044] | 0.030, 0.98 |
| K1 `number`: ideas left; distance left; originality lost | 0.66 to 0.81; above 0.98; below 0.02 | 0.761; 0.994; 0.010; the 25 of `unasked` 0.756; 0.994; 0.009 | the same, 0.98 |
| K2 `originality`: distance left; ideas left | interval below 1; 0.97 to 1.03 | 0.983 [0.977, 0.988]; 0.980 [0.972, 0.988]; the 25 of `unasked` 0.986 [0.982, 0.989]; 0.995 [0.987, 1.003] | 0.985; 0.99, 0.97 |
| O1 rise of originality with every idea: the crowd inside people's interval, and above 0 where people are, in both ways | as said, twice | +0.0108, people +0.0007 [-0.0205, 0.0185], at people's places +0.0071; the 92 +0.0136, people +0.0123 [0.0018, 0.0242], at people's places +0.0115 | +0.013, people +0.011, 0.93 |
| O2 likeness of neighbouring ideas: the same | as said, twice | +0.0262, people +0.0012 [-0.0208, 0.0333], at people's places +0.0295; the 92 +0.0267, people +0.0318 [0.0179, 0.0457], at people's places +0.0247 | +0.026, people +0.028, 0.82 |

L1 to L4 and B1 to B4 are not in the table. For these eight the ninth round's reading counts, for the reason given above, and all
of them were met there.

The last number of a row is my guess of how likely a pass is, for O1 and O2 taken from the draws above. If the twelve had nothing
to do with each other, all would be met in 59 of 100 cases, and 11.5 of them on the average. The likeliest miss is O2, then O1 and
U5.

The whole reading was run on scrambled answers first, dealt out anew over the objects of a language, to see that the code gets
through. It did.

What a miss would mean is as in the rounds before. For O1 and O2: that ways drawn as people take them and running dry are not what
makes people's later ideas more original and neighbouring ones alike, or not all of it.

Reported without a mark: U4; the crowd's list against the popular one; O1 and O2 by language; the ninth round's engine on the same
lists; what the rounds before had confirmed on, once more.

**Measured, read once** (`runs/creative/fair_tenth.json`, `fair_tenth_marked.json`, `fair_tenth_unheard.json`). Eleven of the
twelve criteria are met and one is missed: U2, by 0.013. L1 to L4 and B1 to B4 stand as the ninth round read them. So it is 19 of
20 again, and again one is missed, another one this time. O1, missed twice before, is met in both ways. U2 had been met in the
seventh, the eighth and the ninth round and missed in the sixth. That it would be met was put at 0.96, so that guess was wrong.
Nothing was changed in the engine afterwards.

| | pass | measured | | as expected? |
|---|---|---|---|---|
| U1 | above 0 | +0.158 [0.123, 0.194] (14 of 14 objects above 0; 25.7% of the answers to its own object, 9.9% of those to others) | passes | less, 0.21 was expected |
| U2 | 0.50 | 0.487 [0.377, 0.602] (15 cells of 14 objects; crowd 0.159, half of the people 0.326) | **misses** | no, 0.68 was expected |
| U3 | above 0 | +0.093 [0.051, 0.136] (20.8% to 30.1%, 14 objects) | passes | yes |
| U5 | above 0, on the nine cells unread when the thinker was made the estimate | all marked cells +0.175 [0.090, 0.255] (546 ideas for 126 objects, as high by chance in none of 10,000 draws); the nine +0.386 [0.093, 0.655] (35 ideas for 7 objects); the five Chinese ones alone +0.416 [0.081, 0.604] | passes | yes |
| S1 | above 0 | 0.163 [0.136, 0.189] | passes | better |
| S2 | above 0 | 0.055 [0.038, 0.074] | passes | yes |
| S3 | above 0 | 0.017 [0.011, 0.023] (137 objects, above 0 for 94); the five alone 0.051 [0.042, 0.060] | passes | yes |
| S4 | above 0 | 0.030 [0.017, 0.043] (137 objects, above 0 for 94); the five alone 0.054 [-0.010, 0.120] | passes | yes |
| K1 | 0.66 to 0.81; above 0.98; below 0.02 | 0.756; 0.994; 0.010 (39 objects) | passes | yes |
| K2 | interval below 1; 0.97 to 1.03 | 0.984 [0.981, 0.988]; 0.991 | passes | yes |
| O1 | inside, above 0 where people are, in both ways | +0.0120, at people's places +0.0093, people +0.0135 [0.0044, 0.0236]; over lists people [0.010, 0.017], crowd [0.011, 0.013] and [0.009, 0.010] (14 objects, 1,579 lists) | passes | yes |
| O2 | the same | +0.0274, at people's places +0.0233, people +0.0235 [0.0137, 0.0316]; over lists people [0.018, 0.029], crowd [0.026, 0.029] and [0.022, 0.025] (14 objects, 1,311 lists) | passes | yes |

The ninth round's engine on the same answers (`fair_before.json`):

| | the engine of the ninth round | the engine of this round | people |
|---|---|---|---|
| U1 | +0.175 [0.137, 0.215] | +0.158 [0.123, 0.194] | |
| U2 | 0.538 [0.416, 0.660] | 0.487 [0.377, 0.602] | |
| U3 | +0.090 [0.046, 0.134] | +0.093 [0.051, 0.136] | |
| O1, one after another | +0.0167 | +0.0120 | +0.0135 |
| O1, at people's places | +0.0120 | +0.0093 | +0.0135 |
| O2, one after another | +0.0239 | +0.0274 | +0.0235 |
| O2, at people's places | +0.0201 | +0.0233 | +0.0235 |

**On these answers the engine before would have met U2 as well as O1 and O2.** U5 is the same with both, since the thinker is.
What S and K ask was not measured for the engine before. The change was made for O1. It brought the crowd nearer to people when
the ideas are taken one after another, and farther from them at people's places. With O2 it is the other way round. So the repair
cannot be said to have made simulated people more like people in this respect, though it mended a fault that could be seen:
everybody took the ways in one order. And it cost U2 0.05, since a way that brings what people turn anything into brings less that
belongs to the object.

By language, without a mark:

| | people | crowd, one after another | crowd, at people's places |
|---|---|---|---|
| U2, English, 10 cells | | 0.596 [0.491, 0.695] | |
| U2, Chinese, 5 cells | | 0.253 [0.180, 0.333] | |
| O1, English, 1,140 lists | +0.0155 [0.0051, 0.0272] | +0.0114 | +0.0093 |
| O1, Chinese, 439 lists | +0.0031 [-0.0051, 0.0119] | +0.0137, outside | +0.0105 |
| O2, English, 981 lists | +0.0318 [0.0246, 0.0391] | +0.0263 | +0.0213, outside |
| O2, Chinese, 330 lists | -0.0010 [-0.0221, 0.0137] | +0.0302, outside | +0.0279, outside |

What the numbers do not say:

- **Why U2 is missed.** The crowd knows what English-speaking people do with things and much less what Chinese students do. Over
  all 99 cells of 100 answers and more that the rounds have read, U2 is 0.65 for English answers (36 cells) and 0.68 for Italian
  ones (18), but 0.37 for Chinese (11), 0.34 for Russian (2) and 0.29 for Polish ones (4). The memory was made of English texts
  and of what English-speaking people said. It is not how the Chinese answers are read. Among the 1,198 that say "as" or "make"
  in so many words U2 is no higher, 0.23. This was found after the miss and does not turn it into a pass.
- **What the crowd says is partly the thing's office.** For a credit card Chinese students have a ruler (16 of 100), a bookmark
  (8), an opener for doors (4), a dart and a fan. The crowd has a payment, money, cash, a deposit and a ticket. That is what
  texts say a card serves as. It is not what a piece of plastic could be turned into. It is much the same with a chopstick, for
  which people have a hairpin and the crowd a knife, a spoon and a fork, and with a book, for which people have a paperweight
  and the crowd a guide, a journal and a film.
- **Another weighting of what the engine knows does not mend it.** A model of choice with some twenty properties of a thing (how
  strongly each way brings it, how near it is to the object, whether it would work, how original it is, how often it is written,
  of what kind it is) was fitted on the 249 cells read so far, objects left out in tens. It picked out of the 60 or the 150
  commonest ideas of the crowd, or out of everything. U2 over all cells came to 0.54 to 0.60 where the crowd as it is has 0.59,
  and to 0.46 to 0.48 where it picked out of everything without being told what the crowd says. So it is knowledge that is
  missing, not a better use of it.
- **O2 is met by the mixture.** Neighbouring ideas are more alike than others in the English lists and not in the Chinese ones.
  The crowd stands between the two. In what order the Chinese file has the answers of one person is not said there, so it may be
  the file and not the people.
- **Some Chinese answers are read wrongly.** The rule takes the noun an answer ends in, and that can be what something is done
  to: "dust" for a tape that takes up dust, "typo" for one that covers it.
- **O1 is still no sharp test**, as was said beforehand. Both engines meet it here.

## Eleventh round: what things look like

Written before anything of the answers to confirm on was read, except where it says so. The engine is that of commit cffcb31.

**Why once more.** The tenth round met eleven of its twelve criteria and missed U2, by 0.013. That record stays as it is, and
nothing below turns the miss into a pass. The miss was said to mean that knowledge is missing and not a better use of it. So this
round adds knowledge. It is the sixth try after a miss, and each is another chance to pass by luck.

**What was missing**, found on the 249 sets of answers that the rounds before had read.

- *What a thing looks like.* The memory knew an object by the company its word keeps in texts. By that a frisbee is near croquet
  and badminton. By its looks it is near a disc, a saucer and a paper plate. What an object could be turned into hangs on its
  shape and its stuff at least as much as on what is said of it. In 24 people asked for an uncommon use of an object
  occipito-temporal cortex was active, and when they were asked for its common use lateral prefrontal cortex (Chrysikou and
  Thompson-Schill 2011, 10.1002/hbm.21056, abstract only).
- *Many names one can ask about had no uses at all.* The command takes any word for something solid that people make, 11,927
  words. Uses had been counted for 8,864 of them. 399 more are names of two words or things made by people of which nobody had
  told how concrete they are, such as rubber band and bubble wrap. I found this when I looked up what the memory knew of the
  four objects of this round, so their names were known when it was mended. Their answers were not. All 399 names were counted
  and not only the one asked here.

**What was done.** All of it is for uses.

| | before | now | why this |
|---|---|---|---|
| what looks how | not known | 128 numbers for each of the 11,927 words, out of the text half of CLIP ViT-L/14 (Radford and others 2021), which was trained on two billion pictures and their captions (LAION-2B, Cherti and others 2023, MIT license) | the table was made once (`tools/embed_looks.py`) and lies in the repository. No model runs when the command does. With 128 numbers of one byte each uses are foretold as well as with all 768 |
| which other objects lend an object their uses | those alike in meaning | those alike in meaning and in looks, half and half, and a little fewer of them (10 for 16) | an object's own uses, left out, are foretold better: of what people would turn it into 0.375 are among the first twenty for 0.341, of what texts say it served as 0.185 for 0.179. This was measured on the memory alone, no answer of a test was used |
| how easily a thing comes to mind | by how often texts and people say it, and by its nearness to the object in meaning | by how often they say it, and by its likeness to the object in looks. Nearness in meaning no longer counts here | see below |
| whether an idea works | learned from the raters' marks by seven clues and by the meaning of the object and of the thing | the same marks, with the likeness in looks for an eighth clue, and the looks of both beside their meaning | of 4,086 marks for 215 objects, a tenth of the objects left out at a time: the loss is 0.432, with the other lending alone 0.472, with the engine before 0.482. The correlation is 0.66, 0.60 and 0.58, and of the third of an object's ideas it believes in most 0.91, 0.89 and 0.89 work |
| how original an idea is | learned from people's and raters' marks by its signs and its meaning | the same marks, with the likeness in looks for one more sign, and its looks beside its meaning | one object left out at a time: the correlation with people's marks is 0.52 for 0.49, with those of the raters 0.71 for 0.64 |
| the chances of the four ways | 0.33, 0.15, 0.11 and 0.41 | 0.30, 0.14, 0.10 and 0.46 | estimated again in the same way on the same lists, since what each way brings has changed |

*How strongly looks count for what comes to mind* was chosen on answers that had been read. First looks came beside nearness in
meaning, with a weight of 5 for its 6. That raised U2, but the crowd then named what looks like the object first and got away from
it too fast. How much people's ideas look like the object falls from 0.23 at the first place to 0.17 at the eighth, the crowd's
fell from 0.29 to 0.24. With looks alone, at a weight of 3, U2 is higher still and the crowd's fall from 0.25 to 0.18. So nearness
in meaning went out. The weights 2 and 4 give nearly the same (U2 0.636 and 0.644 for 0.649), so 3 is no lucky peak. The weight
was held against the order of people's ideas on the lists read before the tenth round only. How the crowd now does on the order of
the tenth's lists was not looked at, since O1 and O2 are asked there.

The pull of one use on the next was looked at again on the same lists and stays at 130.

**What did not change.** Likenesses, the word that goes with three others, ten words apart and first words take no part in this.
All of them were compared with the engine before: 64 likenesses of the thinker, what forty simulated people each say to eight
beginnings and to five problems, 25 lists of ten words and 300 lists of first words are the same to the last digit, although the
memory is a new file. What makes sense was learned again with it, from the same marks, and moved in the fifth digit. Of the
numbers the bench gives for likenesses on the choosing part six moved, by 0.0001 each. So L1 to L4 and B3 stand as the ninth round
read them and are not asked again.

**The steps, one by one** (U1 to U3 over the 99 cells of 100 answers and more that had been read, those of the tenth round among
them).

| | U1 | U2 | U3 |
|---|---|---|---|
| the engine of the tenth round | +0.126 | 0.577 | +0.068 |
| objects that look alike lend each other their uses | +0.122 | 0.594 | +0.066 |
| looks as a cue beside nearness in meaning, at 5 | +0.139 | 0.630 | +0.075 |
| what works learned again on the new lending, still without looks | +0.138 | 0.610 | +0.077 |
| both judges see looks | +0.141 | 0.622 | +0.078 |
| uses counted for 399 more names | +0.141 | 0.618 | +0.078 |
| nearness in meaning out of it, looks at 3 | +0.140 | 0.646 | +0.082 |
| the chances of the four ways estimated again: the engine of this round | +0.141 | 0.649 | +0.082 |

**Tried and left out.**

- Other shares and numbers for the lending: looks alone (U2 0.600 where half and half gives 0.594), 200 nearest objects for 300
  (0.603). By the memory's own knowledge they are no better, so the half stands.
- The weight of looks beside nearness in meaning, 0, 3, 5, 6 and 9: U2 0.607, 0.626, 0.631, 0.630 and 0.607.
- Looks also as a part of what "of the same make" means: 0.628 for 0.631.
- A better use of what the engine knew before. A choice by some twenty properties of a thing, learned from all answers read,
  objects left out in tens, gives 0.46 to 0.60 where the crowd gave 0.59. That was the reason for looking for knowledge.

**Rehearsed on what had been read** (`python bench/creative_fair.py`, then with `--part` and `confirming`, `fresh`, `unread`,
`left`, `control` and, for U1 to U3 only, `tenth`). Bold is a miss. This shows only that the engine fits what it was fitted to:
how much looks count was chosen on these very answers.

| | the choosing part | the sixth round's | the seventh's | the eighth's | the ninth's | the 92 people | the tenth's |
|---|---|---|---|---|---|---|---|
| U1 | +0.139 [0.110, 0.171] | +0.129 [0.116, 0.142] | +0.201 [0.158, 0.249] | +0.208 [0.174, 0.244] | +0.242 [0.136, 0.346] | +0.307 [0.275, 0.338] | +0.179 [0.140, 0.218] |
| U2 | 0.628 [0.532, 0.719] | 0.648 [0.517, 0.812] | 0.659 [0.560, 0.744] | 0.648 [0.563, 0.741] | 0.886 [0.866, 0.920] | 0.863 [0.770, 0.942] | 0.548 [0.418, 0.677] |
| U3 | +0.096 [0.077, 0.114] | +0.072 [0.059, 0.086] | +0.134 [0.096, 0.175] | +0.137 [0.105, 0.172] | +0.116 [0.108, 0.124] | +0.134 [0.090, 0.176] | +0.106 [0.057, 0.153] |
| O1, one after another | +0.0068, people -0.0002 [-0.0249, 0.0233] | +0.0056, people -0.0013 [-0.0093, 0.0191] | +0.0157, people +0.0221 [0.0092, 0.0386] | +0.0166, people +0.0186 [0.0053, 0.0265] | +0.0254, people +0.0163 [-0.0012, 0.0283] | +0.0148, people +0.0162 [0.0062, 0.0274] |  |
| O1, at people's places | +0.0023 [-0.0017, 0.0061] | +0.0042 [0.0032, 0.0052] | +0.0112 [0.0100, 0.0124] | +0.0113 [0.0108, 0.0117] | +0.0197 [0.0188, 0.0208] | +0.0123 [0.0104, 0.0141] |  |
| O2, one after another | **+0.0335, people +0.0012 [-0.0208, 0.0333]** | +0.0232, people +0.0153 [-0.0002, 0.0283] | +0.0266, people +0.0403 [0.0260, 0.0534] | +0.0294, people +0.0225 [0.0150, 0.0313] | +0.0269, people +0.0277 [0.0204, 0.0372] | +0.0276, people +0.0318 [0.0179, 0.0457] |  |
| O2, at people's places | +0.0307 [0.0250, 0.0361] | +0.0217 [0.0192, 0.0243] | **+0.0252 [0.0229, 0.0274]** | +0.0263 [0.0254, 0.0271] | +0.0253 [0.0239, 0.0266] | +0.0252 [0.0226, 0.0279] |  |

On the choosing part S1 is 0.081 [0.054, 0.113], S2 0.062 [0.049, 0.077], S3 0.022 [0.011, 0.034], S4 0.038 [0.015, 0.059], K1
0.764; 0.994; 0.012, K2 0.983 [0.978, 0.988]; 0.977 [0.969, 0.984]. On the 92 S1 is 0.150 [0.138, 0.165] and S2 0.080 [0.058,
0.101]. On all cells with marks that had been read, 163 of 137 objects, S1 is 0.077 [0.064, 0.090], S2 0.045 [0.041, 0.051], S3
0.016 [0.011, 0.021], S4 0.027 [0.015, 0.038] and U5 +0.157 [0.092, 0.234], on the nine unread when the thinker was made +0.277
[-0.017, 0.511].

**Data to confirm on** (`bench/cr_eleventh.py`). Only names, numbers and counts were looked at before this was written. All of it
is under CC BY 4.0 and stays out of the repository.

| | answers | name a thing | marked | who |
|---|---|---|---|---|
| a frisbee, English | 4,012 | 2,978 | 4,012 | 150 pairs of people and 85 groups of two or four (Brucks and Levav 2022, 10.1038/s41586-022-04643-y; [data](https://zenodo.org/records/21931454)). Two judges, 1 to 7 |
| bubble wrap, English | 2,505 | 1,615 | 2,498 | 151 pairs of the same article ([ideas](https://zenodo.org/records/15032727)). Two judges |
| a hanger, English | 2,803 | 1,317 | none | 571 people in three studies (Olivier Toubia and Jonah Berger; [data](https://zenodo.org/records/15041059)) |
| a can, Polish | 64,840 | 48,042 | none | some 3,300 children of seven to eleven, most of them asked twice, in a study of a training by their teachers (Zielińska, Karwowski and others 2026, 10.1016/j.cedpsych.2026.102512; [data](https://zenodo.org/records/24889322)) |

- *How new they are.* None of these answers had been read in any round, and neither a frisbee nor bubble wrap is among the 162
  objects read before. A hanger had been read in Italian, Hebrew and Chinese and a can in English, Dutch and from a few Polish
  adults. No judge learned from marks for these answers. It is all I found that can be had without asking for access: what else
  lies on osf.io and data.mendeley.com cannot be reached from here.
- *Pairs and groups* made their lists together. Their answers count for what people say of an object and how they mark it, not
  for the order of one person's ideas.

**What is measured otherwise than in the tenth round.**

- *U1 to U3* are asked of these four objects. What people of the same language said of other objects comes from what had been
  read, for English and Polish.
- *U5* is met if the interval over all marked cells is above 0 and the estimate over the cells that nobody had read when the
  thinker was first made is, too. These are now eleven, two new ones among them. The marks of the two judges were put in spreads
  of each judge and averaged.
- *S3 and S4* are decided on all marked cells as before, 165 sets of answers to 139 objects now.
- *O1 and O2* are asked of all lists that nobody had read when the crowd got the shape of its search, in the tenth engine: those
  of the tenth round, 3,081 lists for 14 objects, and the new ones of single people, 571 for the hanger and as many drawn from
  the children's. 687 of the new ones name three things and more. What the tenth's people did is known, and what the crowd of
  the tenth's engine did on them, too. How this engine does on them was not looked at. But the 92 people of the rehearsal named
  uses for the same ten English objects, so what the crowd says of these is known from there. The two new objects alone are
  reported.
- *K1 and K2* are asked of the four objects and of the 25 of the list `unasked`.
- *B1 and B4* are asked of 25 objects drawn anew out of those that no idea had been rated for (`unasked_again`), 8 ideas each.
- *B2* is asked of ten objects for the ninth round's four: all English objects of the actors' study belong to the 21 for which
  the published judge counts. Their answers were read in the tenth round for what they name and in what order. No rater and no
  judge had marked them. 10 ideas of the thinker and 20 answers of people for each.
- B4 is asked of uses only, since the likenesses are the same.

**What is asked, what counts as a pass and what is expected.** The marks are those of the rounds before.

| | pass | read before | expected, and how likely a pass is |
|---|---|---|---|
| U1 the crowd covers its own object's answers more than others' | interval above 0 | +0.139 [0.110, 0.171]; the 92 +0.307 [0.275, 0.338]; the tenth's +0.179 [0.140, 0.218] | +0.2, 0.98 |
| U2 as a part of what half of the people cover, cells of 100 answers and more | 0.50 | 0.628 [0.532, 0.719]; the 92 0.863 [0.770, 0.942]; the tenth's 0.548 [0.418, 0.677]. English cells together 0.75, Polish 0.38 | 0.63, 0.90 |
| U3 crowd and popular list together more than the popular alone | above 0 | +0.096 [0.077, 0.114]; the 92 +0.134 [0.090, 0.176]; the tenth's +0.106 [0.057, 0.153] | +0.11, 0.97 |
| U5 the thinker's ideas marked higher than any thing people named | above 0, on the eleven cells unread when it was made the estimate | all marked cells so far +0.157 [0.092, 0.234], the nine unread +0.277 [-0.017, 0.511] | +0.16, on the eleven +0.2, 0.93 |
| S1 covered less without three of four ways to search | above 0 | 0.081 [0.054, 0.113]; the 92 0.150 [0.138, 0.165] | 0.15, 0.98 |
| S2 fewer ideas that people had without the judge | above 0 | 0.062 [0.049, 0.077]; the 92 0.080 [0.058, 0.101] | 0.07, 0.96 |
| S3 marked lower without the value | above 0 | 0.022 [0.011, 0.034]; all cells read so far 0.016 [0.011, 0.021] | 0.016, 0.98 |
| S4 marked lower without the switch | above 0 | 0.038 [0.015, 0.059]; all cells read so far 0.027 [0.015, 0.038] | 0.027, 0.98 |
| K1 `number`: ideas left; distance left; originality lost | 0.66 to 0.81; above 0.98; below 0.02 | 0.764; 0.994; 0.012; the 92 0.761; 0.993; 0.015 | the same, 0.97 |
| K2 `originality`: distance left; ideas left | interval below 1; 0.97 to 1.03 | 0.983 [0.978, 0.988]; 0.977 [0.969, 0.984]; the 92 0.977 [0.965, 0.987]; 0.980 [0.967, 0.991] | 0.985; 0.985, 0.93 |
| O1 rise of originality with every idea: the crowd inside people's interval, and above 0 where people are, in both ways | as said, twice | the 92 +0.0148, people +0.0162 [0.0062, 0.0274], at people's places +0.0123; the ninth's +0.0254, people +0.0163 [-0.0012, 0.0283], +0.0197 | +0.014, people +0.014, 0.92 |
| O2 likeness of neighbouring ideas: the same | as said, twice | the 92 +0.0276, people +0.0318 [0.0179, 0.0457], at people's places +0.0252; the ninth's +0.0269, people +0.0277 [0.0204, 0.0372], +0.0253 | +0.028, people +0.024, 0.85 |
| B1 blind: the thinker's uses work | 0.70 | the ninth round 0.808 [0.760, 0.853] | 0.83, 0.97 |
| B2 blind: as original as people's answers by the published judge; more of them work and are more original than people's mean | 0 or more, twice | the ninth round, four objects, +0.93 [0.63, 1.35]; 0.68 for 0.44 | +0.6; 0.60 for 0.45, 0.92 |
| B4 how sure it is of its uses, less the share found good | within 0.10 | the ninth round -0.056 | -0.03, 0.93 |

L1 to L4 and B3 are not in the table. For these five the ninth round's reading counts, for the reason given above, and all of them
were met there.

The last number of a row is my guess of how likely a pass is. It leans on draws from what had been read. Of 6,000 draws of three
English sets of answers and a Polish one U1 and U3 are met in all and U2 in 97 of 100, of 4,000 draws S1 and S2 are met in all. I
put U2 at 0.90 all the same. The tenth round's guess, 0.96, was made in the same way and was wrong, and less is told of a frisbee
or of bubble wrap than of a brick. For the order it is draws of 14 objects out of the lists read before the tenth round, some
hundred lists each: the engine would meet O1 in both ways in 90 of 100 and O2 in 87, both of them in 79, and if all came from the
actors' study in 91, 87 and 79. If the fifteen had nothing to do with each other, all would be met in 42 of 100 cases, and 14.2 of
them on the average. The likeliest miss is O2, then U2.

The whole reading was run on scrambled answers first, dealt out anew over the objects of a language, to see that the code gets
through. It did.

What a miss would mean is as in the rounds before. For U2: that what things look like is not what the crowd was missing, or not
all of it.

Reported without a mark: U4; the crowd's list against the popular one; the tenth round's engine on the same answers and in the
same blind lists; U1 to U3 on what the rounds before had confirmed on, once more; O1 and O2 by language and for the two new
objects alone.

**Changed after this was written, before the list for B1 was made.** I had written 25 objects without counting how many were left.
The rule takes things people made that everybody can picture, out of the parts of ATOMIC that the engine does not know, with a
name of one word. Only 16 of them had no rated idea. So names of two words are admitted, such as bottle opener and piggy bank.
That makes 44 names, "light bulb" left out, since people's answers for it had been read under lightbulb. 25 of the 44 are drawn by
chance. When the rule was changed nobody had seen an idea or a mark for any of them. The rows U1 to K2, O1 and O2 had been read by
then (commit b766a76). They have nothing to do with it.


**Measured, read once** (`runs/creative/fair_eleventh.json`, `fair_eleventh_lists.json`, `fair_eleventh_marked.json`,
`fair_eleventh_unheard.json`, `rating_unasked_again.json`, `rating_actors.json`). All fifteen criteria are met. With L1 to L4 and
B3, which stand as the ninth round read them, it is 20 of 20 for the first time. U2 is met by 0.002 only. That all fifteen would
be met was put at 0.42. Nothing was changed in the engine afterwards.

| | pass | measured | | as expected? |
|---|---|---|---|---|
| U1 | above 0 | +0.138 [0.071, 0.181] (4 of 4 objects above 0; 25.5% of the answers to its own object, 11.7% of those to others) | passes | less, 0.2 was expected |
| U2 | 0.50 | 0.502 [0.276, 0.681] (4 cells of 4 objects; crowd 0.136, half of the people 0.272) | passes | less, 0.63 was expected |
| U3 | above 0 | +0.094 [0.059, 0.129] (16.2% to 25.6%, 4 objects) | passes | yes |
| U5 | above 0, on the eleven cells unread when the thinker was made the estimate | all marked cells +0.136 [0.068, 0.213] (501 ideas for 129 objects, as high by chance in 6 of 10,000 draws); the eleven +0.086 [-0.141, 0.363] (73 ideas for 9 objects); **the two new ones alone -0.238 [-0.277, -0.211]** (27 ideas) | passes | less, and not for the two new ones |
| S1 | above 0 | 0.300 [0.181, 0.419] | passes | better |
| S2 | above 0 | 0.079 [0.028, 0.116] | passes | yes |
| S3 | above 0 | 0.016 [0.011, 0.021] (139 objects, above 0 for 97); the two alone 0.029 [0.020, 0.039] | passes | yes |
| S4 | above 0 | 0.028 [0.016, 0.039] (139 objects, above 0 for 98); the two alone 0.090 [0.076, 0.104] | passes | yes |
| K1 | 0.66 to 0.81; above 0.98; below 0.02 | 0.761; 0.996; 0.008 (29 objects) | passes | yes |
| K2 | interval below 1; 0.97 to 1.03 | 0.990 [0.986, 0.993]; 0.985 | passes | yes |
| O1 | inside, above 0 where people are, in both ways | +0.0062, at people's places +0.0064, people +0.0084 [0.0038, 0.0206]; over lists people [0.006, 0.011], crowd [0.005, 0.007] and [0.006, 0.007] (16 objects, 2,266 lists) | passes | less of both, 0.014 was expected |
| O2 | the same | +0.0235, at people's places +0.0204, people +0.0212 [0.0141, 0.0285]; over lists people [0.017, 0.026], crowd [0.023, 0.025] and [0.019, 0.022] (16 objects, 1,912 lists) | passes | yes |
| B1 | 0.70 | 0.793 [0.743, 0.843] (200 ideas for 25 objects; the raters agree by 0.52) | passes | a little less, 0.83 was expected |
| B2 | 0 or more, twice | +1.01 [0.81, 1.19]; 0.64 for people's 0.415, +0.225 [0.14, 0.32] (100 ideas and 200 answers for 10 objects) | passes | better |
| B4 | within 0.10 | -0.021 [-0.069, 0.028] | passes | yes |

The tenth round's engine on the same answers and in the same blind lists (`fair_before.json`):

| | the engine of the tenth round | the engine of this round | people |
|---|---|---|---|
| U1 | +0.103 [0.076, 0.130] | +0.138 [0.071, 0.181] | |
| U2 | 0.380 [0.292, 0.462] | 0.502 [0.276, 0.681] | |
| U3 | +0.065 [0.054, 0.079] | +0.094 [0.059, 0.129] | |
| U4 likeness of what crowd and people say | 0.486 | 0.596 | |
| the crowd's list, more than the popular one | +0.047 [0.006, 0.087] | +0.093 [0.053, 0.134] | |
| U5, all marked cells | +0.162 [0.078, 0.241] | +0.136 [0.068, 0.213] | |
| U5, the two new objects | -0.112 [-0.125, -0.101] | -0.238 [-0.277, -0.211] | |
| O1, one after another and at people's places | +0.0065, +0.0058 | +0.0062, +0.0064 | +0.0084 |
| O2, one after another and at people's places | +0.0239, +0.0206 | +0.0235, +0.0204 | +0.0212 |
| B1 | 0.755 [0.683, 0.828] | 0.793 [0.743, 0.843] | |
| B2 more original, in people's spreads | +0.91 [0.72, 1.09] | +1.01 [0.81, 1.19] | 0 |
| B2 works and more original than people's mean | 0.68 [0.60, 0.76] | 0.64 [0.54, 0.73] | 0.415 [0.36, 0.465] |

**The crowd knows more of an object than before. The thinker is no better than before.** What was changed was meant for U2, and
there it is 0.12 more on the same answers. Of what the thinker says more works for the 25 objects, by 0.038 [-0.020, 0.098], which
chance could give as well. By people's marks its ideas are not more original than before, and against people's answers a few less
of them are both.

In the list of B1 the things most often said of any object work in 0.695 of the cases and the first ideas of simulated people in
0.702.

By who wrote the lists, without a mark. Bold is outside people's interval.

| | people | crowd, one after another | crowd, at people's places |
|---|---|---|---|
| O1, ten English objects of the tenth round, 1,140 lists | +0.0164 [0.0071, 0.0271] | +0.0129 | +0.0103 |
| O1, five Chinese ones, 439 lists | +0.0059 [-0.0036, 0.0154] | **+0.0196** | +0.0150 |
| O1, hanger, 211 lists | +0.0096 [-0.0022, 0.0212] | +0.0172 | +0.0119 |
| O1, can, 476 lists | +0.0025 [0.0000, 0.0051] | +0.0013 | +0.0018 |
| O2, ten English objects of the tenth round, 981 lists | +0.0318 [0.0246, 0.0391] | +0.0262 | **+0.0227** |
| O2, five Chinese ones, 330 lists | -0.0010 [-0.0221, 0.0137] | **+0.0289** | **+0.0252** |
| O2, hanger, 161 lists | +0.0099 [-0.0072, 0.0277] | +0.0173 | +0.0151 |
| O2, can, 440 lists | +0.0185 [0.0118, 0.0251] | +0.0169 | +0.0160 |

What the numbers do not say:

- **U2 is met by a hair.** It is 0.48 for the frisbee, 0.68 for bubble wrap, 0.68 for the hanger and 0.14 for the Polish
  children's can. The four differ so much that the interval reaches from 0.28 to 0.68.
- **It hangs on the draw of the simulated people as well.** They are a thousand, drawn by chance and always the same. I asked
  ten other thousands afterwards. They give U2 from 0.457 to 0.576, 0.528 on the average, and eight of the ten reach 0.50. The
  same done with the tenth's engine on the tenth's answers gives 0.491 to 0.529, 0.509 on the average, and eight of ten as well.
  So neither that miss, by 0.013, nor this pass, by 0.002, is sharper than the draw. Both stay as they were read. The difference
  between the engines does not hang on it. With ten such thousands the tenth's engine has 0.322 to 0.401 on the answers of this
  round, and the two never meet.
- **A part of the low can is the reading.** The Polish words are named through ConceptNet, and that gives mug, flowerpot and
  receptacle where the crowd says cup, planter and container. Taken for one word each, the can has 0.42 for 0.14 and U2 would be
  0.56. The rest is that children of seven to eleven make a car, a castle, a telephone or a rocket out of a can, and the crowd
  does not. This was found after the reading.
- **For a frisbee and for bubble wrap the thinker's ideas are marked lower than what people named is on the average.** U5 asks
  for all marked cells, and so it is met, but for these two objects alone it would be missed. The zero is the mean over all the
  different things, 487 for the frisbee and 397 for bubble wrap. Two thirds of them were said once or twice, and what is rare is
  marked high. So the zero lies 0.50 and 0.37 spreads above the mean answer, and against that the thinker has +0.29 and +0.10.
  It is no excuse for the hat. The thinker offers it for a frisbee, 134 of 4,012 answers say it, only the plate is said more
  often, and the judges marked it among the lowest. The memory did not know that people think of it so easily.
- **O1 and O2 are met by the mixture of all lists**, as in the tenth round. The ten English objects and the five Chinese ones
  have been read before for what people do. New are the hanger and the can, and for these two the crowd is inside in both ways.
- **Twenty of twenty is a sum over rounds.** Fifteen were asked now. Five were asked in the ninth round, and what the engine
  says there is the same to the last digit. This was the sixth try after a miss. Each engine was made with the misses of the one
  before in view, and with every try a pass by luck gets likelier, too.

**Added after two reviews of rounds seven to eleven, on 2026-12-26.** Nothing above is changed. Three things of this record must
not be read without what follows.

- **U5 is met by the criterion of this round and missed by that of the seventh, eighth and ninth.** There the estimate alone had to
  be above 0 on the answers that were new in the round. The tenth round put in their place all answers that nobody had read when
  the thinker was first made, with the reason that the thinker had stayed the same. In the tenth this made no difference: the five
  new sets alone had +0.42. In the eleventh the thinker had changed, its judges had been learned again, the nine older sets had
  been read with it, and the table above gave what came out, +0.277. The two new sets had to pull that below 0 by themselves, with
  27 ideas against 46. They have -0.238. So the condition asked much less than it had before. By the older rule this round meets
  14 of 15, and it is 19 of 20.
- **U2 is an even chance.** Forty other thousands of simulated people on the same answers give 0.511 on the average, from 0.460 to
  0.570, and 23 of them reach 0.50 (`python bench/creative_fair.py --part draws`, `runs/creative/fair_eleventh_draws.json`). Forty
  that the reviewer drew give 0.506, and 20 reach it. The ten I had asked first, of which eight did, were a lucky ten.
- **Not all fifteen were asked of new answers.** The sentence "None of these answers had been read in any round" is true of the
  four sets of this round. U1, U2, U3, S1 and S2 rest on these alone. O1 and O2 take 14 of their 16 objects from the tenth round,
  S3 and S4 all but two of 139 from the rounds before, B2 the answers of the tenth. B1, B4, K1 and K2 need none.

Asked afterwards, without a mark (`--part scale`, `runs/creative/fair_eleventh_scale.json`): U5 over all marked cells is +0.22
[0.12, 0.32] for the Chinese answers and +0.04 [-0.04, 0.15] for those of the eight other languages. A person's answer lies 0.18
below the zero on the average, so the thinker's ideas stand 0.39 [0.32, 0.48] above that.

## Twelfth reading: what people find useful

Written before people's marks for use on the objects to confirm on were held against anything the engine says, except where it
says so. The engine is that of commit cffcb31, the one of the eleventh round. Nothing in it was changed for this reading.

**Why.** An idea is creative when it is new and does its job. How new the thinker's ideas are had been asked of people's marks.
Whether they do their job only the two raters had said, and both are language models. They taught the engine's judge, too. The
report said that this was never tested on people. It could have been. Most of the marked answers at hand carry two marks of
people, one for how original they are and one for how useful, and the second had lain unused since the seventh round. I saw that
only after the reviews of the eleventh. So it is asked now. No criterion that was missed is asked again by this, and the twenty
results stay as they are.

**The data** (`bench/creative_useful.py`). The answers are those of the seventh, eighth, tenth and eleventh round, from the same
files. Things are the different things that the answers name.

| | answers marked for use | of them name a thing | things | whose marks |
|---|---|---|---|---|
| looked at first: a brick, a fork, a paperclip, a towel, in Dutch | 3,376; 1,339; 2,701; 1,294 | 1,874; 506; 967; 564 | 375; 186; 252; 192 | two raters, 1 to 5, or 0 for what is no use at all |
| a brick, a paperclip, in English | 3,312; 3,337 | 2,016; 1,329 | 410; 326 | one rater, 0 to 5 |
| to confirm on: a belt, a book, a can, a stick, in Dutch | 227; 256; 2,897; 274 | 97; 126; 1,608; 120 | 57; 67; 377; 80 | two raters, as above |
| a balloon, a bottle, a chopstick, a credit card, tape, in Chinese | 1,291; 1,579; 1,370; 1,187; 1,248 | 465; 728; 528; 433; 380 | 241; 297; 284; 202; 239 | five raters, 1 to 5; 3 stands for "it can be used this way" |
| bubble wrap, a frisbee, in English | 2,499; 4,012 | 1,588; 2,978 | 396; 487 | two judges, 1 for "not at all useful, effective, implementable" to 7 |

Where the Dutch files have no mark for use a 0 had been read. Now it is no mark, and neither is a 9, since the scale ends at 5.
Among the 8,718 Dutch answers to the first four objects that is eight.

**What had been seen.**

- *Of the first four objects everything.* How the measures are made was chosen on them.
- *Of the eleven others the answers, and how original people found them.* They were read in rounds seven, ten and eleven, and how
  original the thinker's own ideas for them are is known from U5. The engines after the seventh round were made with that in view.
  So the half that asks for originality is not fresh. The half that asks for use is.
- *Of their marks for use* how many there are and the lowest and the highest, nothing else. The only time that such marks had been
  held against anything was the seventh round, with 24 answers about a brick and a paperclip. Both belong to the first four. While
  I looked up how the Chinese raters were asked, I came upon the five examples that this study gives a language model for the
  balloon, one for every mark. One of the reviewers had printed some two dozen ideas for the frisbee with all their marks, to see
  that the files are read right.
- *No raters on the eleven.* I had meant to ask as well whether people find useful what the two raters say works. Of 81 things
  that both had marked the raters had turned down two. That is too few to compare, so it is shown for the first four only.
- *Of three objects the judge had learned the raters' marks*, belt, stick and tape. Marks of people for use it never learned.

**What counts as a good answer.** It is useful and original at once: its mean mark for use is at the middle of the scale or above,
3 or 4, and it is more original than the mean answer to the object. An answer that both raters gave no use has no mark for
originality. It counts, and it is not good. What a thing is worth to people is the share of good answers among those that name it.

This is what the thinker is built to look for. An idea must work, and of those that do it says the newest first. There is another
way to count: more useful than the mean answer and more original than it. That asks for more, because people find useful what is
common. On the first four objects the two marks go against each other, with correlations from -0.63 to -0.12. I tried both ways on
these four, and by the second the thinker does less well there. It is reported beside the first, without a mark.

**What the first four objects show**, six sets of answers. With four objects the intervals are narrower than they should be.

| | |
|---|---|
| the engine's chance that an idea works, with how useful people find the things: correlation within an object, mean over objects | +0.310 [0.284, 0.364]; for things named three times or more +0.361 |
| simpler judges in its place: how often people name a thing; how near it is to the object in meaning; how common the word is | +0.197; +0.088; -0.105 |
| share of good ones: a person's answer; the things people named, each counted once | 0.373; 0.423 |
| what the thinker picks from these things | 0.649 |
| what it picks when it does not ask whether an idea works; when it does not notice how new it is | 0.382; 0.474 |
| its own ideas, those that somebody had, too: 30 of 120 | +0.261 [0.229, 0.328] above the things people named, +0.320 above a person's answer |
| the same by the second way to count: its picks; its own ideas | +0.116 [0.037, 0.207]; -0.012 [-0.141, 0.029] |
| its own ideas against a person's answer, in spreads: use; originality | -0.32 [-0.59, -0.09]; +0.73 [0.57, 1.27] |
| things that the raters say work against those they say do not, 202 things: how much more useful to people, in spreads | +0.80 [0.09, 1.10]; brick +0.87 and +1.31, fork +0.63, paperclip -0.07 and +0.17 |

So the ideas are less useful to people than what they say themselves, more original by more than that, and more often good at once.

**What is asked, what counts as a pass and what is expected.** All intervals are drawn over objects, as in the rounds before.

| | pass | first four objects | expected, and how likely a pass is |
|---|---|---|---|
| W1 the engine's chance that an idea works goes with how useful people find it: correlation over the things named for an object, mean over the objects | interval above 0 | +0.310 | +0.25, 0.97 |
| W2 the thinker is given all things that people named for an object, each as easy to come by as the others, and says up to twenty by its usual rules. These are more often good than all things named, than what it says without asking whether an idea works, and than what it says without noticing how new it is | three intervals above 0 | +0.226; +0.267; +0.175 | +0.15; +0.20; +0.10; all three 0.80 |
| W3 of its own first twenty ideas those that somebody had, too, are more often good than what people named, each thing counted once | interval above 0 | +0.261 | +0.12, 0.60 |

For W3 people had 69 of the 220 ideas, for ten of the eleven objects. With marks drawn by chance the interval is some 0.17 wide.
So a difference half as large as the one on the first four can be seen, and that is why the interval is asked for and not the
estimate alone. That all three are met I put at 0.5.

The whole reading was run on marks drawn by chance first. It got through, and W1 was -0.013, W2 -0.022, -0.031 and -0.030, W3
-0.014.

**What a miss would mean.** For W1: the judge has learned a taste of language models that people do not share, and B1, B2 and B4
say nothing about people. For W2: the two questions the thinker asks of an idea, or one of them, are not those that make an idea
good to people. For W3: what comes to its own mind is no better than what comes to people's.

**What it cannot show.** The 151 ideas that nobody had stay without a mark of people. They may be newer and less useful.

Reported without a mark: the simpler judges; W1 without belt, stick and tape; use and originality by themselves; the second way to
count; a person's answer in place of the things named; every object by itself.

**Measured, read once** (`runs/creative/useful.json`). One of the three criteria is met. W2 and W3 are missed.

| | pass | measured | | as expected? |
|---|---|---|---|---|
| W1 | above 0 | +0.092 [0.027, 0.161]; without belt, stick and tape +0.109 [0.033, 0.191] | passes | much less, 0.25 was expected |
| W2 | three above 0 | above all things named +0.070 [0.002, 0.141]; above what it says without asking whether an idea works +0.027 [-0.098, 0.147]; above what it says without noticing how new it is +0.070 [-0.012, 0.167] | **missed**, one of the three is met | less of all three |
| W3 | above 0 | +0.014 [-0.110, 0.148] (69 ideas for 10 objects); above a person's answer +0.050 [-0.077, 0.171] | **missed** | less, 0.12 was expected |

- **What the engine holds for a good use is hardly what people find useful.** How often a thing is named tells more of it, +0.194
  [0.145, 0.240]. On the first four objects the engine was ahead of that. By object it goes from -0.11 for tape to +0.31 for a can.
- *Shares of good answers:* a person's 0.393, the things people named 0.440, what the thinker picks from these 0.510, without
  asking whether an idea works 0.483, without noticing how new it is 0.439.
- *Against a person's answer* its own ideas are less useful, by 0.37 spreads [0.86 less, 0.00], and more original, by 0.50 [0.28,
  0.87]. By the second way to count its picks have +0.008 [-0.052, 0.072] and its own ideas -0.022 [-0.135, 0.077].

**What was wrong**, looked up after the reading. Of the 248 things that were named for five of the seventeen sets of answers or
more, those that people find least useful are in good part what one puts on, hangs up or lights: a hat, a shoe, a costume, a
dress, a headband, a lamp, a candle, a lampshade. People mark them 0.9 to 1.3 spreads below the mean answer. The judge gives a
hat 0.78, a costume 0.83, a lampshade 0.84 and a headband 0.86. What holds, opens, stops or rolls something is found useful. The
raters that the judge learned from had been asked whether the object would do as the thing, and bubble wrap would do as a dress.
People had been asked how useful that is. No line of the engine asks this. Of eleven ideas of the thinker for bubble wrap that
people had, too, a necklace, a dress, a handbag and a flower among them, none is good to them.
(The fourteenth round tested this explanation. It holds for some kinds of things, such as what one puts on. Marks for the people's
question would mend nothing on the whole.)

So the results on works, B1, B2 and B4, are results on what two language models think would do. That people find these ideas
useful does not follow.

**What came of mending it.** Nothing. I tried to teach the engine what people find useful, on marks that had been read, always for an
object whose marks nothing was learned from. The engine stays as it was, and W2 and W3 stay missed.

- *The judge.* What the engine holds for a good use goes with people's marks by 0.162 over all fifteen objects, how often people
  name a thing by 0.187. A judge that learns from people's marks for the fourteen other objects gets to 0.233 in the best of 15
  forms. Marks with an open licence are there for seven objects. From these alone it gets to 0.204.
- *What the thinker picks* from what people named is good in 0.545 of the cases. With a value learned from the marks for all other
  objects that was 0.596 in the best of 16 forms, from the marks with an open licence 0.535. Only these could be used. When the
  whole thinker weighed how original an idea is against its learned use, in 24 ways, its picks were good less often in every one,
  by 0.008 to 0.090.
- *More web text* would not help much. How often texts say that the object served as the thing goes with people's marks by 0.154.
  With half of these texts it was 0.143, with a quarter 0.136.
- *What things are like*, 36 properties learned from what people list for concepts, told the judge nothing it did not know.
- *More marks of people* for use, for other objects and free to use, I did not find in 48 searches of Zenodo, Hugging Face and GitHub.

## Thirteenth reading: would simulated people pass for one more group of people

Written before any mark of the two studies to confirm on was held against what the engine says, except where it says so. The engine
is the same as before, that of commit cffcb31.

**Why.** All criteria so far ask for one thing at a time. This one asks the plainest question there is. Many groups of people were
given the same objects. Put 300 simulated people among them: do they stand out? One group of people differs from the next, too. So
the question is not whether simulated people are the same as people but whether they are farther off than one more group would be.
It asks whether they are like people, not whether they are better, and it mends neither W2 nor W3.

**How** (`bench/creative_alike.py`). A brick, a fork, a paperclip and a towel were given to people in many studies. Where the
answers of one study were marked for use and for originality, these marks tell of what all the other groups said, too: a thing is
worth what the marked answers that name it are worth. So groups are compared by marks none of them got. Each simulated person names
as many things as one of the people of the marked study did. The five measures of a group are

- *useful* and *original*: the mean marks of what it named, where somebody of the marked study had named it, too;
- *good*: the share of that which is both at once, as in the twelfth reading;
- *known*: the share of all it named that somebody of the marked study had named, too;
- *known and good*: the two together. What nobody there had named counts as not good, for every group alike.

Each group is held against the mean of the other groups, object by object, and simulated people against the mean of all groups. How
far apart the groups of people are tells within which range 95 of 100 further groups would lie. No two groups share people, and a
group counts for an object when it named 100 things or more.

**The data.** The marks are those of two Dutch studies of one laboratory, by two raters each (Stevenson 2020): 3,423 answers about a
brick, 4,179 about a fork, 1,491 about a paperclip and 1,003 about a towel in one, 848 about a brick and 754 about a paperclip in the
other. The groups are the five Dutch studies of that laboratory and six that wrote in English: those of Nath 2024, the students of
Dumas and Dunbar 2016, workers of Prolific, the people a language model was compared with in Stevenson 2022, professional actors, and
those who stood beside the actors. Two to eight of these groups said enough about an object to be held against one another.

**What had been seen.**

- *The answers of all groups.* They had been read in the rounds before.
- *Of the marks of these two studies* how original the first rater found the answers was used in the eighth round, for whether later
  ideas are more original. The large collection of the fourth round holds a part of the same Dutch answers with their marks for
  originality. So P2 is only partly fresh. Of their marks for use I know how many there are, no more.
- *"Known" needs no mark, and I have seen it*, when I ran the whole reading on marks drawn by chance to see that it gets through.
  Simulated people are out of the range: 0.151 below the mean of the groups, where one more group of people would be within 0.098.
  The lowest group is 0.061 below. So **P4 is missed before the reading begins**, and so is the question as a whole.
- *I had it otherwise first.* With four more groups, who wrote in German, Italian, Polish and Spanish, the range was 0.141 and
  simulated people, then 0.117 below, were inside. These answers are read through dictionaries, which find less. That makes groups
  look farther apart than they are, so I took them out, knowing that it turns this pass into a miss. After that I also left out
  answers that name the object itself, a clip for the paperclip, which had counted against people.

**What the marks that had been read show**, those of three other Dutch studies and of the English one, eight groups. Each number is
the distance from the mean of the groups.

| | one more group of people, 95% | lowest and highest group | simulated people | what people make of anything | the 300 commonest things |
|---|---|---|---|---|---|
| useful, in spreads | ±0.239 | -0.155, +0.187 | +0.023 | -0.505 | -0.644 |
| original, in spreads | ±0.345 | -0.206, +0.203 | +0.025 | +0.544 | +0.280 |
| good | ±0.156 | -0.104, +0.087 | -0.013 | +0.136 | -0.070 |
| known | ±0.115 | -0.067, +0.069 | **-0.124** | -0.117 | -0.540 |
| known and good | ±0.095 | -0.043, +0.056 | -0.068 | -0.008 | -0.266 |

The last two columns are lists made without a thought of the object. They show what the measures are worth. "Good" lets both of them
pass and tells nothing. "Known and good" lets one of them pass.

**What is asked, what counts as a pass and what is expected.** A pass is a distance within the range for one more group of people. It
counts only where at least one of the two thoughtless lists is outside.

| | pass | expected |
|---|---|---|
| P1 useful | within the range | passes, 0.93 |
| P2 original | within the range | passes, 0.93 |
| P3 good | within the range | within it, 0.9, but it will not count, 0.7 |
| P4 known | within the range | missed, seen before |
| P5 known and good | within the range | passes, 0.55 |

Simulated people pass for one more group of people when all five are met. That is out of reach already.

**Why P4 is missed**, looked up before the reading. Simulated people repeat each other about as often as people do: the chance that
two ideas are the same is 0.016 for the brick, 0.024 for the fork, 0.030 for the paperclip and 0.018 for the towel, and in the groups
of people 0.015 to 0.040, 0.015 to 0.030, 0.019 to 0.032 and 0.016. So their choice is not too loose. They choose in part other
things: a robot, a flag and a swing for the brick, a dagger for the fork, a napkin, a costume and a mask for the towel. It would not
help if they knew what people turn other objects into when they are asked for uses. With that list, taken from people's answers to
all other objects, the share of their ideas that people had, too, went from 0.682 to 0.698 over 53 objects. What they lack is what
people know of this one object.

**What a miss would mean.** For P1 or P2: what comes to the mind of simulated people is of another kind than what comes to people's.
For P5: they bring fewer ideas that others know and find good, because they know less or because they judge worse.

**What it cannot show.** The four objects are those the engine was looked at most. With seven or eight groups only a large difference
is out of the range: for "known and good" about a third of what people reach. What nobody of the marked study named has no mark.

Reported without a mark: whether simulated people lie between the lowest and the highest group; every object by itself; simulated
people without each of the four stages; the thinker's first twenty; what the twelfth reading asked, by the marks of these two studies.

**Measured, read once** (`runs/creative/alike.json`). Two of the five measures are met, two do not count, and "known" is missed, as
it was known to be. Simulated people do not pass for one more group of people.

| | one more group of people, 95% | lowest and highest group | simulated people | what people make of anything | the 300 commonest things | |
|---|---|---|---|---|---|---|
| P1 useful, in spreads | ±0.416 | -0.351, +0.223 | +0.135 | -0.367 | -0.573 | passes |
| P2 original, in spreads | ±0.556 | -0.473, +0.241 | +0.077 | +0.555 | +0.202 | within the range, **does not count**: both lists are, too |
| P3 good | ±0.310 | -0.262, +0.153 | +0.040 | +0.044 | -0.100 | within the range, does not count, as expected |
| P4 known | ±0.098 | -0.059, +0.056 | -0.155 | -0.141 | -0.624 | **missed**, seen before |
| P5 known and good | ±0.244 | -0.194, +0.139 | -0.053 | -0.038 | -0.352 | passes |

- **The two passes weigh little.** By these marks the groups of people are farther apart than by those that had been read, one of
  them most of all (bp2017). So the ranges are nearly twice as wide. In all four measures in which simulated people are within them
  the list of what people make of anything is, too. It is the same for every object, the twenty things that people named most for the
  22 objects that were read first. Only "known" turns it down, and "known" turns down simulated people as well. I had called it a
  list made without a thought of the object. That is not quite so, because the brick, the fork and the paperclip are among the 22.
- *Between the lowest and the highest group*, which asks for more and was to be reported without a mark, simulated people are in four
  of the five, in all but "known". The list of what people make of anything is in two, and so are the commonest things.
- *What they lack is known now.* 62 of 100 things that simulated people name had been named by somebody of the marked study, and 78 of
  100 that other groups name. What the two have in common is as useful and as original to people as what people name.
- *Without a stage.* "Known" falls from -0.155 to -0.187 when one way of searching is left and to -0.195 without the judge. It rises
  to -0.113 without the value and to -0.119 without the switch. So search and judge make simulated people more like people. That they
  look for what is original and turn away from what was said makes them less so.
- *The thinker's first twenty* are less useful than what groups of people name, by 0.364, and more original, by 0.555.

*What the twelfth reading asked*, by the marks of these two studies, for the four objects the engine was looked at most:

| | twelfth reading, four objects, marks that had been read | the marks of these two studies |
|---|---|---|
| the engine's chance that an idea works goes with people's marks for use | +0.310 [0.284, 0.364] | +0.364 [0.321, 0.380] |
| the thinker's picks are good more often than all things named | +0.226 | +0.152 [0.085, 0.272] |
| than what it says without asking whether an idea works | +0.267 | +0.132 [0.054, 0.204] |
| than what it says without noticing how new it is | +0.175 | -0.030 [-0.092, 0.024] |
| its own ideas that somebody had are good more often than what people named | +0.261 [0.229, 0.328] | +0.075 [-0.170, 0.176], 24 ideas |

So even for these four the last two do not hold by the marks of others. That noticing what is new makes the thinker's ideas better
in the eyes of people is not shown by any marks that had not been read before.

**Tried after the reading, on answers that had been read.** Does the engine weigh what it knows badly, or does it not know enough? I
let a choice model learn from people's answers what they name for an object, over all 8,864 things, always for objects it had not
seen. It had 16 cues from the memory, what people make of the other objects and what they make of those most like it. Over 53 objects
with 300 answers or more it does no better than the engine: the share of what is said that both have in common is 0.324, and 0.350 for
the engine. The two mixed reach 0.357. So better weights would not close the gap. What is missing is knowledge of the single object,
and I found no open source for it that is not one of the tests. The engine stays as it is.

*And the thinker's habit of saying the same things*, on all marks read by now. It says a chandelier for 15 of 25 objects. What suits
anything counts for less already, by 0.15 of how easily anything does as it. With 0.30, 0.45 and 0.60 its first eight ideas repeat
less: 0.71, 0.77 and 0.83 of them are different ones, for 0.62 now. But people mark what it says then lower. Above any thing people
named it is by +0.094, +0.051 and -0.003, for +0.136 now, and of what people named it picks good things in 0.522, 0.494 and 0.470 of the
cases, for 0.567. People find a chandelier original for every object, because each of them is asked about that one object. So this is
left as it is, too.

## Fourteenth round: a small language model as teacher, as rater and as one who takes the test

Nothing here was asked of answers or marks that nobody had read. So nothing of it is a criterion, and none of the results above
changes. What I expected and the rules by which the engine would have been changed were written down before measuring, but in my
notes and not in this file.

**Why.** The twelfth reading missed two of its three criteria, and I gave as the reason that the raters had been asked something
else than the people: whether the object would do as the thing, and not how useful that is. That was a guess. If it is right,
marks for the people's question would mend the judge. People's own marks that may be used are too few. A small open language model
gives as many as one likes, for any question, and it runs on this machine: Gemma 4 E4B, a file of 5.2 GB under the Apache licence.
The engine would only have learned from its marks. It still asks no language model when it runs.

**How** (`bench/creative_model.py`, `runs/creative/model_gemma-4-E4B_q4_0-it.json`). The model reads the question, the object and
the idea, and how strongly it expects each possible answer to come next is its mark. It never says anything aloud and nothing
hangs on chance. Where it takes the test itself every word is drawn as likely as it expects it.

**1. The question matters for some kinds of things and not on the whole.** Over the 4,116 things that people named for the fifteen
objects of the twelfth reading, agreement with their marks for use within an object:

| | agreement |
|---|---|
| the engine's judge | +0.169 [0.087, 0.234] |
| the model, asked how useful | +0.235 [0.181, 0.288] |
| the model, in the raters' words | +0.234 [0.165, 0.292] |
| how often people name it | +0.195 [0.149, 0.238] |
| how near the two are in meaning | +0.059 [-0.005, 0.127] |

Asked how useful an idea is and asked in the raters' words the model goes with people's marks equally far (I had expected 0.30 for
the first). So the reason that I gave for the twelfth reading does not carry. A part of it is left. 248 things were named in five
of the sets of answers or more. Over these, whatever the object, the engine's judge does not go with people at all, +0.03. Asked
how useful the model does, +0.45, in the raters' words less, +0.19. What one puts on people mark 0.30 spreads below the other
things. The engine puts it 0.81 above them, and the model does so, too, in the raters' words, +0.44, but not when it is asked how
useful, -0.49.

**2. Would marks for the people's question mend the thinker?** The model's own marks took the judge's place, for all 6,930 pairs
that 300 simulated people weigh for the fifteen objects. A judge that learns from its marks can hardly do better.

| the judge | in common with people | of what people named its picks are good | its own ideas are good more often than what people named | "known", within ±0.100 |
|---|---|---|---|---|
| the engine | 0.492 | 0.559 [0.468, 0.636] | +0.089 [-0.033, 0.198] | -0.135 |
| engine and model, raters' words | 0.501 | 0.566 | +0.083 [-0.023, 0.185] | -0.138 |
| engine and model, how useful | 0.498 | 0.556 | +0.113 [-0.014, 0.230] | -0.133 |
| the model alone, raters' words | 0.494 | 0.531 | +0.148 [0.031, 0.278] | -0.180 |
| the model alone, how useful | 0.500 | 0.516 | -0.018 [-0.175, 0.127] | -0.202 |

The rule was: the engine is taught the people's question only if picks rise by 0.03 or more, its own ideas lie above 0 by their
interval, and neither what they have in common with people nor "known" gets worse by more than 0.01. No line does all of that.

**3. Teaching the judge in the raters' words.** The model said of 32,000 pairs whether the object would do as the thing, 40 things
for each of 800 objects that no test and no rater had had. A judge of the engine's kind, the eight clues and the table of which
side of the object goes with which side of the thing, learned from these marks. What it says became a ninth clue beside the marks
of the two raters. The rule was: the engine changes only if the new judge agrees more with its teacher on objects it was not
taught, more with the two raters on the last blind list, more with people's marks for use, and if what the thinker picks from what
people named is not good less often.

| | the engine | taught by 400 objects | by 600 |
|---|---|---|---|
| agreement with the teacher on objects it was not taught | 0.59 to 0.62 | 0.72 by 300 objects | 0.73 by 700 |
| with the two raters on the last blind list; on the thinker's own lines there | 0.51; 0.28 | | 0.53; 0.29 to 0.32 |
| with people's marks for use, fifteen objects | 0.169 | 0.178 | 0.178 |
| of what people named the thinker's picks are good | 0.559 | 0.568 | 0.557 |
| its own ideas are good more often than what people named | +0.089 [-0.033, 0.198] | +0.113 [-0.007, 0.219] | +0.108 [0.003, 0.209] |
| people mark its ideas higher than any thing people named, all marked cells (U5) | +0.136 [0.068, 0.213] | | +0.173 [0.097, 0.256] |
| simulated people in common with people as a part of what half of them have, 18 objects of the last two rounds (U2) | 0.539 | | 0.538 |
| the same, 43 objects read before | 0.659 | | 0.635 |
| the share of what simulated people name that others had named, off the mean of the groups, of ±0.100 | -0.135 | | -0.132 |

The first three rise, two of them hardly. The fourth sways with the number of objects, and so do all the others. More marks do not
help: with 100 objects the judge agrees with its teacher by 0.70, with 700 by 0.73, and with the two raters no more with 700 than
with 50. By this rule the engine stayed as it was.

**4. Do its ideas work? Two raters that taught it nothing say so less often.** That the thinker's uses work is the word of two
larger language models, and it had learned from their marks. So I asked Gemma, and Ministral 3 8B of another house, in the same
words about the last blind list (B1 of the eleventh round, 508 lines, 25 objects; they read the bare name of each thing, the two
larger raters now and then "use it as a hat"; `runs/creative/rerated_unasked_again.json`):

| works | the two larger raters | Gemma | Ministral |
|---|---|---|---|
| the thinker | 0.79 [0.74, 0.84] | 0.37 [0.28, 0.47] | 0.27 [0.20, 0.35] |
| the engine before | 0.76 | 0.38 | 0.33 |
| the fixed list | 0.70 [0.61, 0.78] | 0.49 [0.37, 0.60] | 0.52 [0.40, 0.64] |
| simulated people | 0.70 [0.60, 0.81] | 0.44 [0.33, 0.55] | 0.47 [0.35, 0.58] |
| the thinker minus the fixed list | +0.10 [0.01, 0.19] | -0.12 [-0.28, 0.03] | **-0.25 [-0.37, -0.13]** |
| the thinker minus simulated people | +0.09 [-0.02, 0.20] | -0.07 [-0.18, 0.04] | **-0.20 [-0.33, -0.07]** |

The small ones are not simply worse raters. Over 285 things that the two larger raters and people have both marked, nine objects,
the two larger go with people's marks for use by 0.23, Gemma by 0.34 and Ministral by 0.29. And on the lines that hold people's
own answers (B2 of the eleventh round, ten objects, and of the ninth, four; `rerated_actors.json`, `rerated_left.json`) they do
not say that the ideas work as often as people's:

| | the two larger raters | Gemma | Ministral |
|---|---|---|---|
| eleventh round, works: the thinker, people | 0.73, 0.72 | 0.52, 0.68 | 0.17, 0.58 |
| works and is more original than people's mean | 0.64, 0.41 | 0.45, 0.34 | 0.14, 0.30 |
| ninth round, works: the thinker, people | 0.91, 0.91 | 0.64, 0.89 | 0.33, 0.74 |
| works and is more original than people's mean | 0.68, 0.44 | 0.49, 0.40 | 0.23, 0.32 |

**So B1 and the second half of B2 hold for the two raters whose marks the judge had learned, and not for others.** They were asked
of these two, and they stay passed as they were written. What they were to show, that the thinker's uses work, they do not show.

**5. Why.** The thinker says the most original of what the judge holds for likely enough to work, 0.75 or more. So what it says
lies just above that line, where the judge errs most, and it errs as its teachers do. A judge taught by Gemma as well (600
objects) raises the share in Ministral's eyes, who taught nothing, from 0.27 to 0.35, by +0.075 [0.01, 0.14]. Asking for more
raises it much further (`runs/creative/strict.json`, made once by code that is not in the repository):

| how sure the thinker has to be | 0.75 | 0.80 | 0.85 | 0.90 | 0.95 |
|---|---|---|---|---|---|
| Ministral says it works, the engine's judge | 0.27 | 0.39 | 0.49 | 0.59 | 0.73 |
| Ministral says it works, the judge taught by Gemma as well | 0.35 | 0.39 | 0.53 | 0.61 | 0.74 |
| how original it is by the engine's own estimate, in spreads, the engine's judge | +0.50 | +0.42 | +0.33 | +0.23 | +0.07 |
| people mark its ideas higher than any thing people named (U5): the engine's judge | +0.136 [0.068, 0.213] | +0.079 [0.012, 0.154] | +0.060 [-0.012, 0.128] | | |
| the same, taught by Gemma as well | +0.173 [0.097, 0.256] | +0.107 [0.031, 0.193] | +0.070 [-0.009, 0.148] | +0.031 [-0.037, 0.103] | |
| its own ideas are good more often than what people named: the engine's judge | +0.089 [-0.033, 0.198] | +0.088 [0.018, 0.153] | +0.076 [-0.015, 0.157] | | |
| the same, taught by Gemma as well | +0.108 [0.003, 0.209] | +0.127 [0.020, 0.224] | +0.137 [0.045, 0.214] | +0.101 [0.014, 0.191] | |

More of Gemma in the judge does not help: when its student makes up 0.3, 0.5, 0.7 or all of the judge, Ministral's share is 0.28,
0.26, 0.22 and 0.13. The two larger raters had been asked about what the engines themselves came up with, Gemma about things of
all kinds, and where the judge errs is among what the thinker comes up with.

**6. The model takes the test itself.** It stood for 200 people and wrote as many uses as people do for the four objects of the
thirteenth reading. It and simulated people are held against groups of people as there, by all marks:

| off the mean of groups of people | one more group of people, 95% | simulated people | the small language model |
|---|---|---|---|
| useful, in spreads | ±0.317 | +0.060 | +0.204 |
| original, in spreads | ±0.425 | +0.042 | +0.087 |
| good | ±0.214 | +0.005 | +0.046 |
| known | ±0.100 | -0.135 | -0.222 |
| known and good | ±0.157 | -0.063 | -0.087 |
| known, when every word of an answer may name the thing | ±0.080 | -0.061 | -0.010 |
| in common with people, as a part of what half of them have (U2) | | 0.63 | 0.34 |

By the first five lines the engine is nearer to people than the model in every one. That is not the whole of it. The bench reads
the last word of an answer, and the model writes "garden border" and "zipper pull". When every word may name the thing the model
is nearer in "known". I saw this after the first reading, so both are given. What they have in common with people does not hang on
it, 0.35 by every word: the model says the same few things again and again. Two of its answers to an object name the same thing
1.7 to 2.1 times as often as two of simulated people do. These are the four objects that the engine was looked at most, and it is
one model and one wording.

*Does it know better what comes to people's minds?* What people named is told from what else simulated people weigh by 0.68 when
the model is asked whether somebody among a hundred people would name it, and by 0.72 from how many simulated people say it. For
what one answer in 200 or more names it is 0.77 and 0.83. Mixed half and half their lists have 0.64 in common with people, for
0.63. So its lists would teach the memory nothing, and none were taken in.

## Fifteenth round: a judge of use that four raters taught, asked of raters that taught it nothing

Written before any of the new raters was asked anything. The engine is that of commit 9c990d6, the bench that of the commit that
holds this text.

**Why.** The fourteenth round found that the thinker's uses work in the eyes of the two raters whose marks its judge had learned
and not in the eyes of two others. So the claim that its uses work was open. Whoever picks the best out of hundreds by a judge
picks the judge's mistakes, too, and the thinker says what lies just above the line where the judge errs most. Two things can be
done about it, and that round had tried both on the last blind list: let more raters teach the judge, and ask it to be surer.

**What changes in the engine.** All of it is for uses. Of 1,200 questions for likenesses, 480 to the thinker and 720 to simulated
people, none has another answer. The word that goes with three others, ten words apart and first words take no part in it.

| | before | now | why this |
|---|---|---|---|
| who taught the judge of use | two larger language models, 4,086 marks for 215 objects | they, and Gemma 4 E4B and Ministral 3 8B, 25,137 marks each for 580 other objects (`brain/data/creative/rated_more.tsv`) | what the judge finds good has to be what several raters find good and not the taste of two |
| what these were asked about | | for 500 objects what the thinker itself would say at five degrees of strictness and what six simulated people would, for 80 things of all kinds | marks for things of all kinds alone teach little about the ideas the thinker picks (fourteenth round) |
| how the marks come together | one regression | one regression over all marks. The larger raters set how often the judge says yes. A mark of the small ones, the mean of the two, counts a quarter, and how often they say yes is their own | so the scale on which simulated people were made stays what it was. With more weight the judge agrees less with the larger raters and no better with one that taught nothing |
| how sure the thinker has to be | 0.75 | 0.80 | the highest at which U5 keeps its interval above 0 on the answers read |

No object of these 580 has people's answers in any test, none was rated before, and none is in the lists below. What the small
models said is on the scale of their own middle and spread: Gemma says yes to 0.58 of all it was asked and Ministral to 0.06, and
which of the two is right nobody can say.

**What was seen while choosing**, all of it on lists and answers read before.

*Raters who had taught nothing.* The thinker's first eight ideas for the 25 objects of the last blind list, each small model asked
of a judge that only the other one had taught beside the two larger ones (with 250 of the 580 objects):

| share of its ideas that work, how sure it has to be | 0.75 | 0.80 | 0.85 |
|---|---|---|---|
| Ministral says so, the judge before | 0.27 | 0.39 | 0.49 |
| Ministral says so, the judge taught by Gemma as well | 0.40 | 0.52 | 0.63 |
| Gemma says so, the judge before | 0.37 | 0.42 | 0.52 |
| Gemma says so, the judge taught by Ministral as well | 0.42 | 0.50 | 0.62 |

The fixed list has 0.52 and 0.49 there, and what simulated people say 0.46 and 0.44.

*Objects that nobody had taught about*, 250 of them, by the two that had taught the judge on 250 others, each at its own middle:
of the ideas of the thinker before 0.41 and 0.45 work, of those at 0.80 with the judge they had taught 0.66 and 0.65, of simulated
people's 0.52 and 0.50.

*People's marks*, read before:

| | the engine before | the new one |
|---|---|---|
| the judge goes with how useful people find things, 15 objects | 0.169 [0.087, 0.234] | 0.183 [0.116, 0.245] |
| the thinker's own ideas that people had are good more often than what people named, 14 objects | +0.089 [-0.033, 0.198] | +0.098 [0.002, 0.191] |
| what it picks from people's is good | 0.559 | 0.545 |
| U5 on all marked cells | +0.136 [0.068, 0.213] | +0.102 [0.027, 0.180] |

*What it costs.* With the marks of the two larger raters for the last blind list the new judge agrees by 0.486, the one before by
0.508, on the thinkers' own lines by 0.33 for 0.36. And what the thinker says is less original by its own estimate, as it was at a
higher strictness in the fourteenth round.

**Who is asked.** Three small open language models of three other houses: Qwen3 8B (Alibaba), Granite 4.2 8B (IBM) and OLMo 3 7B
Instruct (Allen Institute for AI), all under the Apache licence. None of them taught anything here and none was asked before. They
get the words that the raters of the fourteenth round got, one idea at a time, and how strongly they expect a yes is their mark.

- *Which of them count.* Each is first asked about sixty of the things that people named, in every one of the seventeen sets of
  answers of the twelfth reading (fifteen objects). One whose marks do not go with people's marks for use within an object, by an
  interval above 0, does not count. What the engine gives for the same things stands beside it.
- *How a yes is read.* One that says yes to less than 0.15 or more than 0.85 of the lines of a list does not tell them apart by
  its yes. It is read at its own middle: an idea works when it is surer of it than of half of the lines.
- The mean of those that count decides. What each says by itself is reported beside it. If none counts, nothing is decided and the
  engine goes back to what it was.

**The lists.**

- *Seventy objects nobody had rated an idea for* (`unmet`): every solid thing that one handles, of one word, of which the engine
  was told no use by people and has read at least thirty in texts, and that was in no test. For each the thinker's first eight
  ideas, the first eight of the engine before, eight things of the fixed list and eight ideas of simulated people, mixed and
  without a sign of where they come from.
- *Eleven objects with people's own answers* (`both`), those of the lists of the ninth and the eleventh round. The first ten ideas
  of both engines and forty answers of people each, drawn anew. How original an idea is, is told by the published judge that was
  trained on people's marks, as it was there.

| | asked | met when | guess |
|---|---|---|---|
| N1 | the thinker's ideas work more often than those of the engine before | the difference is above 0 by its interval | +0.16, 0.96 |
| N2 | they work as often as what is on everybody's lips, the fixed list | the difference is 0 or more | +0.02, 0.6 |
| N3 | they work as often as what simulated people say | the difference is 0 or more | +0.06, 0.85 |
| N4 | they work and are more original than people's mean answer more often than people's own answers | the difference is above 0 by its interval | +0.08, 0.45 |

The last number of a guess is how likely I hold it that the criterion is met.

*Beside them, no criterion.* Whether they work as often as people's own answers: I expect that they do not, -0.10. The teachers'
own marks of the same lists, which show how much of a gain is the teachers' own.

**What must not break.** The yardsticks of the rounds before are measured again with the new engine on the answers read before.
That tests nothing. It shows whether the change broke something. B1, B2 and B4 were marks of the two larger raters for the ideas
of the engine before, and these two are not asked again: N1 to N4 stand in their place. L1 to L4 and B3 are about likenesses,
which are the same. The change stays in the engine only if N1 is met and none of the other yardsticks is missed that was met
before. Otherwise the engine goes back to the memory and the strictness of the eleventh round. If N2, N3 or N4 is missed, it is
written down as missed. After that nothing the engine says is changed any more in this work.

(Later: this rule was given up for the sixteenth round, see there. The four that were missed since the eleventh round stay missed.)

**What I know of these already.** They were measured with the engine of 9c990d6 before this was written
(`runs/creative/again.json`), each on the same answers as in the eleventh round:

| | pass mark | the engine before | the new one |
|---|---|---|---|
| U1 names more of what people say for its object than for others | above 0 | +0.138 [0.071, 0.181] | +0.154 [0.119, 0.183] |
| U2 in common with people, as a part of what half of them have | 0.50 | 0.502 [0.276, 0.681] | 0.565 [0.448, 0.690] |
| U3 beside the popular alone | above 0 | +0.094 [0.059, 0.129] | +0.103 [0.078, 0.128] |
| U5 own ideas more original than what people named, all marked cells | above 0 | +0.136 [0.068, 0.213] | +0.102 [0.027, 0.180] |
| U5 the eleven cells that were new in the eleventh round | estimate above 0 | +0.086 | +0.040 |
| S1, S2, S3, S4 what is lost without search, judge, value, switching | above 0 | 0.300, 0.079, 0.016, 0.028 | 0.298, 0.058, 0.020, 0.033 |
| K1 ideas left, distance left, originality lost | 0.66 to 0.81, above 0.98, below 0.02 | 0.761, 0.996, 0.008 | 0.757, 0.996, 0.006 |
| K2 ideas left, distance left | 0.97 to 1.03, below 1 | 0.985, 0.990 | 0.982, 0.984 |
| O1 later ideas more original, in both forms | in people's interval [0.0038, 0.0206] | +0.0062, +0.0064 | +0.0053, +0.0053 |
| O2 neighbours more alike, in both forms | in people's interval [0.0141, 0.0285] | +0.0235, +0.0204 | +0.0240, +0.0214 |

The intervals of S1 to S4 and of O1 and O2 are above 0. So all twelve that can be measured without raters and can have changed are
met by the new engine as by the one before, and of the condition above only N1 is open. Over all 61 objects whose answers were
read, what it has in common with people is 0.608 for 0.620 before. Of the two readings after the eleventh round none of the eight
verdicts changes on the same answers. The judge goes with people's marks for use by +0.114 for +0.092 there, what it picks from
people's answers is good more often than a person's answer by +0.098 for +0.117, and "known" lies farther below people, -0.182 for
-0.155.

*Two slips in this passage, corrected after the reading.* It said fifteen instead of twelve. Fifteen were asked in the eleventh
round, and three of these, B1, B2 and B4, were marks of raters. And the eleven cells of U5 in the table are those that nobody had
read when the thinker got its shape. Only two of them were new in the eleventh round, and these two give -0.15 with the new
engine, -0.24 with the one before.

**The chance it prints** (`될 확률`) stays as it is while the lists are made. After the reading it is set to what those that count
say of the thinker's ideas on the mean. That is a matter of what the number means and no criterion.

**A fault of the bench, found at the reading and written down before anything was read.** All three raters count: over 1,005 things
that people had named, their marks go with people's for use by 0.180 [0.090, 0.270] (Qwen3), 0.188 [0.122, 0.258] (Granite) and 0.183
[0.115, 0.244] (OLMo), the engine's judge by 0.183 [0.104, 0.253] (`runs/creative/raters.json`). Qwen3 says yes to 0.94 and 0.91 of the
lines of the two lists. So it has to be read at its own middle, as the rule says. But the bench had cut off its odds at 12, and it was
surer than that of more than half of the lines. So none of them lay above its middle, and it seemed to say yes to nothing. I noticed
when the reading stopped at a step that cannot be worked out for a rater who says the same of every line. Up to then I had seen what
one of the teachers says of the sources, and of the three only how often each says yes to all lines together.

Qwen3 gets the same lines once more, and its odds are no longer cut off. That gives nobody a second chance. A model's mark hangs on
its file and on the line and on nothing else, and that the two sets of marks are the same up to the cut is checked. For the other two
nothing changes, because they are read by their yes.

*What that check showed, before the reading.* In the list of eleven objects the two sets of marks are the same to the last digit,
up to the cut. In the list of seventy they are the same but for twelve lines, all of the first object that was asked, the
accordion. These differ by 0.44 on the mean and by 1.4 at most. What the model read before changes how its sums are rounded, and
this model answers to that. Sixty lines asked each by itself differ from the same lines in the list by 0.47 on the mean, where the
odds have a spread of 10. So "on nothing else" was a little too strong. All twelve lie far below the middle both times, and no yes
changes.

**Measured, read once** (`runs/creative/rating_unmet.json`, `rating_both.json`). Three of the four criteria are met. N4 is missed:
its interval ends 0.002 below 0.

| | met when | measured | | as expected? |
|---|---|---|---|---|
| N1 more works than of the engine before | above 0 by its interval | +0.159 [0.129, 0.190] (0.43 of 547 ideas, 0.27 of 558, 70 objects) | passes | yes |
| N2 as much works as of the fixed list | 0 or more | +0.046 [-0.003, 0.097] (0.38 of 560) | passes | a little better, +0.02 was expected |
| N3 as much works as of what simulated people say | 0 or more | +0.035 [-0.012, 0.083] (0.39 of 527) | passes | a little less, +0.06 was expected |
| N4 more works and is more original than people's mean than of people's own answers | above 0 by its interval | +0.056 [-0.002, 0.114] (0.35 of 110 ideas, 0.30 of 440 answers, 11 objects) | **missed** | less, +0.08 was expected |

N1 is met and no other yardstick broke, so the new judge stays in the engine. Nothing the engine says is changed any more.

(Later: it was changed again in the sixteenth round.)

By rater (`rerated_unmet.json`, `rerated_both.json`). The mean of the three that had taught nothing decides. The two teachers are
no criterion:

| | the three | Qwen3 | Granite | OLMo | Gemma, taught | Ministral, taught |
|---|---|---|---|---|---|---|
| works, 70 objects: the thinker | 0.43 | 0.60 | 0.39 | 0.29 | 0.66 | 0.50 |
| the engine before | 0.27 | 0.42 | 0.24 | 0.15 | 0.39 | 0.29 |
| the fixed list | 0.38 | 0.54 | 0.31 | 0.30 | 0.47 | 0.44 |
| simulated people | 0.39 | 0.49 | 0.36 | 0.33 | 0.53 | 0.41 |
| the thinker minus the engine before | +0.16 [0.13, 0.19] | +0.19 [0.14, 0.23] | +0.15 [0.12, 0.18] | +0.14 [0.09, 0.19] | +0.26 [0.21, 0.31] | +0.22 [0.17, 0.27] |
| minus the fixed list | +0.046 [-0.003, 0.097] | +0.06 [-0.001, 0.13] | +0.08 [0.02, 0.14] | -0.01 [-0.07, 0.06] | +0.19 [0.13, 0.25] | +0.06 [-0.01, 0.13] |
| minus simulated people | +0.035 [-0.012, 0.083] | +0.12 [0.05, 0.18] | +0.03 [-0.02, 0.07] | -0.04 [-0.10, 0.03] | +0.13 [0.07, 0.19] | +0.09 [0.03, 0.16] |
| works, 11 objects: the thinker | 0.38 | 0.45 | 0.47 | 0.21 | 0.67 | 0.36 |
| the engine before | 0.26 | 0.31 | 0.33 | 0.15 | 0.51 | 0.15 |
| people's own answers | 0.58 | 0.54 | 0.61 | 0.59 | 0.77 | 0.63 |
| the thinker minus people | -0.20 [-0.25, -0.15] | -0.08 [-0.20, 0.02] | -0.14 [-0.22, -0.04] | -0.38 [-0.43, -0.32] | -0.10 [-0.17, -0.01] | -0.27 [-0.36, -0.17] |
| works and more original, the thinker minus people | +0.056 [-0.002, 0.114] | +0.12 [0.04, 0.21] | +0.13 [0.04, 0.24] | -0.08 [-0.13, -0.02] | +0.21 [0.13, 0.29] | +0.04 [-0.05, 0.14] |

What the numbers say, and what they do not:

- **The gain is not just the taste of the teachers.** Every one of the three finds that more of the thinker's ideas work than
  of the engine before, by 0.14 to 0.19. The two that taught the judge find 0.26 and 0.22. So about a third of what a teacher sees
  is its own taste.
- **It cost no originality.** On the eleven objects the published judge gives the thinker +1.10 and the engine before +1.08, in
  spreads above people's mean. More of its ideas work, by 0.12 [0.07, 0.17], and more are both, by 0.13 [0.09, 0.18]. This was
  worked out after the reading.
- **N2 and N3 ask whether it falls behind, and it does not.** They do not show that it is ahead: both intervals reach just below
  0, and OLMo puts it behind both. The engine before was behind both, by 0.11 and 0.12.
- **N4 is missed.** Two of the three put the thinker ahead of people by an interval above 0 and OLMo puts it behind by one. The
  mean of the three does not settle it.
- **People's own answers work more often**, by 0.20, where I had expected 0.10. The rounds before had said that the thinker's uses
  work as often as people's. That was the word of two raters who had taught the judge. By raters who had not it was never so, and
  it is not so now.
- *It hangs on whom one asks.* The three agree with each other by 0.40 on what works. Each of them goes with people's marks for
  use as far as the engine's own judge does, by 0.18, and none goes far.

**The chance it prints** is now the judge's lowered by 2.1 in odds, for 0.4 before. The judge is sure of what the thinker says to
0.85 on the mean, and 0.43 of it works. By how sure it is, the four quarters of the 547 ideas are printed as 0.34, 0.38, 0.43 and
0.56, and 0.36, 0.39, 0.46 and 0.50 of them work. For what simulated people say 1.9 would fit. The order that the judge gives goes
with the three raters by 0.74 for the things of the fixed list (rank correlation), by 0.65 for what simulated people say and by
0.19 for what the thinker picked, where the judge is sure of everything.

## Sixteenth round: uses as good as people's, eight more kinds of answers, drawings and tunes

Written before any of the questions below was read and before any of the raters was asked. The engine is that of commit 1ed6ba6,
the bench that of the commit that holds this text.

**Why.** Two things stood open. The first is depth: of what the thinker says for an object fewer things work than of what people
say (0.38 for 0.58 on eleven objects), and four criteria since the eleventh round were missed, W2, W3, P4 and N4. The second is
breadth. Fifteen rounds were about five tasks, new uses, likenesses, the word that goes with three others, words far apart and
first words. Nobody would call that all of creativity. The test most used for it, Torrance's, asks people to ask, to guess
causes, to guess what would follow, to make a product better, to find unusual uses and unusual questions, to suppose something
that cannot be, and to make pictures out of given lines. Of all this the engine could do one thing.

**A rule is given up.** The fifteenth round ended with the words "After that nothing the engine says is changed any more in this
work". That was to keep me from changing it until some test is passed by luck. It is changed here again. What stands against
luck now is this. Every criterion is asked once. The engine has never been put the questions for the sentences, the beginnings
of the drawings and the bars for the tunes, but for two slips that are told below. None of the raters that count was ever asked
about the objects for the uses, and these raters taught the engine nothing. The judges of the drawings and of the tunes were at
hand while I chose, so what is new there are the questions and people's answers to them. What was missed stays missed. Where a
question is asked anew in a milder form it says so.

**What the engine can do now.** Everything goes the one way of `think`: search, judge, value, switch.

| | the question | how it is answered | in Torrance's test |
|---|---|---|---|
| `so` | things that are huge, soft, loud | 6 frames: the thing itself, somebody's, a part of it, made of or full of others, an idea or a feeling | |
| `next` | "It started raining and …" | 26 frames: who comes, what falls out, what it turned into, what is found, swapped, dreamt or not allowed | |
| `whatif` | no more sleep; half as much light; cats that can talk; a moon of cheese | 103 frames: what nobody does any more, who is out of work, what is used instead, sold, hoarded, forgotten, painted from memory | guessing consequences, just suppose |
| `ask` | questions about a pencil | 16 frames: who, how, how many, is it alive, would it float in soup | asking, unusual questions |
| `why` | the stars go out one by one | 75 frames: what brings such things about, whose trick, wish, bet, trade or spell it is, whom one likes and what for | guessing causes |
| `improve` | a better umbrella; less litter in the parks | 83 frames: made of, folded into, crossed with, for whom, and for a purpose how it is served, what does the like elsewhere, what is trained, dressed up or bewitched for it, what could bring people to do it themselves, and what sets others to look for a way | product improvement |
| `story` | a story with three given words | 9 plots | |
| `poem` | a poem about a theme | 7 forms, six with rhymes and a haiku | |
| `draw` | a picture out of given lines | 305 things from doodles of people, laid onto the lines and pulled along them | picture completion, picture construction, lines and circles |
| `tune` | how a tune goes on after its first bar | thirteen ways of making a second bar out of the first | |

- *The frames are by hand* (source: design): "a … was …ing my …", "nobody would … any more". What fills them, who does what with
  what, what hangs on what, what belongs where, comes from the memory. The engine makes no sentence of its own beyond them.
- *What texts tell of deeds and causes* is new in the memory: who does what to what out of web text (`deeds.tsv`, C4), what
  brings what about (`causes.tsv`, CauseNet), how words end when they are said (`sounds.tsv`, the CMU dictionary), doodles
  (`doodles.tsv`, Quick, Draw!), and which note follows which in three tune books of 1782 to 1903 (`tunes.tsv`).
- *Two things that are said are alike* when their words are near in meaning. What was in the question does not count for that,
  or every answer about litter would be like every other. Two that share four fifths of their words are the same. What wears an
  answer down is every like one that was said, not the likest alone, and so does one said in the same frame. A second answer in
  the same frame also has to make more sense than the first had to, by a seventh (source: design). Before that ten answers to a
  purpose came in eight frames, three of them robots of one kind or another, now in nine or ten. On answers whose marks were
  known this cost no sense over all kinds, and two answers are less alike for it.
- *A purpose is said plainly* before it goes into a sentence, by a list of fourteen wordings: to "reduce the risk of" something
  is to prevent it. And a design does not only say again what is wanted. Texts tell what is done to a thing, and of that what
  serves the purpose is taken by lists (source: design): fires are smothered, snow is melted, burglars are chased to have fewer
  burglaries, what is to be clean is scrubbed, whoever is to be helped is guided. Of the first 58 purposes of my own 45 have
  such a deed.
- *How a purpose is served* I wrote down looking at those 58 only: the lists say that who is to be warm is heated, and that who
  guards, shields or hides something protects it. For a purpose they do not know the deeds of the like elsewhere are asked, and
  there the engine knows less.
- *Some things people have to do themselves.* Nobody else can save their money, read their books or become a blood donor for
  them. A robot that does it makes little sense. So a purpose is also read for who is to do what: "increase the number of blood
  donors" is for people to become blood donors. Twenty-seven frames say what could bring them to it, a game in which one earns
  points, an escape room, a song, a contest between schools, a cartoon about a vampire who becomes an organ donor (source:
  design).
- *Ten frames would serve any purpose there is.* They set others to look for a way or spread what is known: a contest in which
  children invent machines, a robot that tries out a new way every day, fortune cookies with tips, a lottery whose winners get
  to choose how (source: design). The judges take them for nearly every purpose. So they would be the answer to every question,
  and they say little about the purpose itself. Therefore only four of the ten come to mind for a purpose, by chance, and the
  reading tells how many of the answers were of this kind.
- `question` takes any of these in one's own words, in Korean or English, and finds the kind by the ways of asking.

**How the sentences came about.** The makers were built on cues of my own (`tools/learn_frames.py` lists them, 20 to 62 for a
kind and 6 to 26 more) and on the questions of the building part. Some 770 frames were tried. 325 are in use, the plots and the
forms of poems among them. The others were dropped because small language models found too little sense in what they gave.
16,487 phrases were marked for sense: all of them by Gemma 4 E4B, Phi-4-mini and SmolLM3 3B, and about 9,300 by Ministral 3 8B.
7,288 were marked for originality, by Gemma, Ministral and Ocsai 2. Among them are the engine's own answers to the second set of
cues. What is learned is how much three things speak for either, each judge having a start of its own: the clues of a phrase,
its frame (`frames.tsv`) and what its words mean (`tastes.tsv`). For cues it never saw that tells sense by 0.43 on the mean over
kinds and judges (0.25 to 0.75) and originality by 0.53 (-0.28 to 0.84) (r).

- *What the words mean* came in last. The meaning of a word is a point in 300 directions. Every direction has a weight, and a
  phrase gets the mean over its words, without those of grammar and those of the question. With the three teachers of then that
  brought most for how it goes on (from 0.37 to 0.47 for sense) and for what is original in an explanation (from 0.35 to 0.48).
  Twelve more clues from the words alone were tried, how concrete, how long, how much alike they are and the like. They brought
  next to nothing.
- *Where a yes begins.* Phi says yes to nearly everything, Gemma to nearly every story and poem. There a yes counts only from
  the mark on that tells people's own answers best from spoilt ones, the same rule by which the raters are read below. These
  marks were found on the building part. Ministral cannot tell the two apart in "how it goes on" and in poems and does not teach
  these. This is all that people's answers have to do with the weights.
- *A strict judge.* Before they taught anything, Phi and SmolLM3 were each asked in the place of a rater, on answers to the
  building part. Phi put the engine about where Gemma had put it. SmolLM3 did not:

  | makes sense, thinker minus people | so | how it goes on | what if | questions | why | designs | stories | poems |
  |---|---|---|---|---|---|---|---|---|
  | Phi, untaught | +0.06 | -0.30 | -0.16 | +0.08 | -0.05 | -0.27 | +0.07 | -0.02 |
  | SmolLM3, untaught | -0.09 | -0.41 | -0.38 | -0.15 | -0.44 | -0.60 | -0.23 | -0.02 |

  So a judge can be strict and have a point. What it turned down in designs only said again what was wanted ("a genie in a
  locket who saves energy"). In the round before OLMo had been that kind of rater. Therefore about 150 more frames were tried
  with SmolLM3, Phi and Gemma on cues of my own. Of those that did no worse with SmolLM3 than what was there 17 came in. The
  others of them said the same again in other words (a curse, a magic wand, magic dust) or nothing (people would get used to
  it). Designs got their *how*, and SmolLM3 marked all practice phrases, too. It teaches now, and nobody untaught is left to
  rehearse with. What can be done is to leave one of the four out and ask that one. The table under *The sentences* below shows
  what came out for three of them.
- *What an answer is worth.* Nothing if it makes no sense, half if it does and is no more original than what people say on the
  mean, all if it is more original as well: sure × (1 + original) / 2. Until the last day of this work the engine counted as
  original what was more so than its own other phrases. That is not what is asked below. Now it is measured by what people say
  on the mean, and for that people's answers to the building part were marked by the same judges, 80 to 160 for a kind. It
  turned out that nine of ten of the engine's phrases are above people's mean anyway in every kind but things that are so (0.54
  by Ocsai 2) and what if (0.85). There sense decides, not originality.
- *How sure it has to be.* No longer one number for a kind. The thinker takes the strictest bar at which it still has as many
  answers as are wanted, and never one below even odds (source: design). It was compared on 24 cues of my own with one number
  for a kind, with a bar on sense alone, with one on being good, and with choosing all answers at once without ways. Choosing
  without ways lost most sense, the others lay close together. Therefore the lists below ask for ten answers and no longer for
  twenty: who may keep the best ten of what they thought of is compared with all that people said. For uses the same is done
  with what a use is worth, see below.
- *Purposes like those of the test.* With a strict judge the engine's designs for the building part did far worse than those for
  my own purposes. Mine were things to be done with one's hands, clearing snow and cleaning a lake. The test asks for less
  traffic, more recycling, fewer accidents. So 19 purposes of that kind of my own were added to the practice, and the
  twenty-seven frames above came out of what the old ones lacked there: of 52 tried 27 were taken, by what Gemma, Phi and
  SmolLM3 said of them. It was not enough. For purposes such as fewer accidents SmolLM3 still took one design in five, whatever
  robot, genie or drone was to bring it about. 55 frames that would serve any purpose were tried on 43 purposes of my own, and
  ten of them were taken.
- *What kind of purpose it is.* A genie who helps somebody up the stairs passes for an answer. A genie who dissolves the traffic
  of a city does not. So which frame makes sense depends on what is wanted, and every phrase for a purpose now carries whether
  somebody is to be helped and where the purpose lies in the ten directions of meaning in which the purposes of practice differ
  most. With some purposes and one of the four models left out at once, the ten best phrases for a purpose make sense to it in
  0.84 of cases instead of 0.83 (SmolLM3 0.71 for 0.68, Phi 0.81 for 0.80, Gemma 0.92 for 0.90, Ministral 0.93 for 0.91). That
  is little, and the same way for all four. In the other kinds of answers it brought nothing and was left out.
- *What would explain anything.* Six of ten reasons for a riddle were of one kind: a wizard has put a spell on it, has mixed up
  two spells, is practicing. Sixteen frames of that kind fit whatever is odd. As with the purposes four of them come to mind for
  one riddle now, by chance. For the building part the answers make sense as often as before to the three models that were left
  out of the teaching in turn.
- *The questions of the building part were practiced on in the end.* Until then all marks were for phrases about cues of my own.
  For eight purposes of the building part SmolLM3 finds sense in 0.34 of the phrases that name the whole purpose, for my own in
  0.58. So the test's purposes are harder than mine, and 1,159 phrases about the questions of the building part were marked and
  learned from like the others. The rehearsal below was made after that, so it flatters the engine a little. With one of the
  eight purposes left out the other seven help next to nothing with it (0.79 for 0.78), so nobody should expect much of this. I
  had also read these eight purposes and some of people's answers to them when I thought up the last frames, and the engine's
  own answers to them beside SmolLM3's yes and no. Two faults that I saw there were mended: beasts were said to have soft
  feathers that have none, and somebody had saved a dog from something harmless. The ten frames for any purpose, the kind of
  purpose and the higher bar for a second answer in the same frame came out of what I saw there, too.
- *Some frames that came in late* were not marked for originality any more. How original they are is told by their clues and
  their words alone.
- *Which frame comes first* is drawn by lot for every question, the same for the same question. Until shortly before this was
  written it was the alphabet, and whoever asked for three answers always got the same three frames.

*What was known of the test, and what was done about it.*

- The collection was split into a building part and a part to be read once when it came in. The split (`bench/cr_kinds.py`) was
  committed with the first state of the makers, 83c3e34, and is the same since. The names of the questions to be read were known
  while the frames were written. Their answers were not, and nobody has read them here.
- The engine was never run on them, with two exceptions. The poem command was tried on eight themes to see whether the articles
  come out right, and two of the eight, childhood and joy, turned out to be among them. I had looked at two poems each. And the
  command that puts every question to one word was tried with the Korean word for a clock, which is one of the four things to
  ask about. I saw three questions about it. Nothing was changed for either.
- Five entries of the table of deeds by hand were about food, money, reading, writing and balance, which the questions to be
  read name. They were taken out before anything was learned.
- Practice cues that came near one of those questions were taken out or replaced. For the purposes, whose questions I do not
  know, a script told me only whether a cue shares a word with one of them and how near it comes in meaning. Of 69 checked that
  way 25 shared a word or came too near and were left out. Whoever sees which were left out can guess at some of the questions,
  and so could I. Nothing was built for what I guessed. Single words still occur in both, such as laugh, fly and school.
- One question of the building part, gravity cut in half, got its own entry in a table and was put among the practice cues. What
  is measured there says nothing about new questions.

**What it knows by heart.** People know from handling a brick what it does as. So for the 800 things that most texts say served
as something the engine has marks for just that (`tried.tsv`), from three small models that were asked twice
(`creative_stock.py`).

- *The first time* Gemma was asked about what the thinker of then would say or might say for each of them, and for the 345
  commonest also about what simulated people say. Ministral and SmolLM3 were asked about those the first said yes to. The first
  two had taught the judge of the fifteenth round. The third came in because it is the strictest and goes best with OLMo, the
  strictest of the three raters (r 0.61 on the lists of the fifteenth round, Gemma 0.52, Ministral 0.58; all three together
  0.63).
- *The second time* a judge that these marks had taught named for each object the forty things it was surest of. Only such were
  named as nobody had been asked about and as it thought more original than the mean answer. Gemma was asked about these, and
  the other two about what Gemma had clearly said yes to.
- In all these are 77,404 things, 31,869 of them marked by all three.

The three are put on one scale and their mean is brought to the scale of the judge: the odds with which the judge would have
guessed something that gets such marks on the mean. Every second object and a judge that these marks did not teach tell how. So
what is known and what is guessed can be held side by side, and no factor is needed any more that says how far a guess is to be
trusted. The judge itself is taught by the marks, too, each counting a quarter of a mark of the two larger models of the earlier
rounds. On lists read before, and with none of the objects of these lists among those it was taught by, it goes with the three
raters that taught nothing by 0.58 instead of 0.55 (r), and with people's own marks of use by 0.20 instead of 0.18 (15 objects).

The objects were chosen by a rule that does not look at any test. But I had looked where the objects of the tests stand before I
set the number to 800. 19 of the 24 below are among them by the same name. Two more, the light bulb and the paper clip, are
among them written as two words, and that is why what is known of a word now holds for its other spelling, too. The rule does
not find the barrel, the fence and the football, and they were left out. What people answered for the 24 objects was shown to
none of the three models. The two larger models of the earlier rounds had seen some of it among other lines. The judge learns
from what they marked, and 1,134 of their 4,086 marks are about 19 of these 24 objects. They are for ideas of earlier engines
and of the fixed list, and none is for a thing that only people had named.

**What a use is worth.** Until now a use had to be sure enough to work, and of those that were the one people would find most
original was said first. That is what the simulated people still do. They have a minute, and they guess at a glance. The thinker
has the time to try things out and to weigh. That creativity is a product of originality, use and surprise, and nothing where
one of them is missing, is how Simonton defines it, c = (1 - p) u (1 - v), where v is what was known of the use before
(10.3389/fpsyg.2021.721104). And the brain does value ideas by a balance of how original and how apt they are: what 38 people
liked was told best by (α original^δ + (1 - α) apt^δ)^(1/δ), with α 0.46 ± 0.04 and δ 0.44 ± 0.21 on the mean, and those with a
larger α and a smaller δ did better in tests of creativity (Moreno-Rodriguez et al. 2025, 10.1038/s42003-024-07427-4). When δ
goes to 0 this becomes a product of powers. So the two go together, and the thinker's formula is

> worth = original^(1/2) × (1 - beforehand)^(1/3) × sure^(1/6)

where *original* is the chance that people find the idea more original than what they say on the mean, *sure* the share of
people's own answers that are less sure to work, and *beforehand* the same as *sure* for an object one has not looked at. So how
original an idea is counts three times, how surprising it is that it works twice, and how sure it is to work once. How the three
are measured is mine, and so are these weights (source: design). They do not tell how much each of the three decides. How sure
an idea is runs from 0 to 1, how original only from about a half to nine tenths among those that come into question.

The thinker takes the strictest bar on this worth at which it still has as many ideas as are wanted, but says nothing that is
worth less than 0.54. That is the highest number at which it still found ten ideas for each of 59 practice objects. What is
alike wears down as always. Two pairs of numbers go into it, and `creative_stock.py people` measures both
(`runs/creative/stock.json`). The third factor needs no number of its own. The memory knows how sure the judge is of a thing on
the mean over objects, and anything does as a sculpture, a doorstop or a barrier.

- *How sure people's own answers are* the three models tell. They were shown 440 answers of people to eleven objects of the
  earlier rounds, mixed with the engine's and without a word on whose they are. On the scale of the judge these have the odds
  4.04 on the mean, and the share of them that is less sure rises with a steepness of 0.66.
- *How often people find an idea original* people tell. Of 2,331 things that they named for eight objects whose marks the judge
  had not learned from 0.61 are more original than the mean answer, for what the judge gives a 0 the odds are 0.52, and they
  rise by 1.14 with every point.

**Who is asked.** The same three small open models as in the fifteenth round, Qwen3 8B, Granite 4.2 8B and OLMo 3 7B Instruct.
They taught nothing here. What they had said of the lists of the earlier rounds was used for four things: to see how marks of
several raters are best put together, which small model to ask as the third about common objects, whether the marks for these
teach the judge something, and why the first rehearsal of the uses below went badly and which way of weighing them would do
better. All four are told where they belong. No number that the engine goes by was learned from them any more. One had been, in
the fifteenth round (by how much the judge overrates its own favourites), and it is gone. For the sentences, the drawings and
the tunes nothing was chosen with their help.

*Uses.* As before: each counts because its marks go with people's marks for use (`raters.json`), one that says yes to less than
0.15 or more than 0.85 of a list is read at its own middle, and the mean of the three decides.

*Answers in sentences.* Each is asked whether an answer makes sense as an answer to its question: one can tell what is meant,
and it has to do with what was asked. It may be made up, funny, magical or impossible.

- *Which of them count.* Among the answers are spoilt ones: answers that people gave to another question of the kind, and for
  stories and poems also such as are put together from pieces of several people's. A rater counts for a kind only if it says yes
  to people's own answers more often than to spoilt ones, by an interval above 0 over the questions.
- *How a yes is read.* One that says yes to less than 0.15 or more than 0.85 of all lines of a kind is read at the point that
  tells people's own answers from spoilt ones best.
- *How original* an answer is, is told twice. By Ocsai 2, a published judge that learned from people's marks. Its marks taught
  the engine what is original, though, and it may have seen the very answers of people that are used here, for its training data
  are of the same collection. And by those of the three that count: a rater counts for the originality of a kind only if its
  marks go with people's marks within the questions, by an interval above 0. A criterion is met only if both say so.
- An answer is *good* when it makes sense and is more original than the mean of people's own answers to the question.
- Where the engine says nothing to a question, or has no use for an object, that counts as if none of its answers were good.
- *How varied* answers are is told by the vectors of their words, the thinker's ten answers beside people's. That says nothing
  of the form of the sentences. There people are ahead by far, see below, and I ask no criterion about what I know to be so.
- *One question goes unread.* `improve` also makes a thing better, an umbrella or a chair, as Torrance's test asks. No open data
  at hand hold people's answers to that, so nothing here tells how good these answers are.

**The lists.**

- *Uses for twenty-four objects* (`creative_good.py`), all of those with people's answers at hand that no counting rater was
  asked about in earlier rounds. People's answers to them had been read in earlier rounds for other questions. For each the
  thinker's first twenty ideas, of which ten are held against people's answers, as many of the thinker of the fifteenth round,
  forty answers of people, every thing that people named, an idea each of twenty simulated people, and ten things of the fixed
  list. From the things that people named the thinker picks up to twenty, and as many without the judge and without the value.
  The raters get every line as it was said, and things are worded as people word theirs, mostly by the bare name, as in the
  earlier rounds. The judge of originality gets what is only the name of a thing the same way whoever said it, "use it as a
  doorstop". It marks the same idea lower when there is nothing but the name: 154 answers of people get 2.79 as they wrote them,
  their things 2.49 by name alone and 2.69 as "use it as a …". Against the engine, which says nothing but names, that was held
  in the earlier rounds. I tried the same for the raters. Phi then said yes to 0.85 of all lines and not to 0.64, and could no
  longer tell what the judge of use adds, so it was left as it was. Whatever has to do with originality is asked of the nineteen
  objects that Ocsai's authors and the engine's own judge of originality did not learn from.
- *Eight kinds of answers in sentences* (`creative_kinds.py`), the questions of MuCE that were set aside when the collection
  came in: five things that are so, four suppositions, four things to ask about, five beginnings, twelve purposes, four riddles,
  five times three words, and two themes for a poem, 41 in all. For each up to ten answers of the thinker, thirty of people, ten
  spoilt ones, and ten answers of the same makers without judge and value, that is, what comes to mind first.
- *Thirteen beginnings of drawings* (`creative_draw.py`), twelve pictures each.
- *Up to forty first bars* (`creative_tunes.py`), of which more below.

Everything is mixed and carries no sign of where it comes from.

**Tunes** (`creative_tunes.py`). A bar is given and a second one is asked for.

*What the engine does.* It knows which note comes after which, where in the bar, and how bars are divided, out of 3,799 pairs of
bars from the beginnings of the tunes in three old tune books (`tunes.tsv`). Thirteen ways of going on, chosen by hand, make
second bars: the same with another end, moved up or down, turned over, backwards, other notes in the same rhythm or in one like
it, coming home, a leap, half as fast, twice as fast, with ornaments, in another rhythm. Then as always: it judges whether a bar
belongs to the first by clues whose weights tell the books' own second bars from spoilt ones (0.85 of pairs), it values what is
little expected, and what it has said wears down what is like it.

*Whose tunes.* In March 2019 whoever opened a search page could write two bars, and Google gave them to everybody (Bach Doodle,
192 shards). Many people began with the same bar and went on each in their own way. A first bar that at least twenty people went
on from, none of these ways being the way of more than half of them, is a question, and what came after it are people's answers.
Up to forty such bars.

*Who judges.* No open data say how creative people find a tune, and I looked for them. The makers were asked how they liked what
the page had made of their tune, and that has nothing to do with how little their own second bar was to be expected (0.49, where
0.5 is chance). So the yardstick is weaker than those for words and drawings. Two judges say whether a second bar belongs to the
first, and how little it was to be expected, in bits a note. One learned from 136,647 tunes of other people that opened the
page, the other from 133,772 phrases of songs and dances. A bar belongs when the judge holds it for the one that came after
rather than for one from another tune. Neither knows the engine, and the engine learned from neither. Of people's own second
bars in the shards I built with they say so of 0.88 and 0.72, of second bars that people wrote after other bars of 0.39 and
0.29.

A second bar is *good* when it belongs to the first and is less to be expected than people's second bars are on the mean.

*What was seen while choosing*, on four shards (40 first bars, 1,215 answers of people):

| how sure it has to be | 0.5 | 0.6 | 0.7 |
|---|---|---|---|
| answers to a bar | 20.0 | 19.7 | 8.1 |
| belongs, minus people's, by the public | -0.083 [-0.148, -0.025] | -0.049 [-0.101, -0.002] | +0.016 [-0.039, 0.078] |
| by the songs | +0.039 [-0.035, 0.118] | +0.108 [0.037, 0.179] | +0.157 [0.090, 0.223] |
| good, minus people's, by the public | +0.095 [0.026, 0.164] | +0.109 [0.031, 0.192] | +0.119 [0.036, 0.213] |
| by the songs | +0.012 [-0.059, 0.083] | -0.048 [-0.111, 0.011] | +0.006 [-0.065, 0.076] |

0.7 was taken. The table was first made from the songs, until I saw that their terms are unclear, and then from tunes of the
public out of four other shards. With that one more of the second bars belonged by the public's judge (+0.09) and fewer by the
songs' (-0.20). The old books do well by both. What is read once are four shards that had not been fetched when this was
written, 00101 to 00104. Well-known bars will come again (the page offered two songs to begin with), other people's answers to
them will not.

**What was seen while choosing**, all of it on questions, answers and lists read before, or on cues of the engine's own.

*Several raters see more than one.* On the lists of the fifteenth round, how far the marks of the teachers go with the yes of
the three raters that taught nothing (r over all lines, and over the thinker's own):

| | the judge | Gemma asked for just that | Ministral | the mean of both | with the judge |
|---|---|---|---|---|---|
| all lines | 0.563 | 0.636 | 0.650 | 0.709 | 0.719 |
| what the thinker had said | 0.192 | 0.443 | 0.489 | 0.549 | 0.551 |

Of the thinker's ideas for eleven objects that both teachers put above their own middle 0.81 work in the eyes of the three, of
all 0.38. Of people's answers that is 0.82 and 0.58. So asking for each idea by itself, of two, is what the judge lacked.

*Uses: the first rehearsal went badly.* With the marks of the first asking and a fixed bar the engine named ten ideas for each
of the eleven objects of the fifteenth round. Phi-4-mini, which has taught nothing about uses, was asked in the place of the
raters. It found that 0.61 of these ideas work and 0.82 of people's answers (-0.21 [-0.28, -0.15]). The old yes of the three
raters on 604 lines about the same objects showed why. The marks of the three teachers tell it well (r 0.78 with the object left
out), and by them what had been asked about at first works with a chance of 0.38 on the mean, and only four things an object
have an even chance or better. The judge of then had picked them and had looked for the unusual. The bar was a place among these
things and not one among people's answers. And of all that passes a bar the most original was said first, which is mostly what
has just passed it.

*What was changed.* The judge that had learned from the first marks named new things. On 20 practice objects the ten it was
surest of had a chance of 0.50, the next ten 0.40, the last twenty of sixty 0.29, and so forty an object were asked about. And
the thinker weighs. Ways of doing that were compared on 60 practice objects, the chances told by the raters' old yes and by
people's marks for originality, with ten ideas each. (One of the 60 is an umbrella, and that is one of the 24 objects of the
reading. I found that out afterwards. It went into the means, I have not seen its ideas, and since then it is left out.)

| | works | how original, by the judge | works and is more original than people's mean answer |
|---|---|---|---|
| a fixed bar on working (0.89), the most original first | 0.45 | +0.26 | 0.31 |
| the strictest bar on working, the most original first | 0.55 | -0.08 | 0.34 |
| sure × (1 + original) / 2, the strictest bar on that | 0.52 | +0.20 | 0.35 |
| the chance of the raters' yes × original | 0.53 | +0.22 | 0.37 |
| the share of people's answers that are less sure × original | 0.53 | +0.21 | 0.36 |
| the same with that share squared | 0.56 | +0.08 | 0.36 |
| what people answered to the eleven objects | 0.58 | | 0.30 |

So a product was taken, and that was chosen with the raters' help. The numbers in it are not from them.

*The same for every object.* No rater can see that, for each is asked about one object at a time. With these two factors alone
the thinker said "sculpture" for 42 of the 60 practice objects, and of its first eight ideas for each 0.44 were different ones
over all objects. People do not mind: what they name for twelve objects and anything does as lies above the mean in their marks
at least as often as the rest (0.66 of 340 pairs, 0.60 of 2,359). With the third factor it is 18 objects and 0.50, and by the
numbers of the table it costs nothing (works 0.54, good 0.36). Where the factor was the chance that any object would do at all,
and not that it would do as well as what people say, 0.64 were different, but good fell to 0.31. So it was left at that.

*How much each of the three counts.* At first all three counted the same. Then an old yardstick was missed that asks for
originality alone, U5, on answers read before. People's marks of those ideas of the thinker that somebody had, too, lay 0.04
below those of a thing picked at random, where more than 0 is asked and the engine of the fifteenth round had 0.10. So other
weights were compared, about fifteen in all, on the eleven objects of the fifteenth round and on 59 practice objects, with what
the memory knows since the second asking. These are some of them:

| original : surprising : sure | works, 11 and 59 objects | how original, by the judge | works and is more original | different ones among the first eight, 59 objects | U5 |
|---|---|---|---|---|---|
| 1 : 1 : 1 | 0.68, 0.56 | +0.21, +0.12 | 0.46, 0.37 | 0.52 | -0.035 [-0.101, 0.039] |
| 2 : 1 : 1 | 0.66, 0.54 | +0.29, +0.26 | 0.46, 0.37 | 0.49 | +0.031 [-0.050, 0.122] |
| 2 : 2 : 1 | 0.64, 0.53 | +0.29, +0.25 | 0.45, 0.36 | 0.52 | +0.035 [-0.033, 0.111] |
| 3 : 1 : 1 | 0.65, 0.52 | +0.33, +0.36 | 0.46, 0.36 | 0.43 | +0.080 [0.009, 0.165] |
| 3 : 2 : 1, taken | 0.63, 0.50 | +0.35, +0.35 | 0.44, 0.35 | 0.47 | +0.077 [0.010, 0.153] |
| 4 : 2 : 1 | 0.61, 0.48 | +0.40, +0.42 | 0.44, 0.34 | 0.42 | +0.135 [0.062, 0.218] |
| what people answered to the eleven | 0.58 | 0 | 0.30 | | |

The first three columns of numbers are again what the raters' old yes and the judge of originality lead to expect. U5 rises with
how much originality counts, and ideas work less often. 3 : 2 : 1 is the mildest of these at which U5 lies above 0 with its
whole interval and no idea comes for every other object. On 70 objects of an old list 2 : 1 : 1 and 3 : 1 : 1 said "sculpture"
for 40, 3 : 2 : 1 says nothing for more than 15. So the weights were chosen on answers that had been read, and U5 in the last
table below says nothing new. Two of the 24 objects of the reading, the belt and the paper clip, are among the 139 of U5. Even
so it repeats itself more than before. On four old lists 0.64, 0.58, 0.40 and 0.75 of the first eight ideas are different ones
(25, 25, 70 and 11 objects), with the thinker of the fifteenth round it was 0.64, 0.68, 0.50 and 0.75.

*A minute is too short to try.* At first the simulated people, too, knew by heart what the thinker knows. Their list for one of
the four objects of U2, the can of the Polish children, got worse by it, and U2 fell to 0.48, where 0.50 is asked; with twenty
other crowds in their place 4 reached it. Now they guess, as they did in the fifteenth round, and it is 0.56 and 10 of 20. This,
too, was seen on answers read before.

*Uses: the second rehearsal went well.* The eleven objects of the fifteenth round once more, 3,081 lines, with Phi in the place
of the raters:

| | works | more original than people's mean by | works and is more original |
|---|---|---|---|
| the thinker's first ten | 0.86 [0.79, 0.92] | +0.42 [0.22, 0.60] | 0.65 [0.49, 0.79] |
| people's answers | 0.82 [0.77, 0.86] | 0 | 0.41 [0.34, 0.48] |
| simulated people | 0.81 | -0.05 | 0.35 |
| the fixed list | 0.75 | +0.22 | 0.43 |

The first difference is +0.04 [-0.06, 0.13], the last +0.24 [0.10, 0.36]. What it picks from all that people named is good in
0.69 of cases, all of it in 0.44, what it picks without the judge in 0.48 and without the value in 0.60 (by +0.24 [0.17, 0.32],
+0.21 [0.15, 0.28] and +0.09 [0.05, 0.14]). Of its own first twenty ideas somebody had had 0.46, and these are good more often
than what people named by +0.28 [0.18, 0.38]. So all four criteria below would be met. Three things speak against counting on
it. The weights were chosen on these very objects. Phi is mild, it says yes to 0.64 of all lines, and OLMo is not. And the other
fifty-nine practice objects give the thinker less to choose from than these eleven. One thing speaks for it. The thinker says
nothing but names, and people write sentences. Of people's answers that name just one thing Phi takes 0.80 as they were written
and 0.69 by the name of the thing.

*The sentences.* The 24 questions of the building part, ten answers to each. Every column is an engine that was taught by three
of the four small models only, and the one left out reads it (sense, thinker minus people):

| left out of the teaching, and asked | so | how it goes on | what if | questions | why | designs | stories | poems |
|---|---|---|---|---|---|---|---|---|
| SmolLM3 | -0.21 | -0.13 | -0.33 | +0.20 | -0.42 | -0.42 | -0.21 | +0.20 |
| Gemma | +0.04 | +0.16 | +0.18 | +0.15 | +0.11 | +0.01 | -0.10 | +0.23 |
| Phi | +0.12 | +0.02 | +0.07 | +0.08 | -0.01 | -0.06 | +0.07 | +0.13 |
| the mean | -0.02 | +0.02 | -0.03 | +0.14 | -0.11 | -0.16 | -0.08 | +0.19 |

So with a strict judge the thinker makes less sense than people, with a mild one more. What the three raters below will say lies
somewhere in between, I cannot tell where. Ministral is not in the table, because it cannot tell people's answers from spoilt
ones in two of the kinds. With all four as teachers there is nobody left to ask.

*How much alike two answers are.* In meaning as much as two of people's (0.01 [-0.01, 0.03] more, where 1 would be the same
answer). But the shorter of two answers shares 0.28 of its words with the other, and in people's answers 0.13. The engine has
its frames and people have none. Two answers in one frame, "a game in which children earn points whenever they …" and "a contest
between schools to …" beside the next contest, sound alike long before they mean the same. It is told to say few in the same
frame, and still whoever reads ten answers sees the frames.

*Few frames are sure.* Of the 256 frames of which five phrases or more were marked 51 give phrases that make sense to three of
the four models nine times out of ten. The thinker goes back to these again and again when it wants to be sure.

*The drawings.* How much is drawn beside the first thing and how sure one has to be were chosen on eight beginnings: three
companions and 0.5. The judge of originality learned from people's marks for these eight, for each from the other seven only,
and goes with people's marks by 0.52 [0.41, 0.60] within a beginning. By it 0.74 [0.65, 0.83] of people's drawings with about as
much ink lie below the engine's, and of the same strokes thrown about 0.45 [0.36, 0.54]. SigLIP finds what was meant among its
likeliest five in 0.72 [0.57, 0.85], in doodles of people drawn without given lines in 0.65, and in the engine's without the
given lines in 0.62.

*Tried without gain.* "Known" (P4) stands where it was. Of a hundred things that simulated people name 62 were named by somebody
of the marked study, of a group of people's 78. Gemma was asked how likely people are to name a thing for an object, and its
answer was put into how easily the thing comes to simulated people's mind. On four objects read before this lifts "known" from
-0.182 to -0.123, but only because simulated people then say the same things too often (two ideas the same in 0.045 of pairs, in
people 0.031 at most). With as much variety as before nothing is left of it (-0.185). So P4 stays missed and is not asked again.

**What is not covered.** Longer texts and longer pieces of music, harmony, dance, acting. Names for things and new words,
titles, two things joined for a goal, planning an experiment, what to do in a fix: the collection has people's answers to these,
too, some only in German or Italian, and the engine has no maker for them. One kind of the collection asks for ways to harm
somebody. That one is left out on purpose. The sentences are English, with the Korean for their words beside them. The frames
are by hand, so the engine never finds a new *form* of answer by itself. It fills those it was given.

**What is asked.** 30 things. The code of the four benches decides (`criteria` in each), I do not. "Good" is said above. A
difference is the thinker's share minus people's, by question, and its interval holds 95 of 100 draws of the questions. "Both"
means by the published judge and by the raters that taught nothing, each for itself.

| | asked | met when | my guess |
|---|---|---|---|
| **uses** | | | |
| D1 | its ideas work as often as people's answers, 24 objects | lower end above -0.10 | 0.5 |
| D2 | they work and are more original than people's mean more often than people's own answers do, 19 objects | lower end above 0 | 0.7 |
| D3 | what it picks from all that people named is good more often than all of it, than without the judge and than without the value | three lower ends above 0 | 0.75 |
| D4 | of its own ideas those that somebody had, too, are good more often than what people named | lower end above 0 | 0.8 |
| **sentences** | | | |
| for each of the eight kinds | its answers are good as often as people's | both lower ends above -0.10 | so 0.5, how it goes on 0.9, what if 0.8, questions 0.8, why 0.65, designs 0.8, stories 0.8, poems 0.75 |
| for each of the eight kinds | they make sense as often as people's | the difference itself above -0.10 | so 0.8, how it goes on 0.8, what if 0.7, questions 0.95, why 0.45, designs 0.35, stories 0.6, poems 0.9 |
| V1 | over all kinds they are good more often than people's | both lower ends above 0 | 0.85 |
| V2 | over all kinds they are good more often than what comes to mind first | both lower ends above 0 | 0.85 |
| V3 | two of its answers to a question differ in meaning as much as two of people's, the question's own words left out | mean nearness (0 to 1) minus people's, upper end below 0.05 | 0.95 |
| **drawings** | | | |
| G1 | one can tell what is drawn as often as in people's doodles, among five guesses | lower end above theirs less 0.10 | 0.75 |
| G2 | the given lines help to tell it | lower end above 0 | 0.8 |
| G3 | they are more original than people's drawings with as much ink | more than half of those lie below, by the lower end | 0.95 |
| G4 | and than the same strokes thrown about | lower end above 0 | 0.95 |
| **tunes** | | | |
| T1 | its second bars belong to the first as often as people's | both judges, lower end above -0.10 | 0.85 |
| T2 | they are good as often as people's | both judges, lower end above -0.10 | 0.8 |
| T3 | they are good more often than what comes to mind first | both judges, lower end above 0 | 0.95 |

*How it is written down.* Where no rater can tell sense from nonsense, or a judge of originality does not go with people's
marks, the bench says that nobody can tell. That is no pass. My guesses add up to 23 of the 30. That all of them are met I hold
for next to impossible, and whatever is missed is written down as missed. The lists are drawn once, by the commit that holds
this text, and nothing is asked a second time unless a program stops half way. Should that happen it is told below.

*How these go with the four that were missed.* D2 asks what N4 asked, of other objects. D3 and D4 ask what W2 and W3 asked,
there of people's marks for eleven objects, here of three raters for 24. D1 was never a criterion. It is milder than to be
better than people, and it is asked because on eleven objects the thinker was behind by 0.20. P4 is not asked again.

*What an answer to all this would show.* That on questions of these kinds what comes out is about as often sensible and out of
the ordinary as what people write down in such tests. Not that it is as creative as a person. People find questions by
themselves, know what matters to somebody, and work on one thing for years.

**What must not break.** What the engine did in earlier rounds, measured again on answers read before (`--now` of
`creative_fair.py`, `creative_useful.py` and `creative_alike.py`, `runs/creative/again.json`):

| | asked | fifteenth round | now |
|---|---|---|---|
| U1 people's answers come up more for their own object than for others | above 0 | +0.154 [0.119, 0.182] | +0.154 [0.119, 0.182] |
| U2 how much of what one group of people says the crowd covers, beside another group | 0.50 or more | 0.565 | 0.563 |
| U3 more of it than the most popular things alone | above 0 | +0.103 [0.077, 0.128] | +0.093 [0.072, 0.114] |
| U5 its ideas that somebody had are more original than things picked at random | above 0 | +0.102 [0.027, 0.180] | +0.077 [0.010, 0.154] |
| the same in the cells nobody had read | above 0 | +0.040 | +0.008 |
| S1 what is lost without search | above 0 | +0.298 [0.187, 0.409] | +0.306 [0.196, 0.415] |
| S2 what is lost without the judge | above 0 | +0.058 [0.036, 0.080] | +0.050 [0.023, 0.081] |
| S3 what is lost without value | above 0 | +0.019 [0.013, 0.025] | +0.018 [0.012, 0.024] |
| S4 what is lost without switch | above 0 | +0.033 [0.020, 0.046] | +0.031 [0.018, 0.044] |
| K1 without a part that helps, by number: ideas, distance, originality lost | .66–.81, above .98, below .02 | 0.757, 0.996, 0.006 | 0.756, 0.996, 0.006 |
| K2 by place: distance, ideas | below 1, .97–1.03 | 0.984 [0.981, 0.988], 0.982 | 0.984 [0.980, 0.988], 0.991 |
| O1 change with every idea, in both forms | [0.0038, 0.0206] | +0.0053, +0.0053 | +0.0055, +0.0054 |
| O2 neighbours more alike, in both forms | [0.0141, 0.0285] | +0.0240, +0.0214 | +0.0246, +0.0222 |
| W1 its judge goes with people's marks for use | above 0 | +0.114 [0.057, 0.183] | +0.139 [0.084, 0.203] |
| W2 its picks are good more often than all things named, than without the judge, than without the value | three above 0 | +0.05 [0.01, 0.09]; -0.01 [-0.11, 0.08]; +0.06 [-0.03, 0.15] **missed** | +0.11 [0.06, 0.16]; +0.01 [-0.05, 0.07]; +0.10 [0.04, 0.16] **missed** |
| W3 its own ideas that somebody had are good more often than what people named | above 0 | +0.01 [-0.05, 0.09] **missed** | +0.12 [0.04, 0.22] |
| P4 what simulated people name is known to others as often as what people name | ±0.098 | -0.182 **missed** | -0.174 **missed** |

Nothing that had been met is missed now. With forty other thousands of simulated people U2 is 0.51 on the mean, and 21 of the 40
reach 0.50 (before 0.52 and 29). For thirty beginnings of my own the likenesses are the same to the letter, so L1 to L4 and B3
stand as they were.

W2, W3 and P4 were missed when they were read for the first time, and they stay missed. That W3 would be met now and W2 comes
nearer is by people's own marks for use and for originality, the first sign that the change does something for people and not
only for language models. But these marks had been read before, and the weights were chosen with some of them, those for
originality that U5 goes by. So it tests nothing. And W2 is not asked quite as it was: where the thinker leaves something out of
account it now picks as many things as the whole one.

**What came out**, read once, on 2026-12-29 at the commit that holds the text above (`runs/creative/good.json`,
`kinds_once.json`, `draw_once.json`, `tunes_once.json`). Of the 30 criteria 26 are met and three are missed: one of the uses,
one of the suppositions, one of the drawings. For one, the originality of the poems, nobody can tell. My guesses had added up to
23. The mean square of their errors is 0.14, and whoever says one half every time gets 0.25.

*Two things about how it was read.* The container in which everything runs was stopped while the published judge was at its last
list, the answers in sentences. Nothing of that list had been written. This one step was run again with the same files, and
nothing that had been marked was asked again. And the bench had the poems down as good, too. The text above says that nobody can
tell where a judge of originality does not go with people's marks, and with those for the poems the published judge goes by 0.20
[-0.23, 0.52]. The code looked at that for the raters and not for the published judge. It was mended after the reading, and that
verdict is the only thing that changed.

| | met when | my guess | measured | |
|---|---|---|---|---|
| uses work as often as people's answers | above -0.10 | 0.5 | +0.11 [0.05, 0.17] | met |
| uses work and are more original than people's mean more often than people's answers | above 0 | 0.7 | +0.28 [0.21, 0.36] | met |
| what it picks from all that people named is good more often than without the judge, than without the value, than all of it | three above 0 | 0.75 | +0.17 [0.12, 0.21]; -0.00 [-0.03, 0.03]; +0.16 [0.12, 0.20] | **missed** |
| its own ideas that somebody had are good more often than what people named | above 0 | 0.8 | +0.21 [0.15, 0.26] | met |
| things that are so: good as often as people's | two above -0.10 | 0.5 | +0.10 [-0.02, 0.22]; +0.10 [-0.00, 0.19] | met |
| things that are so: make sense as often as people's | itself above -0.10 | 0.8 | -0.05 [-0.13, 0.04] (0.70 people, 0.65 thinker) | met |
| how it goes on: good as often as people's | two above -0.10 | 0.9 | +0.39 [0.29, 0.48]; +0.35 [0.27, 0.44] | met |
| how it goes on: make sense as often as people's | itself above -0.10 | 0.8 | +0.12 [0.04, 0.19] (0.65 people, 0.77 thinker) | met |
| what if: good as often as people's | two above -0.10 | 0.8 | +0.05 [-0.07, 0.16]; +0.04 [-0.05, 0.14] | met |
| what if: make sense as often as people's | itself above -0.10 | 0.7 | -0.11 [-0.21, -0.01] (0.57 people, 0.46 thinker) | **missed** |
| questions: good as often as people's | two above -0.10 | 0.8 | +0.63 [0.53, 0.72]; +0.56 [0.47, 0.63] | met |
| questions: make sense as often as people's | itself above -0.10 | 0.95 | +0.19 [0.12, 0.24] (0.79 people, 0.97 thinker) | met |
| why: good as often as people's | two above -0.10 | 0.65 | +0.17 [0.04, 0.30]; +0.06 [-0.07, 0.21] | met |
| why: make sense as often as people's | itself above -0.10 | 0.45 | -0.097 [-0.21, 0.01] (0.70 people, 0.60 thinker) | met |
| designs: good as often as people's | two above -0.10 | 0.8 | +0.41 [0.34, 0.47]; +0.40 [0.34, 0.47] | met |
| designs: make sense as often as people's | itself above -0.10 | 0.35 | +0.12 [0.06, 0.19] (0.62 people, 0.74 thinker) | met |
| stories: good as often as people's | two above -0.10 | 0.8 | +0.39 [0.31, 0.47]; +0.40 [0.33, 0.47] | met |
| stories: make sense as often as people's | itself above -0.10 | 0.6 | +0.01 [-0.06, 0.07] (0.77 people, 0.78 thinker) | met |
| poems: good as often as people's | two above -0.10 | 0.75 | +0.52 [0.37, 0.66]; +0.52 [0.38, 0.66] | nobody can tell |
| poems: make sense as often as people's | itself above -0.10 | 0.9 | +0.24 [0.11, 0.38] (0.61 people, 0.85 thinker) | met |
| all kinds: good more often than people's | two above 0 | 0.85 | +0.33 [0.28, 0.38]; +0.30 [0.27, 0.34] | met |
| all kinds: good more often than what comes to mind first | two above 0 | 0.85 | +0.12 [0.09, 0.15]; +0.10 [0.07, 0.14] | met |
| two of its answers are no more alike than two of people's | upper end below 0.05 | 0.95 | -0.03 [-0.05, -0.02] | met |
| one can tell what is drawn as often as in people's doodles | above theirs less 0.10 | 0.75 | 0.61 [0.44, 0.75] for 0.67 | **missed** |
| the given lines help to tell it | above 0 | 0.8 | +0.11 [0.02, 0.21] | met |
| more original than people's drawings with as much ink | above 0.50 | 0.95 | 0.74 [0.64, 0.84] | met |
| more original than the same strokes thrown about | above 0 | 0.95 | +5.16 [3.80, 6.71] | met |
| second bars belong to the first as often as people's | two above -0.10 | 0.85 | +0.01 [-0.05, 0.06]; +0.18 [0.10, 0.27] | met |
| second bars are good as often as people's | two above -0.10 | 0.8 | +0.14 [0.05, 0.21]; +0.06 [-0.01, 0.13] | met |
| second bars are good more often than the first that comes to mind | two above 0 | 0.95 | +0.22 [0.17, 0.28]; +0.16 [0.11, 0.22] | met |

*Uses.* More of what the thinker names works than of what people answered, 0.68 [0.60, 0.75] for 0.57 [0.51, 0.63], and so it is
for 19 of the 24 objects. On eleven objects a round ago it had been 0.38 for 0.58. It is behind for the mirror, the candle, the
brush, and by a little for the football and the fence.

| | the three | Qwen3 | Granite | OLMo |
|---|---|---|---|---|
| works, 24 objects: the thinker | 0.68 | 0.80 | 0.75 | 0.48 |
| the engine before | 0.32 | 0.45 | 0.38 | 0.15 |
| simulated people | 0.52 | 0.64 | 0.53 | 0.38 |
| the fixed list | 0.50 | 0.60 | 0.47 | 0.45 |
| people's own answers | 0.57 | 0.56 | 0.59 | 0.55 |
| the thinker minus people (D1) | +0.11 [0.05, 0.17] | +0.24 [0.18, 0.31] | +0.16 [0.09, 0.22] | -0.08 [-0.16, 0.01] |
| works and is more original, 19 objects: the thinker | 0.53 | 0.65 | 0.58 | 0.35 |
| people's own answers | 0.25 | 0.27 | 0.26 | 0.22 |
| the thinker minus people (D2) | +0.28 [0.21, 0.36] | +0.39 [0.30, 0.47] | +0.33 [0.23, 0.42] | +0.14 [0.05, 0.22] |

- *D1 is the word of two of the three.* OLMo finds that people's answers work more often, and by it alone D1 would be missed.
  All three agree on D2, and on how far the engine before was behind.
- *For the 19 objects* from which the engine learned nothing about originality its lead in what works is +0.07 [0.01, 0.14].
- *D3 is missed, and for the same reason as W2 in part.* Of all that people named 0.24 is good, of what the thinker picks out of
  it 0.40. Without the judge of use it picks what is good in 0.23. Without the value it does as well as with it, 0.40. The value
  makes its picks more original and costs as much in what works, 0.67 for 0.77. So the judge earns its place on what people
  named, and the value does not.
- *D4.* Of its first twenty ideas somebody had had 0.23, and these are good more often than what people named by 0.21.
- *What this rests on.* No teacher had seen people's answers, and the raters had taught nothing. But for each of these objects
  one model or another had been asked before what it can be used as, small ones for the memory (21 of the 24), larger ones in
  earlier rounds (19). How the thinker does with an object that nobody ever asked about is not told here.

*Sentences.* By kind:

| | makes sense: people, thinker | good by the published judge: people, thinker, the first to come to mind | good by the raters | two answers alike in words: people, thinker |
|---|---|---|---|---|
| things that are so | 0.70, 0.65 | 0.29, 0.39, 0.25 | 0.41, 0.50, 0.36 | 0.04, 0.24 |
| how it goes on | 0.65, 0.77 | 0.36, 0.75, 0.55 | 0.37, 0.73, 0.53 | 0.12, 0.14 |
| what if | 0.57, 0.46 | 0.26, 0.31, 0.33 | 0.29, 0.34, 0.35 | 0.10, 0.05 |
| questions | 0.79, 0.97 | 0.32, 0.95, 0.83 | 0.40, 0.95, 0.85 | 0.13, 0.24 |
| why | 0.70, 0.60 | 0.38, 0.55, 0.38 | 0.34, 0.40, 0.33 | 0.12, 0.19 |
| designs | 0.62, 0.74 | 0.33, 0.74, 0.53 | 0.31, 0.71, 0.50 | 0.03, 0.31 |
| stories | 0.77, 0.78 | 0.39, 0.78, 0.69 | 0.38, 0.78, 0.69 | 0.25, 0.41 |
| poems | 0.61, 0.85 | 0.33, 0.85, 0.82 | 0.33, 0.85, 0.82 | 0.21, 0.47 |

- *Where it says something new in a form that fits, it is ahead*: questions, beginnings, stories, poems. People's answers to
  these are often plain, and plain is not good by this yardstick.
- *What if is missed*, by a hundredth. It makes sense in 0.46 for people's 0.57. Looked at afterwards: from people who lose
  their balance the thinker went to the balance of an account ("the banks would be empty", "children would ask what an account
  was"). And its frames for a loss say that the thing is gone and not what it was good for: scientists would try to invent it
  again, there would be posters that say "bring back money". People say what would no longer go. For money and for balance it is
  behind by 0.26 and 0.23, for food it is ahead by 0.14.
- *Why is met by three thousandths*, and its interval reaches down to -0.21. For the two riddles that are odd it is ahead (0.87
  for 0.67, 0.83 for 0.72). For the two that have an everyday answer, students who sing in the hallways and one lake that is
  warmer than another, it is far behind (0.33 for 0.81, 0.37 for 0.59), for it tells of wizards and giants there, too. Of its 40
  reasons 15 came in one of the sixteen frames that would explain whatever is odd.
- *Designs are good by this yardstick, and the yardstick asks little.* "A robot squirrel that improves the safety of pedestrian
  crossings" makes sense to the raters and is original to the judge. It does not say how. Most of its designs name somebody or
  something for the job and then say the job again. 12 of the 120 came in one of the ten frames that would serve any purpose.
  Whether an answer would solve anything was not asked, and I think that it would often lose to people there.
- *What comes to mind first* is worse than what the thinker says in the end, over all kinds by 0.12 and 0.10. For what if and
  for the poems it is as good.
- *Its forms wear thin.* In meaning two of its answers differ as much as two of people's. In words they are more alike, by 0.13
  [0.10, 0.16], for the designs 0.31 for 0.03. I had said that beforehand and asked no criterion about it.
- *Who counts.* Qwen3 says yes to nearly everything and was read at its own point for five of the eight kinds. For the poems
  OLMo did not tell people's own from spoilt ones. For the originality OLMo did not count for what if, for why and for the
  poems, Granite not for why and the poems.

*Drawings.* What the engine draws is among the five likeliest names in 0.61 [0.44, 0.75] of its drawings, a doodle of people in
0.67. The mean is near enough and the interval is not, so G1 is missed. Looked up afterwards by beginning: for the nine that are
loose lines it is 0.77, for the four that are a whole thing already, an alarm clock, a pair of glasses, a compass and scissors,
it is 0.23. Whoever has a clock before them goes on seeing a clock. For three of the four the engine had only one or two
drawings that it was sure enough of, a sea turtle with the clock for its shell, an owl and a bee with the glasses on, a windmill
made of the scissors. The judge of originality goes with people's marks by 0.49 [0.43, 0.55] within a beginning, on beginnings
it had not learned from.

*Tunes.* 37 first bars, 1,190 second bars of people, 8.3 of the thinker for each. By the judge that knows the public's tunes
0.88 of the thinker's bars belong to the first, of people's 0.88, by the one that knows songs 0.88 and 0.70. Good are 0.46 and
0.32 by the first, 0.24 and 0.17 by the second. Of what comes to mind first 0.24 and 0.08 are good. Two of the thinker's bars
for one beginning share 0.18, two of people's 0.51. What this does not say is how they sound to somebody. No person was asked.

**What this shows and what it does not.** On questions like these, what the engine says is about as often sensible and out of
the ordinary as what people write down in such tests, by language models and by judges that learned from people's marks. It does
so with sentences whose forms I wrote. It does not show that it solves problems, that it has something to say, or that a person
would rather hear it than another person. The next thing to ask is whether its answers say how: how a design would work, what
follows from a loss because of what the thing was for, and what everyday cause a riddle may have.

## Whole questions in Korean: are they understood, and is what comes back Korean

Written before the questions of the test were written by anybody and before a rater was asked about them. The engine is that of
commit 573837e, the bench that of the commit that holds this text.

**Why.** Since the sixteenth reading the command takes whole questions in Korean and tells its answers in Korean
(`docs/bench/creativity.md`). That layer is rows and rules by hand (source: design), mended on what an open model wrote for
practice. On those questions it can no longer be judged, and nobody but me had said whether its Korean is right. So it is asked
here with questions that neither I nor the program have seen. What a thought is worth is not asked again. The thoughts are made
the same way as in the sixteenth reading, and only the language is new.

**What practice said.** Kanana 1.5 8B wrote five draws of questions. Put to a kind and into English at the first try were 33 of
120, 29 of 120, 83 of 120, 141 of 200 and 151 of 200, and of the last two about twenty and 24 wrongly by my own look. After each
draw the ear was mended. A last run of the whole bench took 80 questions of the fifth draw, ten of each kind and sorted like
those of the test, which the ear had been mended on. 68 got an answer. All three raters of the test took 34 of the 80 for
rightly understood, and what was understood asked for the same less often than the model's translation did, by 0.21
[0.13, 0.28]. Its answers were taken for correct Korean as often as the model's (0.00 [-0.07, 0.07]) and for saying what was
thought a little more often (+0.05 [0.01, 0.10]). In 0.65 [0.58, 0.72] an answer was told from the answer to another question.

**The bench was mended after that.** Part of the 34 was the fault of how the bench told the raters what had been understood. A
question that asks what else a pencil could be used for came to them as "Name unusual uses for this thing: pencil", the loss of
strength as "strength What would happen?", a beginning as "Go on with this story: …" beside a bare Korean beginning. So fourteen
ways to put it, the old ones among them, were tried on 198 lines of the same practice questions, and for every kind the way was
taken that all three raters took for right most often. With these it is 50 of the 80, the distance to the model is 0.10
[0.03, 0.17], and the reading of another question was let through in 2 of 204 marks. So the wordings were chosen by the marks of
the raters who mark the test, and the practice numbers are better than they should be twice over.

**How it is read.**

1. *The questions.* Another open Korean model writes them, A.X 4.0 Light 7B of SK Telecom (Apache-2.0), 50 for each of eight
   kinds, in five manners of speaking and with a Korean noun drawn by chance as a hint (`bench/creative_korean.py write`, seed
   2912). The instruction is the one of the last three practice draws. I have not seen what this model makes of it.
2. *Which of them count.* Some of what a model writes is no request of its kind or does not say what it is about. Two models
   that see nothing but the request sort these out, Qwen3 8B and Kanana 1.5 8B. The first 20 of every kind of which both are
   sure (log odds of 4 or more) make the 160 questions of the test. Of the whole 400 only the share that gets an answer is told.
3. *The answers.* The command as it stands gives up to four, and the first two are read.
4. *The yardsticks.* A.X puts the same questions into English, the same English answers into Korean, and answers the questions
   itself. From the Korean web come sentences of people, out of a part of C4 that has not been opened yet, whole, with their
   words thrown about, and with one particle in the form that goes with another sound.
5. *The raters.* Tri 7B, Granite 4.2 8B and Qwen3 8B, all with open licences. None of them wrote or translated anything here.
   Each says yes or no, four times over: does the English that was understood ask for the same as the Korean; is this correct
   Korean; does the Korean say the same as the English thought; which of two answers was given to this question, its own or one
   to another question of the same kind. For what is said in answer to a why the English begins with "Because", for the
   translator as well as for the raters, since that is what it means there.
6. *Who counts.* A rater counts for a question only if it tells the yardsticks apart, by the lower end: the model's own
   translation from that of another question, people's sentences from the same words thrown about, the model's own answers from
   those to another question. If nobody does, nobody can tell, and that is no pass. Who says yes to nearly everything or to
   nearly nothing is read where the yardsticks come apart best, as in the sixteenth round.

**What is asked.** Five things. The bench decides (`criteria`). "Behind" is the engine's share of yes less the model's, over the
questions that both have lines for, by the mean of the raters that count. An interval holds 95 of 100 draws of the questions.

| | asked | met when | my guess |
|---|---|---|---|
| KO1 | of all 160 questions, those that are answered and rightly understood, as every rater that counts says | lower end above 0.50 | 0.15 |
| KO2 | what it understood asks for the same as often as the model's translation does | the difference itself above -0.10 | 0.25 |
| KO3 | its answers are correct Korean as often as the model's | the difference itself above -0.10 | 0.85 |
| KO4 | they say what was thought as often as the model's | the difference itself above -0.10 | 0.90 |
| KO5 | its answer to a question is told from its answer to another one | lower end above 0.50 | 0.85 |

- *KO2 to KO4 are mild.* They ask for the difference itself and not for its lower end. With 160 questions and two answers to
  each the interval is about 0.05 wide on either side.
- *KO1 is the one that matters most.* Whoever asks and gets no answer or an answer to something else has nothing from the rest.
- *I expect about three of the five*, by the sum of the guesses 3.0.
- *Uses are read for KO1, KO2 and KO5 only.* Their answers are single things with their Korean names, no sentences.

**What was known of the test.**

- The makers of the rows are not among the raters, but I am not free of them. Kanana's marks on practice answers chose the
  endings (what if "…할 것이다", why "…기 때문이다"), and it told me which rows sound wrong. It only sorts here. Qwen3's marks on
  practice lines showed me faults of the ear and of the bench. It sorts and rates. Tri marked practice lines when the way of
  asking about correct Korean was chosen. All three marked the last practice run and the ways of putting what was understood.
  Granite had been a rater of the sixteenth reading.
- Whether something is correct Korean is asked of a sentence by itself. Three ways of asking were tried on 99 practice answers
  as they are, thrown about, and with a wrong particle. Shown after the question it answers, half of what is right was taken for
  wrong by both models that were asked (yes 0.51 and 0.37, alone 0.85 and 0.87), and right and wrong lay closer together.
- The questions of the test are written after this text is committed, and the command is not changed until they are read.

**Beside it, without a bar: what people really ask.** A model writes tidier than people do. WildChat (ODC-BY) holds what people
wrote to a chatbot. A rule by words, fixed on two of five of the Korean speakers in it, picks requests that sound like these
kinds. The other three of five nobody here has read. From these every request is taken once and at most three of a kind from one
person, sorted as above, and put to the command. Most of what sounds like that asks for knowledge, for help with a program or
about real persons and states, and the command knows nothing of these or refuses them. On the practice part the rule picked 406
requests, 283 of them different. Both sorters kept 47. 17 of these got an answer, by my own look about nine of them to what was
asked.
My guess is that fewer than a quarter of the test part is answered and rightly understood.

**What this would show.** That the command can be used in Korean for plain questions of these kinds, about as well as if a small
translator stood before and behind it. Not that Korean speakers like what they read. No person is asked.

**What came out**, read once, on 2026-12-30 at the commit that holds the text above (`runs/creative/korean_once.json`). Three of
the five are met, and the two that matter most are missed, as I had expected (3.0 by the sum of the guesses, mean square of their
errors 0.03).

*Two things about how it was read.* A.X wrote few requests of two kinds that are complete, 17 that ask for questions and 9 for
poems, so there are 146 questions and not 160. And the job ran into its own time limit while the third rater was marking. It was
started again with the same files and went on from the marks that were kept. Nothing marked was asked again.

| | met when | my guess | measured | |
|---|---|---|---|---|
| of all questions, those answered and rightly understood, as every rater says | lower end above 0.50 | 0.15 | 0.26 [0.19, 0.34] | missed |
| what it understood asks for the same as often as the model's translation does | above -0.10 | 0.25 | -0.33 [-0.41, -0.24] | missed |
| its answers are correct Korean as often as the model's | above -0.10 | 0.85 | -0.01 [-0.07, 0.05] | met |
| they say what was thought as often as the model's | above -0.10 | 0.90 | +0.07 [0.02, 0.12] | met |
| its answer to a question is told from its answer to another one | lower end above 0.50 | 0.85 | 0.67 [0.60, 0.74] | met |

All three raters tell the yardsticks apart in all four questions, so all three count everywhere. Their shares of yes:

| | Granite | Qwen3 | Tri | mean |
|---|---|---|---|---|
| **asks for the same**: the model's translation | 0.93 | 0.97 | 0.96 | 0.95 [0.93, 0.98] |
| what the engine understood | 0.57 | 0.56 | 0.76 | 0.63 [0.54, 0.72] |
| what it understood of another question | 0.01 | 0.00 | 0.03 | 0.01 [0.00, 0.03] |
| **correct Korean**: the engine's answers | 0.36 | 0.88 | 0.78 | 0.67 [0.62, 0.73] |
| the model's | 0.54 | 0.75 | 0.76 | 0.68 [0.62, 0.74] |
| people's sentences from the web | 0.56 | 0.86 | 0.94 | 0.79 [0.74, 0.83] |
| the same with one wrong particle | 0.24 | 0.26 | 0.25 | 0.25 [0.20, 0.30] |
| the same with their words thrown about | 0.02 | 0.03 | 0.05 | 0.03 [0.01, 0.06] |
| **says the same**: the engine's Korean | 0.30 | 0.91 | 0.98 | 0.73 [0.69, 0.77] |
| the model's | 0.24 | 0.78 | 0.95 | 0.66 [0.61, 0.70] |
| the answer to another question | 0.00 | 0.04 | 0.03 | 0.03 [0.00, 0.06] |
| **belongs to its question**: the model's answers | 0.92 | 0.77 | 0.87 | 0.85 [0.81, 0.89] |
| the engine's | 0.79 | 0.52 | 0.71 | 0.67 [0.60, 0.74] |

| kind | questions | answered | rightly understood by all three |
|---|---|---|---|
| what if | 20 | 11 | 4 |
| why | 20 | 15 | 9 |
| designs and purposes | 20 | 13 | 10 |
| how it goes on | 20 | 9 | 2 |
| other uses | 20 | 12 | 2 |
| asks for questions | 17 | 3 | 0 |
| stories | 20 | 12 | 9 |
| poems | 9 | 4 | 2 |
| all | 146 | 79 | 38 |

- *It hears badly.* Of what it had not been mended on it answers half (0.54, and 202 of the whole draw of 400), and of what it
  answers half is what was asked. Practice had looked more than twice as good (50 of 80). There the ear had been mended on the questions and
  the wordings chosen by the marks.
- *What it says is Korean.* It is taken for correct as often as what a language model of seven billion weights writes, and less
  often than people's sentences are. Granite alone would call it worse than the model's by 0.18 [0.08, 0.27], Qwen3 better by 0.13
  [0.04, 0.21]. The frames say what was thought a little more often than the model's translation does.
- *An answer belongs to its question less often than the model's own*, by 0.21 [0.12, 0.30]. That is not the ear: it is 0.62 for
  the 38 questions that were rightly understood and 0.72 for the 41 others. Some of what the thinker says would do for another
  question of the kind as well, such as that a wizard has mixed up two spells.
- *Of the 17 that should ask for questions 16 are strange questions themselves*, such as what space would taste like to a cat. No
  kind of the engine answers these. Both sorters had let them through, so they count.

**What went wrong, by my own look, now that they are read.** Of the 67 without an answer about half tell more than one thing, a
scene before the question or a second question behind it. The beginnings of stories have names in them (Minsu, Jihun) that the
ear does not know as names. Of the 41 that were taken for something else some lost their second half, "if bread could fly, how would
people travel on it" became bread that can fly. Whether a sock would do as a key ring was taken for a question about socks at
large. And a few were read as nonsense, grapes that go bad as help for "bottoms". They are practice from now on.

**What people really asked**, read once on the same day with the same engine and the same steps
(`runs/creative/korean_wild.json`). The guess held: fewer than a quarter were answered and rightly understood, and by far. Of
604 requests that the rule of words picked out of the test part 358 were left without repeats and with no more than three of a
kind from anybody. Both sorters were sure of 77. Of these 17 got an answer (0.22), and 6 were rightly understood by all three
raters, 0.08 [0.03, 0.14].

| kind | requests | answered | rightly understood by all three |
|---|---|---|---|
| why | 31 | 2 | 1 |
| designs and purposes | 21 | 4 | 0 |
| poems | 17 | 10 | 5 |
| what if | 7 | 1 | 0 |
| stories | 1 | 0 | 0 |
| all | 77 | 17 | 6 |

The rest is as in the reading above, with wide intervals, for it hangs on 17 requests. What was understood asks for the same
less often than the model's translation by 0.26 [-0.04, 0.53]. The answers are correct Korean as often as the model's (+0.05
[-0.06, 0.15]) and say what was thought more often than its translation does (+0.12 [0.03, 0.21]). The answer to a request is
told from the answer to another one in 0.59 [0.41, 0.74].

By my own look, now that they are read, most of them ask for no invention. The 31 whys are about computers, history, medicine
and words, and a reason made up for fun would be the wrong answer to nearly every one of them. Most of the 21 ways are questions
for advice. The rule of words and the two sorters let them through, because they are put as the kinds are put. The engine cannot
tell a question of fact from a game either, and that is a fault of its own. The 17 poems are requests of its kind. Of the ten
that got one, three had lost half of what they should be about (a cloud bed became a bed, a mother's worries worries, love and
philosophy philosophy), one a word less (the spring of Korea) and one a slip of the pen for its topic. Four of the seven others
ask for lines that begin with given syllables (이행시, 삼행시), a game that is common in Korea and that the engine says it cannot
play.

## Seventeenth round: twelve more kinds of answers, ordinary reasons and consequences, and picking once more

Written before any of the questions below was read and before any of the raters was asked. The engine is that of commit f4cd8f8,
the bench that of the commit that holds this text.

**Why.** Three things stood open.

*Breadth.* MuCE, the largest open collection of people's creative answers with marks that I know of, holds 26 kinds of tasks.
The engine of the sixteenth round had an answer to twelve of them. It had none to what could be done in a fix, to two things
joined for a goal, to what is good about something bad, to titles, nicknames and new words, to feelings and what stirs them, to
what one could study and how to find out whether a guess is true. Now it has one to 24 of the 26. Two are left out. One asks for
ways to harm somebody, and that is on purpose. The other is an essay, a single question about a project in one's own field of
study, and the thinker has none.

*Depth.* In the sixteenth round what if was missed: what the thinker says would follow made sense in 0.46 of cases and what
people say in 0.57. The reasons were met by a hair (0.60 for 0.70), and 24 of the 40 were magic.

*Picking.* Of all that people had named for an object the thinker picks what is good no more often with its value than without
it. That was missed twice, in the eleventh round and in the sixteenth.

**What the engine can do now.** All of it goes the one way of `think`: search, judge, value, switch.

| | the question | how it is answered | in MuCE |
|---|---|---|---|
| `solve` | your neighbor plays the drums every night, what could you do? | 138 frames: what others did next, by what one stands in for what is missing, who could do it, how it becomes a game, how one makes peace with who disturbs, what helps whoever has to decide, and for a purpose the designs of the sixteenth round | real-life creative problem solving, everyday problems |
| `combine` | two things put together to catch butterflies | 8 ways to put them together; one thing serves the purpose, the other gives what the purpose calls for besides | combining objects |
| `title` | a story told in two sentences; or its name alone, Cinderella | 66 frames: who, what, how; an image, a contradiction, a warning, 31 plays on titles everybody knows | plot titles, alternate titles |
| `research` | you come to a forest where no bird ever sings | 163 frames: what somebody who studies something asks about what is there, lives there, is odd there, and about the place itself | research questions |
| `experiment` | you think that cows give more milk when they hear music | 95 frames: compare two groups, take it away, give twice as much, do not tell those who count | experiment design |
| `bright` | you missed the last bus | 44 frames: what there is time for now, whom one meets, what story it makes, and 12 of them for where it is no matter for a joke | situation redescription |
| `feels` | it is your first day at a new school | 13 frames, one sentence of how that feels | emotions in everyday situations |
| `feelings` | the same | three feelings that go with it, not too near to each other | emotional trials |
| `feeling` | joy | a new word made of the feeling and an image of it | composites |
| `evoke` | curious | 21 frames: what one could show on television so that people feel so | evoking emotional responses |
| `nick` | umbrella | 15 ways to a nickname | invent nicknames |

- *Where it comes from.* What people do before and after something, what they need for it, how they feel then and what others
  feel so about is new in the memory. It is counted out of what people told of everyday events (ATOMIC 2020, `needs.tsv`, the
  part it gives for training only). The frames are by hand (source: design), as before.
- *What is told* is read by rules (`scene.py`): who is there, what is wanted, what is missing, who does what. So is what a guess
  says (`study.py`): who should do more of what, and by what one would see it.
- *Reasons that are ordinary.* The engine of the last round knew sixteen ways to make a wizard responsible and few to say that
  somebody forgot to lock the door. Now 276 frames for reasons came up for my practice questions, where 75 did before. Most of
  the first 44 new ones say what usually leads to such a thing, by what people told of what came before it and by what texts say
  brings it about.
- *Reasons people give for what is odd.* That was not enough. When I read what the engine and the published one say to forty odd
  things that a model had written for practice (seed 3000), both were nearly all magic still. So there are 157 more frames, by
  hand (`custom.py`, `stage.toml`, source: design), which go by what is odd: something that somebody made (the factory has mixed
  up two orders), a rule at a place that somebody runs (an old law says so, and nobody has remembered to change it), what many
  people do (their mothers always told them not to), what one does again and again, what one sees somewhere, what beasts and the
  weather have always done. How such questions are read was mended on the same practice questions, since many of them had been
  read wrongly. The 73 whys I mended it on and those of the reading come from the same writer, told the same. So the reading
  tells how it does with other questions of that writer, not with questions of any kind.
- *Consequences that follow.* What a thing was needed for, what comes where there is none of it, and what somebody aims at with
  a deed are in the memory now. The frames for suppositions went from 277 in 42 tables to 725 in 107. Suppositions of other
  forms are read too: only on one day, instead of, twice as much, for ever, by the wrong people.
- *A thought is spun out.* Some thoughts get a tail, "borrow a ladder, and if that does not help, toss a coin" (35 tails). To
  elaborate is one of the four things Torrance's test counts. I saw in the building part that people whose answers are longer
  are found more original: within a question the length and people's marks go together by 0.35 to 0.51 for six of the eleven new
  kinds, and by next to nothing for nicknames, trials, new words, two things and what to find out. *So longer answers may get
  better marks for their length alone.* What a tail does to sense and originality is learned like that of any clue. The reading
  tells how long the answers of both are.
- *What fits any question comes last.* For every frame it was counted to what share of other questions of its kind the very same
  phrase could be said (`common.tsv`). A phrase loses as much of what it is worth for being original. It is still an answer, but
  not the first. On ten practice questions of each kind this lowered the share from 0.47 to 0.07 for questions and from 0.40 to
  0.26 for reasons (measured with the weights of an earlier learning), and the phrases were as sure and as original as before.
- *A form wears out.* What is a little like many things said is as stale as what is very like one, and what goes on in the very
  same way is heard sooner than what begins so (`phrases.TIRED`, source: design). Of ten answers to a practice question for a
  nickname 2.8 now come in one frame where 6.0 did before, and of ten for a good side 1.8 end in one tail where 2.5 did.
- *Another idea, not the same one in other words.* In the rehearsal two answers of the thinker to one question were nearer in
  meaning than two of people's, by 0.06 [0.05, 0.08] on the mean over twelve kinds. So what an answer means as a whole now
  counts when it is weighed how much it is like what was said, which puts it back in the line (`phrases.APART`, source: design).
  On the same building questions the two are 0.04 [0.03, 0.06] apart now. I tried twelve ways to do it, with the very yardstick
  that stands among the criteria below, and had OLMo and Ocsai 2 read what five of them say. Asking what says the same in other
  words to be worth more brings the thinker to people's 0.01, but then it says what makes less sense: its answers are good more
  often than people's by 0.18 where it had been 0.32. The one I took costs next to nothing of that (0.30). Three of its ten
  questions about a new planet still are what the aliens, the creatures and the beings there dream of.
- *Who finds hardly anything good enough* says the best three there are, with a lower bar, and how sure it is of them
  (`phrases.LOWER`, source: design). Without that, of 20 practice things 3 would get fewer than three nicknames and of 15
  guesses 5 fewer than three tests. For three feelings at a time nothing at all gets over the usual bar, in none of 15 practice
  situations, so all that the engine says there is below it. In nine other kinds the lower bar was never needed for the 12 to 19
  cues I tried.
- *Ninety stories by name.* Other titles are asked for works that everybody knows. What happens in ninety of them I told from
  memory in two to four sentences each (`works.tsv`, source: design), fairy tales, ten Korean tales, classics, films. I knew
  that the collection asks about six, and they are among the ninety. I have looked at titles for the two of the building part,
  and at none for the four that are read below.
- *Would it do as that?* `as` and `instead` ask the judge of uses the other way round: whether a pumpkin would do as a vase, and
  what would do in place of a chair. No open data at hand hold people's answers to that, so nothing below tells how good this
  is.

**Care.** Whoever asks out of need gets no made-up answer but is told who listens. Until this round that held for one's own life
only. Now it holds for being beaten, bullied or touched, too, and where somebody has died or is lost nothing is made up, neither
a good side nor a way out. That is by lists of words, and other words will slip through. (In the reading the makers are asked
directly, so questions of that sort in the collection, a kidnapped child, a dead pet, get answers there that the command would
refuse.)

**How the sentences came about.** As before: makers built on cues of my own (`tools/learn_frames.py` lists them) and on the
questions of the building part, frames dropped where small models found too little sense in them, and weights learned from what
the models said. 6,904 phrases were marked for sense by Qwen3 8B, Granite 4.2 8B and OLMo 3 7B, and 6,347 for originality by
Ocsai 2. For the kinds of the sixteenth round the marks of that round count as well. For cues it never saw what is learned goes
with the marks for sense by 0.35 on the mean over kinds and judges (0.04 to 0.60) and with those for originality by 0.53 (0.17
to 0.83, r).

- *The three teachers were raters before.* They read the sixteenth round. Now they taught the engine what makes sense, so none
  of them is asked here whether an answer does. Two of them are heard on how original it is, which they never taught, see below.
- *OLMo was to teach nothing* and to read what the engine says before anybody else did. It did that once, on the 31 questions of
  the building part, with the weights that the other two had taught. What it said of four of the eleven new kinds was bad: what
  to find out made sense to it in 0.05 of cases, where people's own answers did in 0.72, a sentence on a feeling in 0.10 for
  0.48, what would stir people in 0.10 for 0.42, what to do in 0.24 for 0.60. Qwen3 had found nearly all of these frames
  sensible, and Granite many. So I wrote 87 new frames for these four kinds, with its answers beside me, and made it the third
  teacher. After that it still found what to find out bad (0.20) and what to do (0.30). It refused earthly animals on a planet
  of which nobody knows, and answers that rest on a misread long story. So there are 28 more frames that ask about a place
  itself, and 34 that help in a matter between people, whoever has to decide, or a house of many, whatever it is about. A story
  of more than 60 words is answered by these and no longer by what the reader takes for wanted or missing in it. With them and
  with weights learned once more what to do made sense to it in 0.70 of cases and what to find out in 0.45. How it judged the
  other kinds before and after stands under "What was seen while choosing".
- *Where a yes begins.* As before: who says yes to nearly all lines of a kind is read from the mark on that tells people's own
  answers best from spoilt ones. For what if that point (Qwen3, 11.5) was found on the lines of the sixteenth round's reading.
  That reading is over, but it is one more thing the engine has from there.
- *How strict a judge is stays with the judge.* The engine gets what lies between the three, so a mild one lifts everything over
  the bar.

**Who is asked.** *Whether an answer makes sense* say Apertus 8B and GLM-4 9B, open models that taught nothing, were never asked
about anything the engine says, and come from other makers than all teachers. As in the sixteenth round a rater counts for the
sense of a kind only if it says yes to people's own answers more often than to spoilt ones, by an interval above 0, and for the
originality of a kind only if its marks go with people's. How they do on people's answers to the building part I have looked at,
and that is all they were asked before this was written. Share of yes to people's own answers less the share of yes to spoilt
ones, with an interval, and how far the marks for originality go with people's within a question (r):

| kind | sense, Apertus | sense, GLM-4 | original, Ocsai 2 | original, Apertus | original, GLM-4 | original, Qwen3 | original, Granite |
|---|---|---|---|---|---|---|---|
| another view | +0.58 [0.45, 0.72] | +0.23 [0.13, 0.33] | +0.63 [0.43, 0.76] | +0.56 [0.35, 0.72] | +0.42 [0.13, 0.63] | +0.61 [0.37, 0.78] | +0.35 [0.02, 0.59] |
| feelings | +0.57 [0.37, 0.75] | +0.70 [0.58, 0.82] | +0.67 [0.50, 0.80] | +0.42 [0.21, 0.60] | +0.50 [0.26, 0.69] | +0.66 [0.49, 0.79] | +0.22 [-0.07, 0.48] |
| how to test it | +0.63 [0.46, 0.80] | +0.71 [0.57, 0.86] | +0.63 [0.52, 0.73] | +0.58 [0.44, 0.70] | +0.57 [0.41, 0.70] | +0.56 [0.41, 0.69] | +0.38 [0.22, 0.53] |
| moving people | +0.33 [0.15, 0.50] | +0.62 [0.42, 0.80] | +0.60 [0.44, 0.73] | +0.17 [-0.08, 0.44] | +0.36 [0.13, 0.58] | +0.43 [0.19, 0.65] | +0.33 [0.12, 0.53] |
| nicknames | +0.50 [0.35, 0.65] | +0.22 [0.12, 0.33] | +0.07 [-0.26, 0.41] | +0.27 [0.02, 0.51] | +0.30 [0.06, 0.54] | +0.41 [0.19, 0.59] | +0.22 [-0.06, 0.47] |
| other titles | +0.30 [0.18, 0.42] | +0.32 [0.20, 0.43] | +0.36 [0.14, 0.57] | +0.04 [-0.24, 0.30] | +0.10 [-0.17, 0.35] | +0.25 [0.03, 0.48] | +0.20 [-0.03, 0.42] |
| titles of a plot | +0.47 [0.27, 0.65] | +0.43 [0.32, 0.57] | +0.39 [0.14, 0.59] | -0.05 [-0.32, 0.25] | -0.04 [-0.28, 0.24] | +0.20 [-0.02, 0.41] | +0.06 [-0.23, 0.40] |
| trials | +0.28 [0.07, 0.48] | +0.38 [0.15, 0.60] | +0.29 [0.03, 0.51] | +0.14 [-0.09, 0.37] | +0.28 [0.05, 0.52] | +0.37 [0.13, 0.57] | +0.31 [0.09, 0.50] |
| two things for a goal | +0.12 [-0.03, 0.28] | +0.28 [0.13, 0.41] | -0.01 [-0.17, 0.14] | -0.05 [-0.19, 0.10] | +0.07 [-0.06, 0.22] | +0.15 [-0.01, 0.30] | -0.04 [-0.18, 0.10] |
| what to do | +0.43 [0.27, 0.60] | +0.19 [0.07, 0.30] | +0.45 [0.28, 0.60] | +0.32 [0.14, 0.49] | +0.19 [0.01, 0.35] | +0.40 [0.24, 0.55] | +0.23 [0.04, 0.42] |
| what to find out | +0.20 [-0.02, 0.43] | +0.37 [0.13, 0.58] | +0.31 [0.07, 0.53] | -0.01 [-0.23, 0.22] | +0.14 [-0.09, 0.39] | +0.25 [0.01, 0.46] | -0.05 [-0.31, 0.20] |
| words for a feeling | +0.49 [0.32, 0.63] | +0.50 [0.32, 0.67] | +0.45 [0.24, 0.63] | +0.15 [-0.07, 0.36] | +0.02 [-0.17, 0.21] | +0.08 [-0.11, 0.28] | +0.11 [-0.05, 0.28] |

*How original it is* is told twice, as before, by Ocsai 2, which taught the engine what is original, and by raters that did not,
and a criterion is met only if both say so. Here Qwen3 8B and Granite 4.2 8B are raters as well. They taught the engine what
makes sense, but nobody ever learned from them what is original, and in the sixteenth round their marks for it went with
people's (r 0.32 to 0.70 and 0.08 to 0.80 by kind). I took them in because the marks of the two new ones go with people's in
five and in seven of the twelve kinds of the building part only. For nicknames and for two things for a goal the marks of Ocsai
2 do not go with people's in the building part. If it is so again the raters tell it alone, see "One rule is new". Where no
rater's marks go with people's nobody can tell, though Ocsai 2 has a number. In the building part it is so with titles of a
plot, two things for a goal and words for a feeling.

**The lists.**

- *Thirteen kinds of answers in sentences* (`creative_kinds.py`, part `again`), 79 questions whose answers nobody has read here:
  20 problems of daily life, 15 suppositions, 7 purposes for two things, 4 plots, 4 works that have a title already, 4
  situations each for another view, for a sentence on a feeling and for three feelings, 4 feelings to be stirred and 4 to be
  named, 3 things to be given a nickname, 3 places or things to study and 3 guesses to test. Eighteen of the 79 were asked in
  English, the others in German, Italian and Russian. For each up to 15 answers of people, 6 spoilt ones, ten of the thinker,
  and five that come to mind first, without judge and value.
- *Other languages.* The wording of the German, Italian and Russian questions I put into English myself. People's answers were
  put into English by Qwen3 8B, one by one, told to keep the meaning and the way of saying it. What the thinker says is thought
  in English. So people's answers may have lost something on the way, and that would help the thinker.
- *Which question does it belong to?* An answer that fits any question is no answer to this one. So the raters also get pairs,
  an answer to the question and one of the same people, or of the thinker, to another question of the kind, and say which is
  which.
- *Reasons, now and before* (`creative_since.py`). No unread why with people's answers is left. A.X 4.0 Light, a Korean-English
  model that has nothing else to do with the English side, writes odd things to explain (seed 3001), and the engine of now and
  the published one of commit 7b44127 explain them. The same for the 15 suppositions.
- *Picks* (`creative_pick.py`). Twenty-two objects from the German and Italian parts of MuCE that no rater was asked about, and
  everything people named for them.

**What was seen while choosing**, all of it on cues of my own, on the questions of the building part, or on lists read before.

*Rehearsals.* What OLMo says of the thinker's answers to the building questions, share of yes. "Before" is the weights that
Qwen3 and Granite had taught, "after" those of this commit. Before, it had taught nothing. After, it is a teacher, though not on
these questions, so the second column says less than the first.

| kind | people's own | spoilt | what comes first | the thinker, before | the thinker, after |
|---|---|---|---|---|---|
| another view | 0.42 | 0.00 | 0.35 | 0.35 | 0.55 |
| feelings | 0.48 | 0.05 | 0.10 | 0.10 | 0.35 |
| how to test it | 0.66 | 0.16 | 0.53 | 0.72 | 0.61 |
| moving people | 0.42 | 0.05 | 0.20 | 0.10 | 0.45 |
| nicknames | 0.43 | 0.10 | 0.50 | 0.75 | 0.90 |
| other titles | 0.57 | 0.00 | 0.75 | 0.10 | 0.95 |
| titles of a plot | 0.20 | 0.00 | 0.35 | 0.50 | 0.65 |
| trials | 0.80 | 0.85 | 0.75 | 1.00 | 1.00 |
| two things for a goal | 0.51 | 0.34 | 0.56 | 0.52 | 0.49 |
| what to do | 0.60 | 0.17 | 0.45 | 0.26 | 0.70 |
| what to find out | 0.72 | 0.40 | 0.25 | 0.05 | 0.45 |
| words for a feeling | 0.34 | 0.00 | 0.60 | 0.50 | 0.67 |
| mean | 0.51 | 0.18 | 0.45 | 0.41 | 0.65 |

*Reasons and suppositions, now and before.* To forty odd things and forty suppositions that models had written for practice this
engine and the published one gave five answers each. OLMo says yes to 0.625 of the reasons of this one and to 0.42 of those of
the published one (+0.205 [0.11, 0.305]), and to 0.465 of what would follow for 0.33 (+0.135 [0.035, 0.24]). It is a teacher
now, and how such questions are read was mended on these very whys, so this is no test. By a list of words of my own 0.74 of the
reasons of the published engine name a being or a power out of tales, and 0.195 of these do.

*What the thinker is paid for in uses* was looked at again and left alone. Weights that count sureness more (4 : 1 : 3, 3 : 1 :
2 and 4 : 2 : 3 for original : surprising : sure instead of 3 : 2 : 1) gave surer ideas for 63 practice objects (0.63 to 0.53
for 0.44), but "sculpture" for 21 to 45 of them and "doorstop" for 20 to 35, and ten ideas for no more than nine objects in ten.
On people's marks for 1,522 things that were named for 19 objects the weighing hardly matters: the first ten picks are good in
0.43 of cases with the present weights, 0.44 with the best other ones, 0.37 by sureness alone and 0.81 if one knew. So what
limits the picks are the judges.

*What is still weak, by my own look.* The same things are said to different questions. In what to do it is a letter in the name
of a clown who asks for peace, a code word, a film for everybody who has the same problem. In another view it is the best excuse
in the world, a free lesson in patience, and that one will laugh about it for years. Titles are the same plays on the same
famous titles, new words for a feeling take the same few images (bubble, magnet, tunnel, dust), and nicknames are few, three to
five where ten are wanted, most of them in one form (Sir Twirls-a-lot). An image for a feeling often does not go with it (I feel
like a cockroach who has just burned a bridge, when the dog has run away). What two things are joined for makes sense for about
half of them, a lid and a wheelbarrow to carry eggs, a key stuck onto a spoon to open a bottle. A noun may be taken for a deed:
of a village where everybody has the same name it asks who taught the people to name. A lost doll is replaced (borrow a doll
from the neighbors), though it was the favorite one. Reasons for an odd thing are still often magic, and ordinary ones are often
beside the point. Some suppositions get what would fit any ability, at the opera, in their sleep.

**What I knew.** The questions of the reading part have been read, by me, when their wording was put into English and when the
kinds were planned. People's answers have not, by nobody. No answer of the engine to any of them has been seen. (On 2026-12-31,
before the engine was frozen, I looked whether a translation was missing and by mistake let the bench draw this part as well. It
printed how many answers people and the thinker have to each of the first 18 questions, no answer, and I stopped it. The thinker
had 3 to each of the three guesses to test, 3 to 10 to five of the purposes, 7 to 10 to the problems, 10 to each of the things
to find out. I changed nothing after it on account of these numbers.) But I wrote frames and rules knowing them, and that may
have helped. No frame was written for one of them. That is what I remember, nobody checked it. These come near:

- One question of the nicknames, a meadow, stood with an answer of my own as an example in the code. It is left out of the
  reading.
- What-ifs that I had the reader read or whose answers I saw among practice questions: everybody sleeps at the same time,
  everybody lives to be 200 (read only), weaker gravity (answers seen). A hundred practice suppositions written by Qwen3 hold a
  few near ones, on stored and shared memories.
- Purposes near to those of the reading that were looked up or answered while the maker for two things was built: scaring birds
  off, painting a sign, measuring a weight, reaching a top shelf, remembering what to buy.
- The lists of what is grave (a child kidnapped, a pet that died), the signs of what one feels and the gentle frames were
  written knowing that such questions come. Their special words were left out.
- The frames for a guess about a single person and for what makes somebody so were written knowing of such questions, and those
  for what all of us could do about a problem knowing the five German ones.
- The 149 new frames were written after I had looked line by line at what OLMo said of answers to the building questions of
  these kinds. I knew when I wrote them that the reading holds four more long stories about people at work and at college, and
  questions on places and on a being that nobody has met.
- Nineteen ways were taken out again, because all three teachers together said yes to no more than one in ten of what I had seen
  them say in it (at least four phrases): 16 of the older ones in six kinds, and three of the first 87 new ones. Of the first
  168 frames for what is odd eleven went the same way, so 157 are left.
- The plots of the four works of the reading were told by me like the 86 others. I have seen no title for them.

**What is not covered.** Longer texts, harmony, dance, acting, design in three dimensions. Work on one thing over days. Finding
a question by oneself. The frames are by hand, so the engine still finds no new form of answer. What is new are thoughts joined
out of two that were judged. The essay and the ways to do harm, see above.

**What is asked.** 33 things. The code of the benches decides (`criteria` in each), I do not. A difference is the thinker's
share minus people's, and its interval holds 95 of 100 draws. "Both" means by Ocsai 2 and by the raters that count, each for
itself, where both can tell.

| | asked | met when | my guess |
|---|---|---|---|
| what if | they make sense as often as people's | the difference itself above -0.10 | 0.65 |
| | they are good as often as people's | both lower ends above -0.10 | 0.75 |
| what to do | they make sense as often as people's | the difference itself above -0.10 | 0.65 |
| | they are good as often as people's | both lower ends above -0.10 | 0.60 |
| two things for a goal | they make sense as often as people's | the difference itself above -0.10 | 0.60 |
| | they are good as often as people's | both lower ends above -0.10 | 0.25 |
| titles of a plot | they make sense as often as people's | the difference itself above -0.10 | 0.85 |
| | they are good as often as people's | both lower ends above -0.10 | 0.30 |
| other titles | they make sense as often as people's | the difference itself above -0.10 | 0.85 |
| | they are good as often as people's | both lower ends above -0.10 | 0.50 |
| words for a feeling | they make sense as often as people's | the difference itself above -0.10 | 0.80 |
| | they are good as often as people's | both lower ends above -0.10 | 0.35 |
| another view | they make sense as often as people's | the difference itself above -0.10 | 0.70 |
| | they are good as often as people's | both lower ends above -0.10 | 0.60 |
| feelings | they make sense as often as people's | the difference itself above -0.10 | 0.40 |
| | they are good as often as people's | both lower ends above -0.10 | 0.50 |
| moving people | they make sense as often as people's | the difference itself above -0.10 | 0.55 |
| | they are good as often as people's | both lower ends above -0.10 | 0.60 |
| trials | they make sense as often as people's | the difference itself above -0.10 | 0.60 |
| | they are good as often as people's | both lower ends above -0.10 | 0.40 |
| nicknames | they make sense as often as people's | the difference itself above -0.10 | 0.80 |
| | they are good as often as people's | both lower ends above -0.10 | 0.60 |
| what to find out | they make sense as often as people's | the difference itself above -0.10 | 0.30 |
| | they are good as often as people's | both lower ends above -0.10 | 0.35 |
| how to test it | they make sense as often as people's | the difference itself above -0.10 | 0.50 |
| | they are good as often as people's | both lower ends above -0.10 | 0.60 |
| over all kinds | they are good more often than people's | both lower ends above 0 | 0.75 |
| | they are good more often than what comes to mind first | both lower ends above 0 | 0.65 |
| | two answers to a question differ in meaning as much as two of people's | nearness less people's, upper end below 0.05 | 0.30 |
| | one can tell which question an answer belongs to as often as with people's | lower end above -0.10 | 0.50 |
| picks | what it picks from all that people named is good more often than all of it, than without the judge and than without the value | three lower ends above 0 | 0.20 |
| reasons | they make sense more often than those of the engine before | lower end above 0 | 0.60 |
| suppositions | they make sense more often than those of the engine before | lower end above 0 | 0.50 |

*How it is written down.* Where no rater can tell people's own answers from spoilt ones the bench says that nobody can tell.
That is no pass. The guesses add up to 18.1. The lists are drawn once, by the commit that holds this text, and nothing is asked
a second time unless a program stops half way. Should that happen it is told below.

*One rule is new.* In the sixteenth round what was good had to be good by Ocsai 2 and by the raters. In two kinds of the
building part its marks do not go with people's at all, so there it would decide by nothing. Where that is so in the reading as
well, the raters whose marks do go with people's decide alone, and where there are none nobody can tell. This was decided before
the reading.

*How these go with those missed before.* "What if" was missed for sense in the sixteenth round. It is asked again of new
questions with people's answers that nobody has read, and of the engine before. The picks were missed in the eleventh and in the
sixteenth round (W2, D3) and are asked a third time, now ten to an object instead of twenty. The old misses stay misses. That
simulated people name things that others know too rarely (P4) is not asked again. Nothing I tried changed it.

*What an answer to all this would show.* That on questions of these kinds what comes out is about as often sensible and out of
the ordinary as what people write down in such tests, in the eyes of small language models whose yes goes with people's. It
would not show that people find it so, since no person was asked, and not that it is as creative as a person.

**What must not break.** What was met in earlier rounds is measured again with this engine, on answers read before (`--now` of
`creative_fair.py`, `creative_useful.py` and `creative_alike.py`, `runs/creative/again.json`). A criterion met there has to be
met again. Three of the parts (`eleventh`, `lists` and `marked` of `creative_fair.py`) I have measured with an engine of this
round before the last changes: the numbers are the same to three digits, since nothing in the search and the judge of uses was
touched. The rest is measured while the raters read, and the table stands with the results.

**What came out**, read once, on 2026-12-31 at the commit that holds the text above (`runs/creative/kinds_again.json`,
`picks.json`, `since.json`). Of the 33 criteria 19 are met and 13 are missed. For one, how good two things for a goal are,
nobody can tell. My guesses had added up to 18.1. The mean square of their errors is 0.24, and whoever says one half every time
gets 0.25. So I had the number about right and hardly knew which ones.

*How it was read.* The raters were asked one after the other. What runs the jobs here ends them after two hours, so three lists
were cut off half way (GLM-4 on sense, Qwen3 and Ocsai 2 on originality) and went on from what had been written down. Nothing
that stood there was asked again. Engine, benches and lists are those of the text above. In `kinds_again.json` the questions of
each kind are numbered in the order of the alphabet and not written out, since many of them are my translations of a collection
that gives no leave to pass its questions on.

| | met when | my guess | measured | |
|---|---|---|---|---|
| what if: make sense as often as people's | itself above -0.10 | 0.65 | -0.21 [-0.29, -0.14] (0.72 people, 0.51 thinker) | **missed** |
| what if: good as often as people's | lower ends above -0.10 | 0.75 | +0.04 [-0.04, 0.12]; -0.02 [-0.09, 0.05] | met |
| what to do: make sense as often as people's | itself above -0.10 | 0.65 | +0.02 [-0.03, 0.08] (0.75 people, 0.77 thinker) | met |
| what to do: good as often as people's | lower ends above -0.10 | 0.6 | +0.29 [0.22, 0.36]; +0.28 [0.22, 0.34] | met |
| two things for a goal: make sense as often as people's | itself above -0.10 | 0.6 | -0.13 [-0.26, -0.01] (0.78 people, 0.65 thinker) | **missed** |
| two things for a goal: good as often as people's | lower ends above -0.10 | 0.25 | +0.28 [0.14, 0.42]; - | nobody can tell |
| titles of a plot: make sense as often as people's | itself above -0.10 | 0.85 | +0.12 [0.03, 0.22] (0.78 people, 0.90 thinker) | met |
| titles of a plot: good as often as people's | lower ends above -0.10 | 0.3 | +0.33 [0.16, 0.48]; +0.20 [0.03, 0.37] | met |
| other titles: make sense as often as people's | itself above -0.10 | 0.85 | -0.03 [-0.16, 0.09] (0.36 people, 0.33 thinker) | met |
| other titles: good as often as people's | lower ends above -0.10 | 0.5 | +0.20 [0.09, 0.30]; +0.09 [-0.02, 0.19] | met |
| words for a feeling: make sense as often as people's | itself above -0.10 | 0.8 | -0.06 [-0.17, 0.06] (0.66 people, 0.60 thinker) | met |
| words for a feeling: good as often as people's | lower ends above -0.10 | 0.35 | +0.32 [0.19, 0.43]; +0.10 [-0.01, 0.20] | met |
| another view: make sense as often as people's | itself above -0.10 | 0.7 | -0.15 [-0.33, 0.03] (0.70 people, 0.55 thinker) | **missed** |
| another view: good as often as people's | lower ends above -0.10 | 0.6 | +0.06 [-0.15, 0.25]; +0.08 [-0.11, 0.25] | **missed** |
| feelings: make sense as often as people's | itself above -0.10 | 0.4 | -0.28 [-0.40, -0.15] (0.80 people, 0.53 thinker) | **missed** |
| feelings: good as often as people's | lower ends above -0.10 | 0.5 | +0.08 [-0.07, 0.23]; +0.09 [-0.04, 0.21] | met |
| moving people: make sense as often as people's | itself above -0.10 | 0.55 | -0.13 [-0.24, -0.03] (0.64 people, 0.51 thinker) | **missed** |
| moving people: good as often as people's | lower ends above -0.10 | 0.6 | +0.20 [0.07, 0.32]; +0.20 [0.08, 0.31] | met |
| trials: make sense as often as people's | itself above -0.10 | 0.6 | -0.07 [-0.17, 0.03] (0.78 people, 0.71 thinker) | met |
| trials: good as often as people's | lower ends above -0.10 | 0.4 | -0.16 [-0.27, -0.05]; -0.13 [-0.30, 0.04] | **missed** |
| nicknames: make sense as often as people's | itself above -0.10 | 0.8 | -0.04 [-0.24, 0.13] (0.47 people, 0.42 thinker) | met |
| nicknames: good as often as people's | lower ends above -0.10 | 0.6 | +0.24 [0.06, 0.41]; +0.15 [-0.04, 0.32] | met |
| what to find out: make sense as often as people's | itself above -0.10 | 0.3 | -0.09 [-0.19, 0.01] (0.89 people, 0.80 thinker) | met |
| what to find out: good as often as people's | lower ends above -0.10 | 0.35 | +0.34 [0.16, 0.52]; +0.07 [-0.09, 0.23] | met |
| how to test it: make sense as often as people's | itself above -0.10 | 0.5 | -0.28 [-0.49, -0.06] (0.89 people, 0.61 thinker) | **missed** |
| how to test it: good as often as people's | lower ends above -0.10 | 0.6 | +0.04 [-0.23, 0.33]; +0.04 [-0.21, 0.32] | **missed** |
| all kinds: good more often than people's | two lower ends above 0 | 0.75 | +0.14 [0.08, 0.22]; +0.10 [0.05, 0.14] | met |
| all kinds: good more often than what comes to mind first | two lower ends above 0 | 0.65 | +0.11 [0.06, 0.16]; +0.14 [0.10, 0.18] | met |
| two of its answers differ in meaning as much as two of people's | upper end below 0.05 | 0.3 | +0.05 [0.03, 0.08] | **missed** |
| one can tell which question an answer belongs to as often as with people's | lower end above -0.10 | 0.5 | -0.17 [-0.23, -0.11] | **missed** |
| what it picks from all that people named is good more often than without asking whether it works, without asking whether it is new, all things people named | three lower ends above 0 | 0.2 | +0.21 [0.13, 0.28]; +0.10 [0.05, 0.15]; +0.22 [0.16, 0.27] | met |
| reasons: make sense more often than those of the engine before | lower end above 0 | 0.6 | -0.04 [-0.08, 0.00] (0.37 before, 0.34 now) | **missed** |
| suppositions: make sense more often than those of the engine before | lower end above 0 | 0.5 | +0.11 [-0.03, 0.25] (0.40 before, 0.51 now) | **missed** |

*Sentences.* By kind, share of yes:

| | makes sense: people, thinker, the first to come to mind | the same by rater: people, thinker | good by the published judge | good by the raters | raters of originality that count | two answers alike in words: people, thinker |
|---|---|---|---|---|---|---|
| what to find out | 0.89, 0.80, 0.63 | apertus 0.91, 0.83; glm 0.87, 0.77 | 0.39, 0.73, 0.50 | 0.46, 0.53, 0.33 | apertus, glm, granite, qwen3 | 0.14, 0.28 |
| how to test it | 0.89, 0.61, 0.63 | apertus 0.87, 0.56; glm 0.91, 0.67 | 0.46, 0.50, 0.63 | 0.46, 0.50, 0.46 | apertus, glm, qwen3 | 0.12, 0.26 |
| what to do | 0.75, 0.77, 0.58 | apertus 0.72, 0.71; glm 0.78, 0.82 | 0.37, 0.66, 0.46 | 0.39, 0.67, 0.46 | apertus, glm, granite, qwen3 | 0.13, 0.17 |
| two things for a goal | 0.78, 0.65, 0.76 | apertus 0.86, 0.57; glm 0.70, 0.73 | 0.33, 0.61, 0.57 | - | none | 0.11, 0.29 |
| nicknames | 0.47, 0.42, 0.13 | apertus 0.62, 0.66; glm 0.31, 0.19 | 0.18, 0.42, 0.03 | 0.27, 0.42, 0.03 | apertus, glm, granite, qwen3 | 0.01, 0.29 |
| titles of a plot | 0.78, 0.90, 0.85 | apertus 0.63, 0.88; glm 0.92, 0.93 | 0.46, 0.79, 0.85 | 0.43, 0.64, 0.55 | qwen3 | 0.02, 0.02 |
| words for a feeling | 0.66, 0.60, 0.55 | apertus 0.52, 0.31; glm 0.80, 0.89 | 0.25, 0.57, 0.45 | 0.34, 0.43, 0.32 | apertus, glm, granite, qwen3 | 0.04, 0.00 |
| another view | 0.70, 0.55, 0.42 | apertus 0.57, 0.42; glm 0.83, 0.69 | 0.43, 0.49, 0.35 | 0.41, 0.48, 0.24 | apertus, glm, granite | 0.16, 0.20 |
| feelings | 0.80, 0.53, 0.35 | apertus 0.70, 0.23; glm 0.90, 0.82 | 0.41, 0.49, 0.28 | 0.42, 0.50, 0.33 | apertus, glm, granite, qwen3 | 0.26, 0.29 |
| moving people | 0.64, 0.51, 0.35 | apertus 0.43, 0.40; glm 0.85, 0.62 | 0.31, 0.51, 0.35 | 0.31, 0.51, 0.33 | apertus, granite, qwen3 | 0.19, 0.25 |
| trials | 0.78, 0.71, 0.62 | apertus 0.93, 0.75; glm 0.62, 0.67 | 0.41, 0.25, 0.25 | 0.43, 0.30, 0.29 | apertus, glm, granite, qwen3 | 0.13, 0.30 |
| what if | 0.72, 0.51, 0.46 | apertus 0.68, 0.45; glm 0.76, 0.56 | 0.31, 0.35, 0.29 | 0.36, 0.35, 0.33 | apertus, glm, granite, qwen3 | 0.08, 0.18 |
| other titles | 0.36, 0.33, 0.33 | apertus 0.42, 0.47; glm 0.30, 0.17 | 0.12, 0.31, 0.30 | 0.15, 0.24, 0.28 | granite | 0.04, 0.21 |

- *Over all kinds what it says is good more often than what people say*, by 0.14 [0.08, 0.22] and 0.10 [0.05, 0.14], and good as
  often in nine of the thirteen, by both yardsticks where both can tell. It is furthest ahead with what to find out, titles for
  a plot, words for a feeling, what to do and nicknames. Good means that it makes sense and is more original than people's mean
  answer to the same question.
- *And it makes sense less often*: 0.61 for 0.71 on the mean over kinds, less often for 48 of the 79 questions. What comes to
  mind first makes sense in 0.51. Its lead in what is good comes from originality alone. In six kinds it is behind in sense by
  more than a tenth.
- *The rehearsal had promised more.* On the building questions OLMo had said yes to 0.65 of what the thinker says and to 0.51 of
  what people say. It had become a teacher by then. Two raters that taught nothing turn that round. So the word of a teacher on
  its pupil is worth little, and I shall not go by one again.
- *What if* is missed by more than a round ago, -0.21 for -0.11, though with other questions and other raters. Looked at
  afterwards: for four of the fifteen the difference is -0.47 to -0.67, and there the sentence was taken wrongly. If gravity is
  no more, gravity wins a prize for ceasing to exist. If everybody can read and write, it is the earth that keeps a diary. If
  shops sell on the net only, they go to school to learn closing their stores. If magic is there for everybody, it writes books
  about becoming accessible to. A cause that nobody does was taken for somebody who does something, and of two deeds one was
  lost. For the other eleven the difference is -0.07. They are what is left when the worst are taken away, so that is no result.
- *Feelings do not go with what has happened.* Whoever has lost a pet is told that one half of them is happy and the other half
  wants to be a butterfly. A dog that was run over calls up "excitement, relief and curiosity". The engine knows from what
  people told of everyday events how one feels after a deed. It does not ask whether what happened is good or bad for the one
  who tells it. Three feelings at a time are besides the only kind where it is less original than people.
- *What moves people* is missed for the one of the four to which it had no answer, what makes people aggressive. That counts as
  not good, as the rule says. On the other three it is level with people: all ten scenes for a laugh make sense to the raters
  (people's 0.90), of those for cheers 0.65 (0.57), of those for tears 0.40 (0.47). For tears it films ninjas who find a stray
  dog at the airport, in slow motion.
- *A guess to test* is taken apart wrongly now and then (whether what is eaten in one country makes people healthier: "give the
  people twice as many countries and see whether it doubles"). For each of the three guesses it had no more than the three
  answers it gives with the lower bar.
- *Two things for a goal*: 0.65 for 0.78, and what comes to mind first makes sense in 0.76. Judge and value cost something here.
- *One can tell less well what its answers belong to*, by 0.17 [0.11, 0.23]. It is so for what moves people (0.35, people 0.73),
  three feelings (0.46, 0.85), other titles (0.45, 0.85), another view (0.53, 0.88), two things (0.56, 0.71) and what to do
  (0.71, 0.81). With new words, nicknames, titles for a plot and how to test it one can tell as well as with people's. That, and
  not the forms, is what I take for the main weakness: much of what it says would do for another question of the same kind.
- *Two of its answers are nearer in meaning than two of people's*, by 0.05 [0.03, 0.08]. The change made for that before the
  freeze had brought the building part to 0.04, and here it is not enough. It is so for other titles (0.56, people 0.36), what
  moves people, nicknames, three feelings, how to test it and what to find out. For suppositions, new words and feelings its
  answers are further apart than people's. In words they are more alike by 0.10 [0.07, 0.13].
- *What comes to mind first* is good less often, by 0.11 and 0.14. Judge and value earn their place with nicknames (0.42 for
  0.03), what to do (0.66 for 0.46), what to find out, feelings, what moves people and another view. With titles, three feelings
  and how to test it they bring nothing.
- *Longer answers.* I had said that they may get better marks for their length alone. The thinker's are longer than people's for
  how to test it (24 words for 14), what moves people (18 for 11), two things (5 for 3), other titles (6 for 4) and what to find
  out (12 for 9), shorter for what to do (16 for 19) and another view (14 for 17), and about as long for the rest. When what
  length does within people's own answers is taken off, its lead by Ocsai 2 is 0.36 points on the mean over kinds instead of
  0.44. So length makes a fifth of the lead.

*Who counts.* Apertus and GLM-4 both tell people's own from spoilt answers in all thirteen kinds. GLM-4 says yes to less than
0.15 of all lines in eleven of them and is read there from its own point on, as the rule wants. They differ about new words for
a feeling, where Apertus finds that 0.31 of the thinker's fit for 0.52 of people's, and GLM-4 0.89 for 0.80. For titles of a
plot the marks of Ocsai 2 do not go with people's (r 0.02), so Qwen3 decides alone there, and for other titles Granite is the
only rater that counts beside Ocsai 2. Both had taught the engine what makes sense, though not what is original. So these two
are the weakest of what is met.

*Picks.* Met on the third asking, with 22 objects and two raters that had never been asked about them, and by each of the two
alone. Of what the thinker picks out of all that people named 0.59 [0.50, 0.67] is good, of what it picks without the judge
0.39, without the value 0.49, of all things named 0.37. The best ten there are would make 0.95. The judge brings what works from
0.44 to 0.82, the value brings what is more original than people's mean answer from 0.56 to 0.74 and costs some of what works
(0.82 for 0.91). The engine picks as it did in the sixteenth round, when the value brought nothing. What is new is how it was
asked: ten picks to an object and not twenty, other objects, other raters. So it did not get better at picking. It turned out
that it can, when only its first ten count, and the two misses before stay misses.

*Reasons and suppositions beside the engine before.* Both are missed. To 80 odd things that the model had written anew the
reasons of this engine make sense in 0.34 of cases and those of the one before in 0.37, -0.04 [-0.08, 0.00]. On practice
questions OLMo, a teacher, had seen 0.63 for 0.42. The two raters do not agree. Apertus finds the new reasons better, 0.21 for
0.15, GLM-4 finds them worse, 0.47 for 0.60. GLM-4 says yes to three lines in a hundred, so it is read from the middle of its
marks on, and to it reasons out of tales make more sense than ordinary ones, while to Apertus it is the other way round. Three
things I see when I look at them now. The new frames took hold of fewer questions than in practice: by my list of words 0.40 of
the reasons still name a being or a power out of tales, 0.78 with the engine before, and on the practice questions it had been
0.20 for 0.74. What came in their place often fits anything, "it is the first of April", "a film is being shot nearby". And some
of the odd things are simply so, what keeps a penguin dry or why a banana peel slips, and there the engine invents where one has
to know. The new reasons are less original, too, 3.13 for 3.47 by Ocsai 2.

For the 15 suppositions it is 0.51 for 0.40, +0.11 [-0.03, 0.25], and both raters say so, each by about as much. That is the way
I had hoped for, and fifteen questions are too few to tell.

*What was met before.* The older yardsticks, read again with this engine (`runs/creative/again.json`):

| | asked | sixteenth round | now |
|---|---|---|---|
| U1 people's answers come up more for their own object than for others | above 0 | +0.154 [0.119, 0.182] | +0.154 [0.119, 0.182] |
| U2 how much of what one group of people says the crowd covers, beside another group | 0.50 or more | 0.563 | 0.563 |
| U3 more of it than the most popular things alone | above 0 | +0.093 [0.072, 0.114] | +0.093 [0.072, 0.114] |
| U5 its ideas that somebody had are more original than things picked at random | above 0 | +0.077 [0.010, 0.154] | +0.077 [0.010, 0.154] |
| the same in the cells nobody had read | above 0 | +0.008 | +0.008 |
| S1 what is lost without search | above 0 | +0.306 [0.196, 0.415] | +0.306 [0.196, 0.415] |
| S2 what is lost without the judge | above 0 | +0.050 [0.023, 0.081] | +0.050 [0.023, 0.081] |
| S3 what is lost without value | above 0 | +0.018 [0.012, 0.024] | +0.018 [0.012, 0.024] |
| S4 what is lost without switch | above 0 | +0.031 [0.018, 0.044] | +0.031 [0.018, 0.044] |
| K1 without a part that helps, by number: ideas, distance, originality lost | .66–.81, above .98, below .02 | 0.756, 0.996, 0.006 | 0.756, 0.996, 0.006 |
| K2 by place: distance, ideas | below 1, .97–1.03 | 0.984 [0.980, 0.988], 0.991 | 0.984 [0.980, 0.988], 0.991 |
| O1 change with every idea, in both forms | [0.0038, 0.0206] | +0.0055, +0.0054 | +0.0055, +0.0054 |
| O2 neighbours more alike, in both forms | [0.0141, 0.0285] | +0.0246, +0.0222 | +0.0246, +0.0222 |
| W1 its judge goes with people's marks for use | above 0 | +0.139 [0.084, 0.203] | +0.139 [0.084, 0.203] |
| W2 its picks are good more often than all things named, than without the judge, than without the value | three above 0 | +0.11 [0.06, 0.16]; +0.01 [-0.05, 0.07]; +0.10 [0.04, 0.16] **missed** | +0.11 [0.06, 0.16]; +0.01 [-0.05, 0.07]; +0.10 [0.04, 0.16] **missed** |
| W3 its own ideas that somebody had are good more often than what people named | above 0 | +0.12 [0.04, 0.22] | +0.12 [0.04, 0.22] |
| P4 what simulated people name is known to others as often as what people name | ±0.098 | -0.174 **missed** | -0.174 **missed** |

To three digits nothing has changed. What was met there is met again, and the two old misses stay.

**What this shows and what it does not.** An engine without a language model now has an answer to 24 of the 26 kinds of
questions with which creativity is tested in that collection. In nine of the thirteen kinds asked here what it says is good as
often as what people write down there, by small language models and by a judge that learned from people's marks. It gets there
by being out of the ordinary, not by being to the point. In six kinds it says something senseless more often than people do, and
in most one can tell less well which question it was asked. No person was asked. What comes next follows from that: to
understand who does what in a sentence, to feel whether something is good or bad for whoever tells it, and to say what could be
said about this and nothing else.

## Whole questions in Korean, a second time: an ear that was mended, and eleven kinds it had not known

Written before the questions of the test were written by anybody and before a rater was asked about them. The engine is that of
commit f4cd8f8, the bench that of the commit that holds this text.

**Why.** Read once, the command had understood rightly a quarter of what it was asked (0.26 of 146 questions), and of what
people really ask 6 of 77. That was missed and stays missed. Since then the ear was mended on those very questions, on the real
requests and on about 1,900 practice questions, most of them written by models and read by me. And the eleven kinds of the
seventeenth round can be asked and answered in Korean, which nobody but me has seen. So it is asked again, with questions that
neither I nor the program have seen, and this time beside the command of the first reading.

**How it is read.** As the first time, with the same bench (`bench/creative_korean.py`), but for this:

1. *The questions.* A.X 4.0 Light writes 20 for each of nineteen kinds, the eight of the first reading (seed 3100) and the
   eleven new ones (seed 3101). What it is told of the new kinds was put more clearly after I had read two practice draws.
2. *Which of them count.* Qwen3 8B and Granite 4.2 8B sort. The first ten of every kind of which both are sure make the test,
   190 at most.
3. *The ear before.* The command of the first reading (commit 573837e) gets the same questions. It knows eight of the kinds, and
   on these the two are held side by side.
4. *The raters.* Apertus 8B and KORMo 10B, both with open licenses. Neither was ever asked about anything Korean here. The first
   time there were three raters, and "every rater" is easier to reach with two. So a share of this reading is not to be held
   against one of the first. That is what the command before is there for.

**What is asked.** Six things. The bench decides (`criteria`). An interval holds 95 of 100 draws of the questions.

| | asked | met when | my guess |
|---|---|---|---|
| KO1 | of all questions, those that are answered and rightly understood, as every rater that counts says | lower end above 0.50 | 0.02 |
| KO2 | what it understood asks for the same as often as the model's translation does | the difference itself above -0.10 | 0.30 |
| KO3 | its answers are correct Korean as often as the model's | the difference itself above -0.10 | 0.75 |
| KO4 | they say what was thought as often as the model's | the difference itself above -0.10 | 0.80 |
| KO5 | its answer to a question is told from its answer to another one | lower end above 0.50 | 0.90 |
| KO6 | of the kinds that the command before knew, more is rightly understood than by that one | lower end above 0 | 0.80 |

- *KO1 is the bar of the first time*, and I do not expect it. Of the last practice draws, which I read and mended the ear on, it
  takes 133 of 200 questions of the old kinds and 85 of 132 of the new ones. To take a question is not yet to understand it: the
  first time it took 0.54 of them and understood 0.26. The guesses add up to 3.6.
- *`as` and `instead`*, whether a thing would do as another, count as an answer to a question about uses, as in practice.
- *What was not heard is named now.* Where a sentence is only understood in part the command prints what it left out. For the
  raters that makes no difference: they see what was understood and say whether it asks for the same.

**What this would show.** Whether the mending helps with questions it was not mended on, and whether the new kinds can be used
in Korean at all. No person is asked.

## Outcome of the second Korean reading: five of six, and most of the rise is not the ear's merit

**What came out**, read once, on 2027-01-01, with the engine of commit f4cd8f8 and the bench of commit 2596219
(`runs/creative/korean_twice.json`). Of the six criteria five are met and one is missed. My guesses had added up to 3.6.

| | met when | my guess | measured | |
|---|---|---|---|---|
| of all questions, those answered and rightly understood, as every rater says | lower end above 0.50 | 0.02 | 0.62 [0.52, 0.72] | met |
| what it understood asks for the same as often as the model's translation does | above -0.10 | 0.30 | -0.02 [-0.06, 0.01] | met |
| its answers are correct Korean as often as the model's | above -0.10 | 0.75 | -0.03 [-0.08, 0.02] | met |
| they say what was thought as often as the model's translation | above -0.10 | 0.80 | +0.00 [-0.02, 0.02] | met |
| its answer to a question is told from its answer to another one | lower end above 0.50 | 0.90 | 0.65 [0.55, 0.75] | met |
| of the kinds it knew before, more is rightly understood than by the command of the first reading | lower end above 0 | 0.80 | +0.12 [-0.03, 0.28] | **missed** |

*Who counts.* Both raters tell right from wrong in all four questions, so both count: whether it asks for the same by 0.70 and
0.94, what is correct Korean by 0.78 and 0.84, what says the same in both languages by 0.74 and 0.86, and which question an
answer belongs to by 0.31 and 0.43. Neither says the same of nearly all lines, so both are read at even odds.

*How far the first line can be believed.* I had given it one chance in fifty, so it needs an explanation. I had reckoned with
the first time, when of what was answered half had been understood. Now it is 62 of 67. The command of the first reading got the
same questions and knows 40 of them by their kind. It answers 32 of these, 0.80, where it had answered 0.54 the first time. So
the questions are easier. Of the 32 both raters find 28 rightly understood, where it had been 38 of 79 for the three raters of
the first time. To see how much of it is the raters I put those 79 lines of the first reading before the two of now, each once
with what had been understood of it and once with what had been understood of another question. The three raters of then had
agreed on 38 of the 79. The two of now agree on 66, and all of the 38 are among them. Of the 79 wrong partners the three had let
pass none, the two let pass 6. So they are milder, and by their measure the first reading would have come to 0.45 instead of
0.26. Of the 17 real requests that had been answered they call 12 rightly understood instead of 6, and they let 4 of the 17
wrong partners pass. This is a look after the reading and changes no verdict. What is left for the mending is 33 of the 40 for
28 of the 40, and that can be chance. This is the criterion that is missed.

*By my own look it is less.* After the reading I went through the 67 and took for understood only what loses nothing that
matters. These are 42 of the hundred, 23 of the 40 questions of the old kinds and 19 of the 60 of the new ones. 22 are
understood in part or with a word that went wrong, and 3 wrongly. Both raters let pass "You burned the bus with your friend" for
a ride on a coach, "It is inconvenient" for a wheel that keeps coming off a bicycle, and "help people be repeated every morning
faster" for washing one's face in less time. I made the ear and I looked after I knew the numbers, so this is no measurement.
But it lies below the bar that the raters' count clears.

| kind | questions | answered | rightly understood by both |
|---|---|---|---|
| what if | 6 | 6 | 6 |
| why | 10 | 9 | 8 |
| designs and purposes | 10 | 9 | 8 |
| how it goes on | 10 | 10 | 8 |
| other uses | 1 | 0 | 0 |
| stories | 2 | 2 | 2 |
| poems | 1 | 1 | 1 |
| what to do | 10 | 7 | 6 |
| two things for a purpose | 1 | 0 | 0 |
| titles | 10 | 7 | 7 |
| what to find out | 2 | 1 | 1 |
| how to test it | 9 | 3 | 3 |
| the good side | 4 | 2 | 2 |
| how it feels, a sentence | 10 | 4 | 4 |
| three feelings | 3 | 2 | 2 |
| a word for a feeling | 6 | 3 | 3 |
| what moves people | 1 | 0 | 0 |
| nicknames | 4 | 1 | 1 |
| all | 100 | 67 | 62 |

*What got no answer.* Thirty-three questions. For 11 a word was not known (퇴치용, 신고당했어요, 초록불이면, 그게), for 11 the way of asking ("그
순간 어땠어?", "배울 수 있는 점이 있을까?"), for 7 the build of the sentence, and 4 failed for other reasons. The new kinds do worse: 30 of
their 60 questions are answered and 29 rightly understood for both raters, and the old ones 37 and 33 of 40.

*Which question an answer belongs to* the raters tell in 0.65 of cases, and for the model's own answers in 0.87. So what it says
in Korean fits other questions as easily as what it says in English.

*The course of it.* The questions were written and sorted between 23:52 and 00:26 on the night before, the answers were given at
00:29, Apertus read from 00:35 to 01:06 and KORMo from 01:08 to 01:44. Nothing in the engine, the bench or the lists was changed
in that time.
