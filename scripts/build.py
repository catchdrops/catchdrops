#!/usr/bin/env python3
"""Assemble le site à partir de site/template.html, data/*.json et site/logos/*.webp.
Le site est rédigé en français ; il est publié en anglais uniquement, traduit avec la mémoire i18n/en.json.
  dist/index.html       le site (anglais)
  dist/fr/index.html    redirection vers l'accueil (ancienne adresse de la version française)
  build/source-fr.html  source française, non publiée (contrôle : python scripts/i18n.py missing)"""
import argparse
import base64
import glob
import html as htmllib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n  # noqa: E402
from common import CONSTS, LOGO_ALIASES, OBJ_DEFAULT, config, load, path  # noqa: E402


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
    data += "const LOGOK = new Set(%s);\nconst LOGOAL = %s;\n" % (json.dumps(keys), json.dumps(LOGO_ALIASES))
    html = tpl.replace("/*__MIM_LOGOS__*/\n", "\n".join(css) + "\n").replace("/*__MIM_DATA__*/\n", data)
    return html, len(keys)


def main():
    ap = argparse.ArgumentParser(description="Construit dist/ à partir du template et des données.")
    ap.add_argument("--preview", action="store_true", help="garde la section Pro, pour l'aperçu privé seulement (jamais publié)")
    a = ap.parse_args()
    cfg = config()
    fr, nlogos = assemble()
    pro = a.preview or cfg.get("features", {}).get("pro", False)
    if not pro:
        fr = strip_pro(fr)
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
    print("dist/index.html (anglais%s) :" % (", avec la section Pro" if pro else ""), len(en), "caractères,", nlogos, "logos,",
          len(miss), "texte(s) sans traduction anglaise" + (" (python scripts/i18n.py missing)" if miss else ""))


if __name__ == "__main__":
    main()
