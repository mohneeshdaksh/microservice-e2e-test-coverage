"""Independent check of the tracing: every controller / service method JaCoCo saw run during a run should
also be in the traces, unless logins and idle time alone run it (the runner's logins are not traced as tests).
Usage: python3 -I crosscheck_jacoco.py <run folder> <methods dir> <login-baseline jacoco dir>
"""
import glob, json, os, sys
import xml.etree.ElementTree as ET

run, methods_dir, baseline = sys.argv[1:4]
P = "com.cloudhubs.trainticket."
wanted = set()
for layer in ("controller", "service_impl"):
    for f in glob.glob(os.path.join(methods_dir, "*.%s.txt" % layer)):
        wanted |= {l.strip() for l in open(f) if l.strip()}


def jacoco(folder):
    out = set()
    for path in glob.glob(os.path.join(folder, "*.xml")):
        for cls in ET.parse(path).getroot().iter("class"):
            for m in cls.findall("method"):
                if any(c.get("type") == "METHOD" and int(c.get("covered")) for c in m.findall("counter")):
                    out.add(cls.get("name").replace("/", ".") + "." + m.get("name"))
    return out & wanted


traced = set()
for f in glob.glob(os.path.join(run, "traces", "*.json")):
    for t in json.load(open(f))["data"]:
        for s in t["spans"]:
            g = {x["key"]: x["value"] for x in s["tags"]}
            if g.get("code.namespace", "").startswith(P):
                traced.add(g["code.namespace"] + "." + g.get("code.function", ""))
ran, by_login = jacoco(os.path.join(run, "jacoco")), jacoco(baseline)
missed = sorted(ran - traced - by_login)
login_only = sorted((ran - traced) & by_login)
print("controller + service methods: JaCoCo saw %d run, traces hold %d" % (len(ran), len(traced & wanted)))
print("run but not traced, explained by logins/idle alone: %d" % len(login_only))
for m in login_only:
    print("   (login) " + m.replace(P, ""))
print("RUN BUT NOT TRACED, unexplained: %d" % len(missed))
for m in missed:
    print("   " + m.replace(P, ""))
