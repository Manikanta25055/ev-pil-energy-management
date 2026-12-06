"""Methodology flowchart: the whole pipeline, from logged trips to validation.
Vector output; no results are shown.

The arrows follow the method of Section III: the vehicle model is identified
and validated (Algorithm 1); the learned policy is trained on that model
(Algorithm 3) while the rules are hand-set (Algorithm 2); both run on the
target against the host model; the paired comparison feeds the audit trigger
of group (iv) (Algorithm 4), whose finding loops back to the model; the audit
itself is tested by Algorithm 5; the lower bound uses the model directly."""
import sys; sys.path.insert(0, "paper")
import figstyle as fs
from matplotlib.patches import FancyBboxPatch, Polygon

fig, ax = fs.figure("page", height=2.95)
ax.set_xlim(0, 100); ax.set_ylim(-1.5, 49.5); ax.axis("off"); ax.grid(False)

W = 14.4
X = [1.0 + i * 16.8 for i in range(6)]          # column left edges
TOP, MID, BOT = (30.0, 9.0), (17.5, 9.0), (5.0, 9.0)
BLUE = ("#eef2f8", fs.C[0]); ORANGE = ("#fbefe9", fs.C[1])


def box(col, row, text, style, y0=None, h=None):
    x = X[col]
    y, hh = row if row else (y0, h)
    if y0 is not None:
        y, hh = y0, h
    ax.add_patch(FancyBboxPatch((x, y), W, hh, boxstyle="round,pad=0.2,rounding_size=1.0",
                                facecolor=style[0], edgecolor=style[1], linewidth=0.8))
    ax.text(x + W / 2, y + hh / 2, text, ha="center", va="center", fontsize=8)
    return x, y, hh


def arrow(x0, y0, x1, y1, ls="-"):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", lw=0.8, color="black", linestyle=ls,
                                shrinkA=0, shrinkB=0))


def line(xs, ys):
    ax.plot(xs, ys, color="black", lw=0.8, solid_capstyle="butt")


def label(x, y, t, **kw):
    ax.text(x, y, t, fontsize=8, ha=kw.pop("ha", "center"), va=kw.pop("va", "center"),
            style="italic", **kw)


titles = ["Vehicle model", "Controllers", "Processor in the loop",
          "Comparison", "Audit trigger", "Audit and report"]
for c, t in enumerate(titles):
    ax.text(X[c] + W / 2 - (1.0 if c == 5 else 0), 42.6, t, ha="center", va="center", fontsize=8.5,
            fontweight="bold", color=fs.C[0])

cx = [x + W / 2 for x in X]

# 1 vehicle model
box(0, TOP, "Logged BMW i3 trips\n(eligibility fixed\nbefore any fit)", BLUE)
box(0, MID, "Identify longitudinal,\nmotor and battery\nmodels", BLUE)
box(0, BOT, "Validate on held-out\ntrips, gate G2\n(Algorithm 1)", BLUE)
arrow(cx[0], TOP[0], cx[0], MID[0] + MID[1])
arrow(cx[0], MID[0], cx[0], BOT[0] + BOT[1])

# 2 controllers: rules hand-set, SAC trained on the validated model
box(1, TOP, "Rule-based manager,\nhand-set constants\n(Algorithm 2)", ORANGE)
box(1, MID, "One firmware image\nper controller", ORANGE)
box(1, BOT, "SAC policy trained\non the model\n(Algorithm 3)", ORANGE)
arrow(cx[1], TOP[0], cx[1], MID[0] + MID[1])
arrow(cx[1], BOT[0] + BOT[1], cx[1], MID[0])

# 3 processor in the loop (one tall box)
box(2, None, "ESP32-S3 runs the\nmanager at 10 Hz;\nhost steps the model\nevery 10 ms;\nfactor sweep, three\npaired noise draws",
    BLUE, y0=13.0, h=18.0)
arrow(X[1] + W, MID[0] + MID[1] / 2, X[2], MID[0] + MID[1] / 2)

# 4 comparison
box(3, TOP, "Comparable scale:\nshed heat charged\nback", ORANGE)
box(3, MID, "Paired differences;\nWilcoxon, bootstrap,\nTOST", ORANGE)
box(3, BOT, "Lower bound on\nenergy at fixed\nspeed", ORANGE)
arrow(cx[3], TOP[0], cx[3], MID[0] + MID[1])
arrow(X[2] + W, MID[0] + MID[1] / 2, X[3], MID[0] + MID[1] / 2)

# bus: the validated model feeds training, the loop and the bound
ybus = 1.6
line([cx[0], cx[0]], [BOT[0], ybus])
line([cx[0], cx[3]], [ybus, ybus])
arrow(cx[1], ybus, cx[1], BOT[0])
arrow(cx[2], ybus, cx[2], 13.0)
arrow(cx[3], ybus, cx[3], BOT[0])
label((cx[0] + cx[1]) / 2, ybus - 1.6, "validated model")

# 5 decision: group (iv) trigger
dx, dy, hw, hh = cx[4], MID[0] + MID[1] / 2, 6.9, 7.6
ax.add_patch(Polygon([(dx - hw, dy), (dx, dy + hh), (dx + hw, dy), (dx, dy - hh)],
                     closed=True, facecolor=BLUE[0], edgecolor=BLUE[1], linewidth=0.8))
ax.text(dx, dy, "Learned and\nrules differ\nby > 2%?", ha="center", va="center", fontsize=8)
arrow(X[3] + W, dy, dx - hw, dy)

# 6 audit and report
box(5, TOP, "Audit groups (i)-(iv)\n(Algorithm 4);\nfix any fault", BLUE)
box(5, MID, "Test the audit:\nplanted faults,\nmutants (Algorithm 5),\nopen benchmark", ORANGE)
box(5, BOT, "Report comparison\nand headroom", BLUE)
ytop = TOP[0] + TOP[1] / 2
line([dx, dx], [dy + hh, ytop]); arrow(dx, ytop, X[5], ytop)
label(dx - 1.6, ytop - 2.2, "yes", ha="right")
ybot = BOT[0] + BOT[1] / 2
line([dx, dx], [dy - hh, ybot])
label(dx - 1.6, ybot + 2.6, "no", ha="right")
arrow(X[3] + W, ybot, X[5], ybot)
arrow(cx[5], TOP[0], cx[5], MID[0] + MID[1], ls="--")

# loop: a fault found by the audit sends the work back to the model
yloop = 46.6
xg = X[0] + W + 1.2
xr = X[5] + W - 0.4                               # right of the column title
line([xr, xr], [TOP[0] + TOP[1] + 0.2, yloop])
line([xr, xg], [yloop, yloop])
line([xg, xg], [yloop, MID[0] + MID[1] / 2])
arrow(xg, MID[0] + MID[1] / 2, X[0] + W, MID[0] + MID[1] / 2)
label((xg + xr) / 2, yloop + 1.6, "fault found: correct the model, retrain and rerun")

fs.save(fig, "fig-method-flow")
