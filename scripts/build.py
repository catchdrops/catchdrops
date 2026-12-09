#!/usr/bin/env python3
"""Assemble le site à partir de site/template.html, data/*.json et site/logos/*.webp.
Le site est rédigé en français ; il est publié en anglais uniquement, traduit avec la mémoire i18n/en.json.
  dist/index.html       le site (anglais)
  dist/fr/index.html    redirection vers l'accueil (ancienne adresse de la version française)
  build/source-fr.html  source française, non publiée (contrôle : python scripts/i18n.py missing)"""
import base64
import glob
import html as htmllib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n  # noqa: E402
from common import CONSTS, OBJ_DEFAULT, config, load, path  # noqa: E402


def js(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def canonical(site_url):
    """Adresse de référence pour les moteurs de recherche (URL absolue, d'après config.json)."""
    if not site_url:
        return ""
    return '<link rel="canonical" href="%s">\n' % htmllib.escape(site_url.rstrip("/") + "/", quote=True)


def redirect_page(cfg):
    """Petite page qui renvoie l'ancienne adresse /fr/ vers l'accueil."""
    name = htmllib.escape(cfg.get("site_name", "catchdrops"))
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>%s</title>\n'
            '<meta name="robots" content="noindex">\n%s'
            '<meta http-equiv="refresh" content="0; url=../">\n'
            '<script>location.replace("../" + location.hash)</script>\n'
            '</head>\n<body><p><a href="../">%s</a></p></body>\n</html>\n') % (name, canonical(cfg.get("site_url", "")), name)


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
    can = canonical(cfg.get("site_url", ""))
    if can:
        fr = fr.replace("</title>\n", "</title>\n" + can, 1)
    tm = i18n.load_tm(path("i18n", "en.json"))
    en = i18n.tr_page(fr, tm, lang="en")
    os.makedirs(path("dist", "fr"), exist_ok=True)
    open(path("dist", "index.html"), "w", encoding="utf-8").write(en)
    open(path("dist", "fr", "index.html"), "w", encoding="utf-8").write(redirect_page(cfg))
    os.makedirs(path("build"), exist_ok=True)
    open(path("build", "source-fr.html"), "w", encoding="utf-8").write(fr)
    dom = cfg.get("domain", "")
    if dom:
        open(path("dist", "CNAME"), "w").write(dom + "\n")
    miss = i18n.missing(fr, tm, keep=i18n.load_keep(path("i18n", "en.json")), names=i18n.data_names())
    print("dist/index.html (anglais) :", len(en), "caractères,", nlogos, "logos,",
          len(miss), "texte(s) sans traduction anglaise" + (" (python scripts/i18n.py missing)" if miss else ""))


if __name__ == "__main__":
    main()
