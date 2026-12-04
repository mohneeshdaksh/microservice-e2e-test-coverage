"""Llama v4 breadth analysis and comparison with the Qwen v5 breadth set (same 84 scenarios).
Usage: python3 -I analyze_llama.py <scratch dir> <repository root>
"""
import collections, csv, glob, io, json, os, re, subprocess, sys
import xml.etree.ElementTree as ET

S, REPO = sys.argv[1], sys.argv[2]
T = REPO + "/systems/trainticket-aitest"
Q5, LL = T + "/test-suites/qwen-v5", T + "/test-suites/llama-v4/breadth-84"
OUT = S + "/llama/final"
os.makedirs(OUT, exist_ok=True)
P = "com.cloudhubs.trainticket."
LAYERS = ("controller", "service_impl", "repository")
one = lambda p: (lambda m: m[0] if len(m) == 1 else sys.exit("expected one folder for " + p))(glob.glob(p))
RUN = {"QA": one(Q5 + "/set-13/runs/run_*_A3-v5-13"), "QB": one(Q5 + "/breadth-84/runs/run_*_B3-v5-breadth"),
       "L": one(LL + "/runs/run_*_L3-llama-v4"), "L2": one(LL + "/runs/superseded/run_*_L-llama-v4")}
SPEC = {"QB": Q5 + "/breadth-84", "L": LL}


def norm(name):
    cls, _, m = name.rpartition(".")
    pkg, _, c = cls.rpartition(".")
    if pkg.endswith(".impl"):
        pkg = pkg[:-5]
    if c.endswith("Impl"):
        c = c[:-4]
    return "%s.%s.%s" % (pkg, c, m)


def tags(s):
    return {x["key"]: x["value"] for x in s["tags"]}


def read_run(run):
    d = {"methods": set(), "edges": set(), "chains": set(), "entities": set(), "sqlkeys": set(), "hib": set()}
    sql, cases, per_scn = collections.Counter(), {}, collections.defaultdict(set)
    for f in glob.glob(run + "/traces/*.json"):
        sid, seen = os.path.basename(f)[:-5], collections.Counter()
        for t in json.load(open(f))["data"]:
            sp = {s["spanID"]: s for s in t["spans"]}
            meth, db, cm = {}, collections.Counter(), set()
            for i, s in sp.items():
                g = tags(s)
                if g.get("code.namespace", "").startswith(P):
                    meth[i] = g["code.namespace"] + "." + g["code.function"]
                op = s["operationName"]
                d["entities"].update(re.findall(re.escape(P) + r"[a-z]+\.entity\.[A-Za-z]+", op))
                m = re.match(r"^(SELECT|INSERT|UPDATE|DELETE) (ts-[a-z-]+\.\w+)$", op)
                if m:
                    d["sqlkeys"].add(op)
                    sql[m.group(1)] += 1
                    db[m.group(1) + " " + m.group(2)] += 1
                if op.startswith("Session."):
                    d["hib"].add(op)
            par = lambda i: (sp[i].get("references") or [{}])[0].get("spanID")
            up, kids = {}, collections.defaultdict(list)
            for i in meth:
                p = par(i)
                while p in sp and p not in meth:
                    p = par(p)
                up[i] = p if p in meth else None
                if up[i]:
                    kids[up[i]].append(i)
                    a, b = norm(meth[up[i]]), norm(meth[i])
                    if a != b:
                        d["edges"].add((a, b))

            def walk(i, pre):
                n = norm(meth[i])
                cur = pre + ((n,) if not pre or pre[-1] != n else ())
                if not kids[i]:
                    d["chains"].add(cur)
                for k in kids[i]:
                    walk(k, cur)
            for i in meth:
                if up[i] is None:
                    walk(i, ())
            d["methods"].update(meth.values())
            per_scn[sid].update(meth.values())
            role = t["x_role"]
            seen[role] += 1
            cases[(sid, role, seen[role])] = (frozenset(meth.values()), db)
    d["sql"], d["cases"], d["per_scn"] = sql, cases, per_scn
    return d


R = {k: read_run(v) for k, v in RUN.items()}

print("================ 1. corrected run (round1 below) vs first run before the tracing-list fix (round2 below), item by item")
for key in ("methods", "edges", "chains", "entities", "sqlkeys", "hib"):
    a, b = R["L"][key], R["L2"][key]
    print("   %-10s round1 %4d  round2 %4d  only1 %d  only2 %d" % (key, len(a), len(b), len(a - b), len(b - a)))
print("   SQL statement counts equal:", R["L"]["sql"] == R["L2"]["sql"], dict(sorted(R["L"]["sql"].items())))
diff = [k for k in set(R["L"]["cases"]) | set(R["L2"]["cases"]) if R["L"]["cases"].get(k, (None,))[0] != R["L2"]["cases"].get(k, (None,))[0]]
print("   test cases whose executed methods differ: %d of %d" % (len(diff), len(R["L"]["cases"])))


def branch_lines(run):
    br = {}
    for path in glob.glob(run + "/jacoco/*.xml"):
        for pk in ET.parse(path).getroot().findall("package"):
            layer = "controller" if pk.get("name").endswith("/controller") else ("service" if pk.get("name").endswith("/service/impl") else None)
            if layer:
                for sf in pk.findall("sourcefile"):
                    for ln in sf.findall("line"):
                        mb, cb = int(ln.get("mb", 0)), int(ln.get("cb", 0))
                        if mb + cb:
                            br[(os.path.basename(path), pk.get("name"), sf.get("name"), ln.get("nr"))] = (mb + cb, cb, layer)
    return br


BR = {k: branch_lines(v) for k, v in RUN.items()}
print("   branch decision lines that differ: %d" % sum(1 for k in set(BR["L"]) | set(BR["L2"]) if BR["L"].get(k) != BR["L2"].get(k)))

# ---------------- static side
den = {}
for f in glob.glob(T + "/static-analysis/methods/*.controller.txt"):
    s = os.path.basename(f)[: -len(".controller.txt")]
    den[s] = {L: {l.strip() for l in open(T + "/static-analysis/methods/%s.%s.txt" % (s, L)) if l.strip()} for L in LAYERS}
alld = {L: set().union(*[den[s][L] for s in den]) for L in LAYERS}
total_den = sum(len(alld[L]) for L in LAYERS)
observable = set()
for line in open(S + "/v5/effective.env"):
    if "_OTEL_INSTRUMENTATION_METHODS_INCLUDE=" in line:
        for part in line.split("=", 1)[1].strip().strip(";").split(";"):
            m = re.match(r"(.+?)\[(.*)\]", part)
            if m:
                observable |= {norm(m.group(1) + "." + x.strip()) for x in m.group(2).split(",") if x.strip()}
raw_edges, lines_el = collections.defaultdict(set), []
for line in open(T + "/static-analysis/output/input.txt"):
    el = [norm(x) for x in line.strip().split(":") if x and "RestTemplate" not in x and "restTemplate" not in x]
    lines_el.append(el)
    for a, b in zip(el, el[1:]):
        if a != b:
            raw_edges[a].add(b)


def reach(starts):
    seen, q = set(starts), list(starts)
    while q:
        n = q.pop()
        for m in raw_edges.get(n, ()):
            if m not in seen:
                seen.add(m)
                q.append(m)
    return seen


def static_graph(fixed):
    edges = set()
    for el in lines_el:
        e = [x for x in el if x in fixed]
        e = [x for i, x in enumerate(e) if i == 0 or e[i - 1] != x]
        edges |= set(zip(e, e[1:]))
    succ, has_in = collections.defaultdict(set), set()
    for a, b in edges:
        succ[a].add(b)
        has_in.add(b)
    chains = set()

    def dfs(node, path, seen):
        nxt = [m for m in succ.get(node, ()) if m not in seen]
        if not nxt or len(path) >= 25:
            chains.add(path)
            return
        for m in nxt:
            dfs(m, path + (m,), seen | {m})
    for s0 in [n for n in list(succ) if n not in has_in]:
        dfs(s0, (s0,), {s0})
    return edges, chains


nodes = lambda k: {norm(x) for x in R[k]["methods"]}
base_edges, base_chains = static_graph(observable | nodes("QA") | nodes("QB"))
st_edges, st_chains = static_graph(observable | nodes("QA") | nodes("QB") | nodes("L"))
print("\nstatic totals used for every set below: %d edges, %d chains (the v5 report used %d and %d)" % (len(st_edges), len(st_chains), len(base_edges), len(base_chains)))

repo = collections.defaultdict(set)
for line in open(S + "/repo_entities.txt"):
    s, e = line.split()
    repo[s].add(e)
all_repo = set().union(*repo.values())
reach_any = reach({norm(x) for x in alld["controller"]})
svc = lambda n: n[len(P):].split(".")[0]
SETS = {"Qwen breadth": ["QB"], "Llama breadth": ["L"], "Qwen A+B (v5 suite)": ["QA", "QB"], "Qwen A+B + Llama": ["QA", "QB", "L"]}
res = {}
for name, keys in SETS.items():
    u = lambda f: set().union(*[R[k][f] for k in keys])
    exe = u("methods")
    exe_n = {norm(x) for x in exe}
    layer = {L: len(alld[L] & exe) for L in LAYERS}
    cov = sum(layer.values())
    den_n = {L: {norm(x) for x in alld[L]} for L in LAYERS}
    r_any = [x for L in LAYERS for x in den_n[L] & reach_any]
    tested = exe_n & den_n["controller"]
    behind = reach(tested)
    b_den = [x for L in LAYERS for x in den_n[L] & behind]
    edges, chains = u("edges"), u("chains")
    cross = lambda e: svc(e[0]) != svc(e[1])
    sc = {e for e in st_edges if cross(e)}
    res[name] = {
        "method, 3 layers": (cov, total_den),
        "  controller": (layer["controller"], len(alld["controller"])),
        "  service": (layer["service_impl"], len(alld["service_impl"])),
        "  repository": (layer["repository"], len(alld["repository"])),
        "method, all traceable": (len(exe_n & observable), len(observable)),
        "method, reachable from any endpoint": (len(exe_n & set(r_any)), len(r_any)),
        "method, behind reached controllers": (len(exe_n & set(b_den)), len(b_den)),
        "path, call edges": (len(edges & st_edges), len(st_edges)),
        "path, edges between services": (len(edges & sc), len(sc)),
        "path, chains": (len(chains & st_chains), len(st_chains)),
        "entities with repository": (len(u("entities") & all_repo), len(all_repo)),
        "runtime edges predicted by static": (len(edges & st_edges), len(edges)),
    }
    br = {}
    for k in keys:
        for key, (tot, cb, lay) in BR[k].items():
            old = br.get(key, (tot, 0, lay))
            br[key] = (tot, max(old[1], cb), lay)
    reached = [v for v in br.values() if v[1]]
    both = [v for v in reached if v[1] == v[0]]
    res[name]["branch outcomes" + ("" if len(keys) == 1 else " (lower bound)")] = (sum(v[1] for v in br.values()), sum(v[0] for v in br.values()))
    res[name]["reached decisions with both sides" + ("" if len(keys) == 1 else " (lower bound)")] = (len(both), len(reached))
print("\n================ 2. coverage")
for name, d in res.items():
    print("--", name)
    for k, (a, b) in d.items():
        print("     %-48s %4d / %-5d %5.1f%%" % (k, a, b, 100.0 * a / b if b else 0))

print("\n================ 3. Qwen vs Llama, same 84 scenarios: what only one of them covered")
for key, label in (("methods", "methods (all traced project methods)"), ("edges", "runtime call edges"), ("entities", "entities"), ("sqlkeys", "SQL operation+table")):
    q, l = R["QB"][key], R["L"][key]
    print("   %-38s Qwen %4d | Llama %4d | both %4d | only Qwen %3d | only Llama %3d | together %4d" % (label, len(q), len(l), len(q & l), len(q - l), len(l - q), len(q | l)))
qbr, lbr = {k for k, v in BR["QB"].items() if v[1]}, {k for k, v in BR["L"].items() if v[1]}
print("   %-38s Qwen %4d | Llama %4d | both %4d | only Qwen %3d | only Llama %3d" % ("decision lines reached", len(qbr), len(lbr), len(qbr & lbr), len(qbr - lbr), len(lbr - qbr)))
for k in ("QB", "L"):
    print("   %-6s SQL statements: %s" % (k, dict(sorted(R[k]["sql"].items()))))
    tables = collections.defaultdict(set)
    for op in R[k]["sqlkeys"]:
        verb, table = op.split(" ", 1)
        tables[verb].add(table)
    print("          tables: %s" % {v: len(tables[v]) for v in ("SELECT", "INSERT", "UPDATE", "DELETE")})
only_l = sorted(x.replace(P, "") for x in R["L"]["methods"] - R["QB"]["methods"] if ".controller." in x)
only_q = sorted(x.replace(P, "") for x in R["QB"]["methods"] - R["L"]["methods"] if ".controller." in x)
print("   controllers only Llama reached (%d): %s" % (len(only_l), ", ".join(only_l)[:900]))
print("   controllers only Qwen reached (%d): %s" % (len(only_q), ", ".join(only_q)[:900]))
has = lambda ms: any(".controller." in m for m in ms)
ids = sorted(R["QB"]["per_scn"].keys() | R["L"]["per_scn"].keys())
all_ids = {os.path.basename(f)[:-5] for f in glob.glob(SPEC["L"] + "/tests/*.json")}
c = collections.Counter((has(R["QB"]["per_scn"].get(i, ())), has(R["L"]["per_scn"].get(i, ()))) for i in all_ids)
print("   scenarios reaching a controller: both %d | only Qwen %d | only Llama %d | neither %d (of %d)" % (c[(True, True)], c[(True, False)], c[(False, True)], c[(False, False)], len(all_ids)))
more = collections.Counter()
for i in all_ids:
    q, l = len(R["QB"]["per_scn"].get(i, ())), len(R["L"]["per_scn"].get(i, ()))
    more["Llama ran more methods" if l > q else ("Qwen ran more methods" if q > l else "same number")] += 1
print("   per scenario:", dict(more))
qs, ls = {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(SPEC["QB"] + "/tests/*.json")}, {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(SPEC["L"] + "/tests/*.json")}
for i in sorted(qs):
    if (qs[i]["method"], qs[i]["endpoint"]) != (ls[i]["method"], ls[i]["endpoint"]):
        print("   endpoint differs %s: Qwen %s %s | Llama %s %s" % (i[4:-24], qs[i]["method"], qs[i]["endpoint"], ls[i]["method"], ls[i]["endpoint"]))


# ---------------- test findings per model
def team_rows(kind):
    path = SPEC[kind] + "/team-results.csv"
    out = []
    for r in csv.DictReader(line.replace("\x00", "") for line in open(path, encoding="utf-8-sig")):
        p = r["caseId"].split("#")
        key = (p[0].replace(":", "_"), p[1], int(p[2]) if len(p) > 2 else 1)
        out.append((key, r, R[kind]["cases"][key]))
    return out


print("\n================ 4. test findings")
for kind, label in (("QB", "Qwen"), ("L", "Llama")):
    rows = team_rows(kind)
    allowed = [x for x in rows if x[1]["shouldBeAllowed"] == "True"]
    denied = [x for x in rows if x[1]["shouldBeAllowed"] != "True"]
    fail = [x for x in rows if x[1]["passedTeamCheck"] != "True"]
    scen = collections.defaultdict(bool)
    for key, r, (m, db) in rows:
        scen[key[0]] |= has(m)
    print("-- %s: %d cases, passed %d (%.1f%%)" % (label, len(rows), len(rows) - len(fail), 100.0 * (len(rows) - len(fail)) / len(rows)))
    print("     should be allowed: %d, reached a controller: %d (%.0f%%) | should be denied: %d, reached a controller anyway: %d"
          % (len(allowed), sum(has(x[2][0]) for x in allowed), 100.0 * sum(has(x[2][0]) for x in allowed) / len(allowed), len(denied), sum(has(x[2][0]) for x in denied)))
    print("     scenarios where no request reached a controller: %d of %d" % (sum(not v for v in scen.values()), len(scen)))
    print("     passed AND should be allowed AND reached no controller: %d" % sum(1 for x in allowed if x[1]["passedTeamCheck"] == "True" and not has(x[2][0])))
    print("     not passed: %d, of which reached a controller: %d" % (len(fail), sum(has(x[2][0]) for x in fail)))
    by = collections.defaultdict(lambda: [0, 0])
    for x in fail:
        by[x[1]["failureCause"]][0 if has(x[2][0]) else 1] += 1
    for cause, (a, b) in sorted(by.items(), key=lambda v: -sum(v[1])):
        print("       reached %2d / not %2d  %s" % (a, b, cause[:125]))
    for key, r, (m, db) in rows:
        if r["shouldBeAllowed"] != "True" and has(m):
            print("     DENIED but executed: %-9s %-6s %s -> %s (flag=%s)" % (r["caller"], r["method"], r["url"][:75], r["ourActualStatus"], r["flaggedInconsistency"] or "-"))
    for key, r, (m, db) in rows:
        d = ", ".join("%s x%d" % kv for kv in sorted(db.items()) if kv[0].startswith("DELETE"))
        if d:
            print("     rows deleted by: %-12s %-6s %s status %s (%s)" % (r["caller"], r["method"], r["url"][:70], r["ourActualStatus"], d))
    print("     user update as anonymous:", [(r["ourActualStatus"], sorted(db)) for key, r, (m, db) in rows if r["caller"] == "ANONYMOUS" and r["method"] == "PUT" and r["url"] == "/api/v1/userservice/users"])

# ---------------- files for the report (Llama)
rows = team_rows("L")
with open(OUT + "/failing_cases.csv", "w") as out:
    w = csv.writer(out)
    w.writerow(["scenario", "caller", "method", "url", "expected_status", "actual_status", "team_cause", "reached_a_controller", "controllers_executed", "services_and_repositories_executed", "database_writes"])
    for key, r, (m, db) in rows:
        if r["passedTeamCheck"] != "True":
            sh = sorted(x.replace(P, "") for x in m)
            w.writerow([key[0], r["caller"], r["method"], r["url"], r["expectedStatus"], r["ourActualStatus"], r["failureCause"], "yes" if has(m) else "no",
                        "; ".join(x for x in sh if ".controller." in x), "; ".join(x for x in sh if ".service." in x or ".repository." in x),
                        "; ".join("%s x%d" % kv for kv in sorted(db.items()) if not kv[0].startswith("SELECT"))])
got = subprocess.run([sys.executable, "-I", REPO + "/tools/per_scenario.py", RUN["L"]], capture_output=True, text=True, check=True).stdout
open(OUT + "/per_scenario.csv", "w").write(got)
with open(OUT + "/per_service_llama_vs_qwen.csv", "w") as out:
    w = csv.writer(out)
    w.writerow(["service", "methods_total", "llama_methods", "llama_percent", "qwen_methods", "qwen_percent", "entities_with_repository", "llama_entities", "qwen_entities", "llama_branch_outcomes", "qwen_branch_outcomes", "branch_outcomes_total"])
    for s in sorted(den):
        tot = sum(len(den[s][L]) for L in LAYERS)
        mc = {k: sum(len(den[s][L] & R[k]["methods"]) for L in LAYERS) for k in ("L", "QB")}
        bo = {k: sum(v[1] for key, v in BR[k].items() if key[0] == s + ".xml") for k in ("L", "QB")}
        bt = sum(v[0] for key, v in BR["L"].items() if key[0] == s + ".xml")
        w.writerow([s, tot, mc["L"], "%.1f" % (100.0 * mc["L"] / tot) if tot else "0.0", mc["QB"], "%.1f" % (100.0 * mc["QB"] / tot) if tot else "0.0",
                    len(repo[s]) if s in repo else "no repository", len(repo.get(s, set()) & R["L"]["entities"]), len(repo.get(s, set()) & R["QB"]["entities"]), bo["L"], bo["QB"], bt])
open(OUT + "/llama_executed.txt", "w").write("\n".join(sorted(R["L"]["methods"])) + "\n")
