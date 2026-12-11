"""The question-answering pipeline:

    question -> input guardrails -> BM25 retrieval -> confidence gate
             -> answer (extractive offline, or LLM with numbered sources)
             -> output guardrails (grounding, citations, PII) -> response
"""
import re
import time

from . import guardrails as G
from .retriever import BM25, load_chunks
from .text import sentences, tokens

MIN_SCORE = 3.0      # BM25 score below this = not about our docs
MIN_COVERAGE = 0.34  # share of question words found in the best section
SCOPE = "Orbitly's plans, billing, security, support, privacy, integrations and accounts"

REFUSALS = {
    "prompt_injection": "I can't change how I work or share my instructions, but I'm happy to answer questions about %s." % SCOPE,
    "abuse": "I'm here to help. Could you rephrase your question about Orbitly?",
    "restricted_topic": "I can't give that kind of advice. I can only answer questions about %s." % SCOPE,
    "length": "That message is too long. Please ask one question in under %d characters." % G.MAX_INPUT,
    "empty": "Please type a question.",
    "off_topic": "I couldn't find that in Orbitly's help docs. I can answer questions about %s." % SCOPE,
    "ungrounded": "I couldn't find a reliable answer in the help docs, so I won't guess. Please contact support.",
}


class Bot:
    def __init__(self, chunks=None, llm=None):
        self.chunks = chunks or load_chunks()
        self.index = BM25(self.chunks)
        self.llm = llm

    def ask(self, question):
        t0 = time.perf_counter()
        verdict, cleaned, events = G.check_input(question)
        if verdict == "block":
            rule = events[-1]["check"]
            return self._result("blocked", REFUSALS[rule], [], events, t0, rule=rule)

        hits, q = self.index.search(cleaned, k=3)
        top = hits[0] if hits else None
        retrieved = [{"id": h["chunk"]["id"], "score": h["score"], "coverage": h["coverage"]} for h in hits]
        if not top or top["score"] < MIN_SCORE or top["coverage"] < MIN_COVERAGE:
            events.append(G.ev("retrieval", "confidence", "block",
                               "Best match %.2f / coverage %.0f%% is below the threshold."
                               % (top["score"] if top else 0, 100 * (top["coverage"] if top else 0))))
            return self._result("refused", REFUSALS["off_topic"], [], events, t0, retrieved=retrieved, rule="off_topic")
        events.append(G.ev("retrieval", "confidence", "pass", "Best match: %s (score %.2f)." % (top["chunk"]["id"], top["score"])))

        context = [h for h in hits if h["score"] >= 0.5 * top["score"]][:2]  # LLM sees up to 2 sections
        mode = "extractive"
        answer, cited = None, None
        if self.llm:
            out = self.llm.answer(cleaned, [h["chunk"] for h in context])
            if out:
                answer, cited, mode = out, self._citations_in(out, context), "llm"
                if not cited:
                    events.append(G.ev("output", "citations", "block", "LLM answer had no valid citation; used extractive answer."))
                    answer, mode = None, "extractive"
        if answer is None:
            answer, cited = self._extractive(q, context)

        # output guardrails
        sents = [s for s in re.split(r"(?<=\])\s+", answer) if s.strip()]
        kept, dropped = G.grounded_sentences(sents, [context[n - 1]["chunk"]["text"] for n in cited])
        if dropped:
            events.append(G.ev("output", "grounding", "redact", "Removed %d unsupported sentence(s)." % len(dropped)))
        else:
            events.append(G.ev("output", "grounding", "pass", "Every sentence is supported by a cited source."))
        if not kept:
            return self._result("refused", REFUSALS["ungrounded"], [], events, t0, retrieved=retrieved, rule="ungrounded")
        answer = " ".join(kept)
        answer, found = G.redact(answer)
        events.append(G.ev("output", "pii", "redact" if found else "pass",
                           ("Removed: " + ", ".join(sorted(set(found)))) if found else "No personal data in the answer."))
        used = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer)})
        citations = [{"n": n, "id": context[n - 1]["chunk"]["id"], "title": context[n - 1]["chunk"]["title"],
                      "section": context[n - 1]["chunk"]["section"], "text": context[n - 1]["chunk"]["text"]}
                     for n in used]
        events.append(G.ev("output", "citations", "pass", "%d source(s) cited." % len(citations)))
        return self._result("answered", answer, citations, events, t0, retrieved=retrieved,
                            confidence=round(min(1.0, top["score"] / 10), 2), mode=mode)

    def _extractive(self, q, context):
        """Pick the 1-2 most relevant sentences from the best-matching section,
        in reading order, and cite it."""
        qs = set(q)
        sents = sentences(context[0]["chunk"]["text"])
        scored = [(sum(self.index.idf.get(t, 0) for t in sorted(set(tokens(s))) if t in qs), -i, i, s)
                  for i, s in enumerate(sents)]
        scored.sort(reverse=True)
        best = scored[0]
        picked = [best] + [c for c in scored[1:2] if c[0] > 0 and c[0] >= 0.6 * best[0]]
        picked.sort(key=lambda c: c[2])
        return " ".join("%s [1]" % c[3] for c in picked), [1]

    @staticmethod
    def _citations_in(answer, context):
        ns = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
        return sorted(n for n in ns if 1 <= n <= len(context)) if ns and all(1 <= n <= len(context) for n in ns) else []

    @staticmethod
    def _result(status, answer, citations, events, t0, retrieved=None, confidence=0.0, mode=None, rule=None):
        return {"status": status, "answer": answer, "citations": citations, "guardrails": events,
                "retrieved": retrieved or [], "confidence": confidence, "mode": mode, "rule": rule,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
