"""What kind of question is it?

    REQUEST  wants something new made or advised: "Any suggestions for a weekend trip?"
    PAST     asks for what was said or done, a summary of it too: "When did I last see the dentist?", "How have my plans changed?"
    STATE    asks how things stand: "What is my current budget?"

Rules only. A question that names the past is about the past even when it asks for help with it ("Can you remind me ...").
Tense alone does not make the past ("Which budget was set" does, "Which budget is set" does not).
"""

import re

REQUEST, PAST, STATE = "request", "past", "state"
_I = re.IGNORECASE
_PAST = re.compile(r"\b(?:did|have|has|had|was|were|been|said|told|mentioned|discussed|talked|asked|brought\s+up|described|shared|"
                   r"last\s+time|previous(?:ly)?|earlier|remind|remember|recall|conversations?|chats?|so\s+far|ago|summar\w*|recap|overview\s+of\s+(?:my|our))\b", _I)
_REQUEST = re.compile(r"\b(?:suggest\w*|recommend\w*|advice|tips?|ideas?|should\s+i|should\s+we|can\s+i|could\s+i|help\s+me|"
                      r"best\s+(?:ways?|time|move|practices?|options?|approach)|what\s+are\s+(?:some|my\s+options)|any\s+(?:good|common)|"
                      r"brainstorm|write|draft|create|outline|show\s+me|explain|walk\s+me\s+through|how\s+(?:do|can|would|could|should)|"
                      r"what\s+can\s+you\s+tell|what\s+do\s+i\s+need|what\s+would|what\s+approach\w*|(?:can|could)\s+you)\b", _I)
_KO_PAST = re.compile(r"했(?:지|었|더라|나|니|어|던|는지)|였(?:지|더라|나|니)|었(?:지|더라|나|니|던)|았(?:지|더라|나|니|던)|말한|말했|얘기한|이야기한|지난번|예전에|전에|아까|기억|요약|정리해")
_KO_REQUEST = re.compile(r"추천|제안|조언|팁|아이디어|어떻게\s*(?:하|해|할)|(?:해|써|만들어|알려|골라|짜|도와)\s*(?:줘|줄래|주세요|주실)|좋을까|할까|방법")


_LASTING = re.compile(r"\b(?:do|does|don['\u2019]t|is|are|am|have|has|currently|current|now|these\s+days|still)\b|\b(?:what|who|where|how)['\u2019]s\b", _I)
_OVER = re.compile(r"\b(?:did|was|were|had|before|previous(?:ly)?|used\s+to|first|initial(?:ly)?|original(?:ly)?|when|ago|last|order|you)\b", _I)
_KO_LASTING = re.compile(r"지금|현재|요즘|이제|아직")


def lasting(question):
    """Asks for something that holds now, so that of two answers the later one counts: "How many bikes do I own?", "How many
    birds have I seen?", not "When did I ...", "What did you ..."."""
    return kind(question) != REQUEST and (bool(_LASTING.search(question)) and not _OVER.search(question) or bool(_KO_LASTING.search(question)))


def reworded(question, way=0):
    """A request as the question what the one who asks prefers, for a reader that looks for answers."""
    return (f"What do I prefer, avoid or always want when it comes to this? {question}",
            f"I prefer something particular, or always want it a certain way, when I ask: {question}")[way]


def kind(question):
    if _PAST.search(question) or _KO_PAST.search(question):
        return PAST
    return REQUEST if _REQUEST.search(question) or _KO_REQUEST.search(question) else STATE
