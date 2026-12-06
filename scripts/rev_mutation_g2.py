"""Review round 3 (NEW-5): does gate G2 catch the mutants the audit missed?

The mutation study (scripts/rev_mutation.py) left 36 observable mutants that no
audit group flagged; the paper says they keep the energy account consistent
and are for validation against logged trips to find. This runs gate G2,
unchanged (scripts/validate_plant.validate_trip, identified parameters
unchanged), on each of those mutants over the 7 validation trips and the 7
test trips, and records the per-trip results.

A mutant counts as caught by G2 if the gate fails on a trip that the
unmutated model passes (the unmutated model fails one validation trip, B08,
on Part C; that trip cannot count). A crash also counts as caught. Each
mutant runs in its own process on a private copy of src/. Host-simulated.

    PYTHONPATH="src:." python3 scripts/rev_mutation_g2.py --jobs 3
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from scripts.rev_mutation import all_mutants, mutate  # noqa: E402

MUT = ROOT / "docs/2026-12-05-revision/mutation"
OUT = ROOT / "docs/2026-12-05-revision/mutation-g2"

HARNESS = r'''
import json, sys
from pathlib import Path
import numpy as np
sys.path[:0] = [SRC, "."]
from evpil.data.splits import Split, apply_split
from evpil.plant.auxiliary import AuxParams
from scripts.identify_params import build_params, load_eligible
from scripts.validate_plant import validate_trip, _logged_torque
res = {"ok": True, "trips": {}}
try:
    cfg = json.loads(Path("data/i3_params.json").read_text())
    ident = cfg["identified"]; grid = cfg.get("motor_efficiency_grid")
    params = build_params(ident["c_rr"], ident["cd"], ident["r0_ohm"],
                          AuxParams(**cfg["aux"]), ident.get("rot_mass_factor", 0.0),
                          None if grid is None else np.array(grid))
    sp = json.loads(Path("data/splits.json").read_text())
    df = load_eligible(Path("data/raw/i3"))
    _, val, test = apply_split(df, Split(sp["train"], sp["val"], sp["test"]))
    for split, frame in (("val", val), ("test", test)):
        for trip_id, trip in frame.groupby("trip_id"):
            trip = trip.reset_index(drop=True)
            tq = _logged_torque(Path("data/raw/i3"), trip_id, len(trip))
            r = validate_trip(params, trip, tq)
            res["trips"][trip_id] = {"split": split, **{k: float(v) for k, v in r.items()}}
except Exception as e:
    res = {"ok": False, "error": repr(e)[:300]}
print("@@" + json.dumps(res, default=float))
'''


def run(m, timeout=3000):
    tmp = Path(tempfile.mkdtemp(prefix="mutg2"))
    try:
        shutil.copytree(ROOT / "src", tmp / "src")
        if m is not None:
            (tmp / m["file"]).write_text(mutate(m["file"], m["op"], m["loc"]))
        code = f"SRC={str(tmp / 'src')!r}\n" + HARNESS
        env = dict(os.environ, PYTHONPATH=f"{tmp / 'src'}:.", OMP_NUM_THREADS="1")
        t0 = time.time()
        try:
            p = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                               capture_output=True, text=True, timeout=timeout)
            line = [ln for ln in p.stdout.splitlines() if ln.startswith("@@")]
            res = json.loads(line[-1][2:]) if line else {
                "ok": False, "error": (p.stderr or "")[-300:]}
        except subprocess.TimeoutExpired:
            res = {"ok": False, "error": "timeout"}
        res["wall_s"] = time.time() - t0
        return res
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def live_ids():
    ids = []
    for f in sorted(MUT.glob("m*.json")):
        r = json.loads(f.read_text())
        if r.get("ok") and r.get("changed") and not (
                r["I_std"] or r["I_probe"] or r["II"] or r["III"]):
            ids.append(r["id"])
    return ids


def verdict(base, r):
    if not r.get("ok"):
        return {"caught": True, "how": "crash", "new_fails": []}
    new = [t for t, v in r["trips"].items()
           if v["passes"] < 0.5 and base["trips"][t]["passes"] > 0.5]
    parts = sorted({p for t in new for p in "ABC"
                    if r["trips"][t][f"passes_{p}"] < 0.5})
    return {"caught": bool(new), "how": "gate" if new else None,
            "new_fails": new, "parts": parts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    bp = OUT / "control.json"
    if not bp.exists():
        b = run(None)
        assert b.get("ok"), b
        bp.write_text(json.dumps(b, indent=1))
    base = json.loads(bp.read_text())
    nb = sum(v["passes"] < 0.5 for v in base["trips"].values())
    print(f"control: {len(base['trips'])} trips, {nb} fail, {base['wall_s']:.0f}s", flush=True)
    ms = {m["id"]: m for m in all_mutants()}
    ids = live_ids()
    todo = [i for i in ids if not (OUT / f"m{i:04d}.json").exists()]
    print(f"{len(ids)} live mutants, {len(todo)} to run", flush=True)

    def work(i):
        r = run(ms[i]); r.update(ms[i]); r.update(verdict(base, r))
        (OUT / f"m{i:04d}.json").write_text(json.dumps(r, default=float))
        print(i, ms[i]["file"].split("/")[-1], ms[i]["op"], r["caught"], r.get("how"),
              r.get("new_fails"), f"{r['wall_s']:.0f}s", flush=True)

    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(work, todo))

    rows = [json.loads((OUT / f"m{i:04d}.json").read_text()) for i in ids]

    def moved(r):
        # Largest change of any G2 output against the unmutated model; zero
        # means the mutant never reaches anything the gate reads.
        return max(abs(r["trips"][t][k] - base["trips"][t][k])
                   for t in base["trips"] for k in base["trips"][t] if k != "split")

    def tally(sel):
        out = {}
        for r in sel:
            f = r["file"].split("/")[-1]
            out[f] = out.get(f, 0) + 1
        return {"n": len(sel), "by_file": out}
    summ = {"live_mutants": len(ids),
            "caught_by_g2": sum(r["caught"] for r in rows),
            "crash": sum(r.get("how") == "crash" for r in rows),
            "missed_outputs_moved_within_tolerance": tally(
                [r for r in rows if not r["caught"] and r.get("ok") and moved(r) > 0]),
            "missed_no_g2_output_changed": tally(
                [r for r in rows if not r["caught"] and r.get("ok") and moved(r) == 0]),
            "by_part": {p: sum(p in r.get("parts", []) for r in rows) for p in "ABC"},
            "missed": [{"id": r["id"], "file": r["file"].split("/")[-1], "op": r["op"],
                        "orig": r["orig"]} for r in rows if not r["caught"]],
            "control_failing_trips": [t for t, v in base["trips"].items() if v["passes"] < 0.5],
            "provenance": "host-simulated; gate G2 unchanged, identified parameters unchanged, "
                          "7 validation and 7 test trips"}
    (OUT.parent / "mutation-g2-summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps({k: v for k, v in summ.items() if k != "missed"}))


if __name__ == "__main__":
    main()
