"""Layout drawing for the optional two-ULN2803 gate driver on a 3-hole vertical-strip board.

usage: python3 gate-driver.py out.svg (render to PNG with any SVG viewer or browser)"""
import sys
P = 40
X0, Y0 = 150, 200          # col 1, row 0 (top rail)
out = []
def x(c): return X0 + (c - 1) * P
def y(r): return Y0 + r * P
def add(s): out.append(s)
def esc(s): return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def text(px, py, s, size=13, anchor="middle", color="#111", weight="normal", fam="Helvetica,Arial,sans-serif"):
    add(f'<text x="{px:.1f}" y="{py:.1f}" font-family="{fam}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{esc(s)}</text>')
def rect(x1, y1, x2, y2, fill, stroke="none", sw=1, rx=0, op=1.0):
    add(f'<rect x="{min(x1,x2):.1f}" y="{min(y1,y2):.1f}" width="{abs(x2-x1):.1f}" height="{abs(y2-y1):.1f}" rx="{rx}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}"/>')
def label(px, py, s, size=11, color="#0b2545"):
    w = len(s) * size * 0.6 + 8
    rect(px - w / 2, py - size * 0.8, px + w / 2, py + size * 0.8, "#fff", "#7a8aa0", 0.8, 3, 0.95)
    text(px, py + size * 0.36, s, size, "middle", color, "bold")
def poly(pts, color, w=3, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    p = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    add(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"{d}/>')
def dot(p, color, r=5, stroke="#000"):
    add(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="{r}" fill="{color}" stroke="{stroke}" stroke-width="1"/>')

COLS = 18
CH = ["#2b8a3e", "#f59f00", "#e03131", "#1c7ed6", "#6f4e37"]
GP = ["IO15", "IO16", "IO12", "IO13", "IO14"]

def chip(top, name, sub):
    # notch left, pin 1 bottom-left at col 2; pins 1-9 bottom row (top+3), 18-10 top row
    x1, x2 = x(2) - 0.5 * P, x(10) + 0.5 * P
    y1, y2 = y(top) + 0.22 * P, y(top + 3) - 0.22 * P
    rect(x1, y1, x2, y2, "#2b2b2b", "#000", 1.5, 3)
    add(f'<path d="M {x1:.1f} {(y1+y2)/2-9:.1f} A 9 9 0 0 1 {x1:.1f} {(y1+y2)/2+9:.1f}" fill="#777"/>')
    text((x1 + x2) / 2, (y1 + y2) / 2 - 4, f"{name}  ULN2803  ({sub})", 14, "middle", "#fff", "bold")
    text((x1 + x2) / 2, (y1 + y2) / 2 + 16, "notch to the left", 11, "middle", "#ccc")
    for k in range(1, 10):
        dot((x(k + 1), y(top + 3)), "#c0c0c0", 6)
        text(x(k + 1), y(top + 3) - 10, str(k), 9, "middle", "#fff", "bold")
        dot((x(k + 1), y(top)), "#c0c0c0", 6)
        text(x(k + 1), y(top) + 17, str(19 - k), 9, "middle", "#fff", "bold")

def standing(c, r, txt, color="#d9b38c"):
    add(f'<circle cx="{x(c):.1f}" cy="{y(r):.1f}" r="11" fill="{color}" stroke="#5a3d1e" stroke-width="1.3"/>')
    text(x(c), y(r) + 3.5, txt, 9, "middle", "#000", "bold")

def terminal(cols, row, names, colors, side=1):
    x1, x2 = x(cols[0]) - 0.5 * P, x(cols[-1]) + 0.5 * P
    rect(x1, y(row) - 0.45 * P, x2, y(row) + 1.6 * P, "#2fa36b", "#1b5e3c", 1.5, 2, 0.6)
    for c, n, col in zip(cols, names, colors):
        add(f'<circle cx="{x(c):.1f}" cy="{y(row) + 0.55 * P:.1f}" r="11" fill="#ddd" stroke="#444" stroke-width="1.2"/>')
        poly([(x(c) - 6, y(row) + 0.55 * P - 6), (x(c) + 6, y(row) + 0.55 * P + 6)], "#444", 1.8)
        dot((x(c), y(row)), "#ffd43b", 4)
        poly([(x(c), y(row) + 1.6 * P), (x(c), y(row) + 5.4 * P)], col, 7)
        add(f'<text x="{x(c)+4:.1f}" y="{y(row)+5.7*P:.1f}" font-family="Helvetica,Arial" font-size="12" font-weight="bold" fill="#000" transform="rotate(60 {x(c)+4:.1f} {y(row)+5.7*P:.1f})">{esc(n)}</text>')

def draw(path):
    W, H = 1500, 1160
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    rect(0, 0, W, H, "white")
    text(40, 42, "Gate-driver sub-board on the 3-hole-strip board: 2 wires + 5 solder bridges", 22, "start", weight="bold")
    text(40, 68, "Component side. Rows 1-15 are five bands of 3-hole vertical strips (rows 1-3, 4-6, 7-9, 10-12, 13-15); row 0 and row 16 are the edge rails.", 14, "start", "#333")
    text(40, 88, "Each chip pin sits in the middle hole of its strip, so every pin gets one free hole outside the chip.", 14, "start", "#333")

    # board
    rect(x(1) - 0.9 * P, y(0) - 0.9 * P, x(COLS) + 0.9 * P, y(16) + 0.9 * P, "#1f1f1f", "#000", 2, 14)
    for r, nm in ((0, "V+ rail"), (16, "bottom rail (not used)")):
        rect(x(1) - 0.4 * P, y(r) - 12, x(COLS) + 0.4 * P, y(r) + 12, "#c9a227" if r == 0 else "#8c7a3a", rx=12)
        for c in range(1, COLS + 1): dot((x(c), y(r)), "#fff", 5, "#6b5a12")
        text(x(COLS) + 0.95 * P + 6, y(r) + 5, nm.split(" (")[0], 13, "start", "#000", "bold")
    for b in range(5):
        for c in range(1, COLS + 1):
            r0 = 1 + 3 * b
            rect(x(c) - 12, y(r0) - 12, x(c) + 12, y(r0 + 2) + 12, "#c9a227", rx=12)
            for r in range(r0, r0 + 3): dot((x(c), y(r)), "#fff", 5, "#6b5a12")
    for r in range(0, 17):
        text(x(1) - 1.05 * P, y(r) + 4, str(r), 11, "end", "#333")
    for c in range(1, COLS + 1):
        text(x(c), y(0) - 1.05 * P, str(c), 11, "middle", "#333")

    chip(2, "U2", "stage B")    # pins rows 2 (outputs) and 5 (inputs)
    chip(8, "U1", "stage A")    # pins rows 8 (outputs) and 11 (inputs)

    # 1k standing from hole row 1 to the V+ rail (row 0), cols 2-6
    for k in range(5):
        poly([(x(k + 2), y(1)), (x(k + 2), y(0))], "#999", 2.5)
        standing(k + 2, 1, "1k")
    # solder bridges row 6 <-> row 7 (underside), cols 2-6
    for k in range(5):
        poly([(x(k + 2) + 15, y(6)), (x(k + 2) + 15, y(7))], "#adb5bd", 9)
        poly([(x(k + 2) + 15, y(6)), (x(k + 2) + 15, y(7))], "#e9ecef", 4)
        poly([(x(k + 2), y(6)), (x(k + 2) + 15, y(6))], "#adb5bd", 4)
        poly([(x(k + 2), y(7)), (x(k + 2) + 15, y(7))], "#adb5bd", 4)
    # 7.5k standing in row 7; top leads on a bare bus that goes up to the V+ rail at col 11
    busy = y(7) - 0.0
    for k in range(5):
        standing(k + 2, 7, "7.5k")
    poly([(x(2) - 0.35 * P, y(6.5)), (x(11), y(6.5)), (x(11), y(0))], "#ff6b6b", 4)
    for k in range(5):
        poly([(x(k + 2), y(7) - 11), (x(k + 2), y(6.5))], "#ff6b6b", 2.5)
    dot((x(11), y(0)), "#ff6b6b", 5)
    label(x(15.4), y(4.4), "bare V+ bus on the 7.5k top leads", 11, "#a61e1e")
    poly([(x(13.0), y(4.4)), (x(11.1), y(4.4))], "#a61e1e", 1.5)

    # GND: U2 pin 9 (col 10, free hole row 6) -> U1 pin 9 strip (col 10, pad row 10), underside wire
    poly([(x(10), y(6)), (x(10.45), y(6.3)), (x(10.45), y(9.7)), (x(10), y(10))], "#111", 4, "8,5")
    dot((x(10), y(6)), "#111", 5); dot((x(10), y(10)), "#111", 5)
    label(x(15.4), y(8.6), "GND wire, underside: U2 pin 9 → U1 pin 9", 11, "#111")
    poly([(x(12.0), y(8.6)), (x(10.6), y(8.6))], "#111", 1.5)

    # outputs: underside wires from the row-3 pads (strip of U2 pins 18-14)
    for k in range(5):
        dot((x(k + 2), y(3)), CH[k], 6)
    label(x(15.4), y(2.6), "OUT: CH0-CH4 leads on the row-3 pads", 11, "#000")
    label(x(15.4), y(3.3), "(underside, cols 2-6) → main board", 11, "#000")
    poly([(x(12.7), y(2.95)), (x(6.3), y(3))], "#555", 1.5)

    # inputs + GND terminals on row 12
    terminal([2, 3, 4, 5, 6], 12, [f"CH{i} in ({GP[i]})" for i in range(5)], CH)
    terminal([10, 11], 12, ["GND (main board)", "spare"], ["#111", "#999"])
    label(x(8), y(12) - 4, "pins 6-8 unused", 10, "#555")
    label(x(8), y(1) - 2, "pins 13-11 unused", 10, "#555")

    nx, ny = x(COLS) + 1.5 * P + 60, 150
    blocks = [("Wiring", [
        "Plugged straight in (no wires):",
        "  U2 socket: pins in rows 2 and 5, cols 2-10",
        "  U1 socket: pins in rows 8 and 11, cols 2-10",
        "  both with the notch to the LEFT",
        "  5 x 1k standing, row 1 → V+ rail (cols 2-6)",
        "  5 x 7.5k standing in row 7 (cols 2-6)",
        "  5-pin terminal row 12 cols 2-6 (CH0-CH4 in)",
        "  2-pin terminal row 12 cols 10-11 (GND in)",
        "",
        "Solder bridges (underside):",
        "  row 6 to row 7 in cols 2-6 (U1 out → U2 in)",
        "  Do NOT bridge cols 7-10.",
        "",
        "Wires (2):",
        "  bare V+ bus: 7.5k top leads → V+ rail col 11",
        "  GND: col 10 row 6 → col 10 row 10 (underside)",
        "",
        "Leads to the main board:",
        "  CH0-CH4 out from the row-3 pads, cols 2-6",
        "    → the old GPIO-jumper landing strips",
        "  V+ (8-12 V) onto the top rail, any free hole",
        "  GND + 5 GPIOs into the row-12 terminals"]),
        ("Same circuit as before", [
        "GPIO → U1 in; U1 out + 7.5k to V+ → U2 in;",
        "U2 out + 1k to V+ → 47Ω → gate (main board).",
        "Two inversions cancel: firmware unchanged,",
        "all gates off in reset or unpowered.",
        "Gate ≈ 10.6 V on / 0.8 V off at 12 V.",
        "Keep V+ ≤ 18 V. COM (pin 10) stays open."])]
    for title, lines in blocks:
        text(nx, ny, title, 16, "start", weight="bold"); ny += 24
        for l in lines:
            text(nx, ny, l, 12.5, "start", "#222"); ny += 19
        ny += 16
    add("</svg>")
    open(path, "w").write("\n".join(out))

draw(sys.argv[1])
