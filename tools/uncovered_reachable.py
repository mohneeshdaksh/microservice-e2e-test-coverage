"""Methods reachable (static graph) from the controllers the tests reached, but not executed by the tests.
Usage: python3 -I uncovered_reachable.py <static_input_txt> <executed_methods_tests_only.txt>
"""
import sys
from collections import defaultdict, deque

static_file, exe_file = sys.argv[1:3]
P = "com.cloudhubs.trainticket."


def norm(name):
    cls, _, m = name.rpartition(".")
    pkg, _, c = cls.rpartition(".")
    if pkg.endswith(".impl"):
        pkg = pkg[:-5]
    if c.endswith("Impl"):
        c = c[:-4]
    return f"{pkg}.{c}.{m}"


edges, nodes = defaultdict(set), set()
for line in open(static_file):
    el = [norm(x) for x in line.strip().split(":") if x and "RestTemplate" not in x and "restTemplate" not in x]
    nodes.update(el)
    for a, b in zip(el, el[1:]):
        if a != b:
            edges[a].add(b)
exe = {norm(x.strip()) for x in open(exe_file) if x.strip()}
tested = {n for n in exe if ".controller." in n and n in nodes}
seen, q = set(tested), deque(tested)
while q:
    n = q.popleft()
    for m in edges.get(n, ()):
        if m not in seen:
            seen.add(m)
            q.append(m)
for L in ("controller", "service", "repository"):
    todo = sorted(n for n in seen if "." + L + "." in n and n not in exe)
    print("== %s: reachable but not executed (%d)" % (L, len(todo)))
    for n in todo:
        print("   ", n.replace(P, ""))
