"""Draws the PWM switcher wiring diagram with schemdraw.

usage: python3 wiring.py out.svg
"""
import sys
import schemdraw
import schemdraw.elements as elm

H = 9.0

# D1 mini pins, top to bottom
LEFT = ["3V3", "GND", "GPIO15", "GPIO16", "GPIO12", "GPIO13", "GPIO14"]
RIGHT = [("3V3", "VCC"), ("GND", "GND"), ("GPIO4", "SDA"), ("GPIO5", "SCL")]


def pins(names, side, prefix):
    # IcPin lists run bottom to top; reverse so the first name is at the top
    return [elm.IcPin(name=n, anchorname=f"{prefix}{i}", side=side)
            for i, n in reversed(list(enumerate(names)))]


def draw(out):
    with schemdraw.Drawing(file=out, show=False, transparent=False, margin=1.5) as d:
        d.config(fontsize=11, unit=2.0, bgcolor="white")

        mcu = elm.Ic(pins=pins(LEFT, "left", "l") + pins([m for m, _ in RIGHT], "right", "r"),
                     size=(5, H), edgepadH=0.6).label("Wemos\nD1 mini v4\n(ESP8266)", loc="center", fontsize=13)
        d.add(mcu)

        oled = elm.Ic(pins=pins([o for _, o in RIGHT], "left", "l"), size=(3.5, H * 0.55), edgepadH=0.5) \
            .at((mcu.r0[0] + 4, mcu.r0[1])).anchor("l0") \
            .label("SH1106\n128x64\nI2C OLED", loc="center", fontsize=12)
        d.add(oled)
        for i in range(len(RIGHT)):
            d.add(elm.Line().at(getattr(mcu, f"r{i}")).to(getattr(oled, f"l{i}")))

        # CH0 driver in full, from GPIO4
        g = mcu.l2
        xr = g[0] - 1.0
        d.add(elm.Line().at(g).to((xr, g[1])))
        d.add(elm.Resistor().at((xr, g[1])).left(3).label("47Ω", loc="top"))
        gate_node = d.here
        d.add(elm.Dot())
        d.add(elm.Line().left(1.5))
        q = elm.NFet(bulk=False).theta(0).anchor("gate")
        d.add(q)
        # gate pull-down
        d.add(elm.Resistor().at(gate_node).down(3).label("8.2k", loc="bottom"))
        d.add(elm.Ground())
        # source to ground
        d.add(elm.Line().at(q.source).down(0.5))
        d.add(elm.Ground())
        d.add(elm.Label().at((q.drain[0] - 0.4, (q.drain[1] + q.source[1]) / 2))
              .label("CH0\nIRLB8721PBF", loc="left", halign="right", fontsize=10))
        # drain up to the load, load to V+
        d.add(elm.Line().at(q.drain).up(0.6))
        top_drain = d.here
        d.add(elm.Dot())
        d.add(elm.Inductor2(loops=3).at(top_drain).up(2.5).label("load\n≤5 A", loc="bottom"))
        vplus = d.here
        d.add(elm.Dot())
        d.add(elm.Line().up(0.6))
        d.add(elm.Vdd().label("V+ (12–24 V)"))
        # flyback Schottky across the load, cathode to V+
        x = top_drain[0] - 1.6
        d.add(elm.Line().at(top_drain).to((x, top_drain[1])))
        d.add(elm.Schottky().at((x, top_drain[1])).to((x, vplus[1])).label("SS54\nflyback", loc="top"))
        d.add(elm.Line().at((x, vplus[1])).to(vplus))

        # CH1-CH4 hint
        for i in range(3, 7):
            p = getattr(mcu, f"l{i}")
            d.add(elm.Line().at(p).left(1.2))
            d.add(elm.Label().label(f"CH{i - 2}", loc="left", halign="right", fontsize=10))
        d.add(elm.Label().at((mcu.l5[0] - 6.8, mcu.l5[1]))
              .label("CH1–CH4: same driver\nas CH0, one each", loc="left", halign="right", fontsize=10))

        # Power: V+ -> Mini560 3.3 V buck -> 3V3 and GND
        v5, gnd = mcu.l0, mcu.l1
        xo = v5[0] - 2.2
        d.add(elm.Line().at(v5).to((xo, v5[1])))
        d.add(elm.Line().at(gnd).to((xo + 1.0, gnd[1])))
        reg = elm.Ic(pins=[elm.IcPin(name="OUT−", side="bottom", anchorname="om"),
                           elm.IcPin(name="OUT+", side="bottom", anchorname="op"),
                           elm.IcPin(name="IN−", side="left", anchorname="im"),
                           elm.IcPin(name="IN+", side="left", anchorname="ip")],
                     size=(4.0, 3.2), pinspacing=1.6)
        reg.right().at((xo - 1.0, v5[1] + 3.0)).anchor("op").label("Mini560 3.3 V buck", loc="top", fontsize=11)
        d.add(reg)
        d.add(elm.Line().at(reg.op).to((reg.op[0], v5[1])))
        d.add(elm.Line().at((reg.op[0], v5[1])).to((xo, v5[1])))
        d.add(elm.Line().at(reg.om).to((reg.om[0], gnd[1])))
        d.add(elm.Line().at((reg.om[0], gnd[1])).to((xo + 1.0, gnd[1])))
        for anchor, name in (("ip", "V+"), ("im", "V−")):
            p = getattr(reg, anchor)
            d.add(elm.Line().at(p).left(1.4))
            d.add(elm.Dot(open=True))
            d.add(elm.Label().label(name, loc="left", halign="right", fontsize=10))

        bb = d.get_bbox()
        cx = (bb.xmin + bb.xmax) / 2
        d.add(elm.Label().at((cx, bb.ymax + 0.8))
              .label("5-channel WiFi PWM switcher: Wemos D1 mini + IRLB8721PBF", fontsize=15))
        d.add(elm.Label().at((cx, bb.ymin - 1.0)).label(
            "Each MOSFET switches the low side of its load. The 8.2k pull-down sits on the gate side of the 47 Ω, so the gate\n"
            "stays low while the D1 mini boots (GPIO16 is briefly driven high at boot, so CH1 can blip). The Schottky goes across every inductive load (fan, pump, motor, solenoid).\n"
            "Load current returns straight to the supply's negative terminal; the D1 mini ground joins it at one point.\n"
            "The Mini560 makes 3.3 V for the D1 mini's 3V3 pin and the OLED (both 3V3 pins are the same rail). The 5V pin is not used.\n"
            "ESP32-S3 version: gates on GPIO4, 5, 6, 7, 15 and the OLED on SDA GPIO8, SCL GPIO9.",
            fontsize=10))


if __name__ == "__main__":
    draw(sys.argv[1])
