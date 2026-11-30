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

# L'API limite chaque requête à 1 an : on additionne année par année.
total = 0
for year in range(created.year, now.year + 1):
    start = max(datetime(year, 1, 1, tzinfo=timezone.utc), created)
    end = min(datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc), now)
    total += score(period(start, end))

last = period(now - timedelta(days=364), now)

def fmt(n):
    return f"{n:,}".replace(",", " ")

rows = [
    ("Sur GitHub depuis", str(created.year)),
    ("Dépôts personnels (publics + privés, hors forks)", fmt(prof["repositories"]["totalCount"])),
    ("Contributions (total)", fmt(total)),
    ("Contributions (12 derniers mois)", fmt(score(last))),
    ("Dépôts avec commits (12 derniers mois)", fmt(last["totalRepositoriesWithContributedCommits"])),
    ("Pull requests ouvertes (total)", fmt(prof["pullRequests"]["totalCount"])),
    ("Revues de PR (12 derniers mois)", fmt(last["totalPullRequestReviewContributions"])),
]
block = "\n".join(["| Indicateur | Valeur |", "|---|---|"] + [f"| {k} | {v} |" for k, v in rows])

with open("README.md", encoding="utf-8") as f:
    content = f.read()
new, n = re.subn(
    r"<!--STATS:START-->.*?<!--STATS:END-->",
    f"<!--STATS:START-->\n{block}\n<!--STATS:END-->",
    content, flags=re.S,
)
if n == 0:
    raise SystemExit("Marqueurs STATS introuvables dans le README")
with open("README.md", "w", encoding="utf-8") as f:
    f.write(new)
