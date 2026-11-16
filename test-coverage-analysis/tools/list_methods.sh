#!/bin/bash
# usage: list_methods.sh <jars dir> <out dir>
# writes <service>.<layer>.txt with one fully-qualified Class.method per line
JARS=$1; OUT=$2; mkdir -p "$OUT"
for j in "$JARS"/*.jar; do
  s=$(basename "$j" .jar)
  for layer in controller service/impl repository; do
    f="$OUT/$s.$(echo $layer | tr / _).txt"; : > "$f"
    for c in $(unzip -l "$j" | awk '{print $4}' | grep "/$layer/.*\.class$" | grep -v '\$' | sed 's/\.class$//; s#/#.#g'); do
      javap -p -cp "$j" "$c" 2>/dev/null | grep '(' | grep -v -E 'lambda\$|static \{\}' | sed -E 's/\(.*//' \
        | awk -v c="$c" -v cs="${c##*.}" '{n=$NF; sub(/.*\./,"",n); if (n!=cs) print c"."n}' >> "$f"
    done
    sort -u "$f" -o "$f"
  done
done
