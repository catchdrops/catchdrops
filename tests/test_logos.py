"""Logos : même clé que le site (identKey), et chaque fiche, testnet ou airdrop passé a son fichier."""
import os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from common import logo_key, missing_logos

cases = {"Ondo Perps": "ondo", "Paradex — XP S3": "paradex", "Lighter × Robinhood": "lighter", "Écosystème Hyperliquid": "hyperliquid",
         "Arc (Circle)": "arc", "Predict.fun": "predictfun", "BULK": "bulk", "Grass — Stage 2": "grass"}
for name, key in cases.items():
    assert logo_key(name) == key, (name, logo_key(name), key)
miss = missing_logos()
assert not miss, miss
print("Logos : OK (%d cas de nommage)" % len(cases))
