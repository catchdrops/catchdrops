"""Annonces des comptes officiels, hors ligne. Attention : écrit dans data/, à lancer sur une copie du dépôt."""
import os, sys
os.environ["MIM_NOW"] = "2026-12-06T12:00:00Z"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import news
from common import load, save
save("x_handles", {"extended": "extendedapp", "lighter": "Lighter_xyz"})
save("news_state", {"ids": {}, "since": {}})
save("news", {"lighter": [{"t": "old", "d": "2026-10-01T00:00:00Z", "u": "https://x.com/Lighter_xyz/status/1"}]})
FAKE = {"11": [{"id": "500", "text": "XTEN claim is live: sign the terms before Dec 31 https://t.co/abc", "created_at": "2026-12-05T10:00:00Z"},
               {"id": "499", "text": "gm traders", "created_at": "2026-12-05T09:00:00Z"}],
        "22": [{"id": "700", "text": "Season 3 points are now live", "created_at": "2026-12-04T10:00:00Z"}]}
news.main(fetch=lambda uid, since: FAKE.get(uid, []), lookup=lambda names: {"extendedapp": "11", "lighter_xyz": "22"})
n, st = load("news"), load("news_state")
print(n)
assert n["extended"][0]["u"] == "https://x.com/extendedapp/status/500" and n["extended"][0]["t"].endswith("Dec 31")
assert len(n["extended"]) == 1 and len(n["lighter"]) == 1 and n["lighter"][0]["u"].endswith("/700")
assert st["since"]["extendedapp"] == "500"
print("Annonces : OK")
