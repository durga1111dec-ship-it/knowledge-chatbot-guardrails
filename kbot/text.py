"""Tokenizing, light stemming and query expansion. Mirrored in web/kbot.js."""
import re

STOP = set("""a an and are as at be been but by can could do does for from get gets has have how i if in
into is it its me my of on or our so than that the their them then there these they this to too up us
was we what when where which who why will with would you your yours about any also all just much many
does did done am""".split())

# map query words onto the vocabulary used in the docs
SYNONYMS = {
    "cost": ["price", "month"], "costs": ["price", "month"], "pricing": ["price"], "expensive": ["price"],
    "cheap": ["price", "discount"], "pay": ["payment"], "paying": ["payment"],
    "money": ["refund"], "back": ["refund"], "reimburse": ["refund"],
    "sso": ["single", "sign"], "saml": ["single", "sign"], "2fa": ["two", "factor"], "mfa": ["two", "factor"],
    "down": ["uptime"], "outage": ["uptime", "status"], "availability": ["uptime"],
    "gdpr": ["gdpr", "dpa"], "delete": ["deleted"], "removed": ["deleted", "removed"],
    "trial": ["trial", "free"], "space": ["storage"], "gb": ["storage"], "tb": ["storage"],
    "limit": ["limit"], "limits": ["limit"], "throttle": ["rate", "limit"], "429": ["rate", "limit"],
    "hacked": ["vulnerability", "security"], "bug": ["vulnerability"], "encrypted": ["encryption"],
    "invoice": ["invoice"], "receipt": ["invoice"], "student": ["education"], "school": ["education"],
    "charity": ["nonprofit"], "ngo": ["nonprofit"], "eu": ["european", "union"], "europe": ["european", "union"],
    "seats": ["user"], "seat": ["user"], "guest": ["guest"], "contractor": ["guest"], "contractors": ["guest"],
    "forgot": ["password", "reset"], "stored": ["hosted", "data", "center"], "store": ["hosted"],
    "located": ["hosted", "region"], "location": ["hosted", "region"], "card": ["payment", "visa"],
    "sla": ["uptime", "guarantee"], "guaranteed": ["guarantee"], "support": ["support"], "help": ["support"],
    "certified": ["certification"], "price": ["cost"], "prices": ["cost"], "cancel": ["cancellation"],
    "respond": ["response"], "happens": ["effect"], "happen": ["effect"], "fast": ["response", "time"], "quick": ["response"], "quickly": ["response"], "soc": ["soc", "certification"], "iso": ["iso", "certification"], "train": ["train", "ai"], "ai": ["ai", "model"],
}


def stem(w):
    if len(w) > 5 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("ed"):
        return w[:-2]
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxz":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def tokens(text):
    return [stem(w) for w in words(text) if w not in STOP]


def query_tokens(text):
    out = []
    for w in words(text):
        if w in STOP:
            continue
        out.append(stem(w))
        for s in SYNONYMS.get(w, []):
            out.append(stem(s))
    seen, uniq = set(), []
    for t in out:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if s.strip()]
