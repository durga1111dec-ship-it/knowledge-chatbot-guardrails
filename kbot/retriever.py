"""Knowledge base loading, section chunking and BM25 retrieval."""
import math
import os
import re

from .text import query_tokens, tokens

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KB_DIR = os.path.join(ROOT, "knowledge")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load_chunks(kb_dir=KB_DIR):
    """One chunk per '## ' section, prefixed with the document title for context."""
    chunks = []
    for fname in sorted(os.listdir(kb_dir)):
        if not fname.endswith(".md"):
            continue
        with open(os.path.join(kb_dir, fname), encoding="utf-8") as f:
            raw = f.read()
        chunks.extend(parse_doc(fname[:-3], raw))
    return chunks


def parse_doc(doc, raw):
    title, section, buf, out = doc, None, [], []

    def flush():
        if section and buf:
            out.append({"id": "%s#%s" % (doc, slug(section)), "doc": doc, "title": title,
                        "section": section, "text": " ".join(" ".join(buf).split())})

    for line in raw.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            flush()
            section, buf = line[3:].strip(), []
        elif line.strip():
            buf.append(line.strip())
    flush()
    return out


class BM25:
    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs = [tokens(c["title"] + " " + c["section"] + " " + c["section"] + " " + c["text"]) for c in chunks]
        self.avgdl = sum(len(d) for d in self.docs) / len(self.docs)
        df = {}
        for d in self.docs:
            for t in set(d):
                df[t] = df.get(t, 0) + 1
        n = len(self.docs)
        self.idf = {t: math.log((n - v + 0.5) / (v + 0.5) + 1) for t, v in df.items()}
        self.tf = [{} for _ in self.docs]
        for i, d in enumerate(self.docs):
            for t in d:
                self.tf[i][t] = self.tf[i].get(t, 0) + 1

    def search(self, query, k=3):
        q = query_tokens(query)
        scores = []
        for i, d in enumerate(self.docs):
            s = 0.0
            dl = len(d)
            for t in q:
                f = self.tf[i].get(t)
                if not f:
                    continue
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            scores.append((s, i))
        scores.sort(key=lambda x: (-x[0], x[1]))
        hits = []
        for s, i in scores[:k]:
            if s <= 0:
                break
            covered = [t for t in q if t in self.tf[i]]
            hits.append({"chunk": self.chunks[i], "score": round(s, 4),
                         "coverage": round(len(covered) / len(q), 4) if q else 0.0})
        return hits, q
