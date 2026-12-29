"""Posts X générés en anglais (hors ligne, sans publier)."""
import importlib, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
FR = re.compile(r"[àâçéèêîïôûùœ]|\b(le|la|les|des|pour|avec|sans|dans|fiche)\b", re.I)
seen = set()
for when in ["2026-12-28T09:00:00Z", "2026-12-30T12:00:00Z"]:   # un lundi (tier list), puis la veille de la fin du claim StandX
    os.environ["MIM_NOW"] = when
    import common, posts
    importlib.reload(common); importlib.reload(posts)
    posts.state = lambda: {"posted": {}, "fiche_last": {}}   # sans l'historique réel (queue/posted.json) : un post déjà publié ce jour-là ne doit pas faire échouer le test
    for i in posts.candidates(common.now(), common.config()):
        if i["cat"] != "auto":
            continue
        seen.add(i["type"])
        print("---", when, i["type"], posts.wlen(i["text"])); print(i["text"])
        assert posts.wlen(i["text"]) <= 280, i["id"]
        assert not FR.search(i["text"]), (i["id"], FR.search(i["text"]).group(0))
assert {"fiche", "tierlist", "countdown"} <= seen, seen
print("Posts en anglais : OK")
