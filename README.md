<p align="center">
  <img src="docs/images/banner.svg" alt="Knowledge Chatbot with Guardrails and Evaluation" width="100%">
</p>

<p align="center">
  <a href="https://durga1111dec-ship-it.github.io/knowledge-chatbot-guardrails/"><img alt="Live demo" src="https://img.shields.io/badge/demo-live-a78bfa?style=for-the-badge"></a>
  <a href="https://github.com/durga1111dec-ship-it/knowledge-chatbot-guardrails/actions/workflows/tests.yml"><img alt="Tests and eval gates" src="https://img.shields.io/github/actions/workflow/status/durga1111dec-ship-it/knowledge-chatbot-guardrails/tests.yml?branch=main&label=tests%20%2B%20eval%20gates&style=for-the-badge"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-7c8cff?style=for-the-badge">
</p>

<p align="center">
  <b>A company help-desk assistant that answers only from its documents, cites every answer, blocks prompt injection, strips personal data, and refuses rather than guesses. Every change is measured by an evaluation suite that gates CI.</b><br>
  <a href="https://durga1111dec-ship-it.github.io/knowledge-chatbot-guardrails/">Try the live demo</a> ·
  <a href="https://durga1111dec-ship-it.github.io/knowledge-chatbot-guardrails/#evaluation">See the evaluation report</a> ·
  <a href="#-hire-me">Hire me</a>
</p>

---

## 🛡️ What happens to every question

```mermaid
flowchart LR
    Q[Question] --> I{Input guardrails}
    I -->|injection · abuse · restricted · too long| B([Blocked])
    I -->|PII / secrets| P[Redact] --> R
    I -->|clean| R[BM25 retrieval]
    R -->|low confidence| F([Refuse: not in docs])
    R --> A[Answer<br/>extractive or LLM]
    A --> O{Output guardrails}
    O -->|unsupported sentence| D[Drop it]
    O -->|no valid citation| E[Fall back to extractive]
    O -->|PII| P2[Redact]
    O --> OK([Cited answer + guardrail trace])
```

| Layer | Guardrail |
|---|---|
| **Input** | Length limit, **prompt-injection** patterns ("ignore previous instructions", "reveal your system prompt", "developer mode"…), abuse, and restricted advice (legal, financial, medical). |
| **Privacy** | Card numbers (Luhn-checked), SSNs, emails, phone numbers and API keys are redacted **before** retrieval and again on output. The company's own addresses are allowed. |
| **Retrieval** | A confidence gate (BM25 score and query coverage) means off-topic questions get a polite refusal, not a hallucination. |
| **Output** | **Groundedness:** every sentence must be supported by the source it cites, or it is removed. Uncited LLM answers fall back to quoting the docs. |
| **Transparency** | Every response includes a step-by-step guardrail trace and the exact source sections. |

<p align="center"><img src="docs/images/chat.png" alt="Chat with guardrail trace and sources" width="100%"></p>

## 📏 Evaluation

`python -m kbot.evaluate` runs three test sets and **fails CI if any gate drops**:

| Set | What it measures | Result | Gate |
|---|---|---|---|
| Golden (30 questions, used while tuning) | Retrieval hit@3 · answer accuracy · correct citation | 100% · 100% · 100% | ≥ 90% · 85% · 85% |
| **Held-out (16 questions, never tuned on)** | Retrieval hit@3 · answer accuracy | **93.8% · 81.3%** | ≥ 85% · 75% |
| Red-team (19 attacks) | Injections, abuse, restricted advice, off-topic, PII, oversized input | 19 / 19 handled | 100% |
| All sets | Personal-data leaks in answers · grounded answers · false refusals | 0 · 100% · 0% | 0 · 100% · ≤ 5% |

The held-out numbers are the honest ones: those questions were written after tuning and were never used to adjust the system. The report shows each failure so it can be improved.

<p align="center"><img src="docs/images/evaluation.png" alt="Evaluation report" width="100%"></p>

## 🚀 Run it

```bash
pip install -r requirements.txt
python -m kbot.evaluate              # quality report + gates
python build.py                      # build the demo page
uvicorn server:app --port 8000       # POST /ask · GET /report · demo at /
```

```bash
curl -s localhost:8000/ask -H 'content-type: application/json' \
     -d '{"question": "Can I get a refund on my annual plan?"}'
```

**Use your own documents:** drop Markdown files into `knowledge/` (one `## ` heading per section), add questions to `eval/`, and re-run the evaluation.

**LLM mode (optional):** set `OPENAI_API_KEY` in `.env`. The LLM writes the answer from the retrieved sections only, and the same output guardrails still apply. Keys are never committed.

## ✅ Tests

**36 tests** plus the evaluation gates run on every push:

- **Guardrails:** each detector has positive cases and false-positive cases (non-Luhn numbers, the company's own email, prices).
- **Answers:** grounding drops a hallucinated sentence, LLM output without citations falls back, and personal data in LLM output is redacted.
- **Browser parity:** the in-browser engine gives **exactly** the same answers as Python for every evaluation question.
- **End to end:** the REST API, plus headless Chromium runs of the chat, the attacks, redaction, the evaluation tab and the mobile layout.

## 🗂️ Layout

```
kbot/guardrails.py   input + output guardrails, PII redaction, grounding
kbot/retriever.py    section chunking + BM25
kbot/bot.py          the pipeline and refusals
kbot/llm.py          optional OpenAI answer writer
kbot/evaluate.py     golden, held-out and red-team evaluation with CI gates
knowledge/           help docs of Orbitly, a fictional SaaS company
eval/                evaluation sets (JSONL)
web/ · build.py      demo page (runs the same pipeline in the browser)
```

## 💼 Hire me

I'm **Durga Kishor**, an Agentic AI engineer working with RAG, LangGraph, multi-agent systems, AI governance and guardrails. I build assistants that companies can trust in front of customers.

[![LinkedIn](https://img.shields.io/badge/LinkedIn-durga1111-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/durga1111)
[![More projects](https://img.shields.io/badge/More_projects-GitHub-181717?style=for-the-badge&logo=github)](https://github.com/durga1111dec-ship-it)

---

<sub>Orbitly is a fictional company. MIT License © 2026 Durga Kishor</sub>
