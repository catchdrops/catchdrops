"""Traduction du site à la construction : la source est en français, chaque autre langue
est produite en remplaçant les textes d'après une mémoire de traduction (i18n/<lang>.json).

La mémoire associe un texte français à sa traduction : {"Texte FR": "Text EN", ...}.
Seuls les textes présents dans la mémoire sont remplacés : le code, les identifiants et
les URL ne sont jamais touchés. Un texte français absent de la mémoire reste en français
dans la version traduite, et `python scripts/i18n.py missing` le signale.

Ce qui est traduit :
- dans le script : les chaînes '...' et "..." (et les gabarits `...` s'il y en a),
  découpées autour des balises HTML ; les attributs title, aria-label, placeholder et alt ;
- dans le HTML : les textes entre balises, les mêmes attributs, <title> et la description.
"""
import json
import re
import sys
from pathlib import Path

ATTRS = ("title", "aria-label", "placeholder", "alt", "data-label", "data-l", "content")
FR_HINT = re.compile(r"[A-Za-zÀ-ÿŒœ]")
WORDY = re.compile(r"[A-Za-zÀ-ÿŒœ]{2,}")
TAG = re.compile(r"<[^<>]*>")
ATTR_RE = re.compile(r'\b(' + "|".join(re.escape(a) for a in ATTRS) + r')=(["\'])(.*?)\2', re.S)
REGEX_PREV = set("(,=:[!&|?{};+-*%<>~^") | {""}
REGEX_KW = {"return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw", "instanceof", "yield", "await"}


# ---------------------------------------------------------------- lexer JS
def scan_js(src, i=0, stop_brace=False):
    """Renvoie (jetons, fin). Jeton : ("s", a, b) chaîne entre guillemets, ("t", a, b, parts) gabarit,
    où parts = [("q", a, b) | ("e", a, b, jetons)]. Les commentaires et les regex sont sautés."""
    toks, n, depth, prev = [], len(src), 0, ""
    while i < n:
        c = src[i]
        if c in " \t\r\n":
            i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in "'\"":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            toks.append(("s", i, j + 1))
            i, prev = j + 1, "x"
            continue
        if c == "`":
            parts, j, qs = [], i + 1, i + 1
            while j < n and src[j] != "`":
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "$" and j + 1 < n and src[j + 1] == "{":
                    parts.append(("q", qs, j))
                    sub, e = scan_js(src, j + 2, True)
                    parts.append(("e", j + 2, e, sub))
                    j = e + 1
                    qs = j
                    continue
                j += 1
            parts.append(("q", qs, j))
            toks.append(("t", i, j + 1, parts))
            i, prev = j + 1, "x"
            continue
        if c == "/":
            if prev in REGEX_PREV or prev in REGEX_KW:
                j, cls = i + 1, False
                while j < n:
                    ch = src[j]
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == "[":
                        cls = True
                    elif ch == "]":
                        cls = False
                    elif ch == "/" and not cls:
                        break
                    elif ch == "\n":
                        break
                    j += 1
                j += 1
                while j < n and (src[j].isalpha()):
                    j += 1
                i, prev = j, "x"
                continue
            i, prev = i + 1, "/"
            continue
        if stop_brace:
            if c == "{":
                depth += 1
            elif c == "}":
                if depth == 0:
                    return toks, i
                depth -= 1
        if c.isalnum() or c in "_$":
            j = i
            while j < n and (src[j].isalnum() or src[j] in "_$"):
                j += 1
            w = src[i:j]
            prev = w if w in REGEX_KW else "x"
            i = j
            continue
        prev = c if c not in ")]}" else "x"
        i += 1
    return toks, i


ESC = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def js_decode(body):
    out, i, n = [], 0, len(body)
    while i < n:
        c = body[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        d = body[i + 1] if i + 1 < n else ""
        if d == "u" and body[i + 2:i + 3] == "{":
            j = body.index("}", i)
            out.append(chr(int(body[i + 3:j], 16)))
            i = j + 1
        elif d == "u":
            out.append(chr(int(body[i + 2:i + 6], 16)))
            i += 6
        elif d == "x":
            out.append(chr(int(body[i + 2:i + 4], 16)))
            i += 4
        elif d == "\n":
            i += 2
        else:
            out.append(ESC.get(d, d))
            i += 2
    return "".join(out)


def js_encode(val, q):
    s = val.replace("\\", "\\\\").replace(q, "\\" + q).replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    s = s.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return q + s + q


# ------------------------------------------------------- découpage du texte
def split_markup(val):
    """Découpe une valeur en morceaux ("m", balisage) / ("t", texte). Une valeur peut commencer au
    milieu d'une balise (… ">) ou finir au milieu d'une autre (<a href="…)."""
    out, i = [], 0
    m = re.match(r'[^<>]*>', val)
    if m and (re.search(r'["=]', m.group(0)) or m.group(0).strip() in (">", "/>")):
        out.append(("m", m.group(0)))
        i = m.end()
    rest = val[i:]
    tail = None
    mt = re.search(r'<[^<>]*$', rest)
    if mt:
        tail = mt.group(0)
        rest = rest[:mt.start()]
    pos = 0
    for mm in TAG.finditer(rest):
        if mm.start() > pos:
            out.append(("t", rest[pos:mm.start()]))
        out.append(("m", mm.group(0)))
        pos = mm.end()
    if pos < len(rest):
        out.append(("t", rest[pos:]))
    if tail is not None:
        out.append(("m", tail))
    return out


def tr_text(t, tm, seen):
    """Traduit un texte en gardant les espaces autour."""
    core = t.strip()
    if not core or not WORDY.search(core):
        return t
    lead, trail = t[:len(t) - len(t.lstrip())], t[len(t.rstrip()):]
    if seen is not None:
        seen.add(core)
    if core in tm:
        return lead + tm[core] + trail
    return t


def tr_markup(m, tm, seen):
    def rep(mo):
        name, q, v = mo.group(1), mo.group(2), mo.group(3)
        if name == "content" and not m.lstrip("<").lower().startswith("meta"):
            return mo.group(0)
        if "${" in v or "{" in v and re.search(r"\{\d+\}", v):
            return mo.group(0)
        return name + "=" + q + tr_text(v, tm, seen) + q
    return ATTR_RE.sub(rep, m)


def tr_value(val, tm, seen=None):
    if not FR_HINT.search(val):
        return val
    if val.strip() in tm:  # traduction de la valeur entière, prioritaire
        return tr_text(val, tm, seen)
    out = []
    for kind, part in split_markup(val):
        out.append(tr_markup(part, tm, seen) if kind == "m" else tr_text(part, tm, seen))
    return "".join(out)


# ------------------------------------------------------------- application
def tr_js(src, tm, seen=None):
    toks, _ = scan_js(src)
    return _render(src, 0, len(src), toks, tm, seen)


def _render(src, a, b, toks, tm, seen):
    out, pos = [], a
    for t in toks:
        if t[1] < pos or t[2] > b:
            continue
        out.append(src[pos:t[1]])
        if t[0] == "s":
            q, body = src[t[1]], src[t[1] + 1:t[2] - 1]
            val = js_decode(body)
            nv = tr_value(val, tm, seen)
            out.append(src[t[1]:t[2]] if nv == val else js_encode(nv, q))
        else:
            out.append(_tpl(src, t, tm, seen))
        pos = t[2]
    out.append(src[pos:b])
    return "".join(out)


def _tpl(src, t, tm, seen):
    parts, exprs, skel = t[3], [], []
    for p in parts:
        if p[0] == "q":
            skel.append(src[p[1]:p[2]].replace("{", "\u0001").replace("}", "\u0002"))
        else:
            skel.append("{%d}" % len(exprs))
            exprs.append(_render(src, p[1], p[2], p[3], tm, seen))
    s = "".join(skel)
    ns = tr_value(s, {k: v for k, v in tm.items()}, seen) if FR_HINT.search(s) else s
    ns = re.sub(r"\{(\d+)\}", lambda m: "${" + exprs[int(m.group(1))] + "}", ns)
    return "`" + ns.replace("\u0001", "{").replace("\u0002", "}") + "`"


def tr_html(html, tm, seen=None):
    """Traduit un fragment HTML sans script ni style."""
    out, pos = [], 0
    for mm in TAG.finditer(html):
        if mm.start() > pos:
            out.append(tr_text(html[pos:mm.start()], tm, seen))
        out.append(tr_markup(mm.group(0), tm, seen))
        pos = mm.end()
    out.append(tr_text(html[pos:], tm, seen))
    return "".join(out)


def tr_page(page, tm, seen=None, lang="en"):
    """Traduit une page entière : HTML hors <script>/<style>, et le contenu des <script>."""
    out, pos = [], 0
    for mm in re.finditer(r"(<script\b[^>]*>)(.*?)(</script>)|(<style\b[^>]*>.*?</style>)", page, re.S):
        out.append(tr_html(page[pos:mm.start()], tm, seen))
        if mm.group(4):
            out.append(mm.group(4))
        else:
            out.append(mm.group(1) + (tr_js(mm.group(2), tm, seen) if "json" not in mm.group(1) else mm.group(2)) + mm.group(3))
        pos = mm.end()
    out.append(tr_html(page[pos:], tm, seen))
    res = "".join(out)
    res = re.sub(r'<html lang="[a-z-]+"', '<html lang="%s"' % lang, res, count=1)
    return res


def load_keep(path):
    """Textes vérifiés qui restent identiques dans la version traduite (noms propres, code)."""
    p = Path(path)
    if not p.exists():
        return set()
    return set(json.loads(p.read_text(encoding="utf-8")).get("__keep__", []))


def data_names(data_dir=None):
    """Noms propres tirés des données (projets, comptes X, chaînes) : jamais signalés comme à traduire."""
    d = Path(data_dir) if data_dir else Path(__file__).resolve().parent.parent / "data"
    def ld(n, default):
        f = d / (n + ".json")
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default
    out = set()
    for p in ld("farms", []):
        out.add(p.get("n", ""))
        out.update(x.strip() for x in re.split(r"[,·/]", p.get("ch", "")) if x.strip())
    for r in ld("db", []):
        out.update([r[1], r[5] or ""])
        out.update(x for x in str(r[4]).split("/") if x)
        out.add(r[4])
    for h in ld("hist", []):
        out.update([h.get("n", ""), h.get("t", "")])
    for t in ld("testnets", []):
        out.add(t.get("n", ""))
    out.update(ld("x_handles", {}).values())
    for items in ld("news", {}).values():   # posts officiels, déjà en anglais : jamais à traduire
        out.update(n.get("t", "") for n in items)
    for r in ld("refs", {}).values():   # parrainage : textes déjà écrits par langue (bonus / bonus_fr, codes secondaires)
        if isinstance(r, dict):
            out.update(str(r.get(k, "")) for k in ("bonus", "bonus_fr"))
            for a in r.get("alt") or []:
                if isinstance(a, dict):
                    out.update(str(a.get(k, "")) for k in ("label", "label_fr", "note", "note_fr"))
    out.discard("")
    return out


CODEY = re.compile(r"^https?:|^[\w.-]+\.[a-z]{2,}(/\S*)?$|^[\w$.#:\[\]=()*>+~%;!,'\"/-]+$(?<![A-ZÀ-ÿ][a-zà-ÿ]{2})|^[.#]|[{};=<>]|^--|^[a-z]+[A-Z]\w*$|^[A-Z][a-z]+[A-Z]\w*$|\w_\w")
PHRASE = re.compile(r"[A-Za-zÀ-ÿ]{2,}[ '’]+[A-Za-zÀ-ÿ]{2,}")


def looks_text(t):
    """Vrai si le texte ressemble à du contenu à traduire plutôt qu'à du code ou une URL."""
    t = re.sub(r"\{\d+\}", "X", t.replace("&nbsp;", " ").replace("\xa0", " "))  # espaces insécables et {0} des gabarits : du texte
    if PHRASE.search(t) and not re.search(r"[{};=<>]|^https?:|^[.#]|--", t):
        return True
    if re.search(r"[à-ÿÀ-ß]", t) and not re.search(r"[{};=<>]|^https?:", t):
        return True
    return bool(re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ]{2,}[.:]?", t))


def load_tm(path):
    p = Path(path)
    if not p.exists():
        return {}
    tm = json.loads(p.read_text(encoding="utf-8"))
    return {k: v for k, v in tm.items() if not k.startswith("__") and isinstance(v, str)}


def collect(page):
    """Tous les textes candidats d'une page française (pour repérer ce qui manque)."""
    seen = set()
    tr_page(page, {}, seen)
    return seen


LOOKS_FR = re.compile(r"[àâçéèêëîïôûùüÿœÀÂÇÉÈÊËÎÏÔÛÙÜŸŒ]|\b(le|la|les|des|du|un|une|et|ou|pour|avec|sans|sur|dans|par|pas|est|sont|ton|ta|tes|ce|cette|qui|que|au|aux|en|à)\b", re.I)


def missing(page, tm, keep=(), names=()):
    """Textes de la page française sans traduction, hors textes gardés tels quels et noms propres."""
    return sorted(t for t in collect(page) if t not in tm and t not in keep and t not in names and looks_text(t))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=["missing", "stats"])
    root = Path(__file__).resolve().parent.parent
    ap.add_argument("--page", default=str(root / "build" / "source-fr.html"))
    ap.add_argument("--tm", default=str(root / "i18n" / "en.json"))
    a = ap.parse_args()
    page = Path(a.page).read_text(encoding="utf-8")
    tm = load_tm(a.tm)
    miss = missing(page, tm, keep=load_keep(a.tm), names=data_names())
    if a.cmd == "stats":
        print(json.dumps({"textes": len(collect(page)), "traduits": len(tm), "manquants": len(miss)}, ensure_ascii=False))
    else:
        for t in miss:
            print(json.dumps(t, ensure_ascii=False))
        print("%d texte(s) sans traduction" % len(miss), file=sys.stderr)
