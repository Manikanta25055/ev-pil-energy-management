"""Review (R3 W1): automatically generated mutants of the plant, scored by the audit.

The 17 planted faults of the fault-injection study were written by hand by
people who knew the original bug. This generates mutants mechanically with
standard operators (the operator set of mutation tools such as mutmut [Jia &
Harman 2011]) over every runtime function of the plant modules, and runs the
audit groups of scripts/run_fault_injection.py, unchanged, against each:

  operators  arithmetic (+ <-> -, * <-> /), relational (< <-> <=, > <-> >=,
             == <-> !=), numeric constant (n -> n + 1), min <-> max,
             unary minus removed, and <-> or
  checks     audit group (i) on the standard scenarios, group (i) on the two
             launch-and-stop probe scenarios, group (ii), group (iii)
  oracle     a differential oracle: any change, beyond 1e-9 relative, in any
             output of any scenario against the unmutated plant. A mutant the
             oracle does not see changes nothing the scenarios exercise; it is
             counted as equivalent-or-latent and left out of the score.

Each mutant runs in its own process on a private copy of src/ with one file
changed. Host-simulated.

    PYTHONPATH="src:." python3 scripts/rev_mutation.py --list
    PYTHONPATH="src:." python3 scripts/rev_mutation.py --jobs 6
"""
from __future__ import annotations

import argparse
import ast
import copy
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
TARGETS = {
    "src/evpil/plant/plant.py": {"_torque_for_power", "step", "reset"},
    "src/evpil/plant/battery.py": {"ocv_v", "r0_at", "terminal_voltage_v", "emf_v",
                                   "current_for_power", "clamp_current", "battery_step"},
    "src/evpil/plant/regen.py": {"split_braking"},
    "src/evpil/plant/longitudinal.py": {"road_load"},
    "src/evpil/plant/motor.py": {"efficiency", "electrical_power_w", "clamp_torque"},
    "src/evpil/plant/auxiliary.py": {"aux_power_w"},
}
OUT = ROOT / "docs/2026-12-05-revision/mutation"

BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}
CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
       ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}


def _in_targets(tree, names):
    """Yield nodes inside the named functions, skipping docstrings."""
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef,)) and fn.name in names:
            body = fn.body
            if body and isinstance(body[0], ast.Expr) and isinstance(
                    getattr(body[0], "value", None), ast.Constant):
                body = body[1:]
            for stmt in body:
                for node in ast.walk(stmt):
                    yield node


def candidates(path: str):
    tree = ast.parse((ROOT / path).read_text())
    out = []
    for node in _in_targets(tree, TARGETS[path]):
        loc = (node.lineno, node.col_offset) if hasattr(node, "lineno") else None
        if isinstance(node, ast.BinOp) and type(node.op) in BIN:
            out.append(("AOR", loc, type(node.op).__name__))
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in CMP:
            out.append(("ROR", loc, type(node.ops[0]).__name__))
        elif (isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
              and not isinstance(node.value, bool)):
            out.append(("CRP", loc, repr(node.value)))
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id in ("min", "max")):
            out.append(("MMS", loc, node.func.id))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            out.append(("UOD", loc, "-"))
        elif isinstance(node, ast.BoolOp):
            out.append(("LOR", loc, type(node.op).__name__))
    return out


def mutate(path: str, op: str, loc) -> str:
    tree = ast.parse((ROOT / path).read_text())
    done = False

    class T(ast.NodeTransformer):
        def generic_visit(self, node):
            nonlocal done
            node = super().generic_visit(node)
            if done or not hasattr(node, "lineno") or (node.lineno, node.col_offset) != tuple(loc):
                return node
            if op == "AOR" and isinstance(node, ast.BinOp) and type(node.op) in BIN:
                node.op = BIN[type(node.op)](); done = True
            elif op == "ROR" and isinstance(node, ast.Compare) and len(node.ops) == 1 \
                    and type(node.ops[0]) in CMP:
                node.ops = [CMP[type(node.ops[0])]()]; done = True
            elif op == "CRP" and isinstance(node, ast.Constant) and isinstance(
                    node.value, (int, float)) and not isinstance(node.value, bool):
                node.value = node.value + 1; done = True
            elif op == "MMS" and isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id in ("min", "max"):
                node.func.id = "max" if node.func.id == "min" else "min"; done = True
            elif op == "UOD" and isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
                done = True
                return node.operand
            elif op == "LOR" and isinstance(node, ast.BoolOp):
                node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And(); done = True
            return node

    new = T().visit(tree)
    if not done:
        raise RuntimeError(f"mutation not applied: {path} {op} {loc}")
    ast.fix_missing_locations(new)
    return ast.unparse(new)


def all_mutants():
    ms = []
    for path in TARGETS:
        for op, loc, what in candidates(path):
            ms.append({"id": len(ms), "file": path, "op": op, "loc": list(loc), "orig": what})
    return ms


HARNESS = r'''
import json, sys, numpy as np
sys.path[:0] = [SRC, "."]
from scripts import run_fault_injection as R
from evpil.control import sim
from evpil.control.cycles import load_cycle
res = {"ok": True, "staged": True}
# Staged: the checks run in the audit's order and stop at the first alarm, so
# a killed mutant records the first group that caught it. A mutant no group
# catches runs everything, plus the regression signature for the
# differential oracle.
try:
    sig = {}
    scen = R._SCEN()
    order = [n for n in scen if "launch" not in n] + [n for n in scen if "launch" in n]
    res["I_std"] = res["I_probe"] = res["II"] = res["III"] = False
    for name in order:
        cyc, pol, kw = scen[name]
        r, rec = R.recorded_run(cyc, pol, **kw)
        bad = R.invariants(r, rec, kw.get("t_ambient_c", 12.0))
        if any(x > 0 for x in bad.values()):
            res["I_probe" if "launch" in name else "I_std"] = True
            break
        sig[name] = R.summary(r)
    if not (res["I_std"] or res["I_probe"]):
        gii = R.group_ii(); res["II"] = gii["caught"]; res["II_flags"] = gii["flags"]
        sig["ii"] = gii["rows"]
        if not res["II"]:
            res["III"] = R.group_iii()["caught"]
            if not res["III"]:
                sig["reg"] = R.regression(None)["values"]
                res["sig"] = sig
except Exception as e:  # a crash is a kill by any check that runs
    res = {"ok": False, "error": repr(e)[:300]}
print("@@" + json.dumps(res, default=float))
'''


def run_mutant(m, timeout=1500):
    tmp = Path(tempfile.mkdtemp(prefix="mut"))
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


def differs(a, b, rel=1e-9):
    if isinstance(a, dict):
        return any(differs(a[k], b.get(k)) for k in a) if isinstance(b, dict) else True
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(a - b) > rel * max(1.0, abs(a), abs(b)) or (a != a) != (b != b)
        except TypeError:
            return True
    return a != b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", type=int, nargs="*")
    a = ap.parse_args()
    ms = all_mutants()
    if a.list:
        from collections import Counter
        print(len(ms), Counter(m["op"] for m in ms), Counter(m["file"] for m in ms))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    base_path = OUT / "control.json"
    if not base_path.exists():
        base = run_mutant(None)
        assert base.get("ok"), base
        base_path.write_text(json.dumps(base, default=float))
    base = json.loads(base_path.read_text())
    assert not (base["I_std"] or base["I_probe"] or base["II"] or base["III"]), "control alarm"
    todo = [m for m in ms if (a.only is None or m["id"] in a.only)
            and not (OUT / f"m{m['id']:04d}.json").exists()]
    print(f"{len(ms)} mutants, {len(todo)} to run", flush=True)

    def work(m):
        r = run_mutant(m)
        r.update(m)
        if r.get("ok") and "sig" in r:
            r["changed"] = differs(base["sig"], r["sig"])
            r.pop("sig")
        elif r.get("ok"):
            r["changed"] = True        # killed: an alarm is a changed output
        (OUT / f"m{m['id']:04d}.json").write_text(json.dumps(r, default=float))
        print(m["id"], m["file"].split("/")[-1], m["op"], m["loc"], "ok" if r.get("ok") else "CRASH",
              {k: r.get(k) for k in ("I_std", "I_probe", "II", "III", "changed")},
              f"{r['wall_s']:.0f}s", flush=True)

    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(work, todo))


if __name__ == "__main__":
    main()
