"""Construit un faux /protocols à partir de l'annuaire actuel + cas de test (token lancé, nouveau protocole, CEX)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from common import load
P = []
for r in load("db"):
    P.append({"name": r[1], "slug": r[7] or r[0], "parentProtocol": ("parent#" + r[0]) if (r[7] and r[7] != r[0]) else None, "tvl": r[3] * 1e6,
              "chains": r[4].split("/"), "category": r[2], "gecko_id": None, "symbol": "-", "twitter": r[5], "url": "https://" + r[6] if r[6] else "", "logo": "", "listedAt": 1760000000})
P[2]["gecko_id"] = "bitfi-token"; P[2]["symbol"] = "BFI"           # token lancé
P += [{"name": "Nouveau Lend V2", "slug": "nouveau-lend-v2", "parentProtocol": "parent#nouveau", "tvl": 12e6, "chains": ["Base", "Ethereum"], "category": "Lending", "gecko_id": None, "symbol": "-", "twitter": "nouveau", "url": "https://www.nouveau.fi/?ref=abc", "logo": "", "listedAt": 1794000000},
      {"name": "Nouveau Perps", "slug": "nouveau-perps", "parentProtocol": "parent#nouveau", "tvl": 4e6, "chains": ["Base"], "category": "Derivatives", "gecko_id": None, "symbol": "-", "twitter": "nouveau", "url": "", "logo": "", "listedAt": 1794000000},
      {"name": "Binance CEX", "slug": "binance-cex", "parentProtocol": None, "tvl": 1e11, "chains": ["Ethereum"], "category": "CEX", "gecko_id": None, "symbol": "BNB", "twitter": "binance", "url": "https://binance.com", "logo": "", "listedAt": 1668170565},
      {"name": "Vieux Yield", "slug": "vieux-yield", "parentProtocol": None, "tvl": 9e6, "chains": ["Ethereum"], "category": "Yield", "gecko_id": None, "symbol": "-", "twitter": "", "url": "", "logo": "", "listedAt": 1700000000},
      {"name": "Extended Perps", "slug": "extended-perps", "parentProtocol": "parent#extended", "tvl": 86.7e6, "chains": ["Arc"], "category": "Derivatives", "gecko_id": None, "symbol": "-", "twitter": "", "url": "", "logo": "", "listedAt": 1700000000},
      {"name": "Reya Bridge", "slug": "reya-bridge", "parentProtocol": "parent#reya", "tvl": 3.5e6, "chains": ["Reya"], "category": "Bridge", "gecko_id": None, "symbol": "REYA", "twitter": "", "url": "", "logo": "", "listedAt": 1700000000},
      {"name": "Reya Perps", "slug": "reya-perps", "parentProtocol": "parent#reya", "tvl": 10e6, "chains": ["Reya"], "category": "Derivatives", "gecko_id": None, "symbol": "-", "twitter": "", "url": "", "logo": "", "listedAt": 1700000000}]
json.dump(P, open(sys.argv[1], "w"))
print(len(P))
