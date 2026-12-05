"""Summarise the automatic mutation study (scripts/rev_mutation.py).

Killed: a crash, or an alarm from group (i) (standard cycles or probe), (ii)
or (iii). A survivor whose outputs on every scenario equal the unmutated
model's (differential oracle) is counted as not observable on these scenarios:
either an equivalent mutant or code the scenarios never reach. The mutation
score is killed / (all - not observable). Host-simulated.

    python3 scripts/rev_mutation_summary.py
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

D = Path("docs/2026-12-05-revision/mutation")
rows = [json.loads(p.read_text()) for p in sorted(D.glob("m*.json"))]
out = Counter()
by_file = defaultdict(Counter)
by_op = defaultdict(Counter)
live = []
for r in rows:
    if not r.get("ok"):
        cls = "timeout" if r.get("error") == "timeout" else "crash"
    elif r["I_std"] or r["I_probe"] or r["II"] or r["III"]:
        cls = "killed"
    elif r["changed"]:
        cls = "live"
        live.append({k: r[k] for k in ("id", "file", "op", "loc", "orig")})
    else:
        cls = "unobservable"
    out[cls] += 1
    by_file[r["file"].split("/")[-1]][cls] += 1
    by_op[r["op"]][cls] += 1
    if r.get("ok"):
        for g in ("I_std", "I_probe", "II", "III"):
            out["by_" + g] += bool(r[g])
        out["I_std_or_II"] += bool(r["I_std"] or r["II"] or r["III"])
        out["only_probe"] += bool(r["I_probe"] and not (r["I_std"] or r["II"] or r["III"]))
killed = out["killed"] + out["crash"] + out["timeout"]
den = len(rows) - out["unobservable"]
summ = dict(n=len(rows), counts=dict(out), killed_incl_crash=killed,
            observable=den, score=killed / den if den else None,
            score_without_probe=(out["I_std_or_II"] + out["crash"] + out["timeout"]) / den if den else None,
            by_file={k: dict(v) for k, v in by_file.items()},
            by_op={k: dict(v) for k, v in by_op.items()}, live=live)
print(json.dumps(summ, indent=1))
(D.parent / "mutation-summary.json").write_text(json.dumps(summ, indent=1) + "\n")
