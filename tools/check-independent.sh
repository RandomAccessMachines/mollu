#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/lean-env.sh

# These optional packages stay outside the Lake dependency graph.
directory="$PWD/.tools/checkers"
mkdir -p "$directory" .check

checkout() {
  local source="$1" target="$2" revision="$3"
  if [[ ! -d "$target/.git" ]]; then
    git clone --quiet --no-checkout "$source" "$target"
    git -C "$target" checkout --quiet --detach "$revision"
  fi
  if [[ "$(git -C "$target" rev-parse HEAD)" != "$revision" ]]; then
    printf 'Unexpected revision in %s (expected %s)\n' "$target" "$revision" >&2
    return 1
  fi
}

exporter="$directory/lean4export"
checker="$directory/nanoda"
checkout https://github.com/leanprover/lean4export.git "$exporter" 6f4e21dd70c3c11d7fbd07d39e3192792c657448
checkout https://github.com/robsimmons/nanoda_lib.git "$checker" 68d5ca9db226849b41a6fff59d796ff19d0a8840
(cd "$exporter" && lake build)
(cd "$checker" && cargo build --locked --release --jobs 2)

lake build
lake env lean tools/Audit.lean > .check/axioms.json
python3 tools/check_registry.py --theorems > .check/theorems.txt
theorems=()
while IFS= read -r theorem; do theorems+=("$theorem"); done < .check/theorems.txt
lake env "$exporter/.lake/build/bin/lean4export" Mollu -- "${theorems[@]}" > .check/theorems.ndjson
"$checker/target/release/nanoda_bin" tools/nanoda.json < .check/theorems.ndjson
