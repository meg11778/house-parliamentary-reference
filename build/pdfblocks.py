"""Shared PDF -> styled lines -> blocks helpers for the House parliamentary sources."""
import re
import pymupdf as fitz

QUOTES = [("‘‘", "“"), ("’’", "”"), ("``", "“"), ("''", "”")]


def span_style(sp, line_size):
    f = sp["font"]
    st = ""
    if "Bold" in f:
        st += "b"
    if "Ital" in f:
        st += "i"
    t = sp["text"]
    if t.strip().isdigit() and sp["size"] < 0.73 * line_size and len(t.strip()) <= 3:
        return "sup"
    if (not st) and sp["size"] < 0.87 * line_size and sp["size"] > 0.6 * line_size and t.strip() and t.upper() == t and any(ch.isalpha() for ch in t):
        st = "sc"
    return st


def line_size(spans):
    """Dominant size: size carrying the most characters, ties -> larger."""
    w = {}
    for sp in spans:
        if sp["font"].startswith("Gpospec") or "Gpospec" in sp["font"]:
            continue
        w[round(sp["size"], 1)] = w.get(round(sp["size"], 1), 0) + len(sp["text"].strip())
    if not w:
        return round(spans[0]["size"], 1)
    # small caps: caps letters are full size, rest is smaller; prefer the largest size that has real weight
    best = max(w.items(), key=lambda kv: (kv[1], kv[0]))[0]
    big = max(w)
    if big > best and w[big] >= 1 and best >= 0.75 * big:
        return big
    return best


def page_lines(page):
    """Return horizontal text lines: dict(x0,y0,x1,y1,size,font,runs=[(text,style)],raw)."""
    out = []
    rotated = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            spans = [s for s in l["spans"] if s["text"] != ""]
            if not spans:
                continue
            if abs(l["dir"][0] - 1) > 0.01:
                rotated.append(l["bbox"])
                continue
            ls = line_size(spans)
            runs = []
            for sp in spans:
                t = sp["text"]
                if "Gpospec" in sp["font"]:
                    if sp["size"] <= 5.5 and t.strip() == "0":
                        t = "• "
                    else:
                        t = t.replace("l", "_")
                    st = ""
                else:
                    st = span_style(sp, ls)
                if runs and runs[-1][1] == st:
                    runs[-1] = (runs[-1][0] + t, st)
                else:
                    runs.append((t, st))
            raw = "".join(t for t, _ in runs)
            if not raw.strip():
                continue
            x0, y0, x1, y1 = l["bbox"]
            out.append(dict(x0=x0, y0=y0, x1=x1, y1=y1, size=ls, font=spans[0]["font"], runs=runs, raw=raw))
    return out, rotated


def merge_baselines(lines, tabgap=14):
    """Group fragments that share a baseline into one line (cells joined with a tab when far apart)."""
    lines = sorted(lines, key=lambda l: ((l["y0"] + l["y1"]) / 2, l["x0"]))
    groups = []
    for l in lines:
        yc = (l["y0"] + l["y1"]) / 2
        if groups:
            g = groups[-1]
            if g["y0"] - 0.5 <= yc <= g["y1"] + 0.5 and abs(yc - g["yc"]) < 4:
                g["m"].append(l)
                if l["y1"] - l["y0"] > g["y1"] - g["y0"]:
                    g["y0"], g["y1"], g["yc"] = l["y0"], l["y1"], yc
                continue
        groups.append({"y0": l["y0"], "y1": l["y1"], "yc": yc, "m": [l]})
    rows = []
    for g in groups:
        ms = sorted(g["m"], key=lambda l: l["x0"])
        runs = []
        raw = ""
        x1 = None
        for l in ms:
            if x1 is not None:
                gap = l["x0"] - x1
                sep = "\t" if gap > tabgap else ("" if raw.endswith(" ") or gap < 1 else " ")
                if sep:
                    runs.append((sep, ""))
                    raw += sep
            runs.extend(l["runs"])
            raw += l["raw"]
            x1 = l["x1"] if x1 is None else max(x1, l["x1"])
        real = [l for l in ms if len(l["raw"].strip()) >= 3 and not l["raw"].lstrip().startswith("\u2022")] or ms
        big = max(real, key=lambda l: (l["size"], len(l["raw"])))
        rows.append(dict(x0=ms[0]["x0"], y0=g["y0"], y1=g["y1"], x1=x1, size=big["size"], font=real[0]["font"], runs=runs, raw=raw, frags=ms))
    return rows


class Block:
    __slots__ = ("kind", "runs", "page", "meta", "last_raw", "x_first", "x_last", "x1_last", "size")

    def __init__(self, kind, page, size=0):
        self.kind = kind
        self.runs = []
        self.page = page
        self.meta = {}
        self.last_raw = None
        self.size = size

    def add_line(self, line):
        """Append a line, repairing end-of-line hyphenation."""
        runs = [(t, s) for t, s in line["runs"]]
        if self.last_raw is not None and self.runs:
            prev = self.last_raw
            nxt = line["raw"].lstrip()
            t, s = self.runs[-1]
            if prev.endswith("-") and len(prev) > 1 and prev[-2].isalpha():
                if nxt[:1].isalpha():
                    self.runs[-1] = (t.rstrip()[:-1], s)  # soft hyphen: drop it
                else:
                    self.runs[-1] = (t.rstrip(), s)
            elif re.search(r"[-–—] ?$", prev):
                self.runs[-1] = (t.rstrip(), s)
            else:
                self.runs[-1] = (t.rstrip() + " ", s)
            # strip leading space of the new line
            if runs:
                runs[0] = (runs[0][0].lstrip(), runs[0][1])
        for t, s in runs:
            if not t:
                continue
            if self.runs and self.runs[-1][1] == s:
                self.runs[-1] = (self.runs[-1][0] + t, s)
            else:
                self.runs.append((t, s))
        self.last_raw = line["raw"].rstrip(" ") if not re.search(r"[-–] $", line["raw"]) else line["raw"]
        self.x_last = line["x0"]
        self.x1_last = line["x1"]

    def finish(self):
        runs = []
        for t, s in self.runs:
            for a, b in QUOTES:
                t = t.replace(a, b)
            t = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", t)
            t = re.sub(r"\s+", " ", t)
            if runs and runs[-1][1] == s:
                runs[-1] = (runs[-1][0] + t, s)
            else:
                runs.append((t, s))
        # quotes split across runs are rare; trim ends
        if runs:
            runs[0] = (runs[0][0].lstrip(), runs[0][1])
            runs[-1] = (runs[-1][0].rstrip(), runs[-1][1])
        self.runs = [(t, s) for t, s in runs if t]
        return self

    @property
    def text(self):
        return "".join(t for t, _ in self.runs)

    def to_json(self):
        d = {"k": self.kind, "p": self.page, "r": [[t, s] for t, s in self.runs]}
        d.update(self.meta)
        return d
