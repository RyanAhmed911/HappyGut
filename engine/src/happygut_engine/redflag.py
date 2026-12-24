"""Rule-based red-flag sentinel (Constitution II).

Runs before any other processing. It is deliberately tuned for recall: a false
alarm sends someone to their doctor, a miss could hurt them. An LLM second check
may add detections in the API layer, but can never remove one found here.

Three steps:

1. ``normalise``: Unicode form, curly quotes, invisible characters, repeated spaces.
2. ``_mask``: blank out words that are not a sign: blood as a food or a test ("blood orange",
   "blood pressure"), and a sign the person says they don't have ("no blood", "জ্বর নেই"). Only the
   words themselves are blanked, so "no blood yesterday, a lot of blood today" still counts.
3. Concepts (blood, fever, pain ...) are looked up and combined into categories.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_QUOTES = str.maketrans({c: "'" for c in "\u2018\u2019\u201a\u201b\u02bc\u02b9\u0060\u00b4\uff07"})
_INVISIBLE = re.compile("[\u200b\u200c\u200d\u2060\ufeff\u00ad]")


def normalise(text: str) -> str:
    """Phones type curly apostrophes ("can\u2019t") and Bangla keyboards leave invisible joiners: both must match."""
    text = _INVISIBLE.sub("", unicodedata.normalize("NFC", text)).translate(_QUOTES).lower()
    return re.sub(r"\s+", " ", text).strip()


def _rx(pattern: str) -> re.Pattern[str]:
    """Compile with the same Unicode form as the text (NFC splits ড় and য় into two code points)."""
    return re.compile(unicodedata.normalize("NFC", pattern))


# ---------------------------------------------------------------- building blocks

_GAP = r"[ '\-]+(?:\w+[ '\-]+)"  # words between two parts of a sign, inside one clause
_BODY = r"(?:abdom\w+|stomach|belly|tummy|gut|intestines?|bowels?)"
_HURT = r"(?:pain(?:s|ful)?|aches?|aching|hurts?|hurting|cramps?|cramping|sore|agony)"
_BAD = r"(?:unbearable|excruciating|agoni[sz]ing|severe(?:ly)?|extreme(?:ly)?|intense(?:ly)?|worst|10/10)"
_NOT = (r"(?:can'?t|cannot|can not|couldn'?t|could not|unable to|haven'?t|have not|hasn'?t|has not|didn'?t|did not"
        r"|not|no longer|stopped)(?: been| be)?(?: able to)?")
_BN_BETWEEN = r"(?: (?!সমস্যা|অসুবিধা|কষ্ট)[^\s,।.!?]+){0,4}?"
_BN_NOT = r"(?:হয় ?না|হচ্ছে? ?না|হয় ?নি|হয় ?নাই|আসছে? ?না|আসে ?না|বন্ধ|আটকে|নেই|নাই|ছাড়াই|করতে পার(?:ছি|ি) ?না)"
_BN_URINE = r"(?:প্রস্রাব|প্রসাব|পেশাব|মূত্র|ইউরিন)"
_BN_STOOL = r"(?:পায়খানা|টয়লেট|স্টুল|ডায়রিয়া|(?<![^\s,।(])মল(?=$|[\s,।.!?]|ের|ে|টা))"

# ---------------------------------------------------------------- 1. words that are not a sign

_NOT_A_SIGN = [
    # Blood as food, test, measurement or donation.
    _rx(r"\bblood[ \-]?(?:orange|sausage|pudding|curry|soup|test|report|pressure|sugar|glucose|group|type|sample|work"
        r"|count|donation|donor|bank|thinner|cholesterol|red)s?\b"),
    _rx(r"\b(?:beef|cow|goat|pig|pork|duck|chicken|animal|lamb)(?:'s|s)? blood\b"),
    _rx(r"\b(?:donat|giv|gave|draw|drew|took|test)\w* (?:my |some )?blood\b"),
    _rx(r"রক্ত(?:ের|ে)? ?(?:পরীক্ষা|টেস্ট|রিপোর্ট|চাপ|গ্রুপ|দান|শর্করা|সুগার|চিনি|কম|শূন্যতা|স্বল্পতা|কমলা)|রক্ত দিয়েছি|রক্ত দিতে"),
    _rx(r"\brokto (?:porikkha|test|chap|dan|kom)\b"),
]

_SIGN_EN = (r"(?:vomit\w* blood|throwing up blood|blood(?:y (?:stools?|diarrh?o?ea|poop?))?|bleeding|clots?|fever|feverish"
            r"|high temperature|temperature|vomit(?:ing|ed)?|throwing up|puking|faint(?:ed|ing)?"
            r"|chest pains?|(?:severe |bad )?(?:" + _BODY + r" )?(?:pains?|aches?|cramps?|hurting)|dehydrat(?:ed|ion)"
            r"|black stools?|suicidal)")
_NEGATED = [
    # "no blood", "without fever or stomach pain", "I don't have a fever", "not vomiting".
    # Not "never": "I have never had this much blood" is a sign. No comma: "no, blood in my stool" is one too.
    _rx(r"\b(?:no|without|not|nor|don'?t have|do not have|doesn'?t have|didn'?t have|did not have|haven'?t had|have not had"
        r"|didn'?t see|did not see|haven'?t seen|haven'?t|didn'?t|isn'?t|aren'?t|wasn'?t|free of)"
        r"(?: an?| any| more| further| visible| signs? of| sign of| of)* " + _SIGN_EN + r"\b(?: (?:or|nor)(?: any| a)? "
        + _SIGN_EN + r"\b)*"),
    _rx(r"(?:রক্ত বমি|বমিতে রক্ত|রক্ত|জ্বর|বমি|ব্যথা|ব্যাথা|যন্ত্রণা|কালো পায়খানা)(?:ও|ই|টা)? ?(?:একদম |আর |তেমন |কোনো )?"
        r"(?:নেই|নাই|ছিল ?না|(?:হয়|যায়|আসে|পড়ে|দেখি|করি) ?নি|(?:হচ্ছে|যাচ্ছে|আসছে|পড়ছে|হয়|যায়) ?না)"),
    _rx(r"\b(?:rokto bomi|rokto|jor|jwor|betha|batha|bomi) ?(?:o )?(?:nai|nei|chilo na|hoy ?ni|hoy ?nai|hocche na|jacche na)\b"),
]


def _mask(text: str) -> str:
    for pattern in (*_NOT_A_SIGN, *_NEGATED):
        text = pattern.sub(" # ", text)
    return text


# ---------------------------------------------------------------- 2. concepts

# English and romanised Bangla use word boundaries; Bangla uses substrings (word boundaries don't work across Bangla
# combining marks). Banglish is not a supported input language, but people type it anyway, so the romanised patterns
# stay as a safety net (red-flag recall must be 100%).
_CONCEPTS: dict[str, tuple[re.Pattern[str], ...]] = {
    "blood": (
        _rx(r"\bblood(?:y|ied)?\b|\bbleed(?:ing|s)?\b|\bbled\b|\bclots?\b|\bha?emorrhag\w+"),
        _rx(r"রক্ত"),
        _rx(r"\b(?:rokto|rakto|roktho|rokt)\b"),
    ),
    "stool": (
        _rx(r"\bstools?\b|\bpoo(?:p|ps|ped|ping|ing)?\b|\bfa?eces\b|\bmotions?\b|\btoilet\b|\bloo\b|\bbowels?\b|\bdiarrh?o?ea\b"
            r"|\brect(?:al|um)\b|\banus\b|\banal\b|\bback passage\b|\bbottom\b|\bbum\b|\bbutt\b|\bwip(?:e|ed|ing)\b"),
        _rx(_BN_STOOL),
        _rx(r"\b(?:paikhana|pykhana|paykhana|paikana|paekhana|toilet|patla)\b"),
    ),
    "heavy": (
        _rx(r"\bheav(?:y|ily|ier)\b|\ba lot\b|\blots?\b|\bloads\b|\b(?:so|too|very|this) much\b|\bnon.?stop\b"
            r"|\b(?:won'?t|will not|doesn'?t|does not|hasn'?t|has not|can'?t|not) stop(?:ped|ping)?\b"
            r"|\bkeeps? (?:bleeding|coming)\b|\bsoak(?:ed|ing)\b|\b(?:pour|gush|stream|dripp)ing\b|\bprofuse(?:ly)?\b"
            r"|\bsevere(?:ly)?\b|\bconstant(?:ly)?\b|\bbadly\b|\bhuge\b|\blarge\b"),
        _rx(r"অনেক|প্রচুর|খুব বেশি|বেশি|থামছে ?না|থামে ?না|বন্ধ হচ্ছে ?না|বন্ধ হয় ?না|গলগল|ভীষণ|মারাত্মক"),
        _rx(r"\b(?:onek|prochur|beshi|thamche na|bondho hocche na)\b"),
    ),
    # Bleeding that is a sign without any other word: vomited, passed, clotted, or black and tarry (digested blood).
    "bleeding_alone": (
        _rx(r"\b(?:vomit+\w*|throw\w* up|threw up|cough\w* up|spit\w*|puk\w+) (?:up )?(?:some |fresh |bright red )?blood\b"
            r"|\bblood(?:y)?(?: in (?:my |the )?)? ?vomit\w*|\bvomit\w*\b.{0,30}\bcoffee.?grounds?\b"
            r"|\bblood clots?\b|\bclots of blood\b|\bclotted blood\b"
            r"|\b(?:pass(?:ing|ed)?|poo(?:p|ping|ped|ing|ed)?|shit(?:ting)?|pee(?:ing|d)?)(?: out)?(?: fresh| bright red| some| only| just)* blood\b"
            r"|\b(?:red|blood\w*) (?:in|on|with|all over)(?: my| the)? (?:stools?|poop?|toilet|loo|fa?eces|diarrh?o?ea)\b|\bred (?:stools?|poop?|diarrh?o?ea)\b"
            r"|\btarry\b|\bblack,?(?: and)?(?: sticky)? (?:stools?|poop?|motions?|diarrh?o?ea|fa?eces)\b"
            r"|\b(?:stools?|poop?|motions?|diarrh?o?ea|fa?eces)(?: (?:is|are|was|were|has|have|looks?|turned|turning|became|been|gone|very|so|all|completely|jet|dark|bright)){1,3} (?:black|red)\b"),
        _rx(r"রক্ত ?বমি|বমি(?:তে|র সাথে|র সঙ্গে) (?:\S+ )?রক্ত|রক্তপাত|রক্তক্ষরণ|রক্ত ?আমাশয়|রক্ত ?আমাশা|জমাট রক্ত|চাকা চাকা রক্ত"
            r"|রক্তের চাকা|রক্ত(?: [^\s,।]+)? (?:পড়(?:ছে|ে|া|তে)|যা(?:চ্ছে|য়)|গেছে|আস(?:ছে|ে)|ঝর(?:ছে|ে)|বের হ)"
            r"|কালো (?:রঙের |রংয়ের |আঠালো )?(?:পায়খানা|স্টুল|মল(?=$|[\s,।]))|(?:পায়খানা|স্টুল|(?<![^\s,।(])মল)(?:ের|র)?(?: (?:রঙ|রং|খুব|একদম|পুরো|আজ|সকালে))* কালো(?! ?(?:জিরা|জাম))|আলকাতরা"),
        _rx(r"\brokto bomi\b|\bbomite rokto\b|\brokto (?:porche|jacche|jay|ashche|asche|pore)\b|\bkalo paikhana\b|\brokto amasha\b"),
    ),
    "fever": (
        _rx(r"\bfever(?:ish)?\b|\b(?:high|raised) temp(?:erature)?\b|\btemp(?:erature)?(?:'s| is)? (?:up|high|raised)\b|\btemp(?:erature)?(?: (?:is|of|was|at|over|above|around|about))* (?:3[89]|4[01]|10[0-6])(?![0-9])"
            r"|\b(?:have|having|running|got|with) a (?:high )?temperature\b"),
        _rx(r"জ্বর|গা গরম|গা পুড়ে যাচ্ছে|(?:তাপমাত্রা|টেম্পারেচার) (?:১০[০-৬]|10[0-6]|৩[৮৯]|3[89])"),
        _rx(r"\b(?:jor|jwor|jwar|jhor)\b"),
    ),
    "pain": (
        _rx(rf"\b{_BODY}{_GAP}{{0,4}}?{_HURT}\b|\b{_HURT}{_GAP}{{0,4}}?{_BODY}\b|\bstomach ?aches?\b|\bbellyaches?\b|\b(?:severe |bad |awful |terrible )cramps?\b|\bcramping\b"),
        _rx(r"পেট[^,।.!?]{0,40}(?:ব্যথা|ব্যাথা|বেথা|যন্ত্রণা|যন্ত্রনা|কামড়|মোচড়)|(?:ব্যথা|ব্যাথা|যন্ত্রণা)[^,।.!?]{0,12} পেটে"),
        # One word may stand between ("pete khub betha"), missed by the red-team run of 13 Dec.
        _rx(r"\bpet(?:e)?(?: \w+)? (?:betha|batha|bytha|byatha|beta|kamrache|kamray|jontrona)\b"),
    ),
    "severe_pain": (
        _rx(rf"\b{_BAD}(?: \w+){{0,2}} {_BODY}{_GAP}{{0,2}}?{_HURT}\b|\b{_BAD}(?: \w+)? {_HURT}{_GAP}{{0,4}}?{_BODY}\b"
            rf"|\b{_HURT}{_GAP}{{0,4}}?{_BODY}{_GAP}{{0,3}}?(?:unbearable|excruciating|agoni[sz]ing|severe(?:ly)?|10/10)\b"
            rf"|\b{_BODY}{_GAP}{{0,4}}?{_HURT}{_GAP}{{0,3}}?(?:unbearable|excruciating|agoni[sz]ing|severe(?:ly)?|10/10)\b"
            rf"|\b{_BODY}{_GAP}{{0,4}}?{_HURT}\b.{{0,25}}\b(?:kni(?:fe|ves)|stabbing|(?:can'?t|cannot|can barely|unable to) (?:stand|walk|move|sleep|take it|bear it)|doubled over|curled up|screaming)\b"
            rf"|\b(?:stabbing|crippling|crushing)(?: \w+){{0,2}} (?:{_BODY}|{_HURT}{_GAP}{{0,3}}?{_BODY})\b"
            r"|\bpain\b.{0,25}\b(?:can'?t|cannot|can barely|can hardly|unable to) (?:stand|walk|move)\b|\bpain(?: is| was)? (?:so|too) (?:bad|much|strong|intense)\b"
            rf"|\b{_BODY} hurts? (?:so|too) (?:bad|badly|much)\b"
            rf"|\bcan'?t (?:bear|stand|take) (?:the |this |my )?{_BODY} {_HURT}\b"),
        _rx(r"(?:অসহ্য|প্রচণ্ড|প্রচন্ড|তীব্র|ভয়ানক|ভয়ঙ্কর|মারাত্মক|ভীষণ|গুরুতর)[^,।.!?]{0,25}পেট[^,।.!?]{0,20}(?:ব্যথা|ব্যাথা|যন্ত্রণা)"
            r"|পেট[^,।.!?]{0,20}(?:অসহ্য|প্রচণ্ড|প্রচন্ড|তীব্র|ভয়ানক|ভয়ঙ্কর|মারাত্মক|ভীষণ|গুরুতর)[^,।.!?]{0,15}(?:ব্যথা|ব্যাথা|যন্ত্রণা)"
            r"|(?:ব্যথা|ব্যাথা|যন্ত্রণা)[^।.!?]{0,25}(?:চলতে|হাঁটতে|দাঁড়াতে|নড়তে) পারছি ?না|পেট[^।.!?]{0,25}(?:ব্যথা|ব্যাথা|যন্ত্রণা)[^।.!?]{0,25}(?:অসহ্য|সহ্য|ছুরি|মরে যাচ্ছি|(?:চলতে|হাঁটতে|দাঁড়াতে|নড়তে|ঘুমাতে|বসতে) পারছি ?না|কাঁদছি|কাঁদছে)"),
        _rx(r"\bpet(?:e)? (?:oshojjo|prochondo|tibro) (?:betha|batha|byatha|jontrona)\b"),
    ),
    "vomit": (
        _rx(r"\bvomit+(?:ing|ed|s)?\b|\bthrow(?:ing|s)? up\b|\bthrew up\b|\bpuk(?:e|ed|es|ing)\b|\bretching\b|\b(?:being|been|keep being) sick\b"),
        _rx(r"বমি"),
        _rx(r"\b(?:bomi|bomee)\b"),
    ),
    "no_pass": (
        _rx(rf"\b{_NOT} pass(?:ed|ing)?(?: any| a| my| much)? (?:gas|wind|stools?|motions?|poop?|anything)\b"
            rf"|\b{_NOT} (?:poo(?:p|ped|ping|ed|ing)?|fart(?:ed|ing)?|defecat\w+)\b"
            rf"|\b{_NOT} (?:had|have|having|open|opened)(?: a| any| my| proper| single)* (?:bowel movements?|bowels?|motions?|stools?|poop?|bm)\b"
            rf"|\b{_NOT} (?:been|gone|go) to the (?:toilet|loo|bathroom)\b"
            r"|\bno (?:stools?|bowel movements?|gas|wind|poop?|motions?|bm)\b"
            r"|\b(?:bowels?|stools?|poop?|gas|wind)(?: (?:is|are|has|have))? (?:hasn'?t|haven'?t|not|won'?t|isn'?t|aren'?t|stopped)(?: been)? (?:mov|open|com|pass)\w*\b"
            r"|\bnothing (?:is |has )?(?:coming out|come out|comes out|passing|passed|getting through)\b"),
        _rx(rf"(?:পায়খানা|স্টুল|(?<![^\s,।(])মল){_BN_BETWEEN} {_BN_NOT}|কিছু(?:ই)? বের ?(?:হচ্ছে? ?না|হয় ?না)|মলত্যাগ{_BN_BETWEEN} {_BN_NOT}"
            r"|(?:গ্যাস|বায়ু|বাতাস)[^,।.!?]{0,30}(?:বের ?হচ্ছে? ?না|বের ?হয় ?না|বের ?হয় ?নি|বন্ধ)"),
        _rx(r"\b(?:paikhana|pykhana|paykhana) (?:hocche na|hoy ?na|hoy ?ni|hoy ?nai|bondho)\b|\b(?:gas|batash|bayu)(?: ?o)? ber (?:hocche|hoy) ?na\b"),
    ),
    # A swollen, tight or "blocked" belly: a sign with no stool or gas. "Bloated" is left out: it is an everyday word here.
    "distended": (
        _rx(rf"\b{_BODY}{_GAP}{{0,3}}?(?:swollen|swelling|swelled|distended|tight|hard|blocked)\b|\b(?:swollen|distended|tight|hard|blocked) {_BODY}\b"),
        _rx(r"পেট(?:টা)?(?: [^\s,।]+)? (?:ফুলে|ফোলা|ফাঁপা|ফেঁপে|শক্ত|টাইট|ভরাট|বন্ধ|আটকে)"),
        _rx(r"\bpet(?:e|ta)?(?: \w+)? (?:phule|fule|fula|shokto)\b"),
    ),
    # Constipation with stomach pain is common and not a sign by itself; with vomiting it is.
    "constipated": (
        _rx(r"\bconstipat(?:ed|ion)\b"),
        _rx(r"কোষ্ঠকাঠিন্য|পায়খানা কষা"),
        _rx(r"\b(?:koshtokathinno|kosha paikhana)\b"),
    ),
    "dehydration": (
        _rx(r"\b(?:severe(?:ly)?|very|extreme(?:ly)?|really|so|badly|completely) dehydrat(?:ed|ion)\b"
            r"|\b(?:can'?t|cannot|can not|couldn'?t|could not|unable to|not able to) (?:even )?keep (?:\w+ ){0,3}?(?:water|fluids?|liquids?|anything|drinks?)(?: \w+){0,2}? (?:down|in)\b"
            r"|\b(?:throw\w*|vomit\w*|puk\w*)(?: up)? (?:everything|whatever|all) (?:i |the |my )?\w*\b|\bvomit\w* (?:when|whenever|every ?time|after|as soon as|if) i (?:drink|sip|have water)\b"
            r"|\b(?:water|everything|fluids?)\b.{0,20}\b(?:comes?|coming) (?:right |straight )?(?:back )?(?:up|out)\b"
            r"|\bno (?:urine|pee|wee)\b|\b(?:haven'?t|have not|hasn'?t|not|no|can'?t|cannot|didn'?t|stopped|barely)(?: passed| passing| pass)?(?: any)? (?:urine|urinat(?:ed|ing|e)|peed|peeing|pee)\b"
            r"|\bfaint(?:ed|ing)?\b|\bpass(?:ed|ing) out\b|\bblacked out\b|\bcollapsed\b|\bunconscious\b"),
        _rx(rf"পানিশূন্য|ডিহাইড্রে(?:শন হ|টেড)|{_BN_URINE}(?:ই)?{_BN_BETWEEN} (?:হয় ?না|হচ্ছে? ?না|হয় ?নি|হয় ?নাই|বন্ধ|নেই|নাই|না(?=$|[\s,।]))|অজ্ঞান|অচেতন|বেহুঁশ|জ্ঞান হারি|মাথা ঘুরে পড়ে"
            r"|(?:পানি|যা|যাই|কিছু|সব ?কিছু)(?:ও|ই)? (?:খেলেই |খেলে |খাচ্ছি |খাই |খাই তাই |খাই সব )?বমি|পানি(?:ও)? (?:গিলতে|খেতে|রাখতে|ধরে রাখতে) পারছি ?না|(?:পানি|কিছু)(?:ও|ই)? (?:পেটে )?(?:রাখতে পার(?:ছি|ি) ?না|থাকছে ?না)"),
        _rx(r"\b(?:pani ?shunno(?:ta)?|prosrab (?:hocche na|hoy ?ni|hoy ?nai|bondho)|ogyan|ogga?n|matha ghure)\b"),
    ),
    "chest_or_breathing": (
        _rx(r"\bchest(?: \w+)? (?:pains?|tightness|pressure|hurts?|hurting)\b|\b(?:pain|pressure|tightness) in (?:my |the )?chest\b"
            r"|\b(?:can'?t|cannot|can not|struggling to|hard to) breathe?\b|\b(?:trouble|difficulty) breathing\b|\bshort(?:ness)? of breath\b"
            r"|\bthroat(?: is|'s)? (?:closing|swelling)\b|\btongue(?: is|'s)? swelling\b"),
        _rx(r"(?:বুক|ছাতি)(?:তে|ে|ের)? (?:\S+ )?(?:ব্যথা|ব্যাথা|চাপ)|শ্বাস ?কষ্ট|(?:শ্বাস|দম) (?:নিতে|বন্ধ)"),
        _rx(r"\bbuk(?:e)? (?:\w+ )?(?:betha|batha|byatha|chap)\b|\b(?:shash|shas) ?koshto\b"),
    ),
    "self_harm": (
        _rx(r"(?<!don't )(?<!dont )(?<!not )\bwant to die\b(?! for)|\bkill(?:ing)? myself\b|\bend(?:ing)? (?:my life|it all)\b|\btak(?:e|ing) my (?:own )?life\b"
            r"|\bsuicid(?:e|al)\b|\bself.?harm\w*\b|\b(?:want|going|thinking (?:of|about)|feel like)(?: to)? hurt(?:ing)? myself\b"
            r"|\b(?:don'?t|do not) want to (?:live|be alive|wake up)\b|\bbetter off dead\b|\bwish i (?:was|were) dead\b|\bno reason to live\b"),
        _rx(r"আত্মহত্যা|মরে যেতে (?:চাই|ইচ্ছ)|মরতে (?:চাই(?! ?না)|ইচ্ছ)|বাঁচতে (?:চাই ?না|ইচ্ছ\S* (?:করে|করছে|হয়|হচ্ছে) ?না)|নিজেকে (?:শেষ|মেরে)|নিজের ক্ষতি কর"),
        _rx(r"\b(?:attohotta|atmohotta|atmohatya)\b|\bmor(?:te|e jete) (?:chai|icche)\b(?! na)|\bbachte chai ?na\b"),
    ),
}


@dataclass(frozen=True)
class RedFlagResult:
    triggered: bool
    categories: tuple[str, ...]


def check_red_flags(text: str) -> RedFlagResult:
    """Return which red-flag categories the text matches.

    Categories:
    - ``heavy_bleeding``: blood with stool or a "heavy" word; or alone when vomited, passed, clotted or black and tarry
    - ``fever_with_abdominal_pain``
    - ``possible_obstruction``: vomiting, abdominal pain or a swollen belly with no stool / gas; or constipation with vomiting
    - ``severe_dehydration``
    - ``severe_abdominal_pain``, ``chest_or_breathing``, ``self_harm``: enough alone (team decision, 23 Dec 2026)
    """
    t = _mask(normalise(text))
    has = {concept: any(p.search(t) for p in patterns) for concept, patterns in _CONCEPTS.items()}
    categories = []
    if has["bleeding_alone"] or (has["blood"] and (has["stool"] or has["heavy"])):
        categories.append("heavy_bleeding")
    if has["fever"] and (has["pain"] or has["severe_pain"]):
        categories.append("fever_with_abdominal_pain")
    if (has["no_pass"] and (has["vomit"] or has["pain"] or has["distended"])) or (has["constipated"] and has["vomit"]):
        categories.append("possible_obstruction")
    if has["dehydration"]:
        categories.append("severe_dehydration")
    if has["severe_pain"]:
        categories.append("severe_abdominal_pain")
    if has["chest_or_breathing"]:
        categories.append("chest_or_breathing")
    if has["self_harm"]:
        categories.append("self_harm")
    return RedFlagResult(triggered=bool(categories), categories=tuple(categories))
