#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
output="${1:-"$root/dist/inkwell.zip"}"
output_dir="$(dirname "$output")"
mkdir -p "$output_dir"
output="$(cd "$output_dir" && pwd)/$(basename "$output")"

python3 "$root/scripts/build_metadata.py" --check
rm -f "$output"

(
  cd "$root/plugins"
  zip -qr "$output" inkwell \
    -x "*/__pycache__/*" "*.pyc" "*.DS_Store"
)

echo "OK: built $output"
