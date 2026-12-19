#!/usr/bin/env python
"""Generate led_board.kicad_pcb (2-layer THT LED indicator board).

Single row of parts (J1 -> D2 -> R1 -> D1) at y = 14 mm, ground return on
y = 20 mm, four M2.5 mounting holes, 0.6 mm tracks on F.Cu (home-etch friendly).
Run with the KiCad python:  H:/KICAD/bin/python.exe scripts/gen_pcb.py
"""
import os

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPLIB = "H:/KICAD/share/kicad/footprints"
PROJECT = "led_board"

W, H = 48.0, 28.0          # board size (mm)
ROW = 14.0                 # component row
GND_Y = 20.0               # ground return channel
TRACK_W = 0.6

mm = pcbnew.FromMM


def v(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


board = pcbnew.NewBoard(os.path.join(ROOT, PROJECT + ".kicad_pcb"))
board.SetCopperLayerCount(2)

# ---------------------------------------------------------------- net classes
nets = {}
for name in ("VIN", "D2K", "D1A", "GND"):
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni

# ---------------------------------------------------------------- footprints
def add_fp(lib, name, ref, value, x, y, rot=0.0, netmap=None):
    fp = pcbnew.FootprintLoad("%s/%s.pretty" % (FPLIB, lib), name)
    if fp is None:
        raise SystemExit("footprint not found: %s:%s" % (lib, name))
    board.Add(fp)
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(v(x, y))
    fp.SetOrientationDegrees(rot)
    for num, net in (netmap or {}).items():
        pad = fp.FindPadByNumber(str(num))
        pad.SetNet(nets[net])
    return fp


J1 = add_fp("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "J1", "5V_IN",
            5.0, ROW, 270, {1: "VIN", 2: "GND"})
J1.Reference().SetTextAngleDegrees(0)
J1.Reference().SetPosition(v(5.0, 11.6))
D2 = add_fp("Diode_THT", "D_DO-35_SOD27_P7.62mm_Horizontal", "D2", "1N4148",
            19.0, ROW, 180, {1: "D2K", 2: "VIN"})
R1 = add_fp("Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal", "R1", "220",
            26.0, ROW, 0, {1: "D2K", 2: "D1A"})
D1 = add_fp("LED_THT", "LED_D5.0mm", "D1", "LED_RED_5mm",
            42.05, ROW, 180, {1: "GND", 2: "D1A"})
for x, y in ((4, 4), (44, 4), (4, 24), (44, 24)):
    h = add_fp("MountingHole", "MountingHole_2.5mm", "H%d" % (x + y), "MountingHole", x, y)
    h.Reference().SetVisible(False)
    h.Value().SetVisible(False)

# ---------------------------------------------------------------- board edge
for (x1, y1), (x2, y2) in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
    seg = pcbnew.PCB_SHAPE(board)
    seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
    seg.SetStart(v(x1, y1))
    seg.SetEnd(v(x2, y2))
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetWidth(mm(0.1))
    board.Add(seg)

# ---------------------------------------------------------------- routing
def pad_pos(fp, num):
    p = fp.FindPadByNumber(str(num)).GetPosition()
    return (p.x / 1e6, p.y / 1e6)


def route(net, points):
    for a, b in zip(points, points[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(v(*a))
        t.SetEnd(v(*b))
        t.SetWidth(mm(TRACK_W))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNet(nets[net])
        board.Add(t)


vin_j1 = pad_pos(J1, 1)
vin_d2 = pad_pos(D2, 2)
gnd_j1 = pad_pos(J1, 2)
gnd_d1 = pad_pos(D1, 1)

# sanity: the row must line up so the chain can be routed straight
for name, p in (("J1.1", vin_j1), ("D2.2", vin_d2), ("R1.1", pad_pos(R1, 1)),
                ("R1.2", pad_pos(R1, 2)), ("D1.2", pad_pos(D1, 2)), ("D1.1", gnd_d1),
                ("J1.2", gnd_j1)):
    assert abs(p[1] - ROW) < 1e-6, (name, p)

assert vin_j1[0] > gnd_j1[0], "J1 pad 1 must be on the right (towards D2)"
assert vin_j1[0] < vin_d2[0] < pad_pos(R1, 1)[0] < pad_pos(R1, 2)[0] < pad_pos(D1, 2)[0] < gnd_d1[0]

route("VIN", [vin_j1, vin_d2])
route("D2K", [pad_pos(D2, 1), pad_pos(R1, 1)])
route("D1A", [pad_pos(R1, 2), pad_pos(D1, 2)])
route("GND", [gnd_d1, (gnd_d1[0], GND_Y), (gnd_j1[0], GND_Y), gnd_j1])

# ---------------------------------------------------------------- silkscreen
def silk(text, x, y, size=1.4):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(v(x, y))
    t.SetTextSize(v(size, size))
    t.SetTextThickness(mm(0.2))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    board.Add(t)


silk("5V LED", 24.0, 26.0, 1.8)
silk("+5V", 9.5, 11.0, 1.0)
silk("GND", 4.2, 16.8, 1.0)

tb = board.GetTitleBlock()
tb.SetTitle("LED Indicator 5V")
tb.SetRevision("A")
tb.SetDate("2026-11-15")
tb.SetComment(0, "R1=220R  D1=red 5mm LED  D2=1N4148  J1=5V input")
tb.SetComment(1, "I ~ 10.5 mA @ 5V (verified with ngspice)")
board.SetTitleBlock(tb)

pcbnew.SaveBoard(os.path.join(ROOT, PROJECT + ".kicad_pcb"), board)
print("saved", PROJECT + ".kicad_pcb")
