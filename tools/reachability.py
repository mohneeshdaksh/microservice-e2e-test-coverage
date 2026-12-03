"""Method coverage against all methods, against methods reachable from any controller, and against
methods reachable from the controllers the tests reached (static call graph, with cross-service links).
Usage: python3 -I reachability.py <static_input_txt> <methods dir> <executed_methods_tests_only.txt>
"""
import glob, os, sys
from collections import defaultdict, deque

static_file, mdir, exe_file = sys.argv[1:4]


def norm(name):
    cls, _, m = name.rpartition(".")
    pkg, _, c = cls.rpartition(".")
    if pkg.endswith(".impl"):
        pkg = pkg[:-5]
    if c.endswith("Impl"):
        c = c[:-4]
    return f"{pkg}.{c}.{m}"


edges = defaultdict(set)
for line in open(static_file):
    el = [norm(x) for x in line.strip().split(":") if x and "RestTemplate" not in x and "restTemplate" not in x]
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


den = {}
for L in ("controller", "service_impl", "repository"):
    s = set()
    for f in glob.glob(os.path.join(mdir, "*." + L + ".txt")):
        s |= {norm(x.strip()) for x in open(f) if x.strip()}
    den[L] = s
exe = {norm(x.strip()) for x in open(exe_file) if x.strip()}

tested_ctrl = exe & den["controller"]
views = [("ALL methods", None), ("reachable from ANY controller", reach(den["controller"])),
         ("reachable from the %d controllers the tests reached" % len(tested_ctrl), reach(tested_ctrl))]
for title, R in views:
    print("==", title)
    td = tc = 0
    for L in ("controller", "service_impl", "repository"):
        d = den[L] if R is None else den[L] & R
        c = exe & d
        td += len(d)
        tc += len(c)
        print("   %-13s %4d / %4d = %5.1f%%" % (L, len(c), len(d), 100.0 * len(c) / len(d) if d else 0))
    print("   %-13s %4d / %4d = %5.1f%%" % ("ALL", tc, td, 100.0 * tc / td if td else 0))
