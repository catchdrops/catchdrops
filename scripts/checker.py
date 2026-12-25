"""Page dist/airdrop-checker/ : vérificateur de récompenses non réclamées, en anglais, appelé par seo.build().

Lecture seule : le script (site/checker.js) interroge des services publics depuis le navigateur du visiteur. Rien ne passe par un
serveur catchdrops, aucune clé, aucune signature. Sources et règles d'usage vérifiées le 24 décembre 2026 :
  Merkl        developers.merkl.xyz/integrate-merkl/user-rewards et /resources/attribution (logo, libellé et couleur du bouton imposés)
  Sablier      docs.sablier.com/api/streams/indexers (indexeur public) ; montant exact lu dans le contrat (withdrawableAmountOf) ; frais : /concepts/fees
  Hyperliquid  hyperliquid.gitbook.io, info endpoint, « referral »
Aucun outil ne voit tous les airdrops : la page le dit, et renvoie vers les claims ouverts suivis par catchdrops (data/farms.json)."""
import seo
from common import path

esc = seo.esc
SLUG = "airdrop-checker"
H1 = "Unclaimed airdrop checker"
SUM = "Paste a public address to find rewards you never claimed. Free, read-only: no wallet connection, nothing to sign."

CSS = """.ck{display:flex;flex-wrap:wrap;gap:10px;margin:20px 0 10px}
.ck input{flex:1 1 320px;min-width:0;min-height:50px;padding:0 16px;border-radius:12px;border:1px solid var(--line2);background:var(--card);color:var(--ink);font:500 15px "Geist Mono",monospace}
.ck input:focus{outline:2px solid var(--mint);outline-offset:1px}.ck .btn{min-height:50px;padding:0 22px;font:inherit;font-weight:600;cursor:pointer}.ck .btn:disabled{opacity:.6;cursor:default}
.cks{margin:0 0 8px;color:var(--mute);font-size:14px}.cks:empty{display:none}.cks button{min-height:32px;margin:2px 4px 2px 0;padding:0 10px;border:1px solid var(--line2);border-radius:999px;background:none;color:var(--ink);font:500 13px "Geist Mono",monospace;cursor:pointer}.cks button:hover{border-color:var(--mint)}
.ckm{margin:16px 0;padding:14px 16px;border:1px solid var(--line2);border-radius:14px;background:var(--card)}.ckm.err{border-color:rgba(255,92,122,.55)}
.cka{margin:22px 0 0;color:var(--mute);font-size:14px}.ckt{margin:4px 0 14px;font-size:22px;letter-spacing:-.015em}.ckt b{color:var(--mint)}
.ckg{columns:2 340px;column-gap:12px}
.ckc{break-inside:avoid;margin:0 0 12px;padding:16px 18px;border:1px solid var(--line2);border-radius:18px;background:var(--card)}
.ckh{display:flex;justify-content:space-between;gap:12px;padding-bottom:12px}.ckh b{font-size:18px;line-height:1.3}.ckh span,.ckr span{display:block;color:var(--mute);font-size:13px;line-height:1.4}
.ckr{display:flex;align-items:center;gap:12px;padding:10px 0;border-top:1px solid var(--line)}.ckr>div:first-child{flex:1;min-width:0;overflow-wrap:anywhere}.ckv{text-align:right}.ckr .btn{min-height:40px;padding:0 12px;font-size:13px}
.ckd summary{display:flex;align-items:center;min-height:44px;border-top:1px solid var(--line);color:var(--mute);font-size:14px;cursor:pointer}.ckd summary:hover{color:var(--ink)}
.mkb{display:flex;align-items:center;justify-content:center;gap:4px;width:100%;min-height:44px;margin:12px 0 8px;padding:8px 12px;border-radius:30px;background:#7653ff;color:#fff;font-size:16px;font-weight:600;text-decoration:none}
.mkp{display:flex;justify-content:center}.mkp img{display:block;width:auto;height:24px}.ckw{width:100%;margin-top:12px}
.ckx a{white-space:nowrap}.only-s{display:none}
@media(max-width:720px){.tbl .only-s{display:block}.ckx .pn{align-items:flex-start}}
@media(max-width:480px){.ck .btn,.ckr .btn{width:100%}.ckr{flex-wrap:wrap}}"""


def open_rows(ctx):
    """Claims ouverts, puis récompenses annoncées qui ont déjà un vérificateur officiel : [(fiche, échéance, libellé, adresse)]."""
    t, out = ctx["t"], []
    claim, wait = seo.claims_of(ctx["farms"])
    for p in claim + wait:
        links = [l for l in p.get("links") or [] if len(l) > 1 and not seo.SOCIAL.match(seo.host(l[1]))]
        chk = [l for l in links if "vérificateur" in l[0].lower()]
        if p in wait and not chk:
            continue
        l = (chk or links or [None])[0]
        out.append((p, seo.when(p["due"]) if p.get("due") else t(p.get("dueS", "")) or "—", "Official checker" if chk else "Official site", l[1] if l else ""))
    return out


def checker_page(ctx):
    t = ctx["t"]
    rows = "".join('<tr><td><div class="pn">%s<span><a href="../%s/">%s</a><span class="sub">%s</span><span class="sub only-s">%s</span></span></div></td><td>%s</td><td class="num hide-s">%s</td></tr>' % (
        ('<img src="%s" alt="" width="26" height="26" loading="lazy">' % seo.logo_url(ctx, p["n"])) if seo.logo_url(ctx, p["n"]) else "", esc(p["id"]), esc(t(p["n"])), esc(t(p.get("st", ""))),
        esc("Deadline: " + due if p.get("due") else "No deadline announced"),
        ('<a href="%s" target="_blank" rel="noopener noreferrer">%s</a><span class="sub">%s</span>' % (esc(url), esc(seo.host(url)), label)) if url else "—", esc(due))
        for p, due, label, url in open_rows(ctx))
    main = (seo.crumbs(("Airdrops", "../airdrops/"), ("Checker", "")) + "<h1>%s</h1>\n" % H1
            + '<p class="intro">%s</p>\n' % SUM
            + '<form class="ck" id="ck" novalidate><input id="ckA" type="text" placeholder="0x… public address" autocomplete="off" autocapitalize="off" spellcheck="false" aria-label="Public wallet address">'
              '<button class="btn pri" id="ckB" type="submit">Check this address</button></form>\n<p class="cks" id="ckS"></p>\n'
              '<p class="note">Never paste a private key or a seed phrase, here or anywhere else. Your address goes straight from your browser to the services below: we never receive it.</p>\n'
              '<noscript><p class="ckm">This checker needs JavaScript. You can still <a href="#open">check the open claims below</a>.</p></noscript>\n<div id="ckO" aria-live="polite"></div>\n'
            + '<h2>What it checks</h2>\n<div class="grid">'
              '<div class="card fact"><b>Merkl</b>Many DeFi protocols use Merkl to hand out rewards, and sometimes airdrops. You see what you can claim now, on every chain it covers.</div>'
              '<div class="card fact"><b>Sablier</b>Tokens released over time, such as vested airdrops. You see what you can already withdraw on the main EVM chains.</div>'
              '<div class="card fact"><b>Hyperliquid</b>Referral rewards you earned on the exchange and never claimed, in USDC.</div></div>\n'
            + "<h2>What no checker can see</h2>\n<p>No tool finds every unclaimed airdrop. Each project keeps its own list of eligible wallets, and many only show it after you sign in or sign a message. "
              "We never ask for that. For those programs, go to the official page.</p>\n"
            + '<h2 id="open">Open claims to check yourself</h2>\n' + (
                '<div class="scroll"><table class="tbl ckx"><thead><tr><th>Program</th><th>Where to check</th><th class="hide-s">Deadline</th></tr></thead><tbody>%s</tbody></table></div>\n' % rows
                if rows else '<p class="note">No open claim on the programs we track right now.</p>\n')
            + '<p class="note">Deadlines come from official announcements. The full list is on <a href="../claim/">airdrops to claim now</a>.</p>\n'
            + "<h2>Found something? Claim it safely</h2>\n<ol><li>Open the official app from this page, or type its address yourself. Never follow a link from a DM, a reply or an email.</li>"
              "<li>Read the address bar before you connect your wallet.</li>"
              "<li>Expect a network fee, and at most a small fee shown in the app (Sablier charges about $1 to $2). Never pay a deposit or an “unlock fee” to receive a reward.</li>"
              "<li>Refuse any request to approve or spend your tokens: a claim sends you tokens, it doesn’t need to take any.</li></ol>\n"
              '<p>Our guide shows <a href="../fake-airdrop-claims/">how to spot a fake claim site</a>, step by step.</p>\n'
            + '<p class="note">Amounts come from Merkl, Sablier and Hyperliquid, read live from their public services; Sablier tokens are priced with DefiLlama. catchdrops is not affiliated with any of them. Not financial advice.</p>\n')
    script = "<style>%s</style>\n<script>\n%s</script>\n" % (CSS, open(path("site", "checker.js"), encoding="utf-8").read())
    title = "Unclaimed Airdrop Checker: Free, No Wallet Connection"
    desc = "Paste a public address to find unclaimed rewards on Merkl, Sablier and Hyperliquid, plus every airdrop claim open now. Read-only: nothing to sign."
    url = ctx["site"] + SLUG + "/"
    data = {"@context": "https://schema.org", "@type": "WebApplication", "name": "catchdrops unclaimed airdrop checker", "url": url, "description": desc,
            "applicationCategory": "FinanceApplication", "operatingSystem": "Any", "browserRequirements": "Requires JavaScript", "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}
    # le script n'entre pas dans l'empreinte de la page : le retoucher ne la fait pas passer pour une page mise à jour
    return title, desc, main + script, [seo.ld_item(2, "Airdrops", ctx["site"] + "airdrops/"), seo.ld_item(3, "Checker", url)], data, main
