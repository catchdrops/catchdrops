#!/usr/bin/env python3
"""Référencement et partage, appelé par build.py (tout est écrit dans dist/) :
  dist/<id>/index.html   une page par fiche, en anglais, lisible sans JavaScript (moteurs de recherche, aperçus)
  dist/og/<id>.png       image d'aperçu 1200 × 630 de la fiche (X, Telegram, Discord…)
  dist/og.png            image d'aperçu du site
  dist/airdrops/, claim/, calendar/, testnets/, no-token-protocols/, <catégorie>-airdrops/   pages thématiques
  dist/guides/, how-to-farm-airdrops/, fake-airdrop-claims/   articles (textes dans articles.py)
  dist/sitemap.xml, dist/robots.txt, dist/llms.txt, dist/logo.png
Les textes des fiches sont traduits avec i18n/en.json, comme le site ; les libellés des pages sont écrits en anglais ici."""
import base64
import datetime as dt
import html as H
import json
import math
import os
import re

import fonts
import i18n
from common import claim_open, is_claim, is_over, load, logo_key, path, score

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:  # sans Pillow : pages et sitemap quand même, sans images d'aperçu
    Image = None

TIER_COL = {"claim": "#ff5c7a", "S": "#ffc65c", "A": "#3dffb0", "B": "#a78bfa", "C": "#646c7e"}
SOON = "#ffc65c"  # récompense annoncée, claim pas encore ouvert
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FONTS = fonts.head(("Geist", "Geist Mono"))  # servies par le site (dist/fonts/), plus par Google Fonts
SOCIAL = re.compile(r"^(x|twitter)\.com$")
RESERVED = {"fr", "og", "logos", "assets", "fonts", "methodology", "past-airdrops", "guides", "how-to-farm-airdrops", "fake-airdrop-claims", "airdrop-checker"}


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
    soon = sc is None and not claim_open(p)
    col = rgb(SOON if soon else TIER_COL.get(tier, "#646c7e"))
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
        lab, fl = "CLAIM NOT OPEN YET" if soon else "ACTION NEEDED", font("Bold", 30)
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


def og_article(title, text, marks, cfg, out, foot="Free guide, checked on official sources", sub="guides"):
    im, dr = canvas(MINT)
    brand(dr, marks, cfg)
    y = 190
    for ln in wrap(dr, title, font("Bold", 62), 1060, 3):
        dr.text((64, y), ln, font=font("Bold", 62), fill=INK)
        y += 74
    y += 18
    for ln in wrap(dr, text, font("Medium", 28), 1000, 2):
        dr.text((66, y), ln, font=font("Medium", 28), fill=MUTE)
        y += 40
    dr.line([64, 520, 1136, 520], fill=(30, 34, 44), width=2)
    dr.text((64, 548), foot, font=font("SemiBold", 27), fill=INK)
    u = cfg.get("domain", "catchdrops.xyz") + "/" + sub
    dr.text((1136 - dr.textlength(u, font=font("Medium", 25)), 551), u, font=font("Medium", 25), fill=MUTE)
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



NL_CSS = (".nl{max-width:640px;margin:26px auto;padding:20px 22px;border:1px solid rgba(61,255,176,.3);border-radius:18px;background:#0d1016;text-align:left;color:#f4f6fa}"
          ".nl h3{margin:0 0 4px;font-size:19px;letter-spacing:-.01em}.nl p{margin:0 0 12px;color:#8e97ab;font-size:14px;line-height:1.5}"
          ".nl form{display:flex;flex-wrap:wrap;gap:10px}.nl input[type=email]{flex:1 1 220px;min-height:44px;padding:0 14px;border-radius:12px;border:1px solid rgba(255,255,255,.14);"
          "background:#06070b;color:#f4f6fa;font:inherit;font-size:15px}.nl input[type=email]:focus{outline:2px solid #3dffb0;outline-offset:1px}"
          ".nl button{min-height:44px;padding:0 18px;border-radius:12px;border:0;background:#3dffb0;color:#06070b;font:inherit;font-weight:600;cursor:pointer}"
          ".nl button:disabled{opacity:.6;cursor:default}.nl label{display:flex;gap:9px;align-items:flex-start;flex-basis:100%;font-size:13px;color:#8e97ab;line-height:1.45;cursor:pointer}"
          ".nl label input{flex:none;width:18px;height:18px;margin:1px 0 0;accent-color:#3dffb0}.nl label span{flex:1;min-width:0}.nl label a{display:inline;min-height:0;padding:0;font:inherit;text-decoration:underline}.nl .nlmsg{flex-basis:100%;margin:2px 0 0;font-size:14px}.nl .ok{color:#3dffb0}.nl .err{color:#ff5c7a}"
          ".nl .hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}")


def newsletter_html(cfg, where="site"):
    """Inscription à la newsletter (formulaire Brevo), en anglais. Vide si config.json → newsletter.brevo_form_url n'est pas rempli.
    Consentement explicite (case non cochée par défaut, obligatoire) ; aucune donnée n'est gardée sur le site."""
    url = str((cfg.get("newsletter") or {}).get("brevo_form_url") or "").strip()
    if not re.fullmatch(r"https://[0-9a-z]+\.sibforms\.com/serve/[A-Za-z0-9_\-=]+", url):
        return ""
    return ('<style>%s</style>\n<section class="nl" aria-labelledby="nl-t"><h3 id="nl-t">Never miss a claim or a snapshot</h3>'
            '<p>One email every Monday: new airdrops, deadlines of the week and claims to make. Free, unsubscribe in one click.</p>'
            '<form class="nlf" action="%s" method="POST" data-where="%s" novalidate>'
            '<input type="email" name="EMAIL" placeholder="you@email.com" autocomplete="email" required aria-label="Email address">'
            '<span class="hp" aria-hidden="true"><input type="text" name="email_address_check" value="" tabindex="-1" autocomplete="off"></span>'
            '<input type="hidden" name="locale" value="en"><button type="submit">Subscribe</button>'
            '<label><input type="checkbox" name="OPT_IN" value="1" required><span>I agree to receive the catchdrops newsletter and occasional offers by email. '
            'Your email is only used for that, stored with our emailing provider Brevo, and never sold. <a href="/privacy/" style="color:#8e97ab">Privacy</a></span></label>'
            '<p class="nlmsg" role="status" aria-live="polite"></p></form></section>\n'
            '<script>(function(){if(/[?&]subscribed=1/.test(location.search)&&!document.getElementById("nlok")){var t=document.createElement("div");t.id="nlok";t.setAttribute("role","status");'
            't.textContent="You are subscribed: see you Monday!";t.style.cssText="position:fixed;left:50%%;bottom:24px;transform:translateX(-50%%);z-index:9999;padding:12px 18px;border-radius:12px;background:#3dffb0;color:#06070b;font:600 15px system-ui,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.4)";'
            'document.body.appendChild(t);setTimeout(function(){t.remove()},6000);try{history.replaceState(null,"",location.pathname+location.hash)}catch(x){}}'
            'document.querySelectorAll("form.nlf").forEach(function(f){if(f.dataset.on)return;f.dataset.on=1;'
            'f.addEventListener("submit",function(e){e.preventDefault();var m=f.querySelector(".nlmsg"),em=f.EMAIL.value.trim(),b=f.querySelector("button");'
            'if(!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(em)){m.className="nlmsg err";m.textContent="Please enter a valid email address.";return}'
            'if(!f.OPT_IN.checked){m.className="nlmsg err";m.textContent="Please tick the box to agree to receive the newsletter.";return}'
            'if(f.email_address_check.value)return;b.disabled=true;m.className="nlmsg";m.textContent="Subscribing…";'
            'var d=new FormData(f);d.delete("OPT_IN");fetch(f.action,{method:"POST",body:d,mode:"no-cors"}).then(function(){m.className="nlmsg ok";'
            'm.textContent="Almost there: check your inbox and click the link to confirm your subscription.";f.EMAIL.value="";f.OPT_IN.checked=false;'
            'try{window.umami&&umami.track("newsletter-signup",{where:f.dataset.where})}catch(x){}}).catch(function(){m.className="nlmsg err";'
            'm.textContent="Something went wrong, please try again in a minute."}).finally(function(){b.disabled=false})})})})();</script>\n') % (NL_CSS, esc(url), esc(where))

# ------------------------------------------------------------------ pages statiques (fiches et pages thématiques)
CSS = """:root{color-scheme:dark;--bg:#06070b;--card:#0d1016;--line:rgba(255,255,255,.075);--line2:rgba(255,255,255,.14);--ink:#f4f6fa;--mute:#8e97ab;--mint:#3dffb0;--pink:#ff5c7a;--amber:#ffc65c}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Geist,system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--mint)}.wrap{max-width:1000px;margin:0 auto;padding:0 20px}
.top{position:sticky;top:0;z-index:2;background:rgba(6,7,11,.88);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.top .wrap{display:flex;align-items:center;gap:8px 18px;min-height:62px}
.brand{display:inline-flex;align-items:center;gap:10px;color:var(--ink);text-decoration:none;font-weight:600;font-size:18px}
.nav{display:flex;flex-wrap:wrap;gap:2px 16px;margin-right:auto;font-size:14px}.nav a{color:var(--mute);text-decoration:none}.nav a:hover,.nav a[aria-current]{color:var(--ink)}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:42px;padding:0 16px;border-radius:12px;border:1px solid var(--line2);background:var(--card);color:var(--ink);font-weight:600;text-decoration:none;white-space:nowrap}
.btn:hover{border-color:var(--mint)}.btn.pri{background:var(--mint);border-color:var(--mint);color:#06070b}
.crumbs{margin:22px 0 14px;font-size:14px;color:var(--mute)}.crumbs a{color:var(--mute);text-decoration:none}.crumbs a:hover{color:var(--mint)}
.hero{display:flex;flex-wrap:wrap;align-items:center;gap:16px 20px}.hero img{width:76px;height:76px;border-radius:20px;flex:none}
.meta{margin:0 0 4px;color:var(--mute);font-size:14px}h1{margin:0;font-size:clamp(30px,5.4vw,46px);line-height:1.08;letter-spacing:-.035em}
.tk{display:inline-block;margin-left:2px;padding:2px 11px;border:1px solid rgba(61,255,176,.4);border-radius:999px;color:var(--mint);font:600 15px "Geist Mono",monospace;vertical-align:middle;letter-spacing:0}
.st{display:inline-flex;align-items:center;gap:9px;margin:8px 0 0;font-weight:500}.st i,.dot{width:10px;height:10px;border-radius:50%;flex:none;display:inline-block}
.score{margin-left:auto;text-align:right}.score b{display:block;font-size:52px;line-height:1;letter-spacing:-.05em}.score span{color:var(--mute);font-size:14px}
.sum,.intro{font-size:19px;line-height:1.55;margin:20px 0}.intro{color:#d3d8e2;max-width:760px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px;margin:14px 0}
.fact b,.lab{display:block;color:var(--mute);font:500 13px "Geist Mono",monospace;margin-bottom:5px}
.mk{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 26px;margin:10px 0 2px}.mk .big{font-size:26px;font-weight:600;letter-spacing:-.02em}
.up{color:var(--mint)}.dn{color:var(--pink)}
.ref{border-color:rgba(255,198,92,.38);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;margin:14px 0}
.ref .tag{display:inline-block;margin-bottom:4px;padding:1px 9px;border-radius:999px;background:rgba(255,198,92,.14);color:var(--amber);font:600 12px "Geist Mono",monospace}
.ref b{display:block}.ref p{margin:4px 0 0;color:var(--mute);font-size:13px}
.code{font:600 15px "Geist Mono",monospace;color:var(--ink)}
h2{font-size:22px;margin:34px 0 10px;letter-spacing:-.015em}h3{font-size:18px;margin:0 0 6px}
ul,ol{padding-left:20px;margin:0}li{margin:5px 0}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:4px 28px}
.note{color:var(--mute);font-size:14px}.src li{font-size:15px}
.cta{display:flex;flex-wrap:wrap;gap:10px;margin:30px 0}
.more{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
.more a{display:block;padding:12px 14px;border:1px solid var(--line);border-radius:14px;background:var(--card);color:var(--ink);text-decoration:none}
.more a:hover{border-color:var(--mint)}.more span{display:block;color:var(--mute);font-size:13px}
.tbl{width:100%;border-collapse:collapse;font-size:15px}.tbl th{text-align:left;color:var(--mute);font:500 12px "Geist Mono",monospace;text-transform:uppercase;letter-spacing:.04em;padding:8px 10px;border-bottom:1px solid var(--line2)}
.tbl td{padding:10px;border-bottom:1px solid var(--line);vertical-align:top}.tbl tr:hover td{background:rgba(255,255,255,.02)}
.tbl .pn{display:flex;align-items:center;gap:10px;font-weight:600}.tbl .pn img{width:26px;height:26px;border-radius:8px;flex:none}.tbl .pn a{color:var(--ink);text-decoration:none}.tbl .pn a:hover{color:var(--mint)}
.tbl .num{font:600 15px "Geist Mono",monospace;white-space:nowrap}.tbl .sub{display:block;color:var(--mute);font-size:13px;font-weight:400}
.art{max-width:760px}.art p,.art li{font-size:17px;line-height:1.65}.art p{margin:12px 0}.art .note,.art .by,.art .src li{font-size:14px}.art h2{margin-top:40px}.art h3{margin:22px 0 0}
.by{margin:12px 0 0;color:var(--mute);font-size:14px}.box{margin:22px 0;border-color:rgba(61,255,176,.28)}.box ul{margin-top:8px}
.scroll{overflow-x:auto;margin:10px 0;border:1px solid var(--line);border-radius:16px;background:var(--card)}
.tn{margin:14px 0}.tn .meta{margin-bottom:6px}.tn dl{display:grid;grid-template-columns:120px 1fr;gap:4px 14px;margin:12px 0}.tn dt{color:var(--mute);font-size:14px}.tn dd{margin:0}
.hubs{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.hubs a{padding:7px 12px;border:1px solid var(--line2);border-radius:999px;color:var(--ink);text-decoration:none;font-size:14px}.hubs a:hover{border-color:var(--mint)}
footer{margin-top:48px;border-top:1px solid var(--line);padding:26px 0 44px;color:var(--mute);font-size:14px}footer p{margin:6px 0}
footer .idx{display:flex;flex-wrap:wrap;gap:3px 14px;margin:10px 0 18px}footer .idx a{color:var(--mute);text-decoration:none}footer .idx a:hover{color:var(--mint)}footer h4{margin:16px 0 4px;color:var(--ink);font-size:14px}
@media(max-width:720px){.nav{display:none}.top .wrap{justify-content:space-between}.score{margin-left:0;text-align:left}.top .btn{min-height:38px;padding:0 12px;font-size:14px}.tbl .hide-s{display:none}}"""

MARK_SVG = ('<svg width="26" height="26" viewBox="0 0 14 14" shape-rendering="crispEdges" aria-hidden="true">'
            '<path d="M3 1h8v1h1v1h1v8h-1v1h-1v1h-8v-1h-1v-1h-1v-8h1v-1h1z" fill="#3dffb0"/><path d="M3 12h8v1h-8zM12 3h1v8h-1zM11 11h1v1h-1z" fill="#1fbf8a"/>'
            '<path d="M6 2h2v2h-2zM5 4h4v2h-4zM4 6h6v3h-6zM5 9h4v1h-4z" fill="#06070b"/></svg>')
RING_ANSWER = {
    0: "Yes, and there is something to do now: {st}. {due}Only claim from the official links below: fake claim pages are the most common airdrop scam.",
    1: "Yes: rewards have been announced and the distribution is expected. {st}. {due}",
    2: "A token{tk} is confirmed, but the airdrop date is not public yet. {st}. {due}",
    3: "Not officially yet: {name} runs a points program, but no token has been announced. Points programs often end in an airdrop, with no guarantee. {st}.",
    4: "Unconfirmed: there is no official points program or token, or the team has denied one. Activity could be rewarded later, with no guarantee. {st}.",
}
KIND = {"snap": "Snapshot", "claim": "Claim", "tge": "TGE", "warn": "Warning"}
HUBS = [("airdrops", "All airdrops"), ("claim", "Claim now"), ("airdrop-checker", "Airdrop checker"), ("calendar", "Calendar"), ("testnets", "Testnets"), ("no-token-protocols", "No-token protocols"), ("guides", "Guides")]
# pages de fond : liées depuis le pied de page, l'accueil et les pastilles des pages thématiques, mais pas depuis le menu du haut
# (articles : mêmes adresses et mêmes noms que dans articles.ARTICLES)
EXTRA = [("past-airdrops", "Past airdrops"), ("methodology", "How we score"), ("how-to-farm-airdrops", "Farm airdrops safely"), ("fake-airdrop-claims", "Spot fake claim sites")]
NAV = {"airdrop-checker": "Checker", "no-token-protocols": "No token yet"}  # libellés raccourcis pour que le menu du haut tienne sur une ligne
HIST_ASOF = "Nov 24, 2026"  # date des montants de data/hist.json (même date que la colonne de l'accueil, site/template.html) : à changer ensemble


def month(ctx):
    d = ctx["now"]
    return "%s %d" % (["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
                       "December"][d.month - 1], d.year)


def month_s(ctx):
    d = ctx["now"]
    return "%s %d" % (MONTHS[d.month - 1], d.year)


def fit_title(*titles, n=60):
    """Premier titre d'au plus n caractères (Google coupe les titres plus longs dans ses résultats), sinon le plus court."""
    for t in titles:
        if len(t) <= n:
            return t
    return min(titles, key=len)


def logo_url(ctx, name):
    """Copie le logo dans dist/logos/ (une seule fois) et renvoie son adresse relative, ou "" s'il n'existe pas."""
    k = logo_key(name or "")
    f = path("site", "logos", k + ".webp")
    if not os.path.exists(f):
        return ""
    if k not in ctx["logos"]:
        os.makedirs(os.path.join(ctx["dist"], "logos"), exist_ok=True)
        with open(f, "rb") as a, open(os.path.join(ctx["dist"], "logos", k + ".webp"), "wb") as b:
            b.write(a.read())
        ctx["logos"].add(k)
    return "../logos/%s.webp" % k


def cats(ctx):
    """Catégories assez fournies pour leur propre page (au moins 3 fiches) : [(slug, nom anglais, fiches)]."""
    by = {}
    for p in ctx["farms"]:
        by.setdefault(ctx["t"](p.get("cat", "")) or "Other", []).append(p)
    out = []
    for c, ps in sorted(by.items(), key=lambda kv: -len(kv[1])):
        slug = re.sub(r"[^a-z0-9]+", "-", c.lower()).strip("-") + "-airdrops"
        if len(ps) >= 3 and slug not in RESERVED:
            out.append((slug, c, ps))
    return out


def ranked(ps):
    return sorted(ps, key=lambda p: (score(p)[0] is not None, -(score(p)[0] or 0), p.get("n", "")))


def page(ctx, slug, title, desc, main, img="", kind="website", ld=None, active="", robots="", data=()):
    """robots : « noindex » pour une page à ne pas référencer (elle n'a alors pas d'adresse canonique)."""
    cfg, site = ctx["cfg"], ctx["site"]
    url = site + slug + "/"
    name = cfg.get("site_name", "catchdrops")
    lds = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": name, "item": site}] + (ld or [])}] + list(data)
    nav = "".join('<a href="../%s/"%s>%s</a>' % (s, ' aria-current="page"' if s == active else "", esc(NAV.get(s, l))) for s, l in HUBS)
    idx = " ".join('<a href="../%s/">%s</a>' % (esc(p["id"]), esc(ctx["t"](p["n"]))) for p in sorted(ctx["farms"], key=lambda p: ctx["t"](p["n"]).lower()))
    hubs = " ".join('<a href="../%s/">%s</a>' % (s, esc(l)) for s, l in HUBS + [(s, c + " airdrops") for s, c, _ in cats(ctx)] + EXTRA[:1])
    head = ('<meta name="robots" content="%s">\n' % esc(robots)) if robots else '<link rel="canonical" href="%s">\n' % esc(url)
    return ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>%s</title>\n<meta name="description" content="%s">\n%s%s%s'
            '<meta name="theme-color" content="#06070b">\n%s<style>%s</style>\n%s%s</head>\n<body>\n'
            '<header class="top"><div class="wrap"><a class="brand" href="../">%s<span>%s</span></a><nav class="nav" aria-label="Airdrop pages">%s</nav>'
            '<a class="btn pri" href="../%s">Open the live radar</a></div></header>\n<main class="wrap">\n%s%s</main>\n'
            '<footer><div class="wrap"><h4>Airdrop pages</h4><nav class="idx">%s</nav><h4>Airdrop guides</h4><nav class="idx">%s</nav>'
            '<p><b>%s</b>: the crypto airdrop radar. Every page shows the date it was last checked. Not financial advice.</p>'
            '<p>Some “Join” links are referral links: catchdrops may earn a reward if you sign up with them. They never change scores or rankings.</p>'
            '<p>Logos belong to their respective projects and are only used to identify them. Follow <a href="https://x.com/%s" rel="noopener">@%s</a> · %s · '
            '<a href="../methodology/">How we score</a> · <a href="../privacy/">Privacy and legal</a></p>'
            '</div></footer>\n</body>\n</html>\n') % (
        esc(title), esc(desc), head, meta_tags(title, desc, url, img or site + "og.png", cfg, kind),
        icon_tags("../", ctx["favicon"]), FONTS, CSS, ctx["analytics"],
        "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(x, ensure_ascii=False).replace("</", "<\\/") for x in lds),
        MARK_SVG, esc(name), nav, ("#" + ctx["hash"]) if ctx.get("hash") else "", main, newsletter_html(cfg, slug), hubs, idx, esc(name),
        esc(cfg.get("x_handle", "catchdrops")), esc(cfg.get("x_handle", "catchdrops")), esc(cfg.get("contact", "contact@catchdrops.xyz")))


def crumbs(*items):
    out = ['<a href="../">Home</a>']
    for label, href in items:
        out.append('<a href="%s">%s</a>' % (esc(href), esc(label)) if href else esc(label))
    return '<nav class="crumbs" aria-label="Breadcrumb">%s</nav>\n' % " › ".join(out)


def ld_item(pos, name, url):
    return {"@type": "ListItem", "position": pos, "name": name, "item": url}


def fiche_row(ctx, p, rank=None, due=False):
    t = ctx["t"]
    sc, tier = score(p)
    lg = logo_url(ctx, p["n"])
    mk = ctx["market"].get(p["id"])
    tk = p.get("tk") if p.get("tk") and p["tk"] != "—" else ""
    sub = " · ".join(x for x in (tk + (" " + money(mk["p"]) if mk else ""), t(p.get("ch", ""))) if x and x != "—")
    cells = ['<td class="num hide-s">%s</td>' % rank] if rank is not None else []
    cells.append('<td><div class="pn">%s<span><a href="../%s/">%s</a><span class="sub">%s</span></span></div></td>' % (
        ('<img src="%s" alt="" width="26" height="26" loading="lazy">' % lg) if lg else "", esc(p["id"]), esc(t(p["n"])), esc(sub)))
    cells.append('<td class="hide-s">%s</td>' % esc(t(p.get("cat", ""))))
    cells.append('<td><span class="dot" style="background:%s"></span> %s</td>' % (SOON if sc is None and not claim_open(p) else TIER_COL.get(tier, "#646c7e"), esc(t(p.get("st", "")))))
    if due:
        cells.append('<td class="num">%s</td>' % esc(when(p["due"]) if p.get("due") else t(p.get("dueS", "")) or "—"))
    else:
        cells.append('<td class="num">%s</td>' % ("%s <span class=\"sub\">tier %s</span>" % (sc, tier) if sc is not None else '<span style="color:%s">%s</span>' % ((TIER_COL["claim"], "Action") if claim_open(p) else (SOON, "Soon"))))
    return "<tr>%s</tr>" % "".join(cells)


def fiche_table(ctx, ps, ranks=True, due=False):
    head = ('<th class="hide-s">#</th>' if ranks else "") + '<th>Program</th><th class="hide-s">Category</th><th>Status</th><th>%s</th>' % ("Deadline" if due else "Score")
    rows = "".join(fiche_row(ctx, p, i + 1 if ranks else None, due) for i, p in enumerate(ps))
    return '<div class="scroll"><table class="tbl"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>\n' % (head, rows)


def hub_links(ctx, skip=""):
    items = [(s, l) for s, l in HUBS if s != skip] + [(s, c + " airdrops") for s, c, _ in cats(ctx) if s != skip] + [x for x in EXTRA[:1] if x[0] != skip]
    return '<div class="hubs">%s</div>\n' % "".join('<a href="../%s/">%s</a>' % (s, esc(l)) for s, l in items)


METHOD = ('<p class="note">How the score works: 3 × token certainty + 2 × expected generosity + 2 × expected value + 1.5 × timing + 1.5 × cost and risk, '
          'each rated out of 10, so the maximum is 100. Capped at 30 when the team says no token is planned. Tiers: S ≥ 80, A ≥ 65, B ≥ 50, C below. '
          '<a href="../methodology/">Full method</a></p>\n')


def claims_of(farms):
    """(claims ouverts, claims annoncés mais pas ouverts), par échéance."""
    cs = sorted((p for p in farms if is_claim(p)), key=lambda p: p.get("due") or "9999")
    return [p for p in cs if claim_open(p)], [p for p in cs if not claim_open(p)]


def hub_airdrops(ctx):
    farms, m = ctx["farms"], month(ctx)
    claim, soon = claims_of(farms)
    rest = ranked([p for p in farms if not is_claim(p)])
    title = fit_title("Crypto Airdrops %s: %d Live Programs Ranked by Score" % (m, len(farms)), "Crypto Airdrops %s: %d Programs Ranked by Score" % (m, len(farms)),
                "Crypto Airdrops %s: %d Programs Ranked" % (m, len(farms)))
    desc = clip("All %d crypto airdrops and points programs we track, verified on official sources and scored out of 100: what to claim now, "
                "what to farm next and every deadline. Updated hourly." % len(farms), 158)
    main = (crumbs(("Airdrops", "")) + '<h1>Crypto airdrops, ranked</h1>\n<p class="intro">Every airdrop and points program on the catchdrops radar, '
            'checked on official sources and scored out of 100. %d to claim or act on now, %s%d to farm. Updated %s.</p>\n' % (
                len(claim), ("%d waiting for the claim to open, " % len(soon)) if soon else "", len(rest), day(ctx["now"].isoformat()))
            + hub_links(ctx, "airdrops")
            + ('<h2>Airdrops to claim now</h2>\n' + fiche_table(ctx, claim, ranks=False, due=True) if claim else "")
            + ('<h2>Announced, claim not open yet</h2>\n' + fiche_table(ctx, soon, ranks=False, due=True) if soon else "")
            + '<h2>Best airdrops to farm right now</h2>\n' + fiche_table(ctx, rest) + METHOD)
    return title, desc, main, [ld_item(2, "Airdrops", ctx["site"] + "airdrops/")]


def hub_claim(ctx):
    farms, m, t = ctx["farms"], month(ctx), ctx["t"]
    claim, wait = claims_of(farms)
    ids = {p["id"] for p in farms}
    title = fit_title("Airdrops to Claim Now (%s): Deadlines and Official Links" % m, "Airdrops to Claim Now: Deadlines & Official Links (%s)" % month_s(ctx),
                "Airdrops to Claim Now (%s)" % m)
    desc = "Crypto airdrops you can claim right now, with each deadline and the official claim site, checked on official sources and updated hourly."
    rows = []
    for p in claim:
        off = [l for l in p.get("links") or [] if len(l) > 1 and not SOCIAL.match(host(l[1]))]
        lg = logo_url(ctx, p["n"])
        rows.append('<tr><td><div class="pn">%s<span><a href="../%s/">%s</a><span class="sub">%s</span></span></div></td><td>%s</td><td class="num">%s</td><td>%s</td></tr>' % (
            ('<img src="%s" alt="" width="26" height="26" loading="lazy">' % lg) if lg else "", esc(p["id"]), esc(t(p["n"])),
            esc(p["tk"] if p.get("tk") and p["tk"] != "—" else ""), esc(t(p.get("st", ""))),
            esc(when(p["due"]) if p.get("due") else t(p.get("dueS", "")) or "—"),
            ('<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (esc(off[0][1]), esc(host(off[0][1])))) if off else "—"))
    soon = [e for e in ctx["events"] if e.get("k") == "claim" and not any(logo_key(e.get("n", "")) == logo_key(p["n"]) for p in claim + wait)]
    main = (crumbs(("Airdrops", "../airdrops/"), ("Claim now", "")) + "<h1>Airdrops to claim now</h1>\n"
            '<p class="intro">Airdrops with an open claim or an action to take before a deadline. Only claim from the official site, '
            'never from a link in a DM or a reply: fake claim pages are the most common airdrop scam.</p>\n' + hub_links(ctx, "claim")
            + '<p>Not sure what you missed? <a href="../airdrop-checker/">Check your address</a>: it is read-only and needs no wallet connection.</p>\n'
            + ('<div class="scroll"><table class="tbl"><thead><tr><th>Program</th><th>What to do</th><th>Deadline</th><th>Official site</th></tr></thead>'
               '<tbody>%s</tbody></table></div>\n' % "".join(rows) if rows else '<p class="note">Nothing to claim right now.</p>\n')
            + ("<h2>Other dates to keep in mind</h2>\n<ul>%s</ul>\n" % "".join("<li><b>%s</b> · %s: %s</li>" % (
                esc(day(e["d"])), ('<a href="../%s/">%s</a>' % (esc(e["p"]), esc(t(e["n"])))) if e.get("p") in ids else esc(t(e["n"])), esc(t(e.get("t", "")))) for e in soon) if soon else "")
            + ("<h2>Announced, claim not open yet</h2>\n<p>The reward is announced, but there is nothing to claim yet: until the official account opens the claim, "
               "treat any claim page for these as a scam.</p>\n<ul>%s</ul>\n" % "".join('<li><a href="../%s/"><b>%s</b></a> · %s</li>' % (
                   esc(p["id"]), esc(t(p["n"])), esc(t(p.get("dueTxt") or p.get("st", "")))) for p in wait) if wait else "")
            + '<p class="note">Before you sign anything: check the address of the site letter by letter, use a fresh wallet when you can, and never share your seed phrase. '
              'Our guide shows <a href="../fake-airdrop-claims/">how to spot a fake claim site</a>, step by step.</p>\n')
    return title, desc, main, [ld_item(2, "Airdrops", ctx["site"] + "airdrops/"), ld_item(3, "Claim now", ctx["site"] + "claim/")]


def hub_calendar(ctx):
    t, m = ctx["t"], month(ctx)
    today = ctx["now"].strftime("%Y-%m-%d")
    items = [(e["d"][:10], e.get("n", ""), KIND.get(e.get("k"), "Event"), t(e.get("t", "")), t(e.get("x", ""))) for e in ctx["events"] if e.get("d", "")[:10] >= today]
    seen = {(d, logo_key(n)) for d, n, *_ in items}
    for p in ctx["farms"]:
        if p.get("due") and p["due"][:10] >= today and (p["due"][:10], logo_key(p["n"])) not in seen:
            items.append((p["due"][:10], p["n"], "Deadline", t(p.get("dueTxt", "")) or t(p.get("st", "")), ""))
    items.sort()
    byk = {logo_key(p["n"]): p for p in ctx["farms"]}
    rows, cur = [], ""
    for d, n, k, what, note in items:
        mo = month({"now": dt.datetime.strptime(d, "%Y-%m-%d")})
        if mo != cur:
            rows.append('<tr><th colspan="4">%s</th></tr>' % esc(mo))
            cur = mo
        p = byk.get(logo_key(n))
        name = ('<a href="../%s/">%s</a>' % (esc(p["id"]), esc(t(p["n"])))) if p else esc(t(n))
        rows.append('<tr><td class="num">%s</td><td><div class="pn"><span>%s</span></div></td><td>%s</td><td>%s%s</td></tr>' % (
            esc(day(d)), name, esc(k), esc(what), ('<span class="sub">%s</span>' % esc(note)) if note else ""))
    title = fit_title("Airdrop Calendar %s: Snapshots, Claims and TGE Dates" % m, "Airdrop Calendar %s: Snapshots, Claims & TGEs" % m, "Airdrop Calendar %s" % m)
    desc = "Upcoming crypto airdrop dates: snapshots, claim openings and deadlines, TGEs and network shutdowns, checked on official sources and updated hourly."
    main = (crumbs(("Airdrops", "../airdrops/"), ("Calendar", "")) + "<h1>Airdrop calendar</h1>\n"
            '<p class="intro">Every upcoming date we track: snapshots, claim windows, TGEs and shutdowns. Dates come from official announcements; '
            'when a source is secondary, the note says so.</p>\n' + hub_links(ctx, "calendar")
            + ('<div class="scroll"><table class="tbl"><thead><tr><th>Date</th><th>Project</th><th>Event</th><th>Details</th></tr></thead><tbody>%s</tbody></table></div>\n' % "".join(rows)
               if rows else '<p class="note">No upcoming date right now.</p>\n'))
    return title, desc, main, [ld_item(2, "Airdrops", ctx["site"] + "airdrops/"), ld_item(3, "Calendar", ctx["site"] + "calendar/")]


def hub_testnets(ctx):
    t, m, tn = ctx["t"], month(ctx), ctx["testnets"]
    cards = []
    for x in tn:
        link = x.get("link")
        links = ([link] if link and isinstance(link[0], str) else link) if isinstance(link, list) else ([["Official site", link]] if isinstance(link, str) and link.startswith("https://") else [])
        lk = " · ".join('<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (esc(l[1]), esc(t(l[0]))) for l in links if isinstance(l, list) and len(l) > 1)
        dl = "".join("<dt>%s</dt><dd>%s</dd>" % (k, esc(t(x[f]))) for k, f in (("Reward", "reward"), ("Where it stands", "next"), ("Cost", "cost"), ("Funding", "fund")) if x.get(f))
        cards.append('<section class="card tn" id="%s"><p class="meta">%s</p><h2 style="margin:0">%s%s</h2><p class="st"><i style="background:%s"></i>%s</p><p>%s</p><dl>%s</dl>%s%s%s</section>' % (
            esc(x.get("id", "")), esc(t(x.get("type", ""))), esc(t(x["n"])), (' <span class="tk">%s</span>' % esc(x["tk"])) if x.get("tk") else "",
            TIER_COL["A"] if x.get("st") == "conf" else TIER_COL["B"] if x.get("st") == "live" else TIER_COL["C"], esc(t(x.get("stl", ""))), esc(t(x.get("sum", ""))), dl,
            ("<h3>How to take part</h3><ol>%s</ol>" % "".join("<li>%s</li>" % esc(t(s)) for s in x.get("steps") or [])) if x.get("steps") else "",
            ('<p class="note">%s</p>' % esc(t(x["warn"]))) if x.get("warn") else "", ('<p>%s</p>' % lk) if lk else ""))
    note = ctx["tn_note"]
    title = fit_title("Testnet Airdrops %s: %d Testnets Worth Farming" % (m, len(tn)), "Testnet Airdrops %s: %d Testnets to Farm" % (m, len(tn)),
                "Testnet Airdrops %s" % m)
    desc = "Crypto testnets that may reward early users with an airdrop: status, expected reward, cost and the steps to take, checked on official sources."
    main = (crumbs(("Airdrops", "../airdrops/"), ("Testnets", "")) + "<h1>Testnet airdrops</h1>\n"
            '<p class="intro">Testnets let you try a network before its launch, often for free. Some reward their early users with an airdrop: '
            'here is where each one stands, what it may pay and how to take part.</p>\n' + hub_links(ctx, "testnets") + "".join(cards)
            + ('<p class="note">%s</p>\n' % esc(t(note)) if isinstance(note, str) and note else ""))
    return title, desc, main, [ld_item(2, "Airdrops", ctx["site"] + "airdrops/"), ld_item(3, "Testnets", ctx["site"] + "testnets/")]


def hub_notoken(ctx):
    m, rows = month(ctx), []
    db = sorted((r for r in ctx["db"] if isinstance(r, list) and len(r) >= 7), key=lambda r: -(r[3] or 0))
    for i, r in enumerate(db):
        site = ('<a href="https://%s" target="_blank" rel="nofollow noopener noreferrer">%s</a>' % (esc(r[6]), esc(r[6]))) if r[6] and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}(/[\w./-]*)?", str(r[6])) else ""
        xh = ('<a href="https://x.com/%s" target="_blank" rel="nofollow noopener noreferrer">@%s</a>' % (esc(r[5]), esc(r[5]))) if r[5] and re.fullmatch(r"\w{1,15}", str(r[5])) else ""
        rows.append('<tr><td class="num hide-s">%d</td><td><div class="pn"><span>%s<span class="sub">%s</span></span></div></td><td class="hide-s">%s<span class="sub">%s</span></td><td class="num">%s</td><td class="hide-s">%s</td></tr>' % (
            i + 1, esc(ctx["t"](r[1])), " · ".join(x for x in (site, xh) if x), esc(r[2]), esc(str(r[4]).replace("/", ", ")), esc(money((r[3] or 0) * 1e6)), esc(r[8] if len(r) > 8 and r[8] else "—")))
    title = fit_title("Protocols Without a Token (%s): %d Potential Airdrops by TVL" % (m, len(db)),
                "Protocols Without a Token: %d Potential Airdrops (%s)" % (len(db), month_s(ctx)), "Protocols Without a Token (%s)" % month_s(ctx))
    desc = clip("%d DeFi protocols with real deposits and no token yet, ranked by TVL from DefiLlama data: where the next airdrops often come from. "
                "No airdrop is guaranteed." % len(db), 158)
    main = (crumbs(("Airdrops", "../airdrops/"), ("No-token protocols", "")) + "<h1>Protocols without a token</h1>\n"
            '<p class="intro">DeFi protocols with at least $3M in deposits and no token yet, according to DefiLlama, ranked by TVL. Teams often reward '
            'early users when they launch a token, but nothing is guaranteed: treat this list as a watchlist, not a promise. Their airdrop status is not '
            'checked by catchdrops; the programs we did check are on the <a href="../airdrops/">airdrop list</a>.</p>\n' + hub_links(ctx, "no-token-protocols")
            + '<div class="scroll"><table class="tbl"><thead><tr><th class="hide-s">#</th><th>Protocol</th><th class="hide-s">Category</th><th>TVL</th>'
            '<th class="hide-s">Listed since</th></tr></thead><tbody>%s</tbody></table></div>\n' % "".join(rows))
    return title, desc, main, [ld_item(2, "Airdrops", ctx["site"] + "airdrops/"), ld_item(3, "No-token protocols", ctx["site"] + "no-token-protocols/")]


def hub_cat(ctx, slug, cat, ps):
    import articles  # articles.py utilise ce module
    m = month(ctx)
    title = fit_title("%s Airdrops %s: %d Programs Ranked by Score" % (cat, m, len(ps)), "%s Airdrops (%s): %d Programs Ranked by Score" % (cat, month_s(ctx), len(ps)),
                "%s Airdrops %s: %d Programs Ranked" % (cat, m, len(ps)))
    desc = clip("The %d %s airdrops and points programs on the catchdrops radar, verified on official sources, scored out of 100 and updated hourly."
                % (len(ps), cat), 158)
    main = (crumbs(("Airdrops", "../airdrops/"), (cat, "")) + "<h1>%s airdrops</h1>\n" % esc(cat)
            + '<p class="intro">The %d %s programs we track, from the ones to claim now to the best ones to farm. Updated %s.</p>\n' % (
                len(ps), esc(cat), day(ctx["now"].isoformat()))
            + hub_links(ctx, slug) + fiche_table(ctx, ranked(ps)) + METHOD + (articles.perp_extra(ctx, ps) if slug == "perp-dex-airdrops" else ""))
    return title, desc, main, [ld_item(2, "Airdrops", ctx["site"] + "airdrops/"), ld_item(3, cat + " airdrops", ctx["site"] + slug + "/")]


def answer(p, ctx):
    t = ctx["t"]
    tk = p.get("tk") if p.get("tk") and p["tk"] != "—" and "?" not in p["tk"] else ""
    due = ""
    if p.get("due"):
        due = "Key date: %s%s. " % (when(p["due"]), (" (" + t(p["dueTxt"]) + ")") if p.get("dueTxt") else "")
    elif p.get("dueTxt"):
        due = "Timing: %s. " % t(p["dueTxt"])
    s = RING_ANSWER.get(p.get("ring"), RING_ANSWER[3]).format(st=t(p.get("st", "")), due=due, tk=(" (" + tk + ")") if tk else "", name=t(p["n"]))
    return re.sub(r"\.\.", ".", re.sub(r"\s+", " ", s)).strip()


def guide_html(p, ctx):
    """Guide détaillé de la fiche (data/guides.json) : étapes, routine de la semaine, conseils et pièges. Le même que sur l'accueil,
    où il n'apparaît qu'au clic : ici, les lecteurs venus d'un moteur de recherche le trouvent aussi. Seulement s'il est écrit pour ce programme."""
    t, name, g = ctx["t"], esc(ctx["t"](p["n"])), ctx["guides"].get(p["id"]) or {}
    lis = lambda xs: "".join("<li>%s</li>" % esc(t(x)) for x in xs)
    out = ""
    if g.get("steps"):
        meta = " · ".join(x for x in ("About %d minutes a week" % g["min"] if g.get("min") else "", t(g["day"]) if g.get("day") else "") if x)
        out += "<h2>%s</h2>\n%s<ol>%s</ol>\n" % (("What to do now on %s" if is_over(p) else "How to farm %s, step by step") % name,
                                                ('<p class="note">%s</p>' % esc(meta)) if meta else "", lis(g["steps"]))
    cols = [(h, g[k]) for h, k in (("Weekly routine", "week"), ("Tips", "alpha"), ("Traps to avoid", "traps")) if g.get(k)]
    if cols:
        out += '<div class="cols">%s</div>\n' % "".join("<section><h2>%s</h2><ul>%s</ul></section>" % (h, lis(xs)) for h, xs in cols)
    if claim_open(p) and ctx["claim_steps"]:
        out += "<h2>Claim safely</h2>\n<ol>%s</ol>\n" % lis(ctx["claim_steps"])
    out += '<p class="note">%s</p>\n' % ('Not sure about a claim page? Read <a href="../fake-airdrop-claims/">how to spot a fake claim site</a>.' if is_claim(p) else
                                         'New to this? Read <a href="../how-to-farm-airdrops/">how to farm crypto airdrops safely</a>.')
    return out


def fiche_html(p, ctx):
    t, cfg, site = ctx["t"], ctx["cfg"], ctx["site"]
    sc, tier = score(p)
    name, st = t(p["n"]), t(p.get("st", ""))
    claim, soon = sc is None, sc is None and not claim_open(p)
    tk = p.get("tk") if p.get("tk") and p["tk"] != "—" and "?" not in p["tk"] else ""
    ver = day(p["ver"]).split(" ")[0] + " " + str(p["ver"])[:4] if p.get("ver") else month(ctx)
    nm = name + (" (%s)" % tk if tk and tk.lower() not in name.lower() else "")
    if soon:  # récompense annoncée, claim pas encore ouvert : le titre ne promet pas une échéance
        title = fit_title("%s Airdrop: Claim Date & What to Expect (%s)" % (nm, ver), "%s Airdrop: Claim Date & Status (%s)" % (nm, ver),
                    "%s Airdrop: Claim Date & Status (%s)" % (name, ver), "%s Airdrop: Claim Date (%s)" % (name, ver))
    elif claim:
        title = fit_title("%s Airdrop Claim: Deadline & How to Claim Safely (%s)" % (nm, ver), "%s Airdrop Claim: Deadline & How to Claim (%s)" % (nm, ver),
                    "%s Airdrop Claim: Deadline & How to Claim" % name, "%s Airdrop Claim (%s)" % (name, ver))
    elif is_over(p):  # farming fini (points terminés, fermeture, démenti…) : le titre parle de la suite
        title = fit_title("%s Airdrop: Status, Score & What's Next (%s)" % (nm, ver), "%s Airdrop: Status & What's Next (%s)" % (nm, ver),
                    "%s Airdrop: Status & What's Next (%s)" % (name, ver), "%s Airdrop Status (%s)" % (name, ver))
    else:
        title = fit_title("%s Airdrop: Status, Score & How to Farm (%s)" % (nm, ver), "%s Airdrop: Score & How to Farm (%s)" % (nm, ver),
                    "%s Airdrop: Score & How to Farm (%s)" % (name, ver), "%s Airdrop: How to Farm (%s)" % (name, ver), "%s Airdrop (%s)" % (name, ver))
    desc = clip("%s %s." % (t(p.get("sum", "")), st if claim else "%s · score %s/100, tier %s" % (st, sc, tier)), 158)
    img = site + "og/" + p["id"] + ".png" if ctx["images"] else ""
    mk = ctx["market"].get(p["id"])
    col = SOON if soon else TIER_COL.get(tier, "#646c7e")
    facts = [("Allocation", p.get("allocTxt")), ("Raise and investors", p.get("fundTxt")), ("Valuation", p.get("valoTxt")),
             ("Points", p.get("pts")), ("Deadline", p.get("dueTxt")), ("Cost", p.get("cost"))]
    if p.get("due"):
        facts[4] = ("Deadline", "%s (%s)" % (t(p.get("dueTxt") or ""), when(p["due"])) if p.get("dueTxt") else when(p["due"]))
    li = lambda xs: "".join("<li>%s</li>" % esc(t(x)) for x in xs or [])
    links = "".join('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a> <span class="note">%s</span></li>' % (esc(l[1]), esc(t(l[0])), esc(host(l[1])))
                    for l in p.get("links") or [] if len(l) > 1)
    seen, srcs = set(), []
    for l in (p.get("src") or []) + ((ctx["guides"].get(p["id"]) or {}).get("src") or []):
        if len(l) > 1 and l[1] not in seen:
            seen.add(l[1])
            srcs.append(l)
    src = "".join('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></li>' % (esc(l[1]), esc(t(l[0]))) for l in srcs)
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
    same = [q for q in ranked(ctx["farms"]) if q["id"] != p["id"] and q.get("cat") == p.get("cat")]
    others = (same + [q for q in ranked(ctx["farms"]) if q["id"] != p["id"] and q not in same])[:8]
    more = "".join('<a href="../%s/">%s<span>%s</span></a>' % (esc(q["id"]), esc(t(q["n"])), esc(t(q.get("st", "")))) for q in others)
    cs = [c for c in cats(ctx) if any(q["id"] == p["id"] for q in c[2])]
    lg = logo_url(ctx, p["n"])
    ctx["hash"] = p["id"]
    main = (crumbs(("Airdrops", "../airdrops/"), *([(cs[0][1] + " airdrops", "../%s/" % cs[0][0])] if cs else []), (name, ""))
            + '<div class="hero">%s<div><p class="meta">%s</p><h1>%s airdrop%s</h1><p class="st"><i style="background:%s"></i>%s</p></div><div class="score">%s</div></div>\n' % (
                ('<img src="%s" alt="%s logo" width="76" height="76">' % (lg, esc(name))) if lg else "",
                esc(" · ".join(x for x in (t(p.get("cat", "")), t(p.get("ch", ""))) if x and x != "—")), esc(name),
                (' <span class="tk">%s</span>' % esc(p["tk"])) if p.get("tk") and p["tk"] != "—" else "", col, esc(st),
                ("<b style=\"color:%s\">%s</b><span>out of 100 · tier %s</span>" % (col, sc, tier)) if not claim else
                ('<b style="color:%s;font-size:26px">%s</b><span>%s</span>' % (col, "Claim not open yet" if soon else "Action needed", esc(when(p["due"]) if p.get("due") else t(p.get("dueS", ""))))))
            + '<p class="sum">%s</p>\n%s%s' % (esc(t(p.get("sum", ""))), mkt, ref)
            + '<h2>Is there a %s airdrop?</h2>\n<p>%s</p>\n' % (esc(name), esc(answer(p, ctx)))
            + '<div class="grid">%s</div>\n' % "".join('<div class="card fact"><b>%s</b>%s</div>' % (k, esc(t(v) if v else "—")) for k, v in facts)
            + '<div class="cols"><section><h2>%s</h2><ol>%s</ol></section><section><h2>%s airdrop risks</h2><ul>%s</ul></section></div>\n' % (
                ("Before the %s claim opens" if soon else "How to claim the %s airdrop" if claim else "%s checklist" if is_over(p) else "How to qualify for the %s airdrop") % esc(name),
                li(p.get("todo")), esc(name), li(p.get("risks")))
            + guide_html(p, ctx)
            + ('<p class="note">Score %s/100, tier %s. ' % (sc, tier) if not claim else '<p class="note">') + 'How we score: 3 × token certainty + 2 × expected generosity + '
            '2 × expected value + 1.5 × timing + 1.5 × cost and risk, each out of 10. <a href="../methodology/">Full method</a></p>\n'
            + '<div class="cols"><section><h2>Official links</h2><ul>%s</ul><p class="note">Always check the address before you connect a wallet.</p></section>'
              '<section><h2>Sources</h2><ul class="src">%s</ul><p class="note">%s</p></section></div>\n' % (
                links or "<li>No verified link here yet: go through the official X account and docs.</li>", src, ("Last verified: " + day(p["ver"])) if p.get("ver") else "")
            + '<div class="cta"><a class="btn pri" href="../#%s">Open it in the radar</a><a class="btn" href="../#espace">Track my points</a>'
              '<a class="btn" href="../calendar/">All deadlines</a></div>\n' % esc(p["id"])
            + '<h2>Other airdrops to farm</h2><div class="more">%s</div>\n' % more)
    ld = ([ld_item(2, "Airdrops", site + "airdrops/")] + ([ld_item(3, cs[0][1] + " airdrops", site + cs[0][0] + "/")] if cs else [])
          + [ld_item(3 + bool(cs), name + " airdrop", site + p["id"] + "/")])
    html = page(ctx, p["id"], title, desc, main, img, "article", ld)
    ctx["hash"] = ""
    return html


def fiche_index(farms, t, cfg=None):
    """Liens du pied de page de l'accueil : pages thématiques puis toutes les fiches (exploration par les moteurs de recherche)."""
    ctx = {"farms": pages_of(farms), "t": t}
    hubs = " ".join('<a href="%s/"><b>%s</b></a>' % (s, esc(l)) for s, l in HUBS + [(s, c + " airdrops") for s, c, _ in cats(ctx)] + EXTRA)
    return hubs + " " + " ".join('<a href="%s/">%s</a>' % (esc(p["id"]), esc(t(p["n"]))) for p in sorted(ctx["farms"], key=lambda p: t(p["n"]).lower())) + ' <a href="privacy/"><b>Privacy and legal</b></a>'


def home_meta(farms, cfg, now):
    """Titre, description et données structurées de l'accueil (réécrits à chaque construction : le mois reste à jour)."""
    m = month({"now": now})
    title = fit_title("Crypto Airdrops %s: Live Tracker & Calendar · %s" % (m, cfg.get("site_name", "catchdrops")), "Crypto Airdrops %s: Live Tracker & Calendar" % m)
    desc = clip("%d crypto airdrops tracked live: points programs scored out of 100, claim deadlines, TGE calendar and token prices, "
                "updated hourly. Free, no sign-up." % len(farms), 160)
    site = cfg.get("site_url", "").rstrip("/") + "/"
    x = cfg.get("x_handle", "")
    ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": cfg.get("site_name", "catchdrops"), "url": site,
           "description": "The crypto airdrop radar: points programs, claims, deadlines and token prices, updated hourly."},
          {"@context": "https://schema.org", "@type": "Organization", "name": cfg.get("site_name", "catchdrops"), "url": site, "logo": site + "logo.png",
           "sameAs": ["https://x.com/" + x] if x else []}]
    return title, desc, "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(o, ensure_ascii=False) for o in ld)


ICO = (16, 32, 48)  # tailles réunies dans favicon.ico


def icon_tags(prefix, favicon=""):
    """Icône du site : de vrais fichiers. Google n'affiche dans ses résultats ni une icône écrite dans la page (data:), ni un SVG.
    Sans Pillow, les fichiers n'existent pas : on garde l'icône écrite dans la page."""
    if Image is None:
        return ('<link rel="icon" href="%s">\n' % esc(favicon)) if favicon else ""
    return ('<link rel="icon" href="%sfavicon.ico" sizes="%s">\n<link rel="icon" type="image/png" href="%sicon-192.png" sizes="192x192">\n'
            '<link rel="apple-touch-icon" href="%sapple-touch-icon.png">\n') % (prefix, " ".join("%dx%d" % (n, n) for n in ICO), prefix, prefix)


def icon_files(marks, dist):
    """favicon.ico, icon-192.png et apple-touch-icon.png (iPhone : sur fond sombre). Le logo fait 12 cases de large : net dès que la taille est un multiple de 12."""
    big = Image.new("RGBA", (448, 448), (0, 0, 0, 0))
    draw_mark(ImageDraw.Draw(big), marks, 0, 0, 32)
    cells = Image.new("RGBA", (12, 12))
    cells.putdata([big.getpixel((x * 32 + 48, y * 32 + 48)) for y in range(12) for x in range(12)])
    cells = cells.resize((384, 384), Image.NEAREST)
    icon = lambda n: cells.resize((n, n), Image.BOX)
    icon(ICO[-1]).save(os.path.join(dist, "favicon.ico"), "ICO", sizes=[(n, n) for n in ICO], append_images=[icon(n) for n in ICO[:-1]], bitmap_format="bmp")
    icon(192).save(os.path.join(dist, "icon-192.png"), "PNG", optimize=True)
    touch, m = Image.new("RGB", (180, 180), BG), icon(144)
    touch.paste(m, (18, 18), m)
    touch.save(os.path.join(dist, "apple-touch-icon.png"), "PNG", optimize=True)


def logo_png(marks, out):
    im = Image.new("RGB", (512, 512), BG)
    draw_mark(ImageDraw.Draw(im), marks, 32, 32, 32)
    im.save(out, "PNG", optimize=True)



def privacy_page(ctx):
    cfg = ctx["cfg"]
    contact = cfg.get("contact", "contact@catchdrops.xyz")
    pub = str((cfg.get("legal") or {}).get("publisher") or "").strip()
    ana = bool((cfg.get("analytics") or {}).get("umami_website_id"))
    nl = bool((cfg.get("newsletter") or {}).get("brevo_form_url"))
    sec = lambda h, body: "<h2>%s</h2>\n%s\n" % (h, body)
    p = lambda x: "<p>%s</p>" % x
    main = (crumbs(("Privacy and legal", "")) + "<h1>Privacy and legal notice</h1>\n"
            + '<p class="intro">Short version: we collect as little as possible. No account, no wallet connection, no advertising cookies. '
            'Last updated %s.</p>\n' % day(ctx["now"].isoformat())
            + sec("Who runs catchdrops", p("catchdrops.xyz is published by %s. Contact: <a href=\"mailto:%s\">%s</a>." % (
                esc(pub) if pub else "the catchdrops team", esc(contact), esc(contact)))
                  + p("The site is hosted by GitHub Pages (GitHub, Inc., 88 Colin P Kelly Jr St, San Francisco, CA 94107, USA)."))
            + (sec("Audience measurement", p("We count visits and clicks with Umami, a privacy-friendly analytics tool. It sets no cookie, does not track you "
                   "across sites and only gives us aggregated statistics (pages viewed, countries, referral clicks). It respects your browser's "
                   "“Do Not Track” setting.")) if ana else "")
            + (sec("Newsletter", p("If you subscribe, we store your email address with our emailing provider Brevo (Sendinblue SAS, France), only to send "
                   "the catchdrops newsletter and occasional offers you agreed to. We ask you to confirm by email first (double opt-in). "
                   "Every email has a one-click unsubscribe link, and you can ask us to delete your data at any time. We never sell or share "
                   "your email.")) if nl else "")
            + sec("Data stored in your browser", p("Your points portfolio, watchlist and settings are saved only in your browser (local storage). "
                  "They never reach our servers; clearing your browser data removes them."))
            + sec("Address checks", p("When you check a public address, your browser asks public services directly (blockchain nodes, Merkl, Sablier, Hyperliquid, Lighter, "
                  "Pacifica, DefiLlama). They receive the address and your IP address, as with any website you visit. We do not receive or store the address."))
            + sec("Your rights", p("Under the GDPR you can access, correct or delete your data, and object to its use: write to "
                  "<a href=\"mailto:%s\">%s</a>. You can also file a complaint with your data protection authority (in France, the CNIL)." % (esc(contact), esc(contact))))
            + sec("Referral links", p("Some “Join” links are referral links: catchdrops may earn a reward if you sign up with them, at no extra cost to you. "
                  "They are always labelled, and they never change scores or rankings."))
            + sec("Not financial advice", p("Everything on catchdrops is information, not investment advice. Airdrops are never guaranteed, crypto assets "
                  "are risky, and you are responsible for your own decisions. Always check official sources before connecting a wallet."))
            + sec("Logos and trademarks", p("Project names and logos belong to their owners and are only used to identify them.")))
    title = "Privacy and Legal Notice · catchdrops"
    desc = "How catchdrops handles your data: cookie-free audience measurement, newsletter with double opt-in, nothing sold. Plus legal notice and disclaimers."
    return title, desc, main, [ld_item(2, "Privacy and legal", ctx["site"] + "privacy/")]


def methodology_page(ctx):
    """Méthode : comment les programmes sont notés et vérifiés (mêmes règles que la carte « Méthode » de l'accueil), en anglais.
    Page de confiance pour les lecteurs et les moteurs : qui publie, d'où viennent les données, comment marche le parrainage."""
    cfg, t = ctx["cfg"], ctx["t"]
    contact = cfg.get("contact", "contact@catchdrops.xyz")
    pub = str((cfg.get("legal") or {}).get("publisher") or "").strip()
    crit = [("Token certainty", "× 3", "How likely it is that a token and an airdrop will actually happen."),
            ("Expected generosity", "× 2", "How large the share set aside for users is likely to be."),
            ("Expected value", "× 2", "What that share could be worth, given the valuation and the token supply."),
            ("Timing", "× 1.5", "How soon the reward is expected."),
            ("Cost and risk", "× 1.5", "What farming costs in fees, capital at risk and time. The higher the rating, the cheaper and safer.")]
    rings = [r for r in (load("rings", []) or []) if isinstance(r, str)]
    main = (crumbs(("How we score", "")) + "<h1>How we score crypto airdrops</h1>\n"
            '<p class="intro">Every program on catchdrops is checked on official sources and scored out of 100 with the same five criteria. '
            "Here is exactly how it works, so you can judge each score for yourself. Nothing here is financial advice.</p>\n"
            + "<h2>The score, out of 100</h2>\n<p>Each program gets five ratings out of 10. The score is their weighted sum, so the maximum is 100:</p>\n"
            + '<div class="scroll"><table class="tbl"><thead><tr><th>Criterion</th><th>Weight</th><th>What it rates</th></tr></thead><tbody>%s</tbody></table></div>\n'
            % "".join('<tr><td><b>%s</b></td><td class="num">%s</td><td>%s</td></tr>' % c for c in crit)
            + "<p>The score is capped at 30 when the team says no token is planned.</p>\n"
            + "<h2>Tiers</h2>\n<ul><li><b>S</b>: 80 or more</li><li><b>A</b>: 65 or more</li><li><b>B</b>: 50 or more</li><li><b>C</b>: below 50</li></ul>\n"
            "<p>Programs where farming is over and only a claim is left are not scored: they are listed apart, with their deadline, on "
            '<a href="../claim/">Airdrops to claim now</a>.</p>\n'
            + (("<h2>The five rings of the radar</h2>\n<p>The radar places each program on a ring, from the most urgent to the most speculative:</p>\n<ul>%s</ul>\n"
                % "".join("<li><b>Ring %d</b> · %s</li>" % (i, esc(t(r))) for i, r in enumerate(rings))) if rings else "")
            + "<h2>Potential and difficulty</h2>\n<p>Potential is the average of the generosity and value ratings: high from 7/10, medium from 5/10. "
            "Difficulty is 10 minus the cost and risk rating, plus the weekly time the guide asks for divided by 5: easy up to 4, medium up to 6, "
            "hard above. These are rough guides, not promises.</p>\n"
            + "<h2>Value per point</h2>\n<p>$ per point = FDV × share of the supply allocated to the airdrop ÷ total points. FDVs come from pre-markets, "
            "Polymarket, the latest funding round, or assumptions stated on the program's page.</p>\n"
            + "<h2>Sources and checks</h2>\n<ul>"
            "<li>Links, X accounts, dates and amounts only come from official sources: the project's website, docs, blog, or the X account linked from its website.</li>"
            "<li>Aggregators only help us spot new programs. They are never enough on their own for a date or a figure.</li>"
            "<li>We re-check programs on official sources every day, starting with the closest deadlines. Every program page shows the date it was "
            "last verified and lists its sources.</li>"
            "<li>Doubtful or contradictory information is not published until an official source confirms it.</li>"
            "<li>Token prices are refreshed every hour. TVL figures come from DefiLlama.</li></ul>\n"
            + '<h2>Other data on the site</h2>\n<ul><li><a href="../no-token-protocols/">Protocols without a token</a>: DeFi protocols tracked by DefiLlama '
            "(public API) with at least $3M in TVL as of Nov 27, 2026, excluding the programs we already score. Their airdrop status is not checked by catchdrops.</li>"
            '<li><a href="../past-airdrops/">Past airdrops</a>: amounts from AirdropAlert as of %s; “≈” marks a catchdrops estimate from public prices.</li></ul>\n' % HIST_ASOF
            + "<h2>Referral links</h2>\n<p>Some “Join” links are referral links: catchdrops may earn a reward if you sign up with them, at no extra cost to you. "
            "They are always labelled, they must point to the project's official domain, and they never change a score or a ranking.</p>\n"
            + "<h2>Who is behind catchdrops</h2>\n<p>catchdrops.xyz is published by %s. Spotted a mistake or a suspicious link? Write to "
            '<a href="mailto:%s">%s</a>: every report is checked against official sources. More in our <a href="../privacy/">privacy and legal notice</a>.</p>\n'
            % (esc(pub) if pub else "the catchdrops team", esc(contact), esc(contact))
            + '<p class="note">catchdrops gives information, not investment advice. Airdrops are never guaranteed, and crypto assets are risky.</p>\n')
    title = fit_title("How We Score Crypto Airdrops: Method & Sources · %s" % cfg.get("site_name", "catchdrops"), "How We Score Crypto Airdrops: Method & Sources")
    desc = clip("How catchdrops checks and scores every crypto airdrop: five criteria rated out of 10, tiers from S to C, official sources only "
                "and clear referral rules.", 158)
    return title, desc, main, [ld_item(2, "How we score", ctx["site"] + "methodology/")]


def tok_en(s):
    """Quantité de tokens écrite à la française dans data/hist.json (« 1,16 Md », « 310 M ») → anglais (« 1.16B », « 310M »)."""
    s = str(s or "").strip()
    m = re.fullmatch(r"([\d\s.,]+)\s*(Md|M|k)?", s)
    if not m:
        return s
    return m.group(1).replace(" ", "").replace(",", ".") + {"Md": "B", "M": "M", "k": "K"}.get(m.group(2) or "", "")


def past_page(ctx):
    """Les airdrops passés (data/hist.json, montants AirdropAlert) et ceux de 2026 vus on-chain (data/b26.json), en anglais.
    Aucune date de construction dans la page : son empreinte ne change que si les données changent (IndexNow)."""
    t = ctx["t"]
    hist = [h for h in (load("hist", []) or []) if isinstance(h, dict) and h.get("n")]
    b26 = [b for b in (load("b26", []) or []) if isinstance(b, list) and len(b) >= 4]
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

    def mon(d):
        try:
            y, m = str(d).split("-")[:2]
            return "%s %s" % (MONTHS[int(m) - 1], y)
        except (ValueError, IndexError):
            return str(d or "")

    def usd_m(v, h):  # montants en millions de dollars ; « ≈ » : calcul catchdrops à partir des prix publics
        return ("≈ " if h.get("calc") else "") + money(v * 1e6) if num(v) else "—"

    hist.sort(key=lambda h: (-(h.get("a") if num(h.get("a")) else h.get("l") if num(h.get("l")) else -1), h["n"]))
    rows, both, down = [], 0, 0
    for h in hist:
        l, x = h.get("l"), h.get("x")
        ch = (x / l - 1) * 100 if num(l) and num(x) and l else None
        if ch is not None:
            both += 1
            down += ch < 0
        rows.append('<tr><td><b>%s</b> <span class="note">%s</span>%s</td><td class="num">%s</td><td class="num hide-s">%s</td><td class="num hide-s">%s</td>'
                    '<td class="num">%s</td><td class="num">%s%s</td><td class="num">%s</td><td class="num %s">%s</td><td class="num hide-s">%s%s</td></tr>' % (
                        esc(h["n"]), esc(h.get("t", "")), ('<span class="sub">%s</span>' % esc(t(h["note"]))) if h.get("note") else "",
                        esc(mon(h.get("d"))), esc(tok_en(h.get("tok"))), esc(("%.2f" % h["p"]).rstrip("0").rstrip(".") + "%") if num(h.get("p")) else "—",
                        esc(usd_m(l, h)), esc(usd_m(h.get("a"), h)), '<span class="sub">on launch day</span>' if h.get("ath") and num(h.get("a")) else "",
                        esc(usd_m(x, h)), "" if ch is None else "dn" if ch < 0 else "up", esc(pct(ch)) if ch is not None else "—",
                        esc(money(h["w"])) if num(h.get("w")) else "—", '<span class="sub">estimated</span>' if h.get("est") and num(h.get("w")) else ""))
    top = [h["n"] for h in hist[:3]]
    b_rows = "".join('<tr><td><b>%s</b><span class="sub">%s</span></td><td class="num">%s</td><td class="num %s">%s</td></tr>' % (
        esc(b[0]), esc(" · ".join(x for x in (t(b[1]), t(b[4]) if len(b) > 4 and b[4] else "") if x)), esc(money(b[2] * 1e6)) if num(b[2]) else "—",
        "dn" if num(b[3]) and b[3] < 0 else "up", esc(pct(b[3])) if num(b[3]) else "—") for b in b26)
    main = (crumbs(("Past airdrops", "")) + "<h1>Past crypto airdrops, compared</h1>\n"
            '<p class="intro">The %d biggest airdrops so far, ranked by their value at peak: the tokens given, the share of the supply, and what they were '
            "worth at launch, at their peak and on %s.%s</p>\n" % (len(hist), HIST_ASOF, (" %d of the %d airdrops with both figures were worth less on that day than at launch." % (down, both)) if both else "")
            + hub_links(ctx, "past-airdrops")
            + '<div class="scroll"><table class="tbl"><thead><tr><th>Airdrop</th><th>Date</th><th class="hide-s">Tokens</th><th class="hide-s">%% of supply</th>'
            "<th>At launch</th><th>Peak</th><th>%s</th><th>Since launch</th><th class=\"hide-s\">Per wallet at peak</th></tr></thead><tbody>%s</tbody></table></div>\n" % (esc(HIST_ASOF), "".join(rows))
            + '<p class="note">Amounts from AirdropAlert as of %s; “≈” marks a catchdrops estimate from public prices. Rows without amounts are major airdrops '
            "listed for reference, with no value tracked in this snapshot. Past airdrops say nothing about future ones. Not financial advice.</p>\n" % HIST_ASOF
            + (("<h2>2026 airdrops seen on-chain</h2>\n"
                '<div class="scroll"><table class="tbl"><thead><tr><th>Token</th><th>Value at claim</th><th>Change vs first week</th></tr></thead><tbody>%s</tbody></table></div>\n'
                '<p class="note">Bitquery, January to September 2026, on Ethereum, BNB Chain, Base and Arbitrum.</p>\n' % b_rows) if b_rows else "")
            + '<p class="note">Looking for airdrops you can still farm or claim? See <a href="../airdrops/">all live airdrops, ranked</a> and '
            '<a href="../claim/">airdrops to claim now</a>. How we work: <a href="../methodology/">our method</a>.</p>\n')
    title = fit_title("Biggest Crypto Airdrops Ever: %d Past Airdrops Compared" % len(hist), "Past Crypto Airdrops: %d Airdrops Compared" % len(hist))
    desc = clip("The %d biggest crypto airdrops so far, including %s: share of supply, value at launch, at peak and on %s, and per wallet."
                % (len(hist), " and ".join(top[:2]), HIST_ASOF), 158)
    return title, desc, main, [ld_item(2, "Past airdrops", ctx["site"] + "past-airdrops/")]


def notfound_page(ctx):
    """Page 404 de GitHub Pages (dist/404.html) : servie à n'importe quelle adresse inconnue, donc liens absolus (voir build)."""
    main = (crumbs(("Page not found", "")) + '<h1>Page not found</h1>\n<p class="intro">There is nothing at this address. The program may have ended or moved: '
            "the pages below are kept up to date.</p>\n" + hub_links(ctx) + '<p class="cta"><a class="btn pri" href="../">Open the live radar</a></p>\n')
    return "Page Not Found · %s" % ctx["cfg"].get("site_name", "catchdrops"), "This page does not exist on catchdrops.", main

def signatures(ctx, pages):
    """{adresse: [empreinte, date du dernier changement]}. L'empreinte porte sur le contenu utile (sans les cours ni les heures) : elle sert à ne
    signaler aux moteurs que les pages qui changent, et à donner la vraie date de modification dans le sitemap (Google ignore les dates fausses).
    La date vient de data/indexnow.json, tenu à jour par indexnow.py : si l'empreinte n'a pas changé, l'ancienne date reste."""
    import hashlib
    keys = ("n", "st", "sum", "ring", "sub", "due", "dueTxt", "dueS", "ver", "todo", "risks", "links", "src", "allocTxt", "fundTxt", "valoTxt", "pts", "tk", "cost", "cat", "ch")
    fp = lambda o: hashlib.sha256(json.dumps(o, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
    byid = {p["id"]: fp({k: p.get(k) for k in keys} | {"ref": ctx["refs"].get(p["id"]), "guide": ctx["guides"].get(p["id"])}) for p in ctx["farms"]}
    sig = {ctx["site"]: fp(sorted(byid.items()))}
    for slug, members in pages.items():
        sig[ctx["site"] + slug + "/"] = byid.get(slug) or fp(members)
    old, today = load("indexnow", {}) or {}, ctx["now"].strftime("%Y-%m-%d")
    known = lambda u, s: isinstance(old.get(u), list) and len(old[u]) == 2 and old[u][0] == s
    return {u: old[u] if known(u, s) else [s, today] for u, s in sig.items()}


def build(cfg, tm, dist, analytics="", favicon="", favicon_svg=""):
    """Écrit les pages des fiches et les pages thématiques, les images d'aperçu, sitemap.xml, robots.txt et llms.txt.
    Renvoie (nombre de pages de fiches, images ou non, empreintes des adresses pour IndexNow)."""
    farms = pages_of(load("farms", []))
    t = lambda s: i18n.tr_value(s, tm) if isinstance(s, str) and s else s
    site = cfg.get("site_url", "").rstrip("/") + "/"
    images = Image is not None and os.path.exists(path("assets", "fonts", "Inter-Bold.otf"))
    meta = load("meta", {}) or {}
    now = parse_ts(meta.get("updatedAt")) or dt.datetime.now(dt.timezone.utc)
    ctx = {"t": t, "cfg": cfg, "site": site, "images": images, "farms": farms, "market": load("market", {}) or {}, "refs": load("refs", {}) or {},
           "analytics": analytics, "favicon": favicon, "dist": dist, "logos": set(), "now": now, "events": load("events", []) or [],
           "guides": load("guides", {}) or {}, "claim_steps": load("guide_claim_steps", []) or [], "testnets": load("testnets", []) or [], "tn_note": load("testnets_note", ""), "db": load("db", []) or [], "hash": ""}
    marks = mark_paths(favicon_svg)
    if Image is not None and marks:
        icon_files(marks, dist)
    if images:
        os.makedirs(os.path.join(dist, "og"), exist_ok=True)
        og_site(farms, t, marks, cfg, os.path.join(dist, "og.png"))
        logo_png(marks, os.path.join(dist, "logo.png"))
    members = {}
    for p in farms:
        d = os.path.join(dist, p["id"])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(fiche_html(p, ctx))
        members[p["id"]] = p["id"]
        if images:
            og_fiche(p, t, marks, cfg, ctx["market"].get(p["id"]), os.path.join(dist, "og", p["id"] + ".png"))
    hubs = [("airdrops", hub_airdrops, "farms"), ("claim", hub_claim, "claim"), ("calendar", hub_calendar, "calendrier"),
            ("testnets", hub_testnets, "testnets"), ("no-token-protocols", hub_notoken, "annuaire")]
    for slug, fn, hsh in hubs:
        title, desc, main, ld = fn(ctx)
        ctx["hash"] = hsh
        d = os.path.join(dist, slug)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page(ctx, slug, title, desc, main, ld=ld, active=slug))
        members[slug] = {"airdrops": [(p["id"], p.get("st"), p.get("sub"), p.get("due")) for p in farms],
                         "claim": [(p["id"], p.get("st"), p.get("due")) for p in farms if is_claim(p)] + [e for e in ctx["events"] if e.get("k") == "claim"],
                         "calendar": ctx["events"] + [(p["id"], p.get("due"), p.get("dueTxt")) for p in farms if p.get("due")],
                         "testnets": ctx["testnets"], "no-token-protocols": [r[:3] + r[4:] for r in ctx["db"] if isinstance(r, list)]}[slug]
    title, desc, main, ld = privacy_page(ctx)
    os.makedirs(os.path.join(dist, "privacy"), exist_ok=True)
    open(os.path.join(dist, "privacy", "index.html"), "w", encoding="utf-8").write(page(ctx, "privacy", title, desc, main, ld=ld))
    for slug, fn in (("past-airdrops", past_page), ("methodology", methodology_page)):  # pages de fond (EXTRA) : dans le sitemap et IndexNow
        title, desc, main, ld = fn(ctx)
        os.makedirs(os.path.join(dist, slug), exist_ok=True)
        open(os.path.join(dist, slug, "index.html"), "w", encoding="utf-8").write(page(ctx, slug, title, desc, main, ld=ld))
        members[slug] = main
    import articles
    title, desc, main, ld, sg = articles.guides_page(ctx)
    os.makedirs(os.path.join(dist, "guides"), exist_ok=True)
    open(os.path.join(dist, "guides", "index.html"), "w", encoding="utf-8").write(page(ctx, "guides", title, desc, main, ld=ld, active="guides"))
    members["guides"] = sg
    for a in articles.ARTICLES:
        title, desc, main, ld, data, sg = articles.article(ctx, a)
        os.makedirs(os.path.join(dist, a["slug"]), exist_ok=True)
        open(os.path.join(dist, a["slug"], "index.html"), "w", encoding="utf-8").write(
            page(ctx, a["slug"], title, desc, main, site + "og/" + a["slug"] + ".png" if images else "", "article", ld, "guides", data=[data]))
        members[a["slug"]] = sg
        if images:
            og_article(a["h1"], a["sum"], marks, cfg, os.path.join(dist, "og", a["slug"] + ".png"))
    import checker
    title, desc, main, ld, data, members[checker.SLUG] = checker.checker_page(ctx)
    os.makedirs(os.path.join(dist, checker.SLUG), exist_ok=True)
    open(os.path.join(dist, checker.SLUG, "index.html"), "w", encoding="utf-8").write(
        page(ctx, checker.SLUG, title, desc, main, site + "og/" + checker.SLUG + ".png" if images else "", ld=ld, active=checker.SLUG, data=[data]))
    if images:
        og_article(checker.H1, checker.SUM, marks, cfg, os.path.join(dist, "og", checker.SLUG + ".png"), "Free tool, nothing to sign", checker.SLUG)
    # page 404 de GitHub Pages : servie à n'importe quelle profondeur, donc adresses absolues ; jamais référencée
    title, desc, main = notfound_page(ctx)
    nf = page(ctx, "404", title, desc, main, robots="noindex")
    open(os.path.join(dist, "404.html"), "w", encoding="utf-8").write(nf.replace('href="../', 'href="/').replace('src="../', 'src="/'))
    for slug, cat, ps in cats(ctx):
        title, desc, main, ld = hub_cat(ctx, slug, cat, ps)
        ctx["hash"] = "farms"
        d = os.path.join(dist, slug)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page(ctx, slug, title, desc, main, ld=ld, active=slug))
        members[slug] = [(p["id"], p.get("st"), p.get("sub")) for p in ps]
    ctx["hash"] = ""
    sigs, ids = signatures(ctx, members), {p["id"] for p in farms}
    when_ = lambda s: sigs[site + s][1]
    urls = [(site, when_(""), "hourly", "1.0")] + [(site + s + "/", when_(s + "/"), "daily", "0.9") for s in members if s not in ids] + [
        (site + p["id"] + "/", when_(p["id"] + "/"), "daily", "0.8") for p in farms]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        "<url><loc>%s</loc><lastmod>%s</lastmod><changefreq>%s</changefreq><priority>%s</priority></url>\n" % (esc(u), m, c, pr) for u, m, c, pr in urls) + "</urlset>\n"
    open(os.path.join(dist, "sitemap.xml"), "w", encoding="utf-8").write(sm)
    open(os.path.join(dist, "robots.txt"), "w", encoding="utf-8").write("User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % site)
    llms = ["# %s" % cfg.get("site_name", "catchdrops"), "",
            "> The crypto airdrop radar: %d airdrop and points programs checked on official sources, scored out of 100, with claim deadlines, "
            "a TGE calendar and live token prices. Updated hourly. Not financial advice." % len(farms), "", "## Main pages", ""]
    titles = {"airdrops": "All crypto airdrops ranked by score", "claim": "Airdrops to claim now, with deadlines and official links",
              "airdrop-checker": "Unclaimed airdrop checker: read-only, no wallet connection, no signature",
              "calendar": "Airdrop calendar: snapshots, claims and TGEs", "testnets": "Testnet airdrops worth farming",
              "no-token-protocols": "DeFi protocols without a token, ranked by TVL",
              "past-airdrops": "Past crypto airdrops compared: value at launch, at peak and today",
              "guides": "Airdrop guides, with step-by-step instructions program by program",
              "how-to-farm-airdrops": "How to farm crypto airdrops safely: setup, real costs, deadlines and claims",
              "fake-airdrop-claims": "How to spot a fake airdrop claim site, and what to do if you already signed",
              "methodology": "How catchdrops scores and checks airdrops (method and sources)"}
    llms += ["- [%s](%s%s/)" % (titles.get(s, s), site, s) for s in members if s in titles]
    llms += ["- [%s airdrops](%s%s/)" % (c, site, s) for s, c, _ in cats(ctx)]
    llms += ["", "## Airdrop guides", ""] + ["- [%s airdrop](%s%s/): %s" % (t(p["n"]), site, p["id"], clip(t(p.get("sum", "")), 140)) for p in ranked(farms)]
    open(os.path.join(dist, "llms.txt"), "w", encoding="utf-8").write("\n".join(llms) + "\n")
    return len(farms), images, sigs
