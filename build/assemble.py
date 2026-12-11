"""Assemble the static site: content shards, search shards, nav data. Reads data/hp.json + data/manual_flat.json."""
import json, os, re, html, shutil, sys, collections
from cite import find_cites, find_prec_cites, find_desch_cites, roman

SITE = "../site"
for sub in ("content", "data", "fig"):
    os.makedirs(f"{SITE}/{sub}", exist_ok=True)

hp = json.load(open("data/hp.json"))
prec = json.load(open("data/prec.json"))
PW = {"hinds": "Hinds\u2019 Precedents", "cannon": "Cannon\u2019s Precedents"}
VR = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII"}
precsec = {"hinds": {}, "cannon": {}}   # sec -> (chapter key, vol)
precnum = {"hinds": [], "cannon": []}
for ch in prec["chapters"]:
    ch["key"] = f"{ch['work']}-{ch['n']}"
    for b in ch["blocks"]:
        if "sec" in b:
            precsec[ch["work"]][b["sec"]] = (ch["key"], ch["vol"])
for w in precsec:
    precnum[w] = sorted({int(re.match(r"\d+", s).group()) for s in precsec[w]})
prec_bl = collections.defaultdict(lambda: {"hp": [], "manual": []})
volmis = collections.Counter()
import bisect


def resolve_prec(w, n, vol=None):
    idx = precsec[w]
    note = None
    if n not in idx:
        base = int(re.match(r"\d+", n).group())
        if str(base) in idx:
            note = f"\u00a7 {n} is not a separate heading here; opening \u00a7 {base}"
            n = str(base)
        else:
            i = bisect.bisect_right(precnum[w], base) - 1
            if i < 0 or base > precnum[w][-1] + 5:
                return None, None, None
            note = f"\u00a7 {n} could not be found as a heading in this edition; opening \u00a7 {precnum[w][i]}"
            n = str(precnum[w][i])
    if vol and idx[n][1] != vol:
        volmis[w] += 1
        note = (note + "; " if note else "") + f"cited as volume {vol}, but \u00a7 {n} is in volume {idx[n][1]}"
    return f"#{w}-s{n}", note, n

man = json.load(open("data/manual_flat.json"))
esc = lambda s: html.escape(s, quote=False)
escq = lambda s: html.escape(s, quote=True)


def runs_text(runs):
    return "".join(t for t, _ in runs)


def to_roman(n):
    out = ""
    for v, s in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out += s
            n -= v
    return out


# ------------------------------------------------------------------ Deschler family and the 2017 Precedents
prec2 = json.load(open("data/prec2.json"))["units"]
D = {}          # (fam, ch) -> {sec: unit}
for u in prec2:
    u["blocks"] = [b for b in u["blocks"] if runs_text(b["r"]).strip() not in ("", "f")]
    u["key"] = f"{u['fam']}-{u['ch']}-{u['sec']}"
    u["subs"] = {b["sub"] for b in u["blocks"] if "sub" in b}
    D.setdefault((u["fam"], u["ch"]), {})[u["sec"]] = u
d_bl = collections.defaultdict(lambda: {"hp": [], "manual": []})


def dwork(fam, ch):
    if fam == "precedents":
        return "Precedents of the House"
    return "Deschler\u2019s Precedents" if ch <= 27 else ("Deschler-Brown Precedents" if ch <= 33 else "Deschler-Brown-Johnson Precedents")


def resolve_d(t, ch, n):
    """-> (href, note, backlink key)"""
    fam = "precedents" if t.startswith("precedents") else "deschler"
    try:
        ch = int(ch)
    except (TypeError, ValueError):
        return None, None, None
    secs = D.get((fam, ch))
    if not secs:
        return None, None, None
    order = sorted(secs)
    if not n:
        u = secs[order[0]]
        return f"#{u['key']}", None, (fam, ch, None, None)
    m = re.match(r"(\d+)(?:\.(\d+))?", n)
    if not m:
        return None, None, None
    sec = int(m.group(1))
    note = None
    if sec not in secs:
        lower = [s for s in order if s <= sec]
        if not lower:
            return None, None, None
        note = f"\u00a7 {sec} was not found as a heading in chapter {ch}; opening \u00a7 {lower[-1]}"
        u = secs[lower[-1]]
        return f"#{u['key']}", note, (fam, ch, u["sec"], None)
    u = secs[sec]
    if m.group(2):
        sub = f"{sec}.{int(m.group(2))}"
        if sub in u["subs"]:
            return f"#{u['key']}-s{sec}-{int(m.group(2))}", None, (fam, ch, sec, sub)
        note = f"\u00a7 {sub} was not found as a headnote; opening \u00a7 {sec}"
    return f"#{u['key']}", note, (fam, ch, sec, None)


# ------------------------------------------------------------------ Manual: divisions
mblocks = man["blocks"]
for b in mblocks:
    b["_t"] = runs_text(b["r"])

DIV_RULES = [
    # (key, title, short, test(block))
]


def hmatch(b, pat, bold=None):
    return b["k"] == "h" and re.match(pat, b["_t"].strip()) and (bold is None or bool(b.get("bd")) == bold)


divs = []  # dict(key,title,short,start)
state = {"rules": False, "after": False}
for i, b in enumerate(mblocks):
    t = b["_t"].strip()
    if i == 0:
        divs.append(dict(key="const1", title="Constitution: Preamble and Article I", short="Preamble, Art. I", group="Constitution", start=i))
    elif hmatch(b, r"ARTICLE II\.$"):
        divs.append(dict(key="const2", title="Constitution: Articles II–VII", short="Arts. II–VII", group="Constitution", start=i))
    elif hmatch(b, r"ARTICLES IN ADDITION TO"):
        divs.append(dict(key="const3", title="Constitution: Amendments", short="Amendments", group="Constitution", start=i))
    elif hmatch(b, r"JEFFERSON’S MANUAL$", True) and not any(d["key"] == "jeff1" for d in divs):
        divs.append(dict(key="jeff1", title="Jefferson’s Manual, secs. I–XVII", short="Secs. I–XVII", group="Jefferson’s Manual", start=i))
    elif hmatch(b, r"SEC\. XVIII—"):
        divs.append(dict(key="jeff2", title="Jefferson’s Manual, secs. XVIII–XXXIV", short="Secs. XVIII–XXXIV", group="Jefferson’s Manual", start=i))
    elif hmatch(b, r"SEC\. XXXV—"):
        divs.append(dict(key="jeff3", title="Jefferson’s Manual, secs. XXXV–XLVI", short="Secs. XXXV–XLVI", group="Jefferson’s Manual", start=i))
    elif hmatch(b, r"SEC\. XLVII—"):
        divs.append(dict(key="jeff4", title="Jefferson’s Manual, secs. XLVII–LIII", short="Secs. XLVII–LIII", group="Jefferson’s Manual", start=i))
    elif hmatch(b, r"RULES OF THE HOUSE OF REPRESENTATIVES", True) and not state["rules"]:
        state["rules"] = True
        divs.append(dict(key="rule1", title="Rule I", short="Rule I", group="Rules of the House", start=i, rule=1))
    elif state["rules"] and not state["after"] and hmatch(b, r"RULE ([IVXL]+)$"):
        rn = roman(t.split()[1])
        if rn > 1:
            divs.append(dict(key=f"rule{rn}", title=f"Rule {to_roman(rn)}", short=f"Rule {to_roman(rn)}", group="Rules of the House", start=i, rule=rn))
    elif state["rules"] and not state["after"] and b["k"] == "h" and b.get("bd") and str(b["p"]).isdigit() and int(b["p"]) >= 1047:
        state["after"] = True
        divs.append(dict(key="misc", title="Reorganization Acts, joint and select committees, House offices", short="Committees and offices", group="Statutes and other provisions", start=i))
    elif state["after"] and hmatch(b, r"CONGRESSIONAL BUDGET ACT", True) and not any(d["key"] == "budget" for d in divs):
        divs.append(dict(key="budget", title="Congressional budget laws", short="Budget laws", group="Statutes and other provisions", start=i))
    elif state["after"] and hmatch(b, r"LEGISLATIVE PROCEDURES", True) and not any(d["key"] == "legproc" for d in divs):
        divs.append(dict(key="legproc", title="Legislative procedures enacted in law", short="Procedures in law", group="Statutes and other provisions", start=i))
for j, d in enumerate(divs):
    d["end"] = divs[j + 1]["start"] if j + 1 < len(divs) else len(mblocks)
    d["blocks"] = mblocks[d["start"]:d["end"]]
    d["file"] = "man-" + d["key"]

# rule titles
for d in divs:
    if "rule" in d:
        hs = [b["_t"].strip() for b in d["blocks"][:8] if b["k"] == "h"]
        try:
            k = next(i for i, h in enumerate(hs) if re.match(r"RULE [IVXL]+$", h))
            name = hs[k + 1] if k + 1 < len(hs) else ""
            if name and not re.match(r"RULE", name):
                name = name.title().replace(" Of ", " of ").replace(" And ", " and ").replace(" The ", " the ").replace(" On ", " on ").replace(" By ", " by ").replace(" In ", " in ").replace(" To ", " to ")
                name = re.sub(r"\(Reserved\.\)", "(Reserved)", name)
                d["title"] = f"Rule {to_roman(d['rule'])}. {name}"
                d["name"] = name
        except StopIteration:
            pass

# section anchors (hoisted above immediately preceding headings), clause anchors, constitution anchors
secmap = {}  # '911' -> (file, title)
sec_order = []
pagehead = man.get("pagehead", {})
for d in divs:
    bl = d["blocks"]
    seen_ca = set()
    for i, b in enumerate(bl):
        if b.get("secs"):
            j = i
            while j > 0 and bl[j - 1]["k"] in ("cap",) and not bl[j - 1].get("anchor") and not bl[j - 1].get("secs"):
                j -= 1
            # do not hoist above a RULE/ARTICLE title page unless it directly precedes
            bl[j].setdefault("anchor", []).extend(b["secs"])
            for n, t in b["secs"]:
                if n and n not in secmap:
                    secmap[n] = (d["file"], t)
                    sec_order.append(n)
        if "rule" in d and b["k"] == "p" and b.get("c") == "T" and not b.get("ind"):
            m = re.match(r"(\d+)\. ", b["_t"])
            if m and "cl" not in b and int(m.group(1)) == d.get("_lastcl", 0) + 1:
                b["cl"] = m.group(1)
                d["_lastcl"] = int(m.group(1))
        if d["key"].startswith("const"):
            if b["k"] == "h":
                m = re.match(r"AMENDMENT ([IVXL]+)", b["_t"])
                if m:
                    b["ca"] = f"am{roman(m.group(1))}"
                m = re.match(r"ARTICLE ([IVXL]+)\.", b["_t"])
                if m:
                    b["ca"] = f"a{roman(m.group(1))}"
            ph = pagehead.get(str(b["p"]), "")
            m = re.match(r"ARTICLE ([IVXL]+), SECTIONS? (\d+)(?:–(\d+))?", ph)
            if m and b["k"] == "p" and b.get("c") == "T":
                a = roman(m.group(1))
                for sn in range(int(m.group(2)), int(m.group(3) or m.group(2)) + 1):
                    key = f"a{a}s{sn}"
                    if key not in seen_ca and "ca" not in b:
                        seen_ca.add(key)
                        b["ca"] = key
    d["clauses"] = {b["cl"] for b in bl if "cl" in b}
    d["cas"] = {b["ca"] for b in bl if "ca" in b}
    nums = [n for b in bl for n, _ in b.get("anchor", []) if n]
    d["range"] = (nums[0], nums[-1]) if nums else None
    d["pages"] = (bl[0]["p"], bl[-1]["p"])

sec_nums_sorted = sorted({int(re.match(r"\d+", n).group()) for n in secmap})
rulefile = {d["rule"]: d for d in divs if "rule" in d}
constdiv = {d["key"]: d for d in divs if d["key"].startswith("const")}


def resolve_manual(n):
    """-> (href, note)"""
    if n in secmap:
        return f"#man-s{n}", None
    base = int(re.match(r"\d+", n).group())
    if str(base) in secmap:
        return f"#man-s{base}", f"§ {n} is not a separate section in the 119th Congress edition; opening § {base}"
    lower = [x for x in sec_nums_sorted if x <= base]
    if lower:
        return f"#man-s{lower[-1]}", f"§ {n} has no heading of its own in the 119th Congress edition; opening § {lower[-1]}"
    return None, None


# ------------------------------------------------------------------ House Practice structures
hp_files = []
chap_titles = []
for ch in hp["chapters"]:
    f = dict(file=f"hp-{ch['n']}", n=ch["n"], title=ch["title"], blocks=ch["blocks"])
    f["secs"] = {b["n"]: b.get("t", "") for b in ch["blocks"] if b["k"] == "sec" and "n" in b}
    hp_files.append(f)
    chap_titles.append((ch["title"].upper(), ch["n"]))
# aliases: parts of titles split on ';' when unambiguous
alias = collections.Counter()
for t, n in list(chap_titles):
    for part in t.split(";"):
        part = part.strip()
        if part and part != t:
            alias[part] += 1
            chap_titles.append((part, n))
chap_titles = [(t, n) for t, n in chap_titles if alias.get(t, 1) == 1 and len(t) >= 5]
chap_titles.sort(key=lambda x: -len(x[0]))
hp_by_n = {f["n"]: f for f in hp_files}

# ------------------------------------------------------------------ rendering
WORKNAME = {
    "hinds": "Hinds’ Precedents", "cannon": "Cannon’s Precedents", "deschler": "Deschler’s Precedents",
    "deschler-brown": "Deschler-Brown Precedents", "deschler-brown-johnson": "Deschler-Brown-Johnson Precedents",
    "precedents-wickham": "Precedents of the House (Wickham)", "precedents-smith": "Precedents of the House (Smith)",
    "cr": "Congressional Record",
}
stats = collections.Counter()
from crec_index import iso as cr_iso
CREC = json.load(open("crec_index.json")) if os.path.exists("crec_index.json") else {}


def cr_link(c):
    d = cr_iso(c.get("date", ""))
    e = CREC.get(d) if d else None
    if not e:
        return None
    pm = re.match(r"\d+", c.get("pages", ""))
    page = int(pm.group()) if pm else None
    url = e["u"]
    k = e["k"]
    if k == "bound":
        if page and e.get("s") and 0 <= page - e["s"] < 3000:
            url += f"#page={page - e['s'] + 1}"
            tip = f"Congressional Record (bound edition), {c['date']}: opens at page {page}"
        else:
            tip = f"Congressional Record (bound edition), {c['date']}: the whole day"
    elif k == "daily":
        tip = f"Congressional Record (daily edition), House proceedings of {c['date']}" + ("; its page numbers differ from the bound page cited" if page else "")
    elif k == "bound-part":
        tip = f"Congressional Record (bound edition): the part that covers {c['date']}"
    else:
        tip = f"Congressional Record (bound edition, scanned), {'House proceedings of' if k == 'bound-house' else 'all proceedings of'} {c['date']}" + (f"; go to page {page}" if page else "") + ". Large file"
    stats[("cr", k)] += 1
    return f'<a class="c x" target="_blank" rel="noopener" href="{escq(url)}" title="{escq(tip)}">'

backlinks = collections.defaultdict(list)  # manual sec -> [(file, bid, label, snippet)]
unresolved_sc = collections.Counter()


def cite_open(c, work, ctx):
    """Return (opening tag, closing tag)."""
    t = c["t"]
    stats[(work, t)] += 1
    href = None
    note = None
    if t == "manual" or (t == "self" and work == "manual"):
        href, note = resolve_manual(c["n"])
        if href and work == "hp":
            ctx["bl"].append(href[len("#man-s"):])
        if t == "self" and work == "manual" and c["n"] not in secmap and not href:
            href = None
    elif t == "self" and work == "hp":
        f = ctx["file"]
        if c["n"] in f["secs"]:
            href = f"#{f['file']}-s{c['n']}"
    elif t == "hp":
        f = hp_by_n.get(c["ch"])
        if f:
            href = f"#{f['file']}" + (f"-s{c['n']}" if c.get("n") and c["n"] in f["secs"] else "")
    elif t == "rule":
        d = rulefile.get(c["rule"])
        if d:
            href = f"#{d['file']}" + (f"-c{c['cl']}" if c.get("cl") and c["cl"] in d["clauses"] else "")
    elif t == "const":
        if c["kind"] == "amend":
            a = f"am{c['num']}"
            href = "#man-const3" + (f"-{a}" if a in constdiv["const3"]["cas"] else "")
        else:
            dk = "const1" if c["num"] == 1 else "const2"
            a = f"a{c['num']}s{c['sec']}" if c.get("sec") else f"a{c['num']}"
            if a not in constdiv[dk]["cas"]:
                a = f"a{c['num']}"
            href = f"#man-{dk}" + (f"-{a}" if a in constdiv[dk]["cas"] else "")
    elif t == "cr":
        o = cr_link(c)
        if o:
            return o, "</a>"
    elif t == "usc":
        n = re.match(r"\d+[a-zA-Z]*", c["n"]).group()
        return f'<a class="c x" target="_blank" rel="noopener" href="https://www.govinfo.gov/link/uscode/{c["title"]}/{escq(n)}">', "</a>"
    elif t == "stat":
        return f'<a class="c x" target="_blank" rel="noopener" href="https://www.govinfo.gov/link/statute/{c["vol"]}/{c["n"]}">', "</a>"
    elif t == "pl":
        return f'<a class="c x" target="_blank" rel="noopener" href="https://www.govinfo.gov/link/plaw/{c["cong"]}/public/{c["n"]}">', "</a>"
    elif t in ("hinds", "cannon"):
        href, note, tgt = resolve_prec(t, c["n"], c.get("vol"))
        if href and "pbl" in ctx:
            ctx["pbl"].append((t, tgt))
    elif t.startswith("deschler") or t.startswith("precedents"):
        href, note, tgt = resolve_d(t, c.get("ch"), c.get("n"))
        if href and "dbl" in ctx:
            ctx["dbl"].append(tgt)
    if href:
        stats[(work, t, "linked")] += 1
        ttl = f' title="{escq(note)}"' if note else ""
        cls = "c l" + (" approx" if note else "")
        return f'<a class="{cls}" href="{href}"{ttl}>', "</a>"
    # tagged, not yet linkable
    if t in WORKNAME:
        if t == "cr":
            d = f'{c.get("date","")}|{c.get("pages","")}|{c.get("cong","")}-{c.get("sess","")}'
            lab = f"Congressional Record, {c.get('date','')}, p. {c.get('pages','')}"
        elif t in ("hinds", "cannon"):
            d = f'{c["vol"]}|{c["n"]}'
            lab = f"{WORKNAME[t]}, vol. {c['vol']} § {c['n']}"
        else:
            d = f'{c["ch"]}|{c.get("n") or ""}'
            lab = f"{WORKNAME[t]}, ch. {c['ch']}" + (f" § {c['n']}" if c.get("n") else "")
        return f'<span class="c u" data-w="{t}" data-r="{escq(d)}" title="{escq(lab)} (not loaded yet)">', "</span>"
    stats[(work, t, "dead")] += 1
    return "", ""


STYLE = {"i": ("<i>", "</i>"), "b": ("<b>", "</b>"), "bi": ("<b><i>", "</i></b>"), "sc": ('<span class="sc">', "</span>"), "sup": ("<sup>", "</sup>")}


def render_runs(runs, work, ctx, cite=True):
    text = runs_text(runs)
    if not text:
        return ""
    cites = []
    if cite:
        sc_mask = None
        if work == "hp":
            sc_mask = []
            for t, s in runs:
                sc_mask.extend([1 if s == "sc" else 0] * len(t))
        if work in ("hinds", "cannon"):
            cites = find_prec_cites(text, work)
        elif work in ("deschler", "precedents"):
            cites = find_desch_cites(text, work, ctx["file"]["ch"])
        else:
            cites = find_cites(text, work, sc_mask=sc_mask, chapters=chap_titles if work == "hp" else None)
    bounds = set([0, len(text)])
    pos = 0
    spans = []
    for t, s in runs:
        spans.append((pos, pos + len(t), s))
        pos += len(t)
        bounds.add(pos)
    for c in cites:
        bounds.add(c["s"]); bounds.add(c["e"])
    bl = sorted(bounds)
    out = []
    ci = 0
    si = 0
    open_c = None
    for a, b in zip(bl, bl[1:]):
        while si < len(spans) and spans[si][1] <= a:
            si += 1
        st = spans[si][2] if si < len(spans) else ""
        while ci < len(cites) and cites[ci]["e"] <= a:
            ci += 1
        c = cites[ci] if ci < len(cites) and cites[ci]["s"] <= a < cites[ci]["e"] else None
        if c is not None and c["s"] == a:
            o, cl = cite_open(c, work, ctx)
            out.append(o)
            open_c = cl
        seg = esc(text[a:b]).replace("\n", "<br>")
        o, cl = STYLE.get(st, ("", ""))
        out.append(o + seg + cl)
        if c is not None and c["e"] == b:
            out.append(open_c or "")
            open_c = None
    return "".join(out)


SMALLW = {"of", "and", "the", "to", "in", "on", "by", "for", "a", "an", "or", "with", "from"}


def nice(t):
    out = []
    for i, w in enumerate(t.split(" ")):
        core = w.strip(".,;:()[]—")
        if re.fullmatch(r"[IVXLC]+", core) or re.fullmatch(r"U\.S\.C\.?|P\.L\.?", w):
            out.append(w)
        elif w.lower() in SMALLW and i:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:].lower())
    return " ".join(out)


def snippet(text, n=170):
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


content_index = []  # nav entries
search_docs = {}  # file -> list of [bid, sec label, page, text]


def write_content(key, payload):
    with open(f"{SITE}/content/{key}.js", "w") as f:
        f.write("HPR.reg(" + json.dumps(key) + "," + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ");\n")


# ---- House Practice
for f in hp_files:
    out = []
    toc = []
    docs = []
    cursec = ""
    curlabel = f"Ch. {f['n']}"
    lastpage = None
    listmode = None
    bl = f["blocks"]
    out.append(f'<header class="dh"><p class="eyebrow">House Practice · Chapter {f["n"]}</p><h1>{esc(f["title"])}</h1></header>')

    def endlist():
        global listmode
        if listmode:
            out.append("</ul>")
            listmode = None

    for i, b in enumerate(bl):
        k = b["k"]
        bid = f"b{i}"
        ctx = {"file": f, "bl": [], "pbl": [], "dbl": []}
        pg = ""
        if b["p"] != lastpage:
            pg = f'<span class="pg" title="Page {esc(str(b["p"]))} of the printed edition">{esc(str(b["p"]))}</span>'
            lastpage = b["p"]
        if k in ("item", "ref"):
            want = "ul" if k == "item" else "refs"
            if listmode != want:
                endlist()
                out.append('<ul class="refs">' if want == "refs" else "<ul>")
                listmode = want
            out.append(f'<li id="{bid}">{pg}{render_runs(b["r"], "hp", ctx)}</li>')
        else:
            endlist()
            if k == "part":
                t = runs_text(b["r"])
                toc.append([bid, t, 1])
                out.append(f'<h2 class="part" id="{bid}">{pg}{esc(t)}</h2>')
            elif k == "sec":
                n = b.get("n")
                t = b.get("t", runs_text(b["r"]))
                cursec = n or ""
                curlabel = f"Ch. {f['n']} § {n}" if n else curlabel
                if n:
                    toc.append([f"s{n}", f"§ {n}. {t}", 2])
                    out.append(f'<h3 class="sec" id="s{n}">{pg}<a class="sn" href="#{f["file"]}-s{n}">§ {esc(n)}.</a> {esc(t)}<span id="{bid}"></span></h3>')
                else:
                    out.append(f'<h3 class="sec" id="{bid}">{pg}{esc(runs_text(b["r"]))}</h3>')
            elif k == "sub":
                out.append(f'<h4 id="{bid}">{pg}{render_runs(b["r"], "hp", ctx, cite=False)}</h4>')
            elif k == "cap":
                out.append(f'<h4 class="cap" id="{bid}">{pg}{render_runs(b["r"], "hp", ctx, cite=False)}</h4>')
            elif k == "refhead":
                out.append(f'<h4 class="refh" id="{bid}">{pg}Research references</h4>')
            elif k == "p":
                cls = ' class="cont"' if b.get("cont") else ""
                out.append(f'<p id="{bid}"{cls}>{pg}{render_runs(b["r"], "hp", ctx)}</p>')
            elif k == "form":
                out.append(f'<blockquote class="form" id="{bid}">{pg}{render_runs(b["r"], "hp", ctx)}</blockquote>')
            elif k == "note":
                out.append(f'<p class="note" id="{bid}">{pg}{render_runs(b["r"], "hp", ctx)}</p>')
            elif k == "small":
                out.append(f'<p class="small" id="{bid}">{pg}{render_runs(b["r"], "hp", ctx)}</p>')
            elif k == "fig":
                shutil.copy(f"data/{b['src']}", f"{SITE}/{b['src']}")
                out.append(f'<figure id="{bid}">{pg}<img src="{b["src"]}" alt="Chart from page {esc(str(b["p"]))} of House Practice" loading="lazy"></figure>')
            elif k == "table":
                rows = []
                ttext = []
                for r in b["rows"]:
                    cells = r["c"]
                    nonempty = [c for c in cells if c]
                    tag = "th" if r["h"] else "td"
                    if len(nonempty) == 1 and len(cells) > 1 and all("b" in s for _, s in nonempty[0]):
                        rows.append(f'<tr class="span"><th colspan="{len(cells)}">{render_runs(nonempty[0], "hp", ctx, cite=False)}</th></tr>')
                    else:
                        rows.append("<tr>" + "".join(f"<{tag}>{render_runs(c, 'hp', ctx, cite=not r['h'])}</{tag}>" for c in cells) + "</tr>")
                    ttext.append(" | ".join(runs_text(c).replace("\n", "; ") for c in cells if c))
                out.append(f'<div class="tw" id="{bid}">{pg}<table>{"".join(rows)}</table></div>')
                b["_t"] = "\n".join(ttext)
        text = b.get("_t") if k == "table" else (runs_text(b["r"]) if "r" in b else "")
        if text and k not in ("fig",):
            docs.append([bid, curlabel, str(b["p"]), ("h" if k in ("part", "sec", "sub", "cap") else "") , text])
        for n in ctx["bl"]:
            backlinks[n].append((f["file"], bid, f"Ch. {f['n']}, {f['title']}" + (f" § {cursec}" if cursec else ""), snippet(text)))
        for key in dict.fromkeys(ctx["pbl"]):
            prec_bl[key]["hp"].append((f["file"], bid, f"Ch. {f['n']}, {f['title']}" + (f" § {cursec}" if cursec else ""), snippet(text)))
        for key in dict.fromkeys(ctx["dbl"]):
            d_bl[key]["hp"].append((f["file"], bid, f"Ch. {f['n']}, {f['title']}" + (f" § {cursec}" if cursec else ""), snippet(text)))
    endlist()
    write_content(f["file"], {"t": f["title"], "w": "hp", "toc": toc, "h": "".join(out)})
    search_docs[f["file"]] = docs
    content_index.append({"k": f["file"], "w": "hp", "n": f["n"], "t": f["title"], "p": [str(bl[0]["p"]), str(bl[-1]["p"])], "ns": len(f["secs"])})

# ---- Manual (second pass so that backlinks are known)
for bn in backlinks:
    pass
for d in divs:
    out = []
    toc = []
    docs = []
    bl = d["blocks"]
    lastpage = None
    curlabel = d["short"]
    rng = f"§§ {d['range'][0]}–{d['range'][1]}" if d["range"] and d["range"][0] != d["range"][1] else (f"§ {d['range'][0]}" if d["range"] else "")
    out.append(f'<header class="dh"><p class="eyebrow">House Rules and Manual · {esc(d["group"])}{" · " + rng if rng else ""}</p><h1>{esc(d["title"])}</h1></header>')
    for i, b in enumerate(bl):
        k = b["k"]
        bid = f"b{i}"
        ctx = {"file": d, "bl": [], "pbl": [], "dbl": []}
        pg = ""
        if b["p"] != lastpage:
            pg = f'<span class="pg" title="Page {esc(str(b["p"]))} of the printed edition">{esc(str(b["p"]))}</span>'
            lastpage = b["p"]
        for n, t in b.get("anchor", []):
            if not n:
                continue
            curlabel = f"§ {n}"
            toc.append([f"s{n}", f"§ {n}" + (f". {t}" if t else ""), 2])
            bls = backlinks.get(n, [])
            blh = ""
            if bls:
                items = "".join(f'<li><a href="#{fk}-{bb}">{esc(lab)}</a><span>{esc(sn)}</span></li>' for fk, bb, lab, sn in bls)
                blh = f'<details class="bl"><summary>Cited in House Practice <b>{len(bls)}</b></summary><ul>{items}</ul></details>'
            out.append(f'<div class="sx" id="s{n}"><a class="sn" href="#man-s{n}">§ {esc(n)}</a><span class="st">{esc(t)}</span>{blh}</div>')
        ids = f' id="{bid}"'
        extra = ""
        if "cl" in b:
            extra += f'<span id="c{b["cl"]}"></span>'
        if "ca" in b:
            extra += f'<span id="{b["ca"]}"></span>'
        if k == "h":
            t = b["_t"].strip()
            t = re.sub(r"(?<=[A-Za-z.])\d{1,2}$", "", t)
            sz = b.get("sz", 10)
            lvl = "h2" if (sz >= 11 or (b.get("bd") and sz >= 10)) else ("h3" if sz >= 9.4 else "h4")
            if lvl != "h2" and d["key"] in ("misc", "budget", "legproc") and len(t) > 3 and not t.startswith("["):
                toc.append([bid, nice(t if len(t) < 70 else t[:70] + "…"), 2])
            if lvl == "h2":
                toc.append([bid, nice(t if len(t) < 70 else t[:70] + "…"), 1])
            out.append(f'<{lvl} class="mh"{ids}>{pg}{extra}{esc(t)}</{lvl}>')
        elif k == "cap":
            out.append(f'<h4 class="cap"{ids}>{pg}{extra}{esc(b["_t"])}</h4>')
        elif k == "stars":
            out.append(f'<p class="stars"{ids}>* * * * *</p>')
        else:
            c = b.get("c", "N")
            ind = f' style="--ind:{b["ind"]}"' if b.get("ind") else ""
            out.append(f'<p class="{c}"{ids}{ind}>{pg}{extra}{render_runs(b["r"], "manual", ctx)}</p>')
        if k != "stars" and b["_t"].strip():
            docs.append([bid, curlabel, str(b["p"]), "h" if k in ("h", "cap") else "", b["_t"]])
        for key in dict.fromkeys(ctx["pbl"]):
            prec_bl[key]["manual"].append((d["file"], bid, (d["title"].split(".")[0] if "rule" in d else d["short"]) + ", " + curlabel, snippet(b["_t"])))
        for key in dict.fromkeys(ctx["dbl"]):
            d_bl[key]["manual"].append((d["file"], bid, (d["title"].split(".")[0] if "rule" in d else d["short"]) + ", " + curlabel, snippet(b["_t"])))
    write_content(d["file"], {"t": d["title"], "w": "manual", "toc": toc, "h": "".join(out)})
    search_docs[d["file"]] = docs
    content_index.append({"k": d["file"], "w": "manual", "g": d["group"], "t": d["title"], "s": d["short"], "r": list(d["range"]) if d["range"] else None, "p": [str(d["pages"][0]), str(d["pages"][1])]})

# ---- Hinds' and Cannon's
def bl_html(items, lab):
    if not items:
        return ""
    lis = "".join(f'<li><a href="#{fk}-{bb}">{esc(l)}</a><span>{esc(sn)}</span></li>' for fk, bb, l, sn in items)
    return f'<details class="bl"><summary>Cited in {lab} <b>{len(items)}</b></summary><ul>{lis}</ul></details>'


groups = []
gcur = []
gsize = 0
gwork = None
for ch in prec["chapters"]:
    w = ch["work"]
    title = nice(ch["title"].rstrip("."))
    rng = (f"\u00a7\u00a7 {ch['secs'][0]}\u2013{ch['secs'][1]}" if ch["secs"][0] != ch["secs"][1] else f"\u00a7 {ch['secs'][0]}") if ch["secs"] else ""
    parts = [f'<header class="dh"><p class="eyebrow">{PW[w]} \u00b7 Volume {VR[ch["vol"]]} \u00b7 Chapter {ch["n"]}{" \u00b7 " + rng if rng else ""}</p><h1>{esc(title)}</h1></header>']
    toc = []
    lastpage = None
    for i, b in enumerate(ch["blocks"]):
        bid = f"b{i}"
        ctx = {"file": ch}
        pg = ""
        if b["p"] != lastpage:
            pg = f'<span class="pg" title="Page {esc(str(b["p"]))} of volume {VR[ch["vol"]]}">{esc(str(b["p"]))}</span>'
            lastpage = b["p"]
        runs = b["r"]
        pre = ""
        k = b["k"]
        if "sec" in b:
            n = b["sec"]
            t0 = runs_text(runs)
            m = re.match(r"\d+[a-z]?\.[\s\u2014\u2013-]*", t0)
            cut = m.end() if m else 0
            rr = []
            left = cut
            for t, s in runs:
                if left >= len(t):
                    left -= len(t)
                    continue
                rr.append([t[left:], s])
                left = 0
            runs = rr
            head = snippet(t0[cut:], 96)
            toc.append([f"s{n}", f"\u00a7 {n}. {head}", 2])
            bls = prec_bl.get((w, n))
            blh = (bl_html(bls["hp"], "House Practice") + bl_html(bls["manual"], "the Manual")) if bls else ""
            pre = f'<div class="sx" id="s{n}"><a class="sn" href="#{w}-s{n}">\u00a7 {esc(n)}</a><span class="st">{PW[w]}, vol. {VR[ch["vol"]]}</span>{blh}</div>'
        cls = {"hn": "hn", "q": "q", "fn": "fn", "p": "bp"}[k]
        parts.append(f'{pre}<p class="{cls}" id="{bid}">{pg}{render_runs(runs, w, ctx)}</p>')
    payload = {"t": title, "w": w, "toc": toc, "b": parts}
    js = "HPR.reg(" + json.dumps(ch["key"]) + "," + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ");\n"
    if gcur and (gsize + len(js) > 750_000 or gwork != w):
        groups.append((gwork, gcur)); gcur = []; gsize = 0
    gwork = w
    gcur.append((ch, js)); gsize += len(js)
    ch["_entry"] = {"k": ch["key"], "w": w, "n": ch["n"], "v": ch["vol"], "t": title, "r": ch["secs"], "p": ch["p"], "ns": ch["nsec"]}
if gcur:
    groups.append((gwork, gcur))
gi = collections.Counter()
for w, items in groups:
    gi[w] += 1
    name = f"{w}-g{gi[w]}"
    with open(f"{SITE}/content/{name}.js", "w") as fh:
        for ch, js in items:
            fh.write(js)
            ch["_entry"]["f"] = name
            content_index.append(ch["_entry"])

# ---- Deschler family and 2017 Precedents
dgroups = []
gcur = []
gsize = 0
gwork = None
for u in prec2:
    fam, ch, sec = u["fam"], u["ch"], u["sec"]
    wl = dwork(fam, ch)
    ct = nice(u["chtitle"]) if u["chtitle"].isupper() else u["chtitle"]
    title = u["title"] or ("Introduction" if sec == 0 else f"Section {sec}")
    h1 = (f"\u00a7 {sec}. " if sec else "") + title
    ub = d_bl.get((fam, ch, sec, None))
    cb = d_bl.get((fam, ch, None, None)) if sec == sorted(D[(fam, ch)])[0] else None
    blh = ""
    for src in (ub, cb):
        if src:
            blh += bl_html(src["hp"], "House Practice") + bl_html(src["manual"], "the Manual")
    parts = [f'<header class="dh"><p class="eyebrow">{esc(wl)} \u00b7 Chapter {ch}, {esc(ct)}</p><h1>{esc(h1)}</h1></header>'
             + (f'<p class="ocr">This volume is a scan on govinfo. Its text was read by machine and has errors and gaps; check the PDF before relying on a passage.</p>' if u["ocr"] else "")
             + (f'<div class="sx" id="s{sec}"><span class="st">Whole section</span>{blh}</div>' if blh else f'<span id="s{sec}"></span>')]
    toc = []
    lastpage = None
    for i, b in enumerate(u["blocks"]):
        k = b["k"]
        if k == "sec":
            continue
        bid = f"b{i}"
        ctx = {"file": u}
        pg = ""
        if b["p"] != lastpage:
            pg = f'<span class="pg" title="Page {esc(str(b["p"]))} of the printed volume">{esc(str(b["p"]))}</span>'
            lastpage = b["p"]
        runs = b["r"]
        pre = ""
        if "sub" in b:
            sub = b["sub"]
            t0 = runs_text(runs)
            m = re.match(r"\u00a7\s*\d+\.\d+[\s.\u2014\u2013-]*", t0)
            cut = m.end() if m else 0
            rr = []
            left = cut
            for t, s in runs:
                if left >= len(t):
                    left -= len(t)
                    continue
                rr.append([t[left:], s])
                left = 0
            runs = rr
            aid = "s" + sub.replace(".", "-")
            toc.append([aid, f"\u00a7 {sub} {snippet(t0[cut:], 90)}", 2])
            sb = d_bl.get((fam, ch, sec, sub))
            sblh = (bl_html(sb["hp"], "House Practice") + bl_html(sb["manual"], "the Manual")) if sb else ""
            pre = f'<div class="sx" id="{aid}"><a class="sn" href="#{u["key"]}-{aid}">\u00a7 {esc(sub)}</a><span class="st">{esc(wl)}, ch. {ch}</span>{sblh}</div>'
        if k == "cap":
            toc.append([bid, snippet(runs_text(runs), 80), 1])
            parts.append(f'<h4 class="cap" id="{bid}">{pg}{esc(runs_text(runs))}</h4>')
        else:
            cls = {"hn": "hn", "q": "q", "q2": "q q2", "fn": "fn", "bp": "bp"}[k]
            parts.append(f'{pre}<p class="{cls}" id="{bid}">{pg}{render_runs(runs, fam, ctx)}</p>')
    payload = {"t": h1, "w": fam, "toc": toc, "b": parts}
    js = "HPR.reg(" + json.dumps(u["key"]) + "," + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ");\n"
    if gcur and (gsize + len(js) > 750_000 or gwork != fam):
        dgroups.append((gwork, gcur)); gcur = []; gsize = 0
    gwork = fam
    gcur.append((u, js)); gsize += len(js)
    u["_entry"] = {"k": u["key"], "w": fam, "c": ch, "n": sec, "t": title, "ct": ct, "v": u["vol"], "p": u["p"], "ns": len(u["subs"])}
    if u["ocr"]:
        u["_entry"]["o"] = 1
if gcur:
    dgroups.append((gwork, gcur))
gi = collections.Counter()
for w, items in dgroups:
    gi[w] += 1
    name = f"{w}-g{gi[w]}"
    with open(f"{SITE}/content/{name}.js", "w") as fh:
        for u, js in items:
            fh.write(js)
            u["_entry"]["f"] = name
            content_index.append(u["_entry"])

# ---- core data
core = {
    "files": content_index,
    "secmap": {n: secmap[n][0][4:] for n in secmap},
    "sectitle": {n: secmap[n][1] for n in secmap},
    "built": "2026-12-11",
    "prec": {w: [[int(re.match(r"\d+", e["r"][0]).group()), int(re.match(r"\d+", e["r"][1]).group()), e["k"]] for e in content_index if e["w"] == w and e.get("r")] for w in ("hinds", "cannon")},
}
# ---- search shards (~900 KB each)
shards = []
cur = []
size = 0
for key in [c["k"] for c in content_index if c["k"] in search_docs]:
    docs = search_docs[key]
    sz = sum(len(x[4]) for x in docs)
    if cur and size + sz > 900_000:
        shards.append(cur); cur = []; size = 0
    cur.append((key, docs)); size += sz
if cur:
    shards.append(cur)
for i, sh in enumerate(shards):
    with open(f"{SITE}/data/search-{i}.js", "w") as f:
        f.write("HPR.txt(" + json.dumps({k: d for k, d in sh}, ensure_ascii=False, separators=(",", ":")) + ");\n")
core["shards"] = len(shards)
# version stamp: a hash of everything the page loads, so browsers refetch after each build
import hashlib, glob as _glob
hh = hashlib.sha1()
for pth in sorted(_glob.glob(f"{SITE}/content/*.js") + _glob.glob(f"{SITE}/data/search-*.js") + [f"{SITE}/app.js", f"{SITE}/app.css"]):
    hh.update(open(pth, "rb").read())
hh.update(json.dumps(core, sort_keys=True).encode())
core["v"] = hh.hexdigest()[:10]
idx = open(f"{SITE}/index.html").read()
idx = re.sub(r'(app\.css|app\.js|data/core\.js)(\?v=[0-9a-f]+)?"', lambda m: f'{m.group(1)}?v={core["v"]}"', idx)
open(f"{SITE}/index.html", "w").write(idx)
with open(f"{SITE}/data/core.js", "w") as f:
    f.write("window.HPR_CORE=" + json.dumps(core, ensure_ascii=False, separators=(",", ":")) + ";\n")

# ---- report
print("deschler/precedents targets cited:", len(d_bl), "units", len(prec2))
print("volume mismatches", dict(volmis), "precedent sections cited:", len(prec_bl), "of", sum(len(v) for v in precsec.values()))
rep = {"prec_cited": len(prec_bl), "volmis": dict(volmis), "stats": {" / ".join(map(str, k)): v for k, v in sorted(stats.items(), key=lambda kv: str(kv[0]))},
       "manual_sections": len(secmap), "manual_sections_cited_from_hp": len(backlinks),
       "backlinks_total": sum(len(v) for v in backlinks.values()), "divisions": [(d["file"], d["title"], d["range"], d["pages"], len(d["blocks"])) for d in divs]}
json.dump(rep, open("data/report.json", "w"), indent=1, ensure_ascii=False)
for k, v in rep["stats"].items():
    print(f"{v:6d}  {k}")
print("manual sections", len(secmap), "cited from HP", len(backlinks), "backlinks", rep["backlinks_total"])
for d in rep["divisions"]:
    print(d)
