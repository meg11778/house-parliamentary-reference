/* House parliamentary reference: single-page reader.
   Content lives in content/<key>.js files (loaded with script tags so the site also works from disk).
   Addresses are plain hashes: #hp-2, #hp-2-s11, #hp-2-b34, #man-rule16, #man-rule16-c4, #man-s911, #search, #home */
(function () {
  "use strict";
  var CORE = window.HPR_CORE || { files: [], secmap: {}, sectitle: {} };
  var FILES = {};
  CORE.files.forEach(function (f) { FILES[f.k] = f; });
  var loaded = {};      // key -> payload
  var waiting = {};     // key -> [callbacks]
  var docs = {};        // key -> search rows
  var HPR = window.HPR = {
    reg: function (key, payload) {
      loaded[key] = payload;
      (waiting[key] || []).forEach(function (cb) { cb(payload); });
      delete waiting[key];
    },
    txt: function (obj) { for (var k in obj) docs[k] = obj[k]; }
  };
  var $ = function (id) { return document.getElementById(id); };
  var view = $("view"), side = $("side"), toc = $("toc"), pop = $("pop"), shell = document.querySelector(".shell");
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var store = { get: function (k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } }, set: function (k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} } };

  function loadScript(src, cb, fail) {
    var s = document.createElement("script");
    s.src = src + (CORE.v ? "?v=" + CORE.v : ""); s.async = true;
    s.onload = function () { cb && cb(); };
    s.onerror = function () { fail && fail(); };
    document.head.appendChild(s);
  }
  var asked = {};
  function loadFile(key, cb, fail) {
    if (loaded[key]) return cb(loaded[key]);
    if (waiting[key]) { waiting[key].push(cb); } else waiting[key] = [cb];
    var file = (FILES[key] && FILES[key].f) || key;
    if (asked[file]) return;
    asked[file] = 1;
    loadScript("content/" + file + ".js", null, function () { delete asked[file]; delete waiting[key]; fail && fail(); });
  }
  function H(p) { return p.h || (p.h = p.b.join("")); }
  var WN = { hp: "House Practice", manual: "Manual", hinds: "Hinds\u2019", cannon: "Cannon\u2019s", deschler: "Deschler", precedents: "Precedents" };
  var WFULL = { hp: "House Practice", manual: "House Rules and Manual", hinds: "Hinds\u2019 Precedents", cannon: "Cannon\u2019s Precedents", deschler: "Deschler\u2019s Precedents", precedents: "Precedents of the House" };
  function isUnit(f) { return f.w === "deschler" || f.w === "precedents"; }
  function dName(f) { return f.w === "precedents" ? "Precedents of the House" : f.c <= 27 ? "Deschler\u2019s Precedents" : f.c <= 33 ? "Deschler-Brown Precedents" : "Deschler-Brown-Johnson Precedents"; }
  function uShort(f) { return "Ch. " + f.c + (f.n ? " \u00a7 " + f.n : "") + ", " + f.t; }
  var FIRSTU = {};
  var ROMV = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII"];
  function isPrec(f) { return f.w === "hinds" || f.w === "cannon"; }
  CORE.files.forEach(function (f) { if (isUnit(f) && !FIRSTU[f.w + "-" + f.c]) FIRSTU[f.w + "-" + f.c] = f.k; });

  /* ---------------- addresses */
  function parseHash(h) {
    h = (h || "").replace(/^#/, "");
    if (!h || h === "home") return { view: "home" };
    if (h === "search") return { view: "search" };
    var m = /^man-s(\d+[a-z]?)$/.exec(h);
    if (m && CORE.secmap[m[1]]) return { view: "doc", file: "man-" + CORE.secmap[m[1]], anchor: "s" + m[1] };
    m = /^(hinds|cannon)-s(\d+)([a-z]?)$/.exec(h);
    if (m) {
      var rs = (CORE.prec || {})[m[1]] || [], n = +m[2];
      for (var x = 0; x < rs.length; x++) if (n >= rs[x][0] && n <= rs[x][1]) return { view: "doc", file: rs[x][2], anchor: "s" + m[2] + m[3] };
    }
    m = /^((deschler|precedents)-\d+)(?:-(\d+))?(?:-(s\d+(?:-\d+)?|b\d+))?$/.exec(h);
    if (m) {
      var uk = m[3] !== undefined ? m[1] + "-" + m[3] : FIRSTU[m[1]];
      if (uk && FILES[uk]) return { view: "doc", file: uk, anchor: m[4] || null };
    }
    if (FILES[h]) return { view: "doc", file: h, anchor: null };
    var i = h.lastIndexOf("-");
    if (i > 0 && FILES[h.slice(0, i)]) return { view: "doc", file: h.slice(0, i), anchor: h.slice(i + 1) };
    return { view: "home", unknown: h };
  }
  function label(f) {
    if (isUnit(f)) return dName(f) + ", ch. " + f.c + ", " + f.ct + (f.n ? " \u00a7 " + f.n : "");
    if (isPrec(f)) return WFULL[f.w] + ", vol. " + ROMV[f.v] + ", ch. " + f.n + ", " + f.t;
    return f.w === "hp" ? "House Practice, ch. " + f.n + ", " + f.t : "House Rules and Manual, " + f.t;
  }

  /* ---------------- library navigation */
  function buildSide() {
    var hp = CORE.files.filter(function (f) { return f.w === "hp"; });
    var man = CORE.files.filter(function (f) { return f.w === "manual"; });
    var h = '<details id="nav-hp"><summary>House Practice<small>2024 edition · ' + hp.length + " chapters</small></summary><ol>";
    hp.forEach(function (f) {
      h += '<li><a href="#' + f.k + '" data-k="' + f.k + '"><span class="n">' + f.n + "</span><span>" + esc(f.t) + "</span></a></li>";
    });
    h += '</ol></details><details id="nav-manual"><summary>House Rules and Manual<small>119th Congress · §§ 1–1130</small></summary>';
    var g = null;
    man.forEach(function (f) {
      if (f.g !== g) { h += (g ? "</ol>" : "") + "<h3>" + esc(f.g) + "</h3><ol>"; g = f.g; }
      var name = f.g === "Rules of the House" ? f.t : f.s;
      var r = f.r ? (f.r[0] === f.r[1] ? "§ " + f.r[0] : "§§ " + f.r[0] + "–" + f.r[1]) : "";
      h += '<li><a href="#' + f.k + '" data-k="' + f.k + '"><span>' + esc(name) + '</span><span class="r">' + r + "</span></a></li>";
    });
    h += "</ol></details>";
    ["hinds", "cannon"].forEach(function (w) {
      var fs = CORE.files.filter(function (f) { return f.w === w; });
      if (!fs.length) return;
      var last = fs[fs.length - 1];
      h += '<details id="nav-' + w + '"><summary>' + WFULL[w] + "<small>Vols. " + ROMV[fs[0].v] + "\u2013" + ROMV[last.v] + " \u00b7 \u00a7\u00a7 " + fs[0].r[0] + "\u2013" + last.r[1] + "</small></summary>";
      var v = 0;
      fs.forEach(function (f) {
        if (f.v !== v) {
          h += (v ? "</ol></details>" : "") + '<details class="vol"><summary>Volume ' + ROMV[f.v] + "</summary><ol>"; v = f.v;
        }
        h += '<li><a href="#' + f.k + '" data-k="' + f.k + '"><span class="n">' + f.n + "</span><span>" + esc(f.t) + '</span><span class="r">' + (f.r ? f.r[0] + "\u2013" + f.r[1] : "") + "</span></a></li>";
      });
      h += "</ol></details></details>";
    });
    [["deschler", "Deschler\u2019s Precedents", "With Deschler-Brown and Deschler-Brown-Johnson"], ["precedents", "Precedents of the House", "2017 series (Wickham, Smith)"]].forEach(function (x) {
      var fs = CORE.files.filter(function (f) { return f.w === x[0]; });
      if (!fs.length) return;
      h += '<details id="nav-' + x[0] + '"><summary>' + x[1] + "<small>" + x[2] + " \u00b7 chs. " + fs[0].c + "\u2013" + fs[fs.length - 1].c + "</small></summary>";
      var c = 0;
      fs.forEach(function (f) {
        if (f.c !== c) { h += (c ? "</ol></details>" : "") + '<details class="vol"><summary>' + f.c + ". " + esc(f.ct) + "</summary><ol>"; c = f.c; }
        h += '<li><a href="#' + f.k + '" data-k="' + f.k + '"><span class="n">' + (f.n ? "\u00a7" + f.n : "") + "</span><span>" + esc(f.t) + "</span></a></li>";
      });
      h += "</ol></details></details>";
    });
    side.innerHTML = h;
  }
  function markSide(key) {
    side.querySelectorAll("a[aria-current]").forEach(function (a) { a.removeAttribute("aria-current"); });
    if (!key) return;
    var a = side.querySelector('a[data-k="' + key + '"]');
    if (a) {
      a.setAttribute("aria-current", "page");
      for (var d = a.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
      var r = a.getBoundingClientRect(), sr = side.getBoundingClientRect();
      if (r.top < sr.top + 20 || r.bottom > sr.bottom - 20) side.scrollTop += r.top - sr.top - sr.height / 3;
    }
  }

  /* ---------------- home */
  function unitCards() {
    return [["deschler", "Deschler\u2019s Precedents", "Deschler, Deschler-Brown, Deschler-Brown-Johnson \u00b7 volumes 1\u201318"], ["precedents", "Precedents of the House", "2017 series \u00b7 volumes 1\u20133"]].map(function (x) {
      var fs = CORE.files.filter(function (f) { return f.w === x[0]; });
      if (!fs.length) return "";
      var ns = fs.reduce(function (a, f) { return a + (f.ns || 0); }, 0);
      return '<section class="work"><h2>' + x[1] + '</h2><p class="ed">' + x[2] + "</p><dl><dt>Chapters</dt><dd>" + fs[0].c + "\u2013" + fs[fs.length - 1].c + "</dd><dt>Sections</dt><dd>" + fs.length.toLocaleString() + "</dd><dt>Numbered precedents</dt><dd>" + ns.toLocaleString() + '</dd></dl><a class="go" href="#' + fs[0].k + '">Start at chapter ' + fs[0].c + ", " + esc(fs[0].ct) + "</a></section>";
    }).join("");
  }
  function precCards() {
    return ["hinds", "cannon"].map(function (w) {
      var fs = CORE.files.filter(function (f) { return f.w === w; });
      if (!fs.length) return "";
      var last = fs[fs.length - 1], ns = fs.reduce(function (a, f) { return a + (f.ns || 0); }, 0);
      return '<section class="work"><h2>' + WFULL[w] + '</h2><p class="ed">' + (w === "hinds" ? "Asher C. Hinds, 1907 \u00b7 volumes I\u2013V" : "Clarence Cannon, 1936 \u00b7 volumes VI\u2013VIII") + "</p><dl><dt>Chapters</dt><dd>" + fs[0].n + "\u2013" + last.n + "</dd><dt>Sections</dt><dd>\u00a7\u00a7 " + fs[0].r[0] + "\u2013" + last.r[1] + " (" + ns.toLocaleString() + ')</dd></dl><a class="go" href="#' + fs[0].k + '">Start at chapter ' + fs[0].n + ", " + esc(fs[0].t) + "</a></section>";
    }).join("");
  }
  function renderHome(note) {
    document.title = "House parliamentary reference";
    var hp = CORE.files.filter(function (f) { return f.w === "hp"; });
    var man = CORE.files.filter(function (f) { return f.w === "manual"; });
    var nsec = hp.reduce(function (a, f) { return a + (f.ns || 0); }, 0);
    view.innerHTML = '<div class="wrap">' + (note ? '<p class="muted">' + esc(note) + "</p>" : "") +
      "<h1>The House\u2019s procedural works, linked together</h1>" +
      '<p class="lede">Read House Practice, the House Rules and Manual, and the precedents from Hinds\u2019 (1907) to the current series. Follow a citation straight to the section it names, and see from any Manual section or precedent which passages cite it.</p>' +
      '<div class="works">' +
      '<section class="work"><h2>House Practice</h2><p class="ed">A Guide to the Rules, Precedents and Procedures of the House · fifth edition, 2024</p><dl><dt>Chapters</dt><dd>' + hp.length + "</dd><dt>Sections</dt><dd>" + nsec + "</dd><dt>Printed pages</dt><dd>1–" + hp[hp.length - 1].p[1] + '</dd></dl><a class="go" href="#hp-1">Start at chapter 1, Adjournment</a></section>' +
      '<section class="work"><h2>House Rules and Manual</h2><p class="ed">Constitution, Jefferson’s Manual and Rules of the House · 119th Congress (H. Doc. 118-187)</p><dl><dt>Sections</dt><dd>§§ 1–1130</dd><dt>Rules</dt><dd>I–XXIX, with annotations</dd><dt>Printed pages</dt><dd>1–' + man[man.length - 1].p[1] + '</dd></dl><a class="go" href="#man-rule1">Start at Rule I, The Speaker</a></section>' +
      precCards() + unitCards() + "</div>" +
      '<div class="legend"><h2>How citations appear</h2>' +
      '<p><span class="eg"><a class="c l" href="#man-s911"><i>Manual</i> § 911</a></span>Solid underline: opens the cited Manual section, rule, clause, chapter or precedent, such as <a class="c l" href="#hinds-s5371">5 Hinds \u00a7 5371</a> or <a class="c l" href="#deschler-27-3-s3-77">Deschler Ch 27 \u00a7 3.77</a>. Hover for a preview.</p>' +
      '<p><span class="eg"><span class="c u" title="Congressional Record, Feb. 13, 1918, p. 2070 (not loaded yet)">Feb. 13, 1918, p. 2070</span></span>Dotted underline: recognized, but there is nothing to link to yet. Mostly Congressional Record pages from before 1941.</p>' +
      '<p><span class="eg"><a class="c x" href="https://www.govinfo.gov/link/uscode/2/287" target="_blank" rel="noopener">2 USC § 287</a></span>Arrow: opens govinfo.gov. For the U.S. Code, Statutes at Large and public laws, the cited provision. For the Congressional Record, that day\u2019s PDF: at the cited page for 1999\u20132018, and the whole day otherwise.</p>' +
      '<p><span class="eg"><span class="pg" style="position:static;display:inline-block;width:auto;border:1px solid var(--rule);border-radius:3px;padding:0 5px">735</span></span>Margin numbers are the pages of the printed edition, for citing.</p>' +
      "</div>" +
      '<p class="unoff">An unofficial reading copy. The text comes from the editions the Government Publishing Office publishes on govinfo.gov: <a href="https://www.govinfo.gov/app/details/GPO-HPRACTICE-118" target="_blank" rel="noopener">House Practice (2024)</a> and the <a href="https://www.govinfo.gov/app/details/HMAN-119" target="_blank" rel="noopener">House Rules and Manual, 119th Congress</a>, and the <a href="https://www.govinfo.gov/collection/precedents-of-the-house" target="_blank" rel="noopener">precedents volumes</a> from Hinds\u2019 through the 2017 series. Deschler-Brown volume 16 (chapters 32 and 33) exists only as a scan, so its text has machine-reading errors. A few section numbers misprinted in the electronic edition of the precedents are corrected here. Check the official PDF before you cite. Built ' + esc(CORE.built) + ".</p></div>";
    setToc(null);
    markSide(null);
    window.scrollTo(0, 0);
  }

  /* ---------------- document view */
  var current = null; // {file, payload}
  var textOnly = store.get("hpr-textonly") === "1";
  function setToc(payload, f) {
    if (!payload) { toc.hidden = true; toc.innerHTML = ""; $("tocbtn").hidden = true; shell.classList.add("notoc"); return; }
    shell.classList.remove("notoc");
    toc.hidden = false; $("tocbtn").hidden = false;
    var h = "";
    if (f.w === "manual") {
      h += '<div class="tools"><label><input type="checkbox" id="tonly"' + (textOnly ? " checked" : "") + "> Text only (hide annotations)</label></div>";
    }
    h += "<h2>In this " + (f.w === "manual" ? "part" : isUnit(f) ? "section" : "chapter") + "</h2>";
    if (payload.toc.length > 14) h += '<label class="vh" for="tocf">Filter sections</label><input id="tocf" type="search" placeholder="Filter sections">';
    h += "<ol>";
    payload.toc.forEach(function (t) {
      h += '<li><a class="l' + t[2] + '" href="#' + f.k + "-" + t[0] + '" data-a="' + t[0] + '">' + esc(t[1]) + "</a></li>";
    });
    toc.innerHTML = h + "</ol>";
    toc.scrollTop = 0;
  }
  function renderDoc(route, opts) {
    var f = FILES[route.file];
    closeDrawers();
    if (current && current.file === route.file && view.firstElementChild && view.firstElementChild.classList.contains("doc")) {
      goAnchor(route.anchor, opts);
      return;
    }
    view.innerHTML = '<p class="loading">Loading ' + esc(f.t) + "…</p>";
    loadFile(route.file, function (payload) {
      if (parseHash(location.hash).file !== route.file) return;
      current = { file: route.file, payload: payload };
      document.title = (isUnit(f) ? WN[f.w] + " ch. " + f.c + (f.n ? " \u00a7 " + f.n : "") + " " : f.w !== "manual" ? "Ch. " + f.n + " " : "") + f.t + " \u00b7 House parliamentary reference";
      view.innerHTML = '<article class="doc' + (textOnly && f.w === "manual" ? " textonly" : "") + (isPrec(f) || isUnit(f) ? " prec" : "") + '">' + H(payload) + pager(f) + "</article>";
      setToc(payload, f);
      markSide(route.file);
      goAnchor(route.anchor, opts);
    }, function () {
      view.innerHTML = '<div class="wrap"><p>This part could not be loaded. Check your connection and <a href="' + location.hash + '">try again</a>.</p></div>';
    });
  }
  function pager(f) {
    var i = CORE.files.indexOf(f), prev = CORE.files[i - 1], next = CORE.files[i + 1], h = '<nav class="sx" aria-label="Previous and next">';
    var pl = function (x) { return isUnit(x) ? uShort(x) : x.w !== "manual" ? "Ch. " + x.n + ", " + x.t : x.t; };
    if (prev && prev.w === f.w) h += '<a href="#' + prev.k + '">\u2190 ' + esc(pl(prev)) + "</a>";
    h += '<span class="st"></span>';
    if (next && next.w === f.w) h += '<a href="#' + next.k + '">' + esc(pl(next)) + " \u2192</a>";
    return h + "</nav>";
  }
  var pendingTerms = null;
  /* ---------------- back button and remembered reading position */
  var depth = 0, pendingY = null, isPop = false;
  function saveState(y) { try { history.replaceState({ d: depth, y: y }, ""); } catch (e) {} }
  function showBack() { var b = $("backbtn"); if (b) b.hidden = depth < 1; }
  window.addEventListener("popstate", function (e) {
    if (e.state === null || typeof e.state !== "object") return;
    isPop = true; depth = e.state.d || 0; pendingY = typeof e.state.y === "number" ? e.state.y : null;
  });
  function restoreY() {
    if (pendingY === null) return false;
    var y = pendingY; pendingY = null;
    window.scrollTo(0, y); syncToc();
    return true;
  }
  function goAnchor(anchor, opts) {
    if (restoreY()) return;
    var el = anchor ? document.getElementById(anchor) : null;
    if (!el) { window.scrollTo(0, 0); view.focus({ preventScroll: true }); return; }
    var target = el;
    if (el.tagName === "SPAN" && !el.textContent) target = el.parentElement;
    target.scrollIntoView({ block: "start" });
    var fl = target.classList.contains("sx") ? (target.nextElementSibling || target) : target;
    fl.classList.remove("flash"); void fl.offsetWidth; fl.classList.add("flash");
    if (pendingTerms && /^b\d+$/.test(anchor)) { markTerms(target, pendingTerms); }
    pendingTerms = null;
    syncToc();
  }
  function markTerms(el, terms) {
    var w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null), nodes = [], n;
    while ((n = w.nextNode())) nodes.push(n);
    var re = new RegExp("(" + terms.map(function (t) { return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("|") + ")", "gi");
    nodes.forEach(function (node) {
      if (!re.test(node.nodeValue)) return;
      re.lastIndex = 0;
      var span = document.createElement("span");
      span.innerHTML = esc(node.nodeValue).replace(re, "<mark>$1</mark>");
      node.parentNode.replaceChild(span, node);
    });
  }
  function syncToc() {
    if (toc.hidden || !current) return;
    var links = toc.querySelectorAll("a[data-a]"), best = null, y = 90;
    for (var i = 0; i < links.length; i++) {
      var el = document.getElementById(links[i].getAttribute("data-a"));
      if (!el) continue;
      if (el.getBoundingClientRect().top <= y) best = links[i]; else break;
    }
    var on = toc.querySelector("a.on");
    if (on !== best) {
      if (on) on.classList.remove("on");
      if (best) {
        best.classList.add("on");
        var r = best.getBoundingClientRect(), tr = toc.getBoundingClientRect();
        if (r.top < tr.top + 40 || r.bottom > tr.bottom - 40) toc.scrollTop += r.top - tr.top - tr.height / 2;
      }
    }
  }
  var st = null;
  window.addEventListener("scroll", function () { if (st) return; st = setTimeout(function () { st = null; syncToc(); saveState(window.scrollY); }, 120); }, { passive: true });
  toc.addEventListener("change", function (e) {
    if (e.target.id === "tonly") {
      textOnly = e.target.checked; store.set("hpr-textonly", textOnly ? "1" : "0");
      var d = view.querySelector(".doc"); if (d) d.classList.toggle("textonly", textOnly);
    }
  });
  toc.addEventListener("input", function (e) {
    if (e.target.id !== "tocf") return;
    var q = e.target.value.trim().toLowerCase();
    toc.querySelectorAll("li").forEach(function (li) { li.hidden = !!q && li.textContent.toLowerCase().indexOf(q) < 0; });
  });

  /* ---------------- citation previews */
  var popTimer = null, popFor = null;
  function hidePop() { clearTimeout(popTimer); popFor = null; pop.hidden = true; }
  function placePop(a) {
    var r = a.getBoundingClientRect(), pw = pop.offsetWidth, ph = pop.offsetHeight;
    var x = Math.max(12, Math.min(r.left + window.scrollX, window.scrollX + document.documentElement.clientWidth - pw - 12));
    var below = r.bottom + 8 + ph < window.innerHeight;
    var y = below ? r.bottom + window.scrollY + 8 : r.top + window.scrollY - ph - 8;
    pop.style.left = x + "px"; pop.style.top = Math.max(window.scrollY + 60, y) + "px";
  }
  function extract(payload, f, anchor) {
    var box = document.createElement("div");
    box.innerHTML = H(payload);
    var start = anchor ? box.querySelector("#" + anchor) : null, head = "", title = "";
    if (start && start.tagName === "SPAN" && !start.textContent) start = start.parentElement;
    var nodes = [];
    if (!start) {
      title = isUnit(f) ? "Ch. " + f.c + (f.n ? " \u00a7 " + f.n : "") : f.w !== "manual" ? "Chapter " + f.n : f.t; head = f.w !== "manual" ? f.t : "";
      if (anchor && /^s\d+$/.test(anchor)) { var all = box.querySelectorAll("p"); for (var q = 0; q < Math.min(3, all.length); q++) if (nodes.indexOf(all[q]) < 0 && !all[q].classList.contains("ocr")) nodes.push(all[q]); }
      var ps = box.querySelectorAll("p"); for (var i = 0; i < Math.min(2, ps.length); i++) nodes.push(ps[i]);
    } else if (start.classList.contains("sx")) {
      title = (start.querySelector(".sn") || { textContent: isUnit(f) ? "Ch. " + f.c + " \u00a7 " + f.n : "" }).textContent; head = start.querySelector(".sn") ? (start.querySelector(".st") || {}).textContent || "" : f.t;
      for (var n = start.nextElementSibling, len = 0; n && !n.classList.contains("sx") && len < 900; n = n.nextElementSibling) { nodes.push(n); len += n.textContent.length; }
    } else if (/^H[234]$/.test(start.tagName)) {
      var sn = start.querySelector(".sn"); title = sn ? sn.textContent.replace(/\.$/, "") : ""; head = start.textContent.replace(sn ? sn.textContent : "", "").trim();
      for (var m = start.nextElementSibling, l2 = 0; m && !/^H[23]$/.test(m.tagName) && l2 < 900; m = m.nextElementSibling) { nodes.push(m); l2 += m.textContent.length; }
    } else {
      title = /^c\d/.test(anchor) ? "Clause " + anchor.slice(1) : ""; head = f.t; nodes.push(start);
    }
    var body = nodes.map(function (n) { return n.tagName === "UL" ? "<p>" + n.textContent.slice(0, 400) + "</p>" : "<p>" + n.innerHTML + "</p>"; }).join("");
    return { title: title, head: head, body: body };
  }
  function showPop(a) {
    var href = a.getAttribute("href"), route = parseHash(href);
    if (route.view !== "doc") return;
    var f = FILES[route.file];
    popFor = a;
    loadFile(route.file, function (payload) {
      if (popFor !== a) return;
      var x = extract(payload, f, route.anchor);
      pop.innerHTML = '<p class="ph"><b>' + esc(x.title) + "</b><span>" + esc(x.head) + '</span></p><div class="pb">' + x.body + '</div><p class="pf">' + esc(label(f)) + "</p>";
      pop.querySelectorAll("[id]").forEach(function (e) { e.removeAttribute("id"); });
      pop.hidden = false; placePop(a);
    });
  }
  function showNote(el) {
    popFor = el;
    pop.innerHTML = '<p class="ph"><b>Not loaded yet</b></p><div class="pb"><p>' + esc((el.getAttribute("title") || el.getAttribute("data-title") || "").replace(/ \(not loaded yet\)$/, "")) + '</p></div><p class="pf">This citation is tagged. It will link automatically once that work is added.</p>';
    pop.hidden = false; placePop(el);
  }
  var canHover = window.matchMedia && window.matchMedia("(hover:hover)").matches;
  document.addEventListener("mouseover", function (e) {
    if (!canHover) return;
    var a = e.target.closest && e.target.closest("a.c.l");
    if (!a || a === popFor || pop.contains(a)) return;
    clearTimeout(popTimer);
    popTimer = setTimeout(function () { showPop(a); }, 280);
  });
  document.addEventListener("mouseout", function (e) {
    var a = e.target.closest && e.target.closest("a.c.l, span.c.u");
    if (a && !(e.relatedTarget && (a.contains(e.relatedTarget) || pop.contains(e.relatedTarget)))) hidePop();
  });
  pop.addEventListener("mouseleave", hidePop);
  document.addEventListener("click", function (e) {
    var u = e.target.closest && e.target.closest("span.c.u");
    if (u) { e.preventDefault(); if (popFor === u) hidePop(); else showNote(u); return; }
    if (!pop.hidden && !pop.contains(e.target)) hidePop();
    var a = e.target.closest && e.target.closest("a[href^='#']");
    if (a && a.getAttribute("href") === location.hash) { e.preventDefault(); route(); }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { hidePop(); closeDrawers(); }
    if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); $("q").focus(); $("q").select(); }
  });

  /* ---------------- search */
  var searchReady = false, searchLoading = false, searchQueue = [];
  var S = { q: store.get("hpr-q") || "", scope: "all", limit: 60, sort: "rel" };
  var GROUPS = { a: ["hinds", "cannon"], b: ["deschler", "precedents"] };
  var GLAB = { a: "Hinds\u2019 and Cannon\u2019s (about 40 MB)", b: "Deschler\u2019s and the 2017 Precedents (about 60 MB)" };
  var gState = { a: 0, b: 0 }; // 0 not loaded, 1 loading, 2 ready
  function unent(s) { return s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&amp;/g, "&"); }
  function precRows(key, p) {
    var rows = [], sec = "", page = "";
    for (var i = 1; i < p.b.length; i++) {
      var s = p.b[i], m;
      if ((m = /class="sx" id="s([\w-]+)"/.exec(s))) sec = m[1].replace("-", ".");
      if ((m = /class="pg"[^>]*>(\d+)</.exec(s))) page = m[1];
      var id = /<p class="(\w+)[^"]*" id="(b\d+)"/.exec(s);
      if (!id) continue;
      var body = s.slice(s.indexOf("<p class=")).replace(/<span class="pg"[^>]*>\d+<\/span>/, "");
      rows.push([id[2], sec ? "\u00a7 " + sec : "", page, id[1] === "hn" ? "h" : "", unent(body.replace(/<[^>]+>/g, ""))]);
    }
    return rows;
  }
  function loadPrec(g, done) {
    if (gState[g] === 2) return done();
    gState[g] = 1;
    var keys = CORE.files.filter(function (f) { return GROUPS[g].indexOf(f.w) >= 0; }).map(function (f) { return f.k; }), left = keys.length;
    keys.forEach(function (k) {
      loadFile(k, function (p) {
        docs[k] = precRows(k, p);
        if (--left === 0) { gState[g] = 2; done(); }
      }, function () { gState[g] = 0; done(); });
    });
  }
  var ORDER = {};
  CORE.files.forEach(function (f, i) { ORDER[f.k] = i; });
  function ensureSearch(cb) {
    if (searchReady) return cb();
    searchQueue.push(cb);
    if (searchLoading) return;
    searchLoading = true;
    var left = CORE.shards, failed = false;
    for (var i = 0; i < CORE.shards; i++) {
      loadScript("data/search-" + i + ".js", function () {
        if (--left === 0 && !failed) { searchReady = true; searchQueue.splice(0).forEach(function (f) { f(); }); }
      }, function () { failed = true; searchLoading = false; searchQueue.length = 0; view.innerHTML = '<div class="wrap"><p>The search index could not be loaded. Check your connection and search again.</p></div>'; });
    }
  }
  var STOP = { the: 1, of: 1, to: 1, a: 1, an: 1, and: 1, "in": 1, on: 1, "for": 1, by: 1, or: 1, is: 1, be: 1, as: 1, at: 1, it: 1, that: 1 };
  function parseQuery(q) {
    var terms = [], m, re = /"([^"]+)"|“([^”]+)”|(\S+)/g;
    while ((m = re.exec(q))) {
      var t = (m[1] || m[2] || m[3]).toLowerCase().replace(/^[§(]+|[),.;:]+$/g, "").trim();
      if (t && (t.length > 1 || /\d/.test(t))) terms.push(t);
    }
    if (terms.length > 1) { var kept = terms.filter(function (t) { return !STOP[t]; }); if (kept.length) terms = kept; }
    return terms;
  }
  function romanToInt(s) {
    var v = { i: 1, v: 5, x: 10, l: 50 }, t = 0, p = 0;
    for (var i = s.length - 1; i >= 0; i--) { var c = v[s[i]]; if (!c) return 0; if (c < p) t -= c; else { t += c; p = c; } }
    return t;
  }
  function quickJumps(q) {
    var out = [], s = q.toLowerCase().trim(), m;
    if ((m = /^(?:manual\s*)?(?:§+|sec(?:tion)?\.?)?\s*(\d{1,4}[a-z]?)$/.exec(s)) && CORE.secmap[m[1]]) {
      out.push({ h: "#man-s" + m[1], t: "Manual § " + m[1], d: CORE.sectitle[m[1]] || FILES["man-" + CORE.secmap[m[1]]].t });
    }
    if ((m = /^(?:clause\s+(\d+)\S*\s+(?:of\s+)?)?rule\s+([ivxl]+|\d+)$/.exec(s))) {
      var n = /^\d+$/.test(m[2]) ? +m[2] : romanToInt(m[2]), f = FILES["man-rule" + n];
      if (f) out.push({ h: "#" + f.k + (m[1] ? "-c" + m[1] : ""), t: (m[1] ? "Clause " + m[1] + " of " : "") + f.t.split(".")[0], d: f.t.replace(/^Rule [IVXL]+\.\s*/, "") });
    }
    if ((m = /^(?:hp\s+|house practice\s+)?ch(?:apter|\.)?\s*(\d+)(?:\s*(?:§|sec\.?|s)\s*(\d+))?$/.exec(s)) && FILES["hp-" + m[1]]) {
      out.push({ h: "#hp-" + m[1] + (m[2] ? "-s" + m[2] : ""), t: "House Practice, ch. " + m[1] + (m[2] ? " § " + m[2] : ""), d: FILES["hp-" + m[1]].t });
    }
    if ((m = /^(?:[1-8]\s+)?(hinds|cannon)(?:'s|\u2019s?)?\s*(?:\u00a7+|sec(?:tion)?\.?)?\s*(\d{1,4}[a-z]?)$/.exec(s))) {
      var pr = parseHash("#" + m[1] + "-s" + m[2]);
      if (pr.view === "doc") out.push({ h: "#" + m[1] + "-s" + m[2], t: WFULL[m[1]] + " \u00a7 " + m[2], d: "Vol. " + ROMV[FILES[pr.file].v] + ", ch. " + FILES[pr.file].n + ", " + FILES[pr.file].t });
    }
    if ((m = /^(deschler(?:-brown(?:-johnson)?)?|precedents(?:\s*\((?:wickham|smith)\))?)\s*(?:ch(?:apter|\.)?)?\s*(\d+)(?:\s*(?:\u00a7+|sec(?:tion)?\.?)?\s*(\d+)(?:\.(\d+))?)?$/.exec(s))) {
      var fam = m[1].indexOf("prec") === 0 ? "precedents" : "deschler";
      var hh = "#" + fam + "-" + m[2] + (m[3] ? "-" + m[3] + (m[4] ? "-s" + m[3] + "-" + m[4] : "") : ""), dr = parseHash(hh);
      if (dr.view === "doc") out.push({ h: hh, t: dName(FILES[dr.file]) + ", ch. " + m[2] + (m[3] ? " \u00a7 " + m[3] + (m[4] ? "." + m[4] : "") : ""), d: FILES[dr.file].ct + (m[3] ? ": " + FILES[dr.file].t : "") });
    }
    if (s.length >= 4) CORE.files.forEach(function (f) {
      if (f.t.toLowerCase().indexOf(s) >= 0 && out.length < 6) out.push({ h: "#" + f.k, t: f.w === "manual" ? "Manual" : isUnit(f) ? dName(f) + ", ch. " + f.c + (f.n ? " \u00a7 " + f.n : "") : WFULL[f.w] + ", ch. " + f.n, d: f.t });
    });
    return out;
  }
  var lower = {};
  function runSearch(terms, scope) {
    var hits = [], counts = { hp: 0, manual: 0, hinds: 0, cannon: 0, deschler: 0, precedents: 0 };
    for (var key in docs) {
      var f = FILES[key]; if (!f) continue;
      var rows = docs[key], lc = lower[key];
      if (!lc) { lc = lower[key] = rows.map(function (r) { return r[4].toLowerCase(); }); }
      for (var i = 0; i < rows.length; i++) {
        var t = lc[i], score = 0, ok = true, first = -1;
        for (var j = 0; j < terms.length; j++) {
          var p = t.indexOf(terms[j]);
          if (p < 0) { ok = false; break; }
          if (first < 0 || p < first) first = p;
          var c = 1, p2 = p;
          while (c < 6 && (p2 = t.indexOf(terms[j], p2 + terms[j].length)) >= 0) c++;
          score += c * (terms[j].indexOf(" ") > 0 ? 3 : 1);
        }
        if (!ok) continue;
        counts[f.w]++;
        if (scope !== "all" && scope !== f.w) continue;
        if (rows[i][3] === "h") score = score * 3 + 4;
        if (terms.length > 1) { var joined = terms.join(" "); if (t.indexOf(joined) >= 0) score += 6; }
        score += Math.max(0, 2 - t.length / 1500);
        hits.push({ k: key, r: rows[i], s: score, at: first, o: ORDER[key] * 100000 + i });
      }
    }
    return { hits: hits, counts: counts };
  }
  function snippetHtml(text, at, terms) {
    var a = Math.max(0, at - 90), b = Math.min(text.length, at + 230);
    if (a > 0) { var sp = text.indexOf(" ", a); if (sp > 0 && sp < at) a = sp + 1; }
    if (b < text.length) { var sp2 = text.lastIndexOf(" ", b); if (sp2 > at) b = sp2; }
    var s = esc((a > 0 ? "…" : "") + text.slice(a, b) + (b < text.length ? "…" : ""));
    var re = new RegExp("(" + terms.map(function (t) { return esc(t).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("|") + ")", "gi");
    return s.replace(re, "<mark>$1</mark>");
  }
  function renderSearch() {
    closeDrawers();
    setToc(null); markSide(null); current = null;
    document.title = (S.q ? S.q + " · " : "") + "Search · House parliamentary reference";
    $("q").value = S.q;
    var terms = parseQuery(S.q), jumps = quickJumps(S.q);
    var jh = jumps.length ? '<div class="jumps">' + jumps.map(function (j) { return '<a class="jump" href="' + j.h + '"><b>' + esc(j.t) + "</b><small>" + esc(j.d) + "</small></a>"; }).join("") + "</div>" : "";
    if (!terms.length) {
      view.innerHTML = '<div class="wrap"><div class="shead"><h1>Search</h1></div>' + jh + '<p class="muted">Type a word, a phrase in quotation marks, or a citation such as § 911, rule XVI or ch 2 § 11. Every word you type must appear in the same paragraph.</p></div>';
      return;
    }
    if (!searchReady) view.innerHTML = '<div class="wrap"><div class="shead"><h1>Search</h1></div>' + jh + '<p class="loading">Loading the full text of both works…</p></div>';
    ensureSearch(function () {
      if (parseHash(location.hash).view !== "search") return;
      if (S.scope !== "hp" && S.scope !== "manual" && S.scope !== "all" && gState[GROUPS.a.indexOf(S.scope) >= 0 ? "a" : "b"] !== 2) S.scope = "all";
      var res = runSearch(terms, S.scope), hits = res.hits;
      hits.sort(S.sort === "rel" ? function (a, b) { return b.s - a.s || a.o - b.o; } : function (a, b) { return a.o - b.o; });
      var total = res.counts.hp + res.counts.manual + res.counts.hinds + res.counts.cannon + res.counts.deschler + res.counts.precedents;
      var chipf = function (id, lab, n) { return '<button type="button" class="chip" data-scope="' + id + '" aria-pressed="' + (S.scope === id) + '">' + lab + " " + n.toLocaleString() + "</button>"; };
      var precUi = "";
      ["a", "b"].forEach(function (g) {
        if (!CORE.files.some(function (f) { return GROUPS[g].indexOf(f.w) >= 0; })) return;
        if (gState[g] === 2) GROUPS[g].forEach(function (w) { precUi += chipf(w, WN[w], res.counts[w]); });
        else precUi += '<button type="button" class="chip addprec" data-g="' + g + '"' + (gState[g] === 1 ? " disabled" : "") + ">" + (gState[g] === 1 ? "Loading\u2026" : "Also search " + GLAB[g]) + "</button>";
      });
      var chip = function (id, lab, n) { return '<button type="button" class="chip" data-scope="' + id + '" aria-pressed="' + (S.scope === id) + '">' + lab + " " + n.toLocaleString() + "</button>"; };
      var h = '<div class="wrap"><div class="shead"><h1>' + total.toLocaleString() + " paragraph" + (total === 1 ? "" : "s") + " for “" + esc(S.q) + '”</h1></div>' + jh +
        '<div class="shead"><div class="chips">' + chip("all", gState.a === 2 || gState.b === 2 ? "All loaded" : "Both works", total) + chip("hp", "House Practice", res.counts.hp) + chip("manual", "Manual", res.counts.manual) + precUi + '</div><div class="chips"><button type="button" class="chip" data-sort="rel" aria-pressed="' + (S.sort === "rel") + '">Best match first</button><button type="button" class="chip" data-sort="book" aria-pressed="' + (S.sort === "book") + '">Book order</button></div></div>';
      if (!hits.length) h += '<p class="muted">Nothing matched. Try fewer words, or drop the quotation marks.</p>';
      h += '<ol class="res">';
      hits.slice(0, S.limit).forEach(function (x) {
        var f = FILES[x.k], r = x.r;
        var where = isUnit(f) ? "Ch. " + f.c + ", " + f.ct + (r[1] ? " " + r[1] : f.n ? " \u00a7 " + f.n : "") : isPrec(f) ? "Vol. " + ROMV[f.v] + ", ch. " + f.n + ", " + f.t + (r[1] ? " " + r[1] : "") : f.w === "hp" ? "Ch. " + f.n + ", " + f.t + (/§/.test(r[1]) ? " " + r[1].replace(/^Ch\. \d+ /, "") : "") : (f.g === "Rules of the House" ? f.t.split(".")[0] + ", " : f.s + ", ") + r[1];
        h += '<li><span class="w">' + WN[f.w] + '</span><a href="#' + x.k + "-" + r[0] + '" data-hit="1">' + esc(where) + '</a> <span class="muted">p. ' + esc(r[2]) + "</span><p>" + snippetHtml(r[4], x.at, terms) + "</p></li>";
      });
      h += "</ol>";
      if (hits.length > S.limit) h += '<button type="button" class="more" id="more">Show ' + Math.min(60, hits.length - S.limit) + " more of " + (hits.length - S.limit).toLocaleString() + "</button>";
      view.innerHTML = h + "</div>";
    });
  }
  view.addEventListener("click", function (e) {
    if (e.target.classList.contains("addprec")) { loadPrec(e.target.dataset.g, function () { if (parseHash(location.hash).view === "search") renderSearch(); }); renderSearch(); return; }
    var c = e.target.closest(".chip");
    if (c) {
      if (c.dataset.scope) S.scope = c.dataset.scope;
      if (c.dataset.sort) S.sort = c.dataset.sort;
      S.limit = 60; renderSearch(); return;
    }
    if (e.target.id === "more") { S.limit += 60; var y = window.scrollY; renderSearch(); window.scrollTo(0, y); return; }
    var a = e.target.closest("a[data-hit]");
    if (a) pendingTerms = parseQuery(S.q);
  });
  var typeTimer = null;
  function submitSearch() {
    S.q = $("q").value.trim(); S.limit = 60; store.set("hpr-q", S.q);
    if (parseHash(location.hash).view === "search") { renderSearch(); window.scrollTo(0, 0); } else location.hash = "#search";
  }
  $("sf").addEventListener("submit", function (e) { e.preventDefault(); clearTimeout(typeTimer); submitSearch(); $("q").blur(); });
  $("q").addEventListener("input", function () {
    clearTimeout(typeTimer);
    if (parseHash(location.hash).view !== "search" || !searchReady) return;
    typeTimer = setTimeout(submitSearch, 260);
  });

  /* ---------------- drawers (narrow screens) */
  function closeDrawers() {
    side.classList.remove("open"); toc.classList.remove("open"); $("scrim").hidden = true;
    $("navbtn").setAttribute("aria-expanded", "false"); $("tocbtn").setAttribute("aria-expanded", "false");
  }
  $("navbtn").addEventListener("click", function () { var o = !side.classList.contains("open"); closeDrawers(); if (o) { side.classList.add("open"); $("scrim").hidden = false; this.setAttribute("aria-expanded", "true"); } });
  $("tocbtn").addEventListener("click", function () { var o = !toc.classList.contains("open"); closeDrawers(); if (o) { toc.classList.add("open"); $("scrim").hidden = false; this.setAttribute("aria-expanded", "true"); } });
  $("scrim").addEventListener("click", closeDrawers);

  /* ---------------- router */
  function route() {
    hidePop();
    var r = parseHash(location.hash);
    if (r.view === "doc") renderDoc(r);
    else if (r.view === "search") { renderSearch(); if (!restoreY()) window.scrollTo(0, 0); }
    else { current = null; closeDrawers(); renderHome(r.unknown ? "That address does not match anything loaded here, so this is the start page." : ""); }
  }
  window.addEventListener("hashchange", function () {
    if (!isPop) { depth++; pendingY = null; saveState(0); }
    isPop = false;
    showBack();
    route();
  });
  $("backbtn").addEventListener("click", function () { history.back(); });
  saveState(window.scrollY || 0);
  buildSide();
  route();
  if (!location.hash || location.hash === "#home") { var d = $("nav-hp"); if (d) d.open = true; var d2 = $("nav-manual"); if (d2) d2.open = true; }
})();
