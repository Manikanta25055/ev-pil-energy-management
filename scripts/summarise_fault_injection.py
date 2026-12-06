"""Pool the fault-injection parts into one detection matrix and a figure.

    PYTHONPATH="src:." python3 scripts/summarise_fault_injection.py

Reads docs/2026-12-04-fault-injection/part-*.json and learner-*.json,
writes summary.json, matrix.csv and paper/figures/fig-fault-matrix.png.
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from evpil.plant.faults import BY_ID, FAULTS  # noqa: E402

D = Path("docs/2026-12-04-fault-injection")
CHECKS = [("G2", "Logged-trip gate G2"),
          ("UTPRE", "Unit tests before the fault"),
          ("REP", "Repeat run"),
          ("I", "Audit (i) conservation"),
          ("II", "Audit (ii) sweeps"),
          ("III", "Audit (iii) invariance"),
          ("IV", "Audit (iv) learner, half budget"),
          ("UT", "Unit tests today"),
          ("REG", "Regression vs trusted model")]


def main() -> int:
    results, control = {}, None
    for f in sorted(glob.glob(str(D / "part-*.json"))):
        d = json.loads(Path(f).read_text())
        control = control or d["control"]
        results.update(d["results"])
    learners = {}
    for f in glob.glob(str(D / "learner-*.json")):
        d = json.loads(Path(f).read_text())
        learners[d["fault"]] = d
    for fid, r in results.items():
        r["IV"] = ({"caught": learners[fid]["caught"]} if fid in learners
                   else {"caught": None})
    ids = [f.fid for f in FAULTS if f.fid in results]
    mat = np.full((len(ids), len(CHECKS)), np.nan)
    for i, fid in enumerate(ids):
        for j, (k, _) in enumerate(CHECKS):
            c = results[fid][k]["caught"]
            mat[i, j] = np.nan if c is None else float(c)

    audit_cols = [j for j, (k, _) in enumerate(CHECKS) if k in ("I", "II", "III", "IV")]
    pre_cols = [j for j, (k, _) in enumerate(CHECKS) if k in ("G2", "UTPRE", "REP")]
    any_audit = np.nanmax(mat[:, audit_cols], axis=1) > 0
    any_pre = np.nanmax(mat[:, pre_cols], axis=1) > 0
    summary = {
        "n_faults": len(ids),
        "control_false_alarms": [k for k in ("I", "II", "III", "REP", "UT", "UTPRE")
                                 if control[k]["caught"]],
        "control_learner": learners.get("none"),
        "caught_per_check": {k: int(np.nansum(mat[:, j]))
                             for j, (k, _) in enumerate(CHECKS)},
        "caught_by_audit": [f for f, a in zip(ids, any_audit) if a],
        "missed_by_audit": [f for f, a in zip(ids, any_audit) if not a],
        "caught_by_pre_fault_safeguards": [f for f, a in zip(ids, any_pre) if a],
        "missed_by_pre_fault_safeguards": [f for f, a in zip(ids, any_pre) if not a],
        "missed_by_everything_but_tests_today": [
            f for f, a, p in zip(ids, any_audit, any_pre) if not a and not p],
        "audit_fired": {fid: {"I": results[fid]["I"]["fired"],
                              "II": results[fid]["II"]["flags"]}
                        for fid in ids},
        "learner": {fid: {c: {k: v[k] for k in ("gap_pct", "learned_rmse",
                                                "rule_rmse")}
                          for c, v in learners[fid]["evals"].items()}
                    for fid in learners},
        "effect": {fid: results[fid]["effect"] for fid in ids},
        "control_effect": control["effect"],
    }
    (D / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    lines = ["fault,name,direction," + ",".join(k for k, _ in CHECKS)]
    for i, fid in enumerate(ids):
        f = BY_ID[fid]
        lines.append(",".join([fid, f.name, f.direction] + [
            "" if np.isnan(x) else str(int(x)) for x in mat[i]]))
    (D / "matrix.csv").write_text("\n".join(lines) + "\n")

    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"], "pdf.fonttype": 42, "svg.fonttype": "none"})
    fig, ax = plt.subplots(figsize=(7.16, 4.75), dpi=300)
    shown = np.where(np.isnan(mat), 0.5, mat)
    ax.imshow(shown, cmap=matplotlib.colors.ListedColormap(
        ["#f2f2f2", "#d0d0d0", "#2b6cb0"]), vmin=0, vmax=1, aspect="auto")
    for i in range(len(ids)):
        for j in range(len(CHECKS)):
            if np.isnan(mat[i, j]):
                ax.text(j, i, "n/a", ha="center", va="center", fontsize=8)
            elif mat[i, j]:
                ax.text(j, i, "caught", ha="center", va="center", fontsize=8,
                        color="white")
    ax.set_xticks(range(len(CHECKS)))
    ax.set_xticklabels([n for _, n in CHECKS], rotation=40, ha="right",
                       fontsize=8)
    ax.set_yticks(range(len(ids)))
    ax.set_yticklabels([f"{fid} {BY_ID[fid].name}" for fid in ids], fontsize=8)
    ax.axvline(2.5, color="black", lw=0.8)
    ax.axvline(6.5, color="black", lw=0.8)
    fig.tight_layout()
    fig.savefig("paper/figures/fig-fault-matrix.png", dpi=600)
    fig.savefig("paper/figures/fig-fault-matrix.svg")
    fig.savefig("paper/figures/fig-fault-matrix.pdf")
    print(json.dumps({k: summary[k] for k in (
        "control_false_alarms", "caught_per_check", "missed_by_audit",
        "missed_by_pre_fault_safeguards",
        "missed_by_everything_but_tests_today")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
