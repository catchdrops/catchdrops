#!/usr/bin/env python3
"""Annonces des comptes officiels : lit les derniers posts des comptes X des projets suivis (data/x_handles.json)
et garde ceux qui parlent d'airdrop, de points, de saison, de snapshot, de claim, de TGE, de testnet…
Écrit data/news.json : {id_programme: [{"t": texte, "d": date ISO, "u": lien du post}, …]} (5 au plus, 30 jours au plus),
affiché sur chaque fiche (« Dernières annonces ») et en tête du bloc « Comptes officiels ».

API X en lecture, payante à l'usage (environ 0,005 $ par post lu) : seuls les posts publiés depuis le dernier passage
sont lus (since_id), sans réponses ni reposts. Mémoire : data/news_state.json."""
import datetime as dt
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xapi  # noqa: E402
from common import config, load, now, save  # noqa: E402

KEEP = re.compile(r"airdrop|\bpoints?\b|\bxp\b|season|epoch|snapshot|claim|\btge\b|token|testnet|mainnet|reward|incentiv|campaign|"
                  r"eligib|allocation|unlock|deadline|leaderboard|quest|boost|multiplier|referral|stage \d|phase \d|launch", re.I)
SKIP = re.compile(r"\bgiveaway\b|\bgm\b(?!\w)|\bspaces?\b.*\blive\b|hiring|we're hiring", re.I)
_CFG = config().get("news", {})
MAX_PER, MAX_DAYS = _CFG.get("max_per_project", 5), _CFG.get("days", 30)


def clean(text):
    text = re.sub(r"\s*https://t\.co/\w+\s*$", "", text or "")   # lien média final ajouté par X
    text = re.sub(r"[ \t]+", " ", re.sub(r"\n{2,}", "\n", text)).strip()
    return text[:277] + "…" if len(text) > 280 else text


def relevant(text):
    return bool(KEEP.search(text)) and not SKIP.search(text)


def main(fetch=None, lookup=None):
    handles = load("x_handles", {})
    st = load("news_state", {"ids": {}, "since": {}})
    news = load("news", {})
    fetch = fetch or (lambda uid, since: xapi.user_posts(uid, since, max_results=10))
    lookup = lookup or xapi.users_by_name
    names = sorted({h.lower() for h in handles.values()})
    missing = [n for n in names if n not in st["ids"]]
    if missing:
        st["ids"].update(lookup(missing))
    t = now()
    cut = (t - dt.timedelta(days=MAX_DAYS)).isoformat()
    added = 0
    for pid, h in sorted(handles.items()):
        uid = st["ids"].get(h.lower())
        if not uid:
            continue
        posts = fetch(uid, st["since"].get(h.lower())) or []
        if posts:
            st["since"][h.lower()] = max(posts, key=lambda p: int(p["id"]))["id"]
        fresh = [{"t": clean(p.get("text", "")), "d": p.get("created_at") or t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "u": "https://x.com/%s/status/%s" % (h, p["id"])} for p in posts if relevant(p.get("text", ""))]
        seen = {n["u"] for n in fresh}
        items = fresh + [n for n in news.get(pid, []) if n["u"] not in seen]
        items = sorted((n for n in items if n["d"] >= cut[:19]), key=lambda n: n["d"], reverse=True)[:MAX_PER]
        added += len(fresh)
        if items:
            news[pid] = items
        else:
            news.pop(pid, None)
    news = {k: v for k, v in news.items() if k in handles}
    save("news", news)
    save("news_state", st)
    print("Annonces : %d nouvelle(s), %d projet(s) avec annonces récentes" % (added, len(news)))


if __name__ == "__main__":
    main()
