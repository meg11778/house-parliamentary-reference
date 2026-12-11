#!/usr/bin/env bash
# Download the source PDFs from govinfo.gov into ../src_raw (not kept in git).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p src_raw/prec src_raw/hman
G=https://www.govinfo.gov/content/pkg
get() { [ -s "$2" ] || curl -fsSL --retry 3 -o "$2" "$1"; }
get "$G/GPO-HPRACTICE-118/pdf/GPO-HPRACTICE-118.pdf" src_raw/GPO-HPRACTICE-118.pdf
mkdir -p src_raw/hman/HMAN-119/pdf
get "$G/HMAN-119/pdf/HMAN-119.pdf" src_raw/hman/HMAN-119/pdf/HMAN-119.pdf
for v in 1 2 3 4 5; do get "$G/GPO-HPREC-HINDS-V$v/pdf/GPO-HPREC-HINDS-V$v.pdf" src_raw/prec/hinds-$v.pdf; done
for v in 6 7 8; do get "$G/GPO-HPREC-CANNONS-V$v/pdf/GPO-HPREC-CANNONS-V$v.pdf" src_raw/prec/cannon-$v.pdf; done
for v in 1 2 3 4 5 6 7 8 9 10-11 12-13 14 15 16 17 18; do get "$G/GPO-HPREC-DESCHLERS-V$v/pdf/GPO-HPREC-DESCHLERS-V$v.pdf" src_raw/prec/deschler-$v.pdf; done
for v in 1 2 3; do get "$G/GPO-HPREC-PRECEDENTS-V$v/pdf/GPO-HPREC-PRECEDENTS-V$v.pdf" src_raw/prec/precedents-$v.pdf; done
ls -la src_raw src_raw/prec
