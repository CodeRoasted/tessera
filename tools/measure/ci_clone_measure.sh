#!/usr/bin/env bash
# Gate G7: one timed run of the CI clone, called by .github/workflows/ci-clone.yml around an
# actions/checkout step.
#
# Usage: ci_clone_measure.sh mark <subject>
#        ci_clone_measure.sh measure <subject> <default branch> <judge: yes|no>
#
# `mark` empties the checkout directory and stamps the time just before the checkout step; `measure`
# stamps the time just after it, checks refs/remotes/origin/<default branch>, then times the ledger
# fetch and, when judge is yes, `tessr check --tree HEAD` and `tessr system engine stop`. The checkout's time
# is measure's first stamp minus mark's last, so it includes one step boundary on each side; `mark`
# also records the gap between the previous run's last stamp and its own first, one boundary between
# two run steps, published beside it as the control. Every stamp is CLOCK_REALTIME in nanoseconds,
# read on one runner. One line per run is appended to $RUNNER_TEMP/g7/<subject>.tsv and printed with
# the prefix "G7 " for tools/measure/ci_clone_score.py.
set -euo pipefail

now() { date +%s%N; }
first=$(now)

verb=$1
subject=$2
state="$RUNNER_TEMP/g7"
mkdir -p "$state"
dir="$GITHUB_WORKSPACE/g7/$subject"

if [ "$verb" = mark ]; then
  gap=none
  if [ -f "$state/last_end" ]; then
    gap=$(( (first - $(cat "$state/last_end")) / 1000 ))
  fi
  rm -rf "$dir"
  echo "$gap" > "$state/$subject.gap"
  now > "$state/$subject.mark"
  exit 0
fi

default=$3
judge=$4
checkout_us=$(( (first - $(cat "$state/$subject.mark")) / 1000 ))
gap=$(cat "$state/$subject.gap")
run=$(( $( [ -f "$state/$subject.tsv" ] && wc -l < "$state/$subject.tsv" || echo 0 ) + 1 ))
cd "$dir"

if git rev-parse --verify --quiet "refs/remotes/origin/$default" > /dev/null; then
  default_ref=present
else
  default_ref=absent
fi

start=$(now)
set +e
git fetch --no-tags origin '+refs/tessera/alloc/*:refs/tessera/fetched/origin/*' > "$state/fetch.out" 2>&1
fetch_exit=$?
set -e
fetch_us=$(( ($(now) - start) / 1000 ))
ledgers=$(git for-each-ref --format=x refs/tessera/fetched/origin | wc -l)

check_us=none
check_exit=none
stop_us=none
if [ "$judge" = yes ]; then
  start=$(now)
  set +e
  tessr check --tree HEAD > "$state/check.out" 2>&1
  check_exit=$?
  set -e
  check_us=$(( ($(now) - start) / 1000 ))
  start=$(now)
  tessr system engine stop > /dev/null
  stop_us=$(( ($(now) - start) / 1000 ))
fi

line="subject=$subject run=$run checkout_us=$checkout_us boundary_us=$gap default_ref=$default_ref fetch_us=$fetch_us fetch_exit=$fetch_exit ledgers=$ledgers check_us=$check_us check_exit=$check_exit stop_us=$stop_us head=$(git rev-parse HEAD)"
echo "$line" >> "$state/$subject.tsv"
echo "G7 $line"
if [ "$fetch_exit" != 0 ]; then cat "$state/fetch.out"; fi
if [ "$check_exit" != none ] && [ "$check_exit" != 0 ]; then cat "$state/check.out"; fi
now > "$state/last_end"
