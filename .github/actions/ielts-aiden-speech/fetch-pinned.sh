#!/usr/bin/env bash
set -euo pipefail
output=$1
digest=$2
shift 2
verified() { [[ -f "$1" ]] && echo "$digest  $1" | sha256sum --check --status; }
if verified "$output"; then exit 0; fi
mkdir -p "$(dirname "$output")"
partial="$output.part"
trap 'rm -f -- "$partial"' EXIT
for url in "$@"; do
  if curl --fail --silent --show-error --location --retry 2 --connect-timeout 15 --max-time 600 \
       -H 'Accept: application/octet-stream' "$url" -o "$partial" && verified "$partial"; then
    mv "$partial" "$output"
    exit 0
  fi
done
echo "Could not obtain verified $(basename "$output") from either release endpoint" >&2
exit 1
