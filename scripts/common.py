"""Outils partagés du robot catchdrops."""
import datetime as dt
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONSTS = [("CATS", "cats"), ("CAT_SHORT", "cat_short"), ("RINGS", "rings"), ("FARMS", "farms"), ("EVENTS", "events"), ("TBA", "tba"),
          ("HIST", "hist"), ("B26", "b26"), ("PRESETS", "presets"), ("SAMPLE", "sample"), ("DBROWS", "db"), ("DBNOTE", "db_notes"),
          ("DBLINK", "db_links"), ("CURTVL", "curtvl"), ("REF", "refs"), ("META", "meta"), ("BUZZ", "buzz"),
          ("GRULES", "guide_rules"), ("GCAT", "guide_cats"), ("CLAIMSTEPS", "guide_claim_steps"), ("CLAIMTRAPS", "guide_claim_traps"), ("GUIDES", "guides"),
          ("TESTNETS", "testnets"), ("TNNOTE", "testnets_note"), ("XH", "x_handles"), ("NEWS", "news"), ("MARKET", "market")]
# Données en objet (les autres sont des listes) : valeur par défaut {} si le fichier manque.
OBJ_DEFAULT = ("refs", "buzz", "db_notes", "db_links", "curtvl", "meta", "guides", "guide_cats", "x_handles", "news", "market")

# Logos : le site cherche site/logos/<clé>.webp, où la clé vient du NOM (premier mot, minuscules, sans accents).
LOGO_ALIASES = {"ecosysteme": "hyperliquid"}


def logo_key(name):
    """Même règle que identKey() dans le site : « Ondo Perps » → ondo, « Paradex — XP S3 » → paradex."""
    s = unicodedata.normalize("NFD", str(name).lower())
    s = re.sub(r"[\u0300-\u036f]", "", s)
    s = re.split(r"[\s\u2014(\u00d7]", s)[0]
    s = re.sub(r"[^a-z0-9]", "", s) or "x"
    return LOGO_ALIASES.get(s, s)


def missing_logos():
    """Fiches, testnets et airdrops passés sans logo (ils s'affichent alors avec une icône générée)."""
    have = {f[:-5] for f in os.listdir(path("site", "logos")) if f.endswith(".webp")}
    out = []
    for kind, items in (("fiche", load("farms", [])), ("testnet", load("testnets", [])), ("airdrop passé", load("hist", []))):
        for it in items:
            if logo_key(it.get("n", "")) not in have:
                out.append((kind, it.get("id") or it.get("n"), it.get("n"), logo_key(it.get("n", ""))))
    return out


def path(*p):
    return os.path.join(ROOT, *p)


def dumps(obj):
    """JSON lisible et stable : une entrée par ligne pour des diffs Git propres."""
    if isinstance(obj, list):
        return "[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in obj) + "\n]\n" if obj else "[]\n"
    if isinstance(obj, dict):
        return "{\n" + ",\n".join(json.dumps(k, ensure_ascii=False) + ": " + json.dumps(v, ensure_ascii=False) for k, v in obj.items()) + "\n}\n" if obj else "{}\n"
    return json.dumps(obj, ensure_ascii=False) + "\n"


def load(name, default=None):
    p = path("data", name + ".json")
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(name, obj):
    with open(path("data", name + ".json"), "w", encoding="utf-8") as f:
        f.write(dumps(obj))


def config():
    with open(path("config.json"), encoding="utf-8") as f:
        return json.load(f)


def now():
    v = os.environ.get("MIM_NOW")
    return dt.datetime.fromisoformat(v.replace("Z", "+00:00")) if v else dt.datetime.now(dt.timezone.utc)


def score(p):
    """Même calcul que le site : 3·C + 2·G + 2·V + 1,5·D + 1,5·R, plafonné par « cap » (30 quand l'équipe dit qu'il n'y aura pas de token) ;
    sans critères = programme à réclamer."""
    s = p.get("sub")
    if not s:
        return None, "claim"
    v = round(3 * s[0] + 2 * s[1] + 2 * s[2] + 1.5 * s[3] + 1.5 * s[4] + 1e-9)
    if p.get("cap"):
        v = min(v, round(p["cap"]))
    return v, "S" if v >= 80 else "A" if v >= 65 else "B" if v >= 50 else "C"


def is_claim(p):
    """Programme hors classement : un claim ouvert, ou une récompense annoncée dont le claim n'est pas encore ouvert."""
    return p.get("ring") == 0 or bool(p.get("claim"))


def claim_open(p):
    """Il y a quelque chose à faire maintenant (anneau 0). Un claim sur un autre anneau est annoncé, mais pas encore ouvert."""
    return p.get("ring") == 0


ENDED = re.compile(r"terminé|fermeture|fermé|démenti|pas de saison|\bclos\b|annulé", re.I)


def is_over(p):
    """Farming fini : le statut de la fiche le dit (en français, dans data/farms.json), ou la première phrase de ses points
    (« Vagues de rewards terminées : … »). Jamais pour un claim. Le titre de la page ne promet alors plus « How to Farm »,
    et la fiche ne sort plus dans « à la une », la lettre ni l'airdrop du jour."""
    return not is_claim(p) and bool(ENDED.search(str(p.get("st", ""))) or ENDED.search(re.split(r"[;:.]", str(p.get("pts") or ""))[0]))
