"""Parse House Practice (2024) PDF into chapters -> blocks. Output: data/hp.json + figure PNGs."""
import json, os, re, sys
import pymupdf as fitz
from pdfblocks import page_lines, merge_baselines, Block

SRC = "../src_raw/GPO-HPRACTICE-118.pdf"
OUT = "data"
os.makedirs(OUT + "/fig", exist_ok=True)
doc = fitz.open(SRC)
toc = [(t.strip(), p - 1) for _, t, p in doc.get_toc()]
chap_toc = [(t, p) for t, p in toc if t.startswith("Chapter")]
index_start = [p for t, p in toc if t == "Index"][0]

STD10 = (76, 86, 81, 71, 93, 107, 111)


def near(x, vals, tol=1.6):
    return any(abs(x - v) <= tol for v in (vals if isinstance(vals, (tuple, list)) else (vals,)))


def is_bold(l):
    return "Bold" in l["font"]


def all_caps(l):
    t = l["raw"].strip()
    return t.upper() == t and sum(ch.isalpha() for ch in t) >= 4


def merge_frags(fr):
    """Merge same-baseline fragments (sorted by x) into one line dict."""
    fr = sorted(fr, key=lambda f: f["x0"])
    runs = []
    for i, f in enumerate(fr):
        if i and not (runs and runs[-1][0].endswith(" ")):
            runs.append((" ", ""))
        runs.extend(f["runs"])
    d = dict(fr[0])
    d["runs"] = runs
    d["raw"] = "".join(t for t, _ in runs)
    d["x1"] = max(f["x1"] for f in fr)
    return d


def build_table(frags):
    if not frags:
        return None
    body = [f for f in frags if not f["hdr"]] or frags
    from collections import Counter
    cnt = Counter(round(f["x0"]) for f in body)
    nlines = len(set(round(f["gy"]) for f in body))
    anchors = sorted(x for x, n in cnt.items() if n >= max(2, 0.08 * nlines)) or sorted(cnt)
    clusters = []
    for x in anchors:
        if clusters and x - clusters[-1][-1] <= 28:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    weight = lambda c: sum(cnt[x] for x in c)
    strong = clusters
    hdrs = [f for f in frags if f["hdr"]]
    if hdrs:
        hy = min(f["gy"] for f in hdrs)
        hx = sorted((f["x0"] + f["x1"]) / 2 for f in hdrs if f["gy"] - hy < 40)
        k = 1 + sum(1 for a_, b_ in zip(hx, hx[1:]) if b_ - a_ > 45)
        if k >= 2 and len(strong) != k:
            allc = []
            for x in sorted(cnt):
                if allc and x - allc[-1][-1] <= 28 and len(clusters) >= k:
                    allc[-1].append(x)
                else:
                    allc.append([x])
            pool = clusters if len(clusters) >= k else [[x] for x in sorted(cnt)]
            strong = sorted(sorted(pool, key=weight, reverse=True)[:k], key=lambda c: c[0])
    colstart = [c[0] for c in strong]

    def col_of(f):
        x = round(f["x0"])
        best = 0
        for i, c in enumerate(colstart):
            if x >= c - 3:
                best = i
        return best

    def col_of_hdr(f):
        xc = (f["x0"] + f["x1"]) / 2
        best = 0
        for i, c in enumerate(colstart):
            if xc >= c:
                best = i
        return best

    frags = sorted(frags, key=lambda f: (f["gy"], f["x0"]))
    rows = []
    cur_y = None
    for f in frags:
        if cur_y is None or f["gy"] - cur_y > 14.2 or (rows and rows[-1]["hdr"] != f["hdr"]):
            rows.append({"hdr": f["hdr"], "cells": [[] for _ in colstart], "page": f["page"]})
        rows[-1]["cells"][col_of_hdr(f) if f["hdr"] else col_of(f)].append(f)
        if cur_y is None or f["gy"] - cur_y > 3:
            cur_y = f["gy"]
    out = []
    for r in rows:
        cells = []
        for cf in r["cells"]:
            # merge fragments per baseline
            lines = []
            for f in cf:
                if lines and abs(lines[-1][0]["gy"] - f["gy"]) <= 3:
                    lines[-1].append(f)
                else:
                    lines.append([f])
            lines = [merge_frags(g) for g in lines]
            minx = min((g["x0"] for g in lines if not is_bold(g)), default=0)
            hanging = any(g["x0"] > minx + 4 for g in lines if not is_bold(g))
            parts = []
            blk = None
            prev = None
            for f in lines:
                brk = False
                if prev is not None and not r["hdr"]:
                    if is_bold(prev) != is_bold(f):
                        brk = True
                    elif f["x0"] < prev["x0"] - 4:
                        brk = True
                    elif hanging and abs(f["x0"] - minx) <= 2:
                        brk = True
                if blk is None or brk:
                    blk = Block("cell", f["page"])
                    parts.append(blk)
                blk.add_line(f)
                prev = f
            runs_all = []
            for i, b in enumerate(parts):
                b.finish()
                rr = [[t, s] for t, s in b.runs]
                if rr:
                    rr[-1][0] = re.sub(r"(\s*\.){3,}\s*$", "", rr[-1][0])
                if i:
                    runs_all.append(["\n", ""])
                runs_all.extend(rr)
            cells.append(runs_all)
        out.append({"h": 1 if r["hdr"] else 0, "c": cells})
    seen_hdr = None
    cleaned = []
    for r in out:
        if r["h"]:
            key = json.dumps(r["c"])
            if seen_hdr == key:
                continue
            if seen_hdr is None:
                seen_hdr = key
        cleaned.append(r)
    return cleaned


chapters = []
figcount = 0

for ci, (ctitle, cstart) in enumerate(chap_toc):
    cend = chap_toc[ci + 1][1] if ci + 1 < len(chap_toc) else index_start
    m = re.match(r"Chapter (\d+)\.\s*(.*)", ctitle)
    cnum, cname = int(m.group(1)), m.group(2).strip()
    blocks = []
    cur = None  # open text block
    table = None  # open table fragments
    in_outline = True
    pend_part = []
    in_refs = False
    title_seen = False

    def close():
        global cur
        if cur is not None:
            blocks.append(cur.finish())
        cur = None

    def close_table():
        global table, cur
        if table:
            rows = build_table(table)
            if rows and (len(rows) >= 3 or any(r["h"] for r in rows)):
                b = Block("table", table[0]["page"])
                b.meta["rows"] = rows
                blocks.append(b)
            elif rows:
                # not really a table (a justified line with wide gaps): keep as ordinary small text
                lines = {}
                for g in table:
                    lines.setdefault(round(g["gy"]), []).append(g)
                b = Block("form", table[0]["page"])
                for k in sorted(lines):
                    b.add_line(merge_frags(lines[k]))
                if blocks and blocks[-1].kind == "form":
                    prevb = blocks[-1]
                    prevb.runs = [(t, s_) for t, s_ in prevb.runs] + [(" ", "")] + b.finish().runs
                else:
                    blocks.append(b.finish())
        table = None

    for pn in range(cstart, cend):
        page = doc[pn]
        raw, rotated = page_lines(page)
        label = None
        body = []
        for l in raw:
            if l["y0"] > 588:
                t = l["raw"].strip()
                if re.fullmatch(r"[0-9ivxlc]+", t):
                    label = t
                continue
            if l["y0"] < 50:
                continue
            body.append(l)
        label = label or str(pn)
        # figures: odd-sized chart text or rotated text
        figl = [l for l in body if l["size"] in (9.6, 9.9, 8.9, 9.8)]
        if figl or rotated:
            ys = [l["y0"] for l in figl] + [r[1] for r in rotated]
            ye = [l["y1"] for l in figl] + [r[3] for r in rotated]
            y0, y1 = min(ys), max(ye)
            for dr in page.get_drawings():
                r = dr["rect"]
                if r.y1 > y0 - 60 and r.y0 < y1 + 60 and r.height < 400:
                    y0, y1 = min(y0, r.y0), max(y1, r.y1)
            others = [l for l in body if l not in figl]
            above = [l["y1"] for l in others if l["y1"] <= y0 + 2]
            below = [l["y0"] for l in others if l["y0"] >= y1 - 2]
            top = (max(above) if above else 50) + 2
            bot = (min(below) if below else 588) - 2
            figcount += 1
            name = f"fig/hp-{cnum}-{figcount}.png"
            pix = page.get_pixmap(matrix=fitz.Matrix(2.2, 2.2), clip=fitz.Rect(40, top, 412, bot))
            pix.save(f"{OUT}/{name}")
            body = [l for l in others if not (top <= l["y0"] <= bot)]
            figblock = Block("fig", label)
            figblock.meta["src"] = name
            figblock.meta["y"] = top
        else:
            figblock = None
        rows = merge_baselines(body)
        fig_done = False
        for row in rows:
            rfr = row["frags"]
            rfr = [g for g in rfr if not g["runs"][0][0].startswith("•")] or rfr
            multi = "\t" in row["raw"].replace("• \t", "").replace("•\t", "")
            f = dict(row)
            if row["raw"].lstrip().startswith("•"):
                # drop the bullet marker, keep the text fragment geometry
                f = dict(merge_frags(rfr)) if rfr else f
                multi = False
            if figblock is not None and not fig_done and f["y0"] > figblock.meta["y"]:
                close(); close_table()
                figblock.meta.pop("y")
                blocks.append(figblock)
                fig_done = True
            size, x0, bold = f["size"], f["x0"], is_bold(f)
            txt = f["raw"].strip()
            # ---- chapter title / bullet markers
            if size == 18.0 or f["raw"].strip() in ("•", ""):
                continue
            # ---- outline at chapter head
            if size == 12.0 and not bold:
                pend_part.clear()
                continue  # chapter outline / roman display line
            if in_outline:
                if bold and size == 10.0 and txt.startswith("Research References"):
                    in_refs = True
                    close()
                    b = Block("refhead", label); b.add_line(f); blocks.append(b.finish())
                    continue
                if in_refs and size == 10.0:
                    if near(x0, 93) or cur is None:
                        close(); cur = Block("ref", label)
                    cur.add_line(f)
                    continue
                if bold and size == 13.0:
                    pend_part.append((f, label))
                    continue
                if (bold and size == 12.0) or size == 11.0:
                    in_outline = False; in_refs = False
                    close()
                    pb = None
                    for g, lab in pend_part:
                        if pb is not None and lab == pb.page and g["y0"] - pb.meta["y"] < 17:
                            pb.add_line(g)
                        else:
                            if pb is not None:
                                pb.meta.pop("y"); blocks.append(pb.finish())
                            pb = Block("part", lab); pb.add_line(g)
                        pb.meta["y"] = g["y0"]
                    if pb is not None:
                        pb.meta.pop("y"); blocks.append(pb.finish())
                    pend_part.clear()
                else:
                    continue
            # ---- table detection
            tableish = False
            caps_hdr = size >= 9.0 and not bold and all_caps(f) and not near(x0, (51, 71)) and size <= 11.0
            if size <= 10.0:
                if multi:
                    tableish = True
                elif table is not None:
                    tableish = not near(x0, (76, 81, 86, 93, 111))
                elif size == 9.0:
                    tableish = True
                elif not near(x0, STD10) and not near(x0, 61):
                    tableish = True
            elif size == 11.0 and caps_hdr and (multi or table is not None or f["x1"] < 300):
                tableish = True
            if bold and "—Continued" in txt:
                continue  # continued-table caption
            if tableish:
                close()
                if table is None:
                    table = []
                hdr = bool((multi and all("Bold" in g["font"] for g in rfr)) or size == 9.0 or caps_hdr)
                for g in rfr:
                    g = dict(g)
                    g["gy"] = pn * 1000 + (row["y0"] + row["y1"]) / 2
                    g["page"] = label
                    g["hdr"] = hdr
                    table.append(g)
                continue
            if table is not None:
                close_table()
            # ---- headings
            if bold and size == 13.0:
                if cur is not None and cur.kind == "part" and cur.page == label:
                    cur.add_line(f)
                else:
                    close(); cur = Block("part", label); cur.add_line(f)
                continue
            if bold and size == 12.0:
                if txt.startswith("§") :
                    close(); cur = Block("sec", label); cur.add_line(f)
                elif cur is not None and cur.kind in ("sec", "cap"):
                    cur.add_line(f)
                else:
                    close(); cur = Block("cap", label); cur.add_line(f)
                continue
            if bold and size == 11.0:
                kind = "sub" if x0 < 56 else "cap"
                if cur is not None and cur.kind == kind and cur.last_raw is not None and not near(x0, 51):
                    cur.add_line(f)
                elif cur is not None and cur.kind == "sub" and near(x0, 62, 2.5):
                    cur.add_line(f)
                else:
                    close(); cur = Block(kind, label); cur.add_line(f)
                continue
            if bold and size == 10.0:
                close(); cur = Block("sub", label); cur.add_line(f); close()
                continue
            # ---- body 11pt
            if size == 11.0 or (size == 8.7 and cur is not None and cur.kind == "p"):
                if x0 >= 66 or cur is None or cur.kind != "p":
                    close(); cur = Block("p", label)
                    if x0 < 66:
                        cur.meta["cont"] = 1
                cur.add_line(f)
                continue
            # ---- small 10pt blocks
            if size == 10.0:
                if near(x0, 76):
                    close(); cur = Block("item", label); cur.add_line(f); continue
                if near(x0, 86) and cur is not None and cur.kind == "item":
                    cur.add_line(f); continue
                if near(x0, 81):
                    close(); cur = Block("form", label); cur.add_line(f); continue
                if near(x0, 111):
                    if cur is not None and cur.kind == "note" and not txt.startswith("Note"):
                        cur.add_line(f)
                    else:
                        close(); cur = Block("note", label); cur.add_line(f)
                    continue
                if near(x0, 71) or near(x0, 73):
                    if cur is not None and cur.kind in ("form", "note"):
                        cur.add_line(f)
                    else:
                        close(); cur = Block("form", label); cur.add_line(f)
                    continue
                if cur is not None and cur.kind in ("form", "note", "item", "small"):
                    cur.add_line(f)
                else:
                    close(); cur = Block("small", label); cur.add_line(f)
                continue
            # anything else
            if cur is not None and cur.kind == "small":
                cur.add_line(f)
            else:
                close(); cur = Block("small", label); cur.add_line(f)
        if figblock is not None and not fig_done:
            close(); close_table(); figblock.meta.pop("y"); blocks.append(figblock)
        if cur is not None and cur.kind not in ("p", "item", "form", "note"):
            close()
    close(); close_table()
    for b in blocks:
        b.meta.pop("open", None)
    # section metadata
    out_blocks = []
    for b in blocks:
        j = b.to_json()
        if b.kind == "sec":
            mm = re.match(r"§\s*(\d+[a-z]?)\.\s*(.*)", b.text)
            if mm:
                j["n"] = mm.group(1); j["t"] = mm.group(2).strip()
        out_blocks.append(j)
    chapters.append({"n": cnum, "title": cname, "blocks": out_blocks})
    print(cnum, cname, len(out_blocks), sum(1 for b in out_blocks if b["k"] == "sec"), file=sys.stderr)

json.dump({"work": "hp", "title": "House Practice", "edition": "Fifth edition, 2024 (118th Congress)", "chapters": chapters}, open(OUT + "/hp.json", "w"), ensure_ascii=False)
print("figures", figcount)
