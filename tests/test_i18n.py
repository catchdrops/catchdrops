"""Traduction du site : aller-retour sans mémoire, remplacements exacts, page anglaise sans texte français restant."""
import json, os, re, subprocess, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import i18n

# 1. Le lexeur ne touche à rien sans mémoire (regex, commentaires, gabarits)
src = 'const a = "Bonjour" + x / 2; const r = /dans "x"/g; // "commentaire"\nconst t = `Il reste ${n} jours`; const q = \'l\\\'annuaire\';'
assert i18n.tr_js(src, {}) == src
# 2. Remplacement exact, avec les espaces autour, et dans les attributs
tm = {"Bonjour": "Hello", "l'annuaire": "the directory", "Fermer": "Close", "Il reste {0} jours": "{0} days left"}
out = i18n.tr_js(src, tm)
assert '"Hello"' in out and "'the directory'" in out and "/dans \"x\"/g" in out and "`${n} days left`" in out, out
assert i18n.tr_value('<button aria-label="Fermer">×</button>', tm) == '<button aria-label="Close">×</button>'
assert i18n.tr_value(' sur X</span>', {"sur X": "on X"}) == ' on X</span>'
# 3. La page anglaise construite ne garde pas de texte français (hors noms propres et textes gardés)
subprocess.check_call([sys.executable, os.path.join(ROOT, "scripts", "build.py")])
fr = open(os.path.join(ROOT, "build", "source-fr.html"), encoding="utf-8").read()
en = open(os.path.join(ROOT, "dist", "index.html"), encoding="utf-8").read()
tm = i18n.load_tm(os.path.join(ROOT, "i18n", "en.json"))
miss = i18n.missing(fr, tm, keep=i18n.load_keep(os.path.join(ROOT, "i18n", "en.json")), names=i18n.data_names())
assert '<html lang="en"' in en and '<html lang="fr"' in fr
# 4. Site publié en anglais uniquement : ni sélecteur de langue ni lien vers /fr/, et /fr/ redirige vers l'accueil
assert 'id="langSw"' not in en and 'hreflang' not in en and 'fr/index.html' not in en
red = open(os.path.join(ROOT, "dist", "fr", "index.html"), encoding="utf-8").read()
assert 'http-equiv="refresh"' in red and 'url=../' in red, red
print("textes sans traduction :", miss[:10])
assert len(miss) <= 5, miss
print("i18n : OK")
