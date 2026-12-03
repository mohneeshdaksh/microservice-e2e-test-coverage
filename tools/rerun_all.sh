#!/bin/bash
# Rerun the three current test sets, each from a fresh database, with all checks. Stops at the first failure.
BASE=$(cd "$(dirname "$0")/.." && pwd)                 # repository root, wherever it is cloned
T=$BASE/systems/${SYSTEM:-trainticket-aitest}         # the system under test
Q=$T/test-suites/qwen-v5
L=$T/test-suites/llama-v4/breadth-84

ok() { [ "$(grep -c 'NOT STARTED' $1)" = 0 ] && grep -q 'containers running: 30' $1 && grep -q 'invalid tracing-list warnings: 0' $1 && grep -q 'admin login: HTTP 200' $1; }

one() {   # label, test set folder, order file (optional)
  echo "################ $1"
  echo yes | $BASE/tools/reset_stack.sh 2>&1 | tee $T/logs/reset_$1.log
  ok $T/logs/reset_$1.log || { echo "STOPPED: reset checks failed for $1"; exit 1; }
  $BASE/tools/run_set.sh $1 $2/tests $3 2>&1 | tee $T/logs/run_$1.log
  RUN=$(ls -d $2/runs/run_*_$1 | tail -1)
  python3 -I $BASE/tools/compare_expected.py $RUN $2/team-results.csv | tee $RUN/compare_with_team.txt
  python3 -I $BASE/tools/crosscheck_jacoco.py $RUN $T/static-analysis/methods $T/test-suites/baselines/jacoco-logins | tee $RUN/crosscheck_jacoco.txt
  grep -q 'unexplained: 0$' $RUN/crosscheck_jacoco.txt || { echo "STOPPED: JaCoCo saw untraced methods in $1"; exit 1; }
}

# usage: rerun_all.sh [label suffix]    e.g. rerun_all.sh check
X=${1:+-$1}
one A-v5-13$X       $Q/set-13
one B-v5-breadth$X  $Q/breadth-84 $Q/breadth-84/run-order.txt
one L-llama-v4$X    $L            $L/run-order.txt
echo "ALL THREE RUNS FINISHED AND CHECKED"
