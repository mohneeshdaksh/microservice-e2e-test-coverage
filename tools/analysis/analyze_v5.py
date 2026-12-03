"""Layer, per-service, observable-method, fixed-denominator path, entity and database-operation numbers for A, B, A+B."""
import collections, csv, glob, json, os, re, sys
import xml.etree.ElementTree as ET

S, T = sys.argv[1], sys.argv[2]          # scratch dir, system dir (systems/<system>)
P = "com.cloudhubs.trainticket."
A = os.path.join(S, "v5")
RUNS = {"A": glob.glob(T + "/test-suites/qwen-v5/set-13/runs/run_*_A3-v5-13")[0], "B": glob.glob(T + "/test-suites/qwen-v5/breadth-84/runs/run_*_B3-v5-breadth")[0], "A+B": A + "/AB"}
LAYERS = ("controller", "service_impl", "repository")


def norm(name):
    cls, _, m = name.rpartition(".")
    pkg, _, c = cls.rpartition(".")
    if pkg.endswith(".impl"):
        pkg = pkg[:-5]
    if c.endswith("Impl"):
        c = c[:-4]
    return "%s.%s.%s" % (pkg, c, m)


def read_set(path):
    return {l.strip() for l in open(path) if l.strip().startswith(P)}


executed = {n: read_set(r + ("/executed_methods_tests_only.txt" if os.path.exists(r + "/executed_methods_tests_only.txt") else "/executed_methods.txt")) for n, r in RUNS.items()}
den = {}   # service -> layer -> methods
for f in glob.glob(T + "/static-analysis/methods/*.controller.txt"):
    s = os.path.basename(f)[: -len(".controller.txt")]
    den[s] = {L: read_set(T + "/static-analysis/methods/%s.%s.txt" % (s, L)) for L in LAYERS}


def totals(exe, services):
    out = []
    tc = td = 0
    for L in LAYERS:
        d = set().union(*[den[s][L] for s in services]) if services else set()
        c = len(d & exe)
        out.append("%s %d/%d (%.1f%%)" % (L, c, len(d), 100.0 * c / len(d) if d else 0))
        tc += c
        td += len(d)
    return "%d/%d = %.1f%%   [%s]" % (tc, td, 100.0 * tc / td, "; ".join(out))


print("=== method coverage by layer")
touched = {}
for n, exe in executed.items():
    touched[n] = [s for s in den if any(den[s][L] & exe for L in LAYERS)]
    print("%-4s all services : %s" % (n, totals(exe, list(den))))
    print("%-4s %2d touched    : %s" % (n, len(touched[n]), totals(exe, touched[n])))

observable = set()
for line in open(A + "/effective.env"):
    if "_OTEL_INSTRUMENTATION_METHODS_INCLUDE=" in line:
        for part in line.split("=", 1)[1].strip().strip(";").split(";"):
            m = re.match(r"(.+?)\[(.*)\]", part)
            if m:
                observable |= {norm(m.group(1) + "." + x.strip()) for x in m.group(2).split(",") if x.strip()}
print("\n=== paper-style method coverage (all methods the tracing lists contain: %d)" % len(observable))
for n, exe in executed.items():
    ne = {norm(x) for x in exe}
    print("%-4s %d / %d = %.1f%%   (executed methods outside the lists, auto-traced: %d)"
          % (n, len(ne & observable), len(observable), 100.0 * len(ne & observable) / len(observable), len(ne - observable)))

print("\n=== per service (A+B, with A and B)")
with open(A + "/per_service.csv", "w") as out:
    w = csv.writer(out)
    w.writerow(["service", "controller_AB", "service_impl_AB", "repository_AB", "covered_AB", "identified", "percent_AB", "percent_A", "percent_B"])
    for s in sorted(den):
        total = sum(len(den[s][L]) for L in LAYERS)
        cov = {n: sum(len(den[s][L] & executed[n]) for L in LAYERS) for n in RUNS}
        pc = lambda n: "%.1f" % (100.0 * cov[n] / total) if total else "0.0"
        w.writerow([s] + ["%d/%d" % (len(den[s][L] & executed["A+B"]), len(den[s][L])) for L in LAYERS] + [cov["A+B"], total, pc("A+B"), pc("A"), pc("B")])
print(open(A + "/per_service.csv").read())

# ---------------- paths with ONE fixed set of observable methods
def traces(run, folder="traces"):
    for f in glob.glob(run + "/%s/*.json" % folder):
        for t in json.load(open(f))["data"]:
            yield t


def tags(s):
    return {x["key"]: x["value"] for x in s["tags"]}


def dynamic(run, folder="traces"):
    edges, chains, nodes = set(), set(), set()
    for t in traces(run, folder):
        spans = {s["spanID"]: s for s in t["spans"]}
        method = {}
        for i, s in spans.items():
            tg = tags(s)
            if tg.get("code.namespace", "").startswith(P) and "code.function" in tg:
                method[i] = norm(tg["code.namespace"] + "." + tg["code.function"])
        par = lambda i: (spans[i].get("references") or [{}])[0].get("spanID")
        up, kids = {}, collections.defaultdict(list)
        for i in method:
            p = par(i)
            while p in spans and p not in method:
                p = par(p)
            up[i] = p if p in method else None
            if up[i]:
                kids[up[i]].append(i)
                if method[up[i]] != method[i]:
                    edges.add((method[up[i]], method[i]))

        def walk(i, pre):
            cur = pre + ((method[i],) if not pre or pre[-1] != method[i] else ())
            if not kids[i]:
                chains.add(cur)
            for k in kids[i]:
                walk(k, cur)
        for i in method:
            nodes.add(method[i])
            if up[i] is None:
                walk(i, ())
    return edges, chains, nodes


dyn = {n: dynamic(r) for n, r in RUNS.items()}
fixed = observable | dyn["A+B"][2]
static_edges = set()
for line in open(T + "/static-analysis/output/input.txt"):
    el = [norm(x) for x in line.strip().split(":") if x and "RestTemplate" not in x and "restTemplate" not in x]
    el = [e for e in el if e in fixed]
    el = [e for i, e in enumerate(el) if i == 0 or el[i - 1] != e]
    static_edges |= set(zip(el, el[1:]))
succ, has_in = collections.defaultdict(set), set()
for a, b in static_edges:
    succ[a].add(b)
    has_in.add(b)
static_chains = set()


def dfs(node, path, seen):
    nxt = [m for m in succ.get(node, ()) if m not in seen]
    if not nxt or len(path) >= 25:
        static_chains.add(path)
        return
    for m in nxt:
        dfs(m, path + (m,), seen | {m})


for s0 in [n for n in list(succ) if n not in has_in]:
    dfs(s0, (s0,), {s0})
svc = lambda n: n[len(P):].split(".")[0]
cross = lambda e: svc(e[0]) != svc(e[1])
sc = {e for e in static_edges if cross(e)}
print("=== path coverage, fixed denominators: %d static call edges (%d between services), %d static chains" % (len(static_edges), len(sc), len(static_chains)))
for n, (de, dc, _) in dyn.items():
    hit, hc = de & static_edges, dc & static_chains
    dcross = {e for e in de if cross(e)}
    print("%-4s edges %d/%d = %.1f%% | between services %d/%d = %.1f%% | chains %d/%d = %.1f%% | runtime edges predicted by static: %d of %d (%.0f%%), between services %d of %d"
          % (n, len(hit), len(static_edges), 100.0 * len(hit) / len(static_edges), len(hit & sc), len(sc), 100.0 * len(hit & sc) / len(sc),
             len(hc), len(static_chains), 100.0 * len(hc) / len(static_chains), len(hit), len(de), 100.0 * len(hit) / len(de), len(dcross & static_edges), len(dcross)))
with open(A + "/missing_runtime_edges.tsv", "w") as out:
    for a, b in sorted(dyn["A+B"][0] - static_edges):
        out.write("%s\t%s\t%s\n" % ("between-services" if cross((a, b)) else "inside-service", a.replace(P, ""), b.replace(P, "")))
miss = [l.split("\t") for l in open(A + "/missing_runtime_edges.tsv").read().splitlines()]
print("runtime edges missing from the static graph (A+B): %s" % dict(collections.Counter(m[0] for m in miss)))

# ---------------- entities and database operations
repo = collections.defaultdict(set)
for line in open(S + "/repo_entities.txt"):
    s, e = line.split()
    repo[s].add(e)
all_repo = set().union(*repo.values())
ENT = re.compile(re.escape(P) + r"[a-z]+\.entity\.[A-Za-z]+")
SQL = re.compile(r"^(SELECT|INSERT|UPDATE|DELETE) (ts-[a-z-]+)\.([A-Za-z0-9_]+)$")
SES = re.compile(r"^Session\.(\w+) " + re.escape(P) + r"([a-z]+)\.entity\.(\w+)")
print("\n=== entity coverage (entities that have a repository: %d)" % len(all_repo))
ent_touched, sqlops, sesops = {}, {}, {}
for n, run in RUNS.items():
    t_ent, q, ses = set(), collections.Counter(), collections.Counter()
    for t in traces(run):
        for s in t["spans"]:
            op = s["operationName"]
            t_ent.update(ENT.findall(op))
            m = SQL.match(op)
            if m:
                q[(m.group(1), m.group(2), m.group(3))] += 1
            m = SES.match(op)
            if m:
                ses[(m.group(1), m.group(2) + "." + m.group(3))] += 1
    ent_touched[n], sqlops[n], sesops[n] = t_ent & all_repo, q, ses
    services = [s for s in repo if repo[s] & t_ent]
    scoped = set().union(*[repo[s] for s in services])
    print("%-4s %d/%d = %.1f%%   inside the %d services with a touched entity: %d/%d = %.1f%%   (touched without repository: %d)"
          % (n, len(ent_touched[n]), len(all_repo), 100.0 * len(ent_touched[n]) / len(all_repo), len(services),
             len(ent_touched[n]), len(scoped), 100.0 * len(ent_touched[n]) / len(scoped), len(t_ent - all_repo)))
with open(A + "/entity_per_service.csv", "w") as out:
    w = csv.writer(out)
    w.writerow(["service", "entities_with_repository", "touched_AB", "percent_AB", "touched_A", "touched_B", "touched_names_AB"])
    for s in sorted(repo):
        c = {n: sorted(repo[s] & ent_touched[n]) for n in RUNS}
        w.writerow([s, len(repo[s]), len(c["A+B"]), "%.1f" % (100.0 * len(c["A+B"]) / len(repo[s])), len(c["A"]), len(c["B"]), "; ".join(x.split(".")[-1] for x in c["A+B"])])
print(open(A + "/entity_per_service.csv").read())
print("=== SQL statements actually sent to the database (A+B): statements and distinct tables per operation")
for n in RUNS:
    line = []
    for verb in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        keys = [k for k in sqlops[n] if k[0] == verb]
        line.append("%s %d on %d tables" % (verb, sum(sqlops[n][k] for k in keys), len(keys)))
    print("%-4s %s" % (n, " | ".join(line)))
for verb in ("INSERT", "UPDATE", "DELETE"):
    print("  %s tables (A+B): %s" % (verb, ", ".join("%s.%s x%d" % (k[1], k[2], v) for k, v in sorted(sqlops["A+B"].items()) if k[0] == verb) or "none"))
print("=== Hibernate session operations per entity (A+B)")
bykind = collections.defaultdict(set)
for (kind, ent), v in sesops["A+B"].items():
    bykind[kind].add(ent)
for kind, ents in sorted(bykind.items()):
    print("  Session.%-8s %2d entities: %s" % (kind, len(ents), ", ".join(sorted(ents))[:230]))
