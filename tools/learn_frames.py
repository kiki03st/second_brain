"""How well the phrases of the engine make sense and how original they are, learned from marks: `frames.tsv` and `tastes.tsv` in `brain/data/creative/`.

    python tools/learn_frames.py ask .cache/creative/frames [N]     N phrases of every kind about the cues below, for marking
                                     [--only KIND=FRAME,FRAME …]    of these frames alone, where some are new
                                     [--built]                      about the questions of the building part of the test instead
    python tools/learn_frames.py ask .cache/creative/more [N] --said    what the engine says itself to other cues, with the weights it has
    python tools/learn_frames.py learn .cache/creative/frames       the weights of the clues and of the frames; needs numpy
    python tools/learn_frames.py anywhere .cache/creative/frames    how far what each frame says would do for any other question: `common.tsv`

The engine makes its phrases about cues of its own, which no test asks about, and about the questions of the building part of
`bench/cr_kinds.py`, the only ones of the test it was built by. Small open language models say of each whether it makes sense
(`bench/cr_sense.py` reads `sense.json` and writes `sense.MODEL.json`), a published judge of originality and the same models how original it is
(`bench/cr_ocsai.py` and `cr_sense.py --original`, `original.json` and `original.JUDGE.json`). What is learned is how much each clue of a phrase,
its frame and every direction in which the meaning of its words may lie speak for that, and nothing of any phrase. People's answers to the
questions of the building part have a part in it only through `CUT`, where a yes begins for a model that says yes to nearly everything, and
through `PEOPLE`, how original they are on the mean.
"""

import argparse
import json
import math
import random
import re
import statistics
import sys
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "bench")]

import cr_kinds
from brain.calc.creative.improve import MIDDLE, PURPOSES, aim, placed
from brain.calc.creative.kinds import MAKERS, imagine
from brain.calc.creative.memory import Memory
from brain.calc.creative.phrases import COMMON as COMMON_NOW
from brain.calc.creative.phrases import Made, meanings, said_in, words_of
from brain.calc.creative.stage import cast, known, named, noun
from brain.calc.creative.think import IDEAL, soft
from brain.calc.creative.words import GRAMMAR, LISTS

ROOT = Path(__file__).resolve().parents[1]
MEMORY = ROOT / ".cache" / "creative" / "memory.sqlite"
OUT = LISTS / "frames.tsv"
MARKS = ("# Learned from what small language models said of phrases the engine had made: Gemma 4 E4B, Ministral 3 8B, SmolLM3 3B, Qwen3 8B, Granite 4.2 8B, OLMo 3 7B and Ocsai 2,\n"
         "# published under the Apache License 2.0, and Phi-4-mini, published under the MIT license. Made by tools/learn_frames.py.\n")
NOTICE = "# How much every clue of a phrase and its frame speak for its sense and its worth: kind, what, clue, weight.\n" + MARKS
TASTES = ("# How much every direction of meaning speaks for the sense and the worth of a phrase whose words lie in it, and at the end where purposes lie and in what directions\n"
          "# they differ most: kind, what, a number for every direction.\n") + MARKS
NAMES = {"so": "things that are so", "next": "how it goes on", "ask": "questions", "why": "why", "improve": "designs", "poem": "poems", "story": "stories",
         "solve": "what to do", "combine": "two things for a goal", "title": "titles of a plot", "research": "what to find out", "experiment": "how to test it", "bright": "another view",
         "feeling": "words for a feeling", "feelings": "trials", "feels": "feelings", "evoke": "moving people", "nick": "nicknames"}
BETTER = "Think of an unusual way to change a {} so that it becomes better or more fun."
SLOWER = 300  # phrases of every kind for the judge of originality
EACH = 20  # answers to a cue at most where the engine says them itself
COSTS = 1.0, 0.3, 3.0  # what the weight of a frame costs, of a clue, and of a clue within a frame
TASTE = 1.0  # and of a direction of meaning
LIES, WIDE = 10, 3.0  # the directions in which purposes differ most that are told apart, and what makes their numbers about as large as those of other clues
COMMON = ("# How far what is said in a frame would be said to any other question of its kind just as well: kind, frame, share of the questions of `tools/learn_frames.py`.\n"
          "# Counted by `tools/learn_frames.py anywhere` in what the engine itself could say. Read by brain/calc/creative/phrases.py.\n")
TIMES, QUESTIONS = 8, 40  # so often each of so many questions is thought over
PARTS = 10  # so many times some of the cues are left out to see how well the marks of phrases about cues never seen are foreseen
CUT = {  # from which mark on a yes counts as one, where not at even odds: who finds sense in nearly everything says yes where it tells people's own answers best from spoilt ones
    "gemma": {"story": 1.6, "poem": 2.2},
    "ministral": {"next": None, "poem": None},  # and who cannot tell those apart does not teach the kind
    "phi": {"so": 2.3, "next": 4.6, "improve": 4.2, "story": 2.4, "poem": 3.5},
    "qwen3": {"whatif": 11.5, "feelings": 11.9, "title": 9.7, "feels": 4.5, "nick": None},
    "granite": {"feelings": 9.2, "feeling": -5.3},
    "olmo": {"feelings": None},
}
PEOPLE = {  # what a judge of originality gives people's own answers to such questions on the mean: a phrase is original that is more so than those
    "published": {"so": 3.06, "next": 2.93, "whatif": 1.6, "ask": 2.36, "why": 2.33, "improve": 2.23, "poem": 2.48, "story": 2.89,
                  "solve": 2.55, "combine": 2.58, "title": 2.57, "research": 2.08, "experiment": 2.58, "bright": 2.58, "feeling": 2.52, "feelings": 2.21, "feels": 2.46, "evoke": 2.84, "nick": 2.15},
    "gemma": {"so": 1.95, "next": 2.74, "whatif": 1.81, "ask": 1.85, "why": 1.68, "improve": 1.66, "poem": 1.55, "story": 1.57},
    "ministral": {"next": 3.21, "whatif": 2.76, "why": 2.76, "improve": 2.8, "story": 3.02},
}
LEAST = 0.01  # and how strict a judge is: next to nothing, but enough that all of them together are neither strict nor mild
CUES = {
    "so": "heavy loud sharp slow sticky cold round bright tiny old rough quiet sour fast hairy shiny dark hot flat noisy bitter light deep empty strong clean dirty long straight hollow",
    "next": """At the circus we...; When the lights went out...; My neighbor knocked on the door and...; When we were in the elevator...; On my way to the bakery...; When I looked under my bed...; The train stopped and...;
        When the farmer fed the cows...; In the middle of the night...; When the dentist opened my mouth...; When we got to the beach...; At the zoo we...; When the snow melted...;
        When I put on my shoes...; The king sat down and...; When the orchestra began to play...; When I opened the fridge...; On the first day of the vacation we...; The waiter came to tell us...; When the plane landed...;
        When my grandfather was fishing...; At the hospital they...; When the wind blew...; When I was in the bathtub...""",
    "whatif": "rain;music;electricity;hair;snow;glass;doors;paper;birds;wheels;salt;shoes;night;sugar;trees;telephones;plastic;color;wind;beds;fire;cars;cats;windows;the ability to sing;the ability to laugh;school;milk;iron;clothes;the ability to smell;the ability to dream;memory;fear;time;pain;gravity;"
              "What if cats could talk?;What if everyone could fly?;What if trees could walk?;What if clouds had strings attached to them?;What if dogs had wings?;What if people had tails?;What if the moon were made of cheese?;"
              "What if umbrellas were made of glass?;What if shoes were made of paper?;What if it rained chocolate?;What if everyone had to walk backwards?;What if dogs ruled the world?;What if people were invisible?;"
              "What if pencils could think?;What if houses were made of bread?;What if cars had legs?;"
              "What if there were only half as much water?;What if people had only half as much time?;What if there were fewer trees every year?;What if there were less light?;"
              "What if there were only half as much wind?;What if there were less and less air?;What if there were only half as much radiation?;What if there were only half as much noise?;What if there were less and less pressure?;"
              "What if it snowed every single day?;What if the dogs of the town barked all night long?;What if the party never ended?;What if everybody had the same voice?;What if all people had the same birthday?;What if there were two suns?;"
              "What if everybody had to wear a hat at work?;What if people had to sing in the elevator?;What if noses grew whenever somebody lied?;What if puppies never grew up?;What if time stopped for one hour every night?;"
              "What if day and night switched places?;What if there were only one telephone in the whole town?;What if trains cost nothing?;What if people could only whisper?;What if birds flew upside down?;"
              "What if everyone had to walk on one leg?;What if bicycles could talk?;What if houses could fly?;What if people used bicycles instead of cars?;What if spoons were replaced by forks?;What if everybody sneezed at the same time?;"
              "What if rainbows could be folded?;What if laughter could be kept in jars?;What if dragons moved in next door?;What if bread were twice as expensive?;What if the number of mosquitoes doubled?;"
              "What if houses cost only half as much?;What if people wore only red clothes?;What if children ran the hospitals?;What if the sea dried up?; What if every house had only one window?;What if people spoke only one word a day?;What if nobody knew how old they were?;What if balloons were the only way to travel?;What if the telephone had been invented a thousand years earlier?;What if umbrellas had been made for another purpose?;What if the temperature was always the same?",
    "ask": "umbrella;ladder;spoon;candle;chair;balloon;bicycle;mirror;hammer;glasses;honey;hat;piano;bridge;broom;button;rope;bucket;key;egg;tent;scarf;bell;map;bottle;drum;kite;fork;suitcase;lamp",
    "why": """The river has turned red.; Every clock in the town stops at noon.; The bread in the shop is always cold.; A baby that never cries.; All the shoes in the house have disappeared.; The piano plays at night.;
        The snow in the garden is blue.; The cows in the field are singing.; The bridge shakes every evening.; The trees in the park are getting smaller.; The moon looks bigger every night.;
        The letters in the box are wet.; The dog sleeps on the roof.; The castle smells of soap.; The windows of the church are broken.; The bus is always empty.; The sand on the beach is hot at night.; Birds follow the postman.;
        The fountain is full of coins.; The statue has moved.; The candles never go out.; The boats on the lake are stuck.;
        A tower in the desert has no door. What could it be for?; Hundreds of chairs stand on the beach every morning. What hypotheses do you have about what purpose they may serve?; A giant bell hangs under a bridge. What purpose may it serve?;
        The cows in the field love jazz. Why?; The pigeons love the old postman. Why?; The horses like the smallest of the girls best. What could be the reason?;
        The old man waters a stone every morning.; A woman keeps her shoes in the refrigerator.; The king cuts his bread with a comb.; The boy sleeps in the bathtub.; Nobody sits on the blue bench in the park.; The farmer sings to his potatoes.;
        The lights in the library go on and off all night.; The birds in the park are silent today.; The clock on the tower has stopped.; The girl feeds her bicycle.; Nobody ever eats the cake in the window.; The mayor hides his hat in the oven.; A man stands in front of the closed shop and waits.; The woman at the next table is crying.; All the lights in the house are on.; The boy carries an empty cage through the town.;
        A teapot has two spouts.;A wardrobe comes with a built-in bell.;An alarm clock is shaped like a carrot.;A ladder is made of glass.;A pillow has a pocket for a spoon.;A raincoat is made of paper.;A walking stick has a drawer full of matches.;
        The post office in our village opens only when it rains.;The hotel gives every guest a goldfish.;The school allows no pencils on Tuesdays.;The restaurant serves its soup in shoes.;The bank has a slide instead of stairs.;The boss makes everybody clap before lunch.;
        The museum closes whenever somebody laughs.;Many people hum in elevators.;People often keep old keys that fit no door.;Some people put salt in their coffee.;Most people turn the pillow over at night.;
        Some people can smell rain the day before.;A few people can wiggle their ears.;Many people yawn when somebody else yawns.;Some people shiver when they hear chalk on a blackboard.;My colleague wears a scarf in summer.;
        The woman next door sweeps the street at five in the morning.;The bus driver wears a crown.;A goat was seen wearing glasses.;A penguin is riding a scooter through the town.;A sofa was found floating on the lake.;A grand piano stands in the middle of the forest.;
        A single red shoe hangs from a street lamp.;Ants always walk in a line.;Cats can always land on their feet.;The wind always blows from the same side.;Nobody in the office ever uses the new elevator.;My uncle never takes off his hat.;The guests never touch the green soup.;A horse was found wearing rubber boots.;A frog in the pond wears a tiny bow tie.;The ducks in the park wear hats.;The moon always hides behind the same tree.;Many people sneeze when they eat mustard.""",
    "improve": """umbrella;chair;backpack;bicycle;teddy bear;bathtub;fork;tent;alarm clock;shoe;suitcase;lamp;desk;hat;bucket;Develop ideas to make school lunches healthier.;Develop ideas to save water at home.;
        Develop ideas to help old people carry their shopping.;Develop ideas to make waiting at the airport less boring.;Develop ideas to protect birds from windows.;Develop ideas to keep a kitchen clean.;Develop ideas to make children read books.;
        Develop ideas to reduce the noise of trains.;Develop ideas to help blind people cook.;Develop ideas to stop thieves from stealing bicycles.;Develop ideas to help farmers when there is no rain.;
        Develop ideas to get rid of mosquitoes in summer.;Develop ideas to keep a room cool.;Develop ideas to clean a dirty lake.;Develop ideas to keep birds away from an airport.;Develop ideas to collect rain.;Develop ideas to help people climb mountains.;
        Develop ideas to stop dust from getting into a house.;Develop ideas to fight weeds in a garden.;Develop ideas to reduce the smell of a stable.;Develop ideas to remove snow from streets.;Develop ideas to help people find lost keys.;
        Develop ideas to protect a village from floods.;Develop ideas to reduce loneliness among old people.;Develop ideas to stop bullying.;Develop ideas to reduce unemployment.;Develop ideas to prevent burglaries.;
        Develop ideas to help people save money.;Develop ideas to help people quit smoking.;Develop ideas to shorten the waiting time at the dentist.;Develop ideas to help people in wheelchairs visit castles.;
        Develop ideas to reduce the risk of falls among old people.;Develop ideas to help students concentrate.;Develop ideas to increase the use of bicycles.;Develop ideas to fight corruption.;
        Develop ideas to help prisoners find work.;Develop ideas to increase the number of blood donors.;Develop ideas to help deaf people talk to strangers.;
        Develop ideas to help blind children play with a ball.;Develop ideas to help deaf people follow a play in the theater.;Develop ideas to help blind people enjoy a museum.;
        Develop ideas to increase the use of public libraries.;Develop ideas to reduce the stress of nurses.;Develop ideas to reduce the time children spend in front of screens.;
        Develop ideas to promote tourism in small villages.;Develop ideas to help people sleep better.;Develop ideas to reduce poverty in old age.;
        Develop ideas to help forgetful people take their medicine.;Develop ideas to increase the number of organ donors.;Develop ideas to reduce crime in subways.;
        Develop ideas to make people share their cars.;Develop ideas to help people with arthritis open jars.;Develop ideas to increase the number of volunteers in nursing homes.;
        Develop ideas to reduce the risk of infections at work.;Develop ideas to help people with color blindness choose clothes.;Develop ideas to reduce the consumption of sugar.;
        Develop ideas to encourage the reuse of old furniture.;Develop ideas to help people who stutter speak in public.;Develop ideas to reduce the cost of weddings.;
        Develop ideas to increase the trust between neighbors.""",
    "poem": "winter friendship hope anger music rain silence fear home love freedom time sleep summer war patience luck truth hunger night".split(),
    "story": """ladder-honey-sleep key-ocean-laugh violin-snow-hide clock-soup-dance shoe-moon-steal bridge-secret-whisper king-potato-fly candle-map-run hat-thunder-swim mirror-bread-forget bell-shadow-climb egg-train-cry
        umbrella-desert-wait button-star-paint letter-goat-drive tower-milk-jump doctor-kite-dig garden-robot-sing boat-pillow-argue wind-spoon-win silence-bakery-borrow
        envy-ticket-climb peace-engine-forget month-hour-travel hope-habit-dance profit-ghost-empty coffee-tea-pour patience-tunnel-agree doubt-prize-send law-shadow-refuse""".split(),
    "solve": """Your roommate plays the trumpet every night and you cannot sleep.; You want to bake a cake for your sister, but you have no eggs.; Your neighbor's dog barks all day while nobody is at home.;
        You are at a wedding and notice a big stain on your shirt.; Your grandmother always gives you sweaters that you do not like.; You locked yourself out of your house and it is raining.;
        Your best friend borrows money and never pays it back.; You have to give a speech tomorrow, but you lost your voice.; Your little brother is afraid of the dark and comes into your bed every night.;
        You want to move a piano to the third floor, but there is no elevator.; Your boss calls you every weekend.; Your coworker eats your lunch out of the refrigerator in the office.;
        You want to learn to play the guitar, but you have no time.; Two of your friends had a fight and both want to come to your birthday party.; Your suitcase is too heavy for the airplane.;
        You promised to water the plants of the neighbors and forgot it. Now they are dry.; You are in a tent and it is full of ants.; Your son does not want to eat vegetables.; Your car is stuck in the mud and you have to be at work in an hour.; The lid of the jar does not come off.; Your phone is almost empty and you have to call your mother.; The key broke off in the lock.; You cannot decide whether to keep your old car or to buy a bicycle instead.;
        Nobody in your team talks to the others any more.; The employees of a small factory come late every Monday.;
        You share a flat with Tom, an old friend from school. Tom works at night and sleeps during the day. Since last month his band has been practicing in the kitchen on your only free evening. The landlord has complained twice, and the neighbors do not greet you any more. Tom says that the band is all he has. You like Tom, but you also need some quiet before your exams. You do not know what to do.;
        Maria has worked in a small bakery for six years. The owner is old and has promised Maria that she can take over the shop one day. Now the nephew of the owner has come back from abroad. He wants to turn the bakery into a coffee bar, and the owner likes the idea. Maria could begin at a big hotel, which pays more, but there she would never bake her own bread. She has to give an answer by Monday and is not sure what to do.;
        The swimming club of a small town has lost half of its members in three years. The pool is old and cold, and the coach, Mrs. Keller, refuses to change the hours. The young people go to the new gym instead. The club has no money for repairs, and the mayor wants to close the pool. The board of the club does not know what to do.;
        You and your sister Anna have been left a house by a lake. Anna wants to sell it, because she needs the money. You spent every summer of your childhood there and would like to keep it. The roof leaks, and the repairs would cost more than you earn in a year. Your parents say that the two of you should settle it. Whenever you talk about it, Anna leaves the room. You do not know what to do.;
        A theater group has been rehearsing a play for half a year. Two weeks before the first night Paul, who plays the king, forgets his lines again and again. Paul says that he is fine, but he looks tired and comes late. The other actors are angry, and one of them has threatened to leave. The director is an old friend of Paul and does not want to hurt him. The posters hang all over the town. The director is not sure what to do.""",
    "combine": """crack a nut;catch a butterfly;water a plant during the vacation;keep soup warm;carry a cat to the doctor;dry wet shoes;clean a chimney;wake somebody up;mark a trail in the forest;play music at a party;
        protect a tent from the rain;hang up a picture;send a secret message;entertain a baby;light a dark room;cool a drink;scare a bear;cross a small river""",
    "title": """An old fisherman finds a bottle with a letter in it. He sails across the sea to find the girl who wrote it.; A baker gives bread to a hungry dog every morning. One day the dog saves the bakery from a fire.;
        Two brothers build a rocket in the garden. Their mother thinks it is a chicken coop.; A king cannot sleep, because somebody laughs in the castle every night. At last he finds a mouse that reads his letters.;
        A piano is delivered to the wrong house. The family keeps it and nobody can play it, until the grandfather sits down.; A detective loses his glasses and arrests the wrong man. The man turns out to be a thief.;
        The snow does not melt in one village. The children are happy, the farmers are not.; A nurse learns to dance at sixty. She wins a contest and gives the prize away.;
        A boy plants a button in the garden. In spring a shirt grows there.; A train stops in the middle of the desert and the passengers begin to build a town.;
        An actor forgets his text on the stage and tells the story of his life instead.; A clockmaker builds a clock that runs backwards. People wait in line to be young again.""",
    "research": """You come to a town where all the clocks are wrong.; You find a cave full of old paintings.; Scientists have built a machine that can smell.; You find a valley in which no flower blooms.; You meet children who have never seen snow.; You find an old clock that runs backwards.; You find a boat in the middle of the desert.; You study a bridge that hums in the wind.; Somebody gives you a stone that glows in the dark.; You find a piano on the top of a mountain.; You come to a city where nobody owns a key.; There is a street where no dog ever barks.; You find a tower that has no door.; You discover a forest in which no bird sings.;
        You meet a family that has lived on a ship for a hundred years.; There is a village on a mountain where nobody ever laughs.; You find an old library under the desert.; A new animal has been found under the city.;
        You visit a school where the children teach the teachers.; There is a town in which it has not rained for fifty years.; You get to know people who live in trees.; You may spend a night alone in a museum.;
        A volcano has come up in the middle of a lake.; You come to a castle where nobody sleeps.; You notice that the birds in your garden sing at night.; All the trees on the hill grow in the same direction.; You find a stone that floats on water.; You land on a moon with two suns in the sky.;
        You find a lake under the ice.; You come to a swamp that hums.; You find a garden behind a waterfall.; You walk through a canyon in which it is never quiet.""",
    "experiment": """You think that cows give more milk when they hear music.; You think that people are more honest in the dark.; You believe that dogs know when their owner is coming home.;
        You think that children learn better when they stand.; You suspect that the coffee at work makes people nervous.; You think that plants grow faster when somebody talks to them.; You believe that red cars drive faster.;
        You think that bread keeps longer in a wooden box.; You think that old people sleep less when the moon is full.; You suspect that your neighbor is a spy.;
        You think that people buy more when the shop smells of bread.; You think that goldfish recognize faces.; You think that people who sing are rarely sick.; You believe that plants can feel music.; You think that left-handed people are better at drawing.""",
    "bright": """You missed your train.; It rains on the first day of your vacation.; Your phone fell into the toilet.; You have to work on your birthday.; Your cake burned.; You lost your wallet.;
        The elevator is broken and you live on the tenth floor.; Nobody came to your party.; Your car does not start in the morning.; You broke your arm.; Your favorite restaurant has closed.; Your flight is five hours late.;
        You did not get the job.; Your neighbor has bought a drum.; Your computer deleted your work.; You are sick on the day of the concert.; Your brother always comes late.; Your roommate never washes the dishes.; Your aunt talks all the time.""",
    "feeling": "anger;happiness;envy;shame;hope;boredom;pride;loneliness;curiosity;gratitude;fear;jealousy;nostalgia;relief;disappointment;love;sadness;confusion",
    "feelings": """You leave your old school for the last time.; You find a letter from your grandmother in an old book.; You missed the last bus home.; Your best friend moves to another city.;
        You have to speak in front of two hundred people.; You win a race.; You break the favorite vase of your grandmother.; A stranger smiles at you on the bus.; You are alone at home and hear steps on the stairs.;
        You get lost in a big city.; Your team loses the final.; You wait for the doctor.; Somebody takes your parking space.; You get a present that you do not like.; You forgot the birthday of your mother.""",
    "feels": """You leave your old school for the last time.; You find a letter from your grandmother in an old book.; You missed the last bus home.; Your best friend moves to another city.;
        You have to speak in front of two hundred people.; You win a race.; You break the favorite vase of your grandmother.; A stranger smiles at you on the bus.; You are alone at home and hear steps on the stairs.;
        You get lost in a big city.; Your team loses the final.; You wait for the doctor.; Somebody takes your parking space.; You get a present that you do not like.; You forgot the birthday of your mother.""",
    "evoke": "curious;scared;proud;nostalgic;disgusted;nervous;jealous;bored;confused;relaxed;hopeful;embarrassed",
    "nick": "umbrella;bed;sandwich;ladder;cat;bicycle;coffee;lamp;shoe;refrigerator;cloud;carpet;mattress;toothbrush;cheese;bus;garden;snow;scissors;hat",
}


# For the second time, when the engine picks itself: what it wrongly takes for good shows only there.
MORE = {
    "so": "warm smooth narrow expensive dangerous slippery elegant salty invisible lazy crooked tall",
    "next": """When we opened the old chest...; The bus driver turned around and...; When I looked out of the window...; When the doorbell rang...; As soon as the curtain went up...; On the farm of my uncle we...;
        When the ship reached the island...; At the museum we...; When the baby started to cry...; In the middle of the football match...; When the lion yawned...; When we sat around the campfire...""",
    "whatif": "the moon;bridges;shadows;soap;chairs;bees;"
              "What would be the result if the wind never blew again?;What would be the result if nobody could laugh any more?;What would be the result if there were no more weekends?;What would be the result if nobody could tell lies any more?;"
              "What would be the result if people no longer needed clothes?;What would be the result if nobody could swim any more?;What would be the result if there were no more sound?;What would be the result if nobody felt pain any more?;"
              "What would be the result if there were no more secrets?;What would be the result if there were no more summer?;What would be the result if nobody could dance any more?;What would be the result if people had no more dreams?;"
              "What if horses could paint?;What if people had wings?;What if roads were made of rubber?;What if children were in charge of the world?;"
              "What if there were only half as much music?;What if there were fewer bees every year?;What if there were less and less paper?;"
              "What if winter never ended?;What if everybody looked exactly alike?;What if there were two moons?;What if people had to pay for every word?;What if every joke turned somebody's hair green?;What if there were only one tree left?;"
              "What if ice cream cost nothing?;What if cats could walk only sideways?;What if cars could talk?;What if people used umbrellas instead of hats?;What if everybody laughed at once?;What if music could be poured into bottles?;"
              "What if a giant moved in next door?;What if coffee were three times as expensive?;What if cows ran the post office?; What if every family had only one spoon?;What if nobody knew what time it was?;What if letters were the only way to talk?;What if the wheel had been invented a hundred years ago?;What if chairs had been invented for a different reason?;What if the wind never changed?",
    "ask": "bench;violin;glove;sponge;telescope;pillowcase;whistle;teapot;fence;crown",
    "why": """You notice that all pigeons in the square look the same way. What hypotheses do you have about the reason?; All the cats of the village meet at the well at midnight. Why?; The children in one class never get sick. What could be the reason?;
        Your neighbor paints the house in a new color every week. What hypotheses do you have about the reason?; The clocks in the station run backwards. Why?; Every tree on the island leans to the left. What could be the reason?;
        The baker gives away all the bread on Mondays. Why?; The frogs in the pond have stopped croaking. What hypotheses do you have about the reason?; Dogs never go near the old mill. What could be the reason?;
        The people of a town walk backwards on Sundays. What hypotheses do you have about the reason?; A whole street smells of oranges in the morning. Why?; The horses refuse to leave the stable. What could be the reason?;
        All the spoons in the restaurant are bent. What hypotheses do you have about the reason?; The fishermen come home with empty nets every day. Why?; The flowers in front of one house bloom in the snow. What could be the reason?;
        A road in the desert is wet every morning. Why?; The footprints in the sand stop in the middle of the beach. What hypotheses do you have about the reason?; All mirrors in the hotel are covered. What could be the reason?;
        The old man at the station waves at every train. Why?; The sheep on the hill stand in a circle. What hypotheses do you have about the reason?;
        There is a staircase in the middle of a field, and it leads nowhere. What purpose may it serve?; A thousand mirrors hang in the trees of a forest. What could they be for?; The cats of the street love one of the benches. Why?;
        All bees love the new gardener. What could be the reason?;
        The teacher irons the newspaper every morning. Why?; The baker hides the bread under the bed. What could be the reason?; The pirate brushes his teeth with a feather. Why?; Nobody ever opens the red door. What could be the reason?;
        The queen talks to the moon every night. Why?; The dentist eats lunch on the roof. What hypotheses do you have about the reason?; The well in the yard has disappeared. Why?; The gardener wraps the trees in blankets. What could be the reason?; The teacher wears two different shoes.; The dog does not want to go home.; There is a ladder in the middle of the forest.""",
    "improve": """umbrella stand;kettle;wheelbarrow;pencil case;sofa;Develop as many design ideas as you can to help tourists find their way.;Develop as many design ideas as you can to make offices less stressful.;
        Develop as many design ideas as you can to help children fall asleep.;
        Develop as many design ideas as you can to help people remember birthdays.;Develop as many design ideas as you can to make long car journeys less boring for children.;
        Develop as many design ideas as you can to protect bees.;Develop as many design ideas as you can to save electricity in hotels.;Develop as many design ideas as you can to reduce the noise in restaurants.;
        Develop as many design ideas as you can to help new neighbors meet.;Develop as many design ideas as you can to increase the number of visitors of a museum.;Develop as many design ideas as you can to stop graffiti on walls.;
        Develop as many design ideas as you can to help deaf people enjoy concerts.;Develop as many design ideas as you can to make voting easier.;Develop as many design ideas as you can to reduce shoplifting.;
        Develop as many design ideas as you can to reduce the number of stray dogs.;Develop as many design ideas as you can to make politicians honest.;Develop as many design ideas as you can to increase the interest in opera.;
        Develop as many design ideas as you can to make taxes less complicated.;Develop as many design ideas as you can to make public toilets cleaner.;Develop as many design ideas as you can to prevent fires in forests.;Develop as many design ideas as you can to improve the taste of medicine.""",
    "poem": "moonlight courage spring laughter memory rivers".split(),
    "story": "window-secret-bake island-letter-dig king-shoe-sneeze snow-clock-lend garden-ghost-count train-apple-sing".split(),
    "solve": """Your upstairs neighbor walks around in heavy shoes every morning.; You want to paint the ceiling, but you have no ladder.; Your daughter lost her favorite doll on the train.; You have to wait four hours at the airport.;
        Your friend always comes too late.; It is very hot and your fan is broken.; Your cat scratches the new sofa.; You want to give a party, but your apartment is very small.; The heating does not work and guests are coming tonight.; Your shoelace tore right before the race.; The printer does not print your ticket.""",
    "combine": "open a bottle;catch a mouse;collect rain;carry eggs home;amuse a child on a long drive;keep birds away from a cherry tree;sweep up broken glass;make a tent for one night",
    "title": """A gardener falls in love with a scarecrow. In autumn the scarecrow walks away.; Three old women rob a bank to save their choir. The policeman sings in the same choir.;
        A lighthouse keeper turns off the light for one night. In the morning a ship lies in his garden.; A girl finds a key that opens every door except her own.; A dog inherits a hotel. The guests have to sleep on the floor.;
        A postman reads all the letters before he brings them. One day a letter is about him.""",
    "research": "You come to a village where everybody has the same name.; You find a staircase that leads into the sea.; Somebody has built a house without windows.; You meet a man who has not eaten for a year.; A park has appeared in the city overnight.; The bees in one garden make blue honey.; The cats of the village never cross the bridge.; Every evening the lights in the old factory go on.",
    "experiment": "You think that chickens lay more eggs when they are happy.; You believe that people walk faster in the rain.; You think that yellow classrooms make children awake.; You suspect that your clock is slower at night.; You think that ants can count.; You believe that soup tastes better out of a big bowl.; You think that coffee makes people talk more.; You believe that octopuses can count.",
    "bright": "Your umbrella broke in the storm.; You have to move out of your apartment.; Your sweater shrank in the wash.; You are stuck in a traffic jam.; The power went out in the evening.; Your dog ate your homework.; You came last in the race.; Your boss forgets your name.; Your neighbor is very nosy.",
    "feeling": "guilt;delight;impatience;homesickness;tenderness;despair",
    "feelings": "You move into your first apartment.; Your dog runs away.; You sing in front of the whole school.; You find money on the street.; Your little brother is born.; You have to say sorry to a friend.",
    "feels": "You move into your first apartment.; Your dog runs away.; You sing in front of the whole school.; You find money on the street.; Your little brother is born.; You have to say sorry to a friend.",
    "evoke": "worried;grateful;suspicious;excited;lonely;calm",
    "nick": "broom;candle;chair;egg;piano;rain;glove;tree",
}


def cues(kind: str, of: Mapping[str, str | list[str]] | None = None) -> list[str]:
    given = (of or CUES).get(kind, "")
    if isinstance(given, str):
        given = given.split(";") if ";" in given else given.split()
    return [" ".join(c.split()) for c in given]


def built(kind: str) -> list[str]:
    """The questions of the building part, where the data of the test are here."""
    name = "what if" if kind == "whatif" else NAMES[kind]
    try:
        return [q for q in cr_kinds.questions(name, confirm=False) if q != "choice"]  # poems about what one liked
    except FileNotFoundError:
        return []


def sampled(memory: Memory, kind: str, many: int, only: Collection[str] = (), about: str = "", asked: Collection[str] | None = None) -> list[tuple[str, Made]]:
    """Phrases of all frames alike, or of `only` some, the easy ones and the far ones, to all cues or to those `about` something, or to those `asked`. A thought
    that goes on is taken for one of its tail, "+film"; "+" alone stands for all of them."""
    rng, each = random.Random(f"frames {kind}{about}"), {}
    for cue in [c for c in (cues(kind) if asked is None else asked) if re.search(about, c)]:
        for m in {m.text: m for m in MAKERS[kind](memory, cue, rng)}.values():
            if not only or m.tail and ("+" in only or m.tail in only) or not m.tail and m.way in only:
                each.setdefault(m.tail or m.way, {}).setdefault(cue, []).append(m)
    out = []
    for way, by_cue in sorted(each.items()):
        lists = []
        for cue, made in by_cue.items():  # half by how easily they come to mind, half by chance
            made.sort(key=lambda m: (-m.strong, m.text))
            half = made[: max(1, len(made) // 4)]
            lists.append([(cue, m) for pair in zip(rng.sample(half, len(half)), rng.sample(made, len(half))) for m in pair])
        rng.shuffle(lists)
        turn = [x for k in range(max(map(len, lists))) for l in lists if k < len(l) for x in [l[k]]]
        out += list({(cue, m.text): (cue, m) for cue, m in turn}.values())[: many // len(each)]
    return out


def said(memory: Memory, kind: str, many: int) -> list[tuple[str, Made]]:
    """What the engine says itself to other cues."""
    asked = cues(kind, MORE)
    return [(cue, a.made) for cue in asked for a in imagine(memory, kind, cue, IDEAL[kind], enough=min(EACH, max(1, many // len(asked))))]


def ask_all(memory: Memory, folder: Path, many: int, only: Mapping[str, Collection[str]] | None = None, itself: bool = False, about: str = "", test: bool = False) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for kind in MAKERS:
        if only and kind not in only:
            (folder / f"{kind}.json").write_text("[]", encoding="utf-8")
            continue
        made = said(memory, kind, many) if itself else sampled(memory, kind, many, [w for w in (only or {}).get(kind, ()) if w], about, built(kind) if test else None)
        rows = [{"cue": cue, "text": m.text, "way": m.way, "strong": round(m.strong, 4), "clues": {c: round(x, 4) for c, x in m.clues.items()}} for cue, m in made]
        (folder / f"{kind}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
        print(kind, len(rows), "phrases,", len({r["way"] for r in rows}), "frames")


def question(kind: str, cue: str, way: str) -> tuple[str, str]:
    """What the raters are told was asked: the kind by its name in `bench/cr_sense.py`, and the question."""
    if kind == "whatif" and " if " in cue:
        return "what if", cue
    if kind == "whatif":
        return "what if", f"What would be the result if everyone suddenly lost {cue}?" if cue.startswith("the ability") else f"What would be the result if there were no more {cue}?"
    if kind == "improve" and not way.startswith("goal"):
        return "things made better", cue
    return NAMES[kind], cue


def lists(folder: Path, many: int) -> None:
    """All phrases for the raters of sense, up to `many` of every kind, all frames alike, for the slower judge of originality."""
    every = {kind: json.loads((folder / f"{kind}.json").read_text(encoding="utf-8")) for kind in MAKERS}
    asked = [[*question(kind, r["cue"], r["way"]), r["text"]] for kind, rows in every.items() for r in rows]
    (folder / "sense.json").write_text(json.dumps(asked, ensure_ascii=False), encoding="utf-8")
    rng, asked = random.Random("original"), []
    for kind, rows in every.items():
        ways: dict[str, list] = {}
        for r in rows:
            name, q = question(kind, r["cue"], r["way"])
            ways.setdefault(r["way"], []).append([name, BETTER.format(q) if name == "things made better" else q, r["text"]])
        for way in sorted(ways):
            asked += rng.sample(ways[way], min(len(ways[way]), max(12, many // len(ways))))
    (folder / "original.json").write_text(json.dumps(asked, ensure_ascii=False), encoding="utf-8")


def rows(kind: str, folder: Path, what: str) -> list[tuple[dict, float, str]]:
    """The phrases of a kind with what every judge says of them, 0 to 1. For sense that is how sure it is of a yes. For originality it is how far the phrase
    stands above what people say on the mean, in standard deviations of the judge's marks for the phrases and on the scale of `soft`. A cue that is
    not among those above does not count: some were taken out because they came near to what a test asks."""
    mine = {*cues(kind), *cues(kind, MORE), *built(kind)}
    every = [(r, *question(kind, r["cue"], r["way"])) for r in json.loads((folder / f"{kind}.json").read_text(encoding="utf-8")) if r["cue"] in mine]
    asked = [(name, BETTER.format(q) if what == "worth" and name == "things made better" else q, r["text"]) for r, name, q in every]
    out = []
    for path in sorted(folder.glob(f"{'sense' if what == 'sense' else 'original'}.*.json")):
        marks = {tuple(a): x for *a, x in json.loads(path.read_text(encoding="utf-8"))}
        for name in sorted({a[0] for a in asked}):
            of = {k: marks[a] for k, a in enumerate(asked) if a[0] == name and a in marks}
            judge = path.name.split(".")[1]
            if what == "sense" or not of:
                middle, wide = CUT.get(judge, {}).get(kind, 0.0), 1.0
            else:  # nobody was asked to make a thing better, so there the phrases are measured by each other
                middle = PEOPLE.get(judge, {}).get(kind) if name != "things made better" else None
                middle, wide = statistics.fmean(of.values()) if middle is None else middle, statistics.pstdev(of.values()) or 1.0
            if middle is None:
                continue
            out += [(every[k][0], soft((x - middle) / wide), judge) for k, x in of.items()]
    return out


def fit(x, y, cost):
    """Weights for which `soft` of the weighted sum comes nearest to the marks, each weight at its cost."""
    import numpy as np

    w = np.zeros(x.shape[1])
    for _ in range(40):
        p = 1 / (1 + np.exp(-x @ w))
        step = np.linalg.solve((x * (p * (1 - p))[:, None]).T @ x + np.diag(cost), x.T @ (y - p) - cost * w)
        w += step
        if abs(step).max() < 1e-8:
            break
    return w


def columns(some: list[tuple[dict, float, str]]) -> dict[str, float]:
    """The start, every judge, every frame, every clue, and every clue within a frame, with what its weight costs."""
    ways, clues, judges = sorted({r["way"] for r, *_ in some}), sorted({c for r, *_ in some for c in r["clues"]}), sorted({j for *_, j in some})
    within = sorted({f"{r['way']}/{c}" for r, *_ in some for c in r["clues"]}) if len(ways) > 1 else []
    return {"": 1e-6, **{f"@{j}": LEAST for j in judges}, **{f"={w}": COSTS[0] for w in ways if len(ways) > 1}, **dict.fromkeys(clues, COSTS[1]), **dict.fromkeys(within, COSTS[2])}


def table(some: list[tuple[dict, float, str]], names: Sequence[str]):
    import numpy as np

    at = {name: k for k, name in enumerate(names)}
    x = np.zeros((len(some), len(names)))
    for line, (r, _, judge) in zip(x, some):
        for name, value in (("", 1.0), (f"@{judge}", 1.0), (f"={r['way']}", 1.0), *((c, v) for c, v in r["clues"].items()), *((f"{r['way']}/{c}", v) for c, v in r["clues"].items())):
            if name in at:
                line[at[name]] += value
    return x


def meant(memory: Memory, some: list[tuple[dict, float, str]]):
    """The middle of what the words of each phrase mean."""
    import numpy as np

    of = {id(r): meanings(memory, r["text"], words_of(r["cue"])) for r, *_ in some}
    middle = {n: np.mean(words, axis=0) if words else np.array(memory.nothing[0]) for n, words in of.items()}
    return np.array([middle[id(r)] for r, *_ in some])


def directions(memory: Memory, purposes: Collection[str]) -> dict[tuple[str, str], list[float]]:
    """The middle of what the purposes mean, and the directions in which they differ most."""
    import numpy as np

    of = np.array([np.mean(words, axis=0) for p in sorted(purposes) if (words := meanings(memory, aim(p)))])
    if not len(of):
        return {}
    middle = of.mean(axis=0)
    _, apart, ways = np.linalg.svd(of - middle, full_matrices=False)
    return {(PURPOSES, MIDDLE): middle.tolist()} | {(PURPOSES, f"lies {k}"): (WIDE * way).tolist() for k, way in enumerate(ways[apart > 1e-6][:LIES], start=1)}


def told_apart(memory: Memory, some: list[tuple[dict, float, str]], lies: Mapping[tuple[str, str], list[float]]) -> list[tuple[dict, float, str]]:
    """The phrases with what kind of purpose each serves, whatever they were asked about with."""
    kinds = {cue: placed(memory, cue, lies) for cue in {r["cue"] for r, *_ in some}}
    seen = {id(r): r if not serves(r) else {**r, "clues": {c: v for c, v in r["clues"].items() if not c.startswith("lies ")} | kinds[r["cue"]]} for r, *_ in some}
    return [(seen[id(r)], mark, judge) for r, mark, judge in some]


def serves(r: Mapping) -> bool:
    """Whether a phrase serves a purpose and is no thing made better."""
    return r["way"].startswith("goal ")


def learn(memory: Memory, folder: Path) -> tuple[list[tuple[str, str, str, float]], list[tuple[str, str, list[float]]]]:
    """The weights of the clues and frames, and the tastes. How strict a judge is belongs to the judge. So each has a start of its own, and the
    engine gets what is between them."""
    import numpy as np

    out, tastes = [], []
    lies = directions(memory, {r["cue"] for r, *_ in rows("improve", folder, "sense") if serves(r)})
    for kind in MAKERS:
        for what in ("sense", "worth"):
            some = told_apart(memory, rows(kind, folder, what), lies)
            if not some:  # nobody has marked any
                continue
            cost = columns(some)
            names, costs = list(cost), np.array([*cost.values(), *[TASTE] * len(memory.nothing[0])])
            x, y = np.hstack([table(some, names), meant(memory, some)]), np.array([m for _, m, _ in some])
            order = {cue: k % PARTS for k, cue in enumerate(sorted({r["cue"] for r, *_ in some}))}
            told, parts, judges = np.zeros(len(y)), np.array([order[r["cue"]] for r, *_ in some]), np.array([j for *_, j in some])
            for part in set(parts):  # what is said of a cue comes from others
                out_ = parts == part
                told[out_] = 1 / (1 + np.exp(-x[out_] @ fit(x[~out_], y[~out_], costs)))
            each = {str(j): (y[judges == j].mean(), np.corrcoef(told[judges == j], y[judges == j])[0, 1] if told[judges == j].std() * y[judges == j].std() else math.nan) for j in sorted(set(judges))}
            print(f"{kind:7} {what:5} {len({id(r) for r, *_ in some}):5} phrases, by judge the mean mark, and r for cues it never saw: " + ", ".join(f"{j} {m:.2f} {r:.2f}" for j, (m, r) in each.items()))
            for way in sorted({r["way"] for r, *_ in some}):
                of = np.array([r["way"] == way for r, *_ in some])
                print(f"        {way:15} {len({id(r) for r, *_ in some if r['way'] == way}):4}  " + " ".join(f"{y[of & (judges == j)].mean():.2f}" for j in each if (of & (judges == j)).any()))
            weights = fit(x, y, costs).tolist()
            out += [(kind, what, n, w) for n, w in zip(names, weights) if abs(w) >= 0.005 and not n.startswith("@")]
            tastes.append((kind, what, weights[len(names):]))
    return out, tastes + [(*name, of) for name, of in lies.items()]


def content(memory: Memory, text: str, asked: frozenset[str]) -> frozenset[str]:
    """What it says, but for the words of the question, for who is meant by "it", and for who does it, where more is said: whether a wizard or
    a witch has put a spell on it is one to every question."""
    words = frozenset(w for w in said_in(text, asked) if w not in GRAMMAR)
    beings = {w for w in words if (i := noun(memory, w)) is not None and (i in cast(memory) or i in known(memory, named("mighty")))}
    return words - beings if len(words - beings) > 1 else words


def anywhere(memory: Memory, kind: str) -> dict[str, float]:
    """Of every frame: the share of the other questions to which the very same could be said as to this one, on the mean over its questions and phrases."""
    asked = cues(kind) + cues(kind, MORE)
    asked = random.Random(kind).sample(asked, min(QUESTIONS, len(asked)))
    could: dict[str, dict[str, set[frozenset[str]]]] = {}
    for cue in asked:
        old = words_of(question(kind, cue, "")[1])
        for time in range(TIMES):
            for m in MAKERS[kind](memory, cue, random.Random(f"{kind} {cue} {time}")):
                could.setdefault(cue, {}).setdefault(m.way, set()).add(content(memory, m.text, old))
    often = Counter(said for ways in could.values() for said in set().union(*ways.values()))
    shares: dict[str, list[float]] = {}
    for ways in could.values():
        for way, texts in ways.items():
            shares.setdefault(way, []).append(statistics.fmean((often[t] - 1) / max(1, len(asked) - 1) for t in texts))
    return {way: statistics.fmean(some) for way, some in sorted(shares.items())}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("ask", "learn", "anywhere"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("many", type=int, nargs="?", default=1000)
    parser.add_argument("--only", nargs="+", default=[], metavar="KIND=FRAME,FRAME", help="these frames, those of thoughts that go on written with a plus, and + for all of these")
    parser.add_argument("--about", default="", metavar="REGEX", help="only the cues in which this is found")
    parser.add_argument("--said", action="store_true", help="what the engine says itself to other cues")
    parser.add_argument("--built", action="store_true", help="about the questions of the building part of the test")
    parser.add_argument("--memory", type=Path, default=MEMORY)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if args.what == "ask":
        ask_all(Memory(args.memory), args.folder, args.many, {kind: ways.split(",") for kind, ways in (x.split("=", 1) for x in args.only)}, args.said, args.about, args.built)
        lists(args.folder, SLOWER)
        return 0
    if args.what == "anywhere":
        memory, only = Memory(args.memory), {x.partition("=")[0] for x in args.only}
        table = {**{of: share for of, share in COMMON_NOW.items() if of[0] not in (only or MAKERS)}, **{(kind, way): share for kind in MAKERS if kind in NAMES or kind == "whatif" if not only or kind in only for way, share in anywhere(memory, kind).items()}}
        args.out.with_name("common.tsv").write_text(COMMON + "".join(f"{kind}\t{way}\t{share:.3f}\n" for (kind, way), share in sorted(table.items()) if share >= 0.0005), encoding="utf-8")
        return 0
    weights, tastes = learn(Memory(args.memory), args.folder)
    args.out.write_text(NOTICE + "".join("\t".join((kind, what, clue, f"{w:.3f}")) + "\n" for kind, what, clue, w in weights), encoding="utf-8")
    args.out.with_name("tastes.tsv").write_text(TASTES + "".join("\t".join((kind, what, " ".join(f"{w:.3f}" for w in of))) + "\n" for kind, what, of in tastes), encoding="utf-8")
    print(f"wrote {args.out} and tastes.tsv beside it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
