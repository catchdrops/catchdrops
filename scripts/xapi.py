"""Client minimal de l'API X v2, sans dépendance.
Écriture (posts, images) : OAuth 1.0a avec les 4 clés du compte catchdrops. Lecture (radar) : Bearer token.
DRY_RUN=true (par défaut) : rien n'est envoyé, tout est affiché."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.x.com"


def dry():
    return os.environ.get("DRY_RUN", "true").lower() != "false"


def _pct(s):
    return urllib.parse.quote(str(s), safe="~-._")


def oauth_header(method, url, params, ck, cs, tk, tks, nonce=None, timestamp=None):
    oauth = {"oauth_consumer_key": ck, "oauth_nonce": nonce or secrets.token_hex(16), "oauth_signature_method": "HMAC-SHA1",
             "oauth_timestamp": str(timestamp or int(time.time())), "oauth_token": tk, "oauth_version": "1.0"}
    pairs = sorted((_pct(k), _pct(v)) for k, v in {**params, **oauth}.items())
    base = "&".join([method.upper(), _pct(url), _pct("&".join(k + "=" + v for k, v in pairs))])
    key = (_pct(cs) + "&" + _pct(tks)).encode()
    oauth["oauth_signature"] = base64.b64encode(hmac.new(key, base.encode(), hashlib.sha1).digest()).decode()
    return "OAuth " + ", ".join('%s="%s"' % (_pct(k), _pct(v)) for k, v in sorted(oauth.items()))


def _keys():
    k = [os.environ.get(n, "") for n in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET")]
    if not all(k):
        raise SystemExit("Clés X manquantes : X_API_KEY, X_API_SECRET, X_ACCESS_TOKEN, X_ACCESS_SECRET")
    return k


def _send(req):
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit("API X %s : %s" % (e.code, e.read().decode()[:800]))


def _post_json(url, body):
    ck, cs, tk, tks = _keys()
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": oauth_header("POST", url, {}, ck, cs, tk, tks), "Content-Type": "application/json"})
    return _send(req)


def upload_image(png_path):
    if dry():
        print("[DRY_RUN] image :", png_path)
        return "dry-media"
    b64 = base64.b64encode(open(png_path, "rb").read()).decode()
    return _post_json(API + "/2/media/upload", {"media": b64, "media_category": "tweet_image"})["data"]["id"]


def post(text, image=None, reply_to=None):
    """Publie un post (et son image). Renvoie l'id du post."""
    body = {"text": text}
    if image:
        body["media"] = {"media_ids": [upload_image(image)]}
    if reply_to:
        body["reply"] = {"in_reply_to_tweet_id": reply_to}
    if dry():
        print("[DRY_RUN] post :\n" + text + "\n")
        return "dry-" + hashlib.sha1(text.encode()).hexdigest()[:10]
    return _post_json(API + "/2/tweets", body)["data"]["id"]


def _get(url, params):
    tok = os.environ.get("X_BEARER_TOKEN", "")
    if not tok:
        raise SystemExit("X_BEARER_TOKEN manquant")
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"Authorization": "Bearer " + tok})
    return _send(req)


def users_by_name(names):
    out = {}
    for i in range(0, len(names), 100):
        r = _get(API + "/2/users/by", {"usernames": ",".join(names[i:i + 100])})
        out.update({u["username"].lower(): u["id"] for u in r.get("data", [])})
    return out


def user_posts(uid, since_id=None, max_results=20):
    p = {"max_results": max_results, "tweet.fields": "created_at,entities", "exclude": "retweets,replies"}
    if since_id:
        p["since_id"] = since_id
    return _get(API + "/2/users/%s/tweets" % uid, p).get("data", [])
