"""Review (R2 W2): exploratory G2 replay of the summer (category A) i3 trips.

Every summer trip fails the eligibility rule fixed before any fit, because its
heater channel cannot be corroborated (no LIN channel in 26 of 32; CAN and LIN
disagree in the other 6). Those trips are therefore outside the gate. This
replays them anyway with the CAN auxiliary channel taken at face value, to see
whether the winter-identified model is grossly wrong in warm weather. It is not
a gate result. Trips that are missing SoC, include charging, or fail to load
are skipped and listed. Host-simulated.

    PYTHONPATH="src:." python3 scripts/rev_summer_trips.py
"""
import json
import statistics as st
from pathlib import Path

import numpy as np

from evpil.data.eligibility import assess_all
from evpil.plant.auxiliary import AuxParams
from scripts.identify_params import DIALECT, MAPPING, build_params
from evpil.data.i3_loader import load_all_trips
from scripts.validate_plant import _logged_torque, validate_trip

root = Path("data/raw/i3")
cfg = json.loads(Path("data/i3_params.json").read_text())
ident = cfg["identified"]
grid = cfg.get("motor_efficiency_grid")
params = build_params(ident["c_rr"], ident["cd"], ident["r0_ohm"],
                      AuxParams(**cfg["aux"]), ident.get("rot_mass_factor", 0.0),
                      None if grid is None else np.array(grid))
verd = assess_all(root)
a_ids = sorted(t for t in verd.trip_id if t.startswith("TripA"))
rows, skipped = [], {}
for tid in a_ids:
    try:
        df = load_all_trips(root, MAPPING, DIALECT, trip_ids=[tid])
    except Exception as e:  # noqa: BLE001
        skipped[tid] = f"load: {type(e).__name__}: {e}"[:120]
        continue
    if df.soc_frac.isna().mean() > 0.01:
        skipped[tid] = "SoC missing"
        continue
    if df.soc_frac.iloc[-1] > df.soc_frac.iloc[0]:
        skipped[tid] = "SoC rose"
        continue
    df = df.reset_index(drop=True)
    r = validate_trip(params, df, _logged_torque(root, tid, len(df)))
    r.update(trip_id=tid, t_ambient_mean_c=float(df.t_ambient_c.mean()),
             km=float(np.sum(df.v_mps.to_numpy() * np.gradient(df.t_s.to_numpy())) / 1000))
    rows.append(r)
    print(tid, round(r["t_ambient_mean_c"], 1), "A", round(r["torque_rel"], 3),
          "B", round(r["floor_rmse_frac"], 3), "E", round(r["energy_err_frac"], 3),
          "C", round(100 * r["soc_abs_error"], 2), flush=True)
summ = {}
if rows:
    for k in ("torque_rel", "floor_rmse_frac", "energy_err_frac", "soc_abs_error",
              "t_ambient_mean_c"):
        v = [r[k] for r in rows if np.isfinite(r[k])]
        summ[k] = dict(median=st.median(v), max=max(v), min=min(v), n=len(v))
    for part in ("passes_A", "passes_B", "passes_C", "passes"):
        summ[part] = sum(r[part] for r in rows)
summ["n_replayed"] = len(rows)
print(json.dumps(summ, indent=1))
Path("docs/2026-12-05-revision/summer-trips.json").write_text(json.dumps(
    dict(note="exploratory; summer trips fail the eligibility rule; CAN aux taken at face value",
         summary=summ, skipped=skipped, rows=rows), indent=1, default=float) + "\n")
