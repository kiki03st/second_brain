"""Download the public word sources of creative thinking into .cache/creative/src/, with --tests also the data of
people it is checked against into .cache/creative/test/.

Small files are checked by sha256 and skipped when present, so the tool is safe to rerun. Two sources
are huge and read as streams, only the part we use is kept: GloVe 840B (2 GB) and the word pairs of
Google Books English One Million (a hundred files, 13 GB, resumed file by file). Nothing is committed.
"""

import argparse
import array
import collections
import csv
import hashlib
import json
import os
import re
import struct
import sys
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from emit import CACHE

from brain.calc.creative.words import GRAMMAR

RAW = "https://raw.githubusercontent.com/"
NORMS = RAW + "npm27/Affordance_Norms_2/44c735408d9b08c71323d2bc256d75bfc1033ed9/1 Common Affordances/Datasets/2 Norm Sets/"
GRAPH = RAW + "danlurie/cra_network_analysis/420ed671c09a89c8fdbc4ee011d6a8bca83c2ef7/"
KRDICT = RAW + "spellcheck-ko/korean-dict-nikl/42c0d01889f34536e9cf94fe57f62bd2055b1bde/krdict/"
KRDICT_SHA = (
    "6afb7140dba366f26cd0ea9939e988b9cd7e92ad791cdf48882d9a970461542b",
    "767c025e635ff564f069f9883a9c7f90f11a90027539dc3f91ef86145d9d6a59",
    "4f4e9cc63335552f0328823ea5ce71ded3235638036bfa9ba55f8f55c092bba8",
    "8f81f9746d1f36002a3b70f2b709e3fa4d0aab97f2d8a2e0f6db4e75fe1c4970",
    "d4335b24fb3cc6de4b738dd1ebd91b866f201b0949ebb76ee3eb78022e988dbb",
    "91f6624556499121907c7aba5e04542b2b4493e95a11ebc46a80ffe8f53d55fa",
    "eb13f91d3560d2a5542eeb67e99d2382df18b4e4811c460d97e816b54ca41254",
    "e2ecaa74595a74b4bea7b8e1f84a61c095772a6f7153290c7af9c9f633ed69e3",
    "66508a3725cbd572777bfc9130304f90e2cadd6d2372a8cbdd2e73572160b23b",
    "c79c3835fc50f16fbec8a465631d16d382823789edc7b0f0ba287424d9d1f36b",
    "5129db19f52b58970a8eea7614824ef7a1fe1ab0edced7aa8f72f2c7912aa7d6",
)
FILES = (  # name, address, sha256, what it is and its licence
    ("affordances.csv", RAW + "npm27/Affordance_Norms_OSF/c9bf929dbfba5347972f727a0884327be067d9aa/1 Norm Set/Affordance Norms Final.csv", "9e13d33fc78b4b25ab5c96c39ae44651ff8aeb153a5fc9a1256deff25e81c35d", "affordance norms, Maxwell 2024, no licence stated"),
    ("concreteness.csv", NORMS + "Concreteness.csv", "0b36d23f99f602e20938084b815885df88b3be999794cce62ca12b328c480cd3", "concreteness norms, Brysbaert 2014"),
    ("subtlex.csv", NORMS + "SUBTLEX-US.csv", "84988d19c43d89d7743526fc7c386de096b9aff808557d8d576d24bc51fe4085", "word frequency, Brysbaert and New 2009"),
    ("features.csv", RAW + "doomlab/Word-Norms-2/ad7a771d00b5b1030c168958a28d74fc51d3e9e5/5 paper/final words 2017.csv", "8f23b753657a371b2dcc4ca449cd94ec1fe84ef1c39d636072dbc5f96fd5d96c", "feature norms, Buchanan 2019, GPL-3"),
    ("usf_edges.csv", GRAPH + "freeassoc_edges_probs.csv", "74873c068fc8f426a9dc530e28c4f653fd092a64e3b8c6c63cbab6dbc3f25e47", "free association norms, Nelson 1998, no licence stated"),
    ("usf_labels.csv", GRAPH + "nelson_fa_norms_node_labels.csv", "aeb1886700da7815a8767b8b8fc140a8440f5c74df67466ce59409636bc4f0e3", "the words of the same norms"),
    ("eat.json", RAW + "dariusk/ea-thesaurus/36c4bb066ba270a2b207c1938b24be3b7348722b/ea-thesaurus.json", "ad1d948d0547724a7a3687c1d1fa6e681d903110dc5f8cccfb2825258f78653e", "Edinburgh associative thesaurus, Kiss 1973"),
    ("wordnet.zip", RAW + "nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip", "cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59", "WordNet 3.0, WordNet licence"),
    ("conceptnet.csv.gz", "https://s3.amazonaws.com/conceptnet/downloads/2019/edges/conceptnet-assertions-5.7.0.csv.gz", "accd65fe94038584295574ddc26e1500c1919c8c4532bf771811cafd0948af7e", "ConceptNet 5.7, CC BY-SA 4.0"),
    ("ratings.zip", "https://codeload.github.com/massivetexts/ocsai/zip/90e559bfe686a7b77f7a4f71e7405e3a84ab35fd", "b4eea1fa635579c6c0b2db798b2dee8d2ed5076aac9febdf66a3aa96c5483981", "rated alternative uses, Organisciak 2023, MIT"),
    *((f"krdict_{i:03}.xml", KRDICT + f"{i:03}.xml", sha, "Korean basic dictionary, CC BY-SA 2.0 KR") for i, sha in enumerate(KRDICT_SHA, 1)),
)
PROBLEMS = RAW + "kmather3/Compound-Remote-Associates-Task/ffb3a9887fb95817e375e8afddbc980ae1715975/data/"
TESTS = (  # the same columns; read by bench/cr_data.py, never by the build
    ("problems.rdata", PROBLEMS + "CRAitemContent.rdata", "52a96a03e16e6d3c1e3d382daa5d863cbb686d9488859c3d7ef6e40044d0493d", "466 remote associates, no licence stated"),
    ("problems_typed.csv", PROBLEMS + "study2/study2data.csv", "175552ef6ea4c320116d8124a9e502c2a1b61e69621a21d23ceb432d71f0e4f1", "answers people typed to them"),
    ("problems_144.csv", GRAPH + "144_cleaned.csv", "926540ddd943edaa8423e78607723fa791e91a97cef5e17dc6fd14b00038dfe2", "144 remote associates with solving rates, Bowden and Jung-Beeman 2003"),
    ("ten_words.tsv", RAW + "AntoineBellemare/DAT_GPT/f16aca5f79950100792a92c1b119dfef253d1988/human_data_dat/study2.tsv", "e54f80182775fd82c36cfa928958cc90fc8a7e74cb3e33fb449cb2930ec28b97", "ten words of 8,572 people, Olson 2021, GPL-3"),
    ("first_words.csv", RAW + "hannah-merseal/big-c-semantic-fluency/03b869174685ba830177f0460731a48cd6c4400b/association/bigC_WA_ALL.csv", "8c8d15ce3e6cf08c5ce27d1ee162459b5b889fed52a5ac5d8ea4b81e6a58d368", "free association of artists, scientists and others, no licence stated"),
    ("bowl.xlsx", RAW + "ghydsgaaa/Cambridge-AUT-dataset/12af050547d3775e6e05c3a3906e11914b04a130/data/bowl AUT dataset.xlsx", "f8caa57cdebe1d8f19257c88e56c5346415f5289897efaa10f4150508341ac2d", "rated uses of a bowl, Sun 2023, CC BY-NC-ND 4.0"),
    ("published.zip", RAW + "massivetexts/llm_aut_study/bb952606c4167c4352c8240b7d02b88af3e6d669/results/evaluation.zip", "fa4bf60b069c67a3ab9a39bb7d67880e2d12f4b169a3b237fe42e97937b41184", "rated uses in the order they were given, scores of published judges, Organisciak 2023, MIT"),
)
MANY = "https://huggingface.co/datasets/rebeaty/aut-multilingual/resolve/60034d703d4f08810b3fabffa70743f474bc6163/"
TESTS += tuple((f"many_{part}.jsonl", f"{MANY}{part}.jsonl", sha, "rated uses of 176 things in several languages, no licence stated") for part, sha in (
    ("train", "dfa4b4b78a9d3b5425285b2b1ff1e81e8dbccf78769484ed4730ba10a7112750"),
    ("validation", "429522554cb94108ce0e69d32a2f019ee93e221ebeb4289447962fdcaba3bfa5"),
    ("test", "43123a1bd08f030f25109da82efcc6a413557fc2c441a37dd63870dec4bf2cee"),
))
MUCE = "https://huggingface.co/datasets/CNCL-Penn-State/MuCE-ORACL-Gemma-Full/resolve/b026bd2e3b9770e2aa19e744eb7ad16cb1510c8f/data/"
TESTS += tuple((f"muce_{part}.jsonl.gz", f"{MUCE}{part}.jsonl.gz", sha, "answers to creativity tests in many languages with people's ratings, Luchini 2025; its card: the sources' own terms go on") for part, sha in (
    ("train", "d16da28ae9568d4ba121c0fce81befdbb76281cfd4967adbd2a90bca6f5db4c8"),
    ("validation", "30af80303b062b1d30902a24c35ebfdf13c234b23494a3cd5fa7ee7db49cfbd2"),
    ("test", "be14f49dc7b4d4c862dc7f4ff9ae3e91359e314e2615b125a46707c5c9522f5a"),
))
FIGURES = "https://huggingface.co/datasets/nightingal3/fig-qa/resolve/b29ec2faf6ef73d634db9757f8741dee68f6c874/"
TESTS += tuple((f"figqa_{part}.csv", f"{FIGURES}{part}.csv", sha, "likenesses people wrote and what follows from them, Liu 2022, MIT") for part, sha in (
    ("train_xl", "1717bea9422620fb0c9271f8f013a30093e7fa0ff5356582fa5e67bd7f90efb3"),
    ("dev", "eec904ed36967e1d364fb16e937bf19d8422dadb196d578efb6ee38a55b78daf"),
))
THEIRS = RAW + "rebekap01/aut-utility-prediction/6e3a0080dc4f41647350a196b03219087c084c92/data/"
JUDGE = "https://huggingface.co/massivetexts/ocsai-1-minilm-l6/resolve/a05c9dee452b6ff419118ec4f95bd45e5b02c75e/"
TESTS += (
    ("students.xlsx", "https://pmc-oa-opendata.s3.amazonaws.com/PMC4749277.1/pone.0142567.s001.xlsx", "901134b6081de7bab24a712658a3add6598456a9545cc7b62b564a3f004502ef", "uses of ten objects, 201 students, Dumas and Dunbar 2016, CC BY"),
    ("nath.csv", THEIRS + "Nath-2024-human.csv", "d877265395f4d59144e9dd4ddbc37b459ef2bde3d4ecc953d352827a91d033c1", "rated uses of a brick and a paperclip, Nath 2024, no licence stated"),
    *((f"dutch_{name}_{n}.csv", f"{THEIRS}Stevenson-2020-human/CES_{study}_scored_rater0{n}.csv", sha, "rated uses in Dutch and English, Stevenson 2020, no licence stated") for name, study, n, sha in (
        ("belt", "bp2016_belt", 1, "4c1865ad7e282bf522d15fef63984213985a0c481e388a88af703196c0e79d96"),
        ("belt", "bp2016_belt", 2, "8144fa04cf57ea046174269e92dff485f2a061d6a177bfd60032b3cc5828f3de"),
        ("book", "bp2016_book", 1, "25055ec1b4e428d9d7f80cb298ba774d65eaab8d1a9df55c6ac765e81bd60073"),
        ("book", "bp2016_book", 2, "6f1a5332dcb049d31ec3702cf9c31f1fac4014c62aa8236c912064a0466f3e43"),
        ("stick", "bp2016_stick", 1, "9b4913c38e9d1dc6d34f5c05cefc7274cab7cfe20153f8e63edc4ac611236db5"),
        ("stick", "bp2016_stick", 2, "9c1ab22a08277cc38a40e46459278c3746c6f3bd069789ee7dc6c80fbf65a271"),
        ("can", "bp2016_can", 1, "886841118807fef8ef7f59111b263a4528c5103798cc9e1cf839b40a663162d4"),
        ("can", "bp2016_can", 2, "5b69e1e63746bf382b87fe081e2f0860ee326f25235f12e669ce2b0b9aad8696"),
        ("cans", "tz2018_can", 1, "1f3988da8c78674fbf8bf737d99e02cb1d1220403e86f267e43d0e9421d92157"),
        ("cans", "tz2018_can", 2, "8a600cad60fe0d3650ed2d4265eb90a36ee6ce15d5321cd4cbfbb7388ad45816"),
    )),
    ("ocsai_judge.onnx", JUDGE + "onnx/model.onnx", "5b79e4d1a95f4626a6a7aae5f7c85e06c298328be6f85398f47a2459027a649f", "a judge of originality that learned from people's marks, Organisciak 2023, Apache-2.0"),
    ("ocsai_tokenizer.json", JUDGE + "tokenizer.json", "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66", "how it takes words apart"),
)
MUSE = RAW + "cssai-research/MuseScorer/ce4f6999872a8eeb9d7f632dfecf6be8e6c621f4/1_MuseRAG_annotation_generation/input_files/ideas_"
PROLIFIC = RAW + "rebeaty/simulacrea/b0ca550bc3fab7b0a2cb31df4f428fa783ca0e53/human_data/"
TONGUES = RAW + "simran-khanuja/Multilingual-Fig-QA/faeb20b9a00ba8f002f22b4cf1930de8b1a255ad/translate-test/"
TESTS += (  # nobody had read these before the eighth round
    *((f"muse_{name}.csv", f"{MUSE}{file}.csv", sha, "uses of five objects, 109 people, in the files of Bangash 2025, no licence stated") for name, file, sha in (
        ("tire", "automobile_tire", "8bf0a1377bf78be020baca00fc898c81cab95dc2f01c6a40e693ab1193556974"),
        ("button", "button", "736536e96de32bc1e7645abee7796ad05311012459a3e8e4ab8a67bbcbb199df"),
        ("key", "key", "2534b36629a72a6b05cce44d19462d4ff51c1a4618ad9add162365777d802b18"),
        ("shoe", "shoe", "5bf9f4dc55250fc1140cef67784cf7c9deec8af87cf706b8b345340fc2b5dfa2"),
        ("pencil", "wooden_pencil", "1fbb23836efef90c544992b9a02ff88d36fb84ab78f62be208e99436980ca940"),
    )),
    ("prolific_uses.csv", PROLIFIC + "aut-scored-ai-cap.csv", "f317be83f915c7908cc5d34dd9a7c551dc9e4ebaf11262876855ada0df0b81c8", "uses of five objects, 241 people, simulacrea, its card: MIT"),
    ("prolific_likes.csv", PROLIFIC + "metaphor-scored-ai.csv", "571e4bda1e1b849e5f167bcf737918c1e39aa3ff12133f8478d86e7c38a2f5c0", "how 236 people finish ten sentences like \"The strong wind is\", the same"),
    ("benchmark_uses.csv", RAW + "SilasKal/CreativityofLLMs/92fe7d7899516e19361333bd16a31c6841cd30cd/AUT_data_humans/Put_GPT_to_Test_book_fork_tin_can.csv", "0105a9ba4c4dc0e43eea9a9254d54345fb7280d11f54885024f2a0134181184b", "uses of a book, a fork and a tin can, by the name of the file of Stevenson 2022, no licence stated"),
    *((f"figqa_{tongue}.csv", f"{TONGUES}{tongue}_{tongue}.csv", sha, "likenesses people wrote in seven more languages, put into English, Kabra 2023, MIT") for tongue, sha in (
        ("hi", "6f763c92d7a16dd919e103336641c24d94220da56dc3fd9bc2da04e5a358a684"),
        ("id", "f1a46f9447a50ed661e38a4ae3ea7d9e87e3aec1a4d9d0ca034bcb31932289e1"),
        ("jv", "220c2e219cda09c0cba3f03b13eaad9945813428c0813171fdd8017b966b2da7"),
        ("kn", "4f15cc82d95e0817d12d2ed1f5f3586535391c9011c60b8724ef8b073a6c1adb"),
        ("su", "56b58eeaa3bf083bbfcbf363c8a8dae86c4ed4fe0e5c70fa0ec06e8f62b93304"),
        ("sw", "d0c52cc0ce2abfd39a2b3dcbcc047198729267458c3380f6cc54b090231e0eb4"),
        ("yo", "7ccccdb03eb73ed5cc5184e613b55f0acba7e6f36ee7183704c272b94ce31fea"),
    )),
    *((f"dutch_{study}_{name}_{n}.csv", f"{THEIRS}Stevenson-2020-human/CES_{study}_{name}_scored_rater0{n}.csv", sha, "rated uses in Dutch and English, Stevenson 2020, no licence stated") for study, name, n, sha in (
        ("bp2016", "brick", 1, "fcb8ce8323e878ef43b9398220eee7c59cb9b7ac4069c6903a2f6d91be087273"),
        ("bp2016", "brick", 2, "2e6ac42d77947eb165e1eef246a04021ea91f0bd5fea829bf197e804dfddbf77"),
        ("bp2016", "fork", 1, "10ac4d4cffdecd866179eaafdd838349be73ee66b039d5f2c381b521b82ddc43"),
        ("bp2016", "fork", 2, "397e4ec3fe9b8736e074604bda1abf495031e595f305cff8aa5435f656df97b1"),
        ("bp2016", "paperclip", 1, "a60b0d68cf0c8cb6dcf44e13d3c5501730de58fe5b970d6a15f5bd33c1976405"),
        ("bp2016", "paperclip", 2, "84ab6e1f14a52cdcbd04ae771b7b0f124f421e7608de729d4be54fbdaa4cbcfa"),
        ("bp2016", "towel", 1, "f1b051ca071f7a88e86bddfd2b02ec452e8db2e5a6daeab3d4d5dbbda44c3a09"),
        ("bp2016", "towel", 2, "87ffd39074ba67cca6afd92bdb081f3703cda9267f4698449c6d7c2b114786dd"),
        ("bp2017", "brick", 1, "2d9f0fafe4b2c56836c808ff8711d8fc27e0fc385508d037e6a41f257ff1a602"),
        ("bp2017", "brick", 2, "e43d397482a7cc896f59b158748677195514c710b4f698214c0ace5d2bfa4e83"),
        ("bp2017", "fork", 1, "f8144998445aeafe1567e34f770ac5e9e6297f88b5a6d7c34c69e385383498dd"),
        ("bp2017", "fork", 2, "6ceaf893235ecb1c1a841c7dc75489fde56cace0058f5708ead192a4256b7178"),
        ("bp2017", "paperclip", 1, "348dd9f06cc0dda115695b4b2a94b075a2bfc03d7d5b16aeb0f7dccb917fb5b6"),
        ("bp2017", "paperclip", 2, "4747cfa491e8d7cda63dcdaa67907c34ee99298ac7f4c4884a068f6105968c62"),
        ("bp2017", "towel", 1, "6e3614b1ae841c31feb59f7dad0d1136d081ffac582c361cec70848360b0af42"),
        ("bp2017", "towel", 2, "bd3f9b301256fffb3aabbc2d486ee507a50672fe39ff3b9d96e38a83e54bb6d9"),
        ("tz2019", "brick", 1, "2bc37aefa001ef3d0ac6b348d67c529791946532d2945aae00a80a971948124b"),
        ("tz2019", "brick", 2, "426608c8434c8462cd06810859f897b7383461d5b9fae9510885a91aa9602bbe"),
        ("tz2019", "paperclip", 1, "ab1e1b4140135ff6d134e59b1e0188b2654d1a259eb95d7428a64943d014a6a0"),
        ("tz2019", "paperclip", 2, "761ac203d6987348280fe782278437aaa795c06f66cf76a68f8a1e1f5ff1bbe0"),
        ("tz2016", "brick", 1, "977931bf97fbc535ecad2a469e9798a77d8a7450db0bb536cf9c8238a29f361d"),
        ("tz2016", "fork", 1, "06fda1ad3c71ba0a7f871a013d57369cb2a608ec8036ba0c02f4d0224b795c6c"),
        ("tz2016", "paperclip", 1, "600807cdcfc4186265bf4dcac045565b57024a77b2a6cf1ed2f5caadae86aece"),
        ("tz2016", "towel", 1, "9ed4db5ce3e530580212d7564e4c484a9aaa39df6e779d83ddfb1ea4757c1f74"),
        ("tz2017", "brick", 1, "6060f9b74bd36dfac504908036635aeda4e579c6415d545790a0edced84d94a3"),
        ("tz2017", "paperclip", 1, "ad669496c65b37c7bf548f517d3ff2a451c3b1af0ee0745ff8ce120ce168ad79"),
    )),
)
TESTS += tuple(  # the marks of the second rater, which nobody had looked at before the thirteenth reading
    (f"dutch_{study}_{name}_2.csv", f"{THEIRS}Stevenson-2020-human/CES_{study}_{name}_scored_rater02.csv", sha, "rated uses in Dutch and English, Stevenson 2020, no licence stated") for study, name, sha in (
        ("tz2016", "brick", "0f5ba8008803193a26f58dd481562f355ba85ac3a87d6d75578b600cd296c038"),
        ("tz2016", "fork", "c771a6a9735bf39a0841881a9938869c9900d3536ad36daafb56a391551a119f"),
        ("tz2016", "paperclip", "dd546b3c27c76551bc6c708a4bcd5f3e7e5b7b99af1fa66c8291081dc982a505"),
        ("tz2016", "towel", "009edcf3d95a9aed530578ccb21a8879b41b68d359b30d3c50527f355433c3ba"),
        ("tz2017", "brick", "29aa3728432032e363b8987b585f78134327bd13ee9796cc54af15940cfcd30c"),
        ("tz2017", "paperclip", "08f885e0ba299c64e8eb85fc7e5cb09d9bb2ce8d4d2648f89563833dd214ebf6"),
    )
)
SIMILES = RAW + "Abbey4799/PLMs-Interpret-Simile/f2e8e0b1792a1efe30ad435fcc9c97057487af9b/Datasets/"
ZIELINSKA = "https://zenodo.org/api/records/12574141/files/{}/content"
TESTS += (  # nor these before the ninth; the likenesses in books are fetched by bench/cr_books.py
    ("similes_exams.csv", SIMILES + "Quizzes.csv", "eca29367cb431fd2d1decca02c0df4823bd7eb24266e333bc32b1a1b8eb4c077", "similes out of English exercises, He 2022, no licence stated"),
    ("similes_corpus.csv", SIMILES + "General_Corpus.csv", "9788291a56eacab171ae4f0adc38c99b3405da19ee5c2278cea0725e7e4f2e02", "similes out of a corpus, the same"),
    ("similes_books.tsv", SIMILES + "SPGC_parsed.txt", "8c41c239af134695d41cd9d83ca868c92d0b7804e7c4304a4a34d11d9b8ff567", "similes out of books, read in the seventh round, the same"),
    ("in_order.csv", RAW + "jordanleewei/open-aut-data-analysis-jl/0b46c8e6f7c5bb771c6ab0558073bc23ed298257/Merged_AUT_Human_Rating.csv", "0c68d0fbb48e38d0da7ee03f95e937e7a79c819cea69a695eead9a2dacf72a39", "rated uses of five studies with the place of every answer, no licence stated"),
    *((f"polish_{name}.sav", ZIELINSKA.format(file), sha, "uses of a thing in Polish, in order, rated, Zielińska 2023, CC BY 4.0") for name, file, sha in (
        ("brick", "Agnozja_USE1_new.sav", "504bdbda74ad2849f7309281fb784477bb282618ded3026b777e47bfd6667df7"),
        ("can", "Agnozja_USE2_new.sav", "b12564565c39d639722efaa7f68ef8cf28a9def261c723d11a5fc6f5bd6a37c8"),
        ("rope", "Agnozja_USE3_new.sav", "9c66dca13963b578f94a1f45002b1da7d76a8ffba56cbf338f53fe624a21c82c"),
        ("brick_long", "Prolific-long-new.sav", "eb7a20c93713023f92863ce1e302f55e0045438d84b83b715265e13e75783c03"),
    )),
)
GLOVE = "https://huggingface.co/stanfordnlp/glove/resolve/main/glove.840B.300d.zip"
BOOKS = "https://storage.googleapis.com/books/ngrams/books/googlebooks-eng-1M-2gram-20090715-{}.csv.zip"
RECENT = re.compile(rb"^([A-Za-z]+ [A-Za-z]+)\t(?:19[89]|20)\d+\t(\d+)", re.M)


def get(url: str):
    quoted = urllib.parse.quote(url, safe=":/?=&%")
    return urllib.request.urlopen(urllib.request.Request(quoted, headers={"User-Agent": "python"}), timeout=300)


def sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def put(path: Path, chunks) -> None:
    part = path.with_name(path.name + ".part")
    with open(part, "wb") as f:
        for chunk in chunks:
            f.write(chunk)
    os.replace(part, path)


def small(src: Path, files) -> int:
    failed = 0
    for name, url, want, _ in files:
        path = src / name
        if path.exists() and sha256(path) == want:
            print(f"ok        {name}")
            continue
        with get(url) as r:
            put(path, iter(lambda: r.read(1 << 20), b""))
        got = sha256(path)
        if got != want:
            print(f"MISMATCH  {name}: expected {want}, got {got}", file=sys.stderr)
            failed += 1
        else:
            print(f"fetched   {name}", flush=True)
    return failed


def vocabulary(src: Path) -> set[str]:
    """Every single word the norms name. The memory is built over these."""
    seen = set()
    for name, field in (("concreteness.csv", "Word"), ("affordances.csv", "cue"), ("affordances.csv", "response"), ("usf_labels.csv", "Label")):
        with open(src / name, encoding="utf-8-sig", errors="replace", newline="") as f:
            seen |= {w for r in csv.DictReader(f) for w in re.split(r"[ _]", r[field].lower())}
    for a, answers in json.loads((src / "eat.json").read_text(encoding="utf-8")).items():
        seen |= {a.lower()} | {b.lower() for answer in answers for b in answer}
    return {w for w in seen if re.fullmatch(r"[a-z]{2,}", w)}


def inflate(response):
    """The bytes of the first member of a zip read as a stream, cut at line ends."""
    head = response.read(30)
    name, extra = struct.unpack("<HH", head[26:30])
    response.read(name + extra)
    d, rest = zlib.decompressobj(-15), b""
    while not d.eof and (block := response.read(1 << 22)):
        text = rest + d.decompress(block)
        cut = text.rfind(b"\n") + 1
        rest = text[cut:]
        yield text[:cut]
    yield rest


def book(job: tuple[int, Path, frozenset]) -> int:
    """One of the hundred files: counts since 1980 of the pairs whose two words we know."""
    i, folder, words = job
    path = folder / f"{i}.tsv"
    if path.exists():
        return i
    counts: collections.Counter = collections.Counter()
    known: dict[bytes, str | None] = {}
    with get(BOOKS.format(i)) as response:
        for text in inflate(response):
            for pair, n in RECENT.findall(text):
                if pair not in known:
                    a, b = pair.decode().lower().split(" ")
                    known[pair] = f"{a} {b}" if a in words and b in words else None
                if key := known[pair]:
                    counts[key] += int(n)
            known.clear()
    put(path, (f"{k}\t{n}\n".encode() for k, n in counts.items()))
    return i


def books(src: Path, jobs: int) -> None:
    folder = src / "books"
    folder.mkdir(exist_ok=True)
    words = frozenset(vocabulary(src) - GRAMMAR)
    with ProcessPoolExecutor(jobs) as pool:
        for i in pool.map(book, ((i, folder, words) for i in range(100))):
            print(f"books     {i + 1}/100", flush=True)


def glove(src: Path) -> None:
    if (src / "glove.f32").exists():
        print("ok        glove.f32")
        return
    known = vocabulary(src)
    want = known | {w.capitalize() for w in known}
    names, numbers = [], array.array("f")
    with get(GLOVE) as response:
        for text in inflate(response):
            for line in text.splitlines():
                word, _, values = line.partition(b" ")
                word = word.decode("utf-8", "replace")
                if word in want and values.count(b" ") == 299:
                    names.append(word)
                    numbers.extend(map(float, values.split(b" ")))
    put(src / "glove.words", ["\n".join(names).encode()])
    put(src / "glove.f32", [numbers.tobytes()])
    print(f"fetched   glove.f32, {len(names)} words")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--src", type=Path, default=CACHE.parent / "creative" / "src")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--tests", action="store_true", help="also fetch the data the model is checked against")
    args = parser.parse_args()
    args.src.mkdir(parents=True, exist_ok=True)
    if small(args.src, FILES):
        return 1
    if args.tests:
        (tests := args.src.parent / "test").mkdir(exist_ok=True)
        if small(tests, TESTS):
            return 1
    glove(args.src)
    books(args.src, args.jobs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
