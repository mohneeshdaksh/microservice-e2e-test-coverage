"""Service-level method coverage by layer (paper: MC per microservice, then the system-level sum).
Usage: python3 -I per_service.py <methods dir> <executed_methods_tests_only.txt> > per_service.csv
"""
import csv, glob, os, sys

mdir, exe_file = sys.argv[1:3]
exe = {l.strip() for l in open(exe_file) if l.strip()}
w = csv.writer(sys.stdout)
w.writerow(["service", "controller", "service_impl", "repository", "covered", "identified", "percent"])
tc = td = 0
for f in sorted(glob.glob(os.path.join(mdir, "*.controller.txt"))):
    s = os.path.basename(f)[:-len(".controller.txt")]
    cells, c_sum, d_sum = [], 0, 0
    for layer in ("controller", "service_impl", "repository"):
        d = {x.strip() for x in open(os.path.join(mdir, "%s.%s.txt" % (s, layer))) if x.strip()}
        c = len(d & exe)
        cells.append("%d/%d" % (c, len(d)))
        c_sum += c
        d_sum += len(d)
    tc += c_sum
    td += d_sum
    w.writerow([s] + cells + [c_sum, d_sum, "%.1f" % (100.0 * c_sum / d_sum if d_sum else 0)])
w.writerow(["SYSTEM (sum)", "", "", "", tc, td, "%.1f" % (100.0 * tc / td)])
