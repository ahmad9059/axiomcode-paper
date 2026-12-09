#!/usr/bin/env bash
# Append a reference stub to paper/bibliography/references.bib.
#
# Usage:
#   ./scripts/new-ref.sh <citation-key> "<Title>" [year] [venue]
#
# Example:
#   ./scripts/new-ref.sh smith2025agents "Agents for Code" 2025 ICSE
#
# The stub is incomplete on purpose: fill in the authors and venue, then
# run `make bibcheck`.
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "usage: $0 <key> \"<Title>\" [year] [venue]" >&2
  exit 1
fi

key="$1"; title="$2"; year="${3:-$(date +%Y)}"; venue="${4:-}"
bib="$(cd "$(dirname "$0")/.." && pwd)/paper/bibliography/references.bib"

if grep -q "@[a-zA-Z]*{${key}," "$bib"; then
  echo "error: key '${key}' already exists in ${bib}" >&2
  exit 1
fi

cat >>"$bib" <<EOF

@inproceedings{${key},
  author    = {TODO, Author},
  title     = {${title}},
  booktitle = {${venue}},
  year      = {${year}},
}
EOF

echo "Added '${key}' to ${bib}"
echo "Remember to fill in the authors and verify the venue."
