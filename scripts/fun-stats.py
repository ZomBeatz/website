#!/usr/bin/env python3
"""Fills in the /stats/ page with numbers from GitHub, when the site is published.

    python3 scripts/fun-stats.py _site

The page has a <!--funstats--> comment where the numbers go. Release downloads come from GitHub's
API; Docker pulls of the server images come from each package's public page on GitHub.
If GitHub can't be reached, the page says so and the rest of the site still publishes.
Set GITHUB_TOKEN for a higher rate limit (the publish workflow does).
"""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request

APPS = [  # name, repo, page, Docker images on GitHub (package name)
    ("Zomello", "ZomBeatz/Zomello", "/zomello/", ["zomello-server"]),
    ("Zom's HaRM", "ZomBeatz/Zoms-HaRM", "/harm/", ["zoms-harm"]),
    ("Zom's Modzilla", "ZomBeatz/zoms-modzilla", "/modzilla/", []),
]
NOT_DOWNLOADS = re.compile(r"\.(sig|json|txt|sha256|blockmap|yml)$", re.I)
SYSTEMS = ["Windows", "Linux", "Android", "Mac", "Docker", "Other"]


def get(url, api=True):
    headers = {"User-Agent": "zombeatzmedia-site"}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
        body = r.read().decode()
    return json.loads(body) if api else body


def kind(name):
    """(system, friendly name) for a release file, or None if it isn't something people install."""
    n = name.lower()
    server = "server" in n
    label = "Zomello Server for " if server else ""
    if n.endswith((".exe", ".msi")) or n.endswith("-portable.zip") or "windows" in n:
        what = "Windows" if server else ("Windows portable" if "portable" in n else "Windows installer")
        return "Windows", label + what
    if n.endswith((".appimage", ".deb", ".rpm")) or "linux" in n:
        ext = {".appimage": "AppImage", ".deb": ".deb", ".rpm": ".rpm"}
        what = next((v for k, v in ext.items() if n.endswith(k)), "")
        return "Linux", (label + "Linux") if server else f"Linux {what}".strip()
    if n.endswith(".apk"):
        return "Android", "Android app"
    if n.endswith(".dmg") or n.endswith(".app.tar.gz") or "macos" in n:
        return "Mac", (label + "Mac") if server else "Mac app"
    return "Other", "download"


def docker_pulls(repo, package):
    page = get(f"https://github.com/{repo}/pkgs/container/{package}", api=False)
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))
    m = re.search(r"Total downloads ([\d.,]+)\s*([kKmM]?)", text)
    if not m:
        return 0
    n = float(m.group(1).replace(",", ""))
    return int(n * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1))


def fmt(n):
    return f"{n:,}"


def day(iso):
    d = dt.date.fromisoformat(iso[:10])
    return d.strftime("%b %-d, %Y")


def collect():
    by_system = dict.fromkeys(SYSTEMS, 0)
    files = {}
    apps, releases_all = [], []
    zomello_servers = 0
    for name, repo, page, packages in APPS:
        info = get(f"https://api.github.com/repos/{repo}")
        rels = [r for r in get(f"https://api.github.com/repos/{repo}/releases?per_page=100") if not r["draft"]]
        downloads = 0
        for r in rels:
            rel_dl = 0
            for a in r["assets"]:
                k = kind(a["name"])
                if NOT_DOWNLOADS.search(a["name"]) or not k:
                    continue
                c = a["download_count"]
                by_system[k[0]] += c
                files[(name, k[1])] = files.get((name, k[1]), 0) + c
                rel_dl += c
                if "server" in a["name"].lower():
                    zomello_servers += c
            downloads += rel_dl
            releases_all.append((rel_dl, name, r["tag_name"].lstrip("v"), r["published_at"]))
        pulls = 0
        for p in packages:
            try:
                pulls += docker_pulls(repo, p)
            except Exception as e:  # the package page is extra; don't lose the rest over it
                print(f"Couldn't read Docker pulls for {p}: {e}", file=sys.stderr)
        if name == "Zomello":
            zomello_servers += pulls
        by_system["Docker"] += pulls
        latest = next((r for r in rels if not r["prerelease"]), rels[0] if rels else None)
        apps.append({
            "name": name, "page": page, "repo": repo, "downloads": downloads + pulls, "pulls": pulls,
            "stars": info["stargazers_count"], "forks": info["forks_count"], "releases": len(rels),
            "latest": latest["tag_name"].lstrip("v") if latest else None,
            "first": min((r["published_at"] for r in rels), default=None),
        })
    return by_system, files, apps, releases_all, zomello_servers


def render(by_system, files, apps, releases_all, zomello_servers):
    total = sum(a["downloads"] for a in apps)
    stars = sum(a["stars"] for a in apps)
    versions = sum(a["releases"] for a in apps)
    today = dt.date.today()
    out = []
    out.append('<div class="numbers">')
    for big, small in [(fmt(total), "downloads of our apps"), (fmt(zomello_servers), "Zomello Servers downloaded"),
                       (fmt(stars), "stars on GitHub"), (fmt(versions), "versions released")]:
        out.append(f'  <div class="number"><b>{big}</b><span>{small}</span></div>')
    out.append("</div>")

    # Downloads by system: one series, so one color, bars sorted biggest first, each labeled.
    rows = sorted(((s, n) for s, n in by_system.items() if n), key=lambda x: -x[1])
    top = max((n for _, n in rows), default=1)
    all_dl = sum(n for _, n in rows) or 1
    out.append('<section class="section" aria-labelledby="systems"><h2 id="systems">Downloads by system</h2>')
    out.append('<p class="section-lede">Every app, every version. Docker counts the server images pulled.</p>')
    out.append('<div class="bars" role="list">')
    for s, n in rows:
        pct = round(100 * n / all_dl)
        tip = f"{s}: {fmt(n)} downloads, {pct}% of all"
        out.append(f'  <div class="bar" role="listitem" tabindex="0" data-tip="{html.escape(tip)}">'
                   f'<span class="bar-name">{s}</span>'
                   f'<span class="bar-track"><span class="bar-fill" style="width:{max(1.5, 100 * n / top):.1f}%"></span></span>'
                   f'<span class="bar-value">{fmt(n)} <small>{pct}%</small></span></div>')
    out.append("</div></section>")

    # Each app, as a table (this is also the chart's numbers in table form).
    out.append('<section class="section" aria-labelledby="apps-table"><h2 id="apps-table">Each app</h2>')
    out.append('<div class="table-wrap"><table class="compare stats-table"><thead><tr><th scope="col">App</th>'
               '<th scope="col">Downloads</th><th scope="col">Stars</th><th scope="col">Forks</th>'
               '<th scope="col">Versions</th><th scope="col">Latest</th><th scope="col">First release</th></tr></thead><tbody>')
    for a in apps:
        out.append(f'<tr><th scope="row"><a href="{a["page"]}">{html.escape(a["name"])}</a></th>'
                   f'<td>{fmt(a["downloads"])}</td><td>{fmt(a["stars"])}</td><td>{fmt(a["forks"])}</td>'
                   f'<td>{a["releases"]}</td><td>{html.escape(a["latest"] or "Not yet")}</td>'
                   f'<td>{day(a["first"]) if a["first"] else "Not yet"}</td></tr>')
    sys_rows = "".join(f"<tr><th scope=\"row\">{s}</th><td>{fmt(n)}</td><td>{round(100 * n / all_dl)}%</td></tr>" for s, n in rows)
    out.append("</tbody></table></div>")
    out.append(f'<details class="as-table"><summary>Downloads by system as a table</summary><div class="table-wrap"><table class="compare">'
               f'<thead><tr><th scope="col">System</th><th scope="col">Downloads</th><th scope="col">Share</th></tr></thead><tbody>{sys_rows}</tbody></table></div></details>')
    out.append("</section>")

    # Fun facts.
    facts = []
    if files:
        (app, what), n = max(files.items(), key=lambda x: x[1])
        facts.append(f"The most downloaded file is the <b>{html.escape(app)} {html.escape(what)}</b>, {fmt(n)} times.")
    if releases_all:
        dl, app, ver, when = max(releases_all)
        facts.append(f"The busiest version is <b>{html.escape(app)} {html.escape(ver)}</b>, downloaded {fmt(dl)} times.")
        dl, app, ver, when = max(releases_all, key=lambda r: r[3])
        facts.append(f"The newest release is <b>{html.escape(app)} {html.escape(ver)}</b>, out {day(when)}.")
        recent = sum(1 for r in releases_all if (today - dt.date.fromisoformat(r[3][:10])).days <= 30)
        if recent:
            facts.append(f"<b>{recent}</b> new version{'s' if recent != 1 else ''} came out in the last 30 days.")
    z = next(a for a in apps if a["name"] == "Zomello")
    if z["first"] and z["releases"] > 1:
        days = (today - dt.date.fromisoformat(z["first"][:10])).days
        facts.append(f"Zomello has had <b>{z['releases']}</b> versions in {days} days since its first release: a new one about every {max(1, round(days / z['releases']))} days.")
    if by_system.get("Linux") and by_system.get("Windows"):
        lead, other = ("Linux", "Windows") if by_system["Linux"] >= by_system["Windows"] else ("Windows", "Linux")
        facts.append(f"{lead} downloads are ahead of {other}: <b>{fmt(by_system[lead])}</b> to {fmt(by_system[other])}.")
    if facts:
        out.append('<section class="section" aria-labelledby="facts"><h2 id="facts">Fun facts</h2><ul class="fun-facts">')
        out += [f"<li>{f}</li>" for f in facts]
        out.append("</ul></section>")
    out.append(f'<p class="updated">Updated {today.strftime("%b %-d, %Y")}, from GitHub. Downloads count each file people got from a release, including app updates.</p>')
    return "\n".join(out)


def main(site):
    path = os.path.join(site, "stats", "index.html")
    text = open(path).read()
    if "<!--funstats-->" not in text:
        return
    try:
        block = render(*collect())
    except Exception as e:
        print(f"Couldn't get the numbers from GitHub: {e}", file=sys.stderr)
        block = '<p class="notice">The numbers are taking a break. See them on <a href="https://github.com/ZomBeatz">GitHub</a>.</p>'
    open(path, "w").write(text.replace("<!--funstats-->", block))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_site")
