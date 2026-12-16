# pwm-switcher

<p align="center"><img src="images/finished-closed.jpg" alt="The finished switcher: a black printed box with an 80 mm fan and grille on the lid and the OLED showing five channel bars" width="360"></p>

Part of the [Vortex Cooler](https://github.com/swalker2600/vortex-cooler) project.

A 5-channel Wi-Fi PWM switch. A Wemos D1 mini (ESP8266) drives five IRLB8721PBF logic-level MOSFETs, each switching up to 5 A on the low side of its load. Duty is set over the network as a number from 0.0 to 100.0 per channel. The current settings show on a web page, in JSON and on a 1.3" OLED. All outputs are off at boot.

The same sketch also builds for an ESP32-S3, which uses its LEDC hardware PWM instead. See [D1 mini or ESP32-S3](#d1-mini-or-esp32-s3).

![license](https://img.shields.io/badge/license-GPLv3-blue)

## Wiring

![Wiring diagram](images/wiring.svg)

The diagram is drawn by [`tools/wiring.py`](tools/wiring.py) (`python3 tools/wiring.py images/wiring.svg`, needs schemdraw).

Each channel is the same circuit:

- GPIO → **47 Ω** → MOSFET gate
- **8.2 kΩ** from the gate to GND (at the gate, after the 47 Ω)
- MOSFET source to GND, drain to the load's negative wire
- Load's positive wire to V+
- For any inductive load (fan, pump, motor, solenoid, relay coil): a **Schottky diode across the load**, cathode to V+. An SS54 or 1N5822 (40 V, 5 A or 3 A) is fine. A purely resistive load such as a heater doesn't need one, but it does no harm.

Run each load's current straight back to the supply's negative terminal with heavy wire, and join the D1 mini's GND to that point with one wire. Don't let 5 A flow through the D1 mini's ground.

V+ can be anything up to 24 V. The MOSFET is rated 30 V, and an inductive spike without a flyback diode can easily pass that.

The D1 mini and the OLED run from a Mini560 buck converter, 3.3 V version, fed from V+. Its output goes straight to the D1 mini's 3V3 pin, so the D1 mini's own regulator and its 5V pin aren't used. Plugging in USB to flash the board while the Mini560 is powered is fine for a few minutes: both supplies sit at 3.3 V. For long USB sessions, unplug V+.

### Perfboard layout

![Perfboard layout](images/perfboard.svg)

The layout is for a half-size breadboard-style PCB: 30 rows of two 5-hole strips, with two rails down each side. It's drawn by [`tools/perfboard.py`](tools/perfboard.py) (`python3 tools/perfboard.py images/perfboard.svg`, no extra packages needed). Dashed wires run on the underside.

- **D1 mini** on female headers in B1-B8 and I1-I8, with USB at the row 1 edge. Each pin gets its own strip, with one free hole outside the module (A or J) for its jumper.
- **Channels.** CH0 and CH1 are on the left half, fed by jumpers from GPIO15 and GPIO16 on the right header. CH2, CH3 and CH4 are on the right. Each channel uses four strips. On the left half, from the top: the GPIO jumper's landing strip, then a standing 47 Ω to the gate strip, then drain, then source. The right half is mirrored top to bottom: source, drain, gate, then the landing strip at the bottom, because the MOSFETs there face the other way (see below).
- **Load terminals.** A 2-pin 2.54 mm screw terminal sits in column A (or J) on the drain and source strips, with its body covering A and B and the wire entry facing out. The MOSFET's legs go in column C (or H), the first free hole. On the underside, bend the D and S legs over onto the terminal pins and solder them together, so load current goes leg → solder → terminal and never through the board's strips.
- **Printed faces out, tabs toward the centre channel**, away from the terminal screws. The tab is the drain, so touching the source screw would short the MOSFET and leave the load on. At 4 A each MOSFET dissipates about 0.3 to 0.45 W, so no heatsinks are needed.
- **Leg order.** Seen from the printed face with the legs down, the IRLB8721 is **G, D, S** left to right. Looking at a left-half MOSFET from the left edge, G is the leg toward row 1. Looking at a right-half MOSFET from the right edge, G is the leg toward row 30. So on the right half the gate is the bottom leg and the source is the top one. Check with a meter before soldering: a reversed MOSFET stays off whatever the gate does, and its body diode puts V+ minus about 0.5 V on the drain.
- **8.2 kΩ pull-downs** stand between the gate strip's outer hole and the inner rail (GND).
- **Rails.** Outer rails are 3.3 V and inner rails are GND on both sides. A 2-pin screw terminal on the right rails at row 30 takes 3.3 V from the Mini560, and two underside wires join the left rails to the right ones. The D1 mini's GND and 3V3 pins each make a short hop to a rail.
- **OLED** on a 4-pin screw terminal in A25-A28: 3V3 and GND come from the left rails on the underside, SCL and SDA are jumpers from GPIO5 and GPIO4. Check your OLED's pin order, since GND and VCC are swapped on some modules.
- The board's border trace may join some rails. Check with a meter before powering up.

Use ferrules or neatly twisted wire in the 2.54 mm terminals. Drain and source are only 2.54 mm apart, and a stray strand between them turns that load on for good. Don't tin the wire ends: solder creeps under a screw and the joint works loose.

### Optional gate driver

The IRLB8721 switches fine straight from the 3.3 V GPIOs, so this board is optional. Add it if you use a MOSFET that isn't fully on at 3.3 V (any non-logic-level part), or if you want lower on-resistance and faster edges from a ~10 V gate.

Each channel goes through two ULN2803 stages, so the two inversions cancel and the firmware doesn't change:

- GPIO → U1 input
- U1 output, with a **7.5 kΩ** pull-up to V+ → U2 input
- U2 output, with a **1 kΩ** pull-up to V+ → the channel's landing strip on the main board → 47 Ω → gate (the 8.2 kΩ pull-down stays)

With the inputs low, floating or the D1 mini in reset, U2 pulls every output down to about 0.7 V, so all MOSFETs stay off. A high input lifts its output to about V+ × 8.2/9.2: 7.1 V at 8 V, 10.6 V at 12 V. Keep V+ at 18 V or less (the gate limit is 20 V). COM (pin 10) stays unconnected.

![Gate driver layout](images/gate-driver-layout.svg)

It's built on a small board of 3-hole strips. Each chip pin sits in the middle hole of its strip, and U2 sits right next to U1, so U1's outputs and U2's inputs end up in neighbouring holes and five solder bridges replace the link wires. The only wires are a bare V+ bus on the 7.5 kΩ top leads and a GND link between the two pin 9s. Bridge only the five channel rows: bridging the pin 9 row would join U1's COM to U2's GND. The layout is drawn by [`tools/gate-driver.py`](tools/gate-driver.py) (`python3 tools/gate-driver.py images/gate-driver-layout.svg`, no extra packages needed).

| Top | Top | Underside |
|---|---|---|
| ![Gate driver, top](images/gate-driver-top.jpg) | ![Gate driver, top](images/gate-driver-top-2.jpg) | ![Gate driver, underside](images/gate-driver-underside.jpg) |

Before connecting it, check with V+ only and the inputs open: every output should read about 0.7 V. Touch an input to 3.3 V and that output should rise to about V+.

### Pins

The D1 mini v4 clone is labelled with GPIO numbers, so they're used here.

| Function | D1 mini | ESP32-S3 |
|---|---|---|
| CH0 gate | GPIO15 | GPIO4 |
| CH1 gate | GPIO16 | GPIO5 |
| CH2 gate | GPIO12 | GPIO6 |
| CH3 gate | GPIO13 | GPIO7 |
| CH4 gate | GPIO14 | GPIO15 |
| OLED SDA | GPIO4 | GPIO8 |
| OLED SCL | GPIO5 | GPIO9 |
| OLED VCC | 3V3 | 3V3 |
| 3.3 V in (from the Mini560) | 3V3 | 3V3 |

#### Why these D1 mini pins

A gate pin has to stay low from the moment power comes on, or the load switches on while the board boots.

- **GPIO4 and GPIO5** carry the OLED. The display was first tried on GPIO0/GPIO2, where it didn't respond at all, so it's back on the D1 mini's standard I2C pins.
- **GPIO12, 13 and 14** have a weak internal pull-up during boot. Against the 8.2 kΩ pull-down that leaves the gate under 0.9 V, below the MOSFET's lowest threshold of 1.35 V, so it stays off.
- **GPIO15** must be low at boot. The D1 mini pulls it down and so does the gate's 8.2 kΩ, so it's a safe gate pin (CH0).
- **GPIO16** is driven high by the boot ROM for a moment at power-up and reset, so **CH1 can blip on briefly at boot** until the sketch turns it off. Put a load on CH1 that doesn't mind that, such as a heater or fan, not a valve or solenoid. Check it once by watching the CH1 load while you power-cycle.
- **GPIO0 and GPIO2** must be high at boot, which would switch a MOSFET on, so they're left unused.

If no load can tolerate the CH1 blip, the ESP32-S3 build has no such pin.

The SH1106 module pulls its I2C lines up to its own VCC, so power it from 3V3, never 5 V.

## D1 mini or ESP32-S3

**The D1 mini is good enough for this, so it's the default.** What it gives up, and when the ESP32-S3 is worth it:

| | D1 mini (ESP8266) | ESP32-S3 |
|---|---|---|
| PWM | Timer interrupt from the core's waveform generator, on any pin | LEDC hardware PWM |
| Resolution at 1 kHz | ~0.1 % steps in practice | 13 bits (0.012 %) |
| Resolution at 20 kHz | a few % at the extremes | 11 bits (0.05 %) |
| Jitter | a few µs when Wi-Fi is busy | none |
| Full on | a plain logic high | 2^bits, with bits kept one below the S3 timer's 14-bit maximum, where fully on overflows to 0 % |
| Free pins | none left after 5 outputs and the OLED | many |
| Boot glitch | CH1 (GPIO16) can blip on at power-up | none on the pins above |

At 1 kHz a few microseconds of jitter is under 0.5 % of a period and averages out in any thermal load. It would only matter for something that reacts within a single PWM cycle. Choose the ESP32-S3 if you want 20 kHz or more (silent fans or motors), more channels, or spare pins for sensors. To switch, select an ESP32-S3 board and upload: the pins and the PWM driver change automatically.

## Can it switch 5 A?

Yes, with the gate driven straight from a 3.3 V pin, at 1 kHz and well above it.

**Conduction.** The data sheet gives R<sub>DS(on)</sub> of 16 mΩ max at V<sub>GS</sub> = 4.5 V but doesn't specify 3.3 V. From the typical curves it's roughly 15 to 25 mΩ there, and about 1.4 times that when hot. At 5 A and 100 % duty that's about 0.5 to 0.8 W per MOSFET. A bare TO-220 is 62 °C/W, so it would run roughly 30 to 50 °C above ambient. That's fine in open air, but in a closed box with five of them, give each a small clip-on heatsink, or share one heatsink with insulating pads (the tab is the drain). To check a real part, measure the drain-source voltage at 5 A and 100 %: under 0.1 V means under 20 mΩ.

**Switching.** The gate needs Q<sub>gd</sub> = 3.4 nC through the Miller plateau (about 2.3 to 2.5 V at 5 A). With the GPIO's own output resistance and the 47 Ω, turn-on takes about 0.4 µs and turn-off about 0.2 µs. That costs about 20 µJ per cycle at 12 V and 5 A:

| Frequency | Switching loss at 12 V, 5 A | at 24 V, 5 A |
|---|---|---|
| 1 kHz (default) | 0.02 W | 0.04 W |
| 5 kHz | 0.1 W | 0.2 W |
| 20 kHz | 0.4 W | 0.8 W |

So switching loss is negligible at 1 kHz and comparable to conduction loss at 20 kHz. Direct GPIO drive is fine up to about 20 kHz. Above that, or at 24 V and 5 A on all channels, add a gate driver (a TC4427, or a small NPN/PNP totem pole from 5 V or 12 V) so the gate gets more volts and more current.

**Gate resistor: 47 Ω.** It limits the current that charges the gate's ~1 nF from the GPIO to a safe peak and damps ringing between the gate and the wiring, without slowing the edges much. Anything from 22 to 100 Ω works. Keep the MOSFET close to the board, or keep the gate wire short and twisted with a ground wire.

**Pull-down: 8.2 kΩ at the gate.** It keeps the gate off whenever the pin isn't driving: at boot, during a reset, and if a wire comes loose.

**Staggered phases.** On the D1 mini the channels' PWM periods are spread evenly, so channel *n* switches on *n*/5 of a period after channel 0. With all five on one supply, the total current then steps between a few channels on instead of pulsing from zero to everything at once, which keeps the supply's output steady and stops meters on the line from misreading. `STAGGER_PHASES` (on by default) turns it off. The ESP32-S3 build doesn't stagger.

**Why 1 kHz.** It gives fine steps on the D1 mini and very low switching loss, and it's fast enough for heaters, Peltiers, pumps and LEDs. A 2-wire fan or a motor PWMed at 1 kHz may whine; use the ESP32-S3 at 20 kHz for those, or set `PWM_FREQ_HZ`. A Peltier is most efficient on smooth DC, since its heating rises with the square of the peak current. PWM still works and is the simplest way to control one, but at low duty it wastes more than a lower steady voltage would.

## Parts

- Wemos D1 mini v4 (ESP8266), or an ESP32-S3 board
- 5 × IRLB8721PBF
- 5 × 47 Ω and 5 × 8.2 kΩ resistors
- Optional gate driver: 2 × ULN2803 with 18-pin sockets, 5 × 7.5 kΩ, 5 × 1 kΩ, a 3-hole-strip board and screw terminals
- 5 × SS54 (or 1N5822) Schottky diodes for inductive loads
- SH1106 1.3" 128x64 I2C OLED (optional)
- Mini560 buck converter, 3.3 V output version
- Heatsinks for the MOSFETs only if a channel carries over about 4 A continuously in a closed box
- 2.54 mm screw terminals: 5 × 2-pin for the loads (about 6 A, 26-18 AWG), 1 × 4-pin for the OLED, 1 × 2-pin for 3.3 V in
- Ferrules for the load wires
- The printed [enclosure](#enclosure), plus an 80 mm fan with a grille, 6 × XT60 male panel connectors, 6 mm magnets for the lid catch and M3 screws for the hinges

## Enclosure

The box is made with [HDHingeBox](https://github.com/swalker2600/HDHingeBox), a parametric OpenSCAD library for hinged project boxes. The design is [`scad/HDHingeBox-switcher.scad`](scad/HDHingeBox-switcher.scad), and a ready-to-print [`scad/HDHingeBox-switcher.stl`](scad/HDHingeBox-switcher.stl) is next to it.

| Closed | Laid out for printing |
|---|---|
| ![Enclosure render, closed, seen from the back](images/enclosure-closed.png) | ![Enclosure render, open, as printed](images/enclosure-open.png) |

- 150 × 100 mm, with a 40 mm base and a 30 mm lid, joined by two printed hinges and held shut by 6 mm magnets in the corners.
- The lid carries an 80 mm fan with screw holes for a standard grille, and a window for the 1.3" OLED.
- Six XT60 male ports along the back, labelled 0 to 4 for the channels and PWR for the supply.
- Vent slots along the front and both sides.

![The finished switcher, open](images/finished-open.jpg)

Inside, the perfboard and D1 mini sit in the base with lever-nut connectors for the power wiring, and the XT60s are wired from the back wall. The fan and the OLED stay on the lid.

To edit or re-render it, put HDHingeBox in your OpenSCAD library folder:

```sh
ln -s ~/github/HDHingeBox ~/.local/share/OpenSCAD/libraries/HDHingeBox
```

The renders above are made by [`tools/render-enclosure.sh`](tools/render-enclosure.sh). It needs OpenSCAD, and ImageMagick to trim the pictures. On a machine without a display, run it under `xvfb-run`.

## Software

The sketch is in [`arduino/pwm-switcher`](arduino/pwm-switcher).

1. Install the ESP8266 board package (or the ESP32 package, version 3.x, for the S3) in the Arduino IDE.
2. Install **U8g2** from the Library Manager.
3. Copy `secrets.h.example` to `secrets.h` and fill in your Wi-Fi network.
4. At the top of the sketch, check the static IP. The default is `192.168.8.52` (gateway and DNS `192.168.8.1`); set `USE_STATIC_IP` to 0 for DHCP. Also set the channel names, `PWM_FREQ_HZ`, and the failsafe timeout.
5. Select **LOLIN(WEMOS) D1 R2 & mini** (or your ESP32-S3 board) and upload.

Settings:

- `PWM_FREQ_HZ`: 1000 by default. See [Can it switch 5 A?](#can-it-switch-5-a)
- `FAILSAFE_TIMEOUT_S`: 10 by default (set it to 0 to turn the failsafe off). Every channel turns off when no `/api/set` or `/api/off` arrives for that many seconds. Use it when another controller drives this one, so the loads don't stay on if that controller crashes or the network drops. The controller then has to resend its settings more often than the timeout.
- `USE_OLED`: set to 0 if there's no display. `OLED_ROTATION U8G2_R2` turns it upside down.

Outputs always start at 0 % after power-up or reset. Settings are not saved; whatever drives the switcher sets them again.

## Using it

The OLED shows one row per channel with a bar and the duty in percent. A blinking box in the top right corner means Wi-Fi is down and the sketch is reconnecting. A solid box means the failsafe turned everything off.

![The web interface](images/web-interface.png)

The web page at `/` has a slider and a number box per channel, and refreshes once a second.

| Endpoint | Does |
|---|---|
| `GET /` | Web page with a slider and a number box per channel, and an All off button |
| `GET /api/state` | JSON with every channel |
| `GET or POST /api/set?ch=N&duty=F` | Sets channel N (0 to 4, or `all`) to F percent, 0.0 to 100.0 |
| `GET or POST /api/set?d0=F&d3=F` | Sets several channels at once. Any subset of `d0` to `d4` |
| `GET /api/duty?ch=N` | One channel's duty in percent as plain text |
| `GET or POST /api/off` | Turns every channel off |

Values outside 0 to 100 are clamped. Anything that isn't a number is rejected with HTTP 400 and nothing changes. `/api/set` and `/api/off` answer with the same JSON as `/api/state`.

```sh
curl 'http://192.168.8.52/api/set?ch=2&duty=37.5'
curl 'http://192.168.8.52/api/set?d0=100&d1=0&d4=12.25'
curl 'http://192.168.8.52/api/off'
```

```json
{"device":"pwm-switcher","uptime_s":312,"rssi":-58,"freq_hz":1000,"steps":10000,
 "failsafe_s":10,"failsafe_tripped":false,"set_count":4,"channels":[
 {"ch":0,"name":"CH0","pin":15,"duty":100.00,"count":10000},
 {"ch":1,"name":"CH1","pin":16,"duty":0.00,"count":0},
 ...]}
```

`count` is the raw PWM value written to the hardware, out of `steps`. The device also answers at `http://pwm-switcher.local` where mDNS works.

## License

GPL v3. See [LICENSE](LICENSE).
