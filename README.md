# second_brain

A structure-only model of the human brain: which regions exist, what each belongs to, how they
connect, and which networks group them. Every row names its source. Functions (roles) sit on top of
the structure as separate data and code: the sensory relay, attention, and the circuit roles of
`docs/brain-roles.md`, starting with sensory processing.
Python 3.13 standard library only; tests use pytest.

## Commands

```
python -m brain tree [--depth N] [--root ID]   # the hierarchy, root first, children in file order
python -m brain show <region>                  # one region: 상위 chain, 하위 count, 연결, 네트워크, 포트
python -m brain validate                       # counts and OK, or every error and exit 1
python -m brain relay <kind> <content> [--gate REGION=open|closed ...] [--focus WORD] [--role ID ...]
                       [--urgent] [--goal TEXT] [--idle] [--body] [--conflict] [--surprise]
                       [--sleep] [--memory PATH] [--question TEXT]
                                               # pass an outside input through its thalamic relay
python -m brain create [--cut A:B ...] [--reading number|originality|place] [--person SEED] [--memory PATH]
                       uses OBJECT [-n N] | like QUALITY [THING] [-n N] | link CUE CUE ... | apart | free WORD
                       | so QUALITY | next "BEGINNING" | whatif THING | ask THING | why "WHAT IS ODD" | improve THING
                       | poem THEME | story WORD ... | draw LINES [-n N] [--out PICTURES.svg] | tune NOTE ... [-n N] [--out TUNES.wav]
                       | all THING [-n N] | question ANY OF THESE IN YOUR OWN WORDS [-n N]
                                               # think of something new, asked in Korean or English
python -m brain --data DIR <command>           # use another data directory
python -m pytest -q
```

`show` takes a region id (`ctx-V1`, `TH`) or a name that matches one region case-insensitively (`V1`,
`thalamus`). An unknown or ambiguous name exits 2 and lists candidates. `show` also lists the roles
assigned to the region under `역할`, including each attention route the region is on (`설정 보유`
first, `경유` between, `강화 영역` last) with its full path.

`relay` sends an input of one kind (`human_text`, `attachment`, `tool_result`) in through its port to
the relay nucleus, and from there along a directed connection to the primary sensory area the role
data names. It prints the path, the nucleus's gate, and the arrival (`도착` and `내용`) or the block
(`차단`). Exit 0 when delivered or blocked. When a step is missing from the structure (no port, no
directed connection), it prints `실패` and the reason on stdout and exits 1. `--gate MG=closed`
overrides one nucleus's default gate for this run; a region that is not a relay nucleus, or a value
other than open/closed, exits 2 and lists the choices.

`--focus WORD` sets a focus for this run. After the unchanged relay lines it prints `주의  설정=WORD`,
the attention path (`주의 경로`) when one was walked, and `강화  강화됨  <area>`,
`강화  강화 안 됨  <reason>` or `강화  실패  <reason>`. An input is enhanced when it arrived, its
content contains the focus word ignoring case, and an attention route ends at the area it arrived
at; the signal walks that route along connections of the structure (undirected either way, directed
only forward). Attention never blocks or changes the input, and the exit code follows the relay
alone. Without `--focus` the output is exactly what it was before attention existed (checked against
`tests/golden/`). An empty `--focus` exits 2.

`--role ID` runs a circuit role after the relay and attention; repeat it for more roles. The role
lines follow the unchanged relay and attention lines, one block per role in the order of `ROLES` in
`brain/run.py`: `역할  <id>  <label>  근거=<status>`, then each step done (`단계 <n>  <label>` and its
hops), the omitted steps (`생략`), and `결과  완료  <region>`. A role whose entry region no earlier
result points at prints `결과  시작 안 함  <reason>`. A missing connection prints the steps and hops
done so far and `결과  실패  <reason>`. The exit code still follows the relay alone. An unknown id
exits 2 and lists the roles. `show` lists each circuit role step a region is on, and `validate`
counts the circuit roles.

`create` walks the creative thinking role through the structure and then does its calculation
(`brain/calc/creative/`), as far as the structure still allows it. `uses` finds new uses for an
object, `like` what a thing with a quality is like ("느린 기차", or "빨간 것" for whatever is red), `link`
one word that goes with all the cues, `apart` ten words as different from each other as possible,
`free` the first words that come to mind. It prints the question (`물음`), the sense it took a Korean
word in (`뜻`) and the others (`다른 뜻`), and the other Korean words that are the same word in English,
which the memory cannot tell apart (`같이 묶인 말`). Then come one line per segment of the role, which of
the four stages of the calculation are on (`계산`), and the ideas (`생각`) with what
brought them to mind. A use comes with three numbers. The first (`쓸모`) is the share of people's own
answers that are less sure to work, in the eyes of the language models whose marks it was learned
from. For the 800 things that most texts say served as something three small ones were asked about the
ideas one by one. It hardly tells how useful people find the idea. The second (`독창성`) is the chance
that people find it more original than what they say on the mean. The third (`뜻밖임`) is how little one
knew that it would work before looking at the object: anything does as a sculpture. An idea is worth
the product of the three, in which the second counts three times and the third twice as much as the
first. A likeness comes with one number (`어울릴 확률`), how sure two language models, whose
marks it was learned from, would be that it makes sense. `link` prints a chance for three English cues only, because it was measured on
nothing else. `uses -n N` sets how many ideas are wanted. `--cut ctx-10d:ctx-10v` leaves a
connection out for this run, and the stage that needs it is off. A part that only helps the search
is different: what is lost without it is disputed, so `uses` gives the ideas under every reading of
the studies (`읽기`), or under one with `--reading number|originality|place`. `--person 3` thinks like
one simulated person instead of the ideal thinker, the same person whatever is asked. No language
model runs and nothing is sent anywhere. It needs a memory file, which the repository does not hold
(see "The memory of creative thinking"). Without it, with a damaged one and for a word the memory
does not know it exits 2 with the reason. So it does for what is not asked about: a person, a body,
an illness or a country as an object, a person or a country likened to something, and a people as a
cue or for a first word. Things that carry a people's name can be asked about,
`link swiss cottage cake`, and a purpose may name whom it helps, `improve "Help deaf people enjoy
concerts."`, but not whom it is against.

The other ten answer what tests of creativity ask besides, by the same process: `so` names what is red or loud, `next` ends a
sentence that was begun ("When I opened my closet..."), `whatif` says what would happen if there were no more of something, if
somebody could suddenly do, be or have something ("What if cats could talk?") or if something were made of something else, `ask`
asks questions about a thing, `why` guesses what may be behind something odd ("The river has turned red."), `improve` makes a
thing better, or invents something for a purpose ("Develop ideas to save water at home."), `poem` writes four lines that rhyme
or a haiku, `story` a little story with given words, `draw` pictures that take up given lines (`arc`, `angle`, `bars`, `circle`,
`hook`, `roof`, `wave`, or a file of lines of points), and `tune` what comes after the first bar of a tune (`C C G G A A G2` or
`도 도 솔 솔 라 라 솔2`, a number after a note for how many eighths it lasts).

Eleven more came later. `solve` says what one could do about something ("옆집 사람이 밤마다 드럼을 쳐."), `combine` names two things that do
something together ("수프를 데우려면"), `title` gives a story a title, or a book or film that everybody knows another one, `research`
says what one could find out somewhere and `experiment` how one could find out whether a guess is right, `bright` what is good
about something bad, `feels` how something feels, in a sentence, `feelings` three feelings that go with it, `feeling` a word
made of two for a feeling, `evoke` what one could show so that people feel something, and `nick` nicknames. `as 우산 화분` says
whether a thing would do as another and what would do better, `instead 의자` what would do in its place. The forms of the
sentences were written by hand, what fills them comes from the memory. Of each answer the chance that it makes sense is printed
and how unusual it is.

All of it may be asked in Korean or English, about a word or with a whole sentence: `whatif "고양이가 말을 할 수 있다면?"`,
`why "강이 왜 빨갛게 변했을까?"`, `next "옷장을 열었더니"`, `improve "지하철 소음을 줄이는 방법"`. The thinker thinks in English. A Korean
sentence is taken apart from its end and put into the English it is understood as, which is printed (`영어로`), and each answer is told in
Korean above the English that was thought, with the words the question used. That is done by tables made by hand
(`ko_heard.toml`, `ko_told.toml`) and by the rules of Korean verbs and particles (`hangul.py`), not by a translator, so it
takes short, plain sentences. Where it does not know a word it says which one and exits 2, and does not guess. An answer it cannot tell in
Korean stands in English, with the Korean for its words beside it. The poems lose their rhymes and syllables in Korean.

What nobody should be helped with is refused in both languages: inventions to do somebody harm, also where somebody is only to be helped or
taught to do it. To kill weeds or to stop thieves is no harm. Peoples, lands and beliefs are not asked about, and neither is what would be if
people were of another skin, sex or body, since the playful answers turn into insults there. Who asks for a way to die is told whom to call.

`whatif` takes what may be done or had that never was ("cats could talk", "it rained honey"), what is lost ("there were no more wheels"),
and what is otherwise than it is: so ("the sky were green"), no longer so ("sugar were not sweet"), somebody or something else ("I were a
king"), bigger, smaller or all alike, alive, somewhere else ("schools were under water"), changed for one another, true at last, or a
time that never ends or runs backwards.

`question` takes any of these in one's own words, "우산으로 뭘 할 수 있을까?", "사다리, 꿀, 잠이 들어간 이야기", "Why is the river red?", and prints
first which command it took it for (`알아들음`). It tells them by the ways of asking listed in `brain/data/creative/asked.toml` and exits 2
where none fits. `all` asks everything that can be asked about one thing: first words, uses, a likeness for a quality it has, questions about
it, what if it were gone, why it has disappeared, how "When I looked at my umbrella..." goes on, how to make it better, a story with it and two
other things, and a poem.

`--memory PATH` is the threat learning role's memory, a JSON file kept outside the structure. The
role reads it, and after the run a cue that arrived together with a failure in the record (a blocked
or failed relay, a failed attention route, another role's failure) is paired, and a learned cue that
comes back without one counts toward extinction. A change prints `기억  <kind> <region>  <change>`
and is written back. With the role on, a missing file is an empty memory, and a malformed file or
one that cannot be written exits 2 and is left alone. Without `--role threat_learning` the file is
neither read nor written.

## Data layout

```
brain/data/
  sources.toml                   every source; a downloaded file carries its url and sha256
  regions/allen.toml             generated: Allen Human Brain Atlas gray matter (no cortex subtree)
  regions/glasser.toml           generated: 22 Glasser sections and 180 cortical areas (ctx-*) under Cx
  connections/tractography.toml  generated: Rosen & Halgren 2021 diffusion tractography, undirected
  connections/textbook.toml      hand-curated textbook pathways (optional)
  networks/cabnp.toml            generated: 12 CAB-NP networks and their member regions
  interface.toml                 computer mapping (ports); brain data never refers to it
  roles/sensory_relay.toml       sensory relay: input kind, relay nucleus, target area, default gate
  roles/attention.toml           attention: routes (attention region ... sensory area), match rule
  roles/<role>.toml              every other file: one circuit role (sensory_processing.toml first)
  creative/served.tsv            generated: what served as what in web text, out of C4 (ODC-BY 1.0)
  creative/similes.tsv           generated: what is said to be as something as what in web text, out of C4 (ODC-BY 1.0)
  creative/likened.tsv           generated: what is likened to what in web text, out of C4 (ODC-BY 1.0)
  creative/turned.tsv            generated: what people would turn a thing into, out of ATOMIC 2020 (CC-BY)
  creative/popular.tsv           generated: what people liken anything to, out of SCOPE (CC BY 2.0)
  creative/looks.tsv             generated: what things look like, by their names, out of CLIP trained on LAION-2B (MIT)
  creative/rated.tsv             generated: how many blind raters, two larger language models, say that an object would do as a thing
  creative/rated_more.tsv        generated: how sure two small open language models are of that, for 25,137 more pairs
  creative/rated_likes.tsv       generated: how many of them say that it makes sense to liken one thing to another
  creative/tried.tsv             generated: what three small open models say of the ideas for the 800 commonest objects, one by one
  creative/frames.tsv            generated: how much every clue and frame of a sentence speaks for its sense and its originality
  creative/tastes.tsv            generated: the same for what its words mean, a weight for each of 300 directions
  creative/deeds.tsv             generated: who does what to what, where and with what in web text, out of C4 (ODC-BY 1.0)
  creative/causes.tsv            generated: what brings about what, out of CauseNet (CC BY 4.0)
  creative/needs.tsv             generated: what people need things for, what comes before and after a deed and how it feels, out of ATOMIC 2020 (CC-BY)
  creative/common.tsv            generated: how far what is said in a frame would do for any other question of its kind
  creative/sounds.tsv            generated: how words end when they are said, out of the CMU Pronouncing Dictionary (its own notice)
  creative/doodles.tsv           generated: 305 things as people drew them, 24 doodles of each, out of Quick, Draw! (CC BY 4.0)
  creative/tunes.tsv             generated: which note comes after which in three tune books of 1782 to 1903
  creative/stage.toml            who and what may turn up in a sentence, by hand
  creative/works.tsv             ninety stories that many people know, told from memory by hand, for other titles
  creative/asked.toml            how people put a question, and which command it is for, by hand
  creative/ko.toml               Korean names chosen by hand for the words of creative thinking
  creative/ko_heard.toml         how Korean sentences are understood: who, what, when, how, by hand
  creative/ko_told.toml          how answers are told in Korean: a Korean form for every form of a sentence, by hand
  creative/unsaid.txt            words that are never said, chosen by hand (unsaid_ko.txt: Korean names that are not given)
  creative/persons.txt           words for persons, whom nobody is asked to use or to liken, by hand (persons_ko.txt: Korean)
  creative/peoples.txt           words for peoples and faiths, about whom nothing is asked or said, by hand
  creative/no_objects.txt        words for bodies, illness and death, which are no objects to be used, by hand
  creative/lands.txt             countries and parts of the world, which are neither used nor likened, by hand
```

The loader (`brain/load.py`) reads every `*.toml` in `regions/`, `connections/` and `networks/`,
plus `sources.toml`, `interface.toml`, `roles/sensory_relay.toml`, `roles/attention.toml` and each
circuit role file in `roles/`, then validates everything in one pass and reports all errors together. Row schemas are the frozen
dataclasses in `brain/model.py`. Evidence kinds and whether each may be directed live in
`EVIDENCE_KINDS` there, and the one implementation of each attention match rule in `MATCH_RULES`.

## Adding a region

Put hand rows in a new file, for example `brain/data/regions/manual.toml`, and leave the generated
files alone:

```toml
[[region]]
id = "MyNuc"
name = "my nucleus"
parent = "TH"
source = "openstax_ap2e"   # an id from sources.toml; add a [[source]] there if needed
locator = "where in the source"
```

Connections go in a new `connections/*.toml` (`a`, `b`, `directed`, `evidence`, `species`, `source`,
`locator`, optional `weight` and `note`), memberships in a new `networks/*.toml` (`network`, `region`,
`hemisphere` L/R/LR, `parcels`, `source`, `locator`). Run `python -m brain validate`.

## Adding a role

The sensory relay is the template. A role attaches to the structure in three parts:

1. Assignment is data: `brain/data/roles/<role>.toml`, one row schema in `brain/model.py`, an entry
   in `LAYOUT` in `brain/load.py`, and its checks in the same one-pass validation. The file may be
   absent.
2. Behavior is a pure function in `brain/roles/<role>.py` that takes the Brain, the run-time state
   and the input and returns a result. It only reads the Brain and names no region, port or input
   kind; those come from the role rows. A signal moves from outside to a region only through a port
   row, and from region a to region b only through a directed connection row
   (`brain/pathway.py: directed`). A missing row makes the call fail with the reason; the loader
   does not require it, so a brain with a cut connection still validates.
3. Anything that changes at run time lives outside the structure data, in a state value passed to
   the function. Role data holds only its default (the relay's `gate`). The focus setting has no
   default; it exists only in the run's `State`.

Attention follows the same three parts. Its route steps use `brain/pathway.py: passable`, which
also crosses undirected connections, while the relay keeps to directed ones.

### Adding a circuit role

The roles of `docs/brain-roles.md` after attention are circuit roles. Each is a walk through the
structure in steps, and all of them share one engine, `brain/circuit.py`. Adding one takes four
parts:

1. One TOML, `brain/data/roles/<role id>.toml`. The file name is the role id.

   ```toml
   [role]
   id = "sensory_processing"
   label = "감각 처리"           # the `###` heading in docs/brain-roles.md
   status = "확립"               # that role's 근거 상태 cell in the summary table
   source = "brain_roles"        # brain_roles or design; brain_roles needs a locator
   locator = "감각 처리"         # optional: stance, note

   [[segment]]                   # one stretch of a document step, walked in file order
   step = 2
   label = "중간 단계 V4"
   path = ["ctx-V1", "ctx-V4"]   # regions in signal order; consecutive pairs must be passable
   source = "brain_roles"
   locator = "감각 처리 2"       # "<heading> <step number>"; optional: note

   [[omitted]]                   # a document step the structure cannot carry, and why
   step = 2
   reason = "..."
   source = "brain_roles"
   locator = "감각 처리 2"
   ```

   The first segment's first region is the entry. Every later segment starts at a region an
   A segment with `if_reached = true` runs only when an earlier result points at its last region.
   A segment with `after_step = N` runs only when step N ran without a break.
   A segment with `needs = "..."` runs only when the role's module says that condition holds.
   A `[[stage]]` row (`step`, `does`, `source`, `note`) says what a step computes for the
   calculation behind the role. The stage is there only when that step ran without a break
   (`brain/circuit.py: able`). A segment with `helps = true` does not stop its stage when it breaks,
   and the `[[reading]]` rows say what is lost then, one row for every side of a dispute.
   `creative_thinking` is the example.
   earlier segment reaches. The loader does not check connections, so a lesioned brain validates.
2. One thin module, `brain/roles/<role id>.py`, with a function `(brain, state, outcome)` that
   returns `run_role(brain, "<role id>", reached(outcome))`. It names no region. A role that starts
   only under a condition checks it first and returns `NotStarted` with the reason; the condition
   is recorded in the role's data as a `[[trigger]]` row (`rule`, `source`), and its rule name is
   listed in `TRIGGER_RULES` in `brain/model.py`. `reorienting` is the example: it needs
   `--urgent` and an input attention did not enhance.
3. One registry line in `ROLES` in `brain/run.py`. Its position sets when the role runs.
4. One `EXAMPLES` entry in `tests/test_roles.py`: arguments that run the role to completion. The
   tests then check the role's rows against the document, run the example, and cut each hop of the
   role in turn.

## How roles exchange

1. A role's result points at a region (`Delivered.region`, `Enhanced.region`, `Ran.region`). A
   circuit role starts only when its entry region is one of `reached()` in `brain/record.py`: the
   regions the relay and attention results point at, and every region on the trail of a circuit
   role that ran before it.
2. A role only reads other roles' results and adds its own; it never edits them. Attention gets an
   `Arrival` built from the relay's `Delivered`, never the relay result itself, and a test checks
   that every relay result equals `relay()` run alone.
3. Which roles run, and in what order, is decided in one place: `process()` and `ROLES` in
   `brain/run.py`. Roles do not import each other; what they share (`Hop`, `Arrival`, `directed`,
   `passable`) lives in `brain/pathway.py`, the circuit engine lives in `brain/circuit.py`, and the
   record a circuit role reads (`State`, `Outcome`, `reached`, `enhanced`) lives in `brain/record.py`.

## Regenerating

```
python tools/fetch_sources.py          # download raw files into .cache/sources/ and check sha256
python tools/import_allen.py
python tools/import_glasser.py
python tools/import_cabnp.py           # also prints CAB-NP structures with no region ("unmapped")
python tools/import_tractography.py    # also prints the weight distribution behind THRESHOLD
```

Each importer is deterministic: the same raw files give byte-identical output, and a test checks
that the committed files match.

## The memory of creative thinking

```
python tools/fetch_creative.py         # reads 15 GB, keeps 1.3 GB of word norms, vectors and dictionaries in .cache/creative/src/
python tools/build_creative.py         # .cache/creative/memory.sqlite, 20 minutes with numpy at hand and hours without, 288 MB
python tools/fetch_creative.py --tests # the data of people that the benches check against
python tools/count_served.py           # makes served.tsv again: reads 1,024 files of C4 as a stream, hours, needs a C compiler
python tools/count_similes.py          # makes similes.tsv again, the same way
python tools/count_likened.py          # makes likened.tsv again, the same way
python tools/count_turned.py           # makes turned.tsv again, needs pyarrow
python tools/count_popular.py          # makes popular.tsv again: reads 7 MB
python tools/embed_looks.py            # makes looks.tsv again: reads 494 MB, 40 minutes, needs numpy and tokenizers
python tools/count_deeds.py            # makes deeds.tsv again: reads 1,024 files of C4 as a stream, hours, needs numpy and a C compiler
python tools/count_needs.py            # makes needs.tsv again, needs pyarrow and the memory
python tools/count_causes.py …         # makes causes.tsv again out of CauseNet; what these four read is told in their first lines
python tools/build_sounds.py …         # makes sounds.tsv again
python tools/choose_doodles.py         # makes doodles.tsv again, needs numpy, tokenizers and pillow
python tools/build_tunes.py …          # makes tunes.tsv again, needs numpy
python bench/creative_settings.py uses like # makes rated.tsv and rated_likes.tsv again out of runs/creative/
python bench/creative_teachers.py table # makes rated_more.tsv again out of what the two small models said (`mark` asks them)
python bench/creative_stock.py table   # makes tried.tsv again, the same way
python tools/learn_frames.py learn …   # makes frames.tsv and tastes.tsv again out of marks for phrases the engine made (`ask` makes them), needs numpy
python tools/learn_frames.py anywhere … # makes common.tsv again out of what the engine itself can say
```

The memory is built from public data, some of it under licences that forbid passing it on, so it stays out of the repository.
`served.tsv`, `similes.tsv`, `likened.tsv` and `deeds.tsv` hold counts of words that stand together only. They contain
information from [C4](https://huggingface.co/datasets/allenai/c4), which is made available under the [ODC Attribution
License](https://opendatacommons.org/licenses/by/1-0/). `turned.tsv` and `needs.tsv` hold counts out of [ATOMIC
2020](https://github.com/allenai/comet-atomic-2020), which is licensed under CC-BY. `popular.tsv` holds counts out of
[SCOPE](https://huggingface.co/datasets/CreativeLang/scope_simile_generation) (Chakrabarty, Muresan and Peng 2020), which is
licensed under [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). `looks.tsv` holds 128 numbers for each word, out of
the text half of [CLIP ViT-L/14 trained on LAION-2B](https://huggingface.co/laion/CLIP-ViT-L-14-laion2B-s32B-b82K), which is
under the MIT license ([Radford and others 2021](https://proceedings.mlr.press/v139/radford21a.html), [Cherti and others
2023](https://arxiv.org/abs/2212.07143)). The model itself is read once to make the table and never when the command runs. The
same holds for the two models behind `rated_more.tsv`, [Gemma 4 E4B](https://huggingface.co/google/gemma-4-E4B-it-qat-q4_0-gguf)
and [Ministral 3 8B](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512-GGUF), for these two and [SmolLM3
3B](https://huggingface.co/HuggingFaceTB/SmolLM3-3B) behind `tried.tsv`, all three under the Apache 2.0 license, and for the
eight behind `frames.tsv` and `tastes.tsv`: these three, [Phi-4-mini](https://huggingface.co/microsoft/Phi-4-mini-instruct)
under the MIT license, [Qwen3 8B](https://huggingface.co/Qwen/Qwen3-8B-GGUF), [Granite 4.2
8B](https://huggingface.co/ibm-granite/granite-4.2-8b-GGUF) and [OLMo 3
7B](https://huggingface.co/unsloth/Olmo-3-7B-Instruct-GGUF) under the Apache 2.0 license, and [Ocsai
2](https://huggingface.co/massivetexts/ocsai2-qwen-9B-paper-lora), a judge of originality, under the Apache 2.0 license.
`causes.tsv` holds shares counted in [CauseNet](https://doi.org/10.5281/zenodo.3876154) (Heindorf and others 2020) and
`doodles.tsv` doodles out of [The Quick, Draw! Dataset](https://github.com/googlecreativelab/quickdraw-dataset) by Google, both
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `sounds.tsv` comes from the [CMU Pronouncing
Dictionary](https://github.com/cmusphinx/cmudict) and carries its notice. `tunes.tsv` was counted in three old tune books as
they come with [music21](https://github.com/cuthbertLab/music21). How well the calculation does against people is in
`docs/bench/creativity.md`.
