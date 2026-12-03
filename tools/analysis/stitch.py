"""Repeat the analyzer's RAD joining step in Python (StaticAnalyzerApplication.run), in two variants.
Usage: python3 -I stitch.py <raw paths> <rad_flows.gv> <actual input.txt> <out original> <out fixed>
"""
import collections, re, sys

raw_file, gv_file, actual_file, out_original, out_fixed = sys.argv[1:6]
raw = open(raw_file).read().splitlines()

rad = collections.defaultdict(list)           # client class.method -> servers, in the order RAD listed them
for client, server in re.findall(r'"([^"]+)"\s*->\s*"([^"]+)"', open(gv_file).read()):
    rad[client].append(server)

rest = [s for s in raw if "RestTemplate" in s or "restTemplate" in s]
cache = {}


def containing(server):
    if server not in cache:
        cache[server] = [s for s in raw if server in s]
    return cache[server]


def stitch(fixed):
    result = []
    for s in raw:
        if "RestTemplate" in s or "restTemplate" in s:
            parts = s.split(":")
            current_path = ":".join(parts[:-1])
            current_service = parts[-2]
            matching = []
            for server in rad.get(current_service, []):
                if fixed:
                    matching = matching + containing(server)      # keep the paths of EVERY server
                else:
                    matching = containing(server)                 # original: overwritten on every pass
            result += [current_path + ":" + m for m in matching]
        else:
            result.append(s)
    return result


original, fixed = stitch(False), stitch(True)
actual = open(actual_file).read().splitlines()
open(out_original, "w").write("\n".join(original) + "\n")
open(out_fixed, "w").write("\n".join(fixed) + "\n")
a, o = collections.Counter(actual), collections.Counter(original)
print("raw paths: %d (ending in a RestTemplate call or containing it: %d); RAD callers: %d, links: %d"
      % (len(raw), len(rest), len(rad), sum(map(len, rad.values()))))
print("actual input.txt: %d lines | my copy of the ORIGINAL joining: %d lines" % (len(actual), len(original)))
print("lines only in actual: %d | lines only in my copy: %d" % (sum((a - o).values()), sum((o - a).values())))
print("IDENTICAL" if a == o else "NOT identical")
print("with the fix: %d lines (distinct %d; original distinct %d)" % (len(fixed), len(set(fixed)), len(set(original))))
