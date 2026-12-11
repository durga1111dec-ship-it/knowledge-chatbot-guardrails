"""REST API: POST /ask {"question": "..."} -> answer, citations, guardrail trace.
GET /report -> latest evaluation report. GET / -> demo page (run build.py first).
Set OPENAI_API_KEY to let an LLM write answers; guardrails apply either way."""
import json
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from kbot.bot import Bot
from kbot.llm import from_env

BASE = os.path.dirname(os.path.abspath(__file__))
app = FastAPI(title="Knowledge Chatbot with Guardrails")
bot = Bot(llm=from_env())


class Question(BaseModel):
    question: str = Field(..., max_length=2000)


@app.post("/ask")
def ask(q: Question):
    return bot.ask(q.question)


@app.get("/report")
def report():
    path = os.path.join(BASE, "reports", "eval_report.json")
    if not os.path.exists(path):
        raise HTTPException(404, "run: python -m kbot.evaluate")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@app.get("/")
def index():
    path = os.path.join(BASE, "docs", "index.html")
    if not os.path.exists(path):
        raise HTTPException(404, "run: python build.py")
    return FileResponse(path)


@app.get("/health")
def health():
    return {"ok": True, "chunks": len(bot.chunks), "llm": bot.llm is not None}
