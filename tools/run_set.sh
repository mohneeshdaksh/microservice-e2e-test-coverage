#!/bin/bash
# Run one set of test scenarios with labelled traces and branch coverage.
# usage: run_set.sh <label> <test set>/tests [run-order file]
# The run is saved in <test set>/runs/.
# Run it after tools/reset_stack.sh when the run must start from a fresh database.
BASE=$(cd "$(dirname "$0")/.." && pwd)                 # repository root, wherever it is cloned
T=$BASE/systems/${SYSTEM:-trainticket-aitest}         # the system under test
TOOLS=$BASE/tools
RUNNER=$BASE/repositories/aitest-scripts/auth-test-generator
LABEL=$1
SPECS=$([ -n "$2" ] && realpath "$2")
ORDER=$([ -n "$3" ] && realpath "$3")
[ -n "$LABEL" ] && [ -d "$SPECS" ] || { echo "usage: run_set.sh <label> <test set>/tests [run-order file]"; exit 2; }
stop() { echo "STOPPED: $1"; exit 1; }
[ "$(basename "$SPECS")" = "tests" ] || stop "the specs folder must be a test set's tests/ folder"
SET=$(dirname "$SPECS")

# the order of the scenarios: the order file if given (comments skipped, ':' becomes '_'), else alphabetical
if [ -n "$ORDER" ]; then
  [ -f "$ORDER" ] || stop "order file not found"
  IDS=$(grep -v '^#' "$ORDER" | tr -d '\r' | tr -d ' ' | grep . | tr ':' '_')
else
  IDS=$(cd "$SPECS" && ls scn_*.json | sed 's/\.json$//' | LC_ALL=C sort)
fi
n_ids=$(echo "$IDS" | wc -l | tr -d ' ')
n_specs=$(ls "$SPECS"/scn_*.json | wc -l | tr -d ' ')
for ID in $IDS; do [ -f "$SPECS/$ID.json" ] || stop "no test file for $ID"; done
[ "$n_ids" = "$n_specs" ] || stop "order has $n_ids scenarios but the folder has $n_specs"

# checks before anything is sent
grep -q "traceparent" "$RUNNER/src/executor/test-executor.ts" || stop "the runner has no traceparent change"
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:8888/api/v1/users/login -H "Content-Type: application/json" -d '{"username":"admin","password":"222222"}')
[ "$code" = "200" ] || stop "admin login returned $code (reset the stack first)"

RUN=$SET/runs/run_$(date -u +%Y%m%d_%H%M%S)_$LABEL
mkdir -p "$RUN/runner/generated-tests" "$RUN/jacoco"
cp "$SPECS"/scn_*.json "$RUN/runner/generated-tests/"
echo "$IDS" > "$RUN/scenario_order.txt"
{
  echo "label: $LABEL"
  echo "specs: $SPECS"
  echo "order: ${ORDER:-alphabetical}"
  echo "started_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "train-ticket-aitest commit: $(git -C $BASE/repositories/train-ticket-aitest rev-parse HEAD)"
  echo "aitest-scripts commit: $(git -C $BASE/repositories/aitest-scripts rev-parse HEAD) (plus patches/runner-traceparent.patch)"
  echo "database container created: $(docker inspect mysql_db --format '{{.Created}}')"
} > "$RUN/meta.txt"
echo "run folder: $RUN   ($n_ids scenarios)"

"$TOOLS/jacoco.sh" reset || stop "could not reset JaCoCo on all 21 services"

echo "scenario,start_utc,end_utc,runner_exit" > "$RUN/timeline.csv"
cd "$RUNNER" || stop "runner folder missing"
i=0
for ID in $IDS; do
  i=$((i+1))
  S=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
  OUTPUT_DIR="$RUN/runner" TRACE_LOG="$RUN/trace_ids.csv" TRACE_SCENARIO="$ID" \
    npm run execute --silent -- --scenario-id "$ID" --base-url http://localhost:8888 > "$RUN/$ID.log" 2>&1
  rc=$?
  E=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
  echo "$ID,$S,$E,$rc" >> "$RUN/timeline.csv"
  printf '  %2d/%d %-70s %s\n' "$i" "$n_ids" "$ID" "$(grep -o 'Summary: [0-9]*/[0-9]* passed' "$RUN/$ID.log" | sed 's/Summary: //')"
  sleep 1
done

sleep 15
"$TOOLS/jacoco.sh" dump "$RUN/jacoco"
"$TOOLS/jacoco.sh" report "$RUN/jacoco" "$T/static-analysis/jars"
python3 -I "$TOOLS/export_traces.py" "$RUN"
echo "reconnecting calls across services:"
python3 -I "$TOOLS/repair_links.py" repair "$RUN/traces_raw" "$RUN/traces"
echo "finished_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$RUN/meta.txt"

echo "== totals"
echo "scenarios without a result summary: $(for ID in $IDS; do grep -q 'Summary:' "$RUN/$ID.log" || echo x; done | wc -l | tr -d ' ')"
echo "cases passed (runner's own check): $(grep -h -o 'Summary: [0-9]*/[0-9]*' "$RUN"/scn_*.log | awk '{split($2,a,"/"); p+=a[1]; t+=a[2]} END{print p" of "t}')"
echo "labelled requests sent: $(wc -l < "$RUN/trace_ids.csv" | tr -d ' ')"
echo "'Failed to get token' warnings: $(cat "$RUN"/scn_*.log | grep -c 'Failed to get token')"
echo "run folder: $RUN"
