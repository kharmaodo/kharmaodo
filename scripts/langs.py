import os, re, json, urllib.request

TOKEN = os.environ["GH_TOKEN"]
EXCLUDE = set()   # e.g. {"HTML", "CSS", "Makefile"} to hide languages
TOP = 8

# (file, table header, percent formatter)
TARGETS = [
    ("README.en.md",    ("Language", "Share"), lambda p: f"{p:.1f}%"),
    ("README.fr.md", ("Langage", "Part"),   lambda p: f"{p:.1f}".replace(".", ",") + " %"),
]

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

for path, (h1, h2), fmt_pct in TARGETS:
    lines = [f"| {h1} | {h2} |", "|---|---|"]
    for lang, size in rows:
        pct = size * 100 / total
        bar = "█" * round(pct / 5) or "▏"
        lines.append(f"| {lang} | {bar} {fmt_pct(pct)} |")
    block = "\n".join(lines)

    with open(path, encoding="utf-8") as f:
        content = f.read()
    new, n = re.subn(
        r"<!--LANGS:START-->.*?<!--LANGS:END-->",
        f"<!--LANGS:START-->\n{block}\n<!--LANGS:END-->",
        content, flags=re.S,
    )
    if n == 0:
        raise SystemExit(f"LANGS markers not found in {path}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
