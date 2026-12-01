#!/bin/sh
# Extracts the text of Walmart's public Global Travel and Expenses Guidelines PDF into policy/guidelines.txt, once,
# with the PDF's SHA-256 beside it (ADR-006 step 1). The quotes in policy/rules.yaml are checked against this text by
# scripts/check-sources.ts. Needs pdftotext (poppler). Refuses a PDF whose fingerprint changed: then the rules need a
# fresh read, not a silent re-extract (PRD Dependencies: the PDF stays public and unchanged, checked at release).
set -eu
cd "$(dirname "$0")/.."
URL='https://one.walmart.com/content/dam/gts-spark/home/company/policies/policies-documents/travel/Global-Travel-and-Expenses-Guidelines.pdf'
WANT='bebd892d7fb010eb9b5a6f222c8beed119cfc32ad48b5f292f0c01ce07f03a74'   # first read 2026-11-23 (frame-problem run report)
tmp=$(mktemp -d)
curl -sS -L --fail --max-time 60 -o "$tmp/g.pdf" "$URL"
got=$(shasum -a 256 "$tmp/g.pdf" | cut -d' ' -f1)
if [ "$got" != "$WANT" ]; then echo "The guidelines PDF changed: SHA-256 $got, expected $WANT. Re-read the rules first."; exit 1; fi
pdftotext "$tmp/g.pdf" policy/guidelines.txt
printf '%s  %s\n' "$got" "$URL" > policy/guidelines.sha256
echo "policy/guidelines.txt written from the PDF with SHA-256 $got"
