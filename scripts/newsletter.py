#!/usr/bin/env python3
"""Newsletter du lundi, générée à partir des données du site (en anglais, prête pour Brevo).
Écrit dist/newsletter/index.html (dernier numéro, consultable en ligne, non indexé) et build/newsletter-email.html
(la même lettre, à coller dans une campagne Brevo ; {{ unsubscribe }} est la balise de désinscription de Brevo).
Sections : l'essentiel en 30 secondes, à réclamer maintenant, échéances des 14 prochains jours, top 5 à farmer,
cours des tokens lancés, nouveautés repérées par le robot, conseil sécurité de la semaine.
Lancement : appelé par build.py ; seul : python scripts/newsletter.py"""
import datetime as dt
import html as H
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i18n  # noqa: E402
from common import config, is_over, load, path, score  # noqa: E402
import seo  # noqa: E402

BG, CARD, LINE, INK, MUTE, MINT, PINK, AMBER = "#06070b", "#0f1219", "#1d222c", "#f4f6fa", "#8e97ab", "#3dffb0", "#ff5c7a", "#ffc65c"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "'SFMono-Regular',Menlo,Consolas,monospace"
TIPS = [
    "Claim sites are cloned within hours of an announcement. Type the address yourself or use the link on the project's official X account, never one from a reply or a DM.",
    "Use a fresh wallet for claims and new protocols. Keep your main funds in a wallet that never signs anything new.",
    "No real airdrop asks for your seed phrase or a 'gas fee to unlock' your tokens. Ever.",
    "Before you sign, read what you sign: a 'permit' or 'setApprovalForAll' can hand over your tokens.",
    "Revoke old approvals every few weeks (revoke.cash or your wallet's built-in tool): a forgotten approval is an open door.",
    "Farming volume costs fees. Check the cost per point in your catchdrops portfolio before scaling up.",
]


def esc(s):
    return H.escape("" if s is None else str(s), quote=True)


def utm(url, campaign):
    return url + ("&" if "?" in url else "?") + "utm_source=newsletter&utm_medium=email&utm_campaign=" + campaign


def days_until(ts, now):
    d = seo.parse_ts(ts) if ts and len(str(ts)) > 10 else None
    if d is None:
        try:
            d = dt.datetime.strptime(str(ts)[:10], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
        except (TypeError, ValueError):
            return None
    return (d - now).total_seconds() / 86400


def h2(title, sub=""):
    return ('<tr><td style="padding:30px 28px 10px"><div style="font:600 12px %s;letter-spacing:.08em;text-transform:uppercase;color:%s">%s</div>'
            '%s</td></tr>') % (MONO, MINT, esc(title), ('<div style="font:400 14px/1.5 %s;color:%s;margin-top:4px">%s</div>' % (FONT, MUTE, esc(sub))) if sub else "")


def card(inner, border=LINE):
    return ('<tr><td style="padding:6px 28px"><table role="presentation" width="100%%" cellpadding="0" cellspacing="0" style="background:%s;border:1px solid %s;border-radius:14px">'
            '<tr><td style="padding:16px 18px">%s</td></tr></table></td></tr>') % (CARD, border, inner)


def btn(label, url, primary=True, sponsored=False):
    """sponsored : lien de parrainage, marqué rel="sponsored" (consigne de Google pour les liens rémunérés ; sans effet dans un e-mail)."""
    return ('<a href="%s"%s style="display:inline-block;margin:0 0 8px;padding:10px 16px;border-radius:10px;font:600 14px %s;text-decoration:none;%s">%s</a>'
            % (esc(url), ' rel="sponsored noopener"' if sponsored else "", FONT,
               "background:%s;color:%s" % (MINT, BG) if primary else "border:1px solid #2a303c;color:%s" % INK, esc(label)))


def build(cfg=None, tm=None, dist=None):
    cfg = cfg or config()
    tm = tm if tm is not None else i18n.load_tm(path("i18n", "en.json"))
    t = lambda s: i18n.tr_value(s, tm) if isinstance(s, str) and s else s
    dist = dist or path("dist")
    site = cfg.get("site_url", "").rstrip("/") + "/"
    meta = load("meta", {}) or {}
    now = seo.parse_ts(meta.get("updatedAt")) or dt.datetime.now(dt.timezone.utc)
    monday = (now + dt.timedelta(days=(7 - now.weekday()) % 7)).date()
    issue = "Week of %s" % seo.day(monday.isoformat())
    camp = "weekly-" + monday.isoformat()
    farms = seo.pages_of(load("farms", []))
    market = load("market", {}) or {}
    events = load("events", []) or []
    changes = load("changes", []) or []
    refs = load("refs", {}) or {}
    page = lambda p: utm(site + p["id"] + "/", camp)

    claims, _ = seo.claims_of(farms)  # seulement ce qui est ouvert : un claim annoncé n'a rien à faire dans « Claim now »
    upcoming = []
    for e in events:
        d = days_until(e.get("d"), now)
        if d is not None and -0.5 <= d <= 14:
            upcoming.append((e["d"][:10], e.get("n", ""), seo.KIND.get(e.get("k"), "Event"), t(e.get("t", "")), d))
    for p in farms:
        d = days_until(p.get("due"), now)
        if d is not None and -0.5 <= d <= 14 and not any(seo.logo_key(n) == seo.logo_key(p["n"]) and dd == p["due"][:10] for dd, n, *_ in upcoming):
            upcoming.append((p["due"][:10], p["n"], "Deadline", t(p.get("dueTxt", "")) or t(p.get("st", "")), d))
    upcoming.sort()
    top = [p for p in seo.ranked(farms) if score(p)[0] is not None and not is_over(p)][:5]
    movers = sorted((v for v in market.values() if isinstance(v.get("ch"), (int, float))), key=lambda v: -abs(v["ch"]))
    fresh = [c for c in changes if (days_until(c.get("at"), now) or 0) >= -7]

    # L'essentiel en 30 secondes
    bullets = []
    if claims:
        nxt = next((p for p in claims if p.get("due")), claims[0])
        bullets.append("<b>%d airdrop%s to claim or act on</b>%s." % (len(claims), "s" if len(claims) > 1 else "",
                       (", the next deadline is %s on %s" % (esc(t(nxt["n"])), esc(seo.when(nxt["due"])))) if nxt.get("due") else ""))
    if top:
        p = top[0]
        bullets.append("<b>Best one to farm: %s</b>, %s/100 (tier %s)." % (esc(t(p["n"])), score(p)[0], score(p)[1]))
    if movers:
        m = movers[0]
        bullets.append("<b>%s %s</b> %s over 24 hours." % (esc(m["sym"]), esc(seo.money(m["p"])), esc(seo.pct(m["ch"]))))
    if upcoming:
        bullets.append("<b>%d date%s to watch</b> in the next 14 days." % (len(upcoming), "s" if len(upcoming) > 1 else ""))

    rows = []
    rows.append('<tr><td style="padding:26px 28px 6px"><table role="presentation" width="100%%" cellpadding="0" cellspacing="0"><tr>'
                '<td style="font:700 20px %s;color:%s"><span style="color:%s">&#9632;</span> catchdrops</td>'
                '<td align="right" style="font:500 13px %s;color:%s">%s</td></tr></table></td></tr>' % (FONT, INK, MINT, MONO, MUTE, esc(issue)))
    rows.append('<tr><td style="padding:14px 28px 0"><div style="font:700 28px/1.2 %s;color:%s;letter-spacing:-.02em">The airdrop radar, this week</div>'
                '<div style="font:400 15px/1.55 %s;color:%s;margin-top:8px">What to claim, what to farm and the dates you cannot miss, checked on official sources.</div></td></tr>'
                % (FONT, INK, FONT, MUTE))
    rows.append(h2("In 30 seconds"))
    rows.append(card("".join('<div style="font:400 15px/1.6 %s;color:%s;padding:3px 0">&#8594; %s</div>' % (FONT, INK, b) for b in bullets), "#1f3a30"))

    if claims:
        rows.append(h2("Claim now", "Only claim from the official site. Fake claim pages are the most common airdrop scam."))
        for p in claims:
            d = days_until(p.get("due"), now)
            left = ("%d day%s left" % (max(0, int(d)), "" if int(d) == 1 else "s")) if d is not None and d >= 0 else ""
            rows.append(card('<table role="presentation" width="100%%" cellpadding="0" cellspacing="0"><tr><td style="font:600 17px %s;color:%s">%s</td>'
                             '<td align="right" style="font:600 13px %s;color:%s">%s</td></tr></table>'
                             '<div style="font:400 14px/1.55 %s;color:%s;margin:6px 0 12px">%s%s</div>%s' % (
                                 FONT, INK, esc(t(p["n"])), MONO, PINK, esc(left), FONT, MUTE, esc(t(p.get("st", ""))),
                                 (" · deadline " + esc(seo.when(p["due"]))) if p.get("due") else "", btn("How to claim safely" if p.get("due") else "See what to do", page(p))), "#3a1f28"))

    if upcoming:
        rows.append(h2("Next 14 days"))
        lines = "".join('<tr><td style="padding:7px 0;border-bottom:1px solid %s;font:600 13px %s;color:%s;white-space:nowrap;vertical-align:top">%s</td>'
                        '<td style="padding:7px 0 7px 14px;border-bottom:1px solid %s;font:400 14px/1.5 %s;color:%s"><b>%s</b> · %s<br><span style="color:%s">%s</span></td></tr>' % (
                            LINE, MONO, AMBER, esc(seo.day(d0)[:6]), LINE, FONT, INK, esc(t(n)), esc(k), MUTE, esc(what))
                        for d0, n, k, what, _ in upcoming[:8])
        rows.append(card('<table role="presentation" width="100%%" cellpadding="0" cellspacing="0">%s</table>' % lines))

    if top:
        rows.append(h2("Top 5 to farm", "Ranked by our score: token certainty, generosity, expected value, timing, cost and risk."))
        for i, p in enumerate(top):
            sc, tier = score(p)
            r = refs.get(p["id"])
            ref = r and seo.ref_ok(p, r)
            mk = market.get(p["id"])
            rows.append(card('<table role="presentation" width="100%%" cellpadding="0" cellspacing="0"><tr>'
                             '<td width="44" style="font:700 26px %s;color:%s;vertical-align:top">%d</td>'
                             '<td style="vertical-align:top"><div style="font:600 17px %s;color:%s">%s%s</div>'
                             '<div style="font:400 14px/1.55 %s;color:%s;margin:4px 0 10px">%s</div>%s%s</td>'
                             '<td width="64" align="right" style="vertical-align:top"><div style="font:700 24px %s;color:%s">%s</div>'
                             '<div style="font:500 12px %s;color:%s">tier %s</div></td></tr></table>' % (
                                 MONO, "#2a303c", i + 1, FONT, INK, esc(t(p["n"])),
                                 (' <span style="font:600 12px %s;color:%s">%s %s</span>' % (MONO, MINT, esc(mk["sym"]), esc(seo.money(mk["p"])))) if mk else "",
                                 FONT, MUTE, esc(seo.clip(t(p.get("sum", "")), 170)), btn("Read the guide", page(p), False),
                                 ('&nbsp;&nbsp;' + btn("Join with our link", r["url"], True, sponsored=True)) if ref else "",
                                 FONT, seo.TIER_COL.get(tier, MINT), sc, MONO, MUTE, tier)))

    if movers:
        rows.append(h2("Market pulse", "Tokens from airdrops we track, refreshed hourly on the site."))
        cells = "".join('<td width="33%%" style="padding:4px"><table role="presentation" width="100%%" cellpadding="0" cellspacing="0" style="background:%s;border:1px solid %s;border-radius:12px">'
                        '<tr><td style="padding:12px 8px"><div style="font:600 13px %s;color:%s">%s</div><div style="font:700 17px %s;color:%s;margin:2px 0">%s</div>'
                        '<div style="font:600 13px %s;color:%s">%s</div><div style="font:400 12px %s;color:%s;margin-top:4px">FDV %s</div></td></tr></table></td>' % (
                            CARD, LINE, MONO, MUTE, esc(m["sym"]), FONT, INK, esc(seo.money(m["p"])), MONO, MINT if m["ch"] >= 0 else PINK,
                            esc(seo.pct(m["ch"])), FONT, MUTE, esc(seo.money(m.get("fdv"))))
                        for m in movers[:6])
        cells = re.sub(r"((?:<td width=\"33%\".*?</table></td>){3})", r"\1</tr><tr>", cells, count=1)
        rows.append('<tr><td style="padding:4px 22px"><table role="presentation" width="100%%" cellpadding="0" cellspacing="0"><tr>%s</tr></table></td></tr>' % cells)

    if fresh:
        rows.append(h2("Spotted by the radar", "Raw signals from our robot: not checked yet, do your own research."))
        items = []
        for c in fresh[:5]:
            if c.get("type") == "new_protocol":
                items.append("<b>%s</b>: new %s protocol on %s, no token yet (%s TVL)." % (esc(c["n"]), esc(c.get("cat", "")), esc(c.get("ch", "")), esc(seo.money((c.get("tvl") or 0) * 1e6))))
            elif c.get("type") == "token_launched":
                items.append("<b>%s</b> launched its token %s: early users may have been rewarded." % (esc(c["n"]), esc(c.get("sym", ""))))
        if items:
            rows.append(card("".join('<div style="font:400 14px/1.6 %s;color:%s;padding:3px 0">&#8226; %s</div>' % (FONT, INK, x) for x in items)))

    rows.append(h2("Safety tip of the week"))
    rows.append(card('<div style="font:400 15px/1.6 %s;color:%s">%s</div>' % (FONT, INK, esc(TIPS[monday.isocalendar()[1] % len(TIPS)])), "#3a3220"))
    rows.append('<tr><td align="center" style="padding:28px 28px 8px">%s&nbsp;&nbsp;%s</td></tr>' % (
        btn("Open the live radar", utm(site, camp)), btn("Track my points", utm(site + "#espace", camp), False)))
    rows.append('<tr><td style="padding:24px 28px 34px;font:400 12px/1.6 %s;color:%s;text-align:center">'
                'You get this email because you subscribed on catchdrops.xyz. Not financial advice: do your own research.<br>'
                '“Join with our link” buttons are referral links: catchdrops may earn a reward, at no cost to you. They never change scores or rankings.<br>'
                '<a href="https://x.com/%s" style="color:%s">@%s</a> · <a href="{{ unsubscribe }}" style="color:%s">Unsubscribe</a></td></tr>' % (
                    FONT, MUTE, esc(cfg.get("x_handle", "catchdrops")), MUTE, esc(cfg.get("x_handle", "catchdrops")), MUTE))

    pre = " · ".join(re.sub(r"<[^>]+>", "", b) for b in bullets[:2])
    email = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
             '<meta name="color-scheme" content="dark"><meta name="supported-color-schemes" content="dark"><title>catchdrops · %s</title></head>'
             '<body style="margin:0;padding:0;background:%s">'
             '<div style="display:none;max-height:0;overflow:hidden;opacity:0">%s</div>'
             '<table role="presentation" width="100%%" cellpadding="0" cellspacing="0" bgcolor="%s" style="background:%s"><tr><td align="center" style="padding:20px 10px">'
             '<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%%;background:%s;border:1px solid %s;border-radius:20px">%s</table>'
             '</td></tr></table></body></html>\n') % (esc(issue), BG, esc(pre), BG, BG, "#090b10", LINE, "".join(rows))
    os.makedirs(path("build"), exist_ok=True)
    open(path("build", "newsletter-email.html"), "w", encoding="utf-8").write(email)
    web = email.replace('<a href="{{ unsubscribe }}" style="color:%s">Unsubscribe</a>' % MUTE, '<a href="%s" style="color:%s">Subscribe</a>' % (site, MUTE))
    web = web.replace("<head>", '<head><meta name="robots" content="noindex">', 1)
    os.makedirs(os.path.join(dist, "newsletter"), exist_ok=True)
    open(os.path.join(dist, "newsletter", "index.html"), "w", encoding="utf-8").write(web)
    subject = "%s · %s" % (issue, re.sub(r"<[^>]+>", "", bullets[0]) if bullets else "the airdrop radar")
    return subject


if __name__ == "__main__":
    print(build())
