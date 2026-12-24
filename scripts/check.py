#!/usr/bin/env python3
"""Garde-fou avant publication : syntaxe JS (node) puis test du site dans un vrai navigateur (Playwright, si installé)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import config, load, missing_logos, path  # noqa: E402


def check_data():
    """Refuse de publier des données incohérentes (champ manquant, chiffre invalide)."""
    errs = []
    for p in load("farms", []):
        for k in ("id", "n", "cat", "ch", "ring", "st", "dueS", "sum", "todo", "risks", "links", "src"):
            if k not in p:
                errs.append("programme %s : champ %s manquant" % (p.get("id", "?"), k))
        if p.get("sub") and (len(p["sub"]) != 5 or not all(isinstance(x, (int, float)) and 0 <= x <= 10 for x in p["sub"])):
            errs.append("programme %s : notes invalides" % p["id"])
    for r in load("db", []):
        if len(r) != 9 or not isinstance(r[3], (int, float)) or r[3] < 0:
            errs.append("annuaire : ligne invalide %s" % r[:2])
    for e in load("events", []):
        if not str(e.get("d", "")).startswith("20"):
            errs.append("événement sans date : %s" % e.get("n"))
    for k, h in load("x_handles", {}).items():
        if not re.fullmatch(r"[A-Za-z0-9_]{1,15}", str(h)):
            errs.append("compte X invalide pour %s : %s" % (k, h))
    for k, items in load("news", {}).items():
        for n in items:
            if not (isinstance(n, dict) and str(n.get("u", "")).startswith("https://x.com/") and n.get("t") and str(n.get("d", "")).startswith("20")):
                errs.append("annonce invalide pour %s" % k)
    if errs:
        sys.exit("Données refusées :\n- " + "\n- ".join(errs[:20]))
    print("Données : OK")


def check_logos():
    """Signale les fiches, testnets et airdrops passés sans logo (le robot les complète à son prochain passage)."""
    miss = missing_logos()
    if miss:
        print("Logos manquants (%d) : %s" % (len(miss), ", ".join("%s %s → site/logos/%s.webp" % (k, n, key) for k, _, n, key in miss)))
    else:
        print("Logos : OK")


def check_pages():
    """Une page par fiche (avec son adresse de référence), le sitemap et robots.txt : sinon les liens partagés sur X mèneraient à une erreur 404."""
    import seo
    farms = seo.pages_of(load("farms", []))
    bad = [p["id"] for p in farms if not os.path.exists(path("dist", p["id"], "index.html"))
           or 'rel="canonical"' not in open(path("dist", p["id"], "index.html"), encoding="utf-8").read()]
    if bad:
        sys.exit("Pages de fiches manquantes ou incomplètes : " + ", ".join(bad))
    for f in ("sitemap.xml", "robots.txt"):
        if not os.path.exists(path("dist", f)):
            sys.exit("dist/%s manquant" % f)
    sm = open(path("dist", "sitemap.xml"), encoding="utf-8").read()
    site = config().get("site_url", "").rstrip("/") + "/"
    hubs = [h for h, _ in seo.HUBS]
    miss = [u for u in [p["id"] for p in farms] + hubs if "<loc>%s%s/</loc>" % (site, u) not in sm or not os.path.exists(path("dist", u, "index.html"))]
    if miss:
        sys.exit("Pages absentes du site ou du sitemap : " + ", ".join(miss))
    home = open(path("dist", "index.html"), encoding="utf-8").read()
    lost = [f for f in re.findall(r'<link rel="(?:icon|apple-touch-icon)"[^>]* href="([^":]+)"', home) if not os.path.exists(path("dist", f))]
    if lost:
        sys.exit("Icônes du site manquantes : " + ", ".join(lost))
    imgs = sum(os.path.exists(path("dist", "og", p["id"] + ".png")) for p in farms)
    print("Pages des fiches : OK (%d pages, %d images d'aperçu, %d adresses dans le sitemap)" % (len(farms), imgs, sm.count("<url>")))


def main():
    check_data()
    check_logos()
    check_pages()
    pages = [path("dist", "index.html")]
    red = path("dist", "fr", "index.html")
    if os.path.exists(red) and 'http-equiv="refresh"' not in open(red, encoding="utf-8").read():
        sys.exit("dist/fr/index.html devrait rediriger vers l'accueil")
    for pg_path in pages:
        html = open(pg_path, encoding="utf-8").read()
        s, e = html.index("<script>\n{"), html.rindex("</script>")
        if shutil.which("node"):
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
                f.write(html[s + 8:e])
            r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
            os.unlink(f.name)
            if r.returncode:
                sys.exit("Erreur de syntaxe JS (%s) :\n%s" % (pg_path, r.stderr[-2000:]))
    if shutil.which("node"):
        print("Syntaxe JS : OK")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright absent : test navigateur sauté")
        return
    want = len(load("farms", []))
    with sync_playwright() as p:
        b = p.chromium.launch()
        for pg_path in pages:
            errs = []
            pg = b.new_page(viewport={"width": 1280, "height": 900})
            pg.on("pageerror", lambda ex: errs.append(str(ex)))
            pg.goto("file://" + pg_path, wait_until="load")
            pg.wait_for_timeout(1200)
            cards = pg.evaluate("() => document.querySelectorAll('#cards .pc').length")
            # l'annuaire, « mon espace » et le guide sont construits à leur première ouverture : on les ouvre tous
            count = lambda page, sel: pg.evaluate("([p, s]) => { window.mimRoute(p); return document.querySelectorAll(s).length; }", [page, sel])
            rows = count("annuaire", "#baseTbl tbody tr")
            past, mine, guides = count("archives", "#hTbl tbody tr"), count("espace", "#meList .mrow"), count("guides", "#gdList .gcard")
            pg.close()
            if errs or cards != want or rows < 10 or past < 10 or mine < 1 or guides < 5:
                b.close()
                sys.exit("Test navigateur en échec (%s) : erreurs=%s cartes=%s/%s lignes annuaire=%s archives=%s mon espace=%s guides=%s" % (
                    pg_path, errs[:3], cards, want, rows, past, mine, guides))
        b.close()
    print("Test navigateur : OK (%d programmes, %d lignes d'annuaire affichées)" % (cards, rows))


if __name__ == "__main__":
    main()
