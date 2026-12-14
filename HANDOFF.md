# ZomBeatz Media website: where things stand

Read this first in a new chat about the website, search and getting found.

## Decided
- **Hosting:** GitHub Pages, free. Public repository `ZomBeatz/website` (the user creates it,
  empty, and sets Settings > Pages > Source: GitHub Actions). Claude pushes updates; the workflow
  in `.github/workflows/pages.yml` publishes them.
- **Look and wording:** the ZomBeatz design system (`../zombeatz-docs/design/DESIGN.md`,
  `tokens.css` copied here). Plain HTML and CSS, no build step, no outside fonts or trackers.
- **Domain:** zombeatzmedia.com. It's on Cloudflare, and is currently broken (Cloudflare
  520/525: it points at an old server). Plan: point it at GitHub Pages. Change only the web
  records (apex A records to GitHub Pages, `www` CNAME to zombeatz.github.io); leave the mail
  records alone so info@zombeatzmedia.com keeps working. Add a `CNAME` file containing
  `zombeatzmedia.com` only once DNS is switched, and enter the domain under Settings > Pages.
  In Cloudflare, SSL mode "Full" (not "Flexible"), or turn the proxy off for those records.

## Done
- First draft: `index.html`, `site.css`. Hero, the four apps (Zomello, Zom's HaRM, Zom's MRP,
  Zom's Modzilla) with screenshots, demo, download and guide links, "How every app works",
  contact, theme buttons. Not yet reviewed by the user, not yet pushed.
- Guide site (docs.zombeatzmedia.com, repo zombeatz-docs): sitemap, robots.txt, canonical
  links, link previews, clearer Zomello title (commit d0e8697).

## Waiting on the user
- Create the `website` repository and turn on Pages (above).
- A list of the services they offer, to add a Services section. Also whether to show
  Project-ECHELON and remade.wiki (both on the ZomBeatz GitHub).
- Fix or switch the zombeatzmedia.com DNS (Claude gives the exact records).
- Google Search Console and Bing Webmaster Tools for both domains; submit both sitemaps.
- GitHub repo website fields and topics; AlternativeTo listing; Show HN.
- Trademark search for "Zomello" (tmsearch.uspto.gov), classes 9 and maybe 42.

## Ideas for later
- Guide pages for what people search: "Zomello vs Trello", "Moving from Trello",
  "offline / self-hosted kanban".
- A page per app on this site, if the one-page site gets long.

## Rules (same as every ZomBeatz repo)
- Commit as ZomBeatz Media <info@zombeatzmedia.com>, no Co-Authored-By line.
- No personal name or personal email anywhere public. No long dashes, few emojis, no hype words.
- The user does sign-ins, payments, DNS changes and public posts themselves.
