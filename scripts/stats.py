import os, re, json, urllib.request
from datetime import datetime, timedelta, timezone

TOKEN = os.environ["GH_TOKEN"]

def gql(query, variables=None):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]

Q_PROFILE = """
query { viewer {
  createdAt
  repositories(ownerAffiliations: OWNER, isFork: false) { totalCount }
  pullRequests { totalCount }
} }"""

Q_PERIOD = """
query($from: DateTime!, $to: DateTime!) { viewer {
  contributionsCollection(from: $from, to: $to) {
    totalCommitContributions
    totalIssueContributions
    totalPullRequestContributions
    totalPullRequestReviewContributions
    restrictedContributionsCount
    totalRepositoriesWithContributedCommits
  }
} }"""

iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
now = datetime.now(timezone.utc)

prof = gql(Q_PROFILE)["viewer"]
created = datetime.fromisoformat(prof["createdAt"].replace("Z", "+00:00"))

def period(a, b):
    return gql(Q_PERIOD, {"from": iso(a), "to": iso(b)})["viewer"]["contributionsCollection"]

def score(c):
    return (c["totalCommitContributions"] + c["totalIssueContributions"]
            + c["totalPullRequestContributions"]
            + c["totalPullRequestReviewContributions"]
            + c["restrictedContributionsCount"])

# The API limits each request to 1 year: sum year by year.
total = 0
for year in range(created.year, now.year + 1):
    start = max(datetime(year, 1, 1, tzinfo=timezone.utc), created)
    end = min(datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc), now)
    total += score(period(start, end))

last = period(now - timedelta(days=364), now)

values = [
    created.year,
    prof["repositories"]["totalCount"],
    total,
    score(last),
    last["totalRepositoriesWithContributedCommits"],
    prof["pullRequests"]["totalCount"],
    last["totalPullRequestReviewContributions"],
]

# (file, thousands separator, table header, row labels)
TARGETS = [
    ("README.en.md", ",", ("Metric", "Value"), [
        "On GitHub since",
        "Personal repositories (public + private, excluding forks)",
        "Contributions (all time)",
        "Contributions (last 12 months)",
        "Repositories with commits (last 12 months)",
        "Pull requests opened (all time)",
        "PR reviews (last 12 months)",
    ]),
    ("README.fr.md", " ", ("Indicateur", "Valeur"), [
        "Sur GitHub depuis",
        "Dépôts personnels (publics + privés, hors forks)",
        "Contributions (total)",
        "Contributions (12 derniers mois)",
        "Dépôts avec commits (12 derniers mois)",
        "Pull requests ouvertes (total)",
        "Revues de PR (12 derniers mois)",
    ]),
]

def fmt(i, n, sep):
    return str(n) if i == 0 else f"{n:,}".replace(",", sep)

for path, sep, (h1, h2), labels in TARGETS:
    lines = [f"| {h1} | {h2} |", "|---|---|"]
    for i, (label, value) in enumerate(zip(labels, values)):
        lines.append(f"| {label} | {fmt(i, value, sep)} |")
    block = "\n".join(lines)

    with open(path, encoding="utf-8") as f:
        content = f.read()
    new, n = re.subn(
        r"<!--STATS:START-->.*?<!--STATS:END-->",
        f"<!--STATS:START-->\n{block}\n<!--STATS:END-->",
        content, flags=re.S,
    )
    if n == 0:
        raise SystemExit(f"STATS markers not found in {path}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
