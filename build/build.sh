#!/usr/bin/env bash
# Rebuild site/ from the source PDFs. Needs Python 3 and PyMuPDF (pip install pymupdf).
set -euo pipefail
cd "$(dirname "$0")"
./fetch_sources.sh
python3 parse_hp.py
python3 parse_manual.py
python3 parse_prec.py
python3 parse_desch.py
python3 crec_index.py   # looks up only Record dates not already in crec_index.json
rm -f ../site/content/*.js ../site/data/search-*.js
python3 assemble.py
python3 check_links.py
