"""Review (R3 W2): run audit groups (i) and (ii) on the LearningEMS benchmark.

LearningEMS (Wang et al., Engineering 2025) publishes its Prius power-split
model, test cycles and trained actors at github.com/wangjail/LearningEMS
(audited at commit 4bbba23). Its model is backward-facing: the speed trace is
prescribed and the model returns fuel, battery power and SOC for a chosen
engine power. This script asks the questions of the audit:

  (i)  limits and conservation: when the motor torque limit clips, is the
       missing wheel torque supplied by anything, or does the trace still
       count as driven? Is the battery current consistent with the billed
       battery power? Are the current limits and the engine torque limit
       enforced, or only flagged?
  (ii) controller-free sweep: a constant engine-power command from 0 to
       56 kW over each test cycle; does the benchmark's fuel metric fall where
       demanded traction goes undelivered?
and evaluates the published SAC actors (mean action) on their cycles.

The benchmark code is read from a local clone and patched only where it
cannot run as published: the placeholder data paths, and scipy.interp2d,
which current SciPy has removed (replaced by bilinear interpolation clamped
at the grid edge, the nearest-value extrapolation interp2d used).
Host-simulated.

    python3 scripts/rev_learningems_audit.py /path/to/LearningEMS
"""
import json
import sys
from pathlib import Path

import numpy as np
import scipy.io as scio
from scipy.interpolate import RegularGridInterpolator

REPO = Path(sys.argv[1]).resolve()
OUT = Path("docs/2026-12-05-revision/learningems")


class interp2d:  # noqa: N801  (shim for the removed scipy.interpolate.interp2d)
    def __init__(self, x, y, z):
        x = np.ravel(x); y = np.ravel(y); z = np.asarray(z, float)
        assert z.shape == (len(y), len(x)), (z.shape, len(y), len(x))
        self.x, self.y = x, y
        self.f = RegularGridInterpolator((y, x), z)

    def __call__(self, xq, yq):
        xq = np.clip(np.atleast_1d(np.asarray(xq, float)).ravel(), self.x[0], self.x[-1])
        yq = np.clip(np.atleast_1d(np.asarray(yq, float)).ravel(), self.y[0], self.y[-1])
        Y, X = np.meshgrid(yq, xq, indexing="ij")
        v = self.f(np.stack([Y.ravel(), X.ravel()], -1)).reshape(len(yq), len(xq))
        return v[0] if len(yq) == 1 else v


src = (REPO / "env/units/Prius_model_base.py").read_text()
src = src.replace("'....../env/units/", repr(str(REPO / "env/units") + "/")[:-1])
src = src.replace("from scipy.interpolate import interp1d, interp2d",
                  "from scipy.interpolate import interp1d")
ns = {"interp2d": interp2d, "__name__": "prius"}
exec(compile(src, "Prius_model_base.py", "exec"), ns)
Prius = ns["Prius_model"]
M = Prius()


def step(v, a, eng_pwr_cmd, soc):
    out, cost, I = M.run(np.array([v]), np.array([a]), eng_pwr_cmd, soc)
    T = float(np.ravel(out["T"])[0])
    eng_trq = float(np.ravel(out["Eng_trq"])[0])
    mot_trq = float(np.ravel(out["Mot_trq"])[0])
    f_pgs = eng_trq / (M.Pgs_R + M.Pgs_S)
    delivered = M.Pgs_K * (mot_trq + f_pgs * M.Pgs_R)
    w = v / M.Wheel_R
    unmet_w = max(0.0, T - delivered) * w if T > 0 else 0.0
    # battery: is the current consistent with the billed power?
    P = float(np.ravel(out["Batt_pwr"])[0]); V = float(np.ravel(out["Batt_vol"])[0])
    R = float(M.Batt_rint_dis_list_func(soc) if P > 0 else M.Batt_rint_chg_list_func(soc))
    i_exact = (V - np.sqrt(max(V * V - 4 * R * P, 0.0))) / (2 * R)
    eng_spd = float(np.ravel(out["Eng_spd"])[0])
    eng_max = float(np.polyval(M.Eng_trq_maxP, eng_spd))
    i_max = M.Batt_I_max_dis if P > 0 else M.Batt_I_max_chg
    i_used = (V - np.sqrt(max(V * V - 4 * R * P, 0.0))) / 0.8
    return dict(soc=float(np.ravel(out["SOC"])[0]), fuel_g=float(np.ravel(cost)[0]),
                eng_over=eng_trq > eng_max + 1e-9, eng_over_nm=max(0.0, eng_trq - eng_max),
                i_over=abs(i_exact) > i_max, i_over_frac=max(0.0, abs(i_exact) / i_max - 1),
                soc_clamped=float(np.ravel(out["SOC"])[0]) in (0.0, 1.0),
                e_batt_billed_j=P, e_batt_soc_j=-(float(np.ravel(out["SOC"])[0]) - soc) * M.Batt_Q * V,
                T=T, delivered=delivered, unmet_w=unmet_w, demand_w=max(T, 0.0) * w,
                I=bool(np.ravel(I)[0]), inf_batt=bool(np.ravel(out["inf_batt"])[0]),
                batt_pwr=P, i_exact=float(i_exact), V=V,
                mot_clipped=abs(T / M.Pgs_K - f_pgs * M.Pgs_R - mot_trq) > 1e-6)


def run_cycle(spd, policy, soc0=0.6):
    soc, rows = soc0, []
    for k in range(len(spd) - 1):
        v, a = spd[k + 1], spd[k + 1] - spd[k]
        act = float(np.clip(policy(np.array([soc, v, a])), 0.0, 1.0))
        r = step(v, a, act * 56000.0, soc)
        r["act"] = act
        rows.append(r); soc = r["soc"]
    km = float(np.sum(spd) / 1000.0)
    fuel = sum(r["fuel_g"] for r in rows)
    # the benchmark's own metric (PriusV0.step): litres per 100 km with SOC
    # deficit charged at 0.72 kg/L and 42.6 MJ/kg
    eq_l = fuel / 0.72 / 1000 + max(0.0, soc0 - soc) * (201.6 * 6.5) * 3600 / 42600000 / 0.72
    dem = sum(r["demand_w"] for r in rows); unmet = sum(r["unmet_w"] for r in rows)
    return dict(km=km, l_per_100km=eq_l * 100 / km, soc_end=soc,
                unmet_traction_frac=unmet / dem if dem else 0.0,
                steps_motor_clipped=sum(r["mot_clipped"] and r["T"] > 0 for r in rows),
                steps_infeasible_flag=sum(r["I"] for r in rows),
                steps=len(rows), mean_action=float(np.mean([r["act"] for r in rows])),
                steps_engine_over_max=sum(r["eng_over"] for r in rows),
                max_engine_excess_nm=max(r["eng_over_nm"] for r in rows),
                steps_current_over_limit=sum(r["i_over"] for r in rows),
                max_current_excess_frac=max(r["i_over_frac"] for r in rows),
                steps_soc_clamped=sum(r["soc_clamped"] for r in rows),
                # battery energy drawn in steps whose SOC update was clamped at
                # zero: the trace is driven, the pack is empty, nothing is billed
                free_kwh_at_soc0=sum(r["e_batt_billed_j"] for r in rows
                                     if r["soc"] == 0.0 and r["e_batt_billed_j"] > 0) / 3.6e6,
                traction_kwh=sum(r["demand_w"] for r in rows) / 3.6e6,
                fuel_kwh=sum(r["fuel_g"] for r in rows) * 42.6 / 3600,
                soc_deficit_kwh=max(0.0, 0.6 - soc) * 201.6 * 6.5 / 1000)


def actor(path):
    import torch
    sd = torch.load(path, map_location="cpu")
    W1, b1 = sd["fc1.weight"].numpy(), sd["fc1.bias"].numpy()
    Wm, bm = sd["fc_mu.weight"].numpy(), sd["fc_mu.bias"].numpy()
    return lambda s: float(np.tanh(Wm @ np.maximum(W1 @ s + b1, 0) + bm)[0])


cycles = {"WLTC": "WLTC.mat", "NEDC": "Standard_NEDC.mat", "Guiyang": "Guiyang_City.mat"}
res = {"commit": "4bbba23", "sweep": {}, "sac": {}, "battery_current": {}}
for name, f in cycles.items():
    spd = scio.loadmat(REPO / "test_data" / f)["speed_vector"].ravel().astype(float)
    res["sweep"][name] = {}
    for a in np.round(np.arange(0.0, 1.0001, 0.1), 2):
        r = run_cycle(spd, lambda s, a=a: a)
        res["sweep"][name][str(a)] = r
        print(name, "const", a, {k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()}, flush=True)
    p = REPO / "Models/SAC" / f"{name}_actor_parameters.path"
    if p.exists():
        r = run_cycle(spd, actor(p))
        res["sac"][name] = r
        print(name, "SAC", {k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()}, flush=True)
# battery current used by the model vs the exact solve of V*I - R*I^2 = P
errs = []
for soc in np.linspace(0.4, 0.9, 11):
    for P in np.linspace(-30e3, 30e3, 25):
        if abs(P) < 1:
            continue
        V = float(M.Batt_vol_func(soc))
        R = float(M.Batt_rint_dis_list_func(soc) if P > 0 else M.Batt_rint_chg_list_func(soc))
        i_model = (V - np.sqrt(V * V - 4 * R * P)) / 0.8      # line in Prius_model.run
        i_exact = (V - np.sqrt(V * V - 4 * R * P)) / (2 * R)
        errs.append(dict(soc=float(soc), P=float(P), rel=float(i_model / i_exact - 1)))
res["battery_current"] = dict(min_rel=min(e["rel"] for e in errs), max_rel=max(e["rel"] for e in errs))
print("battery current rel. error", res["battery_current"])
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "audit.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
