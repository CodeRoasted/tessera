#!/usr/bin/env bash
# The CI entry point's steps 1 to 6, one per phase, run in order by action.yml at this
# repository's root, under bash on every runner (Git Bash on Windows). Each phase but `stop` exits non-zero to fail the
# job; `stop` is clean-up, and prints any failure of `tessr system engine stop` as a workflow warning and succeeds;
# `judge` prints each finding a second time as a workflow command and exits with tessr check's code, except
# that under `on-findings: report` an exit 1 (findings) listing no E-CONFIG-* code is printed with a count line and
# exits 0 (CI severity). On a pull request it writes the output `look`, what a reviewer is asked to look at, whatever it
# exits with.
#
# Environment: RUNNER_OS, RUNNER_TEMP, GITHUB_PATH, GITHUB_EVENT_NAME and GITHUB_OUTPUT (set by the runner), TESSERA_ACTION_PATH (the
# Action's checkout), TESSERA_REMOTE, TESSERA_TREE and TESSERA_ON_FINDINGS (the inputs `remote`, `tree` and
# `on-findings`).
set -euo pipefail

if [ "${RUNNER_OS:-}" = "Windows" ]; then
  interpreter=python
  venv="$(cygpath -m "${RUNNER_TEMP}")/tessera-action-venv"
  venv_scripts="$venv/Scripts"
  venv_python="$venv_scripts/python.exe"
else
  interpreter=python3
  venv="${RUNNER_TEMP:-/tmp}/tessera-action-venv"
  venv_scripts="$venv/bin"
  venv_python="$venv_scripts/python"
fi

inputs() {
  case "$TESSERA_ON_FINDINGS" in
    fail | report) ;;
    *) printf "tessr: on-findings is fail or report; found '%s'.\n" "$TESSERA_ON_FINDINGS"; exit 1 ;;
  esac
}

install() {
  if ! command -v "$interpreter" > /dev/null; then
    echo "tessr: needs Python 3.12 or later; found no ${interpreter} on PATH."
    exit 1
  fi
  local found code=0
  found="$("$interpreter" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])')" || code=$?
  if [ "$code" -ne 0 ] || [ -z "$found" ]; then
    echo "tessr: needs Python 3.12 or later; ${interpreter} exited ${code} without printing a Python version."
    exit 1
  fi
  if ! "$interpreter" -c 'import sys; sys.exit(sys.version_info < (3, 12))'; then
    echo "tessr: needs Python 3.12 or later; found Python ${found}."
    exit 1
  fi
  "$interpreter" -m venv "$venv"
  if [ ! -f "$venv_python" ]; then
    echo "tessr: the virtual environment holds no interpreter at ${venv_python}."
    exit 1
  fi
  "$venv_python" -m pip install --quiet --disable-pip-version-check "$TESSERA_ACTION_PATH"
  if [ "${RUNNER_OS:-}" = "Windows" ]; then
    cygpath -w "$venv_scripts" >> "$GITHUB_PATH"
  else
    echo "$venv_scripts" >> "$GITHUB_PATH"
  fi
  "$venv_python" -c 'from importlib.metadata import version; from tessr.foundation.wire import build_digest
print("tessr " + version("tessr") + ", build " + build_digest())'
}

remote() {
  if [ "$TESSERA_REMOTE" != "origin" ]; then
    git remote add "$TESSERA_REMOTE" "$(git remote get-url origin)"
  fi
  # git remote set-head --auto records only a branch already fetched, and a pull request's checkout holds none
  # (refs/remotes/pull/<n>/merge alone): fetch the branch the remote's HEAD names first, for every name.
  local listing target name branch=""
  listing="$(git ls-remote --symref "$TESSERA_REMOTE" HEAD)"
  while IFS=$'\t' read -r target name; do
    if [ "$name" = "HEAD" ] && [ "${target#ref: refs/heads/}" != "$target" ]; then
      branch="${target#ref: refs/heads/}"
    fi
  done <<< "$listing"
  if [ -z "$branch" ]; then
    echo "tessr: the remote ${TESSERA_REMOTE}'s HEAD names no branch; make the default branch the remote's HEAD."
    exit 1
  fi
  git fetch --no-tags "$TESSERA_REMOTE" "+refs/heads/${branch}:refs/remotes/${TESSERA_REMOTE}/${branch}"
  git remote set-head "$TESSERA_REMOTE" --auto
}

ledgers() {
  tessr system fetch
}

judge() {
  local code=0 report
  tessr check --tree "$TESSERA_TREE" --fetched || code=$?
  report="$(tessr check --tree "$TESSERA_TREE" --fetched --json)" || true
  printf '%s' "$report" | "$venv_python" "$TESSERA_ACTION_PATH/ci/annotate.py"
  if [ "${GITHUB_EVENT_NAME:-}" = "pull_request" ] && [ -n "${GITHUB_OUTPUT:-}" ]; then
    printf 'look=%s\n' "$(printf '%s' "$report" | "$venv_python" "$TESSERA_ACTION_PATH/ci/annotate.py" --look)" >> "$GITHUB_OUTPUT"
  fi
  echo "tessr check --tree ${TESSERA_TREE} exited ${code}"
  if [ "$code" -eq 1 ] && [ "$TESSERA_ON_FINDINGS" = "report" ] \
    && [ "$(printf '%s' "$report" | "$venv_python" "$TESSERA_ACTION_PATH/ci/annotate.py" --configuration)" = "0" ]; then
    local count
    count="$(printf '%s' "$report" | "$venv_python" "$TESSERA_ACTION_PATH/ci/annotate.py" --count)"
    if [ "$count" = "1" ]; then
      echo "tessera: 1 finding reported, not failing (on-findings: report)"
    else
      echo "tessera: ${count} findings reported, not failing (on-findings: report)"
    fi
    exit 0
  fi
  exit "$code"
}

stop() {
  local code=0 said
  said="$(tessr system engine stop 2>&1)" || code=$?
  if [ "$code" -eq 0 ]; then
    printf '%s\n' "$said"
    return 0
  fi
  said="${said//'%'/%25}"
  said="${said//$'\r'/%0D}"
  said="${said//$'\n'/%0A}"
  printf '::warning title=tessr system engine stop::tessr system engine stop exited %s: %s\n' "$code" "$said"
}

case "${1:-}" in
  inputs | install | remote | ledgers | judge | stop) "$1" ;;
  *) echo "usage: action.sh inputs|install|remote|ledgers|judge|stop" >&2; exit 2 ;;
esac
