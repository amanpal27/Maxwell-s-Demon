import pandas as pd
import numpy as np
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent.parent / 'data'

print("=== Phase 1: Johnson Noise Baseline ===")
df1 = pd.read_csv(DATA_DIR / 'phase1_johnson.csv')
p1_grp = df1.groupby('Rin_ohm').agg({'Vmeter_mV': ['mean', 'std'], 'T_room_C': 'mean'}).reset_index()
print(p1_grp)

print("\n=== Phase 2 Static & Phase 3 Currents ===")
with open(DATA_DIR / 'phase3_currents.txt') as f:
    print(f.read())

print("\n=== Phase 3: Relay Timing ===")
df_relay = pd.read_csv(DATA_DIR / 'phase3_relay_times.csv')
print(df_relay)
print("Operate mean:", df_relay['operate_ms'].mean(), "std:", df_relay['operate_ms'].std())
print("Release mean:", df_relay['release_ms'].mean(), "std:", df_relay['release_ms'].std())

print("\n=== Phase 3: Storage Capacitor Candidates ===")
for c_name, c_file in [('1uF', DATA_DIR / 'phase3_cs_1uF.csv'), ('10uF', DATA_DIR / 'phase3_cs_10uF.csv'), ('100uF', DATA_DIR / 'phase3_cs_100uF.csv')]:
    df_c = pd.read_csv(c_file)
    V = df_c['A0'] * (5.0 / 1023.0) * 2.0
    print(f"{c_name}: mean A0 = {df_c['A0'].mean():.2f}, mean V = {V.mean():.4f} V, std V = {V.std():.4f} V, dV_per_cycle = {np.diff(V).mean()*1e3:.3f} mV")

print("\n=== Phase 3: Percent High (Noise & Bypass Filter) ===")
df_pct = pd.read_csv(DATA_DIR / 'phase3_percent_high.csv')
print(df_pct.groupby('filter').agg({'pct_high': ['mean', 'std'], 'trans_per_s': ['mean', 'std']}))

print("\n=== Phase 3: Capacitor Decay Fit ===")
decay = pd.read_csv(DATA_DIR / 'phase3_cs_decay.csv')
# fit log(Vcs) = ln(V0) - t/tau
valid = decay[decay['Vcs_V'] > 0.05]
p = np.polyfit(valid['t_ms'], np.log(valid['Vcs_V']), 1)
tau_decay = -1.0 / p[0]
V0_fit = np.exp(p[1])
print(f"Decay fit: V0 = {V0_fit:.4f} V, tau_d = {tau_decay:.3f} ms, Reff = {tau_decay*1e-3/10e-6:.2f} ohm")

print("\n=== Phase 4: Fisher Information Sweep ===")
df4 = pd.read_csv(DATA_DIR / 'phase4_windows.csv')
for tau, grp in df4.groupby('tau_ms'):
    p_hat = grp['high'] / grp['total']
    N = grp['total'].iloc[0]
    crb = 0.25 / N
    print(f"tau={tau:3d} ms, N={N:4d}, mean_p={p_hat.mean():.4f}, var_p={p_hat.var():.6f}, crb={crb:.6f}, ratio={p_hat.var()/crb:.2f}")

print("\n=== Phase 5: Autonomous Demon Operation Runs ===")
info5 = pd.read_csv(DATA_DIR / 'phase5_run_info.csv')
print(info5)
runs_data = []
for run_id in info5['run']:
    dfr = pd.read_csv(DATA_DIR / f'phase5_{run_id}.csv')
    # Accuracy: fraction where dec == label
    acc = (dfr['dec'] == dfr['label']).mean()
    pe = 1.0 - acc
    # Mutual info in nats
    if pe == 0 or pe == 1:
        H2 = 0
    elif pe >= 0.5:
        # When acc <= 0.5, I(m;x) is effectively 0 or small
        H2 = -pe*np.log(pe) - (1-pe)*np.log(1-pe) if 0 < pe < 1 else 0
    else:
        H2 = -pe*np.log(pe) - (1-pe)*np.log(1-pe)
    Imx = max(0.0, np.log(2) - H2)
    # Energy per cycle
    # Vcs = A0 * (5.0 / 1023.0) * 2.0
    Vcs = dfr['A0'] * (5.0 / 1023.0) * 2.0
    # dE per cycle: 0.5 * Cs * (V_after^2 - V_before^2)
    Cs = 10e-6
    dE = 0.5 * Cs * np.diff(Vcs**2)
    kB = 1.380649e-23
    T = 273.15 + 27.4  # room temp ~ 300.55 K
    kbT_I = kB * T * Imx
    mean_dE = np.mean(dE)
    runs_data.append({
        'run': run_id,
        'acc': acc,
        'pe': pe,
        'Imx': Imx,
        'kbT_I_fJ': kbT_I * 1e15,
        'mean_dE_nJ': mean_dE * 1e9,
        'std_dE_nJ': np.std(dE) * 1e9
    })
df_runs = pd.DataFrame(runs_data)
print(df_runs)

print("\n=== Phase 7: Temperature Scaling & Demon Runs ===")
info7 = pd.read_csv(DATA_DIR / 'phase7_run_info.csv')
print(info7)
rtd7 = pd.read_csv(DATA_DIR / 'phase7_rtd.csv')
rtd_summary = rtd7.groupby('T_set_C').agg({'T_C': ['mean', 'std', 'count'], 'R_ohm': ['mean', 'std']})
print(rtd_summary)
meter7 = pd.read_csv(DATA_DIR / 'phase7_meter.csv')
meter_summary = meter7.groupby('T_set_C').agg({'Vmeter_mV': ['mean', 'std', 'count']})
print(meter_summary)

for t_set in [0, 27, 50]:
    dft = pd.read_csv(DATA_DIR / f'phase7_demon_T{t_set}.csv')
    acc_t = (dft['dec'] == dft['label']).mean()
    pe_t = 1.0 - acc_t
    H2_t = -pe_t*np.log(pe_t) - (1-pe_t)*np.log(1-pe_t) if 0 < pe_t < 1 else 0
    Imx_t = max(0.0, np.log(2) - H2_t)
    Vcs_t = dft['A0'] * (5.0 / 1023.0) * 2.0
    dE_t = 0.5 * 10e-6 * np.diff(Vcs_t**2)
    print(f"Phase 7 T_set={t_set} C: cycles={len(dft)}, acc={acc_t*100:.1f}%, Imx={Imx_t:.5f} nats, mean_dE={np.mean(dE_t)*1e9:.2f} nJ")

