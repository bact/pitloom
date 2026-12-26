# shellcheck shell=bash disable=SC2034

# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

# Sourced by action.yml and pitloom-install.sh; not run directly.
#
# Sets python_bin to the first of python, python3 that exists and is Python 3
# (a Windows Store stub exists on PATH but fails to run; "python" may be 2.x),
# or to "" if none.
# "python" goes first: it is the name a setup-python step or a venv provides
# on every OS, and the only one on Windows.
#
# Also defines:
#   require_python  exit 1 with an ::error:: annotation if python_bin is empty
#   python_text     run python_bin with UTF-8 stdio and without the CR that
#                   Windows Python adds to every line; returns python's own
#                   exit status
#   python_code     python_text of code that imports the standard library only
#   python_module   run a module as "-m" does, none taken from the current
#                   directory
# and takes the empty and "." entries off PATH and PYTHONPATH.
#
# See also: python_probe.py, pitloom-install.sh

# Print the list $1, separated by $2, without an entry that is the current
# directory: an empty one (":lib", from "$PYTHONPATH:lib") or a relative one
# such as ".". Python would run a json.py of the checked-out project, or bash a
# file named python. One that names the workspace in full is the user's choice.
without_current_dir() {
  local rest="$1$2" sep="$2" kept="" entry
  while [ -n "${rest}" ]; do
    entry="${rest%%"${sep}"*}"
    rest="${rest#*"${sep}"}"
    case "${entry}" in
      "") continue ;;
      /* | \\* | ?:*) ;;
      *) if [ "${entry}" -ef . ]; then continue; fi ;;
    esac
    kept="${kept:+${kept}${sep}}${entry}"
  done
  printf '%s' "${kept}"
}

path_separator=":"
case "${OSTYPE:-}" in msys* | cygwin*) path_separator=";" ;; esac
PYTHONPATH=$(without_current_dir "${PYTHONPATH:-}" "${path_separator}")
if [ -n "${PYTHONPATH}" ]; then export PYTHONPATH; else unset PYTHONPATH; fi
# Git Bash writes PATH with ":" on Windows too.
PATH=$(without_current_dir "${PATH}" ":")

python_bin=""
for candidate in python python3; do
  if command -v "${candidate}" >/dev/null 2>&1 \
    && "${candidate}" -c 'import sys; sys.exit(sys.version_info < (3,))' >/dev/null 2>&1; then
    python_bin="${candidate}"
    break
  fi
done

require_python() {
  if [ -z "${python_bin}" ]; then
    echo "::error::No working python found on PATH"
    exit 1
  fi
}

# "-c" takes modules from the current directory first; -I does not, and reads
# no PYTHON* variable, so UTF-8 is asked for here. Standard library only.
python_code() {
  python_text -I -X utf8 -c "$@"
}

python_text() {
  if [ -z "${python_bin}" ]; then
    echo "No working python found on PATH" >&2
    return 127
  fi
  local text status=0
  # Not a pipe into tr: that would hide python's exit status without pipefail.
  text=$(PYTHONIOENCODING=utf-8 "${python_bin}" "$@") || status=$?
  text=${text//$'\r'/}
  if [ -n "${text}" ]; then
    printf '%s\n' "${text}"
  fi
  return "${status}"
}

python_module() {
  "${python_bin}" -c 'import sys; sys.path[:] = [p for p in sys.path if p]; import runpy; m = sys.argv.pop(1); runpy.run_module(m, run_name="__main__", alter_sys=True)' "$@"
}
