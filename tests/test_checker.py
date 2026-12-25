"""Page airdrop-checker/ dans un vrai navigateur (Playwright), avec de fausses réponses des services : montants, cartes par source, textes échappés,
clé privée refusée sans rien envoyer, pannes. À lancer après chaque changement de site/checker.js ou scripts/checker.py : construis d'abord dist/."""
import functools, http.server, json, os, re, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DIST = os.path.join(ROOT, "dist")
SHOTS = os.environ.get("SHOTS", "")
A = "0x" + "ab" * 20
W = lambda n: str(n * 10 ** 18)
TOK = lambda s, price=1.0, ok=True, dec=18, test=False: {"symbol": s, "displaySymbol": s, "decimals": dec, "price": price, "verified": ok, "isTest": test, "type": "TOKEN"}
MERKL = [{"chain": {"id": 8453, "name": "Base"}, "rewards": [
            {"token": TOK("USDC", 1.0, dec=6), "amount": "913460000", "claimed": "0", "pending": "3170000"},
            {"token": TOK("AERO", 0.9), "amount": W(150), "claimed": W(50), "pending": "0"},
            {"token": TOK("<img src=x onerror=alert(1)>", 2.0), "amount": W(3), "claimed": "0", "pending": "0"},
            {"token": TOK("SCAM", None, ok=False), "amount": W(10 ** 6), "claimed": "0", "pending": "0"},
            {"token": TOK("TEST", 5.0, test=True), "amount": W(9), "claimed": "0", "pending": "0"}]},
         {"chain": {"id": 42161, "name": "Arbitrum"}, "rewards": [
            {"token": TOK("ARB", 0.31), "amount": W(40), "claimed": W(40), "pending": "0"},
            {"token": TOK("DUST", 0.0001), "amount": W(1), "claimed": "0", "pending": "0"}]}]
USDC = {"symbol": "USDC", "decimals": "6", "address": "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"}
C = "0x" + "c1" * 20
SABLIER = {"data": {"LockupStream": [
    {"alias": "LK3-1-2216", "chainId": "1", "tokenId": "2216", "contract": C, "intactAmount": "500000000", "endTime": "1700000000", "canceled": False, "asset": USDC},
    {"alias": "LK3-1-2023", "chainId": "1", "tokenId": "2023", "contract": C, "intactAmount": "12501000000", "endTime": "4000000000", "canceled": False, "asset": USDC},
    {"alias": "LK3-8453-9", "chainId": "8453", "tokenId": "9", "contract": C, "intactAmount": W(6000000), "endTime": "1700000000", "canceled": False,
     "asset": {"symbol": "MEME", "decimals": "18", "address": "0x" + "ee" * 20}},
    {"alias": "javascript:alert(1)", "chainId": "1", "tokenId": "1", "contract": C, "intactAmount": "1", "endTime": "1", "canceled": False, "asset": USDC}]}}
MANY = {"data": {"LockupStream": [{"alias": "LK3-1-%d" % i, "chainId": "1", "tokenId": str(i), "contract": C, "intactAmount": str(i * 10 ** 6), "endTime": "1700000000", "canceled": False, "asset": USDC} for i in range(1, 9)]}}
PRICES = {"coins": {"ethereum:" + USDC["address"]: {"price": 1.0, "confidence": 0.99, "symbol": "USDC", "decimals": 6}}}


def answers(mode):
    def handle(route):
        u, ok = route.request.url, lambda o: route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=json.dumps(o))
        if route.request.method == "OPTIONS":
            return route.fulfill(status=204, headers={"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"})
        if re.search(r"\.svg$", u):
            return route.fulfill(status=200, content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 467 80"><rect width="467" height="80" fill="#fff" opacity=".25"/></svg>')
        if mode == "down" or (mode == "half" and "merkl" in u):
            return route.abort()
        if "api.merkl.xyz" in u:
            return ok(MERKL if mode in ("found", "half") else [])
        if "hyperindex" in u:
            return ok(SABLIER if mode in ("found", "half") else MANY if mode == "many" else {"data": {"LockupStream": []}})
        if "publicnode" in u:
            return ok([{"jsonrpc": "2.0", "id": x["id"], "result": "0x" + format(1250 * 10 ** 6, "064x")} for x in json.loads(route.request.post_data)])
        if "llama.fi" in u:
            return ok(PRICES)
        if "hyperliquid" in u:
            return ok({"unclaimedRewards": "12.34" if mode == "found" else "0.0"})
        return route.abort()
    return handle


def main():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=DIST))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    with sync_playwright() as pw:
        br = pw.chromium.launch()

        def visit(mode, value, size=(1200, 900), shot="", storage=None):
            ctx = br.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=2 if shot else 1)
            pg, sent, errs = ctx.new_page(), [], []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("dialog", lambda d: (errs.append("alerte : " + d.message), d.dismiss()))
            pg.on("request", lambda r: None if r.url.startswith(base) else sent.append(r.url + " " + (r.post_data or "")))
            pg.route(lambda u: not u.startswith(base), answers(mode))
            pg.add_init_script("window.EV=[];window.umami={track:function(n,d){EV.push([n,d])}};" + ("localStorage.setItem('mim.addr.v1',%s)" % json.dumps(json.dumps(storage)) if storage else ""))
            pg.goto(base + "/airdrop-checker/", wait_until="load")
            sent[:] = [s for s in sent if "umami" not in s]
            pg.fill("#ckA", value)
            pg.click("#ckB")
            pg.wait_for_function("() => { const t = document.getElementById('ckO').innerText; return t && !/^Reading/.test(t) }", timeout=15000)
            pg.wait_for_timeout(200)
            if shot and SHOTS:
                pg.screenshot(path=os.path.join(SHOTS, shot + ".png"), full_page=False)
            txt = pg.inner_text("#ckO")
            wide = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
            r = {"txt": txt, "html": pg.inner_html("#ckO"), "sent": [s for s in sent if "umami" not in s], "errs": errs, "wide": wide, "field": pg.input_value("#ckA"),
                 "ev": pg.evaluate("window.EV"), "links": pg.eval_on_selector_all("#ckO a", "l => l.map(a => a.href)"), "saved": pg.inner_text("#ckS"),
                 "tbl": pg.evaluate("(e => e ? e.scrollWidth - e.clientWidth : 0)(document.querySelector('.ckx') && document.querySelector('.ckx').parentElement)")}
            ctx.close()
            return r

        # 1. Récompenses trouvées : 913,46 + 90 + 6 sur Merkl, 500 + 1 250 sur Sablier, 12,34 sur Hyperliquid
        for size, shot in (((1200, 900), "checker-ordinateur"), ((390, 844), "checker-mobile")):
            r = visit("found", A, size, shot)
            assert not r["errs"] and r["wide"] <= 0, (size, r["errs"], r["wide"])
            assert "≈ $2,771.80" in r["txt"] and "waiting on Merkl, Sablier and Hyperliquid" in r["txt"], r["txt"]
            assert "≈ $1,009.46" in r["txt"] and "≈ $1,750.00" in r["txt"] and "100 AERO" in r["txt"] and "913.46 USDC" in r["txt"], r["txt"]
            assert "<img src=x" not in r["html"] and "&lt;img src=x" in r["html"]  # nom de token piégé : affiché en texte
            assert "SCAM" not in r["txt"] and "MEME" not in r["txt"] and "TEST" not in r["txt"] and "2 tokens without a verified price are hidden" in r["txt"], r["txt"]
            assert "$3.17 more is still being counted by Merkl" in r["txt"] and "1 reward worth less than $0.01 is not shown" in r["txt"], r["txt"]
            assert "Claim on Merkl" in r["txt"] and 'alt="Powered by Merkl"' in r["html"] and "https://app.merkl.xyz/users/" + A in r["links"]
            hosts = {re.sub(r"^https://([^/]+)/.*", r"\1", u) for u in r["links"]}
            assert hosts == {"app.merkl.xyz", "app.sablier.com", "app.hyperliquid.xyz"}, hosts
            assert not any("javascript" in u for u in r["links"]) and "unlocks until" in r["txt"]
            assert r["tbl"] <= 0, "tableau des claims plus large que l'écran : %s" % r["tbl"]
            assert r["ev"] == [["claim-check", {"result": "found"}]]  # l'adresse n'est jamais envoyée à la mesure d'audience
        # 2. Rien à réclamer, une source en panne, tout en panne
        r = visit("none", A)
        assert "Nothing to claim on Merkl, Sablier and Hyperliquid" in r["txt"] and r["ev"] == [["claim-check", {"result": "empty"}]], r["txt"]
        r = visit("half", A)
        assert "Merkl did not answer" in r["txt"] and "≈ $1,750.00" in r["txt"], r["txt"]
        r = visit("down", A)
        assert "None of the services answered" in r["txt"] and not r["errs"], (r["txt"], r["errs"])
        # au-delà de cinq lignes : les autres se déplient, avec leur lien
        r = visit("many", A)
        assert "Show 3 more, worth about $6.00" in r["txt"] and "≈ $36.00" in r["txt"] and len([u for u in r["links"] if "app.sablier.com" in u]) == 8, (r["txt"], r["links"])
        # 3. Clé privée ou phrase secrète : champ vidé, aucune requête
        for bad in ("0x" + "9f" * 32, "9f" * 32, "word " * 12, "5" * 88):
            r = visit("found", bad)
            assert "looks like a private key or a seed phrase" in r["txt"] and r["field"] == "" and not r["sent"], (bad[:12], r["txt"], r["sent"])
        # 4. Autres saisies : aucune requête, une explication
        for v, want in (("vitalik.eth", "not supported yet"), ("So11111111111111111111111111111111111111112", "jup.ag"), ("0x123", "not a valid address"), ("<b>x</b>.eth", "&lt;b&gt;")):
            r = visit("found", v)
            assert want in (r["html"] if want.startswith("&") else r["txt"]) and not r["sent"], (v, r["txt"], r["sent"])
        # 5. Adresses de « Mon espace » proposées
        r = visit("none", A, storage=[{"a": "0x" + "12" * 20, "t": "evm"}, {"a": "So111", "t": "sol"}])
        assert "Your saved addresses" in r["saved"] and "0x1212…1212" in r["saved"] and "So111" not in r["saved"], r["saved"]
        br.close()
    srv.shutdown()
    print("Vérificateur de récompenses : OK")


if __name__ == "__main__":
    main()
