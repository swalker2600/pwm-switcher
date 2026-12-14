"""Draws the perfboard layout for the PWM switcher (half-size breadboard-style board).

usage: python3 perfboard.py out.svg

Board: rows 1-30, each row has two 5-hole strips (A-E and F-J) either side of a centre
channel, and two rails down each side. Drawn from the component side, row 1 at the top.
"""
import sys

P = 30                  # hole pitch in px
X0, Y0 = 330, 190       # position of hole A1
COL = {c: i for i, c in enumerate("ABCDE")}
COL.update({c: 7 + i for i, c in enumerate("FGHIJ")})
COL.update({"LO": -2.8, "LI": -1.8, "RI": 12.8, "RO": 13.8})

out = []


def x(c):
    return X0 + COL[c] * P


def y(r):
    return Y0 + (r - 1) * P


def h(ref):
    """'A12' or 'LI3' -> (x, y)"""
    for k in ("LO", "LI", "RI", "RO"):
        if ref.startswith(k):
            return x(k), y(int(ref[len(k):]))
    return x(ref[0]), y(int(ref[1:]))


def add(s):
    out.append(s)


def text(px, py, s, size=13, anchor="middle", color="#111", weight="normal", rot=None):
    t = f' transform="rotate({rot} {px} {py})"' if rot else ""
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    add(f'<text x="{px:.1f}" y="{py:.1f}" font-family="Helvetica,Arial,sans-serif" font-size="{size}" '
        f'text-anchor="{anchor}" fill="{color}" font-weight="{weight}"{t}>{s}</text>')


def label(px, py, s, size=11, anchor="middle", color="#0b2545"):
    """Bold text on a white box, readable over holes and strips. py is the text centre."""
    w = len(s) * size * 0.62 + 6
    x1 = px - w / 2 if anchor == "middle" else (px - 3 if anchor == "start" else px - w + 3)
    rect(x1, py - size * 0.75, x1 + w, py + size * 0.75, "#ffffff", "#7a8aa0", 0.8, 3, 0.95)
    tx = x1 + w / 2
    text(tx, py + size * 0.36, s, size, "middle", color, "bold")


def line(a, b, color, w=3, dash=None, cap="round"):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{color}" '
        f'stroke-width="{w}" stroke-linecap="{cap}"{d}/>')


def poly(pts, color, w=3):
    p = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    add(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{w}" '
        f'stroke-linejoin="round" stroke-linecap="round"/>')


def dot(p, color, r=5):
    add(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="{r}" fill="{color}" stroke="#000" stroke-width="1"/>')


def rect(x1, y1, x2, y2, fill, stroke="none", sw=1, rx=0, op=1.0):
    add(f'<rect x="{min(x1, x2):.1f}" y="{min(y1, y2):.1f}" width="{abs(x2 - x1):.1f}" height="{abs(y2 - y1):.1f}" '
        f'rx="{rx}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}"/>')


TAGS = []   # drawn last so wires never cover them


def jumper(a, b, color, via=None, tag=None, tag_end=(0, -15)):
    """Insulated jumper wire from hole a to hole b, optionally through waypoints (px).
    tag: text put in a box at the landing end (b), so the wire needn't be traced."""
    pts = [h(a)] + (via or []) + [h(b)]
    poly(pts, color, 3.5)
    dot(h(a), color, 4.5)
    dot(h(b), color, 4.5)
    if tag:
        bx, by = h(b)
        TAGS.append((bx + tag_end[0], by + tag_end[1], tag, color))


def resistor(a, b, label_txt, color="#d9b38c"):
    (x1, y1), (x2, y2) = h(a), h(b)
    line((x1, y1), (x2, y2), "#888", 2.5)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    if x1 == x2:
        rect(cx - 7, cy - 10, cx + 7, cy + 10, color, "#5a3d1e", 1.2, 3)
        label(cx + 12, cy, label_txt, 12, "start", "#000")
    else:
        rect(cx - 10, cy - 7, cx + 10, cy + 7, color, "#5a3d1e", 1.2, 3)
        label(cx, cy - 17, label_txt, 11, "middle", "#000")
    dot((x1, y1), "#bbb", 3.5)
    dot((x2, y2), "#bbb", 3.5)


def mosfet(col, top_row, side, name, order="GDS"):
    """TO-220 legs in col at top_row, +1, +2, in the given order from the top.
    side: which way the metal tab faces (-1 left, +1 right); the printed face is the other side.
    Seen from the printed face with legs down, an IRLB8721 reads G, D, S left to right."""
    gx = x(col)
    top, bot = y(top_row) - 0.95 * P, y(top_row + 2) + 0.95 * P
    rect(gx - 9, top, gx + 9, bot, "#2f6fb5", "#163b66", 1.5, 2, 0.45)
    tx = gx + side * 9
    rect(tx, top, tx + side * 6, bot, "#b0b0b0", "#555", 1, 1)
    for i, leg in enumerate(order):
        p = (gx, y(top_row + i))
        dot(p, "#ffffff", 6)
        text(gx, p[1] + 4, leg, 10, "middle", "#000", "bold")
    label(gx, top - 10, name, 12)


def underside(a, b, color, via=None):
    """Wire on the underside of the board: dashed."""
    pts = [h(a)] + (via or []) + [h(b)]
    p = " ".join(f"{u:.1f},{v:.1f}" for u, v in pts)
    add(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="3.5" stroke-dasharray="7,5" '
        f'stroke-linejoin="round" stroke-linecap="round"/>')
    dot(h(a), color, 4.5)
    dot(h(b), color, 4.5)


def bend(a, b):
    """MOSFET leg bent over onto a terminal pin on the underside and soldered."""
    (x1, y1), (x2, y2) = h(a), h(b)
    line((x1, y1), (x2, y2), "#8d8d8d", 6)
    line((x1, y1), (x2, y2), "#d0d0d0", 3)


def terminal(col, rows, side, names, wire_colors=None, out_labels=None):
    """2.54 mm screw terminal. Pins in col at rows; body covers col and the next column inward;
    wire entries face outward (side -1 left, +1 right)."""
    px = x(col)
    inner = px - side * P               # the covered column next to the pins
    xo = px + side * 0.6 * P            # outer face (wire entry)
    xi = inner - side * 0.45 * P
    y1, y2 = y(rows[0]) - 0.5 * P, y(rows[-1]) + 0.5 * P
    rect(xo, y1, xi, y2, "#2fa36b", "#1b5e3c", 1.5, 2, 0.55)
    for i, r in enumerate(rows):
        py = y(r)
        if wire_colors:
            ex = (x("LO") - 2.6 * P) if side < 0 else (x("RO") + 2.6 * P)
            poly([(xo, py), (ex, py)], wire_colors[i], 7)
            if out_labels:
                text(ex + side * 6, py + 4, out_labels[i], 12, "end" if side < 0 else "start", "#000", "bold")
        rect(xo - side * 2, py - 6, xo + side * 4, py + 6, "#333", "#000", 1)   # wire entry
        sx = (px + inner) / 2
        add(f'<circle cx="{sx:.1f}" cy="{py:.1f}" r="8" fill="#ddd" stroke="#444" stroke-width="1.2"/>')
        line((sx - 5, py - 5), (sx + 5, py + 5), "#444", 1.8)
        dot((px, py), "#ffd43b", 4)
        if names:
            label(inner - side * 0.05 * P + (-side) * 0.0, py, names[i], 9, "end" if side > 0 else "start") if False else None


def draw(path):
    W, H = 1300, 1445
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    rect(0, 0, W, H, "white")
    text(W / 2, 40, "PWM switcher on a half-size breadboard PCB (component side, row 1 at the top)", 22,
         weight="bold")
    text(W / 2, 66, "Wemos D1 mini on female headers in B1-B8 and I1-I8, USB at the row 1 edge", 15, color="#333")

    # board
    bx1, by1 = x("LO") - 0.9 * P, y(1) - 3.2 * P
    bx2, by2 = x("RO") + 0.9 * P, y(30) + 2.4 * P
    rect(bx1, by1, bx2, by2, "#f4f1e8", "#8a8478", 2, 22)
    # rails
    rail_lbl = {"LO": "3V3", "LI": "GND", "RI": "GND", "RO": "3V3"}
    for k in ("LO", "LI", "RI", "RO"):
        rect(x(k) - 9, y(1) - 9, x(k) + 9, y(30) + 9, "#e6d3a3", rx=9)
        for r in range(1, 31):
            dot((x(k), y(r)), "#ffffff", 4)
        text(x(k), y(1) - 30, rail_lbl[k], 11, color="#222", weight="bold")
    # strips and holes
    for r in range(1, 31):
        for a, b in (("A", "E"), ("F", "J")):
            rect(x(a) - 11, y(r) - 9, x(b) + 11, y(r) + 9, "#e6d3a3", rx=9)
        for c in "ABCDEFGHIJ":
            dot((x(c), y(r)), "#ffffff", 4)
        text(x("A") - 0.55 * P, y(r) + 4, str(r), 10, "end", "#333")
        text(x("J") + 0.55 * P, y(r) + 4, str(r), 10, "start", "#333")
    for c in "ABCDEFGHIJ":
        text(x(c), y(1) - 18, c, 12, color="#222", weight="bold")
        text(x(c), y(30) + 26, c, 12, color="#222", weight="bold")
    # mounting holes in the channel
    for r in (0.2, 30.8):
        add(f'<circle cx="{(x("E") + x("F")) / 2:.1f}" cy="{y(r):.1f}" r="11" fill="#fff" stroke="#c9a85c" stroke-width="4"/>')

    # D1 mini outline (seen from above)
    dx1, dx2 = x("B") - 0.54 * P, x("I") + 0.54 * P
    dy1, dy2 = y(1) - 3.2 * P, y(8) + 3.2 * P
    rect(dx1, dy1, dx2, dy2, "#2f6fb5", "#163b66", 2, 4, 0.30)
    rect((dx1 + dx2) / 2 - 22, dy1 - 6, (dx1 + dx2) / 2 + 22, dy1 + 18, "#c0c0c0", "#555", 1, 2)
    text((dx1 + dx2) / 2, dy1 + 12, "USB", 11, weight="bold")
    label((dx1 + dx2) / 2, y(5.5), "D1 mini", 16)
    label((dx1 + dx2) / 2, y(7.5), "component side up", 11)
    label((dx1 + dx2) / 2, y(10), "antenna end: keep clear", 11)
    left = ["5V n/c", "GND", "IO2 n/c", "IO0 n/c", "IO4 SDA", "IO5 SCL", "RX", "TX"]
    right = ["3V3", "IO15 CH0", "IO13 CH3", "IO12 CH2", "IO14 CH4", "IO16 CH1", "A0", "RST"]
    for i in range(8):
        for col, lbl, anc, off in (("B", left[i], "start", 12), ("I", right[i], "end", -12)):
            px, py = x(col), y(i + 1)
            rect(px - 7, py - 7, px + 7, py + 7, "#111", "#888", 1)
            label(px + off, py, lbl, 11, anc)

    # ---- power: 3.3 V from an off-board Mini560 (3.3 V version) into a 2-pin terminal on the right rails
    pt_y1, pt_y2 = y(30) - 1.4 * P, y(30) + 0.6 * P
    rect(x("RI") - 0.5 * P, pt_y1, x("RO") + 0.5 * P, pt_y2, "#2fa36b", "#1b5e3c", 1.5, 2, 0.55)
    for k in ("RI", "RO"):
        sx, sy = x(k), y(29.5)
        add(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="8" fill="#ddd" stroke="#444" stroke-width="1.2"/>')
        line((sx - 5, sy - 5), (sx + 5, sy + 5), "#444", 1.8)
        dot(h(f"{k}30"), "#ffd43b", 4)
        rect(sx - 6, pt_y2 - 4, sx + 6, pt_y2 + 2, "#333", "#000", 1)
    mx, my = x("RO") + 2.2 * P, y(30) + 3.4 * P
    rect(mx - 78, my - 22, mx + 78, my + 22, "#2b2b2b", "#000", 1, 4)
    text(mx, my + 5, "Mini560 3.3 V buck", 13, color="#fff", weight="bold")
    poly([(x("RO"), pt_y2), (x("RO"), my - 8), (mx - 78, my - 8)], "#e03131", 3.5)
    poly([(x("RI"), pt_y2), (x("RI"), my + 8), (mx - 78, my + 8)], "#111", 3.5)
    text(mx + 82, my - 6, "IN+ ← V+", 12, "start", weight="bold")
    text(mx + 82, my + 12, "IN− ← GND bus", 12, "start", weight="bold")
    label(x("RO") + 22, pt_y2 + 28, "3V3", 10, "start")
    label(x("RI") - 22, pt_y2 + 28, "GND", 10, "end")
    # rails across the board, on the underside
    underside("LO29", "RO28", "#e03131", via=[(x("LO") - 0.35 * P, y(29)), (x("LO") - 0.35 * P, y(30.75)),
                                             (x("RO") + 0.6 * P, y(30.75)), (x("RO") + 0.6 * P, y(28))])
    underside("LI29", "RI28", "#111", via=[(x("LI") + 0.35 * P, y(29)), (x("LI") + 0.35 * P, y(30.55)),
                                          (x("RI") - 0.4 * P, y(30.55)), (x("RI") - 0.4 * P, y(28))])

    # D1 mini power: short hops to the rails
    jumper("A2", "LI2", "#111")                          # GND to left inner rail
    jumper("J1", "RO1", "#e03131", via=[(x("J") + 0.4 * P, y(0.55)), (x("RO"), y(0.55))])   # 3V3 over RI

    # ---- OLED: 4-pin terminal in A26-A29 (covers A and B), wires land in column C
    terminal("A", [25, 26, 27, 28], -1, None, ["#e03131", "#111", "#7048e8", "#1098ad"],
             ["OLED VCC (3V3)", "OLED GND", "OLED SCL", "OLED SDA"])
    underside("LO25", "C25", "#e03131", via=[(x("LO"), y(24.55)), (x("C"), y(24.55))])
    underside("LI26", "C26", "#111", via=[(x("LI"), y(25.55)), (x("C"), y(25.55))])
    jumper("A6", "C27", "#7048e8", tag="IO5 SCL", tag_end=(30, -12), via=[(x("A") - 0.2 * P, y(6)), (x("A") - 0.2 * P, y(9.5)),
                                       (x("E") + 0.25 * P, y(9.5)), (x("E") + 0.25 * P, y(26.5)),
                                       (x("C"), y(26.5))])
    jumper("A5", "C28", "#1098ad", tag="IO4 SDA", tag_end=(30, -12), via=[(x("A") - 0.35 * P, y(5)), (x("A") - 0.35 * P, y(10.5)),
                                       (x("E") + 0.45 * P, y(10.5)), (x("E") + 0.45 * P, y(27.5)),
                                       (x("C"), y(27.5))])

    # ---- gate jumpers
    jumper("J2", "D13", "#2b8a3e", tag="IO15", tag_end=(0, 13), via=[(x("J") + 0.65 * P, y(2)), (x("J") + 0.65 * P, y(11.75)),
                                       (x("D"), y(11.75))])
    jumper("J6", "D20", "#f59f00", tag="IO16", tag_end=(0, 13), via=[(x("J") + 0.8 * P, y(6)), (x("J") + 0.8 * P, y(8.75)),
                                       (x("E") + 0.65 * P, y(8.75)), (x("E") + 0.65 * P, y(19.5)),
                                       (x("D"), y(19.5))])
    # right half: landing strips are the bottom row of each channel (G15, G21, G27), reached from below
    jumper("J4", "G15", "#e03131", tag="IO12", tag_end=(0, 15), via=[(x("J") + 0.5 * P, y(4)), (x("J") + 0.5 * P, y(11.3)),
                                       (x("F") - 0.3 * P, y(11.3)), (x("F") - 0.3 * P, y(15.5)),
                                       (x("G"), y(15.5))])
    jumper("J3", "G21", "#1c7ed6", tag="IO13", tag_end=(0, 15), via=[(x("J") + 0.35 * P, y(3)), (x("J") + 0.35 * P, y(10.5)),
                                       (x("F") - 0.5 * P, y(10.5)), (x("F") - 0.5 * P, y(21.5)),
                                       (x("G"), y(21.5))])
    jumper("J5", "G27", "#6f4e37", tag="IO14", tag_end=(0, 15), via=[(x("J") + 0.2 * P, y(5)), (x("J") + 0.2 * P, y(9.5)),
                                       (x("F") - 0.7 * P, y(9.5)), (x("F") - 0.7 * P, y(27.5)),
                                       (x("G"), y(27.5))])

    # ---- channels. Every MOSFET has its printed face toward the board edge (terminal side) and its
    # tab toward the centre channel. Seen from the printed face, legs read G, D, S left to right, so:
    #   left half (looking from the left edge, G is toward row 1): landing r, gate r+1, drain r+2, source r+3
    #   right half (looking from the right edge, G is toward row 30): source r, drain r+1, gate r+2, landing r+3
    # MOSFET legs one hole in from the terminal (C or H).
    for r, name in ((13, "CH0"), (20, "CH1")):        # left half
        terminal("A", [r + 2, r + 3], -1, None, ["#c92a2a", "#000"], [f"{name} OUT− (to load −)", "to GND bus"])
        bend(f"C{r + 2}", f"A{r + 2}")
        bend(f"C{r + 3}", f"A{r + 3}")
        resistor(f"E{r}", f"E{r + 1}", "47Ω")
        resistor(f"A{r + 1}", f"LI{r + 1}", "8.2k")
        mosfet("C", r + 1, 1, name, "GDS")
    for r, name in ((12, "CH2"), (18, "CH3"), (24, "CH4")):   # right half
        terminal("J", [r, r + 1], 1, None, ["#000", "#c92a2a"], ["to GND bus", f"{name} OUT− (to load −)"])
        bend(f"H{r}", f"J{r}")
        bend(f"H{r + 1}", f"J{r + 1}")
        resistor(f"F{r + 2}", f"F{r + 3}", "47Ω")
        resistor(f"J{r + 2}", f"RI{r + 2}", "8.2k")
        mosfet("H", r, -1, name, "SDG")

    for tx, ty, t, c in TAGS:
        label(tx, ty, t, 11, "middle", c)

    # notes
    notes = [
        "Each channel: GPIO jumper → its own strip → 47 Ω (standing) → gate strip → MOSFET G leg. 8.2k (standing) from the gate strip to the GND rail.",
        "MOSFET legs sit one hole in from the screw terminal (column C or H). On the underside, bend the D and S legs onto the terminal pins and solder them,",
        "    so load current goes leg → solder → terminal and never through the strips. Printed faces out, tabs toward the centre channel.",
        "IRLB8721 seen from the printed face: G, D, S left to right. So on the left half G is the top leg; on the right half G is the BOTTOM leg (S on top).",
        "Load + goes straight to V+ off the board, with a flyback Schottky across each inductive load. Sources go to one GND bus next to the supply.",
        "Rails: outer = 3V3, inner = GND on both sides, fed by a Mini560 3.3 V buck through the 2-pin terminal. Dashed wires run on the underside.",
        "Holes under the D1 mini stay empty; its 5V, GPIO0 and GPIO2 pins are not used. CH1 (GPIO16) can blip on briefly at power-up.",
        "Check your OLED's pin order, and check the rails with a meter (the border trace may join some).",
    ]
    for i, n in enumerate(notes):
        text(40, H - 178 + i * 21, "• " + n, 13, "start", "#222")
    add("</svg>")
    with open(path, "w") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    draw(sys.argv[1])
