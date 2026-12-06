"""Review (R1 W5, R2 W2): score the forecast ladder on the opened test trips.

Each model is refitted with the settings of the ladder and the transformer
study, the epoch is chosen on validation exactly as before, and the network
at that epoch is scored on the seven test trips, which no choice ever saw.
Validation figures are reported beside them, so the refit can be checked
against the paper's table. Host-simulated.

    PYTHONPATH="src:." python3 scripts/rev_forecast_test.py
"""
import json
import pickle
from pathlib import Path

import numpy as np

from evpil.forecast import _openmp  # noqa: F401
from evpil.forecast.baselines import persistence
from evpil.forecast.metrics import per_horizon
from evpil.forecast.models import fit_lstm, fit_ridge, fit_transformer, fit_xgboost
from evpil.forecast.windows import WindowSpec, build_dataset, build_multitarget_dataset

df = pickle.loads(Path("data/i3_canonical.pkl").read_bytes())
sp = json.loads(Path("data/splits.json").read_text())
spec = WindowSpec(32, 30, 5)
X_tr, Y_tr, _, _ = build_dataset(df, sp["train"], spec)
X_va, Y_va, _, _ = build_dataset(df, sp["val"], spec)
X_te, Y_te, g_te, _ = build_dataset(df, sp["test"], spec)
print(f"test windows {len(Y_te)} from {len(set(g_te))} trips", flush=True)

def final(Y, P):
    return float(per_horizon(Y, P).rmse[-1])

res = {"n_test_windows": int(len(Y_te)), "test_trips": sp["test"]}
res["persistence"] = dict(val=final(Y_va, persistence(X_va, 30)),
                          test=final(Y_te, persistence(X_te, 30)))
r_va = fit_ridge(X_tr, Y_tr, X_va); r_te = fit_ridge(X_tr, Y_tr, X_te)
res["ridge"] = dict(val=final(Y_va, r_va.pred), test=final(Y_te, r_te.pred))
print("ridge", res["ridge"], flush=True)
# XGBoost stops on validation; predictions on test come from the same boosters.
import xgboost  # noqa: F401
x_va = fit_xgboost(X_tr, Y_tr, X_va, Y_va, seed=0, X_extra=X_te)
res["xgboost"] = dict(val=final(Y_va, x_va.pred),
                      test=final(Y_te, x_va.info["extra_pred"]))
print("xgb val", res["xgboost"], flush=True)

lv, lt = [], []
for s in range(5):
    o = fit_lstm(X_tr, Y_tr, X_va, Y_va, epochs=12, seed=s, X_extra=X_te)
    lv.append(final(Y_va, o.pred)); lt.append(final(Y_te, o.info["extra_pred"]))
    print("lstm", s, lv[-1], lt[-1], flush=True)
res["lstm_one_model"] = dict(val=float(np.mean(lv)), test=float(np.mean(lt)),
                             per_seed_val=lv, per_seed_test=lt)

Xm_tr, Ym_tr, _, _ = build_multitarget_dataset(df, sp["train"], spec)
Xm_va, Ym_va, _, _ = build_multitarget_dataset(df, sp["val"], spec)
Xm_te, Ym_te, _, _ = build_multitarget_dataset(df, sp["test"], spec)
tv, tt = [], []
for s in range(3):
    o = fit_transformer(Xm_tr, Ym_tr[:, :, 0], Xm_va, Ym_va[:, :, 0], epochs=12,
                        seed=s, X_extra=Xm_te)
    tv.append(final(Ym_va[:, :, 0], o.pred))
    tt.append(final(Ym_te[:, :, 0], o.info["extra_pred"]))
    print("transformer", s, tv[-1], tt[-1], flush=True)
res["transformer_plain_1ch_one_model"] = dict(
    val=float(np.mean(tv)), test=float(np.mean(tt)),
    per_seed_val=tv, per_seed_test=tt)
Path("docs/2026-12-05-revision/forecast-test-trips.json").write_text(
    json.dumps(res, indent=1, default=float) + "\n")
print(json.dumps({k: v for k, v in res.items() if isinstance(v, dict)}, indent=1, default=float))
