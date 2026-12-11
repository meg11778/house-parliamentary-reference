"""Parse Hinds' (vols 1-5) and Cannon's (vols 6-8) Precedents PDFs into chapters -> blocks. Output data/prec.json"""
import json, re, sys
import pymupdf as fitz
from pdfblocks import page_lines, merge_baselines, Block
from cite import roman

L, R = 111.0, 501.0
VOLS = [("hinds", v, f"../src_raw/prec/hinds-{v}.pdf") for v in range(1, 6)] + [("cannon", v, f"../src_raw/prec/cannon-{v}.pdf") for v in range(6, 9)]


def is_sup_start(row):
    f = row["frags"][0]
    t, s = f["runs"][0]
    return s == "sup" or (f["size"] < 6.5 and t.strip()[:1].isdigit())


chapters = []
repairs = []
for work, vol, path in VOLS:
    doc = fitz.open(path)
    cur = None
    chap = None
    prev = None
    pending_fn = []
    state = "front"  # front | title | outline | body

    def close():
        global cur
        if cur is not None and chap is not None:
            chap["blocks"].append(cur.finish())
        cur = None
        if pending_fn and chap is not None:
            chap["blocks"].extend(pending_fn)
            pending_fn.clear()

    pages = [page_lines(doc[pn])[0] for pn in range(len(doc))]
    labels = []
    for raw in pages:
        lab = None
        for l in raw:
            if l["y1"] < 162 and "Arial" not in l["font"] and re.fullmatch(r"\d+", l["raw"].strip()):
                lab = int(l["raw"].strip())
        labels.append(lab)
    for i in range(len(labels) - 2, -1, -1):
        if labels[i] is None and labels[i + 1] is not None:
            labels[i] = labels[i + 1] - 1
    for i in range(1, len(labels)):
        if labels[i] is None and labels[i - 1] is not None:
            labels[i] = labels[i - 1] + 1
    for pn in range(len(doc)):
        raw = pages[pn]
        label = None
        body = []
        for l in raw:
            if "Arial" in l["font"] or l["y0"] > 700:
                continue
            if l["y1"] < 162:
                t = l["raw"].strip()
                if re.fullmatch(r"\d+", t):
                    label = t
                continue
            body.append(l)
        rows = merge_baselines(body)
        # chapter start?
        for r in rows:
            if r["size"] >= 17.5 and re.match(r"(?i)\s*Chapter\s+[CLXVI]+", r["raw"]):
                close()
                m = re.match(r"(?i)\s*Chapter\s+([CLXVI]+)", r["raw"])
                cn = roman(m.group(1).upper())
                prevc = chapters[-1] if chapters and chapters[-1]["work"] == work else None
                if prevc is not None and cn != prevc["n"] + 1:
                    cn = prevc["n"] + 1  # misprinted numeral
                elif prevc is None:
                    cn = 1 if work == "hinds" else 149
                chap = {"work": work, "vol": vol, "n": cn, "roman": m.group(1), "title": "", "blocks": [], "p0": None}
                chapters.append(chap)
                state = "title"
                prev = None
                break
        if chap is None:
            continue
        label = str(labels[pn]) if labels[pn] is not None and labels[pn] > 0 else "1"
        if chap["p0"] is None:
            chap["p0"] = label
        chap["p1"] = label
        # footnote zone: trailing run of 8pt rows that begins with a superscript-led row
        fn_start = len(rows)
        i = len(rows) - 1
        while i >= 0 and rows[i]["size"] <= 8.2:
            if is_sup_start(rows[i]) and rows[i]["x0"] > L + 8:
                fn_start = i
            i -= 1
        # the zone must be contiguous small rows from fn_start to the end
        if fn_start < len(rows) and any(r["size"] > 8.2 for r in rows[fn_start:]):
            fn_start = len(rows)
        fnb = None
        page_fn = []
        for r in rows[fn_start:]:
            if is_sup_start(r) and r["x0"] > L + 8 or fnb is None:
                if fnb is not None:
                    page_fn.append(fnb.finish())
                fnb = Block("fn", label)
            fnb.add_line(r)
        if fnb is not None:
            page_fn.append(fnb.finish())
        for r in rows[:fn_start]:
            size = r["size"]
            txt = r["raw"].strip()
            bold = "Bold" in r["font"]
            if size >= 17.5:
                continue
            if state in ("title", "outline"):
                if size >= 13:
                    chap["title"] = (chap["title"] + " " + re.sub(r"(?<=[A-Za-z.])\d$", "", txt)).strip()
                    state = "outline"
                    continue
                if size <= 7.5:
                    state = "outline"
                    continue  # chapter outline
                state = "body"
            if size <= 7.5 and bold:
                continue
            kind = "hn" if (bold and size >= 9.5) else ("q" if size <= 8.6 else "p")
            new = False
            if cur is None or cur.kind != kind or prev is None:
                new = True
            elif r["x0"] >= prev["x0"] + 4:
                new = True
            elif prev["x1"] < R - 14:
                new = True
            elif r["x0"] >= L + 12 and prev["x0"] >= L + 12:
                new = True
            if new:
                close()
                cur = Block(kind, label, size)
            cur.add_line(r)
            prev = r
        pending_fn.extend(page_fn)
    close()
    print(work, vol, "chapters so far", len(chapters), file=sys.stderr)

# ---- section numbering (with repair of misprinted numbers)
for work in ("hinds", "cannon"):
    cands = []
    for ch in chapters:
        if ch["work"] != work:
            continue
        for b in ch["blocks"]:
            if b.kind == "hn":
                m = re.match(r"(\d+)([a-z]?)\.(?=[\s\u2014\u2013-]|\d\s|$)", b.text)
                if m:
                    cands.append((ch, b, int(m.group(1)), m.group(2)))
    last = 0
    for i, (ch, b, n, suf) in enumerate(cands):
        exp = last + 1
        nxt = next((c[2] for c in cands[i + 1:i + 2]), None)
        if suf:
            if n == last or n == exp:
                use = n
            else:
                continue
        elif n == exp:
            use = n
        elif nxt == exp + 1:
            use = exp          # misprinted number
        elif exp < n <= exp + 4 and (nxt is None or n < nxt <= n + 4 or nxt == n):
            use = n            # a number was skipped in print
        else:
            continue           # a numbered headnote that is not a section number
        if use != n:
            repairs.append((work, ch["vol"], b.page, n, use))
        b.meta["sec"] = f"{use}{suf}"
        last = use

out = []
for ch in chapters:
    bl = []
    for b in ch["blocks"]:
        j = b.to_json()
        bl.append(j)
    secs = [b["sec"] for b in bl if "sec" in b]
    out.append({"work": ch["work"], "vol": ch["vol"], "n": ch["n"], "roman": ch["roman"], "title": ch["title"], "p": [ch["p0"], ch.get("p1")], "secs": [secs[0], secs[-1]] if secs else None, "nsec": len(secs), "blocks": bl})
json.dump({"chapters": out, "repairs": repairs}, open("data/prec.json", "w"), ensure_ascii=False)
print("chapters", len(out), "sections", sum(c["nsec"] for c in out), "repairs", len(repairs), file=sys.stderr)
