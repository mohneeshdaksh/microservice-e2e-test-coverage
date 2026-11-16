#!/bin/bash
# usage: make_tracing_env.sh <repo .env> <methods dir>   (prints export lines)
ENV=$1; M=$2
for f in $M/ts-*.controller.txt; do
  s=$(basename $f .controller.txt)
  V="$(echo $s | tr a-z- A-Z_)_OTEL_INSTRUMENTATION_METHODS_INCLUDE"
  orig=$(grep "^$V=" $ENV | cut -d= -f2-)
  [ -z "$orig" ] && continue
  echo "$orig" | tr ';' '\n' | sed -E 's/^(.*)\[(.*)\]$/\1 \2/' | awk 'NF==2{n=split($2,a,","); for(i=1;i<=n;i++) print $1"."a[i]}' | sort -u > /tmp/instr_$s.txt
  cat $M/$s.controller.txt $M/$s.service_impl.txt $M/$s.repository.txt | sort -u | comm -23 - /tmp/instr_$s.txt | grep -E '\.[A-Za-z_][A-Za-z0-9_]*$' > /tmp/gap_$s.txt
  [ -s /tmp/gap_$s.txt ] || continue
  extra=$(awk '{i=match($0,/\.[^.]*$/); c=substr($0,1,i-1); m=substr($0,i+1); if (c in a) a[c]=a[c]","m; else a[c]=m} END{for(c in a) printf "%s[%s];", c, a[c]}' /tmp/gap_$s.txt | sed 's/;$//')
  echo "export $V='${orig%;};$extra'"
done
