"""Build build/crec_index.json: for every Congressional Record date cited in House Practice and the Manual,
the govinfo PDF for that day (and, where govinfo publishes it, the day's first page number).

  1941-1998  bound Record scans   GPO-CRECB-<year>-pt<n>, one PDF per chamber per day (no page numbers)
  1999-2018  bound Record         CRECB-<year>-pt<n>-issue-<date>.pdf, with the day's first page
  2019-      daily edition        CREC-<date>-house.pdf

The index is kept in git; only dates missing from it are looked up. Run after parse_hp.py / parse_manual.py."""
import json, os, re, ssl, sys, time, datetime, urllib.request, urllib.error, concurrent.futures as cf
from cite import find_cites

G = "https://www.govinfo.gov"
OUT = "crec_index.json"
ca = os.path.expanduser("~/.ccr/ca-bundle.crt")
CTX = ssl.create_default_context(cafile=ca) if os.path.exists(ca) else None
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MNAME = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def iso(datestr):
    m = re.match(r"([A-Za-z]+)\.? (\d{1,2}), (\d{4})", datestr.strip())
    if not m or m.group(1)[:3].lower() not in MONTHS:
        return None
    try:
        return datetime.date(int(m.group(3)), MONTHS[m.group(1)[:3].lower()], int(m.group(2))).isoformat()
    except ValueError:
        return None


def get(url, rng=None, method="GET"):
    req = urllib.request.Request(url, method=method)
    if rng:
        req.add_header("Range", f"bytes=0-{rng}")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
                if "/error" in r.geturl():
                    return None
                return r.read() if method == "GET" else b"ok"
        except urllib.error.HTTPError as e:
            if e.code in (404, 400, 500, 302):
                return None
            if e.code == 503 and attempt >= 1:   # govinfo answers 503 both when busy and for a missing item
                return None
            time.sleep(1.0)
        except Exception:
            time.sleep(1.0)
    return None


def cited_dates():
    dates = {}
    def scan(text, work):
        for c in find_cites(text, work):
            if c["t"] == "cr":
                d = iso(c.get("date", ""))
                if d:
                    m = re.match(r"\d+", c.get("pages", ""))
                    dates.setdefault(d, set())
                    if m:
                        dates[d].add(int(m.group()))
    T = lambda b: "".join(t for t, _ in b["r"])
    for ch in json.load(open("data/hp.json"))["chapters"]:
        for b in ch["blocks"]:
            if "r" in b:
                scan(T(b), "hp")
            for row in b.get("rows", []):
                for cell in row["c"]:
                    scan("".join(t for t, _ in cell), "hp")
    for b in json.load(open("data/manual_flat.json"))["blocks"]:
        scan(T(b), "manual")
    return dates


def title(pid):
    raw = get(f"{G}/wssearch/getContentDetail?packageId={pid}")
    try:
        return json.loads(raw).get("title") if raw else None
    except Exception:
        return None


def old_parts(year):
    """[(part id, first date, last date)] for a 1941-1998 volume."""
    out = []
    miss = 0
    n = 1
    while miss < 3 and n < 60:
        t = title(f"GPO-CRECB-{year}-pt{n}")
        if t:
            miss = 0
            m = re.search(r"\(([A-Z][a-z]+ \d{1,2}, \d{4}) to ([A-Z][a-z]+ \d{1,2}, \d{4})\)", t) or re.search(r"\(([A-Z][a-z]+ \d{1,2}, \d{4})\)", t)
            if m:
                a = iso(m.group(1)); b = iso(m.group(m.lastindex))
                if a and b:
                    out.append((f"GPO-CRECB-{year}-pt{n}", a, b))
        else:
            miss += 1
        n += 1
    return out


def old_granules(pid):
    raw = get(f"{G}/metadata/pkg/{pid}/mods.xml")
    if not raw:
        return []
    t = raw.decode("utf-8", "replace")
    return re.findall(r'<relatedItem type="constituent" ID="id-([^"]+)".*?<title>(.*?)</title>', t, re.S)


def new_parts(year):
    raw = get(f"{G}/sitemap/CRECB_{year}_sitemap.xml")
    if not raw:
        return []
    ids = sorted(set(re.findall(rf"CRECB-{year}-pt\d+", raw.decode())), key=lambda s: int(s.rsplit("pt", 1)[1]))
    def rng(pid):
        h = get(f"{G}/metadata/pkg/{pid}/mods.xml", rng=12000)
        if not h:
            return (pid, None, None)
        m = re.search(r"<start>(\d+)</start>\s*<end>(\d+)</end>", h.decode("utf-8", "replace"))
        return (pid, int(m.group(1)), int(m.group(2))) if m else (pid, None, None)
    with cf.ThreadPoolExecutor(8) as ex:
        return list(ex.map(rng, ids))


def new_issue(pid, d):
    raw = get(f"{G}/metadata/granule/{pid}/{pid}-issue-{d}/mods.xml")
    if not raw:
        return None
    t = raw.decode("utf-8", "replace")
    if f"issue-{d}" not in t:
        return None
    m = re.search(r'preferred citation">\d+ Cong\. Rec\. \(Bound\) (\d+)', t)
    return {"u": f"{G}/content/pkg/{pid}/pdf/{pid}-issue-{d}.pdf", "s": int(m.group(1)) if m else None, "k": "bound"}


def main():
    index = json.load(open(OUT)) if os.path.exists(OUT) else {}
    dates = cited_dates()
    todo = sorted(d for d in dates if d not in index)
    print("cited dates", len(dates), "| already indexed", len(dates) - len(todo), "| to look up", len(todo), file=sys.stderr)
    by_year = {}
    for d in todo:
        by_year.setdefault(int(d[:4]), []).append(d)
    # ---- 1941-1998
    years = [y for y in by_year if 1941 <= y <= 1998]
    with cf.ThreadPoolExecutor(8) as ex:
        parts = dict(zip(years, ex.map(old_parts, years)))
    need = {}
    for y in years:
        for d in by_year[y]:
            pid = next((p for p, a, b in parts[y] if a <= d <= b), None)
            if pid is None:  # sessions that run into January sit in the previous volume
                pid = next((p for p, a, b in parts.get(y - 1, []) if a <= d <= b), None)
            if pid:
                need.setdefault(pid, []).append(d)
            else:
                index[d] = None
    with cf.ThreadPoolExecutor(8) as ex:
        grans = dict(zip(need, ex.map(old_granules, list(need))))
    for pid, ds in need.items():
        for d in ds:
            y, mo, da = int(d[:4]), int(d[5:7]), int(d[8:])
            label = f"{MNAME[mo]} {da}, {y}"
            house = next((g for g, t in grans[pid] if t.strip() == f"House of Representatives: {label}"), None)
            day = next((g for g, t in grans[pid] if t.strip() == label), None)
            g = house or day
            index[d] = {"u": f"{G}/content/pkg/{pid}/pdf/{g}.pdf", "k": "bound-house" if house else "bound-day"} if g else {"u": f"{G}/app/details/{pid}", "k": "bound-part"}
    # ---- 1999-2018
    years = [y for y in by_year if 1999 <= y <= 2018]
    nparts = {}
    for y in years:
        for _ in range(4):
            nparts[y] = new_parts(y)
            if nparts[y] and all(a is not None for _, a, b in nparts[y]):
                break
            time.sleep(2)
        print(y, "parts", len(nparts[y]), file=sys.stderr)
    def find_new(d):
        y = int(d[:4])
        pages = sorted(dates[d])
        cands = []
        for yy in (y, y - 1):
            ps = nparts.get(yy) or (new_parts(yy) if yy == y - 1 and d[5:7] == "01" else [])
            hit = [p for p, a, b in ps if a is not None and any(a <= pg <= b for pg in pages)]
            cands += hit + [p for p, a, b in ps if p not in hit]
            if yy == y and d[5:7] != "01":
                break
        for pid in cands:
            r = new_issue(pid, d)
            if r:
                return r
        return None
    new_dates = [d for y in years for d in by_year[y]]
    with cf.ThreadPoolExecutor(4) as ex:
        for d, r in zip(new_dates, ex.map(find_new, new_dates)):
            index[d] = r
    # ---- daily edition for 2019 on, and for anything since 1995 that the bound edition did not give
    daily = [d for d in todo if int(d[:4]) >= 2019 or (int(d[:4]) >= 1995 and not index.get(d))]
    def find_daily(d):
        u = f"{G}/content/pkg/CREC-{d}/pdf/CREC-{d}-house.pdf"
        return {"u": u, "k": "daily"} if get(u, method="HEAD") else None
    with cf.ThreadPoolExecutor(8) as ex:
        for d, r in zip(daily, ex.map(find_daily, daily)):
            index[d] = r
    for d in todo:
        index.setdefault(d, None)
    json.dump(index, open(OUT, "w"), indent=0, sort_keys=True)
    kinds = {}
    for d in dates:
        k = (index.get(d) or {}).get("k", "none")
        kinds[k] = kinds.get(k, 0) + 1
    print("dates by result:", kinds, file=sys.stderr)


if __name__ == "__main__":
    main()
