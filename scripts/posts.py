#!/usr/bin/env python3
"""File de posts X de catchdrops.
  generate : prépare les posts du jour (textes + visuels) dans queue/AAAA-MM-JJ.json
  publish  : publie le prochain post dont l'heure est passée (catégorie auto) ; ouvre une issue GitHub pour ceux à valider
  approve  : publie le post rattaché à une issue validée (commentaire /publier)
Les posts « auto » viennent uniquement des données du site (dates, chiffres). Les posts « review » (rumeurs, analyses,
propositions de l'agent IA déposées dans queue/inbox/) attendent toujours une validation humaine.
Les posts sont rédigés en anglais (public visé) : les textes tirés des données passent par la mémoire i18n/en.json.
config.json → posts.link : "url" (lien vers la fiche dans le post, 0,20 $ par post via l'API) ou "bio" (« link in bio », 0,015 $)."""
import argparse
import base64
import datetime as dt
import glob
import json
import os
import re
import sys
import unicodedata
import urllib.request
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n  # noqa: E402
import xapi  # noqa: E402
from common import config, is_over, load, now, path, score  # noqa: E402

TZ = ZoneInfo(config().get("posts", {}).get("tz", "UTC"))
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CAT_EN = {"Derivatives": "Perps", "Dexs": "DEX", "Yield Aggregator": "Yield", "Basis Trading": "Synthetic dollar", "CDP": "Stablecoin"}
_TM = None


def en(text):
    """Traduit en anglais un texte tiré des données (mémoire i18n/en.json) ; inchangé s'il n'y est pas."""
    global _TM
    if _TM is None:
        _TM = i18n.load_tm(path("i18n", "en.json"))
    return i18n.tr_value(text, _TM) if isinstance(text, str) else text


def wlen(text):
    """Longueur comptée par X : liens = 23, la plupart des emojis et caractères non latins = 2."""
    n = 0
    for tok in re.split(r"(https?://\S+)", text):
        if tok.startswith("http"):
            n += 23
            continue
        for ch in tok:
            o = ord(ch)
            n += 1 if (o <= 4351 or 8192 <= o <= 8205 or 8208 <= o <= 8223 or 8242 <= o <= 8247) else 2
    return n


def fit(build, var, limit=280):
    """Raccourcit la partie variable jusqu'à ce que le post tienne en 280 caractères."""
    v = var
    while wlen(build(v)) > limit and len(v) > 20:
        v = v[:max(20, len(v) - 12)].rsplit(" ", 1)[0].rstrip(",;:—-") + "…"
    return build(v)


def ikey(n):
    s = unicodedata.normalize("NFD", str(n).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.split(r"[\s—(×]", s)[0]
    return re.sub(r"[^a-z0-9]", "", s) or "x"


def logo_uri(key):
    key = {"ecosysteme": "hyperliquid"}.get(key, key)
    f = path("site", "logos", key + ".webp")
    return "data:image/webp;base64," + base64.b64encode(open(f, "rb").read()).decode() if os.path.exists(f) else ""


def money(v):
    """Montant en millions de dollars → « $1.5B » ou « $12.3M »."""
    if v is None:
        return "n/a"
    return ("$%sB" % ("%.1f" % (v / 1000)).rstrip("0").rstrip(".")) if v >= 1000 else ("$%sM" % ("%.1f" % v).rstrip("0").rstrip("."))


def month_en(ym):
    y, m = ym.split("-")[:2]
    return "%s %s" % (MONTHS[int(m) - 1], y)


def link(cfg, url):
    """Lien vers le site, ou « link in bio » si posts.link = "bio" (un post avec URL coûte 0,20 $ via l'API X)."""
    return url if cfg.get("posts", {}).get("link", "url") == "url" else "Link in bio"


def qpath(day):
    return path("queue", day + ".json")


def qload(day):
    p = qpath(day)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []


def qsave(day, items):
    os.makedirs(path("queue"), exist_ok=True)
    with open(qpath(day), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)


def state():
    return load_q("posted.json", {"posted": {}, "fiche_last": {}})


def load_q(name, default):
    p = path("queue", name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def save_q(name, obj):
    with open(path("queue", name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def candidates(t, cfg):
    url, dom, brand = cfg["site_url"].rstrip("/"), cfg.get("domain", ""), cfg.get("site_name", "catchdrops")
    farms = load("farms", [])
    byid = {p["id"]: p for p in farms}
    st = state()
    out = []
    base = {"brand": brand, "domain": dom}
    # 1. Comptes à rebours (claims, TGE, snapshots) dans les 36 h
    for e in load("events", []):
        if e.get("k") == "market" or e.get("approx"):   # pas de compte à rebours sur une date approximative
            continue
        d = dt.datetime.fromisoformat(e["d"].replace("Z", "+00:00"))
        h = (d - t).total_seconds() / 3600
        if not (0 < h <= 36):
            continue
        dl, tl = d.astimezone(TZ), t.astimezone(TZ)
        when = "Today" if dl.date() == tl.date() else "Tomorrow" if (dl.date() - tl.date()).days == 1 else "In %dh" % round(h)
        p = byid.get(e.get("p"), {})
        kick = {"claim": "CLAIM", "tge": "TGE", "snap": "SNAPSHOT", "warn": "ALERT"}.get(e["k"], "REMINDER")
        lk = link(cfg, url + ("/" + p["id"] + "/" if p else "/"))
        def build(x, e=e, when=when, lk=lk):
            return "⏰ %s: %s (%s)\n\n%s\n\nFull details on catchdrops 👇\n%s" % (when, en(e["t"]), en(e["n"]), x, lk)
        out.append({"id": "cd-%s-%s" % (e["d"][:10], ikey(e["n"])), "type": "countdown", "cat": "auto", "text": fit(build, en(e.get("x", ""))),
                    "card": dict(base, type="countdown", kicker=kick, big=when.upper(), urgent=h <= 24, title=en(e["t"]), sub=en(e["n"]),
                                 logo=logo_uri(ikey(e["n"])), cta="Full details →")})
    # 2. Tokens lancés (24 dernières heures)
    for c in load("changes", []):
        at = dt.datetime.fromisoformat(c["at"].replace("Z", "+00:00"))
        if c["type"] != "token_launched" or (t - at).total_seconds() > 86400:
            continue
        txt = "🚀 %s just launched its token $%s.\n\nIt had been in the catchdrops directory of tokenless protocols since %s. Did you farm it?\n\nEvery past and upcoming airdrop 👇\n%s" % (
            c["n"], c["sym"], month_en(c["listed"]), link(cfg, url + "/#annuaire"))
        out.append({"id": "launch-" + c["id"], "type": "launch", "cat": "auto", "text": txt,
                    "card": dict(base, type="launch", kicker="TOKEN LAUNCHED", big="$" + c["sym"], title=c["n"], sub="Out of the tokenless protocols directory",
                                 logo=logo_uri("db_" + re.sub(r"[^a-z0-9-]", "-", c["id"])), cta="See the directory →")})
    # 3. Fiche du jour : le mieux noté pas mis en avant depuis N jours
    cool = cfg["posts"].get("fiche_cooldown_days", 14)
    ranked = []
    for p in farms:
        s, tier = score(p)
        if s is None or is_over(p):
            continue
        last = st["fiche_last"].get(p["id"])
        if last and (t.date() - dt.date.fromisoformat(last)).days < cool:
            continue
        ranked.append((s, p, tier))
    if ranked:
        s, p, tier = max(ranked, key=lambda x: x[0])
        def build(x, p=p, s=s, tier=tier):
            return "📌 Airdrop of the day: %s\n\n%s\n\nCatchdrops score: %d/100 · tier %s\n%s\n\nAllocation, funding, valuation and farming plan 👇\n%s" % (
                en(p["n"]), x, s, tier, en(p["st"]), link(cfg, "%s/%s/" % (url, p["id"])))
        fund = "no VCs" if p.get("fund") == 0 else money(p["fund"]) if p.get("fund") else "n/a"
        out.append({"id": "fiche-%s-%s" % (p["id"], t.strftime("%Y%m%d")), "type": "fiche", "cat": "auto", "farm": p["id"], "text": fit(build, en(p["sum"])),
                    "card": dict(base, type="fiche", kicker="AIRDROP OF THE DAY", tier=tier, title=en(p["n"]), sub=en(p["st"]) + " · " + en(p["cat"]), logo=logo_uri(ikey(p["n"])),
                                 stats=[["Catchdrops score", "%d · %s" % (s, tier), {"S": "#ffc65c", "A": "#3dffb0", "B": "#a78bfa", "C": "#9aa6bd"}[tier]], ["Raised", fund], ["Deadline", en(p.get("dueS", "—"))]],
                                 cta="Full details →")})
    # 4. Tier list de la semaine
    if t.astimezone(TZ).weekday() == cfg["posts"].get("tierlist_weekday", 0):
        rows = {}
        for p in farms:
            s, tier = score(p)
            if s is not None:
                rows.setdefault(tier, []).append((s, p))
        lines, crows = [], []
        for tier in "SAB":
            ps = [p for s, p in sorted(rows.get(tier, []), key=lambda x: -x[0])]
            if ps:
                lines.append("%s: %s" % (tier, ", ".join(en(p["n"]).split(" —")[0] for p in ps[:5]) + (" +%d" % (len(ps) - 5) if len(ps) > 5 else "")))
                crows.append({"t": tier, "logos": [logo_uri(ikey(p["n"])) for p in ps[:12]]})
        txt = "📊 This week's catchdrops airdrop tier list\n\n%s\n\nThe full ranking, program by program 👇\n%s" % ("\n".join(lines), link(cfg, url + "/#tiers"))
        out.append({"id": "tier-" + t.strftime("%Y%m%d"), "type": "tierlist", "cat": "auto", "text": fit(lambda x: x, txt),
                    "card": dict(base, type="tierlist", kicker="TIER LIST · WEEK OF %s %d" % (MONTHS[t.month - 1].upper(), t.day), rows=crows, cta="Full ranking →")})
    # 5. Nouveaux protocoles de la semaine
    if t.astimezone(TZ).weekday() == cfg["posts"].get("digest_weekday", 6):
        new = [c for c in load("changes", []) if c["type"] == "new_protocol" and (t - dt.datetime.fromisoformat(c["at"].replace("Z", "+00:00"))).days < 7]
        if new:
            new = sorted(new, key=lambda c: -c["tvl"])[:5]
            k = len(new)
            items = "\n".join("• %s · %s · %s" % (c["n"], CAT_EN.get(c["cat"], c["cat"]), money(c["tvl"])) for c in new)
            txt = "🆕 %d new tokenless protocol%s spotted this week (TVL ≥ $3M):\n\n%s\n\nThe full directory 👇\n%s" % (k, "s" if k > 1 else "", items, link(cfg, url + "/#annuaire"))
            out.append({"id": "digest-" + t.strftime("%Y%m%d"), "type": "digest", "cat": "auto", "text": fit(lambda x: x, txt),
                        "card": dict(base, type="digest", kicker="NEW TOKENLESS PROTOCOLS", cta="Full directory →",
                                     items=[{"n": c["n"], "meta": "%s · %s" % (CAT_EN.get(c["cat"], c["cat"]), money(c["tvl"])), "logo": logo_uri("db_" + re.sub(r"[^a-z0-9-]", "-", c["id"]))} for c in new])})
    # 6. Propositions à valider déposées par l'agent (queue/inbox/*.json : {"text": ..., "img": ...})
    for f in sorted(glob.glob(path("queue", "inbox", "*.json"))):
        it = json.load(open(f, encoding="utf-8"))
        out.append({"id": "review-" + os.path.basename(f)[:-5], "type": "review", "cat": "review", "text": it["text"], "img": it.get("img"), "_inbox": f})
    return [o for o in out if o["id"] not in st["posted"]]


def render(items):
    todo = [i for i in items if i.get("card") and not i.get("img")]
    if not todo:
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright absent : posts sans visuel")
        return
    os.makedirs(path("queue", "img"), exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1200, "height": 675})
        pg.goto("file://" + path("scripts", "card.html"))
        try:
            pg.wait_for_load_state("networkidle", timeout=8000)
        except Exception:  # noqa: BLE001
            pass
        for i in todo:
            pg.evaluate("s => render(s)", i["card"])
            pg.wait_for_timeout(150)
            rel = "queue/img/%s.png" % i["id"]
            pg.locator("#card").screenshot(path=path(*rel.split("/")))
            i["img"] = rel
        b.close()


def generate(t, cfg):
    day = t.astimezone(TZ).strftime("%Y-%m-%d")
    items = qload(day)
    have = {i["id"] for i in items}
    slots = cfg["posts"]["slots_utc"][:cfg["posts"].get("per_day", 4)]
    order = {"countdown": 0, "launch": 1, "fiche": 2, "tierlist": 3, "digest": 4, "review": 5}
    new = sorted([c for c in candidates(t, cfg) if c["id"] not in have], key=lambda c: order[c["type"]])
    used = [i["slot"] for i in items if i.get("slot")]
    start = (t - dt.timedelta(minutes=20)).strftime("%H:%M")
    free = [s for s in slots if s not in used and s >= start]
    for c in new:
        if c["cat"] == "auto" and not free:
            continue
        c["slot"] = free.pop(0) if c["cat"] == "auto" else None
        c["status"] = "ready"
        if c.get("_inbox"):
            os.remove(c.pop("_inbox"))
        items.append(c)
    render(items)
    for i in items:
        i.pop("card", None)
    qsave(day, items)
    print("%s : %d post(s) en file" % (day, len(items)))
    for i in items:
        print(" -", i.get("slot") or "à valider", i["type"], "|", i["text"].splitlines()[0])


def gh(method, url, body=None):
    tok, repo = os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not tok or not repo:
        return None
    req = urllib.request.Request("https://api.github.com/repos/%s/%s" % (repo, url), method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def do_post(item):
    img = path(*item["img"].split("/")) if item.get("img") else None
    tid = xapi.post(item["text"], img if img and os.path.exists(img) else None)
    st = state()
    st["posted"][item["id"]] = {"tweet": tid, "at": now().strftime("%Y-%m-%dT%H:%M:%SZ")}
    if item.get("farm"):
        st["fiche_last"][item["farm"]] = now().strftime("%Y-%m-%d")
    save_q("posted.json", st)
    item.update(status="posted", tweet=tid)
    return tid


def publish(t, cfg):
    day = t.astimezone(TZ).strftime("%Y-%m-%d")
    items = qload(day)
    hm = t.strftime("%H:%M")
    for i in items:
        if i["status"] == "ready" and i["cat"] == "review":
            repo = os.environ.get("GITHUB_REPOSITORY", "")
            img = "\n\n![visuel](https://raw.githubusercontent.com/%s/main/%s)" % (repo, i["img"]) if i.get("img") and repo else ""
            r = gh("POST", "issues", {"title": "Post à valider : " + i["text"].splitlines()[0][:70], "labels": ["post-a-valider"],
                                      "body": "Réponds `/publier` pour le publier, ou ferme l'issue pour l'abandonner.\n\n```\n%s\n```%s\n\n<!-- mim:%s:%s -->" % (i["text"], img, day, i["id"])})
            if r:
                i.update(status="review_open", issue=r["number"])
    due = [i for i in items if i["status"] == "ready" and i["cat"] == "auto" and i.get("slot") and i["slot"] <= hm]
    if due:
        do_post(due[0])
        print("Publié :", due[0]["id"])
    else:
        print("Rien à publier à", hm, "UTC")
    qsave(day, items)


def approve(issue):
    for f in sorted(glob.glob(path("queue", "2*.json")), reverse=True)[:10]:
        items = json.load(open(f, encoding="utf-8"))
        for i in items:
            if i.get("issue") == issue and i["status"] == "review_open":
                do_post(i)
                json.dump(items, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print("Publié après validation :", i["id"])
                return
    raise SystemExit("Aucun post en attente pour l'issue %s" % issue)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["generate", "publish", "approve"])
    ap.add_argument("--issue", type=int)
    a = ap.parse_args()
    cfg, t = config(), now()
    {"generate": lambda: generate(t, cfg), "publish": lambda: publish(t, cfg), "approve": lambda: approve(a.issue)}[a.cmd]()
