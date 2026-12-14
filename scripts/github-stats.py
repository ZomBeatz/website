"""Fills in each app's GitHub numbers when the site is published (see .github/workflows/pages.yml).

site.js then refreshes the same numbers live from GitHub as the page opens (same thresholds).

Pages mark where the numbers go with a comment:
  <!--stats:ZomBeatz/Zomello-->           a full row (app pages)
  <!--stats-compact:ZomBeatz/Zomello-->   one short line (home page)
A number only shows once it's worth showing (see SHOW_FROM). The version and release date always
show. If GitHub can't be reached, an empty spot is left for site.js to fill, and the site still publishes.

Usage: python3 scripts/github-stats.py _site
"""
import datetime, glob, html, json, os, re, sys, urllib.request

SHOW_FROM = {"stars": 10, "downloads": 100, "forks": 5}
NOT_DOWNLOADS = (".sig", ".json", ".txt", ".sha256", ".blockmap", ".yml")
# The app page that describes each repository, for the version in its structured data.
APP_IDS = {
    "ZomBeatz/Zomello": "https://zombeatzmedia.com/zomello/#app",
    "ZomBeatz/Zoms-HaRM": "https://zombeatzmedia.com/harm/#app",
    "ZomBeatz/zoms-modzilla": "https://zombeatzmedia.com/modzilla/#app",
}

def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "zombeatzmedia-site"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

# Server images on GitHub's container registry. Their pulls count as downloads too, so every
# download number on the site is the same one. The registry has no public API for this, so it's
# read from the package's page; if that fails, the release downloads still show.
DOCKER = {"ZomBeatz/Zomello": ["zomello-server"], "ZomBeatz/Zoms-HaRM": ["zoms-harm"]}

def docker_pulls(repo):
    total = 0
    for package in DOCKER.get(repo, []):
        try:
            req = urllib.request.Request(f"https://github.com/{repo}/pkgs/container/{package}", headers={"User-Agent": "zombeatzmedia-site"})
            with urllib.request.urlopen(req, timeout=20) as r:
                text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.read().decode()))
            m = re.search(r"Total downloads ([\d.,]+)\s*([kKmM]?)", text)
            if m:
                total += int(float(m.group(1).replace(",", "")) * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1))
        except Exception as e:
            print(f"Couldn't read Docker pulls for {package}: {e}", file=sys.stderr)
    return total

def stats(repo):
    info = get(f"https://api.github.com/repos/{repo}")
    releases = [r for r in get(f"https://api.github.com/repos/{repo}/releases?per_page=100") if not r["draft"]]
    downloads = sum(a["download_count"] for r in releases for a in r["assets"] if not a["name"].endswith(NOT_DOWNLOADS))
    pulls = docker_pulls(repo)
    latest = next((r for r in releases if not r["prerelease"]), releases[0] if releases else None)
    return {
        "stars": info["stargazers_count"], "forks": info["forks_count"], "downloads": downloads + pulls, "pulls": pulls,
        "version": latest["tag_name"].lstrip("v") if latest else None,
        "released": latest["published_at"][:10] if latest else None,
        "license": (info.get("license") or {}).get("spdx_id"),
    }

def nice_date(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}, {d.year}"

def nice_num(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)

ICON = {
    "star": '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.3l2 4.2 4.6.6-3.4 3.2.9 4.5L8 11.6 3.9 13.8l.9-4.5L1.4 6.1 6 5.5z"/></svg>',
    "down": '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M7 1h2v7.6l2.6-2.6L13 7.4 8 12.4 3 7.4 4.4 6 7 8.6zM2 13h12v2H2z"/></svg>',
    "fork": '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.5a2 2 0 0 1 1 3.7V6a1 1 0 0 0 1 1h4a1 1 0 0 0 1-1v-.8a2 2 0 1 1 1.5 0V6A2.5 2.5 0 0 1 10 8.5H8.8v2.3a2 2 0 1 1-1.5 0V8.5H6A2.5 2.5 0 0 1 3.5 6v-.8A2 2 0 0 1 4 1.5z"/></svg>',
    "tag": '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M1 2.5A1.5 1.5 0 0 1 2.5 1h4.4l8 8-5.9 5.9-8-8zM4.5 3.2a1.3 1.3 0 1 0 0 2.6 1.3 1.3 0 0 0 0-2.6z"/></svg>',
}

def full_row(repo, s):
    gh = f"https://github.com/{repo}"
    items = []
    if s["version"]:
        items.append(f'<a href="{gh}/releases/latest">{ICON["tag"]}<b>Version {html.escape(s["version"])}</b> · {nice_date(s["released"])}</a>')
    if s["stars"] >= SHOW_FROM["stars"]:
        items.append(f'<a href="{gh}/stargazers">{ICON["star"]}<b>{nice_num(s["stars"])}</b> stars on GitHub</a>')
    if s["downloads"] >= SHOW_FROM["downloads"]:
        items.append(f'<a href="{gh}/releases">{ICON["down"]}<b>{nice_num(s["downloads"])}</b> downloads</a>')
    if s["forks"] >= SHOW_FROM["forks"]:
        items.append(f'<a href="{gh}/forks">{ICON["fork"]}<b>{nice_num(s["forks"])}</b> forks</a>')
    if s["license"] and s["license"] != "NOASSERTION":
        items.append(f'<a class="stat-license" href="{gh}">Open source · {html.escape(s["license"])} license</a>')
    return f'<ul class="stats" aria-label="On GitHub" data-repo="{repo}" data-pulls="{s.get('pulls', 0)}">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else ""

def compact(repo, s):
    bits = []
    if s["version"]:
        bits.append(f"Version {html.escape(s['version'])}")
    if s["stars"] >= SHOW_FROM["stars"]:
        bits.append(f"{nice_num(s['stars'])} stars")
    if s["downloads"] >= SHOW_FROM["downloads"]:
        bits.append(f"{nice_num(s['downloads'])} downloads")
    return f'<p class="stats-line" data-repo="{repo}" data-pulls="{s.get('pulls', 0)}"><a href="https://github.com/{repo}">{" · ".join(bits)}</a></p>' if bits else ""

def main(folder):
    pages = glob.glob(os.path.join(folder, "**", "*.html"), recursive=True)
    repos = set()
    for p in pages:
        repos.update(re.findall(r"<!--stats(?:-compact)?:([\w.-]+/[\w.-]+)-->", open(p).read()))
    found = {}
    for repo in sorted(repos):
        try:
            found[repo] = stats(repo)
            print(repo, found[repo])
        except Exception as e:  # leave the comments in place; the site still publishes
            print(f"Couldn't get {repo} from GitHub: {e}", file=sys.stderr)
    for p in pages:
        text = original = open(p).read()
        for repo, s in found.items():
            text = text.replace(f"<!--stats:{repo}-->", full_row(repo, s))
            text = text.replace(f"<!--stats-compact:{repo}-->", compact(repo, s))
            app_id = APP_IDS.get(repo)
            if app_id and s["version"]:
                text = text.replace(f'"@id": "{app_id}",', f'"@id": "{app_id}",\n "softwareVersion": "{s["version"]}",\n "dateModified": "{s["released"]}",', 1)
        # Any app GitHub didn't answer for: an empty spot that site.js fills in live.
        text = re.sub(r"<!--stats:([\w.-]+/[\w.-]+)-->", r'<ul class="stats" aria-label="On GitHub" data-repo="\1"></ul>', text)
        text = re.sub(r"<!--stats-compact:([\w.-]+/[\w.-]+)-->", r'<p class="stats-line" data-repo="\1"><a href="https://github.com/\1"></a></p>', text)
        if text != original:
            open(p, "w").write(text)

if __name__ == "__main__":
    main(sys.argv[1])
