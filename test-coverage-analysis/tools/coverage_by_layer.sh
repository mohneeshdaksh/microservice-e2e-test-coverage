#!/bin/bash
# usage: coverage_by_layer.sh <executed_methods.txt> <methods dir>
EXE=$1; M=$2; td=0; tc=0
for L in controller service_impl repository; do
  case $L in controller) P='\.controller\.';; service_impl) P='\.service\.impl\.';; repository) P='\.repository\.';; esac
  cat $M/*.$L.txt | sort -u > /tmp/den_$L.txt
  grep -E "$P" $EXE | sort -u > /tmp/exe_$L.txt
  d=$(wc -l < /tmp/den_$L.txt); c=$(comm -12 /tmp/den_$L.txt /tmp/exe_$L.txt | wc -l); x=$(comm -13 /tmp/den_$L.txt /tmp/exe_$L.txt | wc -l)
  awk -v n=$L -v c=$c -v d=$d -v x=$x 'BEGIN{printf "%-13s %4d / %4d = %5.1f%%  (executed but undeclared: %d)\n", n, c, d, 100*c/d, x}'
  td=$((td+d)); tc=$((tc+c))
done
awk -v c=$tc -v d=$td 'BEGIN{printf "%-13s %4d / %4d = %5.1f%%\n", "ALL", c, d, 100*c/d}'
