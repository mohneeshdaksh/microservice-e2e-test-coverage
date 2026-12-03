"""Branch (if/else) coverage from JaCoCo XML reports.
A 'decision' is a source line with branches. It is fully tested when every outcome ran, partly tested
when only some outcomes ran, and not reached when none ran.
Several folders can be given (one per run); their results are merged per decision line.
Usage: python3 -I branch_coverage.py <jacoco dir> [more jacoco dirs]
Note: JaCoCo counts everything a service ran in the measured window, including the runner's logins.
"""
import collections, glob, os, sys
import xml.etree.ElementTree as ET

LAYERS = ("controller", "service_impl")


def layer_of(package):
    if package.endswith("/controller"):
        return "controller"
    if package.endswith("/service/impl"):
        return "service_impl"
    return None


decisions = {}                     # (service, package/File.java, line) -> [total outcomes, best covered, layer, method]
merged_note = len(sys.argv) > 2
for folder in sys.argv[1:]:
    for path in glob.glob(os.path.join(folder, "*.xml")):
        service = os.path.basename(path)[:-4]
        for package in ET.parse(path).getroot().findall("package"):
            layer = layer_of(package.get("name"))
            if layer is None:
                continue
            starts = collections.defaultdict(list)
            for cls in package.findall("class"):
                for method in cls.findall("method"):
                    if method.get("line"):
                        starts[cls.get("sourcefilename")].append((int(method.get("line")), method.get("name")))
            for source in package.findall("sourcefile"):
                for line in source.findall("line"):
                    missed, covered = int(line.get("mb", 0)), int(line.get("cb", 0))
                    if missed + covered == 0:
                        continue
                    number = int(line.get("nr"))
                    before = [s for s in starts[source.get("name")] if s[0] <= number]
                    method = max(before)[1] if before else "?"
                    key = (service, "%s/%s" % (package.get("name"), source.get("name")), number)
                    old = decisions.get(key)
                    # merging runs: JaCoCo XML does not say WHICH outcomes ran, so keep the best single run (a lower bound)
                    if old is None or covered > old[1]:
                        decisions[key] = [missed + covered, covered, layer, method]


def state(total, covered):
    return "all" if covered == total else ("some" if covered else "none")


def summary(items):
    c = collections.Counter(state(d[0], d[1]) for d in items)
    reached = c["all"] + c["some"]
    return (len(items), c["all"], c["some"], c["none"], reached,
            100.0 * c["all"] / reached if reached else 0.0, sum(d[1] for d in items), sum(d[0] for d in items))


HEAD = "%-26s %9s %9s %9s %9s %26s %20s" % ("", "decisions", "all sides", "some", "not run", "reached with all sides", "branch outcomes")


def show(title, items):
    n, every, some, none, reached, pct, cov, tot = summary(items)
    print("%-26s %9d %9d %9d %9d %17d/%-4d %4.0f%% %10d/%-5d %4.1f%%"
          % (title, n, every, some, none, every, reached, pct, cov, tot, 100.0 * cov / tot if tot else 0))


if merged_note:
    print("(several runs merged by keeping each decision's best single run: outcome counts are a lower bound)")
print(HEAD)
for layer in LAYERS:
    show(layer, [d for d in decisions.values() if d[2] == layer])
show("SYSTEM", list(decisions.values()))
print()
print("per service (only services where a decision was reached):")
print(HEAD)
by_service = collections.defaultdict(list)
for key, d in decisions.items():
    by_service[key[0]].append(d)
for service in sorted(by_service):
    if any(d[1] for d in by_service[service]):
        show(service, by_service[service])
print()
print("partly tested decisions (some outcomes ran, others never did):")
for key, d in sorted(decisions.items()):
    if state(d[0], d[1]) == "some":
        print("   %-26s %s:%d  in %s  (%d of %d outcomes)" % (key[0], key[1].split("/")[-1], key[2], d[3], d[1], d[0]))
