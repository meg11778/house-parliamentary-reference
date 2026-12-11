# House parliamentary reference

A linked, searchable reading library of U.S. House of Representatives procedure.

| Work | Edition | Status |
|---|---|---|
| House Practice | Fifth edition, 2024 | Loaded, linked |
| House Rules and Manual | 119th Congress (H. Doc. 118-187) | Loaded, linked |
| Hinds' Precedents | Vols. I-V (1907) | Loaded, linked |
| Cannon's Precedents | Vols. VI-VIII (1936) | Loaded, linked |
| Deschler's, Deschler-Brown, Deschler-Brown-Johnson | Vols. 1-18, chapters 1-41 | Loaded, linked (vol. 16 is a scan with machine-read text) |
| Precedents of the House | 2017 series, vols. 1-3, chapters 1-9 | Loaded, linked |
| Congressional Record | 1941 to date, on govinfo.gov | Citations in House Practice and the Manual link to that day's PDF (to the cited page for 1999-2018) |

## Use it

Live site: https://meg11778.github.io/house-parliamentary-reference/

Open `site/index.html` in a browser, or serve the `site/` folder from any static host.
Nothing needs a server. Addresses are plain hashes: `#hp-2-s11`, `#man-s911`,
`#man-rule16-c4`, `#hinds-s5371`, `#cannon-s2647`, `#deschler-27-3-s3-77`, `#precedents-1-11`.

Select any passage to clip it as an image: the selection is highlighted in its paragraph, with the
citation in the top right corner. Copy it, download it, or open a post on X.

## Rebuild it

```
pip install pymupdf
build/build.sh
```

`build/fetch_sources.sh` downloads the source PDFs from govinfo.gov into `src_raw/`
(about 310 MB, most of it the scanned Deschler-Brown volume 16; not kept in git). The parsers write intermediate JSON to `build/data/`
(not kept in git); `assemble.py` writes `site/`.

| File | What it does |
|---|---|
| `build/pdfblocks.py` | Shared PDF helpers: styled lines, baseline merging, hyphen repair |
| `build/parse_hp.py` | House Practice PDF to chapters, sections, tables, figures |
| `build/parse_manual.py` | Manual PDF to a block stream with section anchors from the margin headings |
| `build/parse_prec.py` | Hinds' and Cannon's to chapters and numbered sections |
| `build/parse_desch.py` | Deschler's family and the 2017 Precedents to one unit per section, with numbered headnotes |
| `build/check_links.py` | Fails if any internal link does not resolve |
| `build/crec_index.py` | Looks up the govinfo PDF for each cited Record date; results are kept in `build/crec_index.json` |
| `build/cite.py` | Every citation pattern |
| `build/assemble.py` | Resolves citations, builds backlinks, search data and the site files |
| `site/app.js`, `site/app.css`, `site/index.html` | The reader. Hand-written, not generated |

The sources are U.S. government works published by the Government Publishing Office.
This is an unofficial reading copy; check the official PDF before citing.
