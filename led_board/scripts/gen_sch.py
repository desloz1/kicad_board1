#!/usr/bin/env python
"""Generate led_board.kicad_sch (KiCad 10 format) from the KiCad symbol libraries.

The schematic is a 5 V LED indicator board:
    J1 (5V/GND) -> D2 (1N4148, reverse polarity protection) -> R1 (220R) -> D1 (red LED)

Simulation fields (Sim.Device / Sim.Params) are added so the file opens directly in
KiCad's Simulator, and V1 (a Simulation_SPICE:VDC source) is excluded from the board.
Run with the KiCad python:  H:/KICAD/bin/python.exe scripts/gen_sch.py
"""
import io
import json
import os
import re
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYMDIR = "H:/KICAD/share/kicad/symbols"
PROJECT = "led_board"
SHEET_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, "led_board/root"))
NS = uuid.NAMESPACE_URL


def uid(seed):
    return str(uuid.uuid5(NS, "led_board/" + seed))


def block_at(text, start):
    assert text[start] == "("
    depth = 0
    instr = False
    j = start
    while j < len(text):
        c = text[j]
        if instr:
            if c == "\\":
                j += 2
                continue
            if c == '"':
                instr = False
        elif c == '"':
            instr = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[start:j + 1]
        j += 1
    raise ValueError("unbalanced s-expression")


def lib_symbol(lib, name):
    text = io.open("%s/%s.kicad_sym" % (SYMDIR, lib), encoding="utf-8").read()
    i = text.index('\t(symbol "%s"\n' % name) + 1
    blk = block_at(text, i)
    return blk.replace('(symbol "%s"' % name, '(symbol "%s:%s"' % (lib, name), 1)


PIN_RE = re.compile(r"\(pin\s+\w+\s+\w+")


def lib_pins(blk):
    """Return {pin number: (x, y) connection point in library coordinates}."""
    pins = {}
    for m in PIN_RE.finditer(blk):
        b = block_at(blk, m.start())
        x, y = re.search(r"\(at ([-\d.]+) ([-\d.]+) [-\d.]+\)", b).groups()
        num = re.search(r'\(number "([^"]*)"', b).group(1)
        pins.setdefault(num, (float(x), float(y)))
    return pins


def xform(rot, x, y):
    if rot == 0:
        return (x, -y)
    if rot == 90:
        return (-y, -x)
    if rot == 180:
        return (-x, y)
    if rot == 270:
        return (y, x)
    raise ValueError(rot)


def ind(text, tabs):
    pad = "\t" * tabs
    return "\n".join(pad + ln if ln.strip() else ln for ln in text.split("\n"))


def num(v):
    s = "%.4f" % v
    s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def ef(size=1.27, justify=None, hide=False):
    out = "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size %s %s)\n\t\t\t\t)\n" % (num(size), num(size))
    if justify:
        out += "\t\t\t\t(justify %s)\n" % justify
    out += "\t\t\t)\n"
    if hide:
        out = "\t\t\t(hide yes)\n" + out
    return out


class Symbol:
    def __init__(self, ref, lib, name, at, rot=0, value="", footprint="",
                 on_board=True, sim=None, value_at=None, ref_at=None, exclude_sim=False,
                 hide_ref=False):
        self.ref, self.lib, self.name = ref, lib, name
        self.at, self.rot = at, rot
        self.value, self.footprint = value, footprint
        self.on_board = on_board
        self.exclude_sim = exclude_sim
        self.hide_ref = hide_ref
        self.sim = sim or {}
        self.block = lib_symbol(lib, name)
        self.pins = {
            n: (at[0] + xform(rot, p[0], p[1])[0], at[1] + xform(rot, p[0], p[1])[1])
            for n, p in lib_pins(self.block).items()
        }
        # text anchors
        self.ref_at = ref_at or (at[0], at[1] - 6.35, 0)
        self.value_at = value_at or (at[0], at[1] + 6.35, 0)

    def pin(self, number):
        return self.pins[str(number)]

    def emit(self):
        u = uid("sym/" + self.ref)
        o = ["\t(symbol",
             '\t\t(lib_id "%s:%s")' % (self.lib, self.name),
             "\t\t(at %s %s %s)" % (num(self.at[0]), num(self.at[1]), self.rot),
             "\t\t(unit 1)",
             "\t\t(body_style 1)",
             "\t\t(exclude_from_sim %s)" % ("yes" if self.exclude_sim else "no"),
             "\t\t(in_bom yes)",
             "\t\t(on_board %s)" % ("yes" if self.on_board else "no"),
             "\t\t(dnp no)",
             '\t\t(uuid "%s")' % u]
        props = [("Reference", self.ref, self.ref_at, self.hide_ref),
                 ("Value", self.value, self.value_at, False),
                 ("Footprint", self.footprint, (self.at[0], self.at[1], 0), True),
                 ("Datasheet", "~", (self.at[0], self.at[1], 0), True),
                 ("Description", "", (self.at[0], self.at[1], 0), True)]
        for k, v in self.sim.items():
            props.append((k, v, (self.at[0], self.at[1], 0), True))
        for key, val, (px, py, pa), hide in props:
            o.append('\t\t(property "%s" "%s"' % (key, val))
            o.append("\t\t\t(at %s %s %s)" % (num(px), num(py), pa))
            if hide:
                o.append("\t\t\t(hide yes)")
            o.append("\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n" +
                     ("\t\t\t\t(justify left)\n" if not hide else "") + "\t\t\t)")
            o.append("\t\t)")
        for n in sorted(self.pins):
            o.append('\t\t(pin "%s"\n\t\t\t(uuid "%s")\n\t\t)' % (n, uid("pin/%s/%s" % (self.ref, n))))
        o += ["\t\t(instances",
              '\t\t\t(project "%s"' % PROJECT,
              '\t\t\t\t(path "/%s"' % SHEET_UUID,
              '\t\t\t\t\t(reference "%s")' % self.ref,
              "\t\t\t\t\t(unit 1)",
              "\t\t\t\t)",
              "\t\t\t)",
              "\t\t)",
              "\t)"]
        return "\n".join(o)


def wire(points):
    """KiCad wires connect exactly two points: split polylines into segments."""
    return "\n".join(_segment(a, b) for a, b in zip(points, points[1:]))


def _segment(a, b):
    pts = "(xy %s %s) (xy %s %s)" % (num(a[0]), num(a[1]), num(b[0]), num(b[1]))
    return ('\t(wire\n\t\t(pts\n\t\t\t%s\n\t\t)\n'
            "\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n"
            '\t\t(uuid "%s")\n\t)' % (pts, uid("wire/%s" % pts)))


def label(name, at, rot=0, size=1.27):
    just = ["left", "bottom"]
    if rot == 90:
        just = ["left", "bottom"]
    return ('\t(label "%s"\n\t\t(at %s %s %s)\n'
            "\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)\n\t\t\t)\n"
            "\t\t\t(justify %s)\n\t\t)\n\t\t(uuid \"%s\")\n\t)" %
            (name, num(at[0]), num(at[1]), rot, num(size), num(size), " ".join(just),
             uid("label/%s/%s" % (name, at))))


def text_note(body, at):
    return ('\t(text "%s"\n\t\t(exclude_from_sim no)\n\t\t(at %s %s 0)\n'
            "\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n"
            "\t\t\t(justify left bottom)\n\t\t)\n\t\t(uuid \"%s\")\n\t)" %
            (body, num(at[0]), num(at[1]), uid("text/" + body[:12])))


def main():
    ROW = 88.9  # main net row: multiple of 1.27 keeps the ERC off-grid check quiet
    # ---------------------------------------------------------------- symbols
    J1 = Symbol("J1", "Connector_Generic", "Conn_01x02", (49.53, ROW), 180, "5V_IN",
                "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
                ref_at=(44.45, ROW - 3.81, 0), value_at=(44.45, ROW + 2.54, 0),
                exclude_sim=True)

    D2 = Symbol("D2", "Device", "D", (66.04, ROW), 180, "1N4148",
                "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
                sim={"Sim.Device": "D", "Sim.Pins": "1=K 2=A",
                     "Sim.Params": "is=2.52e-9 n=1.752 rs=0.568 cjo=4p"},
                ref_at=(66.04, ROW - 7.62, 0), value_at=(66.04, ROW + 7.62, 0))

    R1 = Symbol("R1", "Device", "R", (78.74, ROW), 90, "220",
                "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
                sim={"Sim.Device": "R", "Sim.Params": "r=220"},
                ref_at=(78.74, ROW - 7.62, 90), value_at=(78.74, ROW + 7.62, 90))

    D1 = Symbol("D1", "Device", "LED", (93.98, ROW), 180, "LED_RED_5mm",
                "LED_THT:LED_D5.0mm",
                sim={"Sim.Device": "D", "Sim.Pins": "1=K 2=A",
                     "Sim.Params": "is=1e-20 n=1.8 rs=4.7 cjo=10p"},
                ref_at=(93.98, ROW - 7.62, 0), value_at=(93.98, ROW + 7.62, 0))

    V1 = Symbol("V1", "Simulation_SPICE", "VDC", (109.22, 105.41), 0, "5V", "",
                on_board=False,
                sim={"Sim.Device": "V", "Sim.Params": "dc=5"},
                ref_at=(104.14, 104.14, 0), value_at=(104.14, 107.95, 0))

    # grounds (placed relative to the pins they terminate)
    gnd1_at = (104.14, ROW + 5.08)
    gnd2_at = (54.61, ROW - 5.08)
    gnd3_at = (V1.pin(2)[0], V1.pin(2)[1] + 2.54)
    flag_at = (114.3, 121.92)
    gnd4_at = (114.3, 124.46)
    G1 = Symbol("#PWR01", "power", "GND", gnd1_at, 0, "GND", "",
                value_at=(gnd1_at[0], gnd1_at[1] + 3.81, 0),
                ref_at=(gnd1_at[0], gnd1_at[1] + 6.35, 0),
                exclude_sim=True, hide_ref=True)
    G2 = Symbol("#PWR02", "power", "GND", gnd2_at, 180, "GND", "",
                value_at=(gnd2_at[0] + 3.81, gnd2_at[1] - 1.27, 0),
                ref_at=(gnd2_at[0] - 6.35, gnd2_at[1], 0),
                exclude_sim=True, hide_ref=True)
    G3 = Symbol("#PWR03", "power", "GND", gnd3_at, 0, "GND", "",
                value_at=(gnd3_at[0], gnd3_at[1] + 3.81, 0),
                ref_at=(gnd3_at[0], gnd3_at[1] + 6.35, 0),
                exclude_sim=True, hide_ref=True)
    G4 = Symbol("#PWR04", "power", "GND", gnd4_at, 0, "GND", "",
                value_at=(gnd4_at[0], gnd4_at[1] + 3.81, 0),
                ref_at=(gnd4_at[0], gnd4_at[1] + 6.35, 0),
                exclude_sim=True, hide_ref=True)
    FLG = Symbol("#FLG01", "power", "PWR_FLAG", flag_at, 0, "PWR_FLAG", "",
                 value_at=(flag_at[0] + 2.54, flag_at[1] - 3.81, 0),
                 ref_at=(flag_at[0], flag_at[1] - 6.35, 0),
                 exclude_sim=True, hide_ref=True)

    # sanity check of the hand-written pin coordinates
    def rp(sym, n):
        p = sym.pin(n)
        return (round(p[0], 2), round(p[1], 2))

    assert rp(J1, 1) == (54.61, ROW) and rp(J1, 2) == (54.61, ROW - 2.54), J1.pins
    assert rp(D2, 2) == (62.23, ROW) and rp(D2, 1) == (69.85, ROW), D2.pins
    assert rp(R1, 1) == (74.93, ROW) and rp(R1, 2) == (82.55, ROW), R1.pins
    assert rp(D1, 2) == (90.17, ROW) and rp(D1, 1) == (97.79, ROW), D1.pins
    assert abs(V1.pin(1)[0] - 109.22) < 1e-6, V1.pins

    # ---------------------------------------------------------------- wiring
    vin_label_at = (J1.pin(1)[0] + 3.81, ROW)
    sim_label_at = (V1.pin(1)[0], V1.pin(1)[1] - 5.08)
    gnd_corner = (104.14, ROW)
    wires = [
        [J1.pin(1), D2.pin(2)],                       # VIN
        [D2.pin(1), R1.pin(1)],                       # K
        [R1.pin(2), D1.pin(2)],                       # A
        [D1.pin(1), gnd_corner, G1.pin(1)],           # GND
        [J1.pin(2), G2.pin(1)],                       # GND
        [V1.pin(1), sim_label_at],                    # sim VIN
        [V1.pin(2), G3.pin(1)],                       # sim GND
        [G4.pin(1), FLG.pin(1)],                      # GND power flag
    ]
    labels = [
        ("VIN", vin_label_at, 0),
        ("D2K", (72.39, ROW), 90),
        ("D1A", (86.36, ROW), 90),
        ("VIN", sim_label_at, 90),
    ]

    # ------------------------------------------------------------ lib_symbols
    names = [("Connector_Generic", "Conn_01x02"), ("Device", "D"), ("Device", "R"),
             ("Device", "LED"), ("Simulation_SPICE", "VDC"), ("power", "GND"),
             ("power", "PWR_FLAG")]
    libs = "\n".join(ind(lib_symbol(*n), 2) for n in names)

    out = ["(kicad_sch",
           "\t(version 20260101)",
           '\t(generator "eeschema")',
           '\t(generator_version "10.0")',
           '\t(uuid "%s")' % SHEET_UUID,
           '\t(paper "A4")',
           "\t(title_block",
           '\t\t(title "LED Indicator 5V - Simulated with ngspice")',
           '\t\t(date "2026-11-15")',
           '\t\t(rev "A")',
           '\t\t(company "OpenCode")',
           '\t\t(comment 1 "D1 red LED, I = (VIN - Vf(D2) - Vf(D1)) / R1 ~ 11 mA at 5 V")',
           "\t)",
           "\t(lib_symbols",
           libs,
           "\t)"]
    out += [wire(w) for w in wires]
    out += [label(*l) for l in labels]
    out += [text_note("LED indicator board: 5V input (J1), reverse polarity protection (D2), "
                      "current limiting (R1) and a red 5mm LED (D1).", (30.48, 177.8)),
            text_note("V1 is a simulation-only supply (excluded from the PCB) and drives the "
                      "VIN net so the schematic can be swept directly in KiCad/ngspice.",
                      (30.48, 182.88))]
    out += [s.emit() for s in (J1, D2, R1, D1, V1, G1, G2, G3, G4, FLG)]
    out += ["\t(sheet_instances",
            '\t\t(path "/"',
            '\t\t\t(page "1")',
            "\t\t)",
            "\t)",
            "\t(embedded_fonts no)",
            ")"]
    sch = "\n".join(out) + "\n"
    io.open(os.path.join(ROOT, PROJECT + ".kicad_sch"), "w", encoding="utf-8", newline="\n").write(sch)

    # --------------------------------------------------------------- project
    src = os.path.join(os.path.dirname(ROOT), "kicad_board1.kicad_pro")
    pro = json.load(io.open(src, encoding="utf-8"))
    pro["meta"]["filename"] = PROJECT + ".kicad_pro"
    pro["sheets"] = [[SHEET_UUID, "LED Indicator"]]
    for cls in pro["net_settings"]["classes"]:
        cls["clearance"] = 0.25
        cls["track_width"] = 0.5
        cls["via_diameter"] = 0.8
        cls["via_drill"] = 0.4
    io.open(os.path.join(ROOT, PROJECT + ".kicad_pro"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(pro, indent=2, ensure_ascii=False) + "\n")

    print("wrote", PROJECT + ".kicad_sch", "pins V1:", V1.pins)


if __name__ == "__main__":
    main()
