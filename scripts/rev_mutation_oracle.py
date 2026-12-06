"""Round 5: does a specification oracle catch the mutants that escape both the
audit and gate G2?

Runs scripts/spec_oracle.py, unchanged, against every mutant of the mutation
study (scripts/rev_mutation.py), each in its own process on a private copy of
src/ with one file changed, and against the unmutated model, which must pass.
A mutant is caught if any function disagrees with the stated equations, or if
the check crashes. Reported for the 28 that escaped the audit and G2, for all
176 observable mutants, and for the 67 that changed no scenario output.
Host-simulated.

    PYTHONPATH="src:." python3 scripts/rev_mutation_oracle.py --jobs 1
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from scripts.rev_mutation import all_mutants, mutate  # noqa: E402

MUT = ROOT / "docs/2026-12-05-revision/mutation"
G2 = ROOT / "docs/2026-12-05-revision/mutation-g2-summary.json"
OUT = ROOT / "docs/2026-12-06-revision/mutation-oracle.json"

HARNESS = r'''
import json, sys
sys.path[:0] = [SRC, "."]
try:
    from scripts.identify_params import params_from_json
    from scripts import spec_oracle as O
    bad = O.check(params_from_json("data/i3_params.json"), O.load_modules())
    res = {"ok": True, "n_bad": len(bad), "functions": sorted({n for n, _ in bad})}
except Exception as e:
    res = {"ok": False, "error": repr(e)[:300]}
print("@@" + json.dumps(res))
'''


def run(m):
    tmp = Path(tempfile.mkdtemp(prefix="mutor"))
    try:
        shutil.copytree(ROOT / "src", tmp / "src")
        if m is not None:
            (tmp / m["file"]).write_text(mutate(m["file"], m["op"], m["loc"]))
        env = dict(os.environ, PYTHONPATH=f"{tmp / 'src'}:.", OMP_NUM_THREADS="1")
        try:
            p = subprocess.run([sys.executable, "-c", f"SRC={str(tmp / 'src')!r}\n" + HARNESS],
                               cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
            line = [ln for ln in p.stdout.splitlines() if ln.startswith("@@")]
            return json.loads(line[-1][2:]) if line else {"ok": False,
                                                          "error": (p.stderr or "")[-300:]}
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "timeout"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args()
    ctrl = run(None)
    assert ctrl.get("ok") and ctrl["n_bad"] == 0, ctrl
    ms = all_mutants()
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(run, ms))
    rows = []
    for m, r in zip(ms, res):
        audit = json.loads((MUT / f"m{m['id']:04d}.json").read_text())
        observable = bool(audit.get("changed")) or not audit.get("ok", True)
        audit_caught = (not audit.get("ok", True)) or any(
            audit.get(k) for k in ("I_std", "I_probe", "II", "III"))
        caught = (not r["ok"]) or r["n_bad"] > 0
        rows.append({"id": m["id"], "file": m["file"].split("/")[-1], "op": m["op"],
                     "observable": observable, "audit_caught": audit_caught,
                     "oracle_caught": caught, "oracle": r})
    escaped = {e["id"] for e in json.loads(G2.read_text())["missed"]}

    def score(sel):
        sel = list(sel)
        return {"n": len(sel), "caught": sum(r["oracle_caught"] for r in sel),
                "missed_ids": [r["id"] for r in sel if not r["oracle_caught"]]}
    obs = [r for r in rows if r["observable"]]
    summ = {
        "provenance": "host-simulated; scripts/spec_oracle.py unchanged against every mutant",
        "control_disagreements": ctrl["n_bad"],
        "escaped_audit_and_g2": score(r for r in rows if r["id"] in escaped),
        "observable": score(obs),
        "observable_missed_by_audit": score(r for r in obs if not r["audit_caught"]),
        "not_observable": score(r for r in rows if not r["observable"]),
        # audit, then G2 on what the audit missed, then this oracle
        "audit_g2_oracle_on_observable": sum(
            r["audit_caught"] or (r["id"] not in escaped) or r["oracle_caught"] for r in obs),
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summ, indent=1) + "\n")
    print(json.dumps({k: v for k, v in summ.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
