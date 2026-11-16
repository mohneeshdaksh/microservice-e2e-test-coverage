#!/bin/bash
# usage: make_results.sh <run_folder> <out_folder>
BASE=$HOME/research-assistant-work/test-coverage-analysis
T=$BASE/trainticket-aitest; TOOLS=$BASE/tools
RUN=$1; OUT=$2; mkdir -p $OUT
IN=$T/static/output/input.txt; M=$T/static/methods; ENV=$BASE/repositories/train-ticket-aitest/.env
grep '^com\.cloudhubs\.trainticket\.' $RUN/executed_methods_tests_only.txt > $OUT/executed_methods_tests_only.txt
EXE=$OUT/executed_methods_tests_only.txt
{ echo "### method coverage, all services"; $TOOLS/coverage_by_layer.sh $EXE $M
  echo; echo "### method coverage, only the services the tests touched"; $TOOLS/coverage_scoped.sh $EXE $M; } > $OUT/method_coverage.txt
python3 -I $TOOLS/reachability.py $IN $M $EXE > $OUT/reachability.txt
python3 -I $TOOLS/path_coverage.py $RUN $IN $ENV > $OUT/path_coverage.txt
python3 -I $TOOLS/crud_coverage.py $IN $EXE > $OUT/crud_coverage.txt
python3 -I $TOOLS/uncovered_reachable.py $IN $EXE > $OUT/uncovered_reachable.txt
python3 -I $TOOLS/per_scenario.py $RUN > $OUT/per_scenario.csv
cp $RUN/timeline.csv $OUT/
ls -l $OUT
