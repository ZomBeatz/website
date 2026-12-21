#!/usr/bin/env python3
"""Fills in the /stats/ page with numbers from GitHub, when the site is published.

    python3 scripts/fun-stats.py _site

The page has a <!--funstats--> comment where the numbers go, and each app page an
<!--app-numbers:KEY--> comment for its own "so far" section. It also puts the apps in order of
downloads everywhere they're listed: a list between <!--apps--> and <!--/apps--> has an item per
app between <!--app:KEY--> and <!--/app:KEY-->, and those items are sorted, most downloaded first. Release downloads come from GitHub's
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


def count(url):
    """How many items a GitHub list has, from one request (the last page number in its Link header)."""
    headers = {"User-Agent": "zombeatzmedia-site", "Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url + "&per_page=1", headers=headers), timeout=20) as r:
        m = re.search(r'[?&]page=(\d+)>; rel="last"', r.headers.get("Link", ""))
        return int(m.group(1)) if m else len(json.loads(r.read().decode()))


def bars(rows, total, wide=False, unit="downloads"):
    """A list of bars, one series in one color, each labeled with its value."""
    top = max((n for _, n in rows), default=1) or 1
    out = [f'<div class="bars{" wide" if wide else ""}" role="list">']
    for label, n in rows:
        pct = round(100 * n / total) if total else 0
        tip = f"{label}: {fmt(n)} {unit}, {pct}% of all"
        out.append(f'  <div class="bar" role="listitem" tabindex="0" data-tip="{html.escape(tip)}">'
                   f'<span class="bar-name">{html.escape(label)}</span>'
                   f'<span class="bar-track"><span class="bar-fill" style="width:{max(1.5, 100 * n / top):.1f}%"></span></span>'
                   f'<span class="bar-value">{fmt(n)} <small>{pct}%</small></span></div>')
    out.append("</div>")
    return "\n".join(out)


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
        since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            changes = count(f"https://api.github.com/repos/{repo}/commits?since={since}")
        except Exception as e:
            print(f"Couldn't count changes for {repo}: {e}", file=sys.stderr)
            changes = None
        latest = next((r for r in rels if not r["prerelease"]), rels[0] if rels else None)
        apps.append({
            "name": name, "page": page, "repo": repo, "downloads": downloads + pulls, "pulls": pulls,
            "stars": info["stargazers_count"], "forks": info["forks_count"], "releases": len(rels),
            "latest": latest["tag_name"].lstrip("v") if latest else None,
            "first": min((r["published_at"] for r in rels), default=None), "changes": changes,
        })
    return by_system, files, apps, releases_all, zomello_servers


def render(by_system, files, apps, releases_all, zomello_servers):
    total = sum(a["downloads"] for a in apps)
    stars = sum(a["stars"] for a in apps)
    versions = sum(a["releases"] for a in apps)
    today = dt.date.today()
    out = []
    out.append('<div class="numbers">')
    for big, small in [(fmt(total), "Downloads of Our Apps"), (fmt(zomello_servers), "Zomello Servers Downloaded"),
                       (fmt(stars), "Stars on GitHub"), (fmt(versions), "Versions Released")]:
        out.append(f'  <div class="number"><b>{big}</b><span>{small}</span></div>')
    out.append("</div>")

    # Downloads by system: one series, so one color, bars sorted biggest first, each labeled.
    rows = sorted(((s, n) for s, n in by_system.items() if n), key=lambda x: -x[1])
    all_dl = sum(n for _, n in rows) or 1
    out.append('<section class="section" aria-labelledby="systems"><h2 id="systems">Downloads by system</h2>')
    out.append('<p class="section-lede">Every app, every version. Docker counts the server images pulled.</p>')
    out.append(bars(rows, all_dl))
    out.append("</section>")

    # The most downloaded files.
    top_files = sorted(files.items(), key=lambda x: -x[1])[:8]
    out.append('<section class="section" aria-labelledby="files"><h2 id="files">The most downloaded files</h2>')
    out.append('<p class="section-lede">Which way people like to install. Docker pulls aren\'t files, so they\'re not in this one.</p>')
    out.append(bars([(f"{a} {w}" if not w.startswith(a) else w, n) for (a, w), n in top_files], sum(files.values()), wide=True))
    out.append("</section>")

    # Zomello, version by version (newest first).
    zv = sorted((r for r in releases_all if r[1] == "Zomello"), key=lambda r: r[3], reverse=True)
    if len(zv) > 1:
        out.append('<section class="section" aria-labelledby="versions"><h2 id="versions">Zomello, version by version</h2>')
        out.append('<p class="section-lede">Downloads of each version, newest first. Newer versions have had less time to catch up.</p>')
        out.append(bars([(v, dl) for dl, _, v, _ in zv], sum(r[0] for r in zv)))
        out.append("</section>")

    # Each app, as a table (this is also the chart's numbers in table form).
    out.append('<section class="section" aria-labelledby="apps-table"><h2 id="apps-table">Each app</h2>')
    out.append('<div class="table-wrap"><table class="compare stats-table"><thead><tr><th scope="col">App</th>'
               '<th scope="col">Downloads</th><th scope="col">Stars</th><th scope="col">Forks</th>'
               '<th scope="col">Versions</th><th scope="col">Latest</th><th scope="col">First release</th><th scope="col">Changes, last 30 days</th></tr></thead><tbody>')
    for a in apps:
        out.append(f'<tr><th scope="row"><a href="{a["page"]}">{html.escape(a["name"])}</a></th>'
                   f'<td>{fmt(a["downloads"])}</td><td>{fmt(a["stars"])}</td><td>{fmt(a["forks"])}</td>'
                   f'<td>{a["releases"]}</td><td>{html.escape(a["latest"] or "Not yet")}</td>'
                   f'<td>{day(a["first"]) if a["first"] else "Not yet"}</td><td>{fmt(a["changes"]) if a["changes"] is not None else "?"}</td></tr>')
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
    changes = sum(a["changes"] or 0 for a in apps)
    if changes:
        facts.append(f"<b>{fmt(changes)}</b> changes to the apps' code in the last 30 days, all out in the open on GitHub.")
    if facts:
        out.append('<section class="section" aria-labelledby="facts"><h2 id="facts">Fun facts</h2><ul class="fun-facts">')
        out += [f"<li>{f}</li>" for f in facts]
        out.append("</ul></section>")
    out.append(f'<p class="updated">Updated {today.strftime("%b %-d, %Y")}, from GitHub. Downloads count each file people got from a release, including app updates.</p>')
    return "\n".join(out)


def key(a):
    return a["page"].strip("/")


def app_strip(a, zomello_servers):
    """An app page's "so far" section: up to four numbers, leaving out ones too small to say much."""
    tiles = [(fmt(a["downloads"]), "Downloads")]
    if a["name"] == "Zomello":
        tiles.append((fmt(zomello_servers), "Server Downloads"))
    if a["releases"] > 1:
        tiles.append((fmt(a["releases"]), "Versions So Far"))
    if a["stars"] >= 10:
        tiles.append((fmt(a["stars"]), "Stars on GitHub"))
    if a["changes"] and len(tiles) < 4:
        tiles.append((fmt(a["changes"]), "Changes in the Last 30 Days"))
    cells = "".join(f'<div class="number"><b>{b}</b><span>{t}</span></div>' for b, t in tiles[:4])
    return (f'<section class="section wrap" aria-labelledby="so-far"><h2 id="so-far">{html.escape(a["name"])} so far</h2>'
            f'<div class="numbers">{cells}</div>'
            f'<a class="more-link" href="/stats/">More numbers: systems, versions and fun facts ›</a></section>')


ITEM = re.compile(r"(\s*)<!--app:(\w+)-->(.*?)<!--/app:\2-->", re.S)


def in_order(text, order):
    """Sorts each marked list of apps into `order` (app keys, most downloaded first), then drops the markers."""
    rank = {k: i for i, k in enumerate(order)}

    def sort_block(m):
        items = ITEM.findall(m.group(1))
        tail = ITEM.sub("", m.group(1))  # whatever follows the last item (indentation)
        items.sort(key=lambda it: rank.get(it[1], len(rank)))
        return "".join(f"{ws}{body}" for ws, _, body in items) + tail

    text = re.sub(r"<!--apps-->(.*?)<!--/apps-->", sort_block, text, flags=re.S)

    # The home page's list of apps for search engines, in the same order.
    def sort_ld(m):
        try:
            data = json.loads(m.group(2))
        except ValueError:
            return m.group(0)
        changed = False
        for node in data.get("@graph", []) if isinstance(data, dict) else []:
            if node.get("@type") == "ItemList":
                node["itemListElement"].sort(key=lambda li: rank.get(li["url"].rstrip("/").rsplit("/", 1)[-1], len(rank)))
                for i, li in enumerate(node["itemListElement"], 1):
                    li["position"] = i
                changed = True
        return m.group(1) + json.dumps(data, indent=1, ensure_ascii=False) + m.group(3) if changed else m.group(0)

    return re.sub(r'(<script type="application/ld\+json">\s*)(.*?)(\s*</script>)', sort_ld, text, flags=re.S)


def main(site):
    strips, order = {}, [key(a) for a in map(lambda x: {"page": x[2]}, APPS)]
    try:
        data = collect()
        by_system, files, apps, releases_all, zomello_servers = data
        apps.sort(key=lambda a: -a["downloads"])  # most downloaded first, everywhere
        order = [key(a) for a in apps]
        block = render(*data)
        strips = {key(a): app_strip(a, zomello_servers) for a in apps}
    except Exception as e:  # keep the order the pages were written in, and publish anyway
        print(f"Couldn't get the numbers from GitHub: {e}", file=sys.stderr)
        block = '<p class="notice">The numbers are taking a break. See them on <a href="https://github.com/ZomBeatz">GitHub</a>.</p>'
    print("Apps in order:", ", ".join(order))
    for root, _, names in os.walk(site):
        for n in names:
            if not n.endswith(".html"):
                continue
            path = os.path.join(root, n)
            text = original = open(path).read()
            text = text.replace("<!--funstats-->", block)
            text = re.sub(r"<!--app-numbers:(\w+)-->", lambda m: strips.get(m.group(1), ""), text)
            text = in_order(text, order)
            if text != original:
                open(path, "w").write(text)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_site")
