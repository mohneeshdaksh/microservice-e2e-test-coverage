"""Call-edge and call-chain coverage: dynamic (traces) vs static (Static Analyzer input.txt).
Usage: python3 -I path_coverage.py <run_folder> <static_input_txt> <repo .env>
"""
import glob, json, os, re, sys
from collections import defaultdict

run, static_file, env_file = sys.argv[1:4]
PREFIX = "com.cloudhubs.trainticket."
# runs with trace_ids.csv hold only labelled test traces, so no name-based filter is needed
LABELLED = os.path.exists(os.path.join(run, "trace_ids.csv"))
TEST_ROOT = re.compile(r"^(GET|POST|PUT|DELETE|PATCH) ts-")


def norm(name):
    cls, _, m = name.rpartition(".")
    pkg, _, c = cls.rpartition(".")
    if pkg.endswith(".impl"):
        pkg = pkg[:-5]
    if c.endswith("Impl"):
        c = c[:-4]
    return f"{pkg}.{c}.{m}"


def svc(name):
    return name[len(PREFIX):].split(".")[0] if name.startswith(PREFIX) else "?"


def collapse(seq):
    out = []
    for x in seq:
        if not out or out[-1] != x:
            out.append(x)
    return tuple(out)


dyn_edges, dyn_paths, dyn_nodes = set(), set(), set()
n_traces = 0
for f in glob.glob(os.path.join(run, "traces", "*.json")):
    for t in json.load(open(f))["data"]:
        spans = {s["spanID"]: s for s in t["spans"]}
        roots = [s for s in t["spans"] if not s.get("references")]
        root = roots[0]["operationName"] if roots else ""
        if not LABELLED and (not TEST_ROOT.match(root) or root == "POST ts-auth-service"):
            continue
        n_traces += 1
        method = {}
        for sid, s in spans.items():
            tags = {x["key"]: x["value"] for x in s["tags"]}
            if tags.get("code.namespace", "").startswith(PREFIX) and "code.function" in tags:
                method[sid] = norm(tags["code.namespace"] + "." + tags["code.function"])

        def parent(sid):
            refs = spans[sid].get("references", [])
            for r in refs:
                if r["refType"] == "CHILD_OF":
                    return r["spanID"]
            return refs[0]["spanID"] if refs else None

        parent_m, children = {}, defaultdict(list)
        for sid in method:
            p = parent(sid)
            while p in spans and p not in method:
                p = parent(p)
            parent_m[sid] = p if p in method else None
            if parent_m[sid]:
                children[parent_m[sid]].append(sid)
                if method[parent_m[sid]] != method[sid]:
                    dyn_edges.add((method[parent_m[sid]], method[sid]))

        def walk(sid, prefix):
            cur = prefix + (method[sid],)
            if not children[sid]:
                dyn_paths.add(collapse(cur))
            for c in children[sid]:
                walk(c, cur)

        for sid in method:
            dyn_nodes.add(method[sid])
            if parent_m[sid] is None:
                walk(sid, ())

observable = set(dyn_nodes)
for line in open(env_file):
    if "_OTEL_INSTRUMENTATION_METHODS_INCLUDE=" in line:
        for part in line.split("=", 1)[1].strip().split(";"):
            m = re.match(r"(.+?)\[(.*)\]", part)
            if m:
                for meth in m.group(2).split(","):
                    if meth.strip():
                        observable.add(norm(m.group(1) + "." + meth.strip()))

stat_edges = set()
for line in open(static_file):
    elems = [norm(x) for x in line.strip().split(":") if x and "RestTemplate" not in x and "restTemplate" not in x]
    elems = list(collapse([e for e in elems if e in observable]))
    for a, b in zip(elems, elems[1:]):
        stat_edges.add((a, b))

out, has_in = defaultdict(set), set()
for a, b in stat_edges:
    out[a].add(b)
    has_in.add(b)
stat_chains = set()
LIMIT = 2000000


def dfs(node, path, seen):
    if len(stat_chains) >= LIMIT:
        return
    nxt = [m for m in out.get(node, ()) if m not in seen]
    if not nxt or len(path) >= 25:
        stat_chains.add(path)
        return
    for m in nxt:
        dfs(m, path + (m,), seen | {m})


for s in [n for n in out if n not in has_in]:
    dfs(s, (s,), {s})

cross = lambda e: svc(e[0]) != svc(e[1])
pct = lambda a, b: 100.0 * a / b if b else 0.0
hit = dyn_edges & stat_edges
sc, dc = [e for e in stat_edges if cross(e)], [e for e in hit if cross(e)]
print(f"test traces used: {n_traces}   observable methods: {len(observable)}")
print(f"static edges: {len(stat_edges)} (cross-service {len(sc)})   dynamic edges: {len(dyn_edges)} (cross-service {len([e for e in dyn_edges if cross(e)])})")
print(f"EDGE coverage: {len(hit)} / {len(stat_edges)} = {pct(len(hit), len(stat_edges)):.1f}%   cross-service: {len(dc)} / {len(sc)} = {pct(len(dc), len(sc)):.1f}%")
ch = dyn_paths & stat_chains
print(f"static chains: {len(stat_chains)}   dynamic chains: {len(dyn_paths)}")
print(f"CHAIN coverage: {len(ch)} / {len(stat_chains)} = {pct(len(ch), len(stat_chains)):.2f}%")
print("dynamic edges NOT in static (first 8):")
for a, b in sorted(dyn_edges - stat_edges)[:8]:
    print("   ", a.replace(PREFIX, ""), "->", b.replace(PREFIX, ""))
print("dynamic chains NOT in static (first 3):")
for p in sorted(dyn_paths - stat_chains)[:3]:
    print("   ", " > ".join(x.replace(PREFIX, "") for x in p)[:230])
