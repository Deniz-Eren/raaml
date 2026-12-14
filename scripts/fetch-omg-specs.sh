#!/usr/bin/env bash
# Copyright (c) 2026 Deniz Eren <deniz.eren@outlook.com>
# SPDX-License-Identifier: MIT
#
# Fetches the OMG RAAML specification files that this project verifies its
# YAML schemas against, into the local, git-ignored vendor/omg-raaml/,
# directory, and checks them with SHA-256. The files are never committed:
# the OMG specification license forbids posting copies on network computers.
# OMG.org rejects the default curl user agent, so the script sends a browser
# user agent.
# Command: scripts/fetch-omg-specs.sh [--check]
#   (no option)  Download every file that is missing, then verify all files
#                against vendor/omg-raaml/CHECKSUMS.sha256. When the checksum
#                file does not exist yet, generate it from the downloaded
#                files (first import). A file with a wrong checksum is
#                downloaded one more time; a second mismatch is an error.
#   --check      Verify the checksums of the files that are present.
#                Download nothing.
set -euo pipefail
cd "$(dirname "$0")/.."

UA="Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"
BASE="https://www.omg.org/spec/RAAML"
DEST="vendor/omg-raaml"
CHECKSUMS="$DEST/CHECKSUMS.sha256"

# "remote-path|local-name" pairs. The XMI files are the RAAML 20240219
# metamodel packages. CoreRAAML and GeneralRAAML are imports of the FTA and
# FMEA packages, so they are required for a complete verification.
SPECS=(
  "20240219/CoreRAAML.xmi|CoreRAAML.xmi"
  "20240219/CoreRAAMLLib.xmi|CoreRAAMLLib.xmi"
  "20240219/GeneralRAAML.xmi|GeneralRAAML.xmi"
  "20240219/GeneralRAAMLLib.xmi|GeneralRAAMLLib.xmi"
  "20240219/FTA.xmi|FTA.xmi"
  "20240219/FTALib.xmi|FTALib.xmi"
  "20240219/FMEA.xmi|FMEA.xmi"
  "20240219/FMEALib.xmi|FMEALib.xmi"
  "1.1/PDF|RAAML-1.1.pdf"
)

CHECK_ONLY=0
case "${1:-}" in
  --check) CHECK_ONLY=1 ;;
  "") ;;
  -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
  *) echo "error: unknown option: $1" >&2; exit 2 ;;
esac

verify_checksums() {
  (cd "$DEST" && sha256sum --status -c CHECKSUMS.sha256)
}

expected_hash() {
  awk -v n="$1" '$2 == n {print $1}' "$CHECKSUMS" 2>/dev/null || true
}

if [ "$CHECK_ONLY" -eq 1 ]; then
  if [ ! -f "$CHECKSUMS" ]; then
    echo "error: $CHECKSUMS not found" >&2
    exit 1
  fi
  # Missing files are noted, not an error: the reference files are fetched
  # on demand and are not part of the repository.
  missing=0
  for pair in "${SPECS[@]}"; do
    name="${pair##*|}"
    if [ ! -f "$DEST/$name" ]; then
      echo "note: $DEST/$name not fetched yet; run: scripts/fetch-omg-specs.sh"
      missing=1
    fi
  done
  if (cd "$DEST" && sha256sum --status --ignore-missing -c CHECKSUMS.sha256); then
    if [ "$missing" -eq 0 ]; then
      echo "SPECS: all files present and checksums correct"
    else
      echo "SPECS: present files verified; missing files noted above"
    fi
    exit 0
  fi
  echo "error: checksum verification failed for $DEST" >&2
  exit 1
fi

mkdir -p "$DEST"

download() {
  local url="$1" name="$2" tmp
  tmp=$(mktemp "${TMPDIR:-/tmp}/omg-raaml.XXXXXX")
  if ! curl -fsSL --retry 3 --max-time 300 -A "$UA" -o "$tmp" "$url"; then
    echo "error: download failed: $url" >&2
    rm -f "$tmp"
    return 1
  fi
  # Refuse an HTML error page in place of the specification file.
  if head -c 512 "$tmp" | grep -qi '<!doctype html\|<html'; then
    echo "error: $url returned an HTML page, not a specification file" >&2
    rm -f "$tmp"
    return 1
  fi
  mv "$tmp" "$DEST/$name"
  echo "downloaded: $DEST/$name"
}

for pair in "${SPECS[@]}"; do
  remote="${pair%%|*}"
  name="${pair##*|}"
  if [ ! -f "$DEST/$name" ]; then
    download "$BASE/$remote" "$name"
    continue
  fi
  if [ -f "$CHECKSUMS" ]; then
    want=$(expected_hash "$name")
    got=$(sha256sum "$DEST/$name" | awk '{print $1}')
    if [ -n "$want" ] && [ "$want" != "$got" ]; then
      echo "checksum mismatch for $DEST/$name, downloading again" >&2
      download "$BASE/$remote" "$name"
    fi
  fi
done

if [ ! -f "$CHECKSUMS" ]; then
  (cd "$DEST" && sha256sum $(printf '%s\n' "${SPECS[@]##*|}" | tr '\n' ' ') > CHECKSUMS.sha256)
  echo "generated: $CHECKSUMS"
fi

if verify_checksums; then
  echo "SPECS: all files present and checksums correct"
else
  echo "error: checksum verification failed after download" >&2
  exit 1
fi
