"""Reconnect records whose parent (a service's incoming-request record) never reached Jaeger.
A disconnected group in service X is attached to the gateway's forwarding record that was sending a
request to X and whose time span encloses it. Raw traces are never changed: repaired copies are written.

Usage: python3 -I repair_links.py validate <traces dir> [more dirs]   (test the rule on intact links)
       python3 -I repair_links.py repair <traces dir> <output dir>
"""
import collections, glob, json, os, re, sys

GATEWAY = "tsnewgateway"


def tags(span):
    return {t["key"]: t["value"] for t in span["tags"]}


def parent_id(span):
    refs = span.get("references") or []
    return refs[0]["spanID"] if refs else None


def target_of(gateway_server_span):
    """'ts-contacts-service' or '..._ts-price-service' -> 'tscontactsservice' / 'tspriceservice'."""
    text = str(tags(gateway_server_span).get("http.route", "")) + " " + gateway_server_span["operationName"]
    m = re.search(r"ts-[a-z0-9-]+", text)
    return m.group(0).replace("-", "") if m else None


def forwards(trace, spans, service):
    """(client span, target service) for every request the gateway forwards in this trace."""
    for s in trace["spans"]:
        if service(s) == GATEWAY and tags(s).get("span.kind") == "client":
            p = spans.get(parent_id(s))
            if p is not None and service(p) == GATEWAY and tags(p).get("span.kind") == "server":
                yield s, target_of(p)


def candidates(fw, svc, start, end, slack=2000):
    """forwarding records to svc that enclose [start, end] (microseconds, with a little slack)."""
    found = [c for c, t in fw if t == svc and c["startTime"] - slack <= start and end <= c["startTime"] + c["duration"] + slack]
    return sorted(found, key=lambda c: c["duration"])


def load(path):
    return json.load(open(path))


def main():
    mode = sys.argv[1]
    if mode == "validate":
        seen, res = set(), collections.Counter()
        for d in sys.argv[2:]:
            for f in glob.glob(os.path.join(d, "*.json")):
                for t in load(f)["data"]:
                    if t["traceID"] in seen:
                        continue
                    seen.add(t["traceID"])
                    spans = {s["spanID"]: s for s in t["spans"]}
                    service = lambda s: t["processes"][s["processID"]]["serviceName"]
                    fw = list(forwards(t, spans, service))
                    for s in t["spans"]:
                        truth = parent_id(s)
                        if service(s) == GATEWAY or tags(s).get("span.kind") != "server" or truth not in spans:
                            continue
                        if service(spans[truth]) != GATEWAY:
                            continue
                        c = candidates(fw, service(s), s["startTime"], s["startTime"] + s["duration"])
                        if not c:
                            res["no candidate"] += 1
                        else:
                            res["correct" if c[0]["spanID"] == truth else "WRONG"] += 1
                            if len(c) > 1:
                                res["(had more than one candidate)"] += 1
        print("intact links tested:", sum(v for k, v in res.items() if not k.startswith("(")))
        for k, v in res.items():
            print("   %-32s %d" % (k, v))
        return
    src, out = sys.argv[2], sys.argv[3]
    os.makedirs(out, exist_ok=True)
    total = collections.Counter()
    unresolved = collections.Counter()
    for f in glob.glob(os.path.join(src, "*.json")):
        doc = load(f)
        for t in doc["data"]:
            spans = {s["spanID"]: s for s in t["spans"]}
            service = lambda s: t["processes"][s["processID"]]["serviceName"]
            fw = list(forwards(t, spans, service))
            groups = collections.defaultdict(list)
            for s in t["spans"]:
                p = parent_id(s)
                if p and p not in spans and service(s) != GATEWAY:
                    groups[(p, service(s))].append(s)
            for (_, svc), members in groups.items():
                start = min(m["startTime"] for m in members)
                end = max(m["startTime"] + m["duration"] for m in members)
                c = candidates(fw, svc, start, end)
                if not c:
                    total["left disconnected"] += 1
                    unresolved[svc] += 1
                    continue
                total["reconnected" if len(c) == 1 else "reconnected (smallest of several)"] += 1
                for m in members:
                    m["references"] = [{"refType": "CHILD_OF", "traceID": t["traceID"], "spanID": c[0]["spanID"]}]
        json.dump(doc, open(os.path.join(out, os.path.basename(f)), "w"))
    for k, v in total.items():
        print("   %-36s %d" % (k, v))
    if unresolved:
        print("   left disconnected, by service:", dict(unresolved))


main()
