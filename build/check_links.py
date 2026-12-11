"""Check that every internal link in site/content resolves to an existing unit and anchor."""
import json, re, glob, collections, sys
core = json.loads(open('../site/data/core.js').read()[len('window.HPR_CORE='):-2])
ids = {}; hrefs = []
for f in glob.glob('../site/content/*.js'):
    for line in open(f):
        if not line.startswith('HPR.reg('):
            continue
        k = json.loads(line[8:line.index(',')]); p = json.loads(line[line.index(',') + 1:line.rindex(')')])
        h = p.get('h') or ''.join(p['b'])
        idl = re.findall(r' id="([^"]+)"', h); ids[k] = set(idl)
        dup = [x for x, c in collections.Counter(idl).items() if c > 1]
        if dup:
            print('DUPLICATE ids', k, dup[:4])
        hrefs += [(k, x) for x in re.findall(r'href="#([^"]+)"', h)]
first = {}
for f in core['files']:
    if f['w'] in ('deschler', 'precedents'):
        first.setdefault(f"{f['w']}-{f['c']}", f['k'])
def resolve(h):
    m = re.match(r'man-s(\d+[a-z]?)$', h)
    if m: return 'man-' + core['secmap'].get(m.group(1), '?'), 's' + m.group(1)
    m = re.match(r'(hinds|cannon)-s(\d+)([a-z]?)$', h)
    if m:
        n = int(m.group(2))
        for a, b, k in core['prec'][m.group(1)]:
            if a <= n <= b: return k, 's' + m.group(2) + m.group(3)
        return '?', None
    m = re.match(r'((deschler|precedents)-\d+)(?:-(\d+))?(?:-(s\d+(?:-\d+)?|b\d+))?$', h)
    if m:
        return (m.group(1) + '-' + m.group(3)) if m.group(3) is not None else first.get(m.group(1), '?'), m.group(4)
    if h in ids: return h, None
    i = h.rfind('-'); return h[:i], h[i + 1:]
broken = [(k, h) for k, h in hrefs if (lambda fa: fa[0] not in ids or (fa[1] and fa[1] not in ids[fa[0]]))(resolve(h))]
missing = [f['k'] for f in core['files'] if f['k'] not in ids]
print('reading units', len(ids), '| listed', len(core['files']), '| missing', len(missing), '| internal links', len(hrefs), '| broken', len(broken), broken[:8])
sys.exit(1 if broken or missing else 0)
