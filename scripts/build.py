#!/usr/bin/env python3
"""Assemble le site à partir de site/template.html, data/*.json et site/logos/*.webp.
Le site est rédigé en français ; la version anglaise est produite avec la mémoire de traduction i18n/en.json.
  dist/index.html     version anglaise (par défaut)
  dist/fr/index.html  version française"""
import base64
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n  # noqa: E402
from common import CONSTS, OBJ_DEFAULT, config, load, path  # noqa: E402

LANGS = [("en", ""), ("fr", "fr/")]  # langue, dossier dans dist/ ; la première est la langue par défaut


def js(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def alternates(site_url):
    """Balises hreflang pour les moteurs de recherche (URL absolues, d'après config.json)."""
    if not site_url:
        return ""
    base = site_url.rstrip("/") + "/"
    tags = ['<link rel="alternate" hreflang="%s" href="%s%s">' % (code, base, sub) for code, sub in LANGS]
    tags.append('<link rel="alternate" hreflang="x-default" href="%s">' % base)
    return "\n".join(tags) + "\n"


def assemble():
    tpl = open(path("site", "template.html"), encoding="utf-8").read()
    assert tpl.count("/*__MIM_DATA__*/") == 1 and tpl.count("/*__MIM_LOGOS__*/") == 1, "template invalide"
    data = "".join("const %s = %s;\n" % (c, js(load(n, {} if n in OBJ_DEFAULT else []))) for c, n in CONSTS)
    keys, css = [], []
    for f in sorted(glob.glob(path("site", "logos", "*.webp"))):
        k = os.path.basename(f)[:-5]
        keys.append(k)
        css.append(".lg-%s{background-image:url(data:image/webp;base64,%s)}" % (k, base64.b64encode(open(f, "rb").read()).decode()))
    data += "const LOGOK = new Set(%s);\nconst LOGOAL = {ecosysteme: \"hyperliquid\"};\n" % json.dumps(keys)
    html = tpl.replace("/*__MIM_LOGOS__*/\n", "\n".join(css) + "\n").replace("/*__MIM_DATA__*/\n", data)
    return html, len(keys)


def main():
    cfg = config()
    fr, nlogos = assemble()
    alt = alternates(cfg.get("site_url", ""))
    if alt:
        fr = fr.replace("</title>\n", "</title>\n" + alt, 1)
    tm = i18n.load_tm(path("i18n", "en.json"))
    pages = {"fr": fr, "en": i18n.tr_page(fr, tm, lang="en")}
    for code, sub in LANGS:
        os.makedirs(path("dist", sub), exist_ok=True)
        open(path("dist", sub, "index.html"), "w", encoding="utf-8").write(pages[code])
    dom = cfg.get("domain", "")
    if dom:
        open(path("dist", "CNAME"), "w").write(dom + "\n")
    miss = i18n.missing(fr, tm, keep=i18n.load_keep(path("i18n", "en.json")), names=i18n.data_names())
    print("dist/index.html (en) et dist/fr/index.html :", len(pages["en"]), "caractères,", nlogos, "logos,",
          len(miss), "texte(s) sans traduction anglaise" + (" (python scripts/i18n.py missing)" if miss else ""))


if __name__ == "__main__":
    main()
