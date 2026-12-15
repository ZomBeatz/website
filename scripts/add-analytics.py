"""Puts the Cloudflare Web Analytics snippet (scripts/analytics-snippet.html) before </head>
on every page that doesn't have it yet. Run on the site folder: python3 scripts/add-analytics.py _site"""
import pathlib, sys

snippet = (pathlib.Path(__file__).parent / "analytics-snippet.html").read_text().strip()
root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
added = 0
for page in root.rglob("*.html"):
    if any(p.startswith(".") or p == "_site" for p in page.relative_to(root).parts[:-1]):
        continue
    text = page.read_text()
    if "cloudflareinsights.com/beacon" in text or "</head>" not in text:
        continue
    page.write_text(text.replace("</head>", snippet + "\n</head>", 1))
    added += 1
print(f"Analytics added to {added} page(s)")
