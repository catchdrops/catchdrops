"""Parcours de l'accueil dans un vrai navigateur (Playwright) : vues construites à leur première ouverture, liens profonds, espace d'exemple,
estimateur, filtres. À lancer sur un site déjà construit : python tests/test_accueil.py (sauté si Playwright manque)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from common import claim_open, is_claim, is_over, load  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("Playwright absent : test sauté")
    sys.exit(0)

URL = "file://" + os.path.join(ROOT, "dist", "index.html")
FARMS = load("farms", [])
n = lambda pg, sel: pg.evaluate("s => document.querySelectorAll(s).length", sel)
seen = lambda pg, sel: pg.evaluate("s => { const e = document.querySelector(s); return !!e && e.offsetParent !== null; }", sel)


def run(b, **kw):
    errs = []
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, **kw)
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("file:", "data:")) else r.abort())
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg, errs


def fresh(pg, hash_=""):
    pg.goto("about:blank")
    pg.goto(URL + hash_, wait_until="load")
    pg.wait_for_timeout(500)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx, pg, errs = run(b)

    # accueil : les autres vues ne sont pas construites, aucun programme n'est marqué « suivi » pour un nouveau visiteur
    fresh(pg)
    assert n(pg, "#cards .pc") == len(FARMS), "cartes"
    assert not n(pg, "#baseTbl tbody tr") and not n(pg, "#meList .mrow") and not n(pg, "#gdList .gcard"), "vues construites trop tôt"
    assert not n(pg, "#cards .fol"), "étoile « Dans mon espace » sur l'exemple"
    assert "/" in pg.inner_text("#kWeek") and pg.inner_text("#kWeek") != "0/0", "semaine de farming"
    heads = pg.evaluate("[...document.querySelectorAll('#cards .ghead')].length")
    kinds = {"o" if claim_open(q) else "s" for q in FARMS if is_claim(q)}
    assert heads == len(kinds) + 1, "groupes de cartes : %s" % heads

    # ajouter un programme depuis sa fiche : l'exemple disparaît, la ligne est prête à remplir
    pg.evaluate("document.querySelector('#cards [data-id=pacifica]').click()")
    pg.click("#fiche [data-act=track]")
    pg.wait_for_timeout(400)
    assert seen(pg, "#espace") and n(pg, "#meList .mrow") == 1, "ajout à mon espace"
    assert pg.evaluate("document.activeElement.dataset.k") == "pts", "champ des points"
    pg.evaluate("document.querySelector('.pillnav a[data-page=airdrops]').click()")
    pg.wait_for_timeout(200)
    assert n(pg, "#cards .fol") == 1, "étoile après ajout"
    pg.evaluate("document.querySelector('.pillnav a[data-page=annuaire]').click()")
    pg.wait_for_timeout(200)
    assert n(pg, "#baseTbl tbody tr") == 40 and n(pg, "#hTbl tbody tr") == len(load("hist", [])), "annuaire et archives"

    # estimateur ouvert depuis une fiche : le programme choisi n'est pas écrasé par celui par défaut
    pg.evaluate("localStorage.clear()")
    fresh(pg)
    pg.evaluate("document.querySelector('#cards [data-id=extended]').click()")
    if n(pg, "#fiche [data-act=est]"):
        pg.click("#fiche [data-act=est]")
        pg.wait_for_timeout(300)
        assert seen(pg, "#estimateur") and pg.input_value("#e-preset") == "extended", "programme de l'estimateur"
    fresh(pg, "#estimateur")
    assert seen(pg, "#estimateur") and pg.input_value("#e-preset") == "variational" and n(pg, "#estSvg *, #estFig svg *") > 5, "estimateur par lien direct"

    # liens profonds
    for h, sel, least in (("#archives", "#hTbl tbody tr", 10), ("#annuaire", "#baseTbl tbody tr", 40), ("#guides", "#gdList .gcard", 5), ("#espace", "#meList .mrow", 1), ("#routine", "#rtList .rtcard", 1)):
        fresh(pg, h)
        assert seen(pg, h) and n(pg, sel) >= least, "lien " + h
    fresh(pg, "#variational")
    assert pg.evaluate("document.querySelector('#fiche').open"), "lien d'une fiche"

    # guides : les programmes terminés sont à part
    fresh(pg, "#guides")
    pg.click("#gdKind [data-k=done]")
    assert n(pg, "#gdList .gcard") == sum(1 for q in FARMS if is_over(q)), "guides terminés"

    # cartes ou tableau : une seule présentation construite, et le choix est gardé
    fresh(pg)
    assert n(pg, "#farmTbl tbody tr") == 0, "tableau construit sans être affiché"
    pg.click("#viewTabs [data-v=table]")
    assert n(pg, "#farmTbl tbody tr") == len(FARMS), "tableau"
    pg.fill("#q", "lighter")
    assert 1 <= n(pg, "#farmTbl tbody tr") < 5, "recherche dans le tableau"
    fresh(pg)
    assert n(pg, "#farmTbl tbody tr") == len(FARMS) and n(pg, "#cards .pc") == 0, "présentation gardée"

    # recherche rapide : une archive ouvre la vue et la filtre
    pg.keyboard.press("Control+k")
    pg.fill("#ckq", "arbitrum")
    pg.wait_for_timeout(100)
    pg.evaluate("[...document.querySelectorAll('#ckList .ckit')].find(e => /Past airdrop|Airdrop passé/.test(e.textContent)).click()")
    pg.wait_for_timeout(300)
    assert seen(pg, "#archives") and n(pg, "#hTbl tbody tr") == 1, "archive depuis la recherche"
    assert not errs, errs
    ctx.close()

    # mobile : la case de consentement de la lettre a une taille normale et reste décochée
    ctx, pg, errs = run(b, is_mobile=True, has_touch=True)
    pg.set_viewport_size({"width": 390, "height": 844})
    fresh(pg)
    box = pg.evaluate("(() => { const e = document.querySelector('.nl input[type=checkbox]'); if (!e) return null; const r = e.getBoundingClientRect(); return [r.width, r.height, e.checked]; })()")
    assert box is None or (box[0] >= 16 and box[1] >= 16 and box[2] is False), "case de consentement : %s" % box
    fresh(pg, "#annuaire")
    assert pg.evaluate("document.querySelector('#bq').getBoundingClientRect().width") > 250, "recherche de l'annuaire"
    assert not errs, errs
    ctx.close()
    b.close()
print("Accueil : OK (vues à la demande, liens profonds, espace, estimateur, guides, tableau, recherche, mobile)")
