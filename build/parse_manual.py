"""Parse the House Rules and Manual (119th Congress) PDF into a flat block stream with section anchors."""
import json, os, re, sys
import pymupdf as fitz
from pdfblocks import page_lines, merge_baselines, Block

SRC = "../src_raw/hman/HMAN-119/pdf/HMAN-119.pdf"
OUT = "data"
os.makedirs(OUT, exist_ok=True)
doc = fitz.open(SRC)
L, R, CUT = 166.0, 445.0, 72.0


def cls_of(size):
    if size >= 11.0:
        return "T"
    if size >= 9.5:
        return "S"
    return "N"


def is_caps(t):
    t = t.strip()
    return t.upper() == t and sum(ch.isalpha() for ch in t) >= 2


blocks = []
cur = None
prev = None  # previous body line (dict with xe, x1, cls)
started = False
n_notes = 0


def close():
    global cur
    if cur is not None:
        blocks.append(cur.finish())
    cur = None


stop = False
pagehead = {}
for pn in range(len(doc)):
    if stop:
        break
    page = doc[pn]
    raw, _ = page_lines(page)
    label = None
    head = []
    body = []
    notes = []
    for l in raw:
        if l["y0"] > 638:
            m = re.match(r"\[(\w+)\]", l["raw"].strip())
            if m:
                label = m.group(1)
            continue
        if l["y1"] < 163:
            head.append(l["raw"].strip())
            continue
        if "Bold" in l["font"] and abs(l["size"] - 5.7) < 0.25:
            notes.append(l)
            continue
        body.append(l)
    if not started:
        if label == "1":
            started = True
        else:
            continue
    for h in head:
        if h.startswith("[") and h.endswith("]") and label:
            pagehead[label] = h.strip("[]")
    if label is None:
        # divider / blank pages keep the running number
        label = str(int(blocks[-1].page) + 1) if blocks and str(blocks[-1].page).isdigit() else "?"
    # ---- sidenotes -> groups
    notes.sort(key=lambda l: l["y0"])
    groups = []
    for l in notes:
        t = l["raw"].strip()
        if groups and not t.startswith("§") and l["y0"] - groups[-1]["y1"] < 6:
            groups[-1]["b"].add_line(l)
            groups[-1]["y1"] = l["y1"]
        else:
            b = Block("note", label)
            b.add_line(l)
            groups.append({"b": b, "y0": l["y0"], "y1": l["y1"]})
    for g in groups:
        g["text"] = g["b"].finish().text
    rows = merge_baselines(body)
    # flag cut-in lines and attach sidenotes to their line
    for r in rows:
        yc = (r["y0"] + r["y1"]) / 2
        r["cut"] = False
        for g in groups:
            if g["y0"] - 9 <= yc <= g["y1"] + 9 and r["x0"] >= L + CUT - 3:
                r["cut"] = True
    for a_, b_ in zip(rows, rows[1:]):
        if a_["cut"] and not b_["cut"] and b_["x0"] >= L + CUT - 3 and b_["size"] == a_["size"] and b_["y0"] - a_["y0"] < a_["size"] * 1.35 and abs(a_["x0"] - b_["x0"]) < 3:
            b_["cut"] = True
    for r in rows:
        r["xe"] = r["x0"] - (CUT if r["cut"] else 0)
    for g in groups:
        best = None
        for r in rows:
            ov = min(r["y1"], g["y1"] + 2) - max(r["y0"], g["y0"] - 2)
            if ov > 0 and (best is None or r["y0"] < best["y0"]):
                best = r
        if best is None and rows:
            best = min(rows, key=lambda r: abs((r["y0"] + r["y1"]) / 2 - (g["y0"] + g["y1"]) / 2))
        if best is not None:
            best.setdefault("secs", []).append(g["text"])
            n_notes += 1
    for r in rows:
        txt = r["raw"].strip()
        size = r["size"]
        font = r["font"]
        bold = "Bold" in font
        xc = (r["x0"] + r["x1"]) / 2
        centered = (not r["cut"]) and abs(xc - (L + R) / 2) < 9 and r["x0"] > 188 and r["x1"] < 426
        stars = re.fullmatch(r"(\*\s*){3,}", txt) is not None
        kind = None
        if stars:
            kind = "stars"
        elif "BoldIta" in font and size >= 11:
            kind = "cap"
        elif bold and abs(size - 8.0) < 0.3 and r["x0"] < 170 and is_caps(txt[:12]):
            kind = "cap"
        elif size in (9.4, 7.8, 6.2) and is_caps(txt):
            kind = "h"
        elif size >= 11 and is_caps(txt) and any(st == "sc" for _, st in r["runs"]) and sum(ch.isalpha() for ch in txt) >= 4:
            kind = "h"
        elif centered and (is_caps(txt) or bold or (r["x1"] - r["x0"] < 200 and size >= 11 and is_caps(txt[:4]))):
            kind = "h"
        if kind in ("h", "cap", "stars"):
            if kind == "h" and bold and txt == "INDEX":
                stop = True
                break
            if kind == "h" and cur is not None and cur.kind == "h" and bool(cur.meta.get("bd")) == bool(bold) and r["y0"] - cur.meta.get("_y", -99) < 16.5 and cur.page == label and "secs" not in r and not re.match(r"(RULE [IVXL]+$|ARTICLE|AMENDMENT [IVXL]+)", cur.text.strip()):
                cur.add_line(r)
                cur.meta["_y"] = r["y0"]
            elif kind == "cap" and cur is not None and cur.kind == "cap" and r["y0"] - cur.meta.get("_y", -99) < size * 1.5 and cur.page == label:
                cur.add_line(r)
                cur.meta["_y"] = r["y0"]
            else:
                close()
                cur = Block(kind, label, size)
                cur.meta["_y"] = r["y0"]
                cur.meta["sz"] = size
                if bold:
                    cur.meta["bd"] = 1
                if kind == "stars":
                    cur.runs = [("* * * * *", "")]
                else:
                    cur.add_line(r)
            if "secs" in r:
                cur.meta.setdefault("secs", []).extend(r["secs"])
            prev = None
            continue
        c = cls_of(size)
        if "Times-Ital" in font and size < 6.5:
            c = "F"
        new = False
        if cur is None or cur.kind != "p" or cur.meta.get("c") != c or prev is None:
            new = True
        elif r["xe"] >= prev["xe"] + 4:
            new = True
        elif prev["x1"] < R - 12 and not r["cut"]:
            new = True
        elif prev["x1"] < R - 12 and r["cut"] and prev["cut"]:
            new = True
        if new:
            close()
            cur = Block("p", label, size)
            cur.meta["c"] = c
            ind = round((r["xe"] - L) / 10)
            # first-line indent is one step deeper than the body of the paragraph
            cur.meta["_x"] = r["xe"]
        elif "ind" not in cur.meta:
            # second line fixes the block's left edge (hanging level for statute text)
            lvl = round((r["xe"] - L) / 10)
            if lvl > 0:
                cur.meta["ind"] = min(lvl, 6)
            else:
                cur.meta["ind"] = 0
        cur.add_line(r)
        if "secs" in r:
            cur.meta.setdefault("secs", []).extend(r["secs"])
        prev = r
    # keep paragraph open across pages; headings end at page end
    if cur is not None and cur.kind != "p":
        close()
        prev = None

close()
out = []
for b in blocks:
    b.meta.pop("_y", None)
    x = b.meta.pop("_x", None)
    if b.kind == "p" and "ind" not in b.meta and x is not None:
        # single-line paragraph: level from its first-line indent
        b.meta["ind"] = max(0, min(6, round((x - L) / 10) - 1))
    if b.meta.get("ind") == 0:
        b.meta.pop("ind")
    j = b.to_json()
    if "secs" in j:
        ss = []
        for s in j.pop("secs"):
            m = re.match(r"§\s*(\d+[a-z]?)\.?\s*(.*)$", s)
            if m:
                ss.append([m.group(1), m.group(2).strip()])
            else:
                ss.append(["", s])
        j["secs"] = ss
    out.append(j)
json.dump({"work": "manual", "pagehead": pagehead, "blocks": out}, open(OUT + "/manual_flat.json", "w"), ensure_ascii=False)
print("blocks", len(out), "notes", n_notes, file=sys.stderr)
