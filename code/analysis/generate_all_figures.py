import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT_DIR / "data"
out_dir = ROOT_DIR / "report"

# Plot styling configuration
plt.rcParams.update({
    'font.size': 8.5,
    'font.family': 'serif',
    'axes.labelsize': 9,
    'axes.titlesize': 9.5,
    'xtick.labelsize': 8,
    'ytick.labelsize': 8,
    'legend.fontsize': 7.5,
    'figure.titlesize': 10,
    'lines.linewidth': 1.4,
    'lines.markersize': 4.5,
    'grid.alpha': 0.3,
    'grid.linestyle': '--',
    'axes.grid': True,
    'figure.autolayout': False
})

# -------------------------------------------------------------
# Figure 1: Circuit Diagram (keep updated draw_circuit.py result)
# -------------------------------------------------------------

# -------------------------------------------------------------
# Figure 2: Phase 1 Johnson Noise vs Rin
# -------------------------------------------------------------
print("Generating Fig 2: Johnson noise vs Rin...")
df1 = pd.read_csv(DATA_DIR / 'phase1_johnson.csv')
p1_grp = df1.groupby('Rin_ohm').agg({'Vmeter_mV': ['mean', 'std']}).reset_index()
R = p1_grp['Rin_ohm'].values
V_mean = p1_grp['Vmeter_mV']['mean'].values
V_err = p1_grp['Vmeter_mV']['std'].values

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 1.85), dpi=300)

ax1.errorbar(R, V_mean, yerr=V_err, fmt='o-', color='#1e3a8a', ecolor='#dc2626',
             elinewidth=1.2, capsize=3, label='Measured $V_{\\rm meter}$ (avg)')
ax1.set_xscale('log')
ax1.set_xlabel('Input Resistance $R_{\\rm in}$ ($\\Omega$)')
ax1.set_ylabel('Meter Output $V_{\\rm meter}$ (mV)')
ax1.set_title('(a) Raw Noise Voltage vs. $R_{\\rm in}$')
ax1.legend(loc='upper left', framealpha=0.9)

# Subtracted power: V^2 - V_amp^2
V_amp = V_mean[0]  # Rin = 1 ohm
V_sub_sq = np.maximum(0, V_mean**2 - V_amp**2)
ax2.plot(R[1:], V_sub_sq[1:], 's-', color='#047857', label='$V_{\\rm meter}^2 - V_{\\rm amp}^2$')
ax2.set_xscale('log')
ax2.set_yscale('log')
ax2.set_xlabel('Input Resistance $R_{\\rm in}$ ($\\Omega$)')
ax2.set_ylabel('Subtracted Power $(V_{\\rm meter}^2 - V_{\\rm amp}^2)$ (mV$^2$)')
ax2.set_title('(b) Quadratic Johnson Power Scaling')
ax2.legend(loc='upper left', framealpha=0.9)

plt.tight_layout()
plt.savefig(out_dir / 'fig_johnson_noise.png', dpi=300)
plt.close()

# -------------------------------------------------------------
# Figure 3: Phase 3 Capacitor Dynamics (Candidate comparison + Decay Fit)
# -------------------------------------------------------------
print("Generating Fig 3: Capacitor dynamics and decay...")
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 1.85), dpi=300)

# (a) Candidates comparison (first 25 cycles)
for c_name, c_col, c_file, c_lbl in [
    ('1uF', '#d97706', DATA_DIR / 'phase3_cs_1uF.csv', '$1\\,\\mu$F (Over-sensitive)'),
    ('10uF', '#2563eb', DATA_DIR / 'phase3_cs_10uF.csv', '$10\\,\\mu$F (Optimal)'),
    ('100uF', '#059669', DATA_DIR / 'phase3_cs_100uF.csv', '$100\\,\\mu$F (Low $\\Delta V$)')
]:
    df_c = pd.read_csv(c_file).iloc[:25]
    V = df_c['A0'] * (5.0 / 1023.0) * 2.0
    ax1.plot(df_c['cycle'], V, 'o-', markersize=3.5, color=c_col, label=c_lbl)

ax1.set_xlabel('Cycle Number')
ax1.set_ylabel('Capacitor Potential $V(t)$ (V)')
ax1.set_title('(a) Storage Capacitor Candidates Sweep')
ax1.legend(loc='upper right', framealpha=0.9, fontsize=7.5)

# (b) Exponential decay fit
decay = pd.read_csv(DATA_DIR / 'phase3_cs_decay.csv')
valid = decay[decay['Vcs_V'] > 0.05]
p = np.polyfit(valid['t_ms'], np.log(valid['Vcs_V']), 1)
tau_decay = -1.0 / p[0]
V0_fit = np.exp(p[1])
t_model = np.linspace(0, 100, 200)
V_model = V0_fit * np.exp(-t_model / tau_decay)

ax2.plot(decay['t_ms'], decay['Vcs_V'], '.', color='#64748b', alpha=0.5, markersize=4, label='Measured $V_{C_s}$')
ax2.plot(t_model, V_model, '-', color='#dc2626', lw=1.8, label=f'Fit: $\\tau_d = {tau_decay:.2f}\\,\\mathrm{{ms}}$')
ax2.set_xlabel('Time $t$ (ms)')
ax2.set_ylabel('Capacitor Potential $V_{C_s}$ (V)')
ax2.set_title(f'(b) Discharge Kinetics ($R_{{\\rm eff}} = {tau_decay*1e-3/10e-6:.2f}\\,\\mathrm{{k}}\\Omega$)')
ax2.legend(loc='upper right', framealpha=0.9)

plt.tight_layout()
plt.savefig(out_dir / 'fig_cs_decay.png', dpi=300)
plt.close()

# -------------------------------------------------------------
# Figure 4: Phase 4 Fisher Information & Sensing Precision
# -------------------------------------------------------------
print("Generating Fig 4: Fisher information sweep...")
df4 = pd.read_csv(DATA_DIR / 'phase4_windows.csv')
tau_vals, N_vals, mean_p_vals, var_p_vals, crb_vals = [], [], [], [], []
for tau, grp in df4.groupby('tau_ms'):
    p_hat = grp['high'] / grp['total']
    N = grp['total'].iloc[0]
    tau_vals.append(tau)
    N_vals.append(N)
    mean_p_vals.append(p_hat.mean())
    var_p_vals.append(p_hat.var())
    crb_vals.append(0.25 / N)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 1.85), dpi=300)

ax1.plot(tau_vals, mean_p_vals, 'o-', color='#4338ca', lw=1.5, markersize=5)
ax1.axhline(0.5, color='#94a3b8', linestyle=':', label='Symmetric Threshold (0.5)')
ax1.set_xlabel('Integration Window $\\tau$ (ms)')
ax1.set_ylabel('Mean Decision Fraction $\\langle\\hat{p}\\rangle$')
ax1.set_title('(a) Decision Symmetry vs. Window $\\tau$')
ax1.set_ylim(0.35, 0.55)
ax1.legend(loc='lower right', framealpha=0.9)

ax2.loglog(N_vals, var_p_vals, 's-', color='#b91c1c', lw=1.5, markersize=5, label='Empirical $\\mathrm{Var}(\\hat{p})$')
ax2.loglog(N_vals, crb_vals, '--', color='#1e3a8a', lw=1.8, label='Cramér-Rao Bound ($0.25/N$)')
ax2.set_xlabel('Sample Count $N$ per Decision')
ax2.set_ylabel('Decision Variance $\\mathrm{Var}(\\hat{p})$')
ax2.set_title('(b) Sensing Precision & CRB Scaling')
ax2.legend(loc='upper right', framealpha=0.9)

plt.tight_layout()
plt.savefig(out_dir / 'fig_fisher_info.png', dpi=300)
plt.close()

# -------------------------------------------------------------
# Figure 5: Phase 5 Autonomous Demon Operation (Accuracy, Mutual Info, Work)
# -------------------------------------------------------------
print("Generating Fig 5: Demon operation...")
info5 = pd.read_csv(DATA_DIR / 'phase5_run_info.csv')
runs = info5['run'].values
acc_list, Imx_list, kbTI_list, dE_mean_list, dE_err_list = [], [], [], [], []

kB = 1.380649e-23
T = 300.55  # 27.4 C
Cs = 10e-6

for r in runs:
    dfr = pd.read_csv(DATA_DIR / f'phase5_{r}.csv')
    acc = (dfr['dec'] == dfr['label']).mean()
    pe = 1.0 - acc
    H2 = -pe*np.log(pe) - (1-pe)*np.log(1-pe) if 0 < pe < 1 else 0
    Imx = max(0.0, np.log(2) - H2)
    kbTI = kB * T * Imx
    
    Vcs = dfr['A0'] * (5.0 / 1023.0) * 2.0
    dE = 0.5 * Cs * np.diff(Vcs**2)
    
    acc_list.append(acc * 100)
    Imx_list.append(Imx * 1e3)  # milli-nats
    kbTI_list.append(kbTI * 1e18)  # aJ
    dE_mean_list.append(np.mean(dE) * 1e9)  # nJ
    dE_err_list.append(np.std(dE) * 1e9 / np.sqrt(len(dE)))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 1.85), dpi=300)

x = np.arange(len(runs))
bars = ax1.bar(x, acc_list, width=0.55, color='#3b82f6', edgecolor='#1d4ed8', alpha=0.85)
ax1.axhline(50, color='#ef4444', linestyle='--', lw=1.2, label='Uninformed Guess (50%)')
ax1.set_xticks(x)
ax1.set_xticklabels(runs)
ax1.set_xlabel('Operational Run ID')
ax1.set_ylabel('Demon Accuracy (%)')
ax1.set_ylim(45, 60)
ax1.set_title('(a) Closed-Loop Classification Accuracy')
ax1.legend(loc='upper right', framealpha=0.9)

# (b) Mutual information and Sagawa-Ueda bound
ax2_twin = ax2.twinx()
p1 = ax2.plot(x, Imx_list, 'o-', color='#059669', lw=1.6, markersize=5, label='Mutual Info $I(m;x)$')
p2 = ax2_twin.plot(x, kbTI_list, 's--', color='#d97706', lw=1.6, markersize=5, label='Sagawa-Ueda $k_B T I$')
ax2.set_xticks(x)
ax2.set_xticklabels(runs)
ax2.set_xlabel('Operational Run ID')
ax2.set_ylabel('Mutual Information ($10^{-3}$ nats)', color='#059669')
ax2_twin.set_ylabel('Upper Bound $k_B T I$ (aJ)', color='#d97706')
ax2.set_title('(b) Extracted Mutual Information')

# Combine legends
lines = p1 + p2
labels = [l.get_label() for l in lines]
ax2.legend(lines, labels, loc='upper left', framealpha=0.9)

plt.tight_layout()
plt.savefig(out_dir / 'fig_demon_operation.png', dpi=300)
plt.close()

# -------------------------------------------------------------
# Figure 6: Phase 7 Thermal Scaling & Energy Bound
# -------------------------------------------------------------
print("Generating Fig 6: Temperature scaling...")
meter7 = pd.read_csv(DATA_DIR / 'phase7_meter.csv')
rtd7 = pd.read_csv(DATA_DIR / 'phase7_rtd.csv')
meter7_sub = meter7[meter7['T_set_C'].isin(['0', '27', '50'])].copy()
rtd7_sub = rtd7[rtd7['T_set_C'].astype(str).isin(['0', '27', '50'])].copy()

T_dict = rtd7_sub.groupby(rtd7_sub['T_set_C'].astype(str))['T_C'].mean().to_dict()
V_dict = meter7_sub.groupby('T_set_C')['Vmeter_mV'].mean().to_dict()
V_err_dict = meter7_sub.groupby('T_set_C')['Vmeter_mV'].std().to_dict()

T_arr = np.array([T_dict['0'] + 273.15, T_dict['27'] + 273.15, T_dict['50'] + 273.15])
V_arr = np.array([V_dict['0'], V_dict['27'], V_dict['50']])
V_err = np.array([V_err_dict['0'], V_err_dict['27'], V_err_dict['50']])
V_sq_arr = V_arr**2
V_sq_err = 2 * V_arr * V_err

# Linear regression
p_fit, cov = np.polyfit(T_arr, V_sq_arr, 1, cov=True)
slope = p_fit[0]
intercept = p_fit[1]
T_line = np.linspace(265, 335, 100)
V_sq_line = slope * T_line + intercept

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 1.85), dpi=300)

ax1.errorbar(T_arr, V_sq_arr / 1e3, yerr=V_sq_err / 1e3, fmt='o', color='#b91c1c',
             ecolor='#b91c1c', elinewidth=1.4, capsize=4, label='Measured $V_{\\rm meter}^2$')
ax1.plot(T_line, V_sq_line / 1e3, '-', color='#1e3a8a', lw=1.6,
         label=f'Linear Fit ($s = {slope:.1f}\\,\\mathrm{{mV}}^2/\\mathrm{{K}}$)')
ax1.set_xlabel('Bath Absolute Temperature $T$ (K)')
ax1.set_ylabel('Noise Power $V_{\\rm meter}^2$ ($10^3\\,\\mathrm{mV}^2$)')
ax1.set_title('(a) Thermal Scaling of Johnson Noise')
ax1.legend(loc='upper left', framealpha=0.9)

# (b) Energy hierarchy bar chart (log scale)
categories = ['Landauer\n$k_BT\\ln 2$', 'Sagawa-Ueda\n$k_B T I_{\\rm max}$', 'Measured\n$|\\langle W_{\\rm ext}\\rangle|$', 'Switch\n$Q_{\\rm switch}$', 'Demon Logic\n$Q_{\\rm demon}$']
energies = [kB * 300.55 * np.log(2), 2.99e-23, 1e-8, 3.70e-3, 146.4e-3]
colors = ['#10b981', '#06b6d4', '#f59e0b', '#ef4444', '#7c3aed']

ax2.bar(categories, energies, color=colors, edgecolor='#334155', alpha=0.9)
ax2.set_yscale('log')
ax2.set_ylabel('Energy Scale per Cycle (Joules)')
ax2.set_title('(b) Thermodynamic Dissipation Hierarchy')
ax2.set_ylim(1e-24, 1)

plt.tight_layout()
plt.savefig(out_dir / 'fig_temperature_scaling.png', dpi=300)
plt.close()

print("All individual publication figures generated successfully.")
