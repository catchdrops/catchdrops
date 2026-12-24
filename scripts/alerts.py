#!/usr/bin/env python3
"""Alertes Telegram (gratuites) : publie dans le canal catchdrops les échéances qui tombent dans les 48 h
(claims qui ferment, snapshots, TGE) et les nouvelles fiches du radar.

Désactivé tant que les secrets GitHub TELEGRAM_BOT_TOKEN et TELEGRAM_CHAT_ID ne sont pas définis :
le script affiche alors ce qu'il aurait envoyé, sans rien envoyer. Chaque alerte n'est envoyée qu'une fois
(mémoire : data/alerts_sent.json). Messages en anglais, liens vers les pages des fiches.
  python scripts/alerts.py            envoie (ou simule sans secrets)
  python scripts/alerts.py --dry-run  simule toujours"""
import argparse
import datetime as dt
import html as H
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n  # noqa: E402
from common import claim_open, config, load, path, save, score  # noqa: E402
import seo  # noqa: E402

WINDOW_H = 48


def hours_until(ts, now):
    d = seo.parse_ts(ts) if ts and len(str(ts)) > 10 else None
    if d is None:
        try:
            d = dt.datetime.strptime(str(ts)[:10], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
        except (TypeError, ValueError):
            return None
    return (d - now).total_seconds() / 3600


def collect(now, t, site):
    """Liste de (clé unique, texte HTML Telegram)."""
    farms = seo.pages_of(load("farms", []))
    byk = {seo.logo_key(p["n"]): p for p in farms}
    out = []
    link = lambda p: '<a href="%s%s/?utm_source=telegram">Details</a>' % (site, p["id"])
    for p in farms:
        h = hours_until(p.get("due"), now)
        if h is not None and 0 <= h <= WINDOW_H:
            kind = "Claim closes" if claim_open(p) else "Deadline"
            out.append(("due:%s:%s" % (p["id"], p["due"]), "⏰ <b>%s in %dh: %s</b>\n%s\n%s · %s" % (
                kind, max(1, round(h)), H.escape(t(p["n"])), H.escape(t(p.get("dueTxt") or p.get("st", ""))), H.escape(seo.when(p["due"])), link(p))))
    for e in load("events", []) or []:
        h = hours_until(e.get("d"), now)
        if h is not None and 0 <= h <= WINDOW_H:
            p = byk.get(seo.logo_key(e.get("n", "")))
            out.append(("ev:%s:%s:%s" % (e.get("n"), e.get("d"), e.get("k")), "📅 <b>%s · %s</b> on %s\n%s%s" % (
                H.escape(seo.KIND.get(e.get("k"), "Event")), H.escape(t(e.get("n", ""))), H.escape(seo.day(e["d"])), H.escape(t(e.get("t", ""))),
                ("\n" + link(p)) if p else "")))
    for p in farms:
        sc, tier = score(p)
        out.append(("new:%s" % p["id"], "🆕 <b>New on the radar: %s</b>%s\n%s\n%s" % (
            H.escape(t(p["n"])), (" · score %s/100, tier %s" % (sc, tier)) if sc is not None else "", H.escape(seo.clip(t(p.get("sum", "")), 220)), link(p))))
    return out


def send(token, chat, text):
    data = urllib.parse.urlencode({"chat_id": chat, "text": text, "parse_mode": "HTML", "disable_web_page_preview": "false"}).encode()
    req = urllib.request.Request("https://api.telegram.org/bot%s/sendMessage" % token, data=data)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r).get("ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = config()
    tm = i18n.load_tm(path("i18n", "en.json"))
    t = lambda s: i18n.tr_value(s, tm) if isinstance(s, str) and s else s
    site = cfg.get("site_url", "").rstrip("/") + "/"
    now = dt.datetime.now(dt.timezone.utc)
    sent = load("alerts_sent", {}) or {}
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    live = bool(token and chat) and not a.dry_run
    items = collect(now, t, site)
    if not sent:  # premier passage : on mémorise les fiches existantes sans les annoncer toutes d'un coup
        sent = {k: now.isoformat() for k, _ in items if k.startswith("new:")}
    todo = [(k, m) for k, m in items if k not in sent]
    for k, m in todo[:10]:  # au plus 10 messages par passage
        if live:
            try:
                if send(token, chat, m):
                    sent[k] = now.isoformat()
            except Exception as e:  # noqa: BLE001 — Telegram en panne : on réessaiera au prochain passage
                print("Telegram :", e)
        else:
            print("[simulation]", m.replace("\n", " | "))
    if live or not os.path.exists(path("data", "alerts_sent.json")):
        save("alerts_sent", sent)
    print("Alertes : %d à envoyer, %s" % (len(todo), "envoyées" if live else "non envoyées (pas de secrets Telegram ou simulation)"))


if __name__ == "__main__":
    main()
