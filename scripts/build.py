#!/usr/bin/env python3
"""Assemble le site à partir de site/template.html, data/*.json et site/logos/*.webp.
Le site est rédigé en français ; il est publié en anglais uniquement, traduit avec la mémoire i18n/en.json.
  dist/index.html       le site (anglais)
  dist/<id>/index.html  une page par fiche, avec son image d'aperçu dist/og/<id>.png (voir seo.py)
  dist/sitemap.xml, dist/robots.txt, dist/og.png
  dist/fonts/           polices servies par le site (voir fonts.py)
  dist/fr/index.html    redirection vers l'accueil (ancienne adresse de la version française)
  build/source-fr.html  source française, non publiée (contrôle : python scripts/i18n.py missing)
Mesure d'audience : config.json → analytics.umami_website_id (vide = aucun script ajouté)."""
import argparse
import base64
import glob
import html as htmllib
import json
import os
import re
import datetime
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fonts  # noqa: E402
import i18n  # noqa: E402
import seo  # noqa: E402
from common import CONSTS, LOGO_ALIASES, OBJ_DEFAULT, config, is_over, load, path  # noqa: E402


PRO_RE = re.compile(r"<!--PRO:START-->.*?<!--PRO:END-->|/\*PRO:START\*/.*?/\*PRO:END\*/", re.S)


def strip_pro(html):
    """Retire la section Pro (abonnement pas encore ouvert) : elle n'existe que dans l'aperçu privé (--preview)."""
    assert html.count("PRO:START") == html.count("PRO:END"), "balises PRO déséquilibrées"
    out = PRO_RE.sub("", html)
    assert "PRO:START" not in out and "PRO:END" not in out
    return out


def js(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def canonical(site_url):
    """Adresse de référence pour les moteurs de recherche (URL absolue, d'après config.json)."""
    if not site_url:
        return ""
    return '<link rel="canonical" href="%s">\n' % htmllib.escape(site_url.rstrip("/") + "/", quote=True)


UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def analytics_tag(cfg):
    """Script Umami (sans cookie), seulement si config.json → analytics.umami_website_id est rempli.
    data-domains : rien n'est compté ailleurs que sur le vrai domaine (aperçus, tests) ; data-do-not-track : respecte « Do Not Track »."""
    a = cfg.get("analytics") or {}
    wid = str(a.get("umami_website_id") or "").strip()
    if not wid:
        return ""
    if not UUID.match(wid):
        raise SystemExit("config.json : analytics.umami_website_id doit être l'identifiant du site dans Umami (format UUID)")
    src = str(a.get("umami_script") or "https://cloud.umami.is/script.js").strip()
    if not src.startswith("https://"):
        raise SystemExit("config.json : analytics.umami_script doit être une adresse en https")
    dom = cfg.get("domain", "")
    return '<script defer src="%s" data-website-id="%s"%s data-do-not-track="true"></script>\n' % (
        htmllib.escape(src, quote=True), wid.lower(), (' data-domains="%s"' % htmllib.escape(dom, quote=True)) if dom else "")


def favicon_of(page):
    m = re.search(r'<link rel="icon" href="(data:image/svg\+xml,[^"]+)">', page)
    return (m.group(1), urllib.parse.unquote(m.group(1).split(",", 1)[1])) if m else ("", "")


def redirect_page(cfg):
    """Petite page qui renvoie l'ancienne adresse /fr/ vers l'accueil."""
    name = htmllib.escape(cfg.get("site_name", "catchdrops"))
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>%s</title>\n'
            '<meta name="robots" content="noindex">\n%s'
            '<meta http-equiv="refresh" content="0; url=../">\n'
            '<script>location.replace("../" + location.hash)</script>\n'
            '</head>\n<body><p><a href="../">%s</a></p></body>\n</html>\n') % (name, canonical(cfg.get("site_url", "")), name)


def assemble(site_url="", inline_logos=False):
    """inline_logos : logos intégrés en base64 (aperçu privé, une seule page) ; sinon fichiers dist/logos/ chargés à part (page plus légère, mise en cache)."""
    tpl = open(path("site", "template.html"), encoding="utf-8").read()
    assert tpl.count("/*__MIM_DATA__*/") == 1 and tpl.count("/*__MIM_LOGOS__*/") == 1, "template invalide"
    data = "".join("const %s = %s;\n" % (c, js(load(n, {} if n in OBJ_DEFAULT else []))) for c, n in CONSTS)
    keys, css = [], []
    for f in sorted(glob.glob(path("site", "logos", "*.webp"))):
        k = os.path.basename(f)[:-5]
        keys.append(k)
        if inline_logos:
            css.append(".lg-%s{background-image:url(data:image/webp;base64,%s)}" % (k, base64.b64encode(open(f, "rb").read()).decode()))
        else:
            os.makedirs(path("dist", "logos"), exist_ok=True)
            with open(f, "rb") as src, open(path("dist", "logos", k + ".webp"), "wb") as dst:
                dst.write(src.read())
            css.append(".lg-%s{background-image:url(logos/%s.webp)}" % (k, k))
    data += "const LOGOK = new Set(%s);\nconst LOGOAL = %s;\nconst LOGODIR = %s;\n" % (json.dumps(keys), json.dumps(LOGO_ALIASES), js("" if inline_logos else "logos/"))
    data += "const OVER = new Set(%s);\n" % js([p["id"] for p in load("farms", []) if is_over(p)])  # programmes dont le farming est fini
    data += "const SITEURL = %s;\n" % js(site_url.rstrip("/") + "/" if site_url else "")
    html = tpl.replace("/*__MIM_LOGOS__*/\n", "\n".join(css) + "\n").replace("/*__MIM_DATA__*/\n", data)
    return html, len(keys)


def main():
    ap = argparse.ArgumentParser(description="Construit dist/ à partir du template et des données.")
    ap.add_argument("--preview", action="store_true", help="garde la section Pro, pour l'aperçu privé seulement (jamais publié)")
    a = ap.parse_args()
    cfg = config()
    fr, nlogos = assemble(cfg.get("site_url", ""), inline_logos=a.preview)
    pro = a.preview or cfg.get("features", {}).get("pro", False)
    if not pro:
        fr = strip_pro(fr)
    can = canonical(cfg.get("site_url", ""))
    if can:
        fr = fr.replace("</title>\n", "</title>\n" + can, 1)
    tm = i18n.load_tm(path("i18n", "en.json"))
    en = i18n.tr_page(fr, tm, lang="en")
    # Partage et référencement : titre et description de l'accueil (mois à jour), données structurées, validation des outils
    # pour webmasters, aperçu X / messageries, mesure d'audience, liens vers les pages des fiches et les pages thématiques
    t = lambda s: i18n.tr_value(s, tm) if isinstance(s, str) and s else s
    site = cfg.get("site_url", "").rstrip("/") + "/"
    meta = load("meta", {}) or {}
    now = seo.parse_ts(meta.get("updatedAt")) or datetime.datetime.now(datetime.timezone.utc)
    h_title, h_desc, h_ld = seo.home_meta(seo.pages_of(load("farms", [])), cfg, now)
    en = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % htmllib.escape(h_title), en, count=1, flags=re.S)
    en = re.sub(r'<meta name="description" content="[^"]*">', lambda m: '<meta name="description" content="%s">' % htmllib.escape(h_desc, quote=True), en, count=1)
    ver = cfg.get("site_verification") or {}
    vtags = "".join('<meta name="%s" content="%s">\n' % (n, htmllib.escape(str(ver[k]).strip(), quote=True))
                    for k, n in (("google", "google-site-verification"), ("bing", "msvalidate.01")) if str(ver.get(k) or "").strip())
    en = en.replace("</head>", vtags + h_ld + "</head>", 1)
    mt = re.search(r"<title>(.*?)</title>", en, re.S)
    md = re.search(r'<meta name="description" content="([^"]*)">', en)
    tags = seo.meta_tags(htmllib.unescape(mt.group(1)) if mt else cfg.get("site_name", ""), htmllib.unescape(md.group(1)) if md else "",
                         site, site + "og.png", cfg)
    en = en.replace(can, can + tags, 1) if can else en.replace("</title>\n", "</title>\n" + tags, 1)
    ana = analytics_tag(cfg)
    if ana:
        en = en.replace("</head>", ana + "</head>", 1)
    en = en.replace("<!--__FICHE_INDEX__-->", seo.fiche_index(load("farms", []), t), 1)
    en = en.replace("<!--__NEWSLETTER__-->", seo.newsletter_html(cfg, "home"), 1)
    assert en.count("<!--__FONTS__-->") == 1, "template invalide : emplacement des polices"
    en = en.replace("<!--__FONTS__-->", fonts.head(inline=a.preview), 1)  # aperçu privé : polices intégrées à la page
    fav, fav_svg = favicon_of(fr)
    if fav and not a.preview:  # site public : l'icône vient de fichiers (Google ne lit pas celle du template) ; l'aperçu privé tient en une seule page
        en = en.replace('<link rel="icon" href="%s">\n' % fav, seo.icon_tags("", fav), 1)
    os.makedirs(path("dist", "fr"), exist_ok=True)
    open(path("dist", "index.html"), "w", encoding="utf-8").write(en)
    open(path("dist", "fr", "index.html"), "w", encoding="utf-8").write(redirect_page(cfg))
    os.makedirs(path("build"), exist_ok=True)
    open(path("build", "source-fr.html"), "w", encoding="utf-8").write(fr)
    dom = cfg.get("domain", "")
    if dom:
        open(path("dist", "CNAME"), "w").write(dom + "\n")
    npages, imgs, sigs = seo.build(cfg, tm, path("dist"), analytics=ana, favicon=fav, favicon_svg=fav_svg)
    fonts.copy(path("dist"))
    import newsletter
    newsletter.build(cfg, tm, path("dist"))  # dist/newsletter/ : la lettre du lundi, prête pour Brevo
    key = str(cfg.get("indexnow_key") or "").strip()
    if re.fullmatch(r"[A-Za-z0-9-]{8,128}", key):  # clé IndexNow : publique par nature, publiée à la racine du site
        open(path("dist", key + ".txt"), "w", encoding="utf-8").write(key)
    os.makedirs(path("build"), exist_ok=True)
    json.dump(sigs, open(path("build", "signatures.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    miss = i18n.missing(fr, tm, keep=i18n.load_keep(path("i18n", "en.json")), names=i18n.data_names())
    print("dist/index.html (anglais%s) :" % (", avec la section Pro" if pro else ""), len(en), "caractères,", nlogos, "logos,",
          len(miss), "texte(s) sans traduction anglaise" + (" (python scripts/i18n.py missing)" if miss else ""))
    print("Pages des fiches :", npages, "· images d'aperçu :", "oui" if imgs else "non (Pillow absent)",
          "· mesure d'audience :", "activée" if ana else "non configurée")


if __name__ == "__main__":
    main()
