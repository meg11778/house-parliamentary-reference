"""Citation recognition for House Practice and the House Rules and Manual.

find_cites(text, work, sc_mask=None, chapters=None) -> list of cites, each a dict:
  s, e      character span of the linkable token
  t         type: manual | hinds | cannon | deschler | deschler-brown | deschler-brown-johnson |
                  precedents-wickham | precedents-smith | cr | usc | stat | pl | rule | hp | const
  plus type-specific fields (n, n2, vol, ch, cl, ...)
All types are tagged; the site builder decides which resolve to a loaded work.
"""
import re

ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def roman(s):
    tot = 0
    prev = 0
    for ch in reversed(s):
        v = ROMAN.get(ch)
        if v is None:
            return None
        if v < prev:
            tot -= v
        else:
            tot += v
            prev = v
    return tot


MONTH = r"(?:Jan\.|Feb\.|Mar\.|Apr\.|May|June|July|Aug\.|Sept\.|Oct\.|Nov\.|Dec\.|January|February|March|April|August|September|October|November|December)"
NUM = r"\d+[a-z]?(?:\.\d+[a-z]?)?"
ITEM = re.compile(r"(" + NUM + r")((?:\([0-9A-Za-z]+\))*)(?:\s?[-–]\s?(" + NUM + r"))?")
SEP = re.compile(r",\s*(?:and\s+)?|\s+and\s+")
STOP_AFTER = re.compile(r"\s+(?:Hinds|Cannon|USC|U\.S\.C|Stat\.|Deschler|F\.|S\. ?Ct|U\.S\.)|,?\s*" + MONTH + r"|-\d,|\s+(?:Cong|Congress)\b")


def parse_list(text, pos, allow_dot=True):
    """Parse '911, 913-915 and 920' starting at pos. Returns (items, endpos); items = (s, e, n, n2)."""
    items = []
    p = pos
    while True:
        m = ITEM.match(text, p)
        if not m:
            break
        n, n2 = m.group(1), m.group(3)
        if STOP_AFTER.match(text, m.end()):
            # e.g. "Manual § 911, 5 Hinds § 5371": the '5' belongs to the next citation
            if items:
                break
            # first item directly followed by a stop word: accept only when it is not a bare volume number
            if re.match(r"\s+(?:Hinds|Cannon|USC|Stat\.)", text[m.end():]):
                break
        if n2 and re.fullmatch(r"\d+", n) and re.fullmatch(r"\d+", n2) and int(n2) < int(n) and len(n2) < len(n):
            n2 = n[: len(n) - len(n2)] + n2  # 10618-29 -> 10629
        e = m.end()
        items.append((m.start(), e, n, n2))
        s2 = SEP.match(text, e)
        if not s2:
            break
        m2 = ITEM.match(text, s2.end())
        if not m2 or (m2.start() == m2.end()):
            break
        # do not run into a year ("§ 5, 1989") or a following volume cite
        p = s2.end()
    return items, (items[-1][1] if items else pos)


WORKS = [
    ("deschler-brown-johnson", r"Deschler-Brown-Johnson"),
    ("deschler-brown", r"Deschler-Brown"),
    ("deschler", r"Deschler"),
    ("precedents-wickham", r"Precedents \(Wickham\)"),
    ("precedents-smith", r"Precedents \(Smith\)"),
]
RE_CHWORK = re.compile(r"(Deschler-Brown-Johnson|Deschler-Brown|Deschler|Precedents \((?:Wickham|Smith)\)),? [Cc]hs?\.? (?=\d)")
RE_SEC = re.compile(r",? §§? ?")
RE_MANUAL = re.compile(r"Manual,? §§? ?(?=\d)")
RE_HC = re.compile(r"\b([1-8]) (Hinds|Cannon),? (?:§§? ?)?(?=\d)")
RE_ROMCITE = re.compile(r"(?:(?<=^)|(?<=[\s(;,\[]))(VIII|VII|VI|IV|V|III|II|I), (?=\d)")
ROM_STOP = re.compile(r"(?i)(?:rules?|titles?|articles?|art\.|amendments?|amend\.|clauses?|cl\.|sections?|secs?\.|parts?|chapters?|chs?\.|paragraphs?|subchapters?|volumes?|vol\.|subtitles?|schedules?|appendix|types?|class|classes|group|phases?|stage|category|categories|subparts?|books?|tits?\.|George|Henry|Charles|James|William|Edward|Richard|Elizabeth|War|Wars)\s*$")
RE_CR_HP = re.compile(r"\b(\d{2,3})-([1-4]), ((?:[^,;()]{1,45}, ){0,3}?)(" + MONTH + r" \d{1,2}, \d{4}), (pp? )(?=[\d_])")
RE_CR_MAN = re.compile(r"\b(" + MONTH + r" \d{1,2}, \d{4}),? (pp?\. )(?=[\d_])")
RE_PAGES = re.compile(r"(?:\d+|_+)(?:[-–]\d+)?(?:, (?:\d+|_+)(?:[-–]\d+)?(?![-\d]*,? " + MONTH + r"))*")
RE_USC = re.compile(r"\b(\d+) (?:USC|U\.S\.C\.)(?: §§?)? (\d+[a-zA-Z]*(?:-\d+[a-zA-Z]*)?)")
RE_STAT = re.compile(r"\b(\d+) Stat\. (\d+)")
RE_PL = re.compile(r"\b(?:Pub\. ?L\.(?: No\.)?|P\.L\.|Public Law) (\d+)[-–](\d+)")
RE_RULE = re.compile(r"\b([Rr]ules?) ((?:X{0,3})(?:IX|IV|V?I{0,3}))\b")
RE_CLAUSE_BEFORE = re.compile(r"[Cc]lauses? (\d+)((?:\([0-9A-Za-z]+\))*)(?:[^.;]{0,40}?)(?:of|in|to|under) $")
RE_INTERNAL = re.compile(r"§§? ?(?=\d)")
RE_SUPRA = re.compile(r",? (?:supra|infra)\b")
RE_CHAIN = re.compile(r"(?:,? (?:and )?\u00a7\u00a7? ?\d[\da-z]*(?:[-\u2013]\d+[a-z]?)?(?:, \d+[a-z]?)*){0,8},? (?:supra|infra)\b")
RE_CONST = re.compile(r"U\.S\. Const\.,? (art|amend)\. ([IVXL]+)(?:,? §§? ?(\d+))?")


def find_cites(text, work, sc_mask=None, chapters=None):
    cites = []
    taken = [False] * (len(text) + 1)

    def add(s, e, **kw):
        if s >= e or any(taken[s:e]):
            return False
        for i in range(s, e):
            taken[i] = True
        kw["s"], kw["e"] = s, e
        cites.append(kw)
        return True

    # --- Deschler family / 2017 Precedents: "Deschler Ch 27 §§ 5.3, 5.4" / "Deschler, ch. 26, § 47.1"
    for m in RE_CHWORK.finditer(text):
        wname = m.group(1)
        wt = next(k for k, pat in WORKS if re.fullmatch(pat, wname))
        chs, cend = parse_list(text, m.end(), allow_dot=False)
        if not chs:
            continue
        chs = [c for c in chs if "." not in c[2]]
        if not chs:
            continue
        cend = chs[-1][1]
        sm = RE_SEC.match(text, cend)
        secs = []
        if sm and len(chs) == 1:
            secs, send = parse_list(text, sm.end())
        if secs:
            ch = chs[0][2]
            # the work name + chapter is one link to the chapter; each section number is its own link
            first = True
            for (s, e, n, n2) in secs:
                add(m.start() if first else s, e, t=wt, ch=ch, n=n, n2=n2)
                first = False
        else:
            first = True
            for (s, e, n, n2) in chs:
                add(m.start() if first else s, e, t=wt, ch=n, n=None, n2=None)
                first = False

    # --- Manual: "Manual §§ 82-84, 911-913"
    for m in RE_MANUAL.finditer(text):
        if work == "manual" and re.search(r"(?:Ethics|Jefferson’s|House Rules and) $", text[max(0, m.start() - 22):m.start()]) and False:
            continue
        items, _ = parse_list(text, m.end())
        first = True
        for (s, e, n, n2) in items:
            if "." in n:
                continue
            add(m.start() if first else s, e, t="manual", n=n, n2=n2)
            first = False

    # --- Hinds / Cannon by volume: "5 Hinds §§ 5371, 5372", "8 Cannon § 2647"
    for m in RE_HC.finditer(text):
        items, _ = parse_list(text, m.end())
        first = True
        for (s, e, n, n2) in items:
            add(m.start() if first else s, e, t=m.group(2).lower(), vol=int(m.group(1)), n=n, n2=n2)
            first = False

    # --- Manual-style compact cites: "(IV, 4375; V, 5527; VII, 2131)"
    if work == "manual":
        for m in RE_ROMCITE.finditer(text):
            if ROM_STOP.search(text[max(0, m.start() - 16):m.start()]):
                continue
            vol = roman(m.group(1))
            items, _ = parse_list(text, m.end())
            items = [it for it in items if "." not in it[2]]
            if not items:
                continue
            first = True
            for (s, e, n, n2) in items:
                add(m.start() if first else s, e, t="hinds" if vol <= 5 else "cannon", vol=vol, n=n, n2=n2)
                first = False

    # --- Congressional Record
    if work == "hp":
        for m in RE_CR_HP.finditer(text):
            pm = RE_PAGES.match(text, m.end())
            if not pm:
                continue
            add(m.start(), pm.end(), t="cr", cong=int(m.group(1)), sess=int(m.group(2)), date=m.group(4), pages=pm.group(0))
    else:
        for m in RE_CR_MAN.finditer(text):
            pm = RE_PAGES.match(text, m.end())
            if not pm:
                continue
            add(m.start(), pm.end(), t="cr", date=m.group(1), pages=pm.group(0))

    # --- statutes
    for m in RE_USC.finditer(text):
        add(m.start(), m.end(), t="usc", title=m.group(1), n=m.group(2))
    for m in RE_STAT.finditer(text):
        add(m.start(), m.end(), t="stat", vol=m.group(1), n=m.group(2))
    for m in RE_PL.finditer(text):
        add(m.start(), m.end(), t="pl", cong=m.group(1), n=m.group(2))

    # --- Constitution
    for m in RE_CONST.finditer(text):
        add(m.start(), m.end(), t="const", kind=m.group(1), num=roman(m.group(2)), sec=m.group(3))

    # --- House rules: "clause 4(a) of rule XVI", "rule XXI"
    for m in RE_RULE.finditer(text):
        if not m.group(2):
            continue
        rn = roman(m.group(2))
        if not rn or rn > 29:
            continue
        before = text[max(0, m.start() - 70):m.start()]
        if re.search(r"(?:Senate|former|then|Joint|joint|special|supplemental|old|prior|Federal|committee|Committee|caucus|Caucus|conference|Conference) $", before):
            continue
        if re.search(r"\b[Ff]ormer(?:ly)?,? (?:[Cc]lauses? [^.;]{0,40})?$", before):
            continue
        if m.group(1).lower() == "rules":
            continue
        s = m.start()
        cl = None
        cm = RE_CLAUSE_BEFORE.search(before)
        if cm:
            cl = cm.group(1)
            s = m.start() - (len(before) - cm.start())
        if not add(s, m.end(), t="rule", rule=rn, cl=cl) and cl:
            add(m.start(), m.end(), t="rule", rule=rn, cl=cl)

    # --- House Practice chapter cross references in small caps, with optional sections
    if work == "hp" and chapters and sc_mask is not None:
        up = text
        for title, cnum in chapters:  # longest first
            start = 0
            while True:
                i = up.find(title, start)
                if i < 0:
                    break
                j = i + len(title)
                start = j
                if i > 0 and (text[i - 1].isalpha()):
                    continue
                if j < len(text) and text[j].isalpha():
                    continue
                if sum(sc_mask[i:j]) < 0.5 * sum(1 for ch in title if ch.isalpha()):
                    continue
                add(i, j, t="hp", ch=cnum, n=None, n2=None)
                sm = re.match(r",? §§? ?(?=\d)", text[j:])
                if sm:
                    items, _ = parse_list(text, j + sm.end())
                    for (s, e, n, n2) in items:
                        add(s, e, t="hp", ch=cnum, n=n, n2=n2)

    # --- internal section references: "§ 6, infra", "§§ 10-12, supra"
    for m in RE_INTERNAL.finditer(text):
        if taken[m.end()] if m.end() < len(taken) else True:
            continue
        items, end = parse_list(text, m.end())
        if not items:
            continue
        if not RE_CHAIN.match(text, end):
            continue
        if any("." in it[2] for it in items):
            continue
        first = True
        for (s, e, n, n2) in items:
            add(m.start() if first else s, e, t="self", n=n, n2=n2)
            first = False

    cites.sort(key=lambda c: c["s"])
    return cites


# ------------------------------------------------------------------ cross references inside Hinds' and Cannon's
_SEC = r"(?:[Ss]ections?|[Ss]ecs?\.|[Pp]aragraphs?)"
_VOL = r"(?:[Vv]ol(?:ume|\.)?) ?([IVX]+|[1-8])\b"
RE_P_OF = re.compile(_SEC + r" (?=\d)")
RE_P_OFTAIL = re.compile(r"(?:,)? of (?:(this) (?:volume|work|chapter)|" + _VOL + r"|(Hinds?[’']?s?[’']? Precedents))")
RE_P_VOLSEC = re.compile(_VOL + r",? " + _SEC + r" (?=\d)")
RE_P_HINDS = re.compile(r"Hind[sa]?[’']?s?[’']? Precedents,? (?:" + _VOL + r",? )?" + _SEC + r" (?=\d)")


def _vol(v):
    if not v:
        return None
    return int(v) if v.isdigit() else roman(v)


def find_prec_cites(text, work):
    """Section cross-references in the precedents. Returns cites with t = hinds|cannon, n, n2, vol (or None)."""
    cites = []
    taken = [False] * (len(text) + 1)

    def add(s, e, **kw):
        if s >= e or any(taken[s:e]):
            return
        for i in range(s, e):
            taken[i] = True
        kw["s"], kw["e"] = s, e
        cites.append(kw)

    def emit(start, items, w, vol):
        first = True
        for (s, e, n, n2) in items:
            if "." in n:
                continue
            add(start if first else s, e, t=w, n=n, n2=n2, vol=vol)
            first = False

    for m in RE_P_HINDS.finditer(text):
        items, _ = parse_list(text, m.end())
        emit(m.start(), items, "hinds", _vol(m.group(1)))
    for m in RE_P_VOLSEC.finditer(text):
        v = _vol(m.group(1))
        if not v or v > 8:
            continue
        items, _ = parse_list(text, m.end())
        emit(m.start(), items, "hinds" if v <= 5 else "cannon", v)
    for m in RE_P_OF.finditer(text):
        items, end = parse_list(text, m.end())
        if not items:
            continue
        t = RE_P_OFTAIL.match(text, end)
        if not t:
            continue
        if t.group(1):
            emit(m.start(), items, work, None)
        elif t.group(3):
            emit(m.start(), items, "hinds", None)
        else:
            v = _vol(t.group(2))
            if v and v <= 8:
                emit(m.start(), items, "hinds" if v <= 5 else "cannon", v)
    cites.sort(key=lambda c: c["s"])
    return cites


# ------------------------------------------------------------------ references inside Deschler's and the 2017 Precedents
RE_D_HC = re.compile(r"\b([1-8]) (Hinds|Cannon)[’']?s?[’']? Precedents,? §§? ?(?=\d)")
RE_D_NAMED = re.compile(r"(Deschler(?:-Brown(?:-Johnson)?)?(?:[’']s)? Precedents|Precedents \((?:Wickham|Smith)\)),? Chs?\.? (\d+)(?:,? §§? ?(?=\d))?")
RE_D_CH = re.compile(r"\bCh\. (\d+),? §§? ?(?=\d)")
RE_D_CHONLY = re.compile(r"\bCh\. (\d+), (?:supra|infra)\b")
RE_D_SELF = re.compile(r"§§? ?(?=\d)")


def find_desch_cites(text, fam, ch):
    """Cites with t = hinds|cannon (vol, n) or t = deschler|precedents (ch, n)."""
    cites = []
    taken = [False] * (len(text) + 1)

    def add(s, e, **kw):
        if s >= e or any(taken[s:e]):
            return
        for i in range(s, e):
            taken[i] = True
        kw["s"], kw["e"] = s, e
        cites.append(kw)

    def emit(start, items, **kw):
        first = True
        for (s, e, n, n2) in items:
            add(start if first else s, e, n=n, n2=n2, **kw)
            first = False

    for m in RE_D_HC.finditer(text):
        items, _ = parse_list(text, m.end())
        emit(m.start(), [it for it in items if "." not in it[2]], t=m.group(2).lower(), vol=int(m.group(1)))
    for m in RE_D_NAMED.finditer(text):
        f2 = "precedents" if m.group(1).startswith("Precedents") else "deschler"
        if text[m.end() - 1:m.end()] in ("§", " ") and re.match(r"\d", text[m.end():m.end() + 1] or "") and "§" in m.group(0):
            items, _ = parse_list(text, m.end())
            if items:
                emit(m.start(), items, t=f2, ch=m.group(2))
                continue
        add(m.start(), m.end(), t=f2, ch=m.group(2), n=None, n2=None)
    for m in RE_D_CH.finditer(text):
        items, _ = parse_list(text, m.end())
        emit(m.start(), items, t=fam, ch=m.group(1))
    for m in RE_D_CHONLY.finditer(text):
        add(m.start(), m.start() + len("Ch. " + m.group(1)), t=fam, ch=m.group(1), n=None, n2=None)
    for m in RE_D_SELF.finditer(text):
        if m.end() < len(taken) and taken[m.end()]:
            continue
        items, end = parse_list(text, m.end())
        if not items or not RE_CHAIN.match(text, end):
            continue
        emit(m.start(), items, t=fam, ch=str(ch))
    cites.sort(key=lambda c: c["s"])
    return cites
