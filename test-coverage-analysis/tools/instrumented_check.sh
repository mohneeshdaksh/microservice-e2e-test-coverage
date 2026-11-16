#!/bin/bash
# usage: instrumented_check.sh <repo .env> <methods dir>
ENV=$1; M=$2
for f in $M/ts-*.controller.txt; do
  s=$(basename $f .controller.txt)
  V="$(echo $s | tr a-z- A-Z_)_OTEL_INSTRUMENTATION_METHODS_INCLUDE"
  grep "^$V=" $ENV | cut -d= -f2- | tr ';' '\n' | sed -E 's/^(.*)\[(.*)\]$/\1 \2/' | awk 'NF==2{n=split($2,a,","); for(i=1;i<=n;i++) print $1"."a[i]}' | sort -u > /tmp/instr_$s.txt
  for L in controller service_impl repository; do
    d=$(wc -l < $M/$s.$L.txt); t=$(comm -12 $M/$s.$L.txt /tmp/instr_$s.txt | wc -l)
    echo "$s $L declared=$d listed=$t"
  done
done
