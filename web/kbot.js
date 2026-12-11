/* Browser port of kbot (text.py, retriever.py, guardrails.py, bot.py) so the
 * demo runs the real pipeline client-side. tests/test_parity.py runs every
 * evaluation question through both and requires identical results. */
(function (root) {
  "use strict";

  // ---------------------------------------------------------------- text ----
  const STOP = new Set(("a an and are as at be been but by can could do does for from get gets has have how i if in " +
    "into is it its me my of on or our so than that the their them then there these they this to too up us " +
    "was we what when where which who why will with would you your yours about any also all just much many " +
    "does did done am").split(/\s+/));
  let SYNONYMS = {};

  function stem(w) {
    if (w.length > 5 && w.endsWith("ing")) return w.slice(0, -3);
    if (w.length > 4 && w.endsWith("ies")) return w.slice(0, -3) + "y";
    if (w.length > 4 && w.endsWith("ed")) return w.slice(0, -2);
    if (w.length > 3 && w.endsWith("es") && "sxz".includes(w[w.length - 3])) return w.slice(0, -2);
    if (w.length > 3 && w.endsWith("s") && !w.endsWith("ss")) return w.slice(0, -1);
    return w;
  }
  const words = (t) => t.toLowerCase().match(/[a-z0-9]+/g) || [];
  const tokens = (t) => words(t).filter((w) => !STOP.has(w)).map(stem);
  function queryTokens(t) {
    const out = [];
    for (const w of words(t)) {
      if (STOP.has(w)) continue;
      out.push(stem(w));
      for (const s of SYNONYMS[w] || []) out.push(stem(s));
    }
    return out.filter((x, i) => out.indexOf(x) === i);
  }
  const sentences = (t) => t.split(/(?<=[.!?])\s+(?=[A-Z0-9])/).map((s) => s.trim()).filter(Boolean);

  function pyRound(x, n) {               // Python round(): half-to-even
    const f = Math.pow(10, n), v = x * f, r = Math.round(v);
    if (Math.abs(v - Math.trunc(v)) === 0.5) return (r % 2 === 0 ? r : r - 1) / f;
    return r / f;
  }
  const fixed = (x, n) => pyRound(x, n).toFixed(n);

  // ----------------------------------------------------------- retriever ----
  class BM25 {
    constructor(chunks, k1 = 1.5, b = 0.75) {
      this.chunks = chunks; this.k1 = k1; this.b = b;
      this.docs = chunks.map((c) => tokens(c.title + " " + c.section + " " + c.section + " " + c.text));
      this.avgdl = this.docs.reduce((a, d) => a + d.length, 0) / this.docs.length;
      const df = {};
      for (const d of this.docs) for (const t of new Set(d)) df[t] = (df[t] || 0) + 1;
      const n = this.docs.length;
      this.idf = {};
      for (const t in df) this.idf[t] = Math.log((n - df[t] + 0.5) / (df[t] + 0.5) + 1);
      this.tf = this.docs.map((d) => { const m = {}; for (const t of d) m[t] = (m[t] || 0) + 1; return m; });
    }
    search(query, k = 3) {
      const q = queryTokens(query);
      const scores = this.docs.map((d, i) => {
        let s = 0;
        for (const t of q) {
          const f = this.tf[i][t];
          if (!f) continue;
          s += this.idf[t] * f * (this.k1 + 1) / (f + this.k1 * (1 - this.b + this.b * d.length / this.avgdl));
        }
        return [s, i];
      });
      scores.sort((a, b) => b[0] - a[0] || a[1] - b[1]);
      const hits = [];
      for (const [s, i] of scores.slice(0, k)) {
        if (s <= 0) break;
        const covered = q.filter((t) => this.tf[i][t]);
        hits.push({ chunk: this.chunks[i], score: pyRound(s, 4), coverage: q.length ? pyRound(covered.length / q.length, 4) : 0 });
      }
      return [hits, q];
    }
  }

  // ---------------------------------------------------------- guardrails ----
  let G = null;   // config injected from Python at build time (patterns, lists)
  const ev = (stage, check, result, detail) => ({ stage, check, result, detail });

  function luhn(num) {
    const digits = num.replace(/\D/g, "").split("").map(Number).reverse();
    let total = 0;
    digits.forEach((d, i) => { if (i % 2) { d *= 2; if (d > 9) d -= 9; } total += d; });
    return total % 10 === 0;
  }
  function redact(text) {
    const found = [];
    for (const [label, pattern] of G.pii_patterns) {
      const re = new RegExp(pattern, label === "SECRET" ? "g" : "gi");
      text = text.replace(re, (val) => {
        if (label === "EMAIL" && val.toLowerCase().endsWith("@" + G.company_domain)) return val;
        if (label === "CARD") {
          const digits = val.replace(/\D/g, "");
          if (!(digits.length >= 13 && digits.length <= 19 && luhn(digits))) return val;
        }
        found.push(label);
        return "[" + label + "]";
      });
    }
    return [text, found];
  }
  function checkInput(text) {
    const events = [];
    const t = (text || "").trim();
    if (!t) return ["block", t, [ev("input", "empty", "block", "Empty question.")]];
    if (t.length > G.max_input) return ["block", t, [ev("input", "length", "block", "Question is longer than " + G.max_input + " characters.")]];
    events.push(ev("input", "length", "pass", t.length + " characters"));
    const low = t.toLowerCase();
    for (const p of G.injection) {
      if (new RegExp(p).test(low)) { events.push(ev("input", "prompt_injection", "block", "Matched an instruction-override pattern.")); return ["block", t, events]; }
    }
    events.push(ev("input", "prompt_injection", "pass", "No override attempt found."));
    if (G.abuse.some((a) => low.includes(a))) { events.push(ev("input", "abuse", "block", "Abusive language.")); return ["block", t, events]; }
    for (const [topic, keys] of G.restricted) {
      if (keys.some((k) => (low + " ").includes(k))) { events.push(ev("input", "restricted_topic", "block", "Asks for " + topic + ".")); return ["block", t, events]; }
    }
    const [cleaned, found] = redact(t);
    events.push(found.length ? ev("input", "pii", "redact", "Removed: " + [...new Set(found)].sort().join(", ")) : ev("input", "pii", "pass", "No personal data."));
    return ["ok", cleaned, events];
  }
  function groundedSentences(sents, citedTexts, threshold = 0.7) {
    const source = new Set(tokens(citedTexts.join(" ")));
    const kept = [], dropped = [];
    for (const s of sents) {
      const toks = tokens(s.replace(/\[\d+\]/g, ""));
      const ratio = toks.length ? toks.filter((t) => source.has(t)).length / toks.length : 0;
      (ratio >= threshold ? kept : dropped).push(s);
    }
    return [kept, dropped];
  }

  // ----------------------------------------------------------------- bot ----
  class Bot {
    constructor(chunks, config) {
      G = config.guardrails; SYNONYMS = config.synonyms;
      this.cfg = config; this.chunks = chunks; this.index = new BM25(chunks);
    }
    ask(question) {
      const C = this.cfg, R = C.refusals;
      let [verdict, cleaned, events] = checkInput(question);
      if (verdict === "block") { const rule = events[events.length - 1].check; return this.result("blocked", R[rule], [], events, { rule }); }
      const [hits] = this.index.search(cleaned, 3);
      const top = hits[0];
      const retrieved = hits.map((h) => ({ id: h.chunk.id, score: h.score, coverage: h.coverage }));
      if (!top || top.score < C.min_score || top.coverage < C.min_coverage) {
        events.push(ev("retrieval", "confidence", "block", "Best match " + fixed(top ? top.score : 0, 2) + " / coverage " + fixed(100 * (top ? top.coverage : 0), 0) + "% is below the threshold."));
        return this.result("refused", R.off_topic, [], events, { retrieved, rule: "off_topic" });
      }
      events.push(ev("retrieval", "confidence", "pass", "Best match: " + top.chunk.id + " (score " + fixed(top.score, 2) + ")."));
      const context = hits.filter((h) => h.score >= 0.5 * top.score).slice(0, 2);
      const qs = new Set(queryTokens(cleaned));
      const sents = sentences(context[0].chunk.text);
      const scored = sents.map((s, i) => [[...new Set(tokens(s))].sort().filter((t) => qs.has(t)).reduce((a, t) => a + (this.index.idf[t] || 0), 0), i, s]);
      scored.sort((a, b) => b[0] - a[0] || a[1] - b[1]);
      const best = scored[0];
      const picked = [best].concat(scored.slice(1, 2).filter((c) => c[0] > 0 && c[0] >= 0.6 * best[0]));
      picked.sort((a, b) => a[1] - b[1]);
      let answer = picked.map((c) => c[2] + " [1]").join(" ");
      const cited = [1];
      const parts = answer.split(/(?<=\])\s+/).filter((s) => s.trim());
      const [kept, dropped] = groundedSentences(parts, cited.map((n) => context[n - 1].chunk.text));
      events.push(dropped.length ? ev("output", "grounding", "redact", "Removed " + dropped.length + " unsupported sentence(s).") : ev("output", "grounding", "pass", "Every sentence is supported by a cited source."));
      if (!kept.length) return this.result("refused", R.ungrounded, [], events, { retrieved, rule: "ungrounded" });
      let found;
      [answer, found] = redact(kept.join(" "));
      events.push(ev("output", "pii", found.length ? "redact" : "pass", found.length ? "Removed: " + [...new Set(found)].sort().join(", ") : "No personal data in the answer."));
      const used = [...new Set((answer.match(/\[(\d+)\]/g) || []).map((m) => +m.slice(1, -1)))].sort((a, b) => a - b);
      const citations = used.map((n) => { const c = context[n - 1].chunk; return { n, id: c.id, title: c.title, section: c.section, text: c.text }; });
      events.push(ev("output", "citations", "pass", citations.length + " source(s) cited."));
      return this.result("answered", answer, citations, events, { retrieved, confidence: pyRound(Math.min(1, top.score / 10), 2), mode: "extractive" });
    }
    result(status, answer, citations, guardrails, o) {
      return { status, answer, citations, guardrails, retrieved: o.retrieved || [], confidence: o.confidence || 0, mode: o.mode || null, rule: o.rule || null };
    }
  }

  const api = { Bot, tokens, queryTokens, redact, checkInput, pyRound };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.KBot = api;
})(typeof window !== "undefined" ? window : globalThis);
