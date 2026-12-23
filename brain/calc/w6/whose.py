"""Whose words does a question ask for: the user's own, the assistant's, or both?

"What was the hostel you recommended?" and "our previous conversation about ..." want something the assistant
said. "Where did I say I was going?" wants the user, and so does "Can you suggest a hotel?": it asks for new advice,
and what helps is what the user has told before. "Summarise everything we discussed" wants both.
The English cues were written after reading the choosing half of the data (docs/bench/w6_criteria.md); the Korean ones
are translations of them and have never been measured.
"""

import re

USER, ASSISTANT, BOTH = "user", "assistant", "both"

_I = re.IGNORECASE
_SAID = r"(?:said|told|mentioned|recommended|suggested|gave|given|provided|outlined|explained|described|listed|proposed|" \
        r"shared|advised|offered|pointed|showed|shown|wrote|written|created|made|taught|came|walked|helped|guided|used|" \
        r"answered|noted|referred|compared|discussed|talked|covered|identified|highlighted|warned|drafted|generated)"
_SAY = r"(?:say|tell|mention|recommend|suggest|give|provide|outline|explain|describe|list|propose|share|advise|offer|" \
       r"point|show|write|create|make|teach|come|walk|help|guide|use|answer|note|refer|compare|identify|highlight|warn)"
_BETWEEN = r"(?:\s+(?:just|also|already|previously|earlier|once|originally|initially|first|specifically|finally|had|have|'ve|kindly|even))*"
_YOU = re.compile(rf"\byou(?:'d|'ve|\u2019d|\u2019ve)?{_BETWEEN}\s+{_SAID}\b|\bdid\s+you{_BETWEEN}\s+{_SAY}\b|"
                  rf"\byour\s+(?:\w+\s+){{0,2}}(?:recommendations?|suggestions?|advice|answers?|explanations?|responses?|tips?|proposals?)\b", _I)
_ME = re.compile(rf"\bI(?:'d|'ve|\u2019d|\u2019ve)?{_BETWEEN}\s+{_SAID}\b|\bdid\s+I{_BETWEEN}\s+{_SAY}\b", _I)
_CHAT = re.compile(r"\b(?:previous|last|earlier|past|prior|recent)\s+(?:conversations?|chats?|discussions?|sessions?|talks?)\b|"
                   r"\b(?:conversation|chat|discussion)\s+(?:earlier|before|last\s+\w+)\b", _I)
_AGAIN = re.compile(r"\bremind\s+me\b|\bdo\s+you\s+remember\b|\bif\s+you\s+remembered\b", _I)
_MINE = re.compile(r"\b(?:remind\s+me|do\s+you\s+remember)\b.*?\b(?:my|mine|our|I)\b", _I | re.DOTALL)
_WHOLE = re.compile(r"\b(?:summary|summaries|summari[sz]e|recap|overview\s+of\s+(?:our|my))\b", _I)

_KO_YOU = re.compile(r"(?:네가|니가|너가|당신이|어시스턴트가|챗봇이|AI가)\s*(?:\S+\s+){0,4}?\S*(?:추천|제안|말|알려|설명|권)\S*|"
                     r"(?:추천|제안|알려|설명|권)\s*해?\s*(?:줬던|준|주었던|주신|주셨던)")
_KO_ME = re.compile(r"(?:내가|제가|나는|저는)\s*(?:\S+\s+){0,4}?\S*(?:말|얘기|이야기|언급|알려)\S*(?:했|한|던|줬|준)\S*")
_KO_CHAT = re.compile(r"(?:지난|저번|이전|예전|앞선|전)\s*(?:번)?\s*(?:대화|채팅|얘기|이야기)")
_KO_AGAIN = re.compile(r"다시\s*(?:한번\s*)?(?:알려|말해)|기억나")
_KO_WHOLE = re.compile(r"요약|정리해")


def whose(text):
    """USER, ASSISTANT or BOTH."""
    if _WHOLE.search(text) or _KO_WHOLE.search(text):
        return BOTH
    you, me = bool(_YOU.search(text) or _KO_YOU.search(text)), bool(_ME.search(text) or _KO_ME.search(text))
    if you:
        return BOTH if me else ASSISTANT
    if me:
        return USER
    if _CHAT.search(text) or _KO_CHAT.search(text):
        return ASSISTANT
    # "Remind me what the average was" repeats what the assistant said, "remind me who my dentist is" does not
    return ASSISTANT if _AGAIN.search(text) and not _MINE.search(text) or _KO_AGAIN.search(text) else USER
