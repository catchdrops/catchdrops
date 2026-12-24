"""Articles de fond du site, en anglais, appelés par seo.build() :
  dist/guides/                  sommaire : articles et guides pas à pas des programmes
  dist/how-to-farm-airdrops/    farmer sans se faire arnaquer
  dist/fake-airdrop-claims/     reconnaître un faux site de claim
et le comparatif ajouté à la page dist/perp-dex-airdrops/ (perp_extra).

Règles : chaque fait vient d'une source citée en bas de l'article, vérifiée à la date « updated ». Les chiffres qui bougent
(programmes, échéances, cours) sont lus dans data/ à chaque construction, jamais écrits en dur. Quand le texte d'un article
change, mets à jour « updated » : cette date est affichée, donnée à Google et sert à signaler la page aux moteurs."""
import seo
from common import claim_open, is_claim, is_over, load, score

esc = seo.esc

ARTICLES = [
    {"slug": "how-to-farm-airdrops", "nav": "Farm airdrops safely", "date": "2026-12-24", "updated": "2026-12-24", "min": 6,
     "title": "How to Farm Crypto Airdrops Safely: Step-by-Step Guide",
     "h1": "How to farm crypto airdrops safely",
     "desc": "A practical guide to farming crypto airdrops: pick programs worth your time, use a separate wallet, control your costs and claim without getting scammed.",
     "sum": "From choosing a program to claiming your tokens: the setup, the real costs, the deadlines and the mistakes that get people excluded.",
     "src": [("Variational: VAR airdrop terms and conditions", "https://docs.variational.io/token/airdrop-terms-and-conditions"),
             ("MetaMask: what is a token approval", "https://support.metamask.com/stay-safe/safety-in-web3/what-is-a-token-approval/")]},
    {"slug": "fake-airdrop-claims", "nav": "Spot fake claim sites", "date": "2026-12-24", "updated": "2026-12-24", "min": 6,
     "title": "Fake Airdrop Claim Sites: How to Spot Them Before You Sign",
     "h1": "Fake airdrop claim sites: how to spot them before you sign",
     "desc": "How fake airdrop claim pages empty wallets, seven checks to run before you sign anything, and what to do right away if you have already signed.",
     "sum": "How the trap works, what each wallet request really means, seven checks before you claim, and what to do if you already signed.",
     "src": [("Scam Sniffer: 2025 crypto phishing report", "https://drops.scamsniffer.io/scam-sniffer-2025-crypto-phishing-losses-fall-83-to-84-million/"),
             ("FBI, alert I-060325-PSA: airdrop scams (June 3, 2025)", "https://www.ic3.gov/PSA/2025/PSA250603"),
             ("MetaMask: scammers, rug pulls and airdrop scams", "https://support.metamask.com/stay-safe/safety-in-web3/scammers-and-phishers-rugpulls-and-airdrop-scams"),
             ("MetaMask: what is a token approval", "https://support.metamask.com/stay-safe/safety-in-web3/what-is-a-token-approval/"),
             ("Ethereum: EIP-2612, permit signatures", "https://eips.ethereum.org/EIPS/eip-2612"),
             ("Sablier: fees for withdrawals and airdrop claims", "https://docs.sablier.com/concepts/fees"),
             ("Revoke.cash: you have been scammed, now what?", "https://revoke.cash/learn/security/what-to-do-when-scammed")]},
]

# Ce qu'un point a rapporté (mêmes chiffres que le tableau de l'accueil, site/template.html) : programme, période, tokens par point,
# valeur au lancement, au plus haut, puis identifiant du cours et ratio pour la valeur du jour
BENCH = [("Hyperliquid", "genesis, Nov 2024", "≈ 5 HYPE", "≈ $16–32", "≈ $490", "hyperevm", 5),
         ("Lighter", "Seasons 1 and 2, Dec 2025", "≈ 20 LIT", "≈ $47–54", "≈ $160", "lighter", 20),
         ("Extended", "Xpoints, closed Nov 5, 2026", "≈ 4.29 XTEN", "≈ $0.56", "≈ $0.77 (Dec 19)", "extended", 4.29)]


# ------------------------------------------------------------------ morceaux communs
def link(slug, text):
    return '<a href="../%s/">%s</a>' % (slug, text)


def ul(items):
    return "<ul>%s</ul>\n" % "".join("<li>%s</li>" % x for x in items)


def table(heads, rows):
    return '<div class="scroll"><table class="tbl"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>\n' % (
        "".join("<th>%s</th>" % h for h in heads), "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in r) for r in rows))


def names(ctx, ps, limit=8):
    """« A, B and C », avec un lien vers chaque fiche."""
    ls = [link(p["id"], esc(ctx["t"](p["n"]))) for p in ps]
    more = len(ls) - limit
    if more > 1:
        ls = ls[:limit] + ["%d more" % more]
    return ls[0] if len(ls) == 1 else ", ".join(ls[:-1]) + " and " + ls[-1] if ls else ""


def farmable(ctx, cat=None):
    """Programmes encore à farmer, du mieux au moins bien noté."""
    return [p for p in seo.ranked(ctx["farms"]) if not is_claim(p) and not is_over(p) and (cat is None or p.get("cat") == cat)]


def rhythm(ctx, ps):
    """Tableau « quand tombent les points », pour les programmes dont le guide le dit."""
    t, rows = ctx["t"], []
    for p in ps:
        g = ctx["guides"].get(p["id"]) or {}
        if g.get("day"):
            rows.append((link(p["id"], "<b>%s</b>" % esc(t(p["n"]))), esc(t(g["day"])), ("about %d min" % g["min"]) if g.get("min") else "—"))
    return table(("Program", "When points land", "Time a week"), rows) if rows else ""


def past_counts():
    """(airdrops passés dont on connaît la valeur au lancement et récente, ceux qui valent moins)."""
    both = [h for h in (load("hist", []) or []) if h.get("l") and h.get("x")]
    return len(both), sum(1 for h in both if h["x"] < h["l"])


# ------------------------------------------------------------------ article 1 : farmer sans se faire arnaquer
def farm_body(ctx):
    farms, t = ctx["farms"], ctx["t"]
    n = lambda *rings: sum(1 for p in farms if p.get("ring") in rings)
    both, down = past_counts()
    top = [p for p in farmable(ctx) if p.get("ring") in (1, 2, 3)][:5]
    due = [p for p in seo.claims_of(farms)[0] if p.get("due")]
    return (
        '<p class="intro">Farming an airdrop means using a crypto app before it has a token, in the hope of receiving some when it launches. '
        "A few programs have paid very well. Others pay less than they cost, and all of them attract scammers. "
        "Here is the whole path, from choosing a program to claiming your tokens.</p>\n"
        '<div class="card box"><b>In short</b>' + ul([
            "Pick programs where a token is likely and the cost is under your control.",
            "Use a separate wallet that holds only the money you farm with.",
            "Count every fee. An airdrop only pays off if your points are worth more than they cost you.",
            "Use one account, like a normal user. Extra wallets and fake volume get people excluded.",
            "Claim only from the project's own site, and before the deadline."]) + "</div>\n"

        "<h2>What you are really farming</h2>\n"
        "<p>Most programs now run on points. You trade, lend, hold or test something, you collect points, and later the team may turn them into tokens. "
        "Two things stay unknown until the end: whether there will be a token at all, and what it will be worth.</p>\n"
        "<p>Of the %d programs on our radar today, %d have a confirmed token or reward, %d run points with no token announced, and %d have confirmed nothing. "
        "You will find them all, ranked, on the %s.</p>\n" % (len(farms), n(0, 1, 2), n(3), n(4), link("airdrops", "airdrop list"))

        + "<h2>1. Choose programs worth your time</h2>\n<p>Ask five questions before you start:</p>\n" + ul([
            "<b>How certain is the token?</b> A team that writes about its token in the official docs beats a rumor on X.",
            "<b>How big is the users' share?</b> Look for the percentage of the supply set aside for points holders.",
            "<b>What could that share be worth?</b> The funding, the valuation and the number of points already handed out give a rough idea.",
            "<b>How long will you wait?</b> A launch planned for next quarter and “no date” are not the same commitment.",
            "<b>What does it cost, and what can go wrong?</b> Fees, locked money, liquidations, hacks."])
        + "<p>These are the five criteria behind our scores (%s). The best-rated programs still open today:</p>\n" % link("methodology", "full method")
        + seo.fiche_table(ctx, top)

        + "<h2>2. Get set up before you deposit</h2>\n" + ul([
            "<b>Create a wallet just for farming.</b> Keep your savings in another one, ideally on a hardware wallet. If you ever sign something bad, only the farming wallet is exposed.",
            "<b>Get the app's address from the project's own site or docs</b>, then bookmark it. Do not rely on ads, replies or search results.",
            '<b>Check that your country is allowed.</b> Variational, for example, <a href="https://docs.variational.io/token/airdrop-terms-and-conditions" target="_blank" rel="noopener noreferrer">excludes</a> '
            "people in the United States, Canada, Taiwan and mainland China from its airdrop, among other places.",
            "<b>Write down your starting point:</b> the date, the amount you deposit and the fees you have already paid."])

        + "<h2>3. Know what your points cost</h2>\n<p>Farming is rarely free. On a trading app, you pay with:</p>\n" + ul([
            "<b>fees</b> on each trade, when there are any;",
            "<b>the spread</b>, the gap between the buying and the selling price. “Zero fee” apps still have one;",
            "<b>funding</b>, the payments between long and short positions while a perpetual trade stays open;",
            "<b>gas</b>, for deposits, withdrawals and on-chain apps;",
            "<b>losses</b>: a leveraged position can be liquidated, and a protocol can be hacked."])
        + "<p>Add it up every week and divide by the points you earned. Say you spent $60 and earned 4 points: each one cost you $15. "
        "If a realistic value is $10 a point, you are paying to farm, so scale down or stop.</p>\n"
        '<p>Our free <a href="../#estimateur">points estimator</a> gives a low, a base and a high value per point, and the <a href="../#espace">portfolio</a> tracks your net result. '
        "Your numbers stay in your browser. To see how much results can vary, look at %s.</p>\n" % link("perp-dex-airdrops", "what a point ended up being worth on three perp DEXs")

        + "<h2>4. Farm like a normal user</h2>\n"
        "<p>Many programs count points every week, so regular use beats one big day. Check when the week closes:</p>\n" + rhythm(ctx, farmable(ctx)[:10])
        + "<p>Stick to one account. Teams look for groups of wallets that move together and for people who trade with themselves. "
        'Variational\'s <a href="https://docs.variational.io/token/airdrop-terms-and-conditions" target="_blank" rel="noopener noreferrer">airdrop terms</a> '
        "let it treat wallets under common control as a single participant, cancel their allocation and even ask for delivered tokens back.</p>\n"

        "<h2>5. Do not miss the last step</h2>\n"
        "<p>Some airdrops need one more action from you: registering, signing terms or choosing an option. Miss it and the tokens are gone. "
        "Variational, for example, set its registration deadline on February 27, 2027: any allocation not registered by then is forfeited.</p>\n"
        + (("<p>The claim deadlines we track right now:</p>\n" + seo.fiche_table(ctx, due, ranks=False, due=True)) if due else "")
        + "<p>All the dates are on the %s.</p>\n" % link("calendar", "airdrop calendar")

        + "<h2>6. Claim without getting robbed</h2>\n"
        "<p>The claim is the riskiest moment, because you expect to sign something. Go through the project's own site, read every wallet request, "
        "and never pay a “release fee”: a real claim costs gas, and at most a small fee shown in the official app. We wrote a separate guide on this: %s.</p>\n" % link("fake-airdrop-claims", "how to spot a fake claim site")

        + "<h2>7. Decide what happens after the claim</h2>\n"
        "<p>Nothing says the token will hold its price. Of the %d %s with both figures, %d were worth less on %s than at launch. "
        "That is not a signal to sell. It is a reason to decide in advance what you will do.</p>\n" % (both, link("past-airdrops", "past airdrops"), down, seo.HIST_ASOF)
        + "<p>When tokens arrive, note the date, the amount and the price. In many countries, receiving or selling them can be taxed. "
        "We are not tax advisers, so check the rules where you live.</p>\n"

        "<h2>Common questions</h2>\n"
        "<h3>Is airdrop farming free?</h3>\n<p>%s usually are, because you use test tokens. Trading and lending programs need real money, and you can lose it.</p>\n"
        "<h3>How much can I make?</h3>\n<p>Nobody can tell you in advance. Past points have been worth anything from under a dollar to several hundred dollars at their peak, "
        "and many programs never pay. Only use money you can afford to lose.</p>\n"
        "<h3>How long does it take?</h3>\n<p>Usually months. Many programs have no end date.</p>\n"
        "<h3>Can I use several wallets to earn more?</h3>\n<p>It is the easiest way to lose everything you farmed. One person, one account.</p>\n" % link("testnets", "Testnets"))


def farm_sig(ctx):
    return [[(p["id"], p.get("st"), p.get("sub")) for p in farmable(ctx)[:10]], [(p["id"], p.get("due")) for p in seo.claims_of(ctx["farms"])[0]]]


# ------------------------------------------------------------------ article 2 : reconnaître un faux site de claim
def fake_body(ctx):
    t = ctx["t"]
    live, wait = seo.claims_of(ctx["farms"])
    rows = []
    for p in live:
        off = [l for l in p.get("links") or [] if len(l) > 1 and not seo.SOCIAL.match(seo.host(l[1]))]
        if off:
            rows.append((link(p["id"], "<b>%s</b>" % esc(t(p["n"]))),
                         '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (esc(off[0][1]), esc(seo.host(off[0][1]))),
                         esc(seo.when(p["due"]) if p.get("due") else t(p.get("dueS", "")) or "—")))
    return (
        '<p class="intro">A fake claim page copies a real project, tells you that tokens are waiting, and asks your wallet for one signature. That signature is the theft. '
        "Scam Sniffer counted about $84 million stolen by this kind of phishing in 2025, from 106,000 victims, on Ethereum and compatible chains alone. "
        "That is 83% less than in 2024, and still about 290 people a day.</p>\n"
        '<div class="card box"><b>In short</b>' + ul([
            "Reach the claim page from the project's own site or docs, never from a DM, a reply, an ad or an email.",
            "A real claim costs gas, and at most a small fee shown in the official app (Sablier charges about $1 to $2). Never a deposit.",
            "Never type your recovery phrase, anywhere.",
            "If your wallet asks for a token approval or a “permit” during a claim, stop.",
            "If you have already signed, revoke the permission first and ask questions later."]) + "</div>\n"

        "<h2>How the trap works</h2>\n<ol>"
        "<li><b>The bait.</b> A message, a reply under an official post, an ad, an email, or a token that shows up in your wallet by itself.</li>"
        "<li><b>The copy.</b> A site that looks like the real one, at an address that is one letter off.</li>"
        "<li><b>The rush.</b> A countdown, a limited number of spots, a “last chance”.</li>"
        "<li><b>The signature.</b> You connect your wallet and accept a request that hands over your tokens, right away or later.</li></ol>\n"
        '<p>In a <a href="https://www.ic3.gov/PSA/2025/PSA250603" target="_blank" rel="noopener noreferrer">June 2025 alert</a> about fake airdrops on the Hedera network, '
        "the FBI described the same baits: links hidden in the memo of tokens people receive, posts on social media and phishing emails.</p>\n"

        "<h2>What your wallet is really asking</h2>\n"
        "<p>Read the request in your wallet, not the button on the site. The button can say “Claim” while the wallet shows something else.</p>\n"
        + table(("Request", "What it means", "During a claim"), [
            ("<b>Connect</b>", "The site sees your address and your balances. It cannot move anything yet.", "Normal"),
            ("<b>Transaction to the claim contract</b>", "You pay gas and receive tokens.", "Normal, if the contract is the one in the project's docs"),
            ("<b>Text message to sign</b>", "Often the terms of the airdrop. It names no token, no amount and no spender.", "Can be normal. If you cannot read it, refuse"),
            ("<b>Approve, or spending cap</b>", "A contract may take that token from your wallet, up to the limit, without asking you again.", '<span class="dn">Stop</span>'),
            ("<b>Permit, or Permit2</b>", "The same permission, given with a signature that costs no gas.", '<span class="dn">Stop</span>'),
            ("<b>Set approval for all</b>", "Access to every NFT you own in a collection.", '<span class="dn">Stop</span>'),
            ("<b>Account upgrade or delegation</b> (EIP-7702)", "A contract may act on behalf of your account.", '<span class="dn">Stop</span>'),
            ("<b>Recovery phrase</b>", "Total control of your wallet, forever.", '<span class="dn">Never</span>')])
        + "<p>You do not need to give access to your tokens in order to receive new ones. That is why an approval or a permit has no place in a claim. "
        "Permits are the favorite tool of these scammers: the largest theft Scam Sniffer recorded in 2025, $6.5 million, came from a single permit signature.</p>\n"
        "<p>These are the words used by Ethereum wallets. On Solana they change, but the rule does not: look at the balance changes your wallet announces, and refuse if anything leaves.</p>\n"

        "<h2>Seven checks before you claim</h2>\n<ol>"
        "<li><b>Start from the source.</b> Type the project's address yourself or open your own bookmark.</li>"
        "<li><b>Cross-check it in two official places:</b> the project's docs, and the X account linked from its site.</li>"
        "<li><b>Read the address slowly.</b> In exarnple.com, the “m” is an “r” followed by an “n”.</li>"
        "<li><b>Check that the claim is open.</b> Scammers love the days before a launch.%s</li>"
        "<li><b>Look at the price.</b> A “release fee”, a “verification deposit” or a “tax to unlock” is always a scam.</li>"
        "<li><b>Read each wallet request</b> against the table above, and refuse what you do not understand. You can always come back later.</li>"
        "<li><b>Claim with your farming wallet only,</b> and keep nothing else of value on it.</li></ol>\n" % (
            (" Right now, %s %s announced a reward but not opened the claim yet." % (names(ctx, wait), "have" if len(wait) > 1 else "has")) if wait else "")

        + (("<h2>Official sites for the claims open today</h2>\n<p>We checked these addresses on the projects' own channels. This list follows our %s.</p>\n" % link("claim", "claim page"))
           + table(("Program", "Official site", "Deadline"), rows) if rows else "")

        + "<h2>Tokens or NFTs you never asked for</h2>\n"
        "<p>If an unknown token appears in your wallet, leave it alone. MetaMask describes the usual pattern: you try to swap it, nothing happens, and a message sends you to a site to “claim” it. "
        "That site is the trap. Hide the token or the NFT, and do not click any link it shows.</p>\n"

        "<h2>If you have already signed</h2>\n<p>Act according to what happened. These steps come from the Revoke.cash guide:</p>\n" + ul([
            "<b>You approved a token or signed a permit.</b> Type revoke.cash in your browser and revoke the approval, including the one given to Permit2. Until you do, the tokens can still be taken.",
            "<b>You typed your recovery phrase, or new funds leave as soon as they arrive.</b> That wallet is lost. From a clean device, create a new one, move what is left, and abandon the old one.",
            "<b>You accepted a malicious delegation (EIP-7702).</b> Treat it like a stolen recovery phrase: removing the delegation is not enough.",
            "<b>You sent the tokens yourself.</b> The transfer cannot be undone, but the wallet itself is not compromised."])
        + "<p>Nobody can reverse an on-chain transfer. The FBI and Revoke.cash both warn that people who offer to recover your funds may be running a second scam.</p>\n"
        '<p>Then report it: to your local police, to the exchange if the funds went through one and, in the United States, to the FBI at <a href="https://www.ic3.gov" target="_blank" rel="noopener noreferrer">ic3.gov</a>. '
        "Keep the addresses, the amounts, the dates and the transaction IDs.</p>\n"

        "<h2>Common questions</h2>\n"
        "<h3>Can a site empty my wallet if I only connect it?</h3>\n<p>Connecting shares your address. It does not let the site move anything. The danger starts with the next request.</p>\n"
        "<h3>Is a signature safe if there is no gas fee?</h3>\n<p>No. A permit costs nothing to sign and can give the same access as an approval.</p>\n"
        "<h3>Will catchdrops ever ask me to sign something?</h3>\n<p>No. The site never asks for a signature or a recovery phrase, and everything works without connecting a wallet.</p>\n")


def fake_sig(ctx):
    live, wait = seo.claims_of(ctx["farms"])
    return [[(p["id"], p.get("due"), p.get("links")) for p in live], [p["id"] for p in wait]]


BODY = {"how-to-farm-airdrops": (farm_body, farm_sig), "fake-airdrop-claims": (fake_body, fake_sig)}


def article(ctx, a):
    """(titre, description, corps, fil d'Ariane, données structurées, empreinte) d'un article."""
    site, name = ctx["site"], ctx["cfg"].get("site_name", "catchdrops")
    day = seo.day(a["updated"])
    others = [b for b in ARTICLES if b["slug"] != a["slug"]]
    main = (seo.crumbs(("Guides", "../guides/"), (a["nav"], "")) + '<article class="art">\n<h1>%s</h1>\n<p class="by">By %s · %s %s · %d min read</p>\n' % (
                esc(a["h1"]), esc(name), "Published" if a["updated"] == a["date"] else "Updated", esc(day), a["min"])
            + BODY[a["slug"]][0](ctx)
            + '<h2>Sources</h2>\n<ul class="src">%s</ul>\n<p class="note">Sources checked on %s. Program data, deadlines and prices on this page refresh automatically. '
              "This is information, not financial advice.</p>\n</article>\n" % (
                "".join('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></li>' % (esc(u), esc(l)) for l, u in a["src"]), esc(day))
            + '<h2>Keep reading</h2><div class="more">%s</div>\n' % "".join('<a href="../%s/">%s<span>%s</span></a>' % x for x in
                [(b["slug"], esc(b["h1"]), esc(b["sum"])) for b in others]
                + [("perp-dex-airdrops", "Perp DEX airdrops, compared", "When points land, what they cost and what past points were worth."),
                   ("guides", "All the guides", "Step-by-step instructions, program by program.")]))
    org = {"@type": "Organization", "name": name, "url": site, "logo": {"@type": "ImageObject", "url": site + "logo.png"}}
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": a["h1"], "description": a["desc"], "image": site + "og/" + a["slug"] + ".png",
          "datePublished": a["date"], "dateModified": a["updated"], "author": org, "publisher": org, "mainEntityOfPage": site + a["slug"] + "/", "inLanguage": "en"}
    return a["title"], a["desc"], main, [seo.ld_item(2, "Guides", site + "guides/"), seo.ld_item(3, a["h1"], site + a["slug"] + "/")], ld, [a["updated"], a["h1"], BODY[a["slug"]][1](ctx)]


# ------------------------------------------------------------------ sommaire des guides
def guides_page(ctx):
    t, g = ctx["t"], ctx["guides"]
    ps = [p for p in farmable(ctx) if (g.get(p["id"]) or {}).get("steps")]
    cards = [(a["slug"], a["h1"], a["sum"]) for a in ARTICLES] + [
        ("airdrop-checker", "Unclaimed airdrop checker", "Paste a public address to find rewards you never claimed."),
        ("perp-dex-airdrops", "Perp DEX airdrops, compared", "When points land, what they cost and what past points were worth."),
        ("methodology", "How we score airdrops", "The five criteria, the tiers and how we check each program."),
        ("past-airdrops", "Past airdrops, compared", "What the biggest airdrops were worth at launch, at their peak and today.")]
    rows = []
    for p in ps:
        sc, tier = score(p)
        rows.append((link(p["id"], "<b>%s</b>" % esc(t(p["n"]))) + '<span class="sub">%s</span>' % esc(t(p.get("cat", ""))), esc(t(g[p["id"]]["day"])) if g[p["id"]].get("day") else "—",
                     ("about %d min" % g[p["id"]]["min"]) if g[p["id"]].get("min") else "—", '<span class="num">%s</span><span class="sub">tier %s</span>' % (sc, tier)))
    main = (seo.crumbs(("Guides", "")) + "<h1>Airdrop guides</h1>\n"
            '<p class="intro">Start with the basics, then follow the step-by-step guide of each program. Every guide is checked on official sources and free to read.</p>\n'
            + seo.hub_links(ctx, "guides")
            + '<h2>Start here</h2><div class="more">%s</div>\n' % "".join('<a href="../%s/">%s<span>%s</span></a>' % (s, esc(h), esc(d)) for s, h, d in cards)
            + "<h2>Step by step, program by program</h2>\n<p>%d programs still open, from the best score to the lowest. Each page lists the steps, the weekly routine, the tips and the traps.</p>\n" % len(ps)
            + table(("Program", "When points land", "Time a week", "Score"), rows)
            + '<p class="note">No airdrop is guaranteed, and farming can lose money. Not financial advice.</p>\n')
    title = "Crypto Airdrop Guides: Farm, Track and Claim Safely"
    desc = seo.clip("Free guides to farm crypto airdrops: how to start, how to spot fake claim sites, how points programs compare, and step-by-step instructions for %d programs." % len(ps), 158)
    return title, desc, main, [seo.ld_item(2, "Guides", ctx["site"] + "guides/")], [[(p["id"], g[p["id"]].get("day"), g[p["id"]].get("min"), score(p)) for p in ps], [a["updated"] for a in ARTICLES]]


# ------------------------------------------------------------------ comparatif des perp DEX, ajouté à leur page de catégorie
def perp_extra(ctx, ps):
    t, g = ctx["t"], ctx["guides"]
    live = [p for p in seo.ranked(ps) if not is_claim(p) and not is_over(p) and p.get("ring") in (1, 2, 3)]
    conf, open_ = [p for p in live if p.get("ring") in (1, 2)], [p for p in live if p.get("ring") == 3]
    rows = []
    for p in live:
        x = g.get(p["id"]) or {}
        rows.append((link(p["id"], "<b>%s</b>" % esc(t(p["n"]))), esc(t(p.get("st", ""))), esc(t(x["day"])) if x.get("day") else "—",
                     ("about %d min" % x["min"]) if x.get("min") else "—", esc(t(p.get("cost") or "—"))))
    bench = []
    for n, when, tok, launch, peak, mid, r in BENCH:
        mk = ctx["market"].get(mid)
        bench.append(("<b>%s</b><span class=\"sub\">%s</span>" % (esc(n), esc(when)), esc(tok), '<span class="num">%s</span>' % esc(launch), '<span class="num">%s</span>' % esc(peak),
                      ('<span class="num">≈ %s</span><span class="sub">%s at %s</span>' % (esc(seo.money(mk["p"] * r)), esc(mk["sym"]), esc(seo.money(mk["p"])))) if mk else "—"))
    return ("<h2>How the points programs compare</h2>\n<p>Programs you can still farm, with the day their points land and what you pay to take part.</p>\n"
            + table(("Program", "Token", "When points land", "Time a week", "What you pay"), rows)
            + (("<p><b>Token already confirmed or launched:</b> %s.</p>\n" % names(ctx, conf)) if conf else "")
            + (("<p><b>Points, but no token announced:</b> %s. Points programs often end in an airdrop, with no guarantee.</p>\n" % names(ctx, open_)) if open_ else "")
            + "<h2>What a point ended up being worth</h2>\n<p>Here are three perp DEXs whose points became tokens at a rate we could work out. The gap between them is the best reminder that a point has no fixed value.</p>\n"
            + table(("Program", "Tokens per point", "At launch", "At peak", "Now"), bench)
            + '<p class="note">catchdrops estimates from public prices and published or observed conversion rates. Past results say nothing about the next ones.</p>\n'
            "<h2>What you really pay on a perp DEX</h2>\n" + ul([
                "<b>Trading fees</b>, charged on each order when there are any.",
                "<b>The spread</b>, which exists even on “zero fee” platforms.",
                "<b>Funding</b>, paid between long and short positions while your trade stays open.",
                "<b>Liquidations.</b> Leverage raises your volume, and it can also wipe out your deposit."])
            + "<p>Divide those costs by the points you earned: that is your cost per point. If it is higher than what a point could realistically be worth, stop. "
            "Our guide explains %s.</p>\n" % link("how-to-farm-airdrops", "how to farm airdrops safely"))
