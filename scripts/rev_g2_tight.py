"""Round 5: gate G2 with its tolerances tightened as far as the model allows.

Post-processing of the stored per-trip G2 results (scripts/rev_mutation_g2.py):
each G2 statistic, plus the trip-energy and power-error fractions, gets a
uniform threshold equal to the unmutated model's own worst value over the 14
validation and test trips, the tightest uniform gate the model itself still
passes. A mutant is caught if it exceeds any threshold on any trip. This is
an optimistic upper limit for a trip gate on these trips: the thresholds are
set on the model being tested, with no margin. Host-simulated.

    python3 scripts/rev_g2_tight.py
"""
import json
from pathlib import Path

D = Path("docs/2026-12-05-revision/mutation-g2")
METRICS = ("torque_rel", "floor_rmse_frac", "power_rmse_frac", "soc_abs_error",
           "energy_err_frac")


def main():
    ctl = json.loads((D / "control.json").read_text())["trips"]
    thr = {m: max(abs(v[m]) for v in ctl.values()) for m in METRICS}
    missed = json.loads(Path("docs/2026-12-05-revision/mutation-g2-summary.json").read_text())["missed"]
    rows = []
    for mu in missed:
        trips = json.loads((D / f"m{mu['id']:04d}.json").read_text())["trips"]
        hits = sorted({m for v in trips.values() for m in METRICS
                       if abs(v[m]) > thr[m] * (1 + 1e-9)})
        rows.append({**mu, "caught": bool(hits), "metrics": hits})
    out = {"provenance": "host-simulated; post-processing of stored G2 results",
           "thresholds": thr, "n": len(rows), "caught": sum(r["caught"] for r in rows),
           "caught_ids": [r["id"] for r in rows if r["caught"]], "rows": rows}
    Path("docs/2026-12-06-revision/g2-tight.json").write_text(json.dumps(out, indent=1) + "\n")
    print(out["caught"], "of", out["n"], out["caught_ids"])


if __name__ == "__main__":
    main()
