// Theme buttons in the footer: Match my computer, Light, Dark. Kept on this device.
(() => {
  const root = document.documentElement;
  const buttons = document.querySelectorAll(".theme button");
  function show(choice) { buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.set === choice))); }
  show(root.dataset.theme || "system");
  buttons.forEach((b) => b.addEventListener("click", () => {
    const choice = b.dataset.set;
    if (choice === "system") delete root.dataset.theme; else root.dataset.theme = choice;
    try { choice === "system" ? localStorage.removeItem("zb-theme") : localStorage.setItem("zb-theme", choice); } catch {}
    show(choice);
  }));
  // Phones say "Match my phone".
  if (buttons[0] && matchMedia("(pointer: coarse) and (max-width: 700px)").matches) buttons[0].textContent = "Match my phone";
})();

// Live GitHub numbers. The page already has them from when it was published
// (scripts/github-stats.py); this refreshes them from GitHub as the page opens.
// Same rules: a number shows once it's worth showing. Kept for 15 minutes on this device.
(() => {
  const spots = document.querySelectorAll("[data-repo]");
  if (!spots.length || !window.fetch) return;
  const SHOW_FROM = { stars: 10, downloads: 100, forks: 5 };
  const NOT_DOWNLOADS = /\.(sig|json|txt|sha256|blockmap|yml)$/;
  const ICON = {
    tag: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M1 2.5A1.5 1.5 0 0 1 2.5 1h4.4l8 8-5.9 5.9-8-8zM4.5 3.2a1.3 1.3 0 1 0 0 2.6 1.3 1.3 0 0 0 0-2.6z"/></svg>',
    star: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 1.3l2 4.2 4.6.6-3.4 3.2.9 4.5L8 11.6 3.9 13.8l.9-4.5L1.4 6.1 6 5.5z"/></svg>',
    down: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M7 1h2v7.6l2.6-2.6L13 7.4 8 12.4 3 7.4 4.4 6 7 8.6zM2 13h12v2H2z"/></svg>',
    fork: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.5a2 2 0 0 1 1 3.7V6a1 1 0 0 0 1 1h4a1 1 0 0 0 1-1v-.8a2 2 0 1 1 1.5 0V6A2.5 2.5 0 0 1 10 8.5H8.8v2.3a2 2 0 1 1-1.5 0V8.5H6A2.5 2.5 0 0 1 3.5 6v-.8A2 2 0 0 1 4 1.5z"/></svg>',
  };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const num = (n) => (n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, "") + "k" : String(n));
  const date = (iso) => new Date(iso + "T12:00:00Z").toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });

  async function load(repo) {
    const key = "zb-gh:" + repo;
    try { const c = JSON.parse(localStorage.getItem(key)); if (c && Date.now() - c.at < 15 * 60e3) return c.s; } catch {}
    const get = (u) => fetch("https://api.github.com/repos/" + repo + u, { headers: { Accept: "application/vnd.github+json" } })
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)));
    const [info, releases] = await Promise.all([get(""), get("/releases?per_page=100")]);
    const published = releases.filter((r) => !r.draft);
    const latest = published.find((r) => !r.prerelease) || published[0];
    const s = {
      stars: info.stargazers_count, forks: info.forks_count,
      downloads: published.reduce((t, r) => t + r.assets.filter((a) => !NOT_DOWNLOADS.test(a.name)).reduce((u, a) => u + a.download_count, 0), 0),
      version: latest ? latest.tag_name.replace(/^v/, "") : null, released: latest ? latest.published_at.slice(0, 10) : null,
      license: info.license && info.license.spdx_id !== "NOASSERTION" ? info.license.spdx_id : null,
    };
    try { localStorage.setItem(key, JSON.stringify({ at: Date.now(), s })); } catch {}
    return s;
  }

  function full(repo, s) {
    const gh = "https://github.com/" + repo, items = [];
    if (s.version) items.push(`<a href="${gh}/releases/latest">${ICON.tag}<b>Version ${esc(s.version)}</b> · ${date(s.released)}</a>`);
    if (s.stars >= SHOW_FROM.stars) items.push(`<a href="${gh}/stargazers">${ICON.star}<b>${num(s.stars)}</b> stars on GitHub</a>`);
    if (s.downloads >= SHOW_FROM.downloads) items.push(`<a href="${gh}/releases">${ICON.down}<b>${num(s.downloads)}</b> downloads</a>`);
    if (s.forks >= SHOW_FROM.forks) items.push(`<a href="${gh}/forks">${ICON.fork}<b>${num(s.forks)}</b> forks</a>`);
    if (s.license) items.push(`<a class="stat-license" href="${gh}">Open source · ${esc(s.license)} license</a>`);
    return items.map((i) => `<li>${i}</li>`).join("");
  }
  function compact(s) {
    const bits = [];
    if (s.version) bits.push("Version " + esc(s.version));
    if (s.stars >= SHOW_FROM.stars) bits.push(num(s.stars) + " stars");
    if (s.downloads >= SHOW_FROM.downloads) bits.push(num(s.downloads) + " downloads");
    return bits.join(" · ");
  }

  const byRepo = {};
  spots.forEach((el) => (byRepo[el.dataset.repo] ||= []).push(el));
  for (const [repo, els] of Object.entries(byRepo)) {
    load(repo).then((fresh) => els.forEach((el) => {
      // Docker pulls of the server images, counted when the page was published (the browser can't read them).
      const s = { ...fresh, downloads: fresh.downloads + Number(el.dataset.pulls || 0) };
      if (el.matches("ul.stats")) { const h = full(repo, s); if (h) el.innerHTML = h; }
      else { const a = el.querySelector("a"), t = compact(s); if (a && t) a.innerHTML = t; }
    })).catch(() => {}); // GitHub busy or offline: keep the numbers from when the page was published
  }
})();

// Apps menu: close it when you tap elsewhere, press Escape, or pick a page.
(() => {
  const menus = document.querySelectorAll("details.menu");
  document.addEventListener("click", (e) => menus.forEach((m) => { if (m.open && !m.contains(e.target)) m.open = false; }));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") menus.forEach((m) => { if (m.open) { m.open = false; m.querySelector("summary").focus(); } }); });
})();

// Picture wheels: swipe, arrows or dots. Turns by itself every 5 seconds while on screen,
// pauses while you point at or touch it, and stops for good once you take over.
// Stays still if the device asks for less motion.
(() => {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  document.querySelectorAll(".wheel").forEach((wheel) => {
    const track = wheel.querySelector(".wheel-track");
    const slides = [...track.children];
    const dots = wheel.querySelector(".wheel-dots");
    let index = 0, timer = null, held = false, visible = false, takenOver = still;
    slides.forEach((_, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.setAttribute("aria-label", `Picture ${i + 1} of ${slides.length}`);
      b.addEventListener("click", () => { takeOver(); go(i); });
      dots.append(b);
    });
    const mark = () => [...dots.children].forEach((d, i) => d.setAttribute("aria-current", i === index ? "true" : "false"));
    const go = (i) => {
      index = (i + slides.length) % slides.length;
      track.scrollTo({ left: slides[index].offsetLeft - track.offsetLeft, behavior: still ? "auto" : "smooth" });
      mark();
    };
    const tick = () => { if (!held && visible && !takenOver && !document.hidden) go(index + 1); };
    const takeOver = () => { takenOver = true; clearInterval(timer); };
    wheel.querySelectorAll(".wheel-btn").forEach((b) => b.addEventListener("click", () => { takeOver(); go(index + Number(b.dataset.dir)); }));
    // Keep the dots right when someone swipes.
    let t;
    track.addEventListener("scroll", () => { clearTimeout(t); t = setTimeout(() => {
      const i = Math.round(track.scrollLeft / track.clientWidth);
      if (i !== index) { index = i; mark(); }
    }, 80); }, { passive: true });
    track.addEventListener("pointerdown", takeOver, { passive: true });
    track.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); takeOver(); go(index + (e.key === "ArrowRight" ? 1 : -1)); }
    });
    wheel.addEventListener("mouseenter", () => (held = true));
    wheel.addEventListener("mouseleave", () => (held = false));
    wheel.addEventListener("focusin", () => (held = true));
    wheel.addEventListener("focusout", () => (held = false));
    new IntersectionObserver(([e]) => (visible = e.isIntersecting), { threshold: 0.5 }).observe(wheel);
    mark();
    if (!takenOver) timer = setInterval(tick, 5000);
  });
})();

// "Join the Discord · 12 online": live count from the server's public widget. Shown only once
// a few people are around, so a quiet moment doesn't make the server look empty.
(() => {
  const spots = document.querySelectorAll("[data-discord-online]");
  if (!spots.length) return;
  fetch("https://discord.com/api/guilds/1582280083597426752/widget.json")
    .then((r) => (r.ok ? r.json() : null))
    .then((d) => {
      const n = d && d.presence_count;
      if (!n || n < 3) return;
      spots.forEach((s) => { s.textContent = ` · ${n} online`; s.hidden = false; });
    })
    .catch(() => {});
})();
