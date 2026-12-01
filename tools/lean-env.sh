# Sourced by local verification scripts. A standard system Elan works too.
if ! command -v lake >/dev/null && test -x "$PWD/.tools/elan/bin/lake"; then
  export ELAN_HOME="$PWD/.tools/elan"
  export PATH="$ELAN_HOME/bin:$PATH"
fi
