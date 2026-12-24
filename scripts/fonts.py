#!/usr/bin/env python3
"""Polices du site, servies par catchdrops.xyz lui-même (plus de requête vers Google Fonts, qui bloquait l'affichage).
Fichiers woff2 dans site/fonts/ (Geist, Geist Mono et Silkscreen, licence SIL OFL 1.1 : voir site/fonts/OFL-*.txt),
copiés dans dist/fonts/ par build.py. Chaque police est découpée en deux fichiers (latin, latin étendu) :
le navigateur ne télécharge le second que si la page contient un de ses caractères.
Les fichiers latins de Geist et Geist Mono viennent du paquet npm « geist » (1.10.0), réduits avec pyftsubset aux caractères LATIN
et SYMB : sans ces flèches et signes (≈ ≥ → ↗), le navigateur va chercher une autre police pour chacun, ce qui est lent et moins joli."""
import base64
import os

from common import path

LATIN = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,"
         "U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD")
SYMB = "U+2190,U+2192,U+2197,U+2248,U+2264-2265,U+25B2,U+25BC,U+25CF"  # ← → ↗ ≈ ≤ ≥ ▲ ▼ ●
LATIN_EXT = ("U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,"
             "U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF")
# (famille, graisses, fichier, caractères couverts) ; Geist et Geist Mono sont des polices variables (toutes les graisses dans un fichier)
FACES = [("Geist", "100 900", "geist-latin.woff2", LATIN + "," + SYMB), ("Geist", "100 900", "geist-latin-ext.woff2", LATIN_EXT),
         ("Geist Mono", "100 900", "geist-mono-latin.woff2", LATIN + "," + SYMB), ("Geist Mono", "100 900", "geist-mono-latin-ext.woff2", LATIN_EXT),
         ("Silkscreen", "400", "silkscreen-latin.woff2", LATIN), ("Silkscreen", "400", "silkscreen-latin-ext.woff2", LATIN_EXT)]
PRELOAD = ("geist-latin.woff2", "geist-mono-latin.woff2")  # les deux polices du premier écran, demandées dès le début


def head(families=("Geist", "Geist Mono", "Silkscreen"), inline=False):
    """Balises à mettre dans <head> : préchargement et @font-face.
    inline=True (aperçu privé, une seule page sans fichiers à côté) : polices latines intégrées en base64."""
    faces = [f for f in FACES if f[0] in families and (not inline or f[3].startswith(LATIN))]

    def src(fn):
        if not inline:
            return "/fonts/" + fn
        with open(path("site", "fonts", fn), "rb") as fh:
            return "data:font/woff2;base64," + base64.b64encode(fh.read()).decode()

    pre = "" if inline else "".join('<link rel="preload" href="/fonts/%s" as="font" type="font/woff2" crossorigin>\n' % fn
                                    for fn in PRELOAD if any(f[2] == fn for f in faces))
    css = "".join('@font-face{font-family:"%s";font-style:normal;font-weight:%s;font-display:swap;src:url(%s) format("woff2");unicode-range:%s}'
                  % (fam, w, src(fn), rng) for fam, w, fn, rng in faces)
    return pre + "<style>%s</style>\n" % css


def copy(dist):
    """Copie les polices (et leurs licences) dans dist/fonts/."""
    out = os.path.join(dist, "fonts")
    os.makedirs(out, exist_ok=True)
    for fn in sorted(os.listdir(path("site", "fonts"))):
        if fn.endswith((".woff2", ".txt")):
            with open(path("site", "fonts", fn), "rb") as a, open(os.path.join(out, fn), "wb") as b:
                b.write(a.read())
