#!/bin/bash
# Older runner script, used for the first (qwen-v1) runs; run_set.sh replaces it.
# usage: run_and_export.sh [label]
BASE=$(cd "$(dirname "$0")/.." && pwd)                 # repository root, wherever it is cloned
T=$BASE/systems/${SYSTEM:-trainticket-aitest}         # the system under test
SET=$T/test-suites/qwen-v1/set-13
export OUTPUT_DIR=$SET/runs/pilot-runner-output
RUN=$SET/runs/run_$(date -u +%Y%m%d_%H%M%S)${1:+_$1}
mkdir -p $RUN/traces
echo "scenario,start_utc,end_utc" > $RUN/timeline.csv
cd $BASE/repositories/aitest-scripts/auth-test-generator
for f in $OUTPUT_DIR/generated-tests/scn_*.json; do
  ID=$(basename $f .json)
  S=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
  npm run execute --silent -- --scenario-id "$ID" --base-url http://localhost:8888 > $RUN/$ID.log 2>&1
  E=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
  echo "$ID,$S,$E" >> $RUN/timeline.csv
  sleep 5
done
cp -r $OUTPUT_DIR/execution-results $RUN/
sleep 5
tail -n +2 $RUN/timeline.csv | while IFS=, read ID S E; do
  s=$(( $(date -u -d "$S" +%s%6N) - 1000000 ))
  e=$(( $(date -u -d "$E" +%s%6N) + 2000000 ))
  curl -s "http://localhost:16686/jaeger/ui/api/traces?service=tsnewgateway&start=$s&end=$e&limit=1000" > $RUN/traces/$ID.json
done
cat $RUN/traces/*.json | jq -r '.data[].spans[] | (reduce .tags[] as $t ({}; .[$t.key]=$t.value)) | select(."code.namespace" != null) | "\(."code.namespace").\(."code.function")"' | sort -u > $RUN/executed_methods.txt
cat $RUN/traces/*.json | jq -r '.data[] | select(([.spans[] | select((.references|length)==0)] | .[0].operationName) as $r | ($r | test("^(GET|POST|PUT|DELETE|PATCH) ts-")) and ($r != "POST ts-auth-service")) | .spans[] | (reduce .tags[] as $t ({}; .[$t.key]=$t.value)) | select(."code.namespace" != null) | "\(."code.namespace").\(."code.function")"' | sort -u > $RUN/executed_methods_tests_only.txt
echo "run folder: $RUN"
grep -h Summary $RUN/*.log | sort | uniq -c
$BASE/tools/coverage_by_layer.sh $RUN/executed_methods_tests_only.txt $T/static-analysis/methods
