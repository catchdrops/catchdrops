#!/usr/bin/env python3
"""Référencement et partage, appelé par build.py (tout est écrit dans dist/) :
  dist/<id>/index.html   une page par fiche, en anglais, lisible sans JavaScript (moteurs de recherche, aperçus)
  dist/og/<id>.png       image d'aperçu 1200 × 630 de la fiche (X, Telegram, Discord…)
  dist/og.png            image d'aperçu du site
  dist/sitemap.xml et dist/robots.txt
Les textes des fiches sont traduits avec i18n/en.json, comme le site ; les libellés des pages sont écrits en anglais ici."""
import base64
import datetime as dt
import html as H
import json
import math
import os
import re

import i18n
from common import load, logo_key, path, score

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:  # sans Pillow : pages et sitemap quand même, sans images d'aperçu
    Image = None

TIER_COL = {"claim": "#ff5c7a", "S": "#ffc65c", "A": "#3dffb0", "B": "#a78bfa", "C": "#646c7e"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500;600&display=swap" rel="stylesheet">\n')
SOCIAL = re.compile(r"^(x|twitter)\.com$")
RESERVED = {"fr", "og", "logos", "assets"}


def pages_of(farms):
    """Fiches qui ont leur page : identifiant simple, sans collision avec les dossiers du site."""
    return [p for p in farms if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", str(p.get("id", ""))) and p["id"] not in RESERVED]


# ------------------------------------------------------------------ formats (anglais)
def esc(s):
    return H.escape("" if s is None else str(s), quote=True)


def money(v):
    if v is None or not isinstance(v, (int, float)) or not math.isfinite(v):
        return "—"
    a, s = abs(v), "−" if v < 0 else ""
    if a >= 1e9:
        return "%s$%.1fB" % (s, a / 1e9)
    if a >= 1e6:
        return "%s$%.1fM" % (s, a / 1e6)
    if a >= 100:
        return "%s$%s" % (s, format(round(a), ","))
    if a >= 1:
        return "%s$%.2f" % (s, a)
    if a == 0:
        return "$0"
    return "%s$%.*f" % (s, max(2, 2 - math.floor(math.log10(a))), a)


def pct(v):
    return "" if not isinstance(v, (int, float)) else "%s%.1f%%" % ("+" if v > 0 else "−" if v < 0 else "", abs(v))


def parse_ts(s):
    try:
        return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def day(s):
    d = parse_ts(s) if s and len(str(s)) > 10 else None
    if d is None:
        try:
            d = dt.datetime.strptime(str(s)[:10], "%Y-%m-%d")
        except (TypeError, ValueError):
            return ""
    return "%s %d, %d" % (MONTHS[d.month - 1], d.day, d.year)


def when(s):
    d = parse_ts(s)
    if not d:
        return day(s)
    d = d.astimezone(dt.timezone.utc)
    return day(s) + ("" if (d.hour, d.minute) == (0, 0) else ", %02d:%02d UTC" % (d.hour, d.minute))


def clip(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if len(s) <= n:
        return s
    cut = s[:n - 1].rsplit(" ", 1)[0].rstrip(",;:·—- ")
    return cut + "…"


def host(u):
    m = re.match(r"^https?://([^/?#:]+)", str(u or ""))
    return re.sub(r"^www\.", "", m.group(1).lower()) if m else ""


def root(h):
    return ".".join(h.split(".")[-2:])


def ref_ok(p, r):
    """Même garde-fou que le site : le lien de parrainage doit être sur le domaine d'un lien officiel de la fiche."""
    if not isinstance(r, dict) or not str(r.get("url", "")).startswith("https://"):
        return False
    off = [host(l[1]) for l in p.get("links") or [] if len(l) > 1]
    off = [o for o in off if o and not SOCIAL.match(o)]
    return not off or any(root(o) == root(host(r["url"])) for o in off)


def meta_tags(title, desc, url, image, cfg, kind="website"):
    x = cfg.get("x_handle", "")
    tags = [("property", "og:type", kind), ("property", "og:site_name", cfg.get("site_name", "catchdrops")), ("property", "og:title", title),
            ("property", "og:description", desc), ("property", "og:url", url)]
    if image:
        tags += [("property", "og:image", image), ("property", "og:image:width", "1200"), ("property", "og:image:height", "630"),
                 ("property", "og:image:alt", title)]
    tags += [("name", "twitter:card", "summary_large_image" if image else "summary"), ("name", "twitter:title", title),
             ("name", "twitter:description", desc)]
    if image:
        tags.append(("name", "twitter:image", image))
    if x:
        tags.append(("name", "twitter:site", "@" + x))
    return "".join('<meta %s="%s" content="%s">\n' % (a, k, esc(v)) for a, k, v in tags)


# ------------------------------------------------------------------ images d'aperçu (Pillow)
def rgb(hx):
    hx = hx.lstrip("#")
    return tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))


BG, CARD, INK, MUTE, MINT = (6, 7, 11), (13, 16, 22), (244, 246, 250), (142, 151, 171), (61, 255, 176)


def font(w, size):
    return ImageFont.truetype(path("assets", "fonts", "Inter-%s.otf" % w), size)


def mark_paths(favicon_svg):
    """Les carrés du logo pixel (favicon du site) : [(couleur, [polygone, …]), …] dans une grille de 14."""
    out = []
    for d, fill in re.findall(r"<path d='([^']+)' fill='(#[0-9a-fA-F]{6})'", favicon_svg or ""):
        polys, cur, x, y = [], [], 0.0, 0.0
        for cmd, args in re.findall(r"([MmHhVvZz])([^MmHhVvZz]*)", d):
            nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", args)]
            if cmd == "M":
                x, y = nums[0], nums[1]
                cur = [(x, y)]
            elif cmd == "h":
                x += nums[0]
                cur.append((x, y))
            elif cmd == "v":
                y += nums[0]
                cur.append((x, y))
            elif cmd in "Zz" and cur:
                polys.append(cur)
                cur = []
        out.append((rgb(fill), polys))
    return out


def draw_mark(dr, marks, x, y, s):
    for col, polys in marks:
        for poly in polys:
            dr.polygon([(x + px * s, y + py * s) for px, py in poly], fill=col)


def fit(dr, text, w, max_w, start, low):
    size = start
    while size > low and dr.textlength(text, font=font(w, size)) > max_w:
        size -= 2
    f = font(w, size)
    if dr.textlength(text, font=f) > max_w:
        while text and dr.textlength(text + "…", font=f) > max_w:
            text = text[:-1]
        text = text.rstrip() + "…"
    return text, f


def wrap(dr, text, f, max_w, lines=2):
    words, out, cur = str(text).split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if dr.textlength(t, font=f) <= max_w:
            cur = t
            continue
        if cur:
            out.append(cur)
        cur = wd
        if len(out) == lines:
            break
    if cur and len(out) < lines:
        out.append(cur)
    if len(out) == lines and " ".join(out) != " ".join(words):
        last = out[-1]
        while last and dr.textlength(last + "…", font=f) > max_w:
            last = last[:-1]
        out[-1] = last.rstrip(" ,;:·") + "…"
    return out


def canvas(glow):
    im = Image.new("RGB", (1200, 630), BG)
    layer = Image.new("RGB", (1200, 630), BG)
    ImageDraw.Draw(layer).ellipse([760, -260, 1460, 420], fill=tuple(int(c * 0.22 + b * 0.78) for c, b in zip(glow, BG)))
    im = Image.blend(im, layer.filter(ImageFilter.GaussianBlur(110)), 1.0)
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([20, 20, 1179, 609], radius=36, outline=(30, 34, 44), width=2)
    return im, dr


def brand(dr, marks, cfg):
    draw_mark(dr, marks, 64, 58, 4)
    dr.text((136, 56), cfg.get("site_name", "catchdrops"), font=font("Bold", 34), fill=INK)
    dr.text((137, 98), "the crypto airdrop radar", font=font("Medium", 21), fill=MUTE)


def logo_img(p, size):
    f = path("site", "logos", logo_key(p.get("n", "")) + ".webp")
    if not os.path.exists(f):
        return None
    try:
        im = Image.open(f).convert("RGBA").resize((size, size), Image.LANCZOS)
    except OSError:
        return None
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=size // 4, fill=255)
    im.putalpha(mask)
    return im


def og_fiche(p, t, marks, cfg, mk, out):
    sc, tier = score(p)
    col = rgb(TIER_COL.get(tier, "#646c7e"))
    im, dr = canvas(col)
    brand(dr, marks, cfg)
    if p.get("ver"):
        v = "Verified " + day(p["ver"])
        dr.text((1136 - dr.textlength(v, font=font("Medium", 21)), 64), v, font=font("Medium", 21), fill=MUTE)
    lg = logo_img(p, 132)
    x0 = 64
    if lg:
        im.paste(lg, (64, 196), lg)
        x0 = 222
    right = 840
    if sc is not None:
        right = min(right, 1136 - 96 - dr.textlength(str(sc), font=font("Bold", 150)) - 28)
    name, fn = fit(dr, t(p["n"]), "Bold", right - x0, 66, 40)
    dr.text((x0, 196), name, font=fn, fill=INK)
    tk = str(p.get("tk") or "")
    if tk and tk != "—":
        ft = font("SemiBold", 24)
        w = dr.textlength(tk, font=ft)
        dr.rounded_rectangle([x0, 290, x0 + w + 30, 328], radius=19, outline=(61, 255, 176), width=2)
        dr.text((x0 + 15, 293), tk, font=ft, fill=MINT)
    fs = font("Medium", 30)
    y = 372
    dr.ellipse([64, y + 11, 80, y + 27], fill=col)
    for ln in wrap(dr, t(p.get("st", "")), fs, 720, 2):
        dr.text((96, y), ln, font=fs, fill=INK)
        y += 42
    if sc is not None:
        fb = font("Bold", 150)
        s = str(sc)
        w = dr.textlength(s, font=fb)
        dr.text((1136 - w - 96, 168), s, font=fb, fill=col)
        dr.text((1136 - 88, 268), "/100", font=font("Medium", 32), fill=MUTE)
        lab = "Tier " + tier
        fl = font("SemiBold", 30)
        dr.text((1136 - dr.textlength(lab, font=fl), 350), lab, font=fl, fill=INK)
    else:
        lab, fl = "ACTION NEEDED", font("Bold", 30)
        w = dr.textlength(lab, font=fl)
        dr.rounded_rectangle([1136 - w - 36, 196, 1136, 248], radius=26, fill=col)
        dr.text((1136 - w - 18, 205), lab, font=fl, fill=BG)
        if p.get("due"):
            d = "Deadline " + day(p["due"])
            fd = font("Medium", 26)
            dr.text((1136 - dr.textlength(d, font=fd), 268), d, font=fd, fill=INK)
    dr.line([64, 520, 1136, 520], fill=(30, 34, 44), width=2)
    if mk:
        line = "%s %s" % (mk["sym"], money(mk["p"])) + ("  ·  %s (24h)" % pct(mk["ch"]) if isinstance(mk.get("ch"), (int, float)) else "") + \
               ("  ·  FDV %s" % money(mk["fdv"]) if mk.get("fdv") else "")
        dr.text((64, 548), line, font=font("SemiBold", 27), fill=INK)
    else:
        dr.text((64, 548), "Score, deadlines and how to farm it", font=font("SemiBold", 27), fill=INK)
    u = "%s/%s" % (cfg.get("domain", "catchdrops.xyz"), p["id"])
    fu = font("Medium", 25)
    dr.text((1136 - dr.textlength(u, font=fu), 551), u, font=fu, fill=MUTE)
    im.save(out, "PNG", optimize=True)


def og_site(farms, t, marks, cfg, out):
    im, dr = canvas(MINT)
    draw_mark(dr, marks, 64, 64, 9)
    dr.text((64, 214), cfg.get("site_name", "catchdrops"), font=font("Bold", 92), fill=INK)
    dr.text((68, 324), "The crypto airdrop radar", font=font("SemiBold", 40), fill=MINT)
    n = len(farms)
    dr.text((68, 386), "%d airdrop programs scored, with live prices, deadlines and how to farm them." % n, font=font("Medium", 27), fill=MUTE)
    top = sorted([p for p in farms if score(p)[0] is not None], key=lambda p: -score(p)[0])[:4]
    x, y, fc = 64, 470, font("SemiBold", 25)
    for p in top:
        sc, tier = score(p)
        lab = "%s · %s" % (t(p["n"]).split(" — ")[0], sc)
        w = dr.textlength(lab, font=fc)
        if x + w + 64 > 1136:
            break
        dr.rounded_rectangle([x, y, x + w + 52, y + 52], radius=26, fill=CARD, outline=(40, 46, 58), width=2)
        dr.ellipse([x + 18, y + 19, x + 32, y + 33], fill=rgb(TIER_COL[tier]))
        dr.text((x + 40, y + 11), lab, font=fc, fill=INK)
        x += w + 70
    u = cfg.get("domain", "catchdrops.xyz")
    fu = font("Medium", 25)
    dr.text((1136 - dr.textlength(u, font=fu), 72), u, font=fu, fill=MUTE)
    im.save(out, "PNG", optimize=True)


# ------------------------------------------------------------------ pages des fiches
CSS = """:root{color-scheme:dark;--bg:#06070b;--card:#0d1016;--line:rgba(255,255,255,.075);--line2:rgba(255,255,255,.14);--ink:#f4f6fa;--mute:#8e97ab;--mint:#3dffb0;--pink:#ff5c7a;--amber:#ffc65c}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Geist,system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--mint)}.wrap{max-width:980px;margin:0 auto;padding:0 20px}
.top{position:sticky;top:0;z-index:2;background:rgba(6,7,11,.88);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.top .wrap{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:62px}
.brand{display:inline-flex;align-items:center;gap:10px;color:var(--ink);text-decoration:none;font-weight:600;font-size:18px}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:42px;padding:0 16px;border-radius:12px;border:1px solid var(--line2);background:var(--card);color:var(--ink);font-weight:600;text-decoration:none;white-space:nowrap}
.btn:hover{border-color:var(--mint)}.btn.pri{background:var(--mint);border-color:var(--mint);color:#06070b}
.crumbs{margin:22px 0 14px;font-size:14px;color:var(--mute)}.crumbs a{color:var(--mute);text-decoration:none}.crumbs a:hover{color:var(--mint)}
.hero{display:flex;flex-wrap:wrap;align-items:center;gap:16px 20px}.hero img{width:76px;height:76px;border-radius:20px;flex:none}
.meta{margin:0 0 4px;color:var(--mute);font-size:14px}.hero h1{margin:0;font-size:clamp(30px,5.4vw,46px);line-height:1.08;letter-spacing:-.035em}
.tk{display:inline-block;margin-left:10px;padding:2px 11px;border:1px solid rgba(61,255,176,.4);border-radius:999px;color:var(--mint);font:600 15px "Geist Mono",monospace;vertical-align:middle;letter-spacing:0}
.st{display:inline-flex;align-items:center;gap:9px;margin:8px 0 0;font-weight:500}.st i{width:10px;height:10px;border-radius:50%;flex:none}
.score{margin-left:auto;text-align:right}.score b{display:block;font-size:52px;line-height:1;letter-spacing:-.05em}.score span{color:var(--mute);font-size:14px}
.sum{font-size:19px;line-height:1.55;margin:20px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px;margin:14px 0}
.fact b,.lab{display:block;color:var(--mute);font:500 13px "Geist Mono",monospace;margin-bottom:5px}
.mk{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 26px;margin:10px 0 2px}.mk .big{font-size:26px;font-weight:600;letter-spacing:-.02em}
.up{color:var(--mint)}.dn{color:var(--pink)}
.ref{border-color:rgba(255,198,92,.38);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;margin:14px 0}
.ref .tag{display:inline-block;margin-bottom:4px;padding:1px 9px;border-radius:999px;background:rgba(255,198,92,.14);color:var(--amber);font:600 12px "Geist Mono",monospace}
.ref b{display:block}.ref p{margin:4px 0 0;color:var(--mute);font-size:13px}
.code{font:600 15px "Geist Mono",monospace;color:var(--ink)}
h2{font-size:21px;margin:30px 0 10px;letter-spacing:-.015em}
ul,ol{padding-left:20px;margin:0}li{margin:5px 0}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:4px 28px}
.note{color:var(--mute);font-size:14px}.src li{font-size:15px}
.cta{display:flex;flex-wrap:wrap;gap:10px;margin:30px 0}
.more{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
.more a{display:block;padding:12px 14px;border:1px solid var(--line);border-radius:14px;background:var(--card);color:var(--ink);text-decoration:none}
.more a:hover{border-color:var(--mint)}.more span{display:block;color:var(--mute);font-size:13px}
footer{margin-top:44px;border-top:1px solid var(--line);padding:26px 0 44px;color:var(--mute);font-size:14px}footer p{margin:6px 0}
@media(max-width:600px){.score{margin-left:0;text-align:left}.top .btn{min-height:38px;padding:0 12px;font-size:14px}}"""

MARK_SVG = ('<svg width="26" height="26" viewBox="0 0 14 14" shape-rendering="crispEdges" aria-hidden="true">'
            '<path d="M3 1h8v1h1v1h1v8h-1v1h-1v1h-8v-1h-1v-1h-1v-8h1v-1h1z" fill="#3dffb0"/><path d="M3 12h8v1h-8zM12 3h1v8h-1zM11 11h1v1h-1z" fill="#1fbf8a"/>'
            '<path d="M6 2h2v2h-2zM5 4h4v2h-4zM4 6h6v3h-6zM5 9h4v1h-4z" fill="#06070b"/></svg>')


def logo_data(p):
    f = path("site", "logos", logo_key(p.get("n", "")) + ".webp")
    return "data:image/webp;base64," + base64.b64encode(open(f, "rb").read()).decode() if os.path.exists(f) else ""


def fiche_html(p, ctx):
    t, cfg, site = ctx["t"], ctx["cfg"], ctx["site"]
    sc, tier = score(p)
    name, st = t(p["n"]), t(p.get("st", ""))
    url = site + p["id"] + "/"
    claim = sc is None
    title = ("%s airdrop: claim deadline and how to claim safely" if claim else "%s airdrop: status, score and how to farm it") % name
    desc = clip("%s %s." % (t(p.get("sum", "")), st if claim else "%s · score %s/100, tier %s" % (st, sc, tier)), 158)
    img = site + "og/" + p["id"] + ".png" if ctx["images"] else ""
    mk = ctx["market"].get(p["id"])
    col = TIER_COL.get(tier, "#646c7e")
    facts = [("Allocation", p.get("allocTxt")), ("Raise and investors", p.get("fundTxt")), ("Valuation", p.get("valoTxt")),
             ("Points", p.get("pts")), ("Deadline", p.get("dueTxt")), ("Cost", p.get("cost"))]
    if p.get("due"):
        facts[4] = ("Deadline", "%s (%s)" % (t(p.get("dueTxt") or ""), when(p["due"])) if p.get("dueTxt") else when(p["due"]))
    li = lambda xs: "".join("<li>%s</li>" % esc(t(x)) for x in xs or [])
    links = "".join('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a> <span class="note">%s</span></li>' % (esc(l[1]), esc(t(l[0])), esc(host(l[1])))
                    for l in p.get("links") or [] if len(l) > 1)
    src = "".join('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></li>' % (esc(l[1]), esc(t(l[0]))) for l in p.get("src") or [] if len(l) > 1)
    r = ctx["refs"].get(p["id"])
    ref = ""
    if r and ref_ok(p, r):
        ref = ('<div class="card ref"><div><span class="tag">Referral link</span><b>Join %s</b><p>%s%s</p><p>catchdrops may earn a reward if you sign up with it, '
               'at no extra cost to you. It never changes the score or the ranking.</p></div>'
               '<a class="btn pri" href="%s" target="_blank" rel="sponsored noopener">Open %s ↗</a></div>') % (
            esc(name), ("Code <span class=\"code\">%s</span>" % esc(r["code"])) if r.get("code") else esc(host(r["url"])),
            (" · " + esc(r["bonus"])) if r.get("bonus") else "", esc(r["url"]), esc(host(r["url"])))
    mkt = ""
    if mk:
        mkt = ('<div class="card"><span class="lab">Live price · %s, refreshed hourly</span><div class="mk"><span class="big">%s %s</span>%s'
               '<span><span class="lab">Market cap</span>%s</span><span><span class="lab">FDV</span>%s</span></div></div>') % (
            esc(mk.get("src", "")), esc(mk["sym"]), esc(money(mk["p"])),
            ('<span class="%s">%s (24h)</span>' % ("up" if mk["ch"] >= 0 else "dn", esc(pct(mk["ch"])))) if isinstance(mk.get("ch"), (int, float)) else "",
            esc(money(mk.get("mc"))), esc(money(mk.get("fdv"))))
    others = sorted((q for q in ctx["farms"] if q["id"] != p["id"]), key=lambda q: (score(q)[0] is not None, -(score(q)[0] or 0)))[:8]
    more = "".join('<a href="../%s/">%s<span>%s</span></a>' % (esc(q["id"]), esc(t(q["n"])), esc(t(q.get("st", "")))) for q in others)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": cfg.get("site_name", "catchdrops"), "item": site},
        {"@type": "ListItem", "position": 2, "name": "Airdrops", "item": site + "#farms"},
        {"@type": "ListItem", "position": 3, "name": name + " airdrop", "item": url}]}
    head = ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>%s · %s</title>\n<meta name="description" content="%s">\n<link rel="canonical" href="%s">\n%s%s'
            '<meta name="theme-color" content="#06070b">\n%s<style>%s</style>\n%s'
            '<script type="application/ld+json">%s</script>\n</head>\n') % (
        esc(title), esc(cfg.get("site_name", "catchdrops")), esc(desc), esc(url), meta_tags(title, desc, url, img, cfg, "article"),
        ('<link rel="icon" href="%s">\n' % esc(ctx["favicon"])) if ctx["favicon"] else "", FONTS, CSS, ctx["analytics"],
        json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"))
    logo = logo_data(p)
    body = ('<body>\n<header class="top"><div class="wrap"><a class="brand" href="../">%s<span>%s</span></a>'
            '<a class="btn pri" href="../#%s">Open the live radar</a></div></header>\n<main class="wrap">\n'
            '<nav class="crumbs" aria-label="Breadcrumb"><a href="../">Home</a> › <a href="../#farms">Airdrops</a> › %s</nav>\n'
            '<div class="hero">%s<div><p class="meta">%s</p><h1>%s airdrop%s</h1><p class="st"><i style="background:%s"></i>%s</p></div>'
            '<div class="score">%s</div></div>\n<p class="sum">%s</p>\n%s%s'
            '<div class="grid">%s</div>\n'
            '<div class="cols"><section><h2>How to farm it</h2><ol>%s</ol></section><section><h2>Risks</h2><ul>%s</ul></section></div>\n'
            '<div class="cols"><section><h2>Official links</h2><ul>%s</ul><p class="note">Always check the address before you connect a wallet.</p></section>'
            '<section><h2>Sources</h2><ul class="src">%s</ul><p class="note">%s</p></section></div>\n'
            '<div class="cta"><a class="btn pri" href="../#%s">Open it in the radar</a><a class="btn" href="../#espace">Track my points</a>'
            '<a class="btn" href="../#calendrier">All deadlines</a></div>\n'
            '<h2>Other airdrops to farm</h2><div class="more">%s</div>\n</main>\n'
            '<footer><div class="wrap"><p><b>%s</b>: the crypto airdrop radar. Every page shows the date it was last checked. Not financial advice.</p>'
            '<p>Some “Join” links are referral links: catchdrops may earn a reward if you sign up with them. They never change scores or rankings.</p>'
            '<p>Logos belong to their respective projects and are only used to identify them. Contact: %s</p></div></footer>\n</body>\n</html>\n') % (
        MARK_SVG, esc(cfg.get("site_name", "catchdrops")), esc(p["id"]), esc(name),
        ('<img src="%s" alt="" width="76" height="76">' % logo) if logo else "",
        esc(" · ".join(x for x in (t(p.get("cat", "")), t(p.get("ch", ""))) if x and x != "—")), esc(name),
        ('<span class="tk">%s</span>' % esc(p["tk"])) if p.get("tk") and p["tk"] != "—" else "", col, esc(st),
        ("<b style=\"color:%s\">%s</b><span>out of 100 · tier %s</span>" % (col, sc, tier)) if not claim else
        ('<b style="color:%s;font-size:26px">Action needed</b><span>%s</span>' % (col, esc(when(p["due"]) if p.get("due") else t(p.get("dueS", ""))))),
        esc(t(p.get("sum", ""))), mkt, ref,
        "".join('<div class="card fact"><b>%s</b>%s</div>' % (k, esc(t(v) if v else "—")) for k, v in facts),
        li(p.get("todo")), li(p.get("risks")), links or '<li>No verified link here yet: go through the official X account and docs.</li>', src,
        ("Last verified: " + day(p["ver"])) if p.get("ver") else "", esc(p["id"]), more,
        esc(cfg.get("site_name", "catchdrops")), esc(cfg.get("contact", "contact@catchdrops.xyz")))
    return head + body


def fiche_index(farms, t):
    """Liens vers toutes les pages de fiches, pour le pied de page du site (exploration par les moteurs de recherche)."""
    return " ".join('<a href="%s/">%s</a>' % (esc(p["id"]), esc(t(p["n"]))) for p in sorted(pages_of(farms), key=lambda p: t(p["n"]).lower()))


def build(cfg, tm, dist, analytics="", favicon="", favicon_svg=""):
    """Écrit les pages des fiches, les images d'aperçu, sitemap.xml et robots.txt. Renvoie (nombre de pages, images ou non)."""
    farms = pages_of(load("farms", []))
    t = lambda s: i18n.tr_value(s, tm) if isinstance(s, str) and s else s
    site = cfg.get("site_url", "").rstrip("/") + "/"
    images = Image is not None and os.path.exists(path("assets", "fonts", "Inter-Bold.otf"))
    ctx = {"t": t, "cfg": cfg, "site": site, "images": images, "farms": farms, "market": load("market", {}) or {}, "refs": load("refs", {}) or {},
           "analytics": analytics, "favicon": favicon}
    marks = mark_paths(favicon_svg) if images else []
    if images:
        os.makedirs(os.path.join(dist, "og"), exist_ok=True)
        og_site(farms, t, marks, cfg, os.path.join(dist, "og.png"))
    for p in farms:
        d = os.path.join(dist, p["id"])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(fiche_html(p, ctx))
        if images:
            og_fiche(p, t, marks, cfg, ctx["market"].get(p["id"]), os.path.join(dist, "og", p["id"] + ".png"))
    meta = load("meta", {}) or {}
    today = (meta.get("updatedAt") or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"))[:10]
    urls = [(site, today, "hourly", "1.0")] + [(site + p["id"] + "/", (p.get("ver") or today)[:10], "daily", "0.8") for p in farms]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        "<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>%s</changefreq><priority>%s</priority></url>\n" % (esc(u), m, c, pr) for u, m, c, pr in urls) + "</urlset>\n"
    open(os.path.join(dist, "sitemap.xml"), "w", encoding="utf-8").write(sm)
    open(os.path.join(dist, "robots.txt"), "w", encoding="utf-8").write("User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % site)
    return len(farms), images
