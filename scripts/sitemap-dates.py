"""Put real "last updated" dates in the published sitemap.

  python3 scripts/sitemap-dates.py _site     # run from the repository, with its full git history

A page's date is the last commit that changed its title, description or main content. Changes to the
shared header and footer don't count, since search engines only trust dates that mean a real change.
The numbers page is refreshed on every publish, so it gets today's date.
"""
import datetime, os, re, subprocess, sys

DAILY = {"stats/index.html"}
SITE = "https://zombeatzmedia.com/"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def content(html):
    parts = re.findall(r"<title>.*?</title>|<meta name=\"description\"[^>]*>|<main.*?</main>", html, re.S)
    return re.sub(r"\s+", " ", " ".join(parts))


def last_change(path):
    commits = [line.split() for line in git("log", "--no-merges", "--format=%H %cs", "--", path).splitlines()]
    versions = []
    for sha, date in commits:
        try:
            versions.append((date, content(git("show", f"{sha}:{path}"))))
        except subprocess.CalledProcessError:  # the commit that removed or moved it
            break
    if not versions:
        return None
    date = versions[0][0]
    for (newer, a), (older, b) in zip(versions, versions[1:]):
        if a != b:
            return newer
        date = older
    return date


def main(out):
    file = os.path.join(out, "sitemap.xml")
    xml = open(file, encoding="utf-8").read()
    if git("rev-parse", "--is-shallow-repository").strip() == "true":
        sys.exit("The git history is cut short, so the dates would be wrong. Check out with fetch-depth: 0.")

    def fill(m):
        path = m.group(1).removeprefix(SITE) + "index.html"
        date = datetime.date.today().isoformat() if path in DAILY else last_change(path)
        print(path, m.group(2), "->", date)
        return f"<loc>{m.group(1)}</loc><lastmod>{date or m.group(2)}</lastmod>"

    xml = re.sub(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", fill, xml)
    open(file, "w", encoding="utf-8").write(xml)


main(sys.argv[1])
