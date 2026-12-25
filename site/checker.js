/* Vérificateur de récompenses non réclamées (page airdrop-checker/, textes en anglais). Lecture seule : l'adresse part du navigateur vers
   des services publics (Merkl, l'indexeur de Sablier, Hyperliquid, nœuds publics), jamais vers un serveur catchdrops. Aucune signature,
   aucune transaction. Les textes reçus sont toujours échappés et les liens sont écrits ici, jamais repris d'une réponse. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var form = $("ck"), input = $("ckA"), out = $("ckO"), btn = $("ckB"), saved = $("ckS");
  if (!form || !window.fetch || typeof BigInt !== "function") return;
  var run = 0;
  // chaîne : [nom, nœud public (publicnode), nom chez DefiLlama]
  var CHAINS = {
    1: ["Ethereum", "ethereum-rpc", "ethereum"], 10: ["Optimism", "optimism-rpc", "optimism"], 56: ["BNB Chain", "bsc-rpc", "bsc"],
    100: ["Gnosis", "gnosis-rpc", "xdai"], 130: ["Unichain", "unichain-rpc", "unichain"], 137: ["Polygon", "polygon-bor-rpc", "polygon"],
    146: ["Sonic", "sonic-rpc", "sonic"], 8453: ["Base", "base-rpc", "base"], 42161: ["Arbitrum", "arbitrum-one-rpc", "arbitrum"],
    43114: ["Avalanche", "avalanche-c-chain-rpc", "avax"], 59144: ["Linea", "linea-rpc", "linea"], 80094: ["Berachain", "berachain-rpc", "berachain"],
    534352: ["Scroll", "scroll-rpc", "scroll"]
  };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"'`]/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); };
  var short = function (a) { return a.slice(0, 6) + "…" + a.slice(-4); };
  var units = function (raw, dec) { try { return Number(BigInt(raw)) / Math.pow(10, Number(dec) || 0); } catch (e) { return 0; } };
  var usd = function (v) { return v < 0.01 ? "< $0.01" : "$" + v.toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2}); };
  var amount = function (v) { return v >= 1e9 ? v.toExponential(2) : v.toLocaleString("en-US", {maximumFractionDigits: v < 1 ? 6 : v < 1000 ? 3 : 0}); };
  var date = function (s) { return new Date(s * 1000).toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric", timeZone: "UTC"}); };
  var symbol = function (s) { return String(s || "?").replace(/[\u0000-\u001f\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, "").slice(0, 16); };

  function get(url, body) {
    var ctl = typeof AbortController === "function" ? new AbortController() : null;
    var timer = setTimeout(function () { if (ctl) ctl.abort(); }, 12000);
    var opt = {signal: ctl ? ctl.signal : undefined, credentials: "omit", referrerPolicy: "no-referrer"};
    if (body) { opt.method = "POST"; opt.headers = {"Content-Type": "application/json"}; opt.body = JSON.stringify(body); }
    return fetch(url, opt).then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }).finally(function () { clearTimeout(timer); });
  }

  var INFO = {Merkl: "DeFi rewards and airdrops", Sablier: "Tokens released over time", Hyperliquid: "Referral rewards"};
  /* chaque source renvoie {rows: [{sym, chain, amt, val, note, url}], pending, hidden} : montants réclamables, en attente (en dollars), masqués */
  function merkl(a) {
    return get("https://api.merkl.xyz/v4/users/" + a + "/rewards/summary").then(function (list) {
      var rows = [], pending = 0, hidden = 0;
      (Array.isArray(list) ? list : []).forEach(function (c) {
        (c.rewards || []).forEach(function (r) {
          var t = r.token || {}, price = Number(t.price) || 0, left = 0n;
          if (t.isTest) return;
          try { left = BigInt(r.amount || 0) - BigInt(r.claimed || 0); } catch (e) { return; }
          pending += units(r.pending || 0, t.decimals) * price;
          if (left <= 0n) return;
          if (t.verified !== true || !price) { hidden++; return; }
          var amt = units(left, t.decimals);
          rows.push({sym: symbol(t.displaySymbol || t.symbol), chain: c.chain && c.chain.name, amt: amt, val: amt * price});
        });
      });
      return {rows: rows, pending: pending, hidden: hidden};
    });
  }

  function sablier(a) {
    var q = "query($a:String!){LockupStream(limit:60,order_by:{timestamp:desc},where:{recipient:{_eq:$a},depleted:{_eq:false}}){alias chainId tokenId contract intactAmount endTime canceled asset{symbol decimals address}}}";
    return get("https://indexer.hyperindex.xyz/53b7e25/v1/graphql", {query: q, variables: {a: a}}).then(function (j) {
      if (!j || !j.data) throw new Error("sablier");
      var now = Date.now() / 1000, list = (j.data.LockupStream || []).filter(function (s) {
        return /^[A-Z0-9]+-\d+-\d+$/.test(s.alias) && /^0x[0-9a-fA-F]{40}$/.test(s.contract) && s.asset && CHAINS[s.chainId];
      });
      var byChain = {};
      list.forEach(function (s) {
        if (s.canceled || Number(s.endTime) <= now) s.free = s.intactAmount;  // terminé : tout le reste est retirable
        else (byChain[s.chainId] = byChain[s.chainId] || []).push(s);  // en cours : le contrat donne le montant exact
      });
      var reads = Object.keys(byChain).map(function (id) {
        return get("https://" + CHAINS[id][1] + ".publicnode.com", byChain[id].map(function (s, i) {
          return {jsonrpc: "2.0", id: i, method: "eth_call", params: [{to: s.contract, data: "0xd975dfed" + BigInt(s.tokenId).toString(16).padStart(64, "0")}, "latest"]};
        })).then(function (r) {
          (Array.isArray(r) ? r : []).forEach(function (x) { if (x && /^0x[0-9a-f]{64}$/i.test(x.result || "") && byChain[id][x.id]) byChain[id][x.id].free = String(BigInt(x.result)); });
        }).catch(function () { /* nœud injoignable : le stream reste affiché sans montant */ });
      });
      return Promise.all(reads).then(function () {
        var keys = {};
        list.forEach(function (s) { keys[CHAINS[s.chainId][2] + ":" + s.asset.address] = 1; });
        keys = Object.keys(keys);
        return keys.length ? get("https://coins.llama.fi/prices/current/" + keys.slice(0, 40).join(",")).catch(function () { return {}; }) : {};
      }).then(function (p) {
        var rows = [], hidden = 0, coins = (p && p.coins) || {};
        list.forEach(function (s) {
          var c = coins[CHAINS[s.chainId][2] + ":" + s.asset.address], amt = s.free == null ? null : units(s.free, s.asset.decimals);
          if (amt === 0) return;
          if (!c || !(c.price > 0) || !(c.confidence >= 0.9)) { hidden++; return; }  // sans prix de marché : souvent du spam
          rows.push({sym: symbol(s.asset.symbol), chain: CHAINS[s.chainId][0], amt: amt, val: amt == null ? null : amt * c.price,
                     note: Number(s.endTime) > now ? "unlocks until " + date(s.endTime) : "", url: "https://app.sablier.com/vesting/stream/" + s.alias});
        });
        return {rows: rows, pending: 0, hidden: hidden};
      });
    });
  }

  function hyperliquid(a) {
    return get("https://api.hyperliquid.xyz/info", {type: "referral", user: a}).then(function (j) {
      var v = Number(j && j.unclaimedRewards) || 0;
      return {rows: v > 0 ? [{sym: "USDC", chain: "Hyperliquid", amt: v, val: v}] : [], pending: 0, hidden: 0};
    });
  }

  function say(html, cls) { out.innerHTML = '<p class="ckm' + (cls ? " " + cls : "") + '">' + html + "</p>"; }
  var ext = 'target="_blank" rel="noopener noreferrer"';
  var and = function (l) { return l.length > 1 ? l.slice(0, -1).join(", ") + " and " + l[l.length - 1] : l.join(""); };
  var sum = function (rows) { return rows.reduce(function (t, r) { return t + (r.val || 0); }, 0); };

  /* une carte par source : l'origine de chaque montant reste visible. Merkl impose son logo officiel, le libellé et la couleur du bouton
     (developers.merkl.xyz/resources/attribution) : ne pas les adapter au style du site. */
  function card(n, r, a) {
    var rows = r.rows.slice().sort(function (x, y) { return (y.val || 0) - (x.val || 0); }), top = rows.slice(0, 5), rest = rows.slice(5), h;
    h = '<section class="ckc"><div class="ckh"><div><b>' + n + "</b><span>" + INFO[n] + "</span></div><b>" + (sum(rows) > 0 ? "≈ " + usd(sum(rows)) : "—") + "</b></div>";
    var line = function (x) {
      return '<div class="ckr"><div><b>' + esc(x.sym) + "</b><span>" + esc([x.chain, x.note].filter(Boolean).join(" · ")) + "</span></div>"
        + '<div class="ckv"><b>' + (x.val == null ? "—" : usd(x.val)) + "</b><span>" + (x.amt == null ? "amount not read" : esc(amount(x.amt)) + " " + esc(x.sym)) + "</span></div>"
        + (x.url ? '<a class="btn" href="' + esc(x.url) + '" ' + ext + ">Open on Sablier</a>" : "") + "</div>";
    };
    h += top.map(line).join("");
    if (rest.length) h += '<details class="ckd"><summary>Show ' + rest.length + " more" + (sum(rest) > 0 ? ", worth about " + usd(sum(rest)) : "") + "</summary>" + rest.map(line).join("") + "</details>";
    if (n === "Merkl") h += '<a class="mkb" href="https://app.merkl.xyz/users/' + a + '" ' + ext + '><img src="https://merkl.xyz/brand/logo-dark.svg" alt="" width="28" height="28" onerror="this.remove()">Claim on Merkl</a>'
      + '<a class="mkp" href="https://app.merkl.xyz/" ' + ext + '><img src="https://merkl.xyz/brand/powered-by-condensed-right-dark.svg" alt="Powered by Merkl" width="140" height="24" onerror="this.replaceWith(this.alt)"></a>';
    if (n === "Hyperliquid") h += '<a class="btn ckw" href="https://app.hyperliquid.xyz/referrals" ' + ext + ">Claim on Hyperliquid</a>";
    return h + "</section>";
  }

  function render(a, res) {
    var names = Object.keys(res), down = [], hidden = 0, dust = 0, h = "", with_ = [], total = 0;
    names.forEach(function (n) {
      var r = res[n];
      if (!r) { down.push(n); return; }
      hidden += r.hidden;
      r.rows = r.rows.filter(function (x) { if (x.val != null && x.val < 0.01) { dust++; return false; } return true; });
      if (r.rows.length) { with_.push(n); total += sum(r.rows); }
    });
    h = '<p class="cka">Address checked: <span class="code">' + esc(short(a)) + "</span></p>";
    if (with_.length) {
      h += '<p class="ckt"><b>' + (total > 0 ? "≈ " + usd(total) : "Something") + "</b> waiting on " + and(with_) + "</p>"
        + '<div class="ckg">' + with_.map(function (n) { return card(n, res[n], a); }).join("") + "</div>"
        + '<p class="note">Values are estimates at the current price. Before you connect a wallet, read the address bar: <b>merkl.xyz</b>, <b>sablier.com</b> or <b>hyperliquid.xyz</b>, nothing else.</p>';
    } else if (down.length === names.length) {
      h += '<p class="ckm err">None of the services answered. Check your connection and try again in a minute.</p>';
    } else {
      h += '<p class="ckt"><b>Nothing to claim</b> on ' + and(names.filter(function (n) { return res[n]; })) + '</p><p class="note">Other projects keep their own lists: <a href="#open">check the open claims below</a>, one by one.</p>';
    }
    if (res.Merkl && res.Merkl.pending >= 0.01) h += '<p class="note">About ' + usd(res.Merkl.pending) + " more is still being counted by Merkl: it can’t be claimed yet.</p>";
    if (hidden) h += '<p class="note">' + hidden + (hidden > 1 ? " tokens" : " token") + " without a verified price " + (hidden > 1 ? "are" : "is") + " hidden: worthless tokens are often sent on purpose to lure you to a fake site.</p>";
    if (dust) h += '<p class="note">' + dust + (dust > 1 ? " rewards" : " reward") + " worth less than $0.01 " + (dust > 1 ? "are" : "is") + " not shown.</p>";
    if (down.length && down.length < names.length) h += '<p class="note">' + and(down) + " did not answer: try again in a minute.</p>";
    out.innerHTML = h;
    try { if (window.umami) umami.track("claim-check", {result: with_.length ? "found" : "empty"}); } catch (e) { /* pas de mesure d'audience */ }
  }

  function check(raw) {
    var v = String(raw || "").trim();
    // clé privée ou phrase secrète collée par erreur : rien n'est envoyé et le champ est vidé
    if (/^(0x)?[0-9a-fA-F]{64}$/.test(v) || /^[1-9A-HJ-NP-Za-km-z]{80,90}$/.test(v) || v.split(/\s+/).length >= 11) {
      input.value = "";
      return say("<b>Stop: that looks like a private key or a seed phrase.</b> We cleared the field and sent nothing. Never paste it on any site: whoever has it can empty your wallet. A public address starts with 0x and has 42 characters.", "err");
    }
    if (/\.(eth|sol)$/i.test(v)) return say("Names like " + esc(v.slice(0, 40)) + " are not supported yet: paste the full address instead.");
    if (/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(v)) return say('That is a Solana address. Jupiter has an official checker for Solana airdrops: <a href="https://jup.ag/portfolio/airdrop-checker" target="_blank" rel="noopener noreferrer">open it on jup.ag</a>. You can also <a href="#open">check the open claims below</a>.');
    if (!/^0x[0-9a-fA-F]{40}$/.test(v)) return say("That is not a valid address. An Ethereum-style address starts with 0x and has 42 characters.", "err");
    var me = ++run, res = {}, a = v.toLowerCase(), src = {Merkl: merkl, Sablier: sablier, Hyperliquid: hyperliquid};
    btn.disabled = true;
    out.innerHTML = '<p class="ckm">Reading Merkl, Sablier and Hyperliquid…</p>';
    Promise.all(Object.keys(src).map(function (n) {
      res[n] = null;
      return src[n](a).then(function (r) { res[n] = r; }).catch(function () { res[n] = null; });
    })).then(function () { if (me === run) { btn.disabled = false; render(a, res); } });
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); check(input.value); });
  try {  // adresses déjà vérifiées dans « Mon espace », gardées dans ce navigateur
    var mine = JSON.parse(localStorage.getItem("mim.addr.v1") || "[]").filter(function (x) { return x && /^0x[0-9a-fA-F]{40}$/.test(x.a); }).slice(0, 4);
    if (mine.length) {
      saved.innerHTML = "Your saved addresses: " + mine.map(function (x, i) { return '<button type="button" data-i="' + i + '">' + esc(short(x.a)) + "</button>"; }).join(" ");
      saved.addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) { input.value = mine[+b.dataset.i].a; check(input.value); } });
    }
  } catch (e) { /* stockage indisponible */ }
})();
