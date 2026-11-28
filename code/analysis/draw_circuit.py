import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path

out_dir = Path(__file__).resolve().parent.parent.parent / "report"

fig, ax = plt.subplots(figsize=(7.2, 2.3), dpi=300)
ax.set_xlim(0, 14)
ax.set_ylim(0.3, 6.7)
ax.axis('off')

# Style definitions
kw_box = dict(boxstyle="square,pad=0.35", fc="#f8fafc", ec="#475569", lw=1.1)
kw_demon = dict(boxstyle="square,pad=0.35", fc="#eff6ff", ec="#1e40af", lw=1.2)

# Johnson noise source
ax.text(1.3, 5.0, "Johnson Noise\nSource\n($R_{\\rm in}$, Bath $T$)", ha="center", va="center",
        bbox=kw_box, fontsize=8, fontfamily="serif")

# Pre-amp & Main amp
ax.text(3.7, 5.0, "Low-Noise\nAmplifier\n(LLE + HLE, $G$)", ha="center", va="center",
        bbox=kw_box, fontsize=8, fontfamily="serif")

# Bandpass filter
ax.text(5.9, 5.0, "Bandpass\nFilter\n(10 / 30 Hz)", ha="center", va="center",
        bbox=kw_box, fontsize=8, fontfamily="serif")

# LM311 Comparator
ax.text(8.5, 5.8, "LM311 Comparator\n(Pin 2: Sense, Pin 3: $V_{\\rm th}$)\nPull-up: 10 k$\\Omega$", ha="center", va="center",
        bbox=kw_demon, fontsize=8, fontfamily="serif")

# Arduino Controller
ax.text(11.8, 5.8, "Arduino Uno R3\nDigital Sense: D2\nRelay Gate: D7, ADC: A0", ha="center", va="center",
        bbox=kw_demon, fontsize=8, fontfamily="serif")

# Relay Switch
ax.text(8.5, 2.4, "Electromechanical\nRelay Module\n($t_{\\rm sw} \\sim 10$-$20$ ms)", ha="center", va="center",
        bbox=kw_demon, fontsize=8, fontfamily="serif")

# Storage Capacitor & Divider
ax.text(11.8, 2.4, "Storage Capacitor\n$C_s = 10\\,\\mu$F\n+ Divider (2$\\times 10\\,$k$\\Omega$)", ha="center", va="center",
        bbox=kw_box, fontsize=8, fontfamily="serif")

# Signal flow arrows
arrow_kw = dict(arrowstyle="->", lw=1.2, color="#0f172a")
ax.annotate("", xy=(2.6, 5.0), xytext=(2.2, 5.0), arrowprops=arrow_kw)
ax.annotate("", xy=(4.9, 5.0), xytext=(4.6, 5.0), arrowprops=arrow_kw)
ax.annotate("", xy=(7.1, 5.0), xytext=(6.7, 5.0), arrowprops=arrow_kw)

# Signal branching: to comparator input (up) and to relay COM (down)
ax.plot([7.3, 7.3], [2.4, 5.8], color="#0f172a", lw=1.2)
ax.plot(7.3, 5.0, 'o', color="#0f172a", markersize=4.5)
ax.annotate("", xy=(7.45, 5.8), xytext=(7.3, 5.8), arrowprops=arrow_kw)
ax.annotate("", xy=(7.45, 2.4), xytext=(7.3, 2.4), arrowprops=arrow_kw)

# Comparator output to Arduino D2
ax.annotate("", xy=(10.4, 5.8), xytext=(9.7, 5.8), arrowprops=arrow_kw)
ax.text(10.05, 6.05, "D2 (Read)", ha="center", va="bottom", fontsize=7.5, color="#1e40af", fontfamily="serif")

# Arduino D7 to Relay IN
ax.annotate("", xy=(9.7, 2.8), xytext=(11.0, 5.0), arrowprops=dict(arrowstyle="->", lw=1.1, color="#1e40af"))
ax.text(10.5, 4.0, "D7 (Drive)", ha="center", va="bottom", fontsize=7.5, color="#1e40af", fontfamily="serif", rotation=-48)

# Relay NO to Capacitor top plate
ax.annotate("", xy=(10.5, 2.4), xytext=(9.7, 2.4), arrowprops=arrow_kw)

# Divider midpoint back to Arduino A0
ax.annotate("", xy=(11.8, 5.0), xytext=(11.8, 3.2), arrowprops=dict(arrowstyle="->", lw=1.0, color="#64748b", ls="--"))
ax.text(12.05, 4.1, "A0 (Sense $\\times 2$)", ha="left", va="center", fontsize=7.5, color="#64748b", fontfamily="serif")

# Label banner
ax.text(7.2, 0.7, "Maxwell's Demon Stage: Autonomous Sensing and Feedback Loop",
        ha="center", va="center", fontsize=8.5, fontfamily="serif", fontstyle="italic", color="#1e3a8a",
        bbox=dict(boxstyle="round,pad=0.25", fc="#f1f5f9", ec="#cbd5e1", lw=0.8))

plt.tight_layout()
plt.savefig(out_dir / 'fig_circuit_diagram.png', dpi=300)
plt.close()
print("Updated circuit diagram generated.")

