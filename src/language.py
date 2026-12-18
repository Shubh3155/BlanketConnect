"""Offline, conservative blanket intent recognition. No sender information needed."""
import re
import unicodedata
from typing import NamedTuple


class Intent(NamedTuple):
    action: str
    quantity: int


WORDS = {
    word: number
    for number, forms in enumerate((
        "one एक ek", "two दो do", "three तीन teen tin", "four चार char chaar",
        "five पाँच पांच paanch panch", "six छह छः chhe chhah", "seven सात saat",
        "eight आठ aath", "nine नौ nau", "ten दस das", "eleven ग्यारह gyarah",
        "twelve बारह barah", "thirteen तेरह terah", "fourteen चौदह chaudah",
        "fifteen पंद्रह पन्द्रह pandrah", "sixteen सोलह solah", "seventeen सत्रह satrah",
        "eighteen अठारह atharah", "nineteen उन्नीस unnis", "twenty बीस bees",
    ), 1)
    for word in forms.split()
}
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
ITEM = r"([^ ]+) (?:warm |गरम |गर्म )?(?:blankets?|kambals?|kambhals?|कंबल|कम्बल)"
# Match whole statements. Extra clauses, questions and competing amounts fail closed.
RULES = {
    "donate": (
        rf"(?:i|we) (?:can|will|want to|would like to) (?:donate|give) {ITEM}",
        rf"(?:i|we) have {ITEM} (?:to donate|for donation)",
        rf"donate {ITEM}",
        rf"(?:मैं|हम|main|mai|hum|i|we) {ITEM} "
        r"(?:(?:दान |donate )?(?:देना चाहत[ाीे]|दे सकत[ाीे]|dena chaht[aie]|de sakt[aie])|"
        r"(?:दान |donate )(?:करना चाहत[ाीे]|कर सकत[ाीे]|karna chaht[aie]|kar sakt[aie]))"
        r" (?:हूँ|हूं|हैं|है|hu|hun|hoon|hai|hain)",
        rf"(?:मुझे|हमें|mujhe|humein|hume) {ITEM} (?:दान|donate) (?:करने हैं|करना है|karne hain|karne hai|karna hai)",
        rf"(?:मेरे पास|हमारे पास|mere paas|mere pas|hamare paas) {ITEM} (?:दान के लिए हैं|donate karne ke liye hain)",
    ),
    "request": (
        rf"(?:(?:i|we|our shelter) )?(?:need|needs|request|require) {ITEM}(?: for (?:our|the) shelter)?",
        rf"(?:please )?send (?:us |me )?{ITEM}",
        rf"(?:(?:मुझे|हमें|हमे|हमको|mujhe|hume|humein|hame|hamein|humko) )?{ITEM}"
        r" (?:चाहिए|चाहिये|चाहिएं|chahiye|chahie|chaiye|chahiyein)(?: हैं| है| hain| hai)?",
        rf"(?:मुझे|हमें|mujhe|hume|humein) {ITEM} (?:की जरूरत है|की ज़रूरत है|ki zarurat hai|ki jarurat hai)",
    ),
}
PATTERNS = [(action, re.compile(rule)) for action, rules in RULES.items() for rule in rules]


def normalize(body):
    value = unicodedata.normalize("NFC", body).casefold().translate(DIGITS)
    return " ".join(value.split()).rstrip(".!।").strip()


AREAS = {
    "Mumbai": "मुंबई मुम्बई", "Andheri": "अंधेरी", "Bandra": "बांद्रा बांदरा",
    "Dadar": "दादर", "Kurla": "कुर्ला", "Borivali": "बोरीवली बोरिवली",
    "Malad": "मलाड", "Powai": "पवई", "Goregaon": "गोरेगांव गोरेगाँव",
    "Thane": "ठाणे", "Delhi": "दिल्ली", "Pune": "पुणे",
}
ALIASES = {normalize(alias): area for area, names in AREAS.items()
           for alias in [area, *names.split()]}
ALIASES.update({"navi mumbai": "Navi Mumbai", "नवी मुंबई": "Navi Mumbai"})
PLACE = re.compile(
    r"(?:^|[ ,])(?:(?:in|near|at|from) +(?P<en>{0})|"
    r"(?P<local>{0}) +(?:mein|me|में|से|se|ke paas|के पास))(?=$|[ ,])".format(
        "(?:" + "|".join(map(re.escape, sorted(ALIASES, key=len, reverse=True))) +
        ")(?:,? (?:mumbai|मुंबई))?"))


URGENCY = {
    "normal": ("not urgent", "no rush", "urgent nahi hai", "urgent nahi",
               "jaldi nahi hai", "जल्दी नहीं है", "तुरंत नहीं"),
    "urgent": ("urgent", "urgently", "asap", "immediately", "right now",
               "emergency", "abhi", "turant", "jaldi", "अभी", "तुरंत", "तुरन्त", "जल्दी"),
    "today": ("today", "tonight", "by tonight", "aaj", "aaj raat", "आज", "आज रात"),
}
LEVEL = {normalize(phrase): level for level, phrases in URGENCY.items() for phrase in phrases}
CUE = re.compile(r"(?<![^ ,!])(?:" +
                 "|".join(map(re.escape, sorted(LEVEL, key=len, reverse=True))) +
                 r")(?=$|[ ,!])")


def details(body):
    value = normalize(body)
    attributes = {}
    cues = {LEVEL[m[0]] for m in CUE.finditer(value)}
    if cues:
        if "normal" in cues and len(cues) > 1:
            return None, {}
        attributes["urgency"] = "urgent" if "urgent" in cues else next(iter(cues))
        value = re.sub(r" *[,!]+ *", " ", CUE.sub(" ", value))
        value = " ".join(value.split())
    place = PLACE.search(value)
    if place:
        name = place["en"] or place["local"]
        if name not in ALIASES:
            name = name.rsplit(" ", 1)[0].rstrip(",")
            if ALIASES[name] in {"Delhi", "Pune", "Thane", "Mumbai", "Navi Mumbai"}:
                return None, {}
        attributes["area"] = ALIASES[name]
        value = " ".join(part.strip(" ,") for part in
                         (value[:place.start()], value[place.end():])).strip()
    intent = _command(value)
    return intent, attributes if intent else {}


def urgency_label(body, level):
    labels = {
        "normal": ("No rush", "जल्दी नहीं", "Jaldi nahi"),
        "today": ("Today", "आज", "Aaj"),
        "urgent": ("Urgent", "तुरंत", "Turant"),
    }
    return labels[level][language_index(body)]


def parse(body):
    return details(body)[0]


def _command(value):
    command = re.fullmatch(r"(donate|request) ([1-9][0-9]{0,5})", value)
    if command:
        return Intent(command[1], int(command[2]))
    for action, pattern in PATTERNS:
        match = pattern.fullmatch(value)
        if match:
            token = match[1]
            quantity = WORDS.get(token)
            if re.fullmatch(r"[1-9][0-9]{0,5}", token):
                quantity = int(token)
            if quantity:
                return Intent(action, quantity)
    return None


REPLIES = {
    "register": ("Please contact your NGO to register.",
                 "पंजीकरण के लिए अपनी संस्था से संपर्क करें।",
                 "Registration ke liye apni NGO se contact karein."),
    "volunteer": ("Volunteer assignments are unavailable in this demo.",
                  "इस डेमो में स्वयंसेवकों को अभी काम नहीं सौंपा जा सकता।",
                  "Is demo mein volunteer assignments abhi available nahi hain."),
    "clarify": ("Nothing recorded. Send one exact quantity, e.g. DONATE 5 or REQUEST 5.",
                "कुछ दर्ज नहीं हुआ। सही संख्या के साथ एक संदेश भेजें, जैसे DONATE 5 या REQUEST 5।",
                "Kuch record nahi hua. Ek exact quantity bhejein, jaise DONATE 5 ya REQUEST 5."),
    "denied": ("Your registered role cannot use that command.",
               "आपकी पंजीकृत भूमिका में यह अनुमति नहीं है।",
               "Aapke registered role mein yeh allowed nahi hai."),
    "donate": ("Donation recorded. Blankets offered: {n}.",
               "दान दर्ज हुआ। कंबलों की संख्या {n} है।",
               "{n} kambal ka donation record ho gaya."),
    "request": ("Request recorded. Blankets needed: {n}.",
                "अनुरोध दर्ज हुआ। कंबलों की संख्या {n} है।",
                "{n} kambal ki request record ho gayi."),
}


def response(body, result, quantity):
    return REPLIES[result][language_index(body)].format(n=quantity)


def language_index(body):
    language = 0
    if re.search("[ऀ-ॿ]", body):
        language = 1
    elif re.search(r"\b(?:kambh?als?|mujhe|hum|humein|hume|hamein|hame|humko|main|mai|"
                   r"chaiye|chahiye|chahie|hai|hain|ya|nahi|karna)\b", body.casefold()):
        language = 2
    return language
