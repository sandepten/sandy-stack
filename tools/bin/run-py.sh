#!/usr/bin/env bash
# run-py: execute Python from a script file or stdin without inline -c quoting.
#
# Helpful under zsh (e.g. Antigravity, where parens/quoting can bite), and
# refuses piped JSON aimed at stdin instead of a script file.
# OpenCode runs Bash 5.3, so inline one-liners are no longer blocked there.
#
# Usage:
#   run-py script.py [args...]   run a file; stdin still reaches the script,
#                                so `curl ... | run-py parse.py` works
#   run-py < script.py            run a script from stdin
# Stdin starting with JSON is refused: pass the script as a file and redirect
# the data into it instead.
# Temp files land in $RUN_PY_TMPDIR, $TMPDIR, or /tmp, in that order,
# and are removed on exit.
set -euo pipefail

if [[ $# -ge 1 && -f "${1:-}" ]]; then
  exec python3 "$@"
fi
if [[ $# -eq 0 && -t 0 ]]; then
  sed -n '2,14p' "$0"
  exit 0
fi

tmpdir="${RUN_PY_TMPDIR:-${TMPDIR:-/tmp}}"
# BSD mktemp requires the Xs at the very end; Python runs any suffix.
tmp="$(mktemp "${tmpdir}/run-py.XXXXXX")"
trap 'rm -f "$tmp"' EXIT
if [[ $# -eq 0 ]]; then
  # A JSON first line means piped data was aimed at stdin instead of a script.
  IFS= read -r first_line || true
  trimmed="${first_line#"${first_line%%[![:space:]]*}"}"
  case "$trimmed" in
    '['*|'{'*)
      echo 'run-py: stdin looks like JSON data, not a Python script.' >&2
      echo 'Write the data to a file and pass the script as a file: cmd > data.json; tools/bin/run-py.sh parse.py < data.json' >&2
      exit 2
      ;;
  esac
  {
    printf '%s\n' "$first_line"
    cat
  } > "$tmp"
else
  cat > "$tmp"
fi
# No exec here: the EXIT trap owns cleanup and exec would skip it.
python3 "$tmp" "$@"
