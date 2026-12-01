#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/lean-env.sh

modules=()
while IFS= read -r module; do modules+=("$module"); done < <(
  awk '$1 == "import" && $2 ~ /^Mathlib[.]/ { print $2 }' Mollu.lean Mollu/*.lean | sort -u
)
lake exe cache get "${modules[@]}"
