"""Compare the HTTP status of every test case in a run with the statuses in Krisha's result file.
Repeated roles are matched by position (ROLE_USER, ROLE_USER#2, ...).
Usage: python3 -I compare_expected.py <run folder> <her results.csv>
"""
import collections, csv, glob, os, re, sys

run, hers_file = sys.argv[1:3]
LINE = re.compile(r"(PASS|FAIL) ([A-Z_]+)(?: \((\d{3})\)| expected (\d{3}), got (\d{3}))")

ours, runner = {}, collections.Counter()
for path in glob.glob(os.path.join(run, "scn_*.log")):
    sid, seen = os.path.basename(path)[:-4], collections.Counter()
    for kind, role, ok, _expected, got in LINE.findall(open(path, encoding="utf-8").read()):
        seen[role] += 1
        ours[(sid, role, seen[role])] = ok or got
        runner[kind] += 1

rows = list(csv.DictReader(line.replace("\x00", "") for line in open(hers_file, encoding="utf-8-sig")))
same, different, absent, her_fail = 0, [], [], []
for row in rows:
    parts = row["caseId"].split("#")
    key = (parts[0].replace(":", "_"), parts[1], int(parts[2]) if len(parts) > 2 else 1)
    mine = ours.get(key)
    if row["passedTeamCheck"] != "True":
        her_fail.append((key, row, mine))
    if mine is None:
        absent.append(key)
    elif mine == row["ourActualStatus"]:
        same += 1
    else:
        different.append((key, row["ourActualStatus"], mine, row["method"], row["url"]))

name = lambda k: "%s %s%s" % (k[0][4:-24], k[1], "#%d" % k[2] if k[2] > 1 else "")
print("cases in her file: %d | found in this run: %d | same status: %d | different: %d | not found: %d"
      % (len(rows), len(rows) - len(absent), same, len(different), len(absent)))
print("runner's own check in this run: %d pass, %d fail | her file: %d not passed" % (runner["PASS"], runner["FAIL"], len(her_fail)))
print("our cases that are not in her file: %d" % (len(ours) - (len(rows) - len(absent))))
for key, her, mine, method, url in sorted(different):
    print("  DIFFERENT %-55s hers %s, ours %s   %s %s" % (name(key), her, mine, method, url))
for key in sorted(absent)[:20]:
    print("  NOT FOUND %s" % name(key))
reproduced = sum(1 for _, row, mine in her_fail if mine == row["ourActualStatus"])
print("of her %d not-passed cases, we got the same status in %d" % (len(her_fail), reproduced))
