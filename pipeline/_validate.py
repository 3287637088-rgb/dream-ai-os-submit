import json, sys
for p in sys.argv[1:]:
    d = json.load(open(p, encoding="utf-8"))
    print("VALID", p.split("/")[-1])
    if "scenes" in d:
        print("  shots=", len(d["scenes"]), "sum=", sum(s.get("duration_sec", 0) for s in d["scenes"]))
