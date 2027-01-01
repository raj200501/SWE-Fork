"""Regular expressions for what a person does in a follow-up message.

Each label is a yes/no question about one message. Patterns look at one sentence at a time and prefer precision:
"always" counts in "always run the tests", not in "it always crashes". They were written by reading development
conversations only. The audit measures on other conversations how often they are wrong, in both directions.
"""
from __future__ import annotations

import re

LABELS = {
    "correction":
        "The person says that something the agent did is wrong, incomplete, broken or not what they wanted, or "
        "tells it to undo or redo it. A failure report about the agent's work counts. New work, questions, approval "
        "and chores such as merging or re-running do not.",
    "standing_rule":
        "The person gives an instruction or convention that holds beyond the one change at hand: for all similar "
        "code, cases or future work ('always', 'never', 'from now on', 'every X must', 'we do not do Y here'). A "
        "single edit in many places is not a rule.",
    "scoped_exception":
        "The person limits an instruction or behaviour to certain places or cases, or exempts some from it ('only "
        "in', 'except for', 'not for', 'leave X as it is', 'do not touch X'). A plain condition inside a feature "
        "request is not enough.",
    "revision":
        "The person changes or withdraws something that they themselves asked for or agreed to earlier.",
}


def _any(*patterns: str) -> re.Pattern[str]:
    return re.compile("|".join(f"(?:{pattern})" for pattern in patterns), re.I)


# Where a command can start: at the start of a clause, or after a word that hands over to it.
_CLAUSE = r"(?:^|[,;:(]\s*|\s-\s|\b(?:please|and|but|also|then|so|to|just|should|must|shall|need to|have to)\s+)"
_START = r"(?:^|[,;:]\s*|\s-\s|\b(?:please|and|but|also|pls|you (?:must|should))\s+)"
_NOT = r"(?:do not|don't|dont|must not|should not|shouldn't|never)"
# Words between "every" and "must". Pronouns and verbs of being would start another clause.
_GAP = r"(?:(?!(?:it|they|we|you|i|this|that|there|is|are|was|which|who|what|when|if)\b)[\w'/-]+\s+)"
_PAST = r"(?:mind|been|was|were|had|got|did|used|\w{3,}[^e]ed)\b"
# "do not add comments" bans in general, "do not add the comment" and "do not push yet" do not.
_GENERAL = (r"(?!(?:the|this|that|these|those|it|them|your|my|our|his|her|its|a|an|any|me|us|be|to|so|too|into|up|more"
            r"|yet|anything|CODE|LINK)\b)")
_CONVENTIONS = r"\b(?:conventions?|guidelines?|standards?|styles?|rules?|polic(?:y|ies)|practices?)\b"
_ONE_OFF = (r"(?! (?:pass|is|do is|result|be (?:\w+ )?(?:addressed|fixed|resolved|green|adjusted|updated|changed"
            r"|removed|renamed|moved|migrated|converted|done|checked|reviewed|deleted|push\w*"
            r"|a (?:separate )?commit)))")
_LIMITABLE = (r"(?:add|allow|apply|use|enable|disable|run|show|display|do|make|keep|test|support|include|set|call|check"
              r"|compute|create|return|render|trigger|log|load|execute|start|stop|define|generate|build|write|publish"
              r"|update|change|fix|remove|highlight|unwrap|deploy|import|install|print|send|store|validate|require)")
_PLACES = r"(?:for|in|on|when|if|where|within|during)"
_LEAD = r"^(?:please |also |and |but |so |then )*"

CUES = {
    "correction": _any(
        # Something fails.
        r"\bFAILURE\b", r"\bfail(?:s|ed|ing|ures?)?\b",
        r"\berror(?:s|ed|d|ing)?\b(?! (?:handl|messages?|codes?|bound))",
        r"\b(?:broken?|breaks|breaking|broke|crash\w*|buggy|regress\w*|leaks|leaking)\b",
        r"(?<!prevent )(?<!avoid )(?<!potential )(?<!possible )\bbugs?\b", rf"{_CLAUSE}fix\b(?! (?:\w+ )*conflicts?)",
        r"\b(?:is|are|'s|has|have|had|same|another|an?) (?:\w+ ){0,3}(?:issues?|problems?)\b",
        # Something is not as it should be.
        r"\b(?:does|did|is|are|was|were|has|have|ca)(?:n't|nt)\b", r"\b(?:does|did|is|are|was|were|has|can) ?not\b",
        r"\b(?:won't|wont|will not|don't|do not|dont) (?:work|show|display|match|build|compile|pass|appear|load|run"
        r"|exist|render|look)\b",
        r"\b(?:wrong(?:ly)?|incorrect(?:ly)?|inaccurate|mistakes?|missing|incomplete|unfinished|unnecessary|redundant"
        r"|useless|pointless|worse|overkill|hallucinat\w*|confusing|misleading|unrelated|weird|strange|ugly)\b",
        r"\bnot (?:properly|correctly|fully|really|correct|right|true|working|good|what|how|ideal|acceptable|needed"
        r"|necessary|relevant|valid|enough)\b",
        r"\bno (?:longer|need|effect|difference)\b", r"\bnothing (?:happen|chang|show|appear)\w*",
        r"\btoo (?:complicated|complex|long|short|small|big|large|many|much|verbose|slow|eager|late|early|dark|wide)\b",
        r"\bstill\b", r"\b(?:this|that|it|these|those|they) should(?:n't| not)?\b", r"^(?:must|should|needs? to) be\b",
        r"\bshould ?be (?:deleted|removed|renamed|moved|changed|replaced|reverted|called|named|in|under|inside)\b",
        # The person objects to what the agent did or asks it to take it back.
        r"^(?:no|nope|but|wait)\b", r"^(?:ok(?:ay)?|yes|good|great|nice|thanks|sure)\b[,.]? but\b",
        r"\byou (?:forgot|missed|removed|deleted|ignored|misunder\w+|misread|skipped|were (?:supposed|asked|told))\b",
        r"\byou (?:should|must|need to|have to|were to)\b", r"\bi (?:don't|do not|dont) (?:think|like|see|want)\b",
        r"\bi (?:asked|told|said|meant|expected|would rather|thought)\b",
        r"\b(?:revert|undo|redo|restart|roll ?back|get rid of)\b|\bfrom scratch\b|\bstart over\b",
        rf"{_CLAUSE}(?:remove|delete|drop|rename|discard)\b", r"\binstead\b|\brather than\b",
        r"\b(?:wtf|omfg|ffs|bullshit|crap|damn)\b|\bfuck"),
    "standing_rule": _any(
        # "always" and "never" as commands, not as descriptions ("it always fails", "never completed").
        rf"{_CLAUSE}(?<!either )always\s+(?!(?:been|was|is|are|the|a|an|one|on)\b)\w+(?<!\ws)\b|, always\W*$",
        rf"{_CLAUSE}never\s+(?!{_PAST})\w+(?<!\ws)\b|\b(?:do not|don't) ever\b",
        # A duty for a whole class of things.
        rf"\b(?:every|each|all|any) {_GAP}{{1,5}}(?:must|should|shall|needs? to|ha(?:s|ve) to|ought to)\b{_ONE_OFF}",
        rf"\bno {_GAP}{{1,4}}(?:must|should|may)\b", rf"^only {_GAP}{{1,8}}(?:must|should|needs?)\b",
        # Time without end.
        r"\b(?:from now on|going forward|henceforth|from here on)\b",
        r"^(?:please|always|never|do not|don't|make sure|remember)\b.{0,100}\bin (?:the )?future\b",
        r"\bin (?:the )?future,? (?:please |always |never |do not |don't |make sure |use |avoid |when you )",
        r"\b(?:whenever|every time|each time|any time|anytime) (?:you|we)\b",
        r"\bbefore (?:every|each|any) (?:commit|push|submission|change|pr|pull request|release)\b",
        r"\b(?:remember|make sure|always|must|never|do not|don't)\b.{0,60}"
        r"\b(?:before|without) (?:you )?(?:commit|push|submit|runn|test)\w*",
        r"(?:^|\bplease |\band )remember (?:to|that you)\b",
        # Named conventions and habits of the project.
        rf"\bas a (?:general )?rule\b|\brule of thumb\b|\bby convention\b|\bour (?:\w+ )?{_CONVENTIONS}",
        rf"\b(?:follow|stick to|adhere to|respect|violat\w+) (?:the|our|these|those|this|existing)\b.{{0,40}}"
        rf"{_CONVENTIONS}",
        rf"(?<!can )(?<!that )(?<!so )(?<!what )\bwe (?:(?:always|never|usually|normally|typically|generally)"
        rf"\s+(?!{_PAST})|(?:prefer|avoid|try to avoid|only use)\b)",
        r"(?<!so )(?<!that )(?<!if )(?<!when )\bwe (?:don't|do not|dont) (?:ever )?(?:use|add|commit|allow|introduce"
        r"|rely|write|mock|log|put|include|import|hard-?code|expose|catch|ship|check in|duplicate|run|break|create"
        r"|store|test)\b(?! (?:this|that|it|those|these)\b)(?!.*\b(?:any ?more|yet)\b)",
        r"\b(?:use|prefer|avoid|write|keep|put|name)\b.{1,80}\b(?:in|for) this (?:project|repo|repository|codebase)\b",
        rf"{_CLAUSE}prefer (?!it|this|that|to).{{1,60}}\b(?:over|to|instead)\b",
        # A ban without a definite object is a ban in general: "do not commit generated files".
        rf"{_START}(?:{_NOT}|stop)\s+(?:commit|check in|push|submit|use|add|create|introduce|allow|mix|hard-?code"
        rf"|assume|guess|duplicate|over-?engineer|include|log|leave|rely|write|put|import|invent|ask|prompt)(?:ing)?\s+"
        rf"{_GENERAL}\w",
        r"(?:^|[,;:]\s*|\b(?:should|must|please|and|also|let|let's|lets) )avoid (?!the|this|that|it)\w",
        # Written down for next time.
        r"\b(?:add|put|document|write|include|update|mention|suggest|clear)\b.{0,60}\b(?:(?:copilot|agent|claude|repo|cursor"
        r"|your|custom)(?:[ -]level)?[ -](?:\w+ )?(?:instructions?|rules|memory)|(?:agents|claude|gemini)\.md)\b",
        r"\b(?:shouldn't|should not|shouldnt) have to (?:keep )?(?:say|tell|ask|repeat)\w*"
        r"|\bhow many times (?:do|have) i\b"),
    "scoped_exception": _any(
        r"(?<!/)\bexcept(?! (?:is|that)\b)(?! (?-i:[A-Z])\w+)(?= \w)",
        r"\bwith the exception of\b|\b(?:all|everything|everywhere) but\b|\bapart from\b|\bother than (?!that)",
        rf"(?<!need to ){_START}exclude\b", r"\bbut not (?:for|in|on|when|if|the)\b",
        # "only" attached to a command or a duty, not to a description ("it only fails in Firefox").
        r"\b(?:should|must|shall|needs? to|want (?:you|it|this|them|these)|let's|lets|please|make)\b.{0,80}"
        rf"(?<!if and )\bonly\b.{{0,40}}\b{_PLACES}\b",
        rf"{_LEAD}only {_LIMITABLE} .{{0,40}}\b{_PLACES}\b", rf"{_LEAD}{_LIMITABLE} .{{0,60}}\bonly (?:to|{_PLACES})\b",
        rf"{_LEAD}{_LIMITABLE} .*\b(?:for|in|on) (?:the |this )?(?:[\w-]+ ){{1,3}}only\W*$",
        rf"\bbut only (?:the|this|that|those|these|{_PLACES})\b", r"\bfor now\b.{0,30}\bonly\b",
        # Leave something alone.
        r"\b(?:leave|keep) .{1,60}?\b(?:alone|as[- ]is|as it is|as they are|unchanged|untouched|intact)\b",
        rf"{_START}{_NOT} (?:touch|change|modify|alter|edit)\b(?! (?:any ?thing|code|any (?:code|files?)|files)\b)"
        r"(?! .{0,20}\b(?:yet|further)\b)",
        r"\b(?:do not|don't|should|must|no need|never|always|keep|please|need)\b.{0,120}"
        r"\bunless\b(?! (?:i'?m|i am|we're|you can think))",
        rf"{_START}(?:limit|restrict)\b.{{0,60}}\bto\b|\bshould be (?:limited|restricted) to\b"),
    "revision": _any(
        r"^(?:(?:ok(?:ay)?|hm+|oh|ah|no|nah|well|wait),? )*actually\b[,:;]? (?:let'?s|can|could|don'?t|do not|no\b"
        r"|please|pls|we (?:don'?t|do not|can|should|could|need)|i (?:changed|think (?:we|it)|want|would|still want"
        r"|prefer|do want|don't)|make|use|show|keep|just|how (?:about|bout)|go|put|remove|drop|better|never|leave|add"
        r"|say|\w+ should)\b", r"^(?:no|ah|oh),? wait\b",
        r"\bon second thou?ght|\bchang(?:ed|e|ing) my mind\b|\bchange of plans?\b",
        r"(?<!don't )(?<!not )(?<!\bi )\b(?:scratch|scrap|disregard|forget) (?:about )?(?:that|this|it|the|my|what)\b",
        r"\bnever ?mind\b|\bignore (?:my|that) (?:previous|last|earlier|above|prior)\b",
        r"\b(?:let'?s|lets) (?:go back(?! to \w+ing)|revert|undo|drop|abandon|switch|rather|not do)\b",
        r"(?<!what )\bi (?:was wrong|made a mistake|misspoke|meant|take (?:that|it) back)\b"
        r"|\bmy (?:mistake|bad|apologies)\b",
        r"^(?:oh,? |no,? )?sorry,? (?:no\b|not\b|i mean|re-?plan|forget|ignore|use\b|change|wrong"
        r"|(?:\w+ ){1,4}should\b)",
        r"\bwe (?:have |'ve )?decided (?:to|not|that|against)\b",
        r"\b(?:go|switch|change|move|put|bring|add) (?:(?!come)\w+ ){0,4}?back\b(?!-| end| and| through| over)",
        r"\b(?:re-?add|re-?enable)\b|\badd .{1,40} again\b",
        r"\b(?:we|i) (?:do )?no longer (?:need|want)\b",
        r"\b(?:don't need|do not need|don't want|do not want|no need) .{0,40}\bany ?more\b",
        r"\b(?:close|abandon|discard|cancel) (?:this|the) (?:pr|pull request|session|work|attempt|branch)\b"),
    # Not a label of its own. It tells whether work was left to which an earlier rule could apply.
    "new_work": _any(
        rf"(?:{_CLAUSE}|\b(?:now|can you|could you|can we|let's|lets|you)\s+)(?:also |now |then )?"
        r"(?:add|implement|create|build|write|support|introduce|extend|develop|generate|make|include)\b",
        r"\b(?:i|we) (?:want|need|would like|'d like) (?:to |you to )?(?:have |add |see )?(?:a|an|another|new|some)\b"),
}
# A question asks. It counts only if it is a request in the form of a question, or objects in one of these ways.
_REQUEST = re.compile(r"^(?:\w+,? ){0,2}(?:can|could|would|will|shall) (?:you|we|i)\b", re.I)
_OBJECTS = _any(r"\bFAILURE\b", r"\bstill\b.*\b(?:fail|error|broken|wrong|not)", r"^(?:no|nope)\b",
                r"\bwhy (?:did|do|are|were|have|would) you\b", r"\bwhy on earth\b",
                r"\bwhy (?:is|does|are|do) .*\b(?:still|not|missing|wrong|fail\w*)\b",
                r"\byou (?:forgot|missed|removed|deleted|ignored)\b",
                r"\b(?:can|could|would) you (?:please )?(?:fix|revert|undo|remove)\b")
_CONDITION = re.compile(r"(?<=\w) (?:if|unless|in case|whether)\b[^,;]*", re.I)
OPENING = 700  # People object at the start. Later parts of a long message describe the work.


def sentences(words: str) -> list[str]:
    return [part for part in re.split(r"(?<=[.!?;])\s+|\n+", words) if part]


def evidence(label: str, words: str) -> re.Match[str] | None:
    """The first place in the message that speaks for the label."""
    correction = label == "correction"
    for part in sentences(words[:OPENING] if correction else words):
        question = part.endswith("?")
        if correction:
            found = (_OBJECTS if question else CUES[label]).search(_CONDITION.sub("", part))
        else:
            found = None if question and not _REQUEST.match(part) else CUES[label].search(part)
        if found:
            return found
    return None


def labels_of(words: str) -> frozenset[str]:
    return frozenset(label for label in CUES if evidence(label, words))
