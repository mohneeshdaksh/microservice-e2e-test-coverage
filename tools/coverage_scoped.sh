#!/bin/bash
# usage: coverage_scoped.sh <executed_methods.txt> <methods dir>
# like coverage_by_layer.sh, but only for services (jars) where at least one method was executed
EXE=$1; M=$2
touched=$(awk -F. '{print $4}' $EXE | sort -u)
echo "services in scope: $(echo "$touched" | wc -l)  ($(echo $touched))"
td=0; tc=0
for L in controller service_impl repository; do
  : > /tmp/sden_$L.txt
  for f in $M/*.$L.txt; do
    pkg=$(head -1 $f | cut -d. -f4)
    echo "$touched" | grep -qx "$pkg" && cat $f >> /tmp/sden_$L.txt
  done
  sort -u /tmp/sden_$L.txt -o /tmp/sden_$L.txt
  case $L in controller) P='\.controller\.';; service_impl) P='\.service\.impl\.';; repository) P='\.repository\.';; esac
  grep -E "$P" $EXE | sort -u > /tmp/sexe_$L.txt
  d=$(wc -l < /tmp/sden_$L.txt); c=$(comm -12 /tmp/sden_$L.txt /tmp/sexe_$L.txt | wc -l)
  awk -v n=$L -v c=$c -v d=$d 'BEGIN{printf "%-13s %4d / %4d = %5.1f%%\n", n, c, d, 100*c/d}'
  td=$((td+d)); tc=$((tc+c))
done
awk -v c=$tc -v d=$td 'BEGIN{printf "%-13s %4d / %4d = %5.1f%%\n", "ALL (scoped)", c, d, 100*c/d}'
