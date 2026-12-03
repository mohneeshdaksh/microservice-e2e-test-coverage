"""CRUD-type coverage of repository methods, from the static call graph and the executed methods.
Usage: python3 -I crud_coverage.py <static_input_txt> <executed_methods_tests_only.txt>
"""
import re, sys
from collections import defaultdict, deque

static_file, exe_file = sys.argv[1:3]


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


def reach(starts):
    seen, q = set(starts), deque(starts)
    while q:
        n = q.popleft()
        for m in edges.get(n, ()):
            if m not in seen:
                seen.add(m)
                q.append(m)
    return seen


def op(n):
    m = n.rsplit(".", 1)[1]
    if re.match(r"(delete|remove)", m):
        return "DELETE"
    if re.match(r"(save|insert|add|create|update|merge|persist)", m):
        return "CREATE/UPDATE (save)"
    return "RETRIEVE"


ctrl = {n for n in nodes if ".controller." in n}
repo = {n for n in nodes if ".repository." in n}
exe = {norm(x.strip()) for x in open(exe_file) if x.strip()}
tested = exe & ctrl
for title, R in [("repository methods called anywhere in the static graph", None),
                 ("... reachable from any controller", reach(ctrl)),
                 ("... reachable from the controllers the tests reached", reach(tested))]:
    d = repo if R is None else repo & R
    print("==", title)
    for o in ("RETRIEVE", "CREATE/UPDATE (save)", "DELETE"):
        dd = {n for n in d if op(n) == o}
        cc = dd & exe
        print("   %-22s %4d / %4d = %5.1f%%" % (o, len(cc), len(dd), 100.0 * len(cc) / len(dd) if dd else 0))
