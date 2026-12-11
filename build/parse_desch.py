"""Parse Deschler's / Deschler-Brown(-Johnson) Precedents (vols 1-18) and Precedents of the House (2017 series)
into units of one section each. Output data/prec2.json.

Layouts handled: two-column typeset (vols 1-15), OCR scan (vol 16), single column (vols 17-18 and the 2017 series)."""
import json, re, sys, glob, collections, statistics
import pymupdf as fitz
from pdfblocks import page_lines, merge_baselines, Block

FILES = [("deschler", v, f"../src_raw/prec/deschler-{v}.pdf") for v in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10-11", "12-13", "14", "15", "16", "17", "18")] + \
        [("precedents", v, f"../src_raw/prec/precedents-{v}.pdf") for v in ("1", "2", "3")]
OCR_VOLS = {("deschler", "16")}
RE_HEAD = re.compile(r"Ch\.?\s*(\d+)\s*(?:§+\s*([\d.]+))?")
RE_SUB = re.compile(r"§\s*(\d+)\.(\d+)[\s.—–-]")
RE_SEC = re.compile(r"§\s*(\d+)\.\s+(?=\S)")
RE_FN = re.compile(r"(\d{1,3})\.?\s")

units = []          # one per (family, chapter, section)
chtitles = collections.defaultdict(collections.Counter)
stats = collections.Counter()


def bold_share(row):
    tot = b = 0
    for f in row["frags"]:
        for t, st in f["runs"]:
            n = len(t.strip())
            tot += n
            if "b" in st:
                b += n
    return b / tot if tot else 0


def ocr_bold(row):
    t = row["raw"].strip()
    return bold_share(row) >= 0.6 or (row["size"] >= 13.4 and bool(RE_SUB.match(t) or RE_SEC.match(t)))


def first_bold(row):
    return "b" in row["frags"][0]["runs"][0][1] or "Bold" in row["frags"][0]["font"]


for fam, vol, path in FILES:
    doc = fitz.open(path)
    ocr = (fam, vol) in OCR_VOLS
    # ---- pass 1: running heads -> chapter per page
    pages = []
    heads = []
    for pn in range(len(doc)):
        raw, _ = page_lines(doc[pn])
        raw = [l for l in raw if "Arial" not in l["font"] and "Helvetica" not in l["font"] and l["raw"].strip()]
        top = sorted(raw, key=lambda l: l["y0"])[:8]
        hd = None
        for l in top:
            m = RE_HEAD.search(l["raw"])
            if m and l["y0"] < 160 and len(l["raw"].strip()) < 24:
                hs = m.group(2)
                hd = (int(m.group(1)), l["y1"], int(hs.split(".")[0]) if hs and hs.split(".")[0].isdigit() else None)
                break
        pages.append(raw)
        heads.append(hd)
    # smooth chapters: accept a chapter number when it is the running value or the next one seen twice nearby
    known = [h[0] if h else None for h in heads]
    cur = None
    chap_of = [None] * len(known)
    for i, c in enumerate(known):
        if c is None:
            continue
        if cur is None or c == cur:
            cur = c
        elif c > cur and c <= cur + 2 and sum(1 for x in known[i:i + 8] if x == c) >= min(3, sum(1 for x in known[i:i + 8] if x is not None)):
            cur = c
        elif cur is None:
            cur = c
        chap_of[i] = cur
    unit = None
    blk = None
    prev = None
    pending_fn = []
    cur_ch = None
    cur_sec = 0
    last_sub = 0
    head_sec = None

    def close():
        global blk
        if blk is not None and unit is not None:
            unit["blocks"].append(blk.finish())
        blk = None
        if pending_fn and unit is not None:
            unit["blocks"].extend(pending_fn)
            pending_fn.clear()

    def new_unit(ch, sec, title, label):
        global unit, last_sub
        close()
        unit = {"fam": fam, "vol": vol, "ch": ch, "sec": sec, "title": title, "ocr": ocr, "p0": label, "p1": label, "blocks": []}
        units.append(unit)
        last_sub = 0

    for pn in range(len(doc)):
        ch = chap_of[pn]
        if heads[pn] is None:
            # a page without a running head may open a chapter or a division: keep it from its first section heading
            nxt = next((chap_of[k] for k in range(pn + 1, min(pn + 6, len(doc))) if chap_of[k] is not None), None)
            cand = []
            for l in pages[pn]:
                m = RE_SEC.match(l["raw"].strip())
                isb = (l["size"] >= 13.4 or any("b" in st for _, st in l["runs"])) if ocr else ("Bold" in l["font"] and "Ital" not in l["font"])
                if m and isb and not RE_SUB.match(l["raw"].strip()) and l["size"] >= 11.5:
                    cand.append((l["y0"], int(m.group(1)), l))
            if nxt is None or not cand:
                continue
            y, n, hl = min(cand, key=lambda c: c[0])
            if not ((nxt != cur_ch and n <= 2) or (nxt == cur_ch and cur_sec < n <= cur_sec + 2)):
                continue
            above = [l for l in pages[pn] if y - 45 < l["y0"] < y - 2 and "Bold" in l["font"] and l["size"] < 13 and "Ital" not in l["font"]]
            heads[pn] = (nxt, (min(a["y0"] for a in above) if above else y) - 1.5, n)
            chap_of[pn] = ch = nxt
        if ch is None:
            continue
        hy = heads[pn][1]
        if heads[pn][2] is not None:
            head_sec = heads[pn][2]
        elif not ocr or ch != cur_ch:
            if ch != cur_ch:
                head_sec = None
            continue  # outline / index pages carry no section in the running head
        raw = pages[pn]
        # chapter title from the running head
        for l in raw:
            if l["y1"] <= hy + 3:
                t = l["raw"].strip()
                if t and l["y0"] < 140 and not RE_HEAD.search(t) and "PRECEDENTS" not in t.upper() and len(t) > 3 and not t.isdigit():
                    chtitles[(fam, ch)][t] += 1
        body = [l for l in raw if l["y1"] > hy + 3]
        if not body:
            continue
        # page number: lowest line that is only digits
        low = max(body, key=lambda l: l["y0"])
        label = None
        if re.fullmatch(r"\d{1,5}", low["raw"].strip()) and low["y0"] > 600:
            label = low["raw"].strip()
            body.remove(low)
        if label is None:
            label = str(int(unit["p1"]) + 1) if unit and str(unit["p1"]).isdigit() else "?"
        if ch != cur_ch:
            close()
            cur_ch = ch
            cur_sec = 0
            unit = None
            prev = None
        # columns
        left = [l for l in body if (l["x0"] + l["x1"]) / 2 < 306 and l["x1"] < 330]
        right = [l for l in body if l["x0"] > 300]
        two = len(left) >= 0.25 * len(body) and len(right) >= 0.25 * len(body)
        cols = [left, [l for l in body if l not in left]] if two else [body]
        for col in cols:
            rows = merge_baselines(col)
            if not rows:
                continue
            xs = sorted(r["x0"] for r in rows)
            colx = xs[max(0, len(xs) // 12)]
            colr = max(r["x1"] for r in rows)
            # footnote zone
            fn_start = len(rows)
            for i in range(1, len(rows)):
                r = rows[i]
                gap = r["y0"] - rows[i - 1]["y1"]
                if gap > 5.5 and RE_FN.match(r["raw"].lstrip()) and (ocr or first_bold(r)) and (r["size"] < 11 or ocr):
                    if ocr and (r["y0"] < 380 or gap < 9):
                        continue
                    if all(q["size"] < 11.2 or ocr for q in rows[i:]):
                        fn_start = i
                        break
            fnb = None
            page_fn = []
            for r in rows[fn_start:]:
                if (RE_FN.match(r["raw"].lstrip()) and (ocr or first_bold(r))) or fnb is None:
                    if fnb is not None:
                        page_fn.append(fnb.finish())
                    fnb = Block("fn", label)
                fnb.add_line(r)
            if fnb is not None:
                page_fn.append(fnb.finish())
            for r in rows[:fn_start]:
                txt = r["raw"].strip()
                if not txt or (len(txt) <= 2 and not txt.isalnum()):
                    continue
                size = r["size"]
                bold = (ocr_bold(r) or (blk is not None and blk.kind in ("hn", "sec") and size >= 13.3 and prev is not None and prev["gapr"] < 16)) if ocr else first_bold(r)
                bi = "BoldIta" in r["frags"][0]["font"] or "oldItalic" in r["frags"][0]["font"]
                r["xe"] = r["x0"] - colx
                r["gapr"] = colr - r["x1"]
                msec = RE_SEC.match(txt)
                msub = RE_SUB.match(txt)
                # ---- section heading
                near = head_sec is None or abs(int(msec.group(1)) - head_sec) <= 6 if msec else True
                if msec and not msub and bold and not bi and near:
                    n = int(msec.group(1))
                    if n > cur_sec:
                        cur_sec = n
                        new_unit(ch, n, txt[msec.end():].strip(), label)
                        blk = Block("sec", label)
                        blk.add_line(r)
                        prev = r
                        stats["sec"] += 1
                        continue
                if unit is None:
                    new_unit(ch, 0, "Introduction", label)
                unit["p1"] = label
                # ---- headnote (numbered subsection)
                if msub and bold and not bi:
                    n, m = int(msub.group(1)), int(msub.group(2))
                    ok = (n == cur_sec and m > last_sub) or (n > cur_sec and m <= 2 and (head_sec is None or abs(n - head_sec) <= 6))
                    if ok:
                        if n != cur_sec:
                            cur_sec = n
                            new_unit(ch, n, "", label)
                        close()
                        blk = Block("hn", label)
                        blk.meta["sub"] = f"{n}.{m}"
                        last_sub = m
                        blk.add_line(r)
                        prev = r
                        stats["sub"] += 1
                        continue
                if blk is not None and blk.kind == "sec" and bold and not bi:
                    blk.add_line(r)
                    unit["title"] = (unit["title"] + " " + txt).strip()
                    prev = r
                    continue
                if bi or (bold and r["size"] < 13 and re.match(r"[A-Z]\. [A-Z]", txt) and abs((r["x0"] + r["x1"]) / 2 - 306) < 40 and r["gapr"] > 20):
                    kind = "cap"
                elif bold:
                    kind = "hn"
                elif ocr:
                    kind = "bp" if size >= 11.7 else "q"
                else:
                    kind = "bp" if size >= 11 else ("q" if size >= 8.5 else "q2")
                new = False
                if blk is None or blk.kind != kind or prev is None:
                    new = True
                elif kind in ("hn", "cap"):
                    new = False
                elif r["xe"] >= prev["xe"] + 4 and prev["xe"] < 30:
                    new = True
                elif prev["gapr"] > 16:
                    new = True
                if new:
                    close()
                    blk = Block(kind, label, size)
                blk.add_line(r)
                prev = r
            pending_fn.extend(page_fn)
            # a paragraph may continue in the next column: mark the column end as "not short"
            if prev is not None:
                prev = dict(prev)
    close()
    print(fam, vol, "units so far", len(units), dict(stats), file=sys.stderr)

out = []
for u in units:
    if not u["blocks"]:
        continue
    bl = [b.to_json() for b in u["blocks"]]
    t = chtitles[(u["fam"], u["ch"])].most_common(1)
    sb = next((b for b in u["blocks"] if b.kind == "sec"), None)
    title = re.sub(r"^§\s*\d+\.\s*", "", sb.text if sb is not None else u["title"]).strip()
    title = re.sub(r"\s+", " ", title)
    out.append({"fam": u["fam"], "vol": u["vol"], "ch": u["ch"], "sec": u["sec"], "title": title, "chtitle": t[0][0] if t else "", "ocr": u["ocr"], "p": [u["p0"], u["p1"]], "blocks": bl})
json.dump({"units": out}, open("data/prec2.json", "w"), ensure_ascii=False)
print("units", len(out), dict(stats), file=sys.stderr)
