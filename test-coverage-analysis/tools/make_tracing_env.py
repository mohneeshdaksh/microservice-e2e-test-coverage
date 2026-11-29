"""Build corrected tracing include lists for the services that miss declared methods.
Every class appears exactly ONCE (the tracing agent keeps only the last entry of a class), so missing
methods are merged into the existing entry. Prints one 'export VAR=...' line per service that has gaps.
Usage: python3 -I make_tracing_env.py <repo .env> <methods dir>  > tracing-env.sh
"""
import collections, glob, os, re, sys

env_file, methods_dir = sys.argv[1:3]
env = dict(line.split("=", 1) for line in open(env_file).read().splitlines() if "_OTEL_INSTRUMENTATION_METHODS_INCLUDE=" in line)
PLAIN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")     # anything else makes the agent reject the whole list

for controller_file in sorted(glob.glob(os.path.join(methods_dir, "ts-*.controller.txt"))):
    service = os.path.basename(controller_file)[: -len(".controller.txt")]
    var = service.upper().replace("-", "_") + "_OTEL_INSTRUMENTATION_METHODS_INCLUDE"
    if var not in env:
        continue
    classes = collections.OrderedDict()
    for part in env[var].split(";"):
        match = re.match(r"\s*(.+?)\[(.*)\]\s*$", part)
        if match:
            methods = classes.setdefault(match.group(1), [])
            methods += [m.strip() for m in match.group(2).split(",") if m.strip() and m.strip() not in methods]
        elif part.strip():
            sys.exit("cannot read an entry of %s: %r" % (var, part[:80]))
    added = 0
    for layer in ("controller", "service_impl", "repository"):
        for line in open(os.path.join(methods_dir, "%s.%s.txt" % (service, layer))):
            name = line.strip()
            if not name:
                continue
            cls, _, method = name.rpartition(".")
            if PLAIN.match(method) and method not in classes.get(cls, []):
                classes.setdefault(cls, []).append(method)
                added += 1
    if added:
        value = ";".join("%s[%s]" % (cls, ",".join(m)) for cls, m in classes.items())
        print("export %s='%s'" % (var, value))
        sys.stderr.write("%s: %d methods added\n" % (service, added))
