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


def parse(body):
    value = normalize(body)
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
