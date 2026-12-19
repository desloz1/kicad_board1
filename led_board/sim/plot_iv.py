#!/usr/bin/env python
"""Build docs/led_iv.svg from the ngspice DC sweep (no external dependencies).

ngspice `wrdata` writes (scale, value) column pairs for every requested vector,
so led_sweep.dat holds  VIN, VIN, i(V1), i(V1), V(/D1A), V(/D1A), V(/D2K), V(/D2K).
"""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "sim", "led_sweep.dat")
OUT = os.path.join(ROOT, "docs", "led_iv.svg")

rows = []
for line in io.open(SRC, encoding="utf-8"):
    c = line.split()
    if len(c) < 8:
        continue
    vin, i_src, v_led, v_k = float(c[0]), float(c[3]), float(c[5]), float(c[7])
    rows.append((vin, -i_src, v_led, vin - v_k, v_k - v_led))

W, H = 900, 520
L, R, T, B = 90, 40, 40, 70
pw, ph = W - L - R, H - T - B
X0, X1 = 0.0, 5.5
Y0, Y1 = 0.0, 14.0


def px(v):
    return L + (v - X0) / (X1 - X0) * pw


def py(v):
    return T + ph - (v - Y0) / (Y1 - Y0) * ph


def point(v, i):
    return "%.2f,%.2f" % (px(v), py(i))


def fmt(v, d=1):
    return ("%." + str(d) + "f") % v


s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
     '<rect width="100%" height="100%" fill="#ffffff"/>',
     '<text x="%d" y="26" font-family="Segoe UI,Arial" font-size="19" font-weight="600" fill="#1b1b1b">'
     'LED current vs. supply voltage - ngspice DC sweep</text>' % L]

# grid + axes
for v in range(0, 12, 2):
    x = px(v / 2.0)
    s.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#e6e6e6"/>' % (x, T, x, T + ph))
    s.append('<text x="%.1f" y="%d" text-anchor="middle" font-family="Segoe UI,Arial" font-size="12" '
             'fill="#555">%s</text>' % (x, T + ph + 20, fmt(v / 2.0)))
for i in range(0, 15, 2):
    y = py(i)
    s.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#e6e6e6"/>' % (L, y, L + pw, y))
    s.append('<text x="%d" y="%.1f" text-anchor="end" font-family="Segoe UI,Arial" font-size="12" '
             'fill="#555">%d</text>' % (L - 12, y + 4, i))
s.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#333"/>' % (L, T, pw, ph))
s.append('<text x="%.1f" y="%d" text-anchor="middle" font-family="Segoe UI,Arial" font-size="14" '
         'fill="#333">VIN (V)</text>' % (L + pw / 2, H - 22))
s.append('<text transform="translate(26,%.1f) rotate(-90)" text-anchor="middle" font-family="Segoe UI,Arial" '
         'font-size="14" fill="#333">I(LED) (mA)</text>' % (T + ph / 2))

# curve: LED current in mA
pts = " ".join(point(v, i * 1000.0) for v, i, *_ in rows if v <= X1)
s.append('<polyline fill="none" stroke="#c0392b" stroke-width="2.6" points="%s"/>' % pts)

# knee / operating point markers
for vin in (3.3, 5.0):
    match = min(rows, key=lambda r: abs(r[0] - vin))
    v, i, vled, vd2, vr1 = match
    x, y = px(v), py(i * 1000.0)
    s.append('<circle cx="%.1f" cy="%.1f" r="4.5" fill="#c0392b" stroke="#fff" stroke-width="1.5"/>' % (x, y))
    s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%d" stroke="#999" stroke-dasharray="3 3"/>'
             % (x, y, x, T + ph))
    lab = "%.2f V: %.2f mA" % (v, i * 1000)
    s.append('<text x="%.1f" y="%.1f" text-anchor="end" font-family="Segoe UI,Arial" font-size="12" '
             'font-weight="600" fill="#7b241c">%s</text>' % (x - 8, y - 8, lab))

# design point summary box
v5 = min(rows, key=lambda r: abs(r[0] - 5.0))
s.append('<g font-family="Segoe UI,Arial" font-size="12.5" fill="#222">')
s.append('<rect x="%d" y="%d" width="290" height="86" fill="#fafafa" stroke="#ccc"/>' % (L + 18, T + 14))
s.append('<text x="%d" y="%d" font-weight="600">At 5.0 V (design point)</text>' % (L + 30, T + 34))
s.append('<text x="%d" y="%d">V(D1) = %.2f V   V(D2) = %.2f V</text>' % (L + 30, T + 53, v5[2], v5[3]))
s.append('<text x="%d" y="%d">V(R1) = %.2f V   I = %.2f mA</text>' % (L + 30, T + 71, v5[4], v5[1] * 1000))
s.append('<text x="%d" y="%d">P(R1) = %.1f mW</text>' % (L + 30, T + 89, v5[1] ** 2 * 220 * 1000))
s.append("</g>")
s.append("</svg>")

io.open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(s) + "\n")
print("wrote", OUT)
print("5.0V: I=%.2f mA Vled=%.3f V Vd2=%.3f V" % (v5[1] * 1000, v5[2], v5[3]))
for vin in (3.3, 4.5, 5.0, 5.5):
    m = min(rows, key=lambda r: abs(r[0] - vin))
    print("  %.1f V -> %.2f mA" % (m[0], m[1] * 1000))
