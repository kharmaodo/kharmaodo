import os, re, json, urllib.request

TOKEN = os.environ["GH_TOKEN"]
EXCLUDE = set()   # ex. {"HTML", "CSS", "Makefile"} pour masquer des langages
TOP = 8

def api(url):
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req) as r:
        return json.load(r)

repos, page = [], 1
while True:
    batch = api(f"https://api.github.com/user/repos?affiliation=owner&per_page=100&page={page}")
    if not batch:
        break
    repos += batch
    page += 1

totals = {}
for r in repos:
    if r["fork"]:
        continue
    for lang, size in api(r["languages_url"]).items():
        if lang not in EXCLUDE:
            totals[lang] = totals.get(lang, 0) + size

total = sum(totals.values()) or 1
rows = sorted(totals.items(), key=lambda x: -x[1])[:TOP]

lines = ["| Langage | Part |", "|---|---|"]
for lang, size in rows:
    pct = size * 100 / total
    bar = "█" * round(pct / 5) or "▏"
    lines.append(f"| {lang} | {bar} {pct:.1f} % |")
block = "\n".join(lines)

with open("README.md", encoding="utf-8") as f:
    content = f.read()
content = re.sub(
    r"<!--LANGS:START-->.*?<!--LANGS:END-->",
    f"<!--LANGS:START-->\n{block}\n<!--LANGS:END-->",
    content, flags=re.S,
)
with open("README.md", "w", encoding="utf-8") as f:
    f.write(content)