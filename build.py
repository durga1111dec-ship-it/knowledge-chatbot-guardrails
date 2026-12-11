"""Build docs/index.html: inlines the knowledge base, guardrail config, the
browser engine and a fresh evaluation report into one static page."""
import json
import os

from kbot.evaluate import evaluate
from kbot.export import browser_bundle

BASE = os.path.dirname(os.path.abspath(__file__))


def build_html():
    with open(os.path.join(BASE, "web", "index.html"), encoding="utf-8") as f:
        html = f.read()
    with open(os.path.join(BASE, "web", "kbot.js"), encoding="utf-8") as f:
        engine = f.read()
    report = evaluate()
    safe = lambda o: json.dumps(o).replace("</", "<\\/")
    html = html.replace("/*BUNDLE*/", safe(browser_bundle())).replace("/*REPORT*/", safe(report))
    return html.replace('<script src="kbot.js"></script>', "<script>\n" + engine + "\n</script>")


if __name__ == "__main__":
    os.makedirs(os.path.join(BASE, "docs"), exist_ok=True)
    with open(os.path.join(BASE, "docs", "index.html"), "w", encoding="utf-8") as f:
        f.write(build_html())
    print("wrote docs/index.html")
