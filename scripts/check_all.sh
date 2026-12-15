#!/usr/bin/env bash
# The quick check before a push: pytest, site build, npm run check. GitHub repeats it with every product.
# Usage (Git Bash, from the repo root): bash scripts/check_all.sh [site]      (`site`: no Python file changed, skip pytest)
# Prints the tail of any failing step and a one-line summary; exit code 0 only if all pass.
cd "$(dirname "$0")/.." || exit 1
export PATH="/c/Program Files/nodejs:/c/Program Files/GitHub CLI:$PATH"
PY=".venv/Scripts/python.exe"; [ -x "$PY" ] || PY=python
export MTGEV_SAMPLE="${MTGEV_SAMPLE:-1}" # ~220 products, ~20 s build (DECISIONS 96); MTGEV_SAMPLE=0 for every product
LOG="${TMPDIR:-/tmp}/mtgev_check_$$"; mkdir -p "$LOG"; trap 'rm -rf "$LOG"' EXIT # logs are printed on failure
res=()
run() { # name, command...
  local name=$1; shift
  if "$@" >"$LOG/$name.log" 2>&1; then res+=("$name OK"); else res+=("$name FAIL"); echo "--- $name failed, last lines:"; tail -n 20 "$LOG/$name.log"; fail=1; fi
}
fail=0
[ "$1" = site ] || run pytest "$PY" -m pytest -q
run build bash -c "cd site && npm run build"
run check bash -c "cd site && npm run check"
echo "SUMMARY: ${res[*]}"
exit $fail
