"""Methodology flowchart: the whole pipeline, from logged trips to validation.
Vector output; no results are shown."""
import sys; sys.path.insert(0, "paper")
import figstyle as fs
from matplotlib.patches import FancyBboxPatch

COLS = [
    ("1  Vehicle model", [
        "Logged BMW i3 trips\n(eligibility fixed first)",
        "Identify longitudinal,\nmotor, battery models",
        "Gate G2 on held-out\ntrips (Algorithm 1)"]),
    ("2  Controllers", [
        "Rule-based manager\n(Algorithm 2)",
        "SAC policy trained\non host (Algorithm 3)",
        "One firmware image\nper controller"]),
    ("3  Processor in the loop", [
        "ESP32-S3: speed loop\n100 Hz, manager 10 Hz",
        "Host model steps on\neach 10 ms frame",
        "Factor sweep, three\npaired noise draws"]),
    ("4  Comparison", [
        "Paired differences on\nthe comparable scale",
        "Wilcoxon, bootstrap,\nequivalence (TOST)",
        "Lower bound on energy\nat fixed speed"]),
    ("5  Audit and validation", [
        "Audit groups (i)-(iv)\n(Algorithm 4)",
        "Planted faults and\nmutants (Algorithm 5)",
        "Open benchmark;\nsealed test trips"]),
]
fig, ax = fs.figure("page", height=2.75)
ax.set_xlim(0, 100); ax.set_ylim(0, 40); ax.axis("off"); ax.grid(False)
bw, bh, gx = 17.6, 8.2, 20.2
for c, (title, boxes) in enumerate(COLS):
    x = 1.2 + c * gx
    ax.text(x + bw / 2, 38.2, title, ha="center", va="center", fontsize=8.5,
            fontweight="bold", color=fs.C[0])
    for r, txt in enumerate(boxes):
        y = 27.5 - r * 11.5
        ax.add_patch(FancyBboxPatch((x, y), bw, bh, boxstyle="round,pad=0.25,rounding_size=1.2",
                                    facecolor="#eef2f8" if c % 2 == 0 else "#fbefe9",
                                    edgecolor=fs.C[0] if c % 2 == 0 else fs.C[1], linewidth=0.8))
        ax.text(x + bw / 2, y + bh / 2, txt, ha="center", va="center", fontsize=8)
        if r < 2:
            ax.annotate("", xy=(x + bw / 2, y - 3.6), xytext=(x + bw / 2, y - 0.3),
                        arrowprops=dict(arrowstyle="-|>", lw=0.8, color="black"))
    if c < len(COLS) - 1:
        ax.annotate("", xy=(x + gx - 0.4, 19.7), xytext=(x + bw + 0.6, 19.7),
                    arrowprops=dict(arrowstyle="-|>", lw=1.0, color="black"))
fs.save(fig, "fig-method-flow")
