#!/usr/bin/env python3
"""Met à jour les chiffres depuis DefiLlama (API publique, gratuite) :
- TVL des protocoles de l'annuaire et des programmes notés ;
- détection des tokens lancés (le protocole sort de l'annuaire « sans token ») ;
- ajout des nouveaux protocoles sans token au-dessus du seuil de TVL ;
- logos manquants des fiches et testnets (icône DefiLlama, sinon avatar du compte X officiel) ;
- cours des tokens déjà lancés : prix, variation sur 24 h, capitalisation et FDV (CoinGecko, repli DefiLlama).
Écrit data/*.json, data/changes.json (journal d'événements) et data/meta.json."""
import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import config, load, logo_key, now, path, save  # noqa: E402

# Catégories DefiLlama acceptées dans l'annuaire (les autres : CEX, chaînes, bridges, services… restent dehors).
ALLOW = {"Lending", "Uncollateralized Lending", "NFT Lending", "Derivatives", "Options Vault", "Dexs", "Basis Trading", "Stablecoin Wrapper",
         "Dual-Token Stablecoin", "CDP", "Yield", "Yield Aggregator", "Leveraged Farming", "Liquidity Manager", "Governance Incentives", "Farm",
         "CeDeFi", "Liquid Staking", "Liquid Restaking", "Restaking", "RWA", "Decentralized BTC", "Insurance", "Privacy", "Launchpad",
         "Prediction Market", "DEX Aggregator", "Options", "Synthetics", "Indexes", "NFT Marketplace", "SoFi", "Restaked BTC", "Gaming"}
NO_SUM = {"Bridge", "Canonical Bridge", "Risk Curators", "Services"}
CHN = {"Binance": "Binance"}
UA = {"User-Agent": "mim-bot/1.0 (+https://github.com)"}


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=dict(UA, **(headers or {})))
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def index(protocols):
    by_slug = {p["slug"]: p for p in protocols if p.get("slug")}
    kids = defaultdict(list)
    for p in protocols:
        par = (p.get("parentProtocol") or "").replace("parent#", "")
        if par:
            kids[par].append(p)

    def view(pid):
        ps = kids.get(pid) or ([by_slug[pid]] if pid in by_slug else [])
        if not ps:
            return None
        counted = [p for p in ps if p.get("category") not in NO_SUM] or ps
        main = max(ps, key=lambda p: p.get("tvl") or 0)
        tok = next((p for p in ps if p.get("gecko_id")), None)
        chains = []
        for p in sorted(counted, key=lambda p: -(p.get("tvl") or 0)):
            for c in p.get("chains") or []:
                if c not in chains:
                    chains.append(c)
        return {"tvl": sum(p.get("tvl") or 0 for p in counted), "token": tok and (tok.get("symbol") if tok.get("symbol") not in (None, "-") else tok["gecko_id"]),
                "main": main, "ps": ps, "chains": chains, "parent": pid in kids}
    return by_slug, kids, view


def nice_name(v, pid):
    names = [p["name"] for p in v["ps"]]
    if len(names) > 1:
        words = [n.split() for n in names]
        common = []
        for parts in zip(*words):
            if len(set(parts)) == 1:
                common.append(parts[0])
            else:
                break
        if common:
            return " ".join(common)
    n = v["main"]["name"]
    return re.sub(r"\s+(V\d+|Perps?|Spot|Lend(ing)?|Vaults?|Bridge|Protocol)$", "", n) or pid


def fetch_logo(url, key, size=64, sized=True):
    """Logo carré en WebP (64 px pour l'annuaire, 96 px pour les fiches), fond du site (#0d1118).
    Silencieux si Pillow ou le réseau manquent."""
    try:
        from PIL import Image
        req = urllib.request.Request(url + (("&" if "?" in url else "?") + "w=128&h=128" if sized else ""), headers=UA)
        raw = urllib.request.urlopen(req, timeout=30).read()
        im = Image.open(io.BytesIO(raw)).convert("RGBA")
        bg = Image.new("RGBA", im.size, (13, 17, 24, 255))
        bg.alpha_composite(im)
        side = min(im.size)
        bg = bg.crop(((im.size[0] - side) // 2, (im.size[1] - side) // 2, (im.size[0] + side) // 2, (im.size[1] + side) // 2))
        bg.convert("RGB").resize((size, size), Image.LANCZOS).save(path("site", "logos", key + ".webp"), "WEBP", quality=82, method=6)
        return True
    except Exception as e:  # noqa: BLE001
        print("logo indisponible pour", key, ":", e)
        return False


def ensure_logos(icons=None):
    """Donne un logo à chaque fiche et testnet qui n'en a pas : icône DefiLlama si le projet y est suivi
    (data/llama.json), sinon avatar du compte X officiel (data/x_handles.json) via unavatar.io.
    icons : adresse de l'icône donnée par l'API DefiLlama, par slug, car le fichier ne porte pas toujours le nom du slug."""
    have = {f[:-5] for f in os.listdir(path("site", "logos")) if f.endswith(".webp")}
    llama, xh = load("llama", {}), load("x_handles", {})
    items = [(p["n"], llama.get(p["id"]), xh.get(p["id"])) for p in load("farms", [])]
    items += [(t["n"], None, xh.get(t["id"])) for t in load("testnets", [])]
    got = []
    for name, slug, handle in items:
        key = logo_key(name)
        if key in have:
            continue
        srcs = []
        if slug:
            srcs.append(("https://icons.llamao.fi/icons/protocols/%s" % slug, True))
            if (icons or {}).get(slug):
                srcs.append((icons[slug], True))
        if handle:
            srcs.append(("https://unavatar.io/x/%s?fallback=false" % handle, False))
        for url, sized in srcs:
            if fetch_logo(url, key, size=96, sized=sized):
                have.add(key)
                got.append(key)
                break
    if got:
        print("Logos ajoutés :", ", ".join(got))
    return got


STABLE = re.compile(r"USD|EUR")


def sym_norm(s):
    """Ticker comparable : « LIT » = « lit », « HEAT ? » → HEAT (le « ? » est traité à part)."""
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper())


def iso_ts(ts):
    try:
        return dt.datetime.fromtimestamp(int(ts), dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OverflowError):
        return None


def age_h(stamp, t):
    try:
        return (t - dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))).total_seconds() / 3600
    except ValueError:
        return 1e9


def update_market(markets=None, llama_prices=None):
    """Cours des tokens déjà lancés, pour les fiches de data/coingecko.json (fiche → identifiant CoinGecko).
    Une fiche n'est suivie que si son ticker est confirmé (pas de « ? »), n'est pas un stablecoin et correspond au
    symbole renvoyé par la source : une erreur d'identifiant ne peut pas afficher le cours d'un autre token.
    Source principale : CoinGecko /coins/markets (clé « demo » facultative : variable COINGECKO_API_KEY).
    Repli : prix DefiLlama ; capitalisation et FDV recalculées depuis la dernière valeur connue (même offre).
    Sans aucune source, la dernière valeur de moins de 48 h est gardée. Écrit data/market.json.
    markets / llama_prices : réponses déjà chargées (tests), à la place des appels réseau."""
    ids = load("coingecko", {}) or {}
    farms = {p["id"]: p for p in load("farms", [])}
    want = {}
    for fid, cg in ids.items():
        p = farms.get(fid)
        tk = sym_norm(p.get("tk")) if p else ""
        if not p or not tk or "?" in str(p.get("tk")) or STABLE.search(tk):
            continue
        want[fid] = (str(cg), tk)
    t = now()
    stamp = t.strftime("%Y-%m-%dT%H:%M:%SZ")
    old = load("market", {}) or {}
    out, rows = {}, {}
    cgs = sorted({cg for cg, _ in want.values()})
    if cgs:
        try:
            if markets is None:
                key = os.environ.get("COINGECKO_API_KEY", "").strip()
                markets = get_json("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&per_page=250&price_change_percentage=24h&ids="
                                   + ",".join(cgs), {"x-cg-demo-api-key": key} if key else None)
            for c in markets if isinstance(markets, list) else []:
                if isinstance(c, dict) and c.get("id") and (c.get("current_price") or 0) > 0:
                    rows[c["id"]] = c
        except Exception as e:  # noqa: BLE001 — une source en panne ne doit pas bloquer la mise à jour
            print("CoinGecko indisponible :", e)
    for fid, (cg, tk) in want.items():
        c = rows.get(cg)
        if not c:
            continue
        if sym_norm(c.get("symbol")) != tk:
            print("Cours ignoré pour %s : symbole %s, ticker de la fiche %s" % (fid, c.get("symbol"), tk))
            continue
        ch = c.get("price_change_percentage_24h")
        out[fid] = {"cg": cg, "sym": tk, "p": c["current_price"], "ch": round(ch, 2) if isinstance(ch, (int, float)) else None,
                    "mc": round(c["market_cap"]) if c.get("market_cap") else None,
                    "fdv": round(c["fully_diluted_valuation"]) if c.get("fully_diluted_valuation") else None,
                    "at": c.get("last_updated") or stamp, "src": "CoinGecko"}
    miss = [fid for fid in want if fid not in out]
    if miss:
        try:
            if llama_prices is None:
                llama_prices = get_json("https://coins.llama.fi/prices/current/" + ",".join(sorted({"coingecko:" + want[f][0] for f in miss})))
            coins = (llama_prices or {}).get("coins", {})
            for fid in miss:
                cg, tk = want[fid]
                v = coins.get("coingecko:" + cg) or {}
                if not (v.get("price") or 0) > 0 or (v.get("symbol") and sym_norm(v["symbol"]) != tk):
                    continue
                prev = old.get(fid) or {}
                r = v["price"] / prev["p"] if prev.get("p") else None
                out[fid] = {"cg": cg, "sym": tk, "p": v["price"], "ch": None,
                            "mc": round(prev["mc"] * r) if r and prev.get("mc") else None,
                            "fdv": round(prev["fdv"] * r) if r and prev.get("fdv") else None,
                            "at": iso_ts(v.get("timestamp")) or stamp, "src": "DefiLlama"}
        except Exception as e:  # noqa: BLE001
            print("DefiLlama (prix) indisponible :", e)
    for fid in want:
        if fid not in out and fid in old and age_h(old[fid].get("at"), t) < 48:
            out[fid] = old[fid]
    out = {k: out[k] for k in sorted(out)}
    save("market", out)
    print("Cours : %d token(s) suivis%s" % (len(out), (" : " + ", ".join("%s %s" % (v["sym"], v["p"]) for v in out.values())) if out else ""))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", help="fichier JSON à la place de l'API (tests)")
    ap.add_argument("--no-logos", action="store_true")
    ap.add_argument("--no-market", action="store_true", help="sans les cours des tokens (CoinGecko / DefiLlama)")
    a = ap.parse_args()
    cfg = config()
    protocols = json.load(open(a.fixture, encoding="utf-8")) if a.fixture else get_json("https://api.llama.fi/protocols")
    by_slug, kids, view = index(protocols)
    t = now()
    stamp = t.strftime("%Y-%m-%dT%H:%M:%SZ")
    db, curtvl, llama = load("db", []), load("curtvl", {}), load("llama", {})
    launched, seen, exclude = load("db_launched", []), load("db_seen", None), set(load("db_exclude", []))
    changes = load("changes", [])
    events = []
    # 1. Annuaire : TVL à jour, tokens lancés
    keep = []
    for r in db:
        v = view(r[0])
        if v is None:
            keep.append(r)
            continue
        if v["token"]:
            launched.append({"id": r[0], "n": r[1], "sym": v["token"], "d": t.strftime("%Y-%m-%d"), "since": r[8]})
            events.append({"type": "token_launched", "id": r[0], "n": r[1], "sym": v["token"], "listed": r[8], "at": stamp})
            continue
        r[3] = round(v["tvl"] / 1e6, 1)
        keep.append(r)
    db = keep
    # 2. Programmes notés : TVL
    for fid, slug in llama.items():
        v = view(slug)
        if v:
            curtvl[fid] = round(v["tvl"] / 1e6, 1)
    # 3. Nouveaux protocoles sans token
    have = {r[0] for r in db} | set(llama.values()) | {x["id"] for x in launched} | exclude
    minv = cfg.get("db", {}).get("min_tvl_musd", 3) * 1e6
    cands = []
    for pid in set(kids) | {p["slug"] for p in protocols if not p.get("parentProtocol")}:
        if pid in have:
            continue
        v = view(pid)
        if not v or v["token"] or v["tvl"] < minv or v["main"].get("category") not in ALLOW:
            continue
        cands.append((pid, v))
    if seen is None:
        save("db_seen", sorted(pid for pid, _ in cands))
        print("Premier passage : %d protocoles existants mémorisés, aucun ajout." % len(cands))
    else:
        seen_set = set(seen)
        for pid, v in sorted(cands, key=lambda x: -x[1]["tvl"]):
            if pid in seen_set:
                continue
            m = v["main"]
            host = re.sub(r"^www\.", "", urllib.request.urlparse(m.get("url") or "").hostname or "")
            listed = m.get("listedAt")
            row = [pid, nice_name(v, pid), m.get("category"), round(v["tvl"] / 1e6, 1), "/".join(v["chains"][:6]), m.get("twitter") or "", host, m["slug"],
                   dt.datetime.fromtimestamp(listed, dt.timezone.utc).strftime("%Y-%m") if listed else t.strftime("%Y-%m")]
            db.append(row)
            seen_set.add(pid)
            events.append({"type": "new_protocol", "id": pid, "n": row[1], "cat": row[2], "tvl": row[3], "ch": row[4], "at": stamp})
            if not a.no_logos and m.get("logo"):
                fetch_logo(m["logo"], "db_" + re.sub(r"[^a-z0-9-]", "-", pid))
        save("db_seen", sorted(seen_set))
    db.sort(key=lambda r: -r[3])
    save("db", db)
    save("curtvl", curtvl)
    save("db_launched", launched)
    save("changes", (changes + events)[-300:])
    if not a.no_logos and not a.fixture:
        ensure_logos({slug: v["main"].get("logo") for slug, v in ((x, view(x)) for x in llama.values()) if v})
    if not a.no_market and not a.fixture:
        try:
            update_market()
        except Exception as e:  # noqa: BLE001 — les cours ne doivent jamais bloquer le reste
            print("Cours non mis à jour :", e)
    meta = load("meta", {})
    meta.update({"updatedAt": stamp, "mode": "auto", "db": len(db)})
    save("meta", meta)
    print("Annuaire : %d protocoles · %d événement(s) : %s" % (len(db), len(events), ", ".join(e["type"] + ":" + e["n"] for e in events) or "aucun"))


if __name__ == "__main__":
    main()
