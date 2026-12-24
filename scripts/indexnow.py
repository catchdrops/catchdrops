#!/usr/bin/env python3
"""IndexNow : signale à Bing et aux moteurs qui partagent ce protocole (Yandex, Seznam, Naver…) les pages dont le
contenu a changé, pour qu'elles soient réindexées vite. Google ne l'utilise pas : pour lui, c'est le sitemap.

Lancé par le robot juste après build.py. Compare build/signatures.json (écrit par build.py : {adresse: [empreinte, date du dernier
changement]}, sans les cours ni les heures) avec data/indexnow.json, met data/indexnow.json à jour et écrit sur la sortie standard la ligne
« payload=<json> », lue par l'étape qui envoie la liste après le déploiement. Sans clé indexnow_key dans config.json,
ou sans page modifiée, la ligne est vide et rien n'est envoyé."""
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import config, load, path, save  # noqa: E402


def main():
    cfg = config()
    key = str(cfg.get("indexnow_key") or "").strip()
    with open(path("build", "signatures.json"), encoding="utf-8") as f:
        sigs = json.load(f)
    old = load("indexnow", {}) or {}
    mark = lambda v: v[0] if isinstance(v, list) and v else v  # ancien format : l'empreinte seule
    changed = sorted(u for u, sig in sigs.items() if mark(old.get(u)) != mark(sig))
    if sigs != old:
        save("indexnow", dict(sorted(sigs.items())))
    site = cfg.get("site_url", "").rstrip("/") + "/"
    if not re.fullmatch(r"[A-Za-z0-9-]{8,128}", key) or not changed:
        print("IndexNow : rien à signaler" if key else "IndexNow : pas de clé dans config.json", file=sys.stderr)
        print("payload=")
        return
    payload = {"host": urllib.parse.urlparse(site).hostname, "key": key, "keyLocation": site + key + ".txt", "urlList": changed[:10000]}
    print("IndexNow : %d adresse(s) à signaler" % len(changed), file=sys.stderr)
    print("payload=" + json.dumps(payload, separators=(",", ":")))


if __name__ == "__main__":
    main()
