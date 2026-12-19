"""Gera graficos da simulacao transiente do filtro RC (ngspice -> matplotlib)."""
import pathlib

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

base = pathlib.Path(__file__).resolve().parent
data = np.loadtxt(base / "rc_lowpass.dat", skiprows=1)
t, vin, vout = data[:, 0], data[:, 1], data[:, 2]

# Estima amplitude e defasagem em regime (ultimos 2 ms) por ajuste senoidal
mask = t > t.max() - 2e-3
w = 2 * np.pi * 1e3
A = np.column_stack([np.sin(w * t[mask]), np.cos(w * t[mask])])
coef_in = np.linalg.lstsq(A, vin[mask], rcond=None)[0]
coef_out = np.linalg.lstsq(A, vout[mask], rcond=None)[0]
amp_in, amp_out = np.hypot(*coef_in), np.hypot(*coef_out)
ph_in, ph_out = np.arctan2(coef_in[1], coef_in[0]), np.arctan2(coef_out[1], coef_out[0])
fase = np.degrees(ph_out - ph_in)
fase = (fase + 180) % 360 - 180
ganho_db = 20 * np.log10(amp_out / amp_in)

def estilo(ax):
    ax.grid(True, which="both", alpha=0.3)
    ax.set_xlabel("tempo [ms]")
    ax.set_ylabel("tensao [V]")
    ax.legend(loc="upper right", framealpha=0.9)

# 1) Transiente completo
fig, ax = plt.subplots(figsize=(11, 5), dpi=140)
ax.plot(t * 1e3, vin, color="#1f77b4", lw=1.0, label="v(in) - entrada")
ax.plot(t * 1e3, vout, color="#d62728", lw=1.6, label="v(out) - saida")
ax.set_title("Filtro RC passa-baixa (R=1k, C=100n) - transiente 5 ms, senoide 1 kHz")
estilo(ax)
ax.text(0.012, 0.04,
        f"ganho em regime: {ganho_db:.2f} dB   |   defasagem: {fase:.1f}$^\\circ$"
        f"   (fc = 1.59 kHz)",
        transform=ax.transAxes, fontsize=9,
        bbox=dict(boxstyle="round", fc="white", alpha=0.85))
fig.tight_layout()
fig.savefig(base / "rc_transiente.png")
plt.close(fig)

# 2) Zoom nos 3 primeiros ciclos
lim = t <= 3e-3
fig, ax = plt.subplots(figsize=(11, 5), dpi=140)
ax.plot(t[lim] * 1e3, vin[lim], color="#1f77b4", lw=1.2, label="v(in)")
ax.plot(t[lim] * 1e3, vout[lim], color="#d62728", lw=1.8, label="v(out)")
ax.set_title("Detalhe: atraso e atenuacao da saida em relacao a entrada")
estilo(ax)
fig.tight_layout()
fig.savefig(base / "rc_transiente_zoom.png")
plt.close(fig)

# 3) Ganho e defasagem medidos (resumo numerico)
print(f"amp v(in)  = {amp_in:.4f} V")
print(f"amp v(out) = {amp_out:.4f} V")
print(f"ganho      = {ganho_db:.2f} dB  (teorico -1.45 dB em 1 kHz, fc = 1.59 kHz)")
print(f"defasagem  = {fase:.1f} deg (teorico -32.1 deg)")
print("arquivos:", base / "rc_transiente.png", base / "rc_transiente_zoom.png")
