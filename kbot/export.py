"""Exports the knowledge base and guardrail config for the browser demo."""
from . import bot, guardrails as G, text
from .retriever import load_chunks


def browser_bundle():
    return {
        "chunks": load_chunks(),
        "config": {
            "guardrails": {"pii_patterns": G.PII_PATTERNS, "company_domain": G.COMPANY_DOMAIN,
                           "max_input": G.MAX_INPUT, "injection": G.INJECTION, "abuse": G.ABUSE,
                           "restricted": list(G.RESTRICTED.items())},
            "synonyms": text.SYNONYMS, "refusals": bot.REFUSALS,
            "min_score": bot.MIN_SCORE, "min_coverage": bot.MIN_COVERAGE,
        },
    }
