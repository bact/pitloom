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
# and takes the current directory off PYTHONPATH.
#
# See also: python_probe.py, pitloom-install.sh

# An empty entry of PYTHONPATH (":lib", from "$PYTHONPATH:lib") is the current
# directory: the checked-out project, whose json.py Python would run.
drop_current_dir_from_pythonpath() {
  local sep=":" kept="" entry
  case "${OSTYPE:-}" in msys* | cygwin*) sep=";" ;; esac
  local rest="${PYTHONPATH:-}${sep}"
  while [ -n "${rest}" ]; do
    entry="${rest%%"${sep}"*}"
    rest="${rest#*"${sep}"}"
    case "${entry}" in
      "" | . | ./) ;;
      *) kept="${kept:+${kept}${sep}}${entry}" ;;
    esac
  done
  if [ -n "${kept}" ]; then
    export PYTHONPATH="${kept}"
  else
    unset PYTHONPATH
  fi
}
drop_current_dir_from_pythonpath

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
