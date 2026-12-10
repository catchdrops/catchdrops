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
    # 4. Sitemap, robots, accueil
    sm = open(os.path.join(ROOT, "dist", "sitemap.xml"), encoding="utf-8").read()
    assert sm.count("<url>") == len(farms) + 1 and "<loc>%s</loc>" % site in sm and all("<loc>%s%s/</loc>" % (site, p["id"]) in sm for p in farms)
    rb = open(os.path.join(ROOT, "dist", "robots.txt"), encoding="utf-8").read()
    assert "Sitemap: %ssitemap.xml" % site in rb and "Disallow: /\n" not in rb
    idx = open(os.path.join(ROOT, "dist", "index.html"), encoding="utf-8").read()
    assert 'property="og:image" content="%sog.png"' % site in idx and 'property="og:title"' in idx and "__FICHE_INDEX__" not in idx
    assert len(re.findall(r'<nav class="fidx"[^>]*>(.*?)</nav>', idx, re.S)[0].split("</a>")) - 1 == len(farms)
    assert "const SITEURL = " in idx and "cloud.umami.is" not in idx  # mesure d'audience désactivée par défaut
    # 5. Mesure d'audience : ajoutée seulement avec un identifiant valide, limitée au vrai domaine
    c = json.loads(cfg0)
    c["analytics"] = {"umami_website_id": "4f1c2b9e-8a7d-4c3b-9e2f-1a2b3c4d5e6f"}
    open(CFG, "w", encoding="utf-8").write(json.dumps(c))
    subprocess.check_call(BUILD)
    idx = open(os.path.join(ROOT, "dist", "index.html"), encoding="utf-8").read()
    tag = '<script defer src="https://cloud.umami.is/script.js" data-website-id="4f1c2b9e-8a7d-4c3b-9e2f-1a2b3c4d5e6f" data-domains="%s" data-do-not-track="true"></script>' % c["domain"]
    assert tag in idx and idx.index(tag) < idx.index("</head>")
    assert tag in open(os.path.join(ROOT, "dist", farms[0]["id"], "index.html"), encoding="utf-8").read()
    c["analytics"] = {"umami_website_id": "pas-un-identifiant"}
    open(CFG, "w", encoding="utf-8").write(json.dumps(c))
    assert subprocess.call(BUILD, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0
finally:
    open(CFG, "w", encoding="utf-8").write(cfg0)
    subprocess.call(BUILD, stdout=subprocess.DEVNULL)
print("Pages, aperçus, sitemap et mesure d'audience : OK")
