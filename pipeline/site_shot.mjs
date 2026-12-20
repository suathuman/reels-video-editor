// One public start page -> tall PNG (phone width), cookie banner refused. Called by brand_sites.py: node site_shot.mjs <url> <out.png> <playwright-core dir> <chrome>
import { createRequire } from "node:module";
const [, , url, out, lib, exe] = process.argv;
const { chromium } = createRequire(import.meta.url)(lib);
const b = await chromium.launch({ executablePath: exe, headless: true });
const p = await (await b.newContext({ viewport: { width: 520, height: 1100 }, deviceScaleFactor: 2, locale: "de-DE", reducedMotion: "reduce" })).newPage();
try {
  const r = await p.goto(url, { waitUntil: "domcontentloaded", timeout: 30000 });
  if (!r || r.status() >= 400) throw new Error(`HTTP ${r?.status()}`);
  await p.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {});
  const no = /^(alle ablehnen|ablehnen|nur (notwendige|erforderliche|essenzielle).*|nicht akzeptieren|reject( all| optional)?( cookies)?|decline( all)?|deny( all)?|(use )?(only )?(necessary|essential)( cookies)?( only)?)$/i;
  for (const f of p.frames())
    for (const role of ["button", "link"]) {
      const x = f.getByRole(role, { name: no }).first();
      if (await x.isVisible().catch(() => false)) { await x.click({ timeout: 2000 }).catch(() => {}); break; }
    }
  await p.waitForTimeout(700);
  // what still floats over the page (banner without a "no", chat bubble, promo) is hidden, the page itself is left as it is
  const left = await p.evaluate(() => {
    let n = 0;
    for (const e of document.querySelectorAll("body *")) {
      const s = getComputedStyle(e), r = e.getBoundingClientRect();
      if ((s.position === "fixed" || s.position === "sticky") && r.height > 30 && r.top > 120) { e.style.setProperty("visibility", "hidden", "important"); n++; }
      else if (s.position === "fixed" && /cookie|consent|dsgvo|gdpr/i.test((e.id || "") + e.className + (e.textContent || "").slice(0, 400))) { e.style.setProperty("display", "none", "important"); n++; }
    }
    document.documentElement.style.overflow = document.body.style.overflow = "visible";
    return n;
  });
  // pages load pictures on scroll
  for (let y = 0; y < 2400; y += 500) { await p.mouse.wheel(0, 500); await p.waitForTimeout(250); }
  // smooth scrolling left the fixed header 140 px too low
  await p.evaluate(() => { document.documentElement.style.scrollBehavior = "auto"; window.scrollTo({ top: 0, behavior: "instant" }); });
  await p.waitForFunction(() => window.scrollY === 0, null, { timeout: 4000 }).catch(() => {});
  await p.waitForTimeout(900);
  await p.evaluate(() => { for (const e of document.querySelectorAll("body *")) if (getComputedStyle(e).position === "fixed") { const r = e.getBoundingClientRect(); e.style.setProperty("position", "absolute", "important"); e.style.setProperty("top", `${Math.max(0, r.top)}px`, "important"); } });
  const h = await p.evaluate(() => document.documentElement.scrollHeight);
  await p.screenshot({ path: out, clip: { x: 0, y: 0, width: 520, height: Math.min(h, 2000) }, fullPage: true });
  console.log(JSON.stringify({ ok: true, title: await p.title(), url: p.url(), height: h, hidden: left, text: (await p.evaluate(() => document.body.innerText)).slice(0, 600) }));
} catch (e) {
  console.log(JSON.stringify({ ok: false, error: String(e).slice(0, 300) }));
} finally { await b.close(); }
