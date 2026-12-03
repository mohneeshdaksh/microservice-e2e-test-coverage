"""Per-scenario table: endpoint, role results, and what each scenario executed (test traces only).
Usage: python3 -I per_scenario.py <run_folder> > per_scenario.csv
"""
import csv, json, os, re, sys

run = sys.argv[1]
# runs with trace_ids.csv hold only labelled test traces, so no name-based filter is needed
LABELLED = os.path.exists(os.path.join(run, "trace_ids.csv"))
PREFIX = "com.cloudhubs.trainticket."
TEST_ROOT = re.compile(r"^(GET|POST|PUT|DELETE|PATCH) ts-")
RES = re.compile(r"(PASS|FAIL) (ROLE_ADMIN|ROLE_USER|ANONYMOUS|INVALID_TOKEN)(?: \((\d+)\)| expected (\d+), got (\d+))")
ENT = re.compile(r"^(Session\.\w+|SELECT) " + re.escape(PREFIX) + r"([a-z]+)\.entity\.(\w+)")

w = csv.writer(sys.stdout)
w.writerow(["scenario", "endpoint", "ADMIN", "USER", "ANONYMOUS", "INVALID_TOKEN", "passed", "test_traces",
            "controllers", "services", "repositories", "entity_operations"])
for tl in csv.DictReader(open(os.path.join(run, "timeline.csv"))):
    sid = tl["scenario"]
    log = open(os.path.join(run, sid + ".log")).read()
    m = re.search(r"Executing tests for: (\S+)", log)
    res = {}
    for kind, role, ok, exp, got in RES.findall(log):
        res.setdefault(role, []).append(ok if kind == "PASS" else "FAIL(exp %s got %s)" % (exp, got))
    values = [v for vs in res.values() for v in vs]
    total = len(values)
    passed = sum(1 for v in values if not v.startswith("FAIL"))
    res = {role: " | ".join(vs) for role, vs in res.items()}   # a role can have several cases
    ctrl, svc, repo, ents = set(), set(), set(), set()
    n = 0
    for t in json.load(open(os.path.join(run, "traces", sid + ".json")))["data"]:
        roots = [s for s in t["spans"] if not s.get("references")]
        root = roots[0]["operationName"] if roots else ""
        if not LABELLED and (not TEST_ROOT.match(root) or root == "POST ts-auth-service"):
            continue
        n += 1
        for s in t["spans"]:
            tags = {x["key"]: x["value"] for x in s["tags"]}
            ns, fn = tags.get("code.namespace", ""), tags.get("code.function")
            if ns.startswith(PREFIX) and fn:
                name = (ns + "." + fn).replace(PREFIX, "")
                if ".controller." in name:
                    ctrl.add(name)
                elif ".service." in name:
                    svc.add(name)
                elif ".repository." in name:
                    repo.add(name)
            e = ENT.match(s["operationName"])
            if e:
                ents.add("%s %s.%s" % (e.group(1), e.group(2), e.group(3)))
    j = lambda x: "; ".join(sorted(x))
    w.writerow([re.sub(r"_[0-9a-f]{32}$", "", sid) + "_" + sid[-32:-28], m.group(1) if m else "",
                res.get("ROLE_ADMIN", ""), res.get("ROLE_USER", ""), res.get("ANONYMOUS", ""),
                res.get("INVALID_TOKEN", ""), "%d/%d" % (passed, total), n, j(ctrl), j(svc), j(repo), j(ents)])
