"""Radar hors ligne avec de faux posts. Attention : écrit dans data/, à lancer sur une copie du dépôt."""
import os, sys, json
os.environ["MIM_RADAR_OFFLINE"] = "1"; os.environ["MIM_NOW"] = "2026-11-28T12:00:00Z"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import radar
from common import load, save
save("radar_state", {"ids": {"thelearningpill": "1", "diditrading": "2", "crypto_linn": "3"}, "since": {}})
FAKE = {"1": [{"id": "10", "text": "Variational is cooking, also check @nadohq", "created_at": "2026-11-27T10:00:00Z", "entities": {"mentions": [{"username": "nadohq"}, {"username": "newproto"}]}}],
        "2": [{"id": "20", "text": "Farming Variational + Curvance this week", "created_at": "2026-11-28T09:00:00Z", "entities": {"mentions": [{"username": "NewProto"}]}}],
        "3": [{"id": "30", "text": "old post about Lighter", "created_at": "2026-11-01T09:00:00Z", "entities": {}}]}
radar.main(fetch=lambda uid, since: FAKE.get(uid, []))
b = load("buzz"); c = load("candidates")
print(b); print(c)
assert b["variational"]["n"] == 2 and "lighter" not in b and c[0]["handle"] == "@newproto"
print("Radar : OK")
