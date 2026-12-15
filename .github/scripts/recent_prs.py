"""Rewrite the "latest merged PRs" list in README.md.

Finds your most recent merged pull requests with the GitHub search API and
replaces everything between the RECENT_PRS markers in README.md.

Run by .github/workflows/recent-prs.yml. To test locally without the network:
    python .github/scripts/recent_prs.py --input sample.json
"""

import argparse
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime

USER = "luiscortesdev"
COUNT = 5
README = "README.md"
START = "<!-- RECENT_PRS:START -->"
END = "<!-- RECENT_PRS:END -->"

# How each repo's name is shown. Repos not listed here fall back to their
# GitHub name with dashes turned into spaces, e.g. "my-repo" -> "My Repo".
DISPLAY_NAMES = {
    "luiscortesdev/sitemd": "SiteMD",
    "uf-acm-design-team/ACM-checkin": "ACM Check-in",
    "readest/readest": "Readest",
}

# Skip housekeeping PRs and repos you don't want listed.
SKIP_TITLE = re.compile(r"^(chore|docs|style)(\(.*?\))?!?:", re.IGNORECASE)
SKIP_REPOS = {f"{USER}/{USER}"}

# Conventional-commit prefix such as "fix(logger): " or "ci: ".
PREFIX = re.compile(r"^[a-z]+(\(.*?\))?!?:\s*", re.IGNORECASE)


def display_name(repo: str) -> str:
    if repo in DISPLAY_NAMES:
        return DISPLAY_NAMES[repo]
    name = repo.split("/")[1].replace("-", " ").replace("_", " ")
    return " ".join(w if w.isupper() else w[:1].upper() + w[1:] for w in name.split())


def clean_title(title: str) -> str:
    title = re.sub(r"\s*\(#\d+\)$", "", title).strip()  # drop "(#55)" suffixes
    title = PREFIX.sub("", title)
    return title[:1].upper() + title[1:]


def fetch() -> list[dict]:
    query = f"author:{USER} type:pr is:merged"
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
        {"q": query, "sort": "created", "order": "desc", "per_page": 50}
    )
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)["items"]


def render(items: list[dict]) -> str:
    lines = []
    for pr in items:
        repo = pr["repository_url"].split("/repos/", 1)[1]
        if repo in SKIP_REPOS or SKIP_TITLE.match(pr["title"]):
            continue
        when = datetime.fromisoformat(pr["closed_at"].replace("Z", "+00:00")).strftime("%b %Y")
        lines.append(
            f"- **{display_name(repo)}** [#{pr['number']}]({pr['html_url']}): {clean_title(pr['title'])} · {when}"
        )
        if len(lines) == COUNT:
            break
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", help="read search results from a JSON file instead of the API")
    args = parser.parse_args()

    if args.input:
        with open(args.input, encoding="utf-8") as f:
            items = json.load(f)["items"]
    else:
        items = fetch()

    with open(README, encoding="utf-8") as f:
        readme = f.read()
    if START not in readme or END not in readme:
        raise SystemExit(f"README.md needs both {START} and {END}")

    block = f"{START}\n{render(items)}\n{END}"
    updated = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, readme, flags=re.DOTALL)

    if updated != readme:
        with open(README, "w", encoding="utf-8") as f:
            f.write(updated)
        print("README.md updated")
    else:
        print("No changes")


if __name__ == "__main__":
    main()
