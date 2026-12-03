#!/bin/bash
# JaCoCo helper for every running Java service of the stack.
# usage: jacoco.sh reset                      clear the counters
#        jacoco.sh dump <out dir>             save the counters to <out dir>/<service>.exec
#        jacoco.sh report <out dir> <jars>    turn each .exec into <service>.xml using <jars>/<service>.jar
BASE=$(cd "$(dirname "$0")/.." && pwd)                 # repository root, wherever it is cloned
CLI=$BASE/jacoco/jacococli.jar
MODE=$1; DIR=$2; JARS=$3
ok=0; total=0

if [ "$MODE" = "report" ]; then
  for f in "$DIR"/*.exec; do
    svc=$(basename "$f" .exec); total=$((total+1))
    java -jar "$CLI" report "$f" --classfiles "$JARS/$svc.jar" --xml "$DIR/$svc.xml" > "$DIR/$svc.report.log" 2>&1 && ok=$((ok+1)) || echo "  report failed: $svc"
  done
  echo "jacoco report: $ok of $total services; class mismatch warnings: $(cat "$DIR"/*.report.log | grep -c -i 'does not match')"
  [ "$ok" -eq "$total" ]; exit
fi

[ "$MODE" = "reset" ] || [ "$MODE" = "dump" ] || { echo "usage: jacoco.sh reset | dump <dir> | report <dir> <jars>"; exit 2; }
[ "$MODE" = "dump" ] && mkdir -p "$DIR"
for c in $(docker ps --format '{{.Names}}' | grep '^train-ticket-aitest-ts-' | grep -v 'ui-service' | sort); do
  svc=${c#train-ticket-aitest-}; svc=${svc%-1}; total=$((total+1))
  ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$c")
  if [ "$MODE" = "reset" ]; then
    out=/tmp/jacoco_reset_$USER.exec; extra=--reset
  else
    out=$DIR/$svc.exec; extra=
  fi
  rm -f "$out"   # the JaCoCo tool appends to existing files
  java -jar "$CLI" dump --address "$ip" --port 6300 --destfile "$out" $extra > /dev/null 2>&1 && ok=$((ok+1)) || echo "  $MODE failed: $svc"
done
echo "jacoco $MODE: $ok of $total services"
[ "$total" -eq 21 ] && [ "$ok" -eq 21 ]
