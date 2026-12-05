"""Review (R1 W2, W3): no-retake reanalysis, equivalence test, spread check.

Reads the same run files as scripts/paper_repeat_stats.py and the
'-disturbed' files that hold every run set aside under the 16-frame rule.

 (a) No retakes: for every cell, the FIRST attempt is used, whether or not it
     exceeded 16 dropped frames.
 (b) No exclusions: (a) plus the two communication-delay conditions of the
     single-draw corrected campaign (seed offset 0 only), 14 conditions.
 (c) Exact Wilcoxon TOST over the 12 condition means at margins of 0.5% and
     1.0%: equivalence is shown at margin d if both one-sided tests
     (median < +d and median > -d) give p < 0.05.
 (d) The effect without the downhill and 10x-noise conditions.
 (e) Paired difference against the rule arm's own spread across draws.
 (f) Dropped frames by arm.

PIL-evaluated (energy) and target-measured (frames). No new runs.

    python3 scripts/rev_reanalysis.py
"""
import json
import statistics as st
from itertools import product
from pathlib import Path

CELLS = [("driving_condition", "urban"), ("driving_condition", "highway"),
         ("driving_condition", "aggressive_mixed"), ("road_grade", "uphill"),
         ("road_grade", "downhill"), ("battery_state", "high"),
         ("battery_state", "medium"), ("battery_state", "low"),
         ("sensor_noise", "elevated"), ("sensor_noise", "severe"),
         ("driver_aggression", "brisk"), ("driver_aggression", "aggressive")]
DELAY = [("comm_delay", "one_period"), ("comm_delay", "three_periods")]


def runs(path):
    return {(r["scenario"], r["level"]): r
            for r in json.loads(Path(path).read_text())["runs"]}


def first_attempt(main, disturbed):
    out = dict(main)
    out.update(disturbed)      # a set-aside run is the first attempt of its cell
    return out


def w_plus_dist(n):
    """Exact null distribution of W+ for n non-zero values."""
    counts = {}
    for s in product((0, 1), repeat=n):
        w = sum(r + 1 for r, b in enumerate(s) if b)
        counts[w] = counts.get(w, 0) + 1
    return counts, 2 ** n


def wilcoxon(x):
    x = [v for v in x if v != 0]
    n = len(x)
    order = sorted(range(n), key=lambda i: abs(x[i]))
    w_plus = sum(r + 1 for r, i in enumerate(order) if x[i] > 0)
    dist, tot = w_plus_dist(n)
    p_less = sum(c for w, c in dist.items() if w <= w_plus) / tot     # H1: median < 0
    p_greater = sum(c for w, c in dist.items() if w >= w_plus) / tot  # H1: median > 0
    return dict(n=n, w_plus=w_plus, p_less=p_less, p_greater=p_greater,
                p_two_sided=min(1.0, 2 * min(p_less, p_greater)))


def tost(x, margin):
    up = wilcoxon([v - margin for v in x])["p_less"]       # median < +margin
    lo = wilcoxon([v + margin for v in x])["p_greater"]    # median > -margin
    return dict(margin_pct=margin, p_upper=up, p_lower=lo,
                equivalent=max(up, lo) < 0.05)


def main():
    e = lambda r: r["equivalent_wh_per_km"]
    orig = json.loads(Path("docs/week11-pil-corrected.json").read_text())["runs"]
    r0 = {(r["scenario"], r["level"]): r for r in orig if r["controller"] == "rule"}
    a0 = {(r["scenario"], r["level"]): r for r in orig if r["controller"] == "actor"}
    r0_dist = runs("docs/week11-pil-corrected-rule-disturbed.json")
    analysed = {0: (r0, a0)}
    raw = {0: (first_attempt(r0, r0_dist), a0)}
    for off in (100, 200):
        rr = runs(f"docs/2026-10-14-pil-repeats-rule-s{off}.json")
        aa = runs(f"docs/2026-10-14-pil-repeats-actor-s{off}.json")
        analysed[off] = (rr, aa)
        raw[off] = (first_attempt(rr, runs(f"docs/2026-10-14-pil-repeats-rule-s{off}-disturbed.json")),
                    first_attempt(aa, runs(f"docs/2026-10-14-pil-repeats-actor-s{off}-disturbed.json")))

    def cond_means(sets):
        rows = []
        for c in CELLS:
            d = [100 * (e(sets[o][1][c]) / e(sets[o][0][c]) - 1) for o in sets]
            rr = [e(sets[o][0][c]) for o in sets]
            rows.append(dict(cell="/".join(c), diffs=d, mean=st.mean(d),
                             rule_spread_pct=100 * (max(rr) - min(rr)) / min(rr)))
        return rows

    out = {}
    for name, sets in (("analysed", analysed), ("no_retakes", raw)):
        rows = cond_means(sets)
        m = [r["mean"] for r in rows]
        out[name] = dict(rows=rows, median=st.median(m),
                         higher=sum(v > 0 for v in m), wilcoxon=wilcoxon(m),
                         runs_higher=sum(v > 0 for r in rows for v in r["diffs"]),
                         n_runs=sum(len(r["diffs"]) for r in rows))
    # (b) + delay conditions, single draw, first attempt
    m14 = [r["mean"] for r in out["no_retakes"]["rows"]]
    delay = []
    for c in DELAY:
        d = 100 * (e(a0[c]) / e(raw[0][0][c]) - 1)
        delay.append(dict(cell="/".join(c), diff=d,
                          rule_rmse=raw[0][0][c]["tracking_rmse_mps"],
                          learned_rmse=a0[c]["tracking_rmse_mps"]))
        m14.append(d)
    out["no_retakes_no_exclusions"] = dict(delay=delay, median=st.median(m14),
                                           higher=sum(v > 0 for v in m14),
                                           wilcoxon=wilcoxon(m14), n=len(m14))
    m = [r["mean"] for r in out["analysed"]["rows"]]
    out["tost"] = [tost(m, 0.5), tost(m, 1.0)]
    keep = [r["mean"] for r in out["analysed"]["rows"]
            if r["cell"] not in ("road_grade/downhill", "sensor_noise/severe")]
    out["without_downhill_and_10x"] = dict(median=st.median(keep), n=len(keep),
                                           higher=sum(v > 0 for v in keep),
                                           wilcoxon=wilcoxon(keep),
                                           tost=[tost(keep, 0.5), tost(keep, 1.0)])
    sp = [r["rule_spread_pct"] for r in out["analysed"]["rows"]]
    out["rule_spread_across_draws"] = dict(
        median_pct=st.median(sp), max_pct=max(sp),
        conditions_where_mean_diff_exceeds_rule_spread=sum(
            r["mean"] > r["rule_spread_pct"] for r in out["analysed"]["rows"]))
    # (f) frames
    fr = {"rule": [], "actor": []}
    for o, (rr, aa) in raw.items():
        for c in CELLS:
            fr["rule"].append(rr[c]["dropped_frames"])
            fr["actor"].append(aa[c]["dropped_frames"])
    out["first_attempt_frames"] = {
        k: dict(median=st.median(v), mean=st.mean(v), over16=sum(x > 16 for x in v),
                n=len(v)) for k, v in fr.items()}
    Path("docs/2026-12-05-revision/reanalysis.json").write_text(
        json.dumps(out, indent=1) + "\n")
    for k in ("analysed", "no_retakes"):
        print(k, {x: out[k][x] for x in ("median", "higher", "wilcoxon", "runs_higher", "n_runs")})
    print("no exclusions", {x: out["no_retakes_no_exclusions"][x] for x in ("median", "higher", "wilcoxon", "delay")})
    print("tost", out["tost"])
    print("w/o downhill,10x", out["without_downhill_and_10x"])
    print("spread", out["rule_spread_across_draws"])
    print("frames", out["first_attempt_frames"])


if __name__ == "__main__":
    main()
