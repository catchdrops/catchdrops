"""Cours des tokens lancés, hors ligne. Attention : écrit dans data/, à lancer sur une copie du dépôt."""
import os, sys
os.environ["MIM_NOW"] = "2026-12-10T12:00:00Z"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import update_data
from common import load, save

save("coingecko", {"lighter": "lighter", "hyperevm": "wrong-id", "hibachi": "hibachi", "standx": "standx", "paradex": "paradex",
                   "ethena": "ethena", "extended": "extended-2"})
save("market", {"paradex": {"cg": "paradex", "sym": "DIME", "p": 0.02, "ch": 1.0, "mc": 4000000, "fdv": 20000000, "at": "2026-12-10T10:00:00Z", "src": "CoinGecko"},
                "ethena": {"cg": "ethena", "sym": "ENA", "p": 0.1, "ch": None, "mc": 1.3e9, "fdv": 1.5e9, "at": "2026-12-09T20:00:00Z", "src": "CoinGecko"},
                "extended": {"cg": "extended-2", "sym": "XTEN", "p": 0.2, "ch": None, "mc": 1, "fdv": 1, "at": "2026-12-01T00:00:00Z", "src": "CoinGecko"}})
markets = [
    {"id": "lighter", "symbol": "lit", "current_price": 1.98, "market_cap": 496225124, "fully_diluted_valuation": 1948992216, "price_change_percentage_24h": 11.10448,
     "last_updated": "2026-12-10T11:59:00.000Z"},
    {"id": "wrong-id", "symbol": "abc", "current_price": 3.0, "market_cap": 1, "fully_diluted_valuation": 1, "price_change_percentage_24h": 0},  # symbole ≠ HYPE
    {"id": "hibachi", "symbol": "heat", "current_price": 1.0},   # ticker « HEAT ? » : non confirmé, ignoré
    {"id": "standx", "symbol": "dusd", "current_price": 1.0},    # stablecoin, ignoré
    {"id": "paradex", "symbol": "dime", "current_price": None},  # pas de cours CoinGecko → repli DefiLlama
]
llama = {"coins": {"coingecko:paradex": {"price": 0.03, "symbol": "DIME", "timestamp": 1796904000}}}
out = update_data.update_market(markets=markets, llama_prices=llama)
m = load("market")
print(m)
assert out == m
assert m["lighter"]["p"] == 1.98 and m["lighter"]["ch"] == 11.1 and m["lighter"]["fdv"] == 1948992216 and m["lighter"]["sym"] == "LIT"
assert "hyperevm" not in m and "hibachi" not in m and "standx" not in m
assert m["paradex"]["src"] == "DefiLlama" and m["paradex"]["p"] == 0.03 and m["paradex"]["fdv"] == 30000000 and m["paradex"]["mc"] == 6000000
assert m["ethena"]["p"] == 0.1          # aucune source : valeur de moins de 48 h gardée
assert "extended" not in m              # valeur trop ancienne : retirée plutôt qu'affichée comme actuelle
print("Cours : OK")
