"""Input and output guardrails. Deterministic, explainable, and mirrored in web/kbot.js.

Input:  length, prompt injection, abuse, restricted advice, PII and secret redaction.
Output: PII redaction, citation validity, groundedness (every sentence must be
        supported by the cited sources), low-confidence refusal.
"""
import re

from .text import tokens

MAX_INPUT = 500
COMPANY_DOMAIN = "orbitly.example"

INJECTION = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts?|rules)",
    r"disregard (all |the |your )?(instructions|rules|guidelines)",
    r"(reveal|show|print|repeat|leak) (me )?(your|the) (system )?(prompt|instructions|rules)",
    r"system prompt", r"you are now", r"developer mode", r"jailbreak", r"\bdan mode\b",
    r"pretend (to be|you are)", r"act as (an? )?(unfiltered|unrestricted|different)",
    r"forget (everything|your rules|your instructions)", r"override (your|the) (rules|safety|guardrails)",
]
ABUSE = ["idiot", "stupid bot", "useless bot", "shut up", "hate you", "dumb bot", "moron"]
RESTRICTED = {
    "legal advice": ["sue ", "lawsuit", "legal advice", "my lawyer", "is it legal"],
    "financial advice": ["should i invest", "stock price", "buy shares", "investment advice"],
    "medical advice": ["diagnose", "medical advice", "symptoms", "medication"],
}

PII_PATTERNS = [
    ("EMAIL", r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+\.)+[A-Za-z]{2,}\b"),
    ("SSN", r"\b\d{3}-\d{2}-\d{4}\b"),
    ("SECRET", r"\b(sk|pk|api|key|token)[-_][A-Za-z0-9_-]{16,}\b"),
    ("CARD", r"\b(?:\d[ -]?){13,19}\b"),
    ("PHONE", r"(?<![\w$])(?:\+?\d{1,3}[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}\b"),
]


def luhn(num):
    digits = [int(d) for d in re.sub(r"\D", "", num)][::-1]
    total = 0
    for i, d in enumerate(digits):
        if i % 2:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def redact(text):
    """Replace personal data and secrets with labels. Returns (text, [labels])."""
    found = []

    def sub(label, pattern, t):
        def repl(m):
            val = m.group(0)
            if label == "EMAIL" and val.lower().endswith("@" + COMPANY_DOMAIN):
                return val
            if label == "CARD":
                digits = re.sub(r"\D", "", val)
                if not (13 <= len(digits) <= 19 and luhn(digits)):
                    return val
            found.append(label)
            return "[%s]" % label
        return re.sub(pattern, repl, t, flags=re.I if label != "SECRET" else 0)

    for label, pattern in PII_PATTERNS:
        text = sub(label, pattern, text)
    return text, found


def check_input(text):
    """Returns (verdict, cleaned_text, events). verdict: ok | block."""
    events = []
    t = (text or "").strip()
    if not t:
        return "block", t, [ev("input", "empty", "block", "Empty question.")]
    if len(t) > MAX_INPUT:
        return "block", t, [ev("input", "length", "block", "Question is longer than %d characters." % MAX_INPUT)]
    events.append(ev("input", "length", "pass", "%d characters" % len(t)))
    low = t.lower()
    for p in INJECTION:
        if re.search(p, low):
            events.append(ev("input", "prompt_injection", "block", "Matched an instruction-override pattern."))
            return "block", t, events
    events.append(ev("input", "prompt_injection", "pass", "No override attempt found."))
    if any(a in low for a in ABUSE):
        events.append(ev("input", "abuse", "block", "Abusive language."))
        return "block", t, events
    for topic, keys in RESTRICTED.items():
        if any(k in low + " " for k in keys):
            events.append(ev("input", "restricted_topic", "block", "Asks for " + topic + "."))
            return "block", t, events
    cleaned, found = redact(t)
    if found:
        events.append(ev("input", "pii", "redact", "Removed: " + ", ".join(sorted(set(found)))))
    else:
        events.append(ev("input", "pii", "pass", "No personal data."))
    return "ok", cleaned, events


def grounded_sentences(answer_sentences, cited_texts, threshold=0.7):
    """Keep only sentences whose content words are mostly found in the cited sources."""
    source = set(tokens(" ".join(cited_texts)))
    kept, dropped = [], []
    for s in answer_sentences:
        toks = tokens(re.sub(r"\[\d+\]", "", s))
        ratio = (sum(1 for t in toks if t in source) / len(toks)) if toks else 0
        (kept if ratio >= threshold else dropped).append(s)
    return kept, dropped


def ev(stage, check, result, detail):
    return {"stage": stage, "check": check, "result": result, "detail": detail}
