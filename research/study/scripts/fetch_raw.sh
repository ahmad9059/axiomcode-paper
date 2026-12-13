#!/usr/bin/env bash
# Fetch the raw inputs at the exact revisions used in the paper and verify them.
#
#   research/study/scripts/fetch_raw.sh
#
# Writes into research/data/raw/. Safe to re-run: existing files are verified,
# not re-downloaded.
set -euo pipefail

RAW="$(cd "$(dirname "$0")/../.." && pwd)/data/raw"
mkdir -p "$RAW"

ARCHIVE_URL="https://github.com/SWE-bench/experiments.git"
ARCHIVE_COMMIT="40f164d5b8f1d249bf95a6df8b74b577fd8e519d"

VERIFIED_REPO="SWE-bench/SWE-bench_Verified"
VERIFIED_REV="78f471bf655a3137b2e8a75af1501690ec009ec3"
VERIFIED_SHA256="030cfd7f2a704c4c0226e7f104c725a3b41230b1d3517f9c915ad7ea5be3fa25"

LITE_REPO="princeton-nlp/SWE-bench_Lite"
LITE_REV="6ec7bb89b9342f664a54a6e0a6ea6501d3437cc2"
LITE_SHA256="7a21f37b8bc179c7db5beeb14e88ac538ba283455c776e6b2535bbfb6e3551b4"

FILE="data/test-00000-of-00001.parquet"

# --- archive -----------------------------------------------------------------
if [[ ! -d "$RAW/swe-bench-experiments/.git" ]]; then
  git clone --no-checkout --depth=1 --filter=blob:none "$ARCHIVE_URL" "$RAW/swe-bench-experiments"
  git -C "$RAW/swe-bench-experiments" sparse-checkout set --no-cone \
    '/evaluation/*/*/metadata.yaml' '/evaluation/*/*/results/results.json' \
    '/evaluation/*/*/per_instance_details.json' '/evaluation/*/*/README.md'
fi
if ! git -C "$RAW/swe-bench-experiments" cat-file -e "$ARCHIVE_COMMIT^{commit}"; then
  git -C "$RAW/swe-bench-experiments" fetch --depth=1 --filter=blob:none origin "$ARCHIVE_COMMIT"
fi
git -C "$RAW/swe-bench-experiments" checkout --quiet "$ARCHIVE_COMMIT"
echo "archive at $(git -C "$RAW/swe-bench-experiments" rev-parse HEAD)"

# --- task metadata -------------------------------------------------------------
fetch() {
  local repo="$1" rev="$2" want="$3" dest="$4"
  mkdir -p "$(dirname "$dest")"
  if [[ ! -f "$dest" ]]; then
    curl -fsSL "https://huggingface.co/datasets/$repo/resolve/$rev/$FILE" -o "$dest"
  fi
  local got
  got="$(sha256sum "$dest" | cut -d' ' -f1)"
  if [[ "$got" != "$want" ]]; then
    echo "checksum mismatch for $dest" >&2
    echo "  expected $want" >&2
    echo "  got      $got" >&2
    exit 1
  fi
  echo "verified $dest"
}

fetch "$VERIFIED_REPO" "$VERIFIED_REV" "$VERIFIED_SHA256" "$RAW/swebench-verified/test.parquet"
fetch "$LITE_REPO" "$LITE_REV" "$LITE_SHA256" "$RAW/swebench-lite/test.parquet"
