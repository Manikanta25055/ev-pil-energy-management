"""Review (R2 W1): refit the chassis coefficients with c_d fixed and with priors.

The free fit gives c_rr 2.2 times a coastdown value and c_d 0.22 against a
published 0.29. This script repeats the identification of
scripts/identify_params.py (same eight training trips, same efficiency map
and auxiliary model, read from data/i3_params.json) three ways:

  free   : c_rr, c_d, r0, e free (reproduces the paper's fit), with the
           nominal parameter covariance and correlation from the Jacobian;
  fixed  : c_d fixed at the published 0.29 with A = 2.38 m^2 (C_dA 0.69);
  prior  : Gaussian priors c_d ~ N(0.29, 0.015^2) and c_rr ~ N(0.0088, 0.002^2)
           (the 0.00878 coastdown value of [inl2013leaf]), as extra residual
           rows scaled by the free fit's residual RMSE (a MAP estimate).

Each fit is then checked by gate G2 on validation and on the opened test
trips. Host-simulated. Writes docs/2026-12-05-revision/refit-priors.json and
one params file per variant under data/ (gitignored like i3_params.json is not;
written beside it as i3_params_<variant>.json).

    PYTHONPATH="src:." python3 scripts/rev_refit_priors.py
"""
import json
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from evpil.data.splits import Split, apply_split
from evpil.plant.auxiliary import AuxParams
from scripts.identify_params import build_params, load_eligible, simulate_trip
from scripts.validate_plant import _logged_torque, validate_trip

cfg = json.loads(Path("data/i3_params.json").read_text())
aux = AuxParams(**cfg["aux"])
grid = np.array(cfg["motor_efficiency_grid"])
sp = json.loads(Path("data/splits.json").read_text())
df = load_eligible(Path("data/raw/i3"))
train, val, test = apply_split(df, Split(sp["train"], sp["val"], sp["test"]))
trips = cfg["fit_trips"]
subsets = [train[train.trip_id == t].reset_index(drop=True) for t in trips]
obs = [(t.v_batt_v * t.i_batt_a).to_numpy() for t in subsets]
N = sum(len(o) for o in obs)


def data_res(c_rr, cd, r0, rot):
    p = build_params(c_rr, cd, r0, aux, rot, grid)
    return np.concatenate([(simulate_trip(p, t) - o) / 1000.0
                           for t, o in zip(subsets, obs)])


lo = np.array([0.004, 0.150, 0.010, 0.00])
hi = np.array([0.025, 0.450, 0.200, 0.30])
xs = np.array([0.01, 0.1, 0.05, 0.05])
x0 = np.array([0.010, 0.290, 0.050, 0.08])
out = {"fit_trips": trips, "n_samples": N}


def g2(params, frame):
    rows = []
    for tid in sorted(frame.trip_id.unique()):
        trip = frame[frame.trip_id == tid].reset_index(drop=True)
        r = validate_trip(params, trip, _logged_torque(Path("data/raw/i3"), tid, len(trip)))
        rows.append(r)
    return dict(worst_A=max(r["torque_rel"] for r in rows),
                worst_B=max(r["floor_rmse_frac"] for r in rows),
                worst_C_pp=100 * max(r["soc_abs_error"] for r in rows),
                median_energy_err=float(np.median([r["energy_err_frac"] for r in rows])),
                passes=int(sum(r["passes"] for r in rows)), n=len(rows))


def report(name, x, fun, jac, free_idx):
    sigma = float(np.sqrt(np.sum(fun[:N] ** 2) / (N - len(free_idx))))
    J = jac[:N][:, free_idx] if jac is not None else None
    cov = corr = None
    if J is not None:
        cov = sigma ** 2 * np.linalg.inv(J.T @ J)
        sd = np.sqrt(np.diag(cov))
        corr = (cov / np.outer(sd, sd)).tolist()
        cov = cov.tolist()
    params = build_params(*x[:2], x[2], aux, x[3], grid)
    t = time.time()
    entry = dict(c_rr=x[0], cd=x[1], r0=x[2], rot=x[3], rmse_kw=sigma,
                 free=[("c_rr", "cd", "r0", "rot")[i] for i in free_idx],
                 cov=cov, corr=corr, g2_val=g2(params, val), g2_test=g2(params, test))
    out[name] = entry
    print(name, {k: v for k, v in entry.items() if k not in ("cov",)}, f"{time.time()-t:.0f}s", flush=True)
    ident = dict(cfg["identified"], c_rr=x[0], cd=x[1], r0_ohm=x[2], rot_mass_factor=x[3])
    Path(f"data/i3_params_{name}.json").write_text(json.dumps(dict(cfg, identified=ident), indent=2))


t0 = time.time()
r = least_squares(lambda x: data_res(*x), x0, bounds=(lo, hi), x_scale=xs,
                  xtol=1e-10, ftol=1e-10)
print(f"free fit {time.time()-t0:.0f}s", flush=True)
report("free", r.x, r.fun, r.jac, [0, 1, 2, 3])
sig_free = float(np.sqrt(np.mean(r.fun ** 2)))

CD_PUB = 0.29
f = lambda y: data_res(y[0], CD_PUB, y[1], y[2])
r2 = least_squares(f, x0[[0, 2, 3]], bounds=(lo[[0, 2, 3]], hi[[0, 2, 3]]),
                   x_scale=xs[[0, 2, 3]], xtol=1e-10, ftol=1e-10)
J = np.zeros((len(r2.fun), 4)); J[:, [0, 2, 3]] = r2.jac
report("fixed_cd", np.array([r2.x[0], CD_PUB, r2.x[1], r2.x[2]]), r2.fun, J, [0, 2, 3])

PRI = {"cd": (0.29, 0.015), "c_rr": (0.0088, 0.002)}
def fp(x):
    pr = [sig_free * (x[1] - PRI["cd"][0]) / PRI["cd"][1],
          sig_free * (x[0] - PRI["c_rr"][0]) / PRI["c_rr"][1]]
    return np.concatenate([data_res(*x), pr])
r3 = least_squares(fp, x0, bounds=(lo, hi), x_scale=xs, xtol=1e-10, ftol=1e-10)
report("prior", r3.x, r3.fun, r3.jac, [0, 1, 2, 3])
out["priors"] = PRI
Path("docs/2026-12-05-revision/refit-priors.json").write_text(
    json.dumps(out, indent=1, default=float) + "\n")
print("done", f"{time.time()-t0:.0f}s")
