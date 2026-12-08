#!/usr/bin/env python3
"""Radar : lit les derniers posts des comptes d'airdrop listés dans config.json (API X, lecture payante à l'usage)
et compte quels projets ils citent. Écrit :
  data/buzz.json        {id_programme: {"n": nb de comptes distincts sur 7 j, "m": nb de mentions}}  → affiché sur le site
  data/candidates.json  comptes @ cités par plusieurs sources et absents du site → à vérifier par l'agent ou par toi
Le site ne cite jamais ces comptes comme source : ils servent uniquement à repérer."""
import datetime as dt
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xapi  # noqa: E402
from common import config, load, now, save  # noqa: E402


def known_index():
    idx = {}
    for p in load("farms", []):
        for l in p.get("links", []):
            m = re.search(r"(?:x|twitter)\.com/([A-Za-z0-9_]+)", l[1])
            if m:
                idx["@" + m.group(1).lower()] = p["id"]
        name = p["n"].split(" —")[0].split(" (")[0].strip()
        if len(name) >= 4:
            idx[name.lower()] = p["id"]
    for r in load("db", []):
        if r[5]:
            idx["@" + r[5].lower()] = "db:" + r[0]
        if len(r[1]) >= 5:
            idx[r[1].lower()] = "db:" + r[0]
    return idx


def extract(post, idx):
    text = post.get("text", "")
    low = text.lower()
    keys, unknown = set(), set()
    for m in (post.get("entities") or {}).get("mentions", []):
        h = "@" + m["username"].lower()
        (keys.add(idx[h]) if h in idx else unknown.add(h))
    for name, key in idx.items():
        if not name.startswith("@") and re.search(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", low):
            keys.add(key)
    return keys, unknown


def main(fetch=None):
    cfg, t = config(), now()
    days, need = cfg["radar"].get("days", 7), cfg["radar"].get("min_sources", 2)
    st = load("radar_state", {"ids": {}, "since": {}})
    mentions = load("radar_mentions", [])
    srcs = [s.lower() for s in cfg.get("sources", [])]
    fetch = fetch or (lambda uid, since: xapi.user_posts(uid, since))
    missing = [s for s in srcs if s not in st["ids"]]
    if missing and fetch is not None and not os.environ.get("MIM_RADAR_OFFLINE"):
        st["ids"].update(xapi.users_by_name(missing))
    idx = known_index()
    for s in srcs:
        uid = st["ids"].get(s)
        if not uid:
            continue
        posts = fetch(uid, st["since"].get(s))
        for p in posts:
            keys, unknown = extract(p, idx)
            d = (p.get("created_at") or t.isoformat())[:10]
            mentions += [{"d": d, "src": s, "k": k} for k in keys] + [{"d": d, "src": s, "u": u} for u in unknown]
        if posts:
            st["since"][s] = max(posts, key=lambda p: int(p["id"]))["id"]
    cut = (t - dt.timedelta(days=days)).strftime("%Y-%m-%d")
    mentions = [m for m in mentions if m["d"] >= cut]
    srcs_by, cnt = defaultdict(set), defaultdict(int)
    usrc = defaultdict(set)
    for m in mentions:
        if "k" in m:
            srcs_by[m["k"]].add(m["src"])
            cnt[m["k"]] += 1
        else:
            usrc[m["u"]].add(m["src"])
    buzz = {k: {"n": len(v), "m": cnt[k]} for k, v in sorted(srcs_by.items(), key=lambda x: -len(x[1]))}
    cands = [{"handle": u, "sources": sorted(v)} for u, v in sorted(usrc.items(), key=lambda x: -len(x[1])) if len(v) >= need and u.lstrip("@") not in srcs]
    save("buzz", buzz)
    save("candidates", cands)
    save("radar_mentions", mentions)
    save("radar_state", st)
    print("Radar : %d projets cités, %d candidats" % (len(buzz), len(cands)))


if __name__ == "__main__":
    main()
