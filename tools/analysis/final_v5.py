"""Final tables for the v5 suite: failing cases with what ran, per scenario, per service (+entities),
endpoint reach, real deletes, and the effect of the uncertain reconnections."""
import collections, csv, glob, io, json, os, re, subprocess, sys, tempfile

S, REPO = sys.argv[1], sys.argv[2]
T = REPO + "/systems/trainticket-aitest"
V5 = T + "/test-suites/qwen-v5"
OUT = os.path.join(S, "v5", "final")
os.makedirs(OUT, exist_ok=True)
P = "com.cloudhubs.trainticket."
RUNS = {"A": glob.glob(V5 + "/set-13/runs/run_*_A3-v5-13")[0], "B": glob.glob(V5 + "/breadth-84/runs/run_*_B3-v5-breadth")[0]}
TEAM = {"A": V5 + "/set-13/team-results.csv", "B": V5 + "/breadth-84/team-results.csv"}
SETNAME = {"A": "13 regenerated", "B": "84 breadth"}


def tags(s):
    return {x["key"]: x["value"] for x in s["tags"]}


# what each single test case executed, matched to the team's rows by scenario, role and position
cases = {}
for k, run in RUNS.items():
    for f in glob.glob(run + "/traces/*.json"):
        sid, seen = os.path.basename(f)[:-5], collections.Counter()
        for t in json.load(open(f))["data"]:     # export order = order the requests were sent
            role = t["x_role"]
            seen[role] += 1
            meth, db = set(), collections.Counter()
            for s in t["spans"]:
                g = tags(s)
                if g.get("code.namespace", "").startswith(P):
                    meth.add((g["code.namespace"] + "." + g["code.function"]).replace(P, ""))
                m = re.match(r"^(INSERT|UPDATE|DELETE) (ts-[a-z-]+\.\w+)$", s["operationName"])
                if m:
                    db[m.group(1) + " " + m.group(2)] += 1
            cases[(k, sid, role, seen[role])] = (meth, db)

rows = []
for k, path in TEAM.items():
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        part = r["caseId"].split("#")
        key = (k, part[0].replace(":", "_"), part[1], int(part[2]) if len(part) > 2 else 1)
        rows.append((key, r, cases.get(key)))
assert all(c is not None for _, _, c in rows) and len(rows) == 393, "case matching failed"
has_ctrl = lambda meth: any(".controller." in m for m in meth)

with open(OUT + "/failing_cases.csv", "w") as out:
    w = csv.writer(out)
    w.writerow(["set", "scenario", "caller", "method", "url", "expected_status", "actual_status", "team_cause_or_reading",
                "reached_a_controller", "controllers_executed", "services_and_repositories_executed", "database_writes"])
    for key, r, (meth, db) in rows:
        if r["passedTeamCheck"] != "True":
            w.writerow([SETNAME[key[0]], key[1], r["caller"], r["method"], r["url"], r["expectedStatus"], r["ourActualStatus"],
                        r.get("failureCause") or r.get("ourReading"), "yes" if has_ctrl(meth) else "no",
                        "; ".join(sorted(m for m in meth if ".controller." in m)),
                        "; ".join(sorted(m for m in meth if ".service." in m or ".repository." in m)),
                        "; ".join("%s x%d" % kv for kv in sorted(db.items()))])

fail = [(k, r, c) for k, r, c in rows if r["passedTeamCheck"] != "True"]
print("not passed: %d | reached a controller: %d | did not: %d" % (len(fail), sum(has_ctrl(c[0]) for _, _, c in fail), sum(not has_ctrl(c[0]) for _, _, c in fail)))
by = collections.defaultdict(lambda: [0, 0])
for _, r, c in fail:
    cause = r.get("failureCause") or r.get("ourReading")
    by[cause][0 if has_ctrl(c[0]) else 1] += 1
print("   %-8s %-8s cause (team wording)" % ("reached", "not"))
for cause, (a, b) in sorted(by.items(), key=lambda x: -sum(x[1])):
    print("   %-8d %-8d %s" % (a, b, cause[:120]))

for label, sel in (("A", ["A"]), ("B", ["B"]), ("A+B", ["A", "B"])):
    allowed = [(k, r, c) for k, r, c in rows if k[0] in sel and r["shouldBeAllowed"] == "True"]
    scen = collections.defaultdict(bool)
    for k, r, c in rows:
        if k[0] in sel:
            scen[k[1]] |= has_ctrl(c[0])
    print("%-4s requests that should be allowed: %d, of which reached a controller: %d (%.0f%%) | scenarios where NO request reached a controller: %d of %d"
          % (label, len(allowed), sum(has_ctrl(c[0]) for _, _, c in allowed), 100.0 * sum(has_ctrl(c[0]) for _, _, c in allowed) / len(allowed), sum(not v for v in scen.values()), len(scen)))
    denied = [(k, r, c) for k, r, c in rows if k[0] in sel and r["shouldBeAllowed"] != "True"]
    print("     requests that should be denied: %d, of which reached a controller anyway: %d" % (len(denied), sum(has_ctrl(c[0]) for _, _, c in denied)))

print("\nrequests that deleted rows in the database:")
for key, r, (meth, db) in rows:
    d = {x: n for x, n in db.items() if x.startswith("DELETE")}
    if d:
        print("   %-6s %-12s %-6s %-75s status %s  %s" % (key[0], r["caller"], r["method"], r["url"][:75], r["ourActualStatus"], ", ".join("%s x%d" % kv for kv in d.items())))

# per scenario: the existing tool on each run, joined
lines = []
for k, run in RUNS.items():
    got = subprocess.run([sys.executable, "-I", REPO + "/tools/per_scenario.py", run], capture_output=True, text=True, check=True).stdout.splitlines()
    if not lines:
        lines.append("set," + got[0])
    lines += [SETNAME[k] + "," + x for x in got[1:]]
open(OUT + "/per_scenario.csv", "w").write("\n".join(lines) + "\n")

# per service: methods and entities in one table
ps = {r["service"]: r for r in csv.DictReader(open(S + "/v5/per_service.csv"))}
es = {r["service"]: r for r in csv.DictReader(open(S + "/v5/entity_per_service.csv"))}
branch = {}
text = open(V5 + "/jacoco-merged/branches.txt").read()
block = text.split("per service (only services where a decision was reached):")[1].split("partly tested decisions")[0]
for line in block.strip().splitlines()[1:]:
    f = line.split()
    branch[f[0]] = (f[-2], f[-4])       # branch outcomes covered/total, decisions with all sides / reached
with open(OUT + "/per_service.csv", "w") as out:
    w = csv.writer(out)
    w.writerow(["service", "controller_methods", "service_methods", "repository_methods", "methods_covered", "methods_total", "method_percent",
                "entities_touched", "entities_with_repository", "entity_percent", "entities_touched_names",
                "branch_outcomes_covered_of_total", "reached_decisions_with_all_sides"])
    for s in sorted(ps):
        m, e = ps[s], es.get(s)
        w.writerow([s, m["controller_AB"], m["service_impl_AB"], m["repository_AB"], m["covered_AB"], m["identified"], m["percent_AB"],
                    e["touched_AB"] if e else "", e["entities_with_repository"] if e else "no repository", e["percent_AB"] if e else "",
                    e["touched_names_AB"] if e else "", branch.get(s, ("none", "none"))[0], branch.get(s, ("none", "none reached"))[1]])
print("\nper_scenario rows: %d | per_service rows: %d | failing rows: %d" % (len(lines) - 1, len(ps), len(fail)))

# effect of the reconnections that had more than one candidate
sys.path.insert(0, REPO + "/tools")
src = open(REPO + "/tools/repair_links.py").read()
strict = src.replace("    return sorted(found, key=lambda c: c[\"duration\"])", "    return found if len(found) == 1 else []")
assert strict != src
mod = os.path.join(OUT, "repair_strict.py")
open(mod, "w").write(strict)


def edges(folder):
    result = set()
    for f in glob.glob(folder + "/*.json"):
        for t in json.load(open(f))["data"]:
            spans = {s["spanID"]: s for s in t["spans"]}
            meth = {}
            for i, s in spans.items():
                g = tags(s)
                if g.get("code.namespace", "").startswith(P):
                    meth[i] = g["code.namespace"] + "." + g["code.function"]
            for i in meth:
                p = (spans[i].get("references") or [{}])[0].get("spanID")
                while p in spans and p not in meth:
                    p = (spans[p].get("references") or [{}])[0].get("spanID")
                if p in meth and meth[p] != meth[i]:
                    result.add((meth[p], meth[i]))
    return result


tmp = os.path.join(OUT, "strict_traces")
msg = subprocess.run([sys.executable, "-I", mod, "repair", RUNS["B"] + "/traces_raw", tmp], capture_output=True, text=True, check=True).stdout
a, b = edges(RUNS["B"] + "/traces"), edges(tmp)
print("\nuncertain reconnections (set B), if left disconnected instead:")
print(msg.rstrip())
print("   runtime call edges with them: %d, without: %d, edges that depend on them: %d" % (len(a), len(b), len(a - b)))
for x, y in sorted(a - b):
    print("      %s -> %s" % (x.replace(P, ""), y.replace(P, "")))
