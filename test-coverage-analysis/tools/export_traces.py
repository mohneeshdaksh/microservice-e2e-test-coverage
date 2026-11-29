"""Fetch every labelled test trace from Jaeger by its id; write one file per scenario into traces_raw/,
and the list of executed project methods.
Usage: python3 -I export_traces.py <run folder> [jaeger base url]
"""
import collections, csv, json, os, sys, time
import urllib.error, urllib.request

PREFIX = "com.cloudhubs.trainticket."
run = sys.argv[1]
base = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:16686/jaeger/ui"

ids = collections.OrderedDict()          # scenario -> [(role, method, trace id)]
for row in csv.reader(open(os.path.join(run, "trace_ids.csv"))):
    if len(row) == 4:
        ids.setdefault(row[0], []).append((row[1], row[2], row[3]))
wanted = [t for cases in ids.values() for _, _, t in cases]


def fetch(tid):
    try:
        with urllib.request.urlopen("%s/api/traces/%s" % (base, tid), timeout=30) as reply:
            data = json.load(reply).get("data") or []
            return data[0] if data else None
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


found, grew = {}, 0
for attempt in range(5):
    todo = [t for t in wanted if t not in found]
    if not todo:
        break
    if attempt:
        time.sleep(5)
    for tid in todo:
        trace = fetch(tid)
        if trace:
            found[tid] = trace

# second pass: records can arrive late, so ask again and keep the fuller copy
time.sleep(10)
for tid in list(found):
    again = fetch(tid)
    if again and len(again["spans"]) > len(found[tid]["spans"]):
        found[tid] = again
        grew += 1

os.makedirs(os.path.join(run, "traces_raw"), exist_ok=True)
methods, missing = set(), []
for sid, cases in ids.items():
    data = []
    for role, method, tid in cases:
        trace = found.get(tid)
        if trace is None:
            missing.append((sid, role, tid))
            continue
        trace["x_role"] = role
        data.append(trace)
        for span in trace["spans"]:
            tags = {t["key"]: t["value"] for t in span["tags"]}
            if tags.get("code.namespace", "").startswith(PREFIX) and "code.function" in tags:
                methods.add(tags["code.namespace"] + "." + tags["code.function"])
    json.dump({"data": data}, open(os.path.join(run, "traces_raw", sid + ".json"), "w"))
for name in ("executed_methods.txt", "executed_methods_tests_only.txt"):   # same content: all traces are test traces
    with open(os.path.join(run, name), "w") as out:
        out.writelines(m + "\n" for m in sorted(methods))

print("traces asked: %d, found: %d, missing: %d, grew on second look: %d" % (len(wanted), len(found), len(missing), grew))
for sid, role, tid in missing[:15]:
    print("   missing: %s %s %s" % (sid, role, tid))
print("executed project methods: %d" % len(methods))
