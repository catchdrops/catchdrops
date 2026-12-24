"""Pages des fiches, aperçus, sitemap et mesure d'audience. Attention : modifie config.json, à lancer sur une copie du dépôt."""
import json, os, re, subprocess, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from common import load
import seo

BUILD = [sys.executable, os.path.join(ROOT, "scripts", "build.py")]
CFG = os.path.join(ROOT, "config.json")
cfg0 = open(CFG, encoding="utf-8").read()
FR_WORDS = re.compile(r"\b(les|des|pour|avec|dans|une|sont|leur|selon|toutes?|jusqu|réclamer|échéance|programme|projet|frais|levée|à)\b", re.I)


def text_of(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


try:
    subprocess.check_call(BUILD)
    farms = seo.pages_of(load("farms", []))
    assert len(farms) >= 20
    site = json.loads(cfg0)["site_url"].rstrip("/") + "/"
    # 1. Une page par fiche, en anglais, avec les balises de partage
    for p in farms:
        h = open(os.path.join(ROOT, "dist", p["id"], "index.html"), encoding="utf-8").read()
        assert '<html lang="en">' in h and '<link rel="canonical" href="%s%s/">' % (site, p["id"]) in h, p["id"]
        assert 'property="og:image" content="%sog/%s.png"' % (site, p["id"]) in h and 'name="twitter:card" content="summary_large_image"' in h, p["id"]
        assert 'name="twitter:site" content="@' in h and "<title>" in h and 'name="description"' in h
        assert 'href="../#%s"' % p["id"] in h  # lien vers la fiche interactive
        txt = text_of(h)
        names = " ".join([p["n"]] + [l[0] for l in p.get("links", [])])
        leftovers = [m.group(0) for m in FR_WORDS.finditer(txt) if m.group(0) not in names]
        assert not leftovers, (p["id"], leftovers[:5], txt[:300])
        assert os.path.getsize(os.path.join(ROOT, "dist", "og", p["id"] + ".png")) > 5000
    # 2. Parrainage : seulement s'il passe le garde-fou, toujours signalé et en rel="sponsored"
    refs = load("refs", {})
    for p in farms:
        h = open(os.path.join(ROOT, "dist", p["id"], "index.html"), encoding="utf-8").read()
        r = refs.get(p["id"])
        if r and seo.ref_ok(p, r):
            assert 'rel="sponsored noopener"' in h and "Referral link" in h and "may earn a reward" in h, p["id"]
        else:
            assert 'rel="sponsored' not in h, p["id"]
    # 3. Image d'aperçu au bon format
    from PIL import Image
    assert Image.open(os.path.join(ROOT, "dist", "og.png")).size == (1200, 630)
    assert Image.open(os.path.join(ROOT, "dist", "og", farms[0]["id"] + ".png")).size == (1200, 630)
    # Icône du site : de vrais fichiers, que Google sait lire (ni data:, ni SVG), sur l'accueil, les pages et la page 404
    ico = Image.open(os.path.join(ROOT, "dist", "favicon.ico"))
    assert ico.format == "ICO" and ico.ico.sizes() == {(16, 16), (32, 32), (48, 48)}, ico.ico.sizes()
    assert ico.ico.getimage((48, 48)).convert("RGBA").getpixel((24, 24)) == (6, 7, 11, 255)  # la goutte sombre, au centre
    assert Image.open(os.path.join(ROOT, "dist", "icon-192.png")).size == (192, 192)
    assert Image.open(os.path.join(ROOT, "dist", "apple-touch-icon.png")).size == (180, 180)
    for f, pre in (("index.html", ""), (farms[0]["id"] + "/index.html", "../"), ("404.html", "/")):
        h = open(os.path.join(ROOT, "dist", f), encoding="utf-8").read()
        assert 'rel="icon" href="data:' not in h and '<link rel="icon" href="%sfavicon.ico"' % pre in h and 'href="%sapple-touch-icon.png"' % pre in h, f
    # 4. Sitemap, robots, accueil
    sm = open(os.path.join(ROOT, "dist", "sitemap.xml"), encoding="utf-8").read()
    import i18n
    tm = i18n.load_tm(os.path.join(ROOT, "i18n", "en.json"))
    hubs = [h for h, _ in seo.HUBS] + [c[0] for c in seo.cats({"farms": farms, "t": lambda x: i18n.tr_value(x, tm) if x else x})]
    assert "perp-dex-airdrops" in hubs
    assert "<loc>%s</loc>" % site in sm and all("<loc>%s%s/</loc>" % (site, u) in sm for u in [p["id"] for p in farms] + hubs)
    extra = [s for s, _ in seo.EXTRA]  # pages de fond : airdrops passés, méthode
    assert all("<loc>%s%s/</loc>" % (site, s) in sm for s in extra) and "/404" not in sm
    assert sm.count("<url>") == len(farms) + len(hubs) + len(extra) + 1
    month = __import__("datetime").datetime.now().strftime("%B %Y")
    for h in hubs + extra:  # pages thématiques et pages de fond : en anglais, reliées aux fiches
        page = open(os.path.join(ROOT, "dist", h, "index.html"), encoding="utf-8").read()
        assert '<link rel="canonical" href="%s%s/">' % (site, h) in page and "BreadcrumbList" in page, h
        txt = text_of(page)
        leftovers = [m.group(0) for m in FR_WORDS.finditer(txt)]
        assert not leftovers, (h, leftovers[:5])
    # articles : mêmes adresses et mêmes noms dans seo.EXTRA et articles.ARTICLES, titres courts, données « Article », sources, image d'aperçu
    import articles
    assert [(a["slug"], a["nav"]) for a in articles.ARTICLES] == [x for x in seo.EXTRA if x[0] not in ("past-airdrops", "methodology")]
    for a in articles.ARTICLES:
        page = open(os.path.join(ROOT, "dist", a["slug"], "index.html"), encoding="utf-8").read()
        assert len(a["title"]) <= 60 and 70 <= len(a["desc"]) <= 160 and '"@type": "Article"' in page and a["updated"] in page and "%s" not in text_of(page), a["slug"]
        assert all(u in page for _, u in a["src"]) and Image.open(os.path.join(ROOT, "dist", "og", a["slug"] + ".png")).size == (1200, 630)
    assert "What a point ended up being worth" in open(os.path.join(ROOT, "dist", "perp-dex-airdrops", "index.html"), encoding="utf-8").read()
    air = open(os.path.join(ROOT, "dist", "airdrops", "index.html"), encoding="utf-8").read()
    assert all('href="../%s/"' % p["id"] in air for p in farms)
    assert os.path.exists(os.path.join(ROOT, "dist", "llms.txt")) and "## Airdrop guides" in open(os.path.join(ROOT, "dist", "llms.txt"), encoding="utf-8").read()
    assert Image.open(os.path.join(ROOT, "dist", "logo.png")).size == (512, 512)
    rb = open(os.path.join(ROOT, "dist", "robots.txt"), encoding="utf-8").read()
    assert "Sitemap: %ssitemap.xml" % site in rb and "Disallow: /\n" not in rb
    idx = open(os.path.join(ROOT, "dist", "index.html"), encoding="utf-8").read()
    assert 'property="og:image" content="%sog.png"' % site in idx and 'property="og:title"' in idx and "__FICHE_INDEX__" not in idx
    fidx = re.findall(r'<nav class="fidx"[^>]*>(.*?)</nav>', idx, re.S)[0]
    assert len(fidx.split("</a>")) - 1 == len(farms) + len(hubs) + len(extra) + 1 and "privacy/" in fidx and 'href="airdrops/"' in fidx
    assert 'href="methodology/"' in fidx and 'href="past-airdrops/"' in fidx
    # polices servies par le site (plus de Google Fonts) ; page 404 jamais référencée, avec des adresses absolues
    assert "fonts.googleapis.com" not in idx and os.path.getsize(os.path.join(ROOT, "dist", "fonts", "geist-latin.woff2")) > 10000
    nf = open(os.path.join(ROOT, "dist", "404.html"), encoding="utf-8").read()
    assert 'content="noindex"' in nf and 'rel="canonical"' not in nf and 'href="../' not in nf and 'href="/airdrops/"' in nf
    assert re.search(r"<title>Crypto Airdrops [A-Z][a-z]+ \d{4}: ", idx) and '"@type": "WebSite"' in idx and '"@type": "Organization"' in idx
    # IndexNow : clé publiée, toutes les adresses au premier passage, aucune au second (rien n'a changé)
    key = json.loads(cfg0).get("indexnow_key")
    assert key and open(os.path.join(ROOT, "dist", key + ".txt"), encoding="utf-8").read() == key
    st = os.path.join(ROOT, "data", "indexnow.json")
    if os.path.exists(st):
        os.remove(st)
    run = lambda: subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "indexnow.py")], capture_output=True, text=True, check=True).stdout.strip()
    out = run()
    payload = json.loads(out.split("payload=", 1)[1])
    assert payload["key"] == key and payload["keyLocation"] == site + key + ".txt" and site in payload["urlList"] and len(payload["urlList"]) == sm.count("<url>")
    assert run() == "payload="
    # sitemap : la date d'une page ne bouge que si son contenu change
    sg = json.load(open(st, encoding="utf-8"))
    u = site + "methodology/"
    sg[u][1] = "2026-12-18"
    sg[site + "privacy-old/"] = "ancien format"
    open(st, "w", encoding="utf-8").write(json.dumps(sg))
    subprocess.check_call(BUILD, stdout=subprocess.DEVNULL)
    sm2 = open(os.path.join(ROOT, "dist", "sitemap.xml"), encoding="utf-8").read()
    assert "<loc>%s</loc><lastmod>2026-12-18</lastmod>" % u in sm2
    sg[u][0] = "autre empreinte"
    open(st, "w", encoding="utf-8").write(json.dumps(sg))
    subprocess.check_call(BUILD, stdout=subprocess.DEVNULL)
    assert "<loc>%s</loc><lastmod>2026-12-18</lastmod>" % u not in open(os.path.join(ROOT, "dist", "sitemap.xml"), encoding="utf-8").read()
    assert u in json.loads(run().split("payload=", 1)[1])["urlList"]
    assert "const SITEURL = " in idx
    assert ("cloud.umami.is" in idx) == bool((json.loads(cfg0).get("analytics") or {}).get("umami_website_id"))  # script seulement si configuré
    # 5. Mesure d'audience : ajoutée seulement avec un identifiant valide, limitée au vrai domaine
    c = json.loads(cfg0)
    c["analytics"] = {"umami_website_id": "4f1c2b9e-8a7d-4c3b-9e2f-1a2b3c4d5e6f"}
    c["site_verification"] = {"google": "abcDEF123_-xyz", "bing": ""}
    open(CFG, "w", encoding="utf-8").write(json.dumps(c))
    subprocess.check_call(BUILD)
    idx = open(os.path.join(ROOT, "dist", "index.html"), encoding="utf-8").read()
    tag = '<script defer src="https://cloud.umami.is/script.js" data-website-id="4f1c2b9e-8a7d-4c3b-9e2f-1a2b3c4d5e6f" data-domains="%s" data-do-not-track="true"></script>' % c["domain"]
    assert tag in idx and idx.index(tag) < idx.index("</head>")
    assert '<meta name="google-site-verification" content="abcDEF123_-xyz">' in idx and "msvalidate.01" not in idx
    assert tag in open(os.path.join(ROOT, "dist", farms[0]["id"], "index.html"), encoding="utf-8").read()
    c["analytics"] = {"umami_website_id": "pas-un-identifiant"}
    open(CFG, "w", encoding="utf-8").write(json.dumps(c))
    assert subprocess.call(BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0
finally:
    open(CFG, "w", encoding="utf-8").write(cfg0)
    subprocess.call(BUILD, stdout=subprocess.DEVNULL)
print("Pages, aperçus, sitemap et mesure d'audience : OK")
