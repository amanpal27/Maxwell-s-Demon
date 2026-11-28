"""Figures for the slides.

Measured inputs: Maxwell Demon Project/measured_data (trim log 28 Oct, A1 readings 29 Oct)
and Data/phase2_static.txt (pot sweep). Model curves are computed here from the physics.
Run:  python slides/plots.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
from scipy.signal import lfilter

matplotlib.use("pgf")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
LOG = ROOT.parent / "Maxwell Demon Project" / "measured_data"
FIG = HERE / "figs"
FIG.mkdir(exist_ok=True)

INK = "#1c2733"
MUTED = "#6b7680"
GRID = "#e6e9ec"
BLUE = "#2459a6"
RED = "#c0392b"
TEAL = "#0b8a72"

plt.rcParams.update({
    "pgf.texsystem": "pdflatex",
    "pgf.rcfonts": False,
    "pgf.preamble": r"\usepackage[T1]{fontenc}\usepackage[default]{lato}\usepackage{newtxsf}",
    "font.family": "sans-serif",
    "font.size": 8,
    "axes.labelsize": 8,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 7,
    "axes.edgecolor": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
    "axes.linewidth": 0.6,
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.top": True,
    "ytick.right": True,
    "xtick.major.size": 3,
    "ytick.major.size": 3,
    "xtick.minor.size": 1.6,
    "ytick.minor.size": 1.6,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "axes.grid": False,
    "legend.frameon": False,
    "savefig.transparent": True,
})

kB = 1.380649e-23
T = 300.0
DT = 0.2e-3  # comparator sampling interval


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("wrote", name)


def H2(p):
    p = np.clip(p, 1e-15, 1 - 1e-15)
    return -p * np.log(p) - (1 - p) * np.log(1 - p)


def ou(nstep, fc, seed):
    a = np.exp(-DT * 2 * np.pi * fc)
    w = np.random.default_rng(seed).standard_normal(nstep)
    return lfilter([np.sqrt(1 - a * a)], [1, -a], w)


# measured: comparator trim, serial log of 28 Oct
tr = pd.read_csv(LOG / "trim_serial_2026-10-28.csv")
fig, ax = plt.subplots(figsize=(2.9, 2.0))
ax.axhline(50, color=MUTED, lw=0.6, ls=(0, (4, 3)))
ax.plot(tr.line, tr.percent_high, "-o", color=BLUE, lw=0.7, ms=3.2, mfc="white", mew=0.8)
e = tr[tr.stage == "e"]
ax.plot(e.line, e.percent_high, "o", color=BLUE, ms=3.2)
ax.set_xlabel("serial report")
ax.set_ylabel(r"time HIGH at pin 7 (\%)")
ax.set_xlim(0, 26)
ax.set_ylim(-4, 100)
ax.set_yticks([0, 25, 50, 75, 100])
ax.text(21.5, 60, rf"${e.percent_high.mean():.1f}\pm{e.percent_high.std():.1f}$\,\%", ha="center", fontsize=7.5, color=BLUE)
ax.text(2, 30, r"21.7\,\%", ha="center", fontsize=7, color=MUTED)
save(fig, "trim")

# measured: pot sweep with pin 2 held at 3.29 V
txt = (DATA / "phase2_static.txt").read_text().splitlines()
i0 = next(i for i, l in enumerate(txt) if l.startswith("pot_frac"))
rows = [l.split(",") for l in txt[i0 + 1:] if l and l[0].isdigit()]
ps = pd.DataFrame(rows, columns=["frac", "v3", "d2"]).astype(float)
fig, ax = plt.subplots(figsize=(2.3, 2.0))
ax.axvline(3.29, color=RED, lw=0.7, ls=(0, (4, 3)))
vv = np.linspace(0, 5, 400)
ax.plot(vv, (vv < 3.29).astype(float), color=MUTED, lw=0.6)
ax.plot(ps.v3, ps.d2, "o", color=BLUE, ms=3.6)
ax.set_xlabel("pin 3 (V)")
ax.set_ylabel("D2")
ax.set_yticks([0, 1])
ax.set_ylim(-0.25, 1.35)
ax.set_xlim(0, 5)
ax.text(3.18, 1.17, "pin 2 = 3.29 V", ha="right", fontsize=7, color=RED)
save(fig, "sweep")

# measured: rms along the front end, 29 Oct
a1 = pd.read_csv(LOG / "a1_noise_2026-10-29.csv")
r = a1.groupby("node").rms_mV.mean()
fig, ax = plt.subplots(figsize=(2.6, 1.75))
labels = ["Gain OUT", "signal row", "pin 2"]
vals = [358.9, r["signal_row"], r["pin2"]]
ax.bar(range(3), vals, color=[BLUE, RED, RED], width=0.55)
ax.set_yscale("log")
ax.set_ylim(3, 1000)
ax.set_xticks(range(3))
ax.set_xticklabels(labels)
ax.set_ylabel("rms (mV)")
ax.tick_params(axis="x", length=0)
ax.xaxis.set_ticks_position("bottom")
for i, v in enumerate(vals):
    ax.text(i, v * 1.25, f"{v:.0f}", ha="center", fontsize=7, color=INK)
save(fig, "frontend")

# model: decision accuracy against readout delay
M = 1_500_000
delays = np.arange(0, 201)  # samples, 0 to 40 ms
res = {}
for fc in (10, 30):
    x = ou(M, fc, seed=1 if fc == 10 else 2)
    s = (x > 0).astype(np.int32)
    cs = np.concatenate([[0], np.cumsum(s)])
    for tau in (5, 20, 80):
        N = int(round(tau / 0.2))
        e = np.arange(N + 5, M - 300, 7)
        cnt = cs[e] - cs[e - N]
        m = np.where(2 * cnt == N, s[e - 1], (2 * cnt > N).astype(np.int32))
        res[(fc, tau)] = np.array([(m == s[e - 1 + k]).mean() for k in delays])
d_ms = delays * 0.2
cols = {5: BLUE, 20: RED, 80: TEAL}
fig, axs = plt.subplots(1, 2, figsize=(5.3, 1.8), sharey=True, gridspec_kw=dict(wspace=0.08))
for ax, fc in zip(axs, (10, 30)):
    ax.axvspan(5, 10, color=GRID, lw=0)
    ax.axhline(0.5, color=MUTED, lw=0.6, ls=(0, (4, 3)))
    for tau in (5, 20, 80):
        ax.plot(d_ms, res[(fc, tau)], color=cols[tau], lw=1.2, label=rf"$\tau={tau}$ ms")
    ax.set_xlim(0, 40)
    ax.set_xlabel("delay after the window (ms)")
    ax.text(0.96, 0.9, rf"$\Delta f={fc}$ Hz", transform=ax.transAxes, ha="right", fontsize=7.5, color=INK)
    ax.text(7.5, 0.875, "relay", ha="center", fontsize=6.5, color=MUTED)
axs[0].set_ylim(0.48, 0.9)
axs[0].set_ylabel(r"accuracy $1-p_e$")
axs[0].legend(loc="lower left", bbox_to_anchor=(0.32, 0.38), handlelength=1.6)
save(fig, "accuracy_model")
for key, v in res.items():
    print(key, "d=0:", round(v[0], 3), "d=5ms:", round(v[25], 3))

# model: information per cycle against delay (10 Hz band)
fig, ax = plt.subplots(figsize=(2.75, 1.8))
ax.axvspan(5, 10, color=GRID, lw=0)
for tau in (5, 20, 80):
    ax.plot(d_ms, np.log(2) - H2(res[(10, tau)]), color=cols[tau], lw=1.2, label=rf"$\tau={tau}$ ms")
ax.set_xlim(0, 40)
ax.set_ylim(0, 0.32)
ax.set_xlabel("delay after the window (ms)")
ax.set_ylabel(r"$I(m;x)$ (nat per cycle)")
ax.legend(loc="upper right", handlelength=1.6)
ax.text(7.5, 0.012, "relay", ha="center", fontsize=6.5, color=MUTED)
save(fig, "info_model")

# model: sensing precision of the window average
def var_model(Nn, fc):
    tc = 1e3 / (2 * np.pi * fc)
    kk = np.arange(1, Nn)
    cov = np.arcsin(np.exp(-kk * 0.2 / tc)) / (2 * np.pi)
    return (Nn * 0.25 + 2 * np.sum((Nn - kk) * cov)) / Nn ** 2


NN = np.unique(np.round(np.logspace(np.log10(10), np.log10(5000), 70)).astype(int))
fig, ax = plt.subplots(figsize=(2.9, 1.8))
ax.plot(NN, 0.25 / NN, color=MUTED, lw=0.9, ls=(0, (4, 3)), label=r"Cram\'er-Rao, $1/4N$")
ax.plot(NN, [var_model(n, 30) for n in NN], color=RED, lw=1.2, label=r"30 Hz, $\tau_c=5.3$ ms")
ax.plot(NN, [var_model(n, 10) for n in NN], color=BLUE, lw=1.2, label=r"10 Hz, $\tau_c=15.9$ ms")
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlim(10, 5000)
ax.set_xlabel(r"samples per window $N=\tau/\Delta t$")
ax.set_ylabel(r"$\mathrm{Var}(\hat p)$")
ax.legend(loc="lower left", handlelength=1.6)
save(fig, "precision_model")

# estimate: energy per cycle against the information bound
I_best = np.log(2) - H2(res[(10, 5)][25])
items = [
    (r"$k_BT\,I$", kB * T * I_best, TEAL),
    (r"$k_BT\ln 2$", kB * T * np.log(2), TEAL),
    ("relay coil, 20 ms", 0.072 * 5 * 0.020, RED),
    ("LM311, 3 s", 0.005 * 5 * 3, RED),
    ("Arduino, 3 s", 0.050 * 5 * 3, RED),
]
Q = sum(v for _, v, c in items if c == RED)
print("I_best", I_best, "Q", Q, "Sigma/kB", Q / (kB * T))
fig, ax = plt.subplots(figsize=(3.35, 1.75))
y = np.arange(len(items))[::-1]
for yi, (lab, val, col) in zip(y, items):
    ax.barh(yi, np.log10(val) + 25, left=-25, color=col, height=0.5)
    mant, ex = f"{val:.1e}".split("e")
    ax.text(np.log10(val) + 0.6, yi, rf"${mant}\times10^{{{int(ex)}}}$ J", va="center", fontsize=7, color=INK)
ax.set_yticks(y)
ax.set_yticklabels([lab for lab, _, _ in items])
ax.set_xlim(-25, 9)
ax.set_xticks([-24, -18, -12, -6, 0])
ax.set_xticklabels([r"$10^{-24}$", r"$10^{-18}$", r"$10^{-12}$", r"$10^{-6}$", r"$1$"])
ax.set_xlabel("energy per cycle (J)")
ax.tick_params(axis="y", length=0)
ax.yaxis.set_ticks_position("left")
save(fig, "budget")

# waveforms for the timing diagram and the title page
f = ou(600, 30, seed=3)
np.savetxt(FIG / "filt.dat", np.column_stack([np.arange(600) * 0.2, f]), fmt="%.3f")
g = ou(1500, 30, seed=7) + 0.1 * np.random.default_rng(5).standard_normal(1500)
np.savetxt(FIG / "trace.dat", np.column_stack([np.arange(1500) * 0.2, g]), fmt="%.3f", header="t v", comments="")
print("wrote waveforms")
