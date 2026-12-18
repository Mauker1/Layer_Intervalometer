# Carrier board for the XIAO ESP32-C3 (perfboard, first build)

Our own carrier board of DESIGN.md section 7, stage 4: the whole box without any Bambu part, for
the box firmware's board name `xiao-c3-carrier` (box firmware 0.3.0 and later). Drawn on
2026-11-29 while Mauricio rested; re-laid on 2026-12-02 for the 4 x 6 cm perfboard he has
(14 x 20 holes, counted), which is the one to build; built on 2026-12-03, and on 2026-12-04 a diode (DR1) added in the ring's supply. Each fact below says where it comes from:
measured on the bench, read from a datasheet or pinout, or a proposal.

- `carrier-board-xiao-c3-circuit.svg`: the circuit, one row per output.
- `carrier-board-xiao-c3-perfboard-4x6.svg`: **the build.** Every part on its hole of a 4 x 6 cm
  perfboard, seen from the parts side, and every wire, coloured by net. It shows the whole
  14 x 20 board (the oval pads along the top and bottom edges are not through holes and are
  not counted), every hole used. Column 6 is kept empty as a gap between
  the optocouplers and the XIAO, and each 330 ohm resistor sits two rows below its
  optocoupler's light with an empty hole between, so the GPIO, resistor and light joints no
  longer crowd one corner (re-laid on 2026-12-03 at his ask; the XIAO moved one column right,
  into the column that was spare). Later the same morning the jack went onto the board: it is a
  board-mount part three holes wide, lying along the top rows with its opening out past the
  left edge (the top edge's oval pads would keep a plug off), so the optocouplers and the four
  cable resistors moved below it, the infrared parts down one row and the buses to rows 17 and
  19.
- `carrier-board-xiao-c3-perfboard-4x6-route-d1.svg` and `...-route-d2.svg`: the same board with
  only one route bold, D1's (shutter) or D2's (focus). D1's wire ends at R1.1 (4,3); on the first
  build it landed on the jack's T (4,1) beside its corner, and the shutter did not fire.
- `carrier-board-xiao-c3-perfboard.svg`: the first layout, for a 26 x 18 hole board (about
  70 x 50 mm), more room between parts. Same circuit, except J3 there is three pads and it has
  no DR1 (its ring's 5 V is a plain wire).
- The wire lists at the end are the same wiring as tables, to tick off while soldering.

Both drawings are generated from one description of the circuit and the placement, which also
checks that no two parts share a hole, that nothing sits under the XIAO or on the bus rows, and
that every pin is in exactly one net. The generator is in `notes/carrier/` (not committed).

## What it does

| Output | GPIO (XIAO pad) | Circuit | Source |
| --- | --- | --- | --- |
| Shutter (jack tip) | 3 (D1) | 330 ohm into a PC817's light; its transistor closes tip to sleeve | GPIO as on the shield (measured); PC817 drive a proposal |
| Focus (jack ring) | 4 (D2) | the same, closing ring to sleeve | as above |
| Infrared light | 5 (D3) | 2N2222A, base through 1 kohm with a 1 kohm pull-down; TSAL6200 from 5 V through 36 ohm | the bench circuit that fired the D7000 to 3.8 m (measured, 2026-11-28) |
| Status light | 6 (D4) | 330 ohm into an addressable LED's data in; on the 4 x 6 cm board a JST XH socket for his own 12-LED ring, its 5 V through DR1 (1N4007), so about 4.3 V | his ring's plug (measured, 2026-12-02); kept dim, his call; in the firmware since box 0.6.0. At a full 5 V the ring scrambled single colours (measured, 2026-12-03): it needs 0.7 of its supply to read a 1, 3.5 V at 5 V, more than the C3's 3.3 V. At about 4.3 V that is about 3.0 V (datasheet arithmetic); with DR1 in, every step of `status_light_check.py` showed as expected (measured, 2026-12-04) |
| Button | 7 (D5) | to ground; the chip's own pull-up | the shield's GPIO (measured); the firmware already sets the pull-up |
| Servo | 10 (D10) | signal straight from the pin, 5 V and ground beside it, 100 uF across | the shield's GPIO; not in the firmware yet |

- **The camera side is isolated:** the jack's sleeve joins only the two optocouplers' emitters,
  never the box's ground, so a camera's own supply never meets the printer's USB.
- **Nothing fires while the chip boots:** a 10 kohm pull-down on GPIO 3, 4 and 10 (DESIGN.md
  section 7), and the transistor's base has its 1 kohm one. None of the six pins is one of the
  C3's strapping pins (2, 8, 9).
- **Why 330 ohm for the PC817s (proposal):** about 6 mA through the light from 3.3 V; at the
  PC817's lowest transfer ratio (50 %) its transistor can still sink about 3 mA, far more than a
  camera's remote line needs. To be checked on the D7000 like check 5.
- **The 5 V** is the XIAO's 5V pad, which is the USB's own. The infrared light draws about
  0.1 A only while it sends (some 70 ms per shot); a servo can draw far more when it moves: use a
  small one, and the printer's powered hub. The 12-LED ring could draw about 0.7 A at full
  white: the firmware keeps it dim (his call, 2026-12-02).

## Parts

| Ref | Part | Value or type | Qty | On hand |
| --- | --- | --- | --- | --- |
| XIAO | Seeed XIAO ESP32-C3, on two 1 x 7 female headers (2.54 mm) | | 1 | yes (the bench one); headers: to check |
| U1, U2 | Optocoupler, DIP-4 | PC817 | 2 | yes |
| R1, R2, R9 | Resistor, 1/4 W | 330 ohm | 3 | spare resistors: check values |
| R6, R7, R8 | Resistor, 1/4 W | 10 kohm | 3 | check |
| R3, R4 | Resistor, 1/4 W | 1 kohm | 2 | yes (bench) |
| R5 | Resistor, 1/4 W | 36 ohm | 1 | yes (bench) |
| Q1 | NPN transistor, TO-92 | 2N2222A | 1 | yes (bench) |
| IR1 | Infrared LED, 940 nm | TSAL6200 | 1 | yes (bench) |
| SW1 | Push button | 6 x 6 mm tactile, two legs (his, 2026-12-03) | 1 | yes |
| J1 | 2.5 mm stereo jack (tip, ring, sleeve) | on wires to three pads | 1 | yes (arrived 2026-12-01; three lugs, no switch, measured) |
| J2 | Pin header, 3 pins, 2.54 mm; on the 4 x 6 cm board a right-angle one, pointing out past the right edge | servo | 1 | yes (right-angle, 2026-12-02) |
| J3 | JST XH header, 4 pins (2.5 mm, fits 2.54 mm holes); on the 26 x 18 layout three pads | status light | 1 | check |
| DR1 | Rectifier diode, axial | 1N4007 (his; a 1N4001 does the same here). DR, not D: D1 to D10 are the XIAO's pads | 1 | yes |
| C1 | Electrolytic capacitor | 100 uF, 10 V or more (his: 16 V, 5 mm across; a 100 nF ceramic beside it is optional) | 1 | yes |
| | Addressable LED for J3 | his 12-LED ring (WS2812B-type, 5 V) with its own JST XH plug | 1 | yes |
| | Perfboard, 2.54 mm | 4 x 6 cm, 14 x 20 holes (or 26 x 18 for the first layout) | 1 | yes |
| | Thin insulated wire; tinned bare wire for the two buses | | | check |

The TSOP38238 receiver of the bench stays on the bench: the box does not read infrared.

## Before soldering: check these against the parts in hand

1. **The XIAO's pad names.** The drawing puts D0 to D6 down the left side and 5V, GND, 3V3,
   D10, D9, D8, D7 down the right, seen from the top with the USB port up (read from Seeed's
   pinout, not checked on the board). Check against the card that came with it, or the
   silkscreen on the back.
2. **The 2N2222A's legs.** Drawn E, B, C from the left with the flat face toward the bottom
   edge, as most TO-92 PN2222A are. Some are not: check yours against its datasheet, or with the
   meter's diode test (base to emitter and base to collector both conduct one way).
3. **The PC817's pin 1:** the dot. Pins 1 and 2 are the light (anode, cathode), 3 and 4 the
   transistor (emitter, collector).
4. **The jack's contacts.** Find tip, ring and sleeve with the meter and a plug before wiring
   them to J1's pads T, R and S. His jacks (measured, 2026-12-02): three lugs, no switch lugs;
   sleeve nearest the opening, ring in the middle, tip at the back.
5. **J3's way round (4 x 6 cm board):** his ring's plug reads empty, data (blue), 5 V (red),
   ground (black) (measured, 2026-12-02). Solder the XH header with the plug pushed in, the empty
   position on (9, 16) and the black wire on (12, 16) (row 16 as soldered, 2026-12-03).
6. **C1's polarity:** the stripe is minus.
7. **DR1's way round:** the band is the cathode, and it goes on J3's 5 V pin (11, 16); the other
   lead on the 5 V bus (11, 17). It replaces wire 25, on the back. Seen from the back the columns
   run the other way, so J3's 5 V pin is the one beside the ground pin (the black wire).

## Building

1. Solder two bare buses along rows 17 (5 V) and 19 (ground) (on the 26 x 18 board, 15 and
   17).
2. Solder the XIAO's female headers on columns 7 and 13 (the right edge), rows 0 to 6, the USB
   end over the top edge. Nothing goes under the XIAO (columns 8 to 12, rows 0 to 6), nor in
   column 6 beside it. (On the 26 x 18 board,
   columns 10 and 16, nothing under 11 to 15.)
3. Place the parts as drawn. On the 4 x 6 cm board every resistor's legs are two holes apart,
   one empty hole between (his ask, 2026-12-03), except R1, soldered one hole apart; on the 26 x 18 board one hole apart. On the
   4 x 6 cm board: IR1's leads bent so it lies flat and points out past the left edge; J2
   right-angle on column 13, pointing out past the right edge; the button (his has only two legs,
   in the middle of its top and bottom sides) with its legs in (8, 13) and (8, 15) and its body
   over columns 7 to 9, rows 13 to 15 (as soldered). Same-net neighbours, joined by bending one
   lead over to the other instead of a wire: R1.1 and R6.1, R2.2 and U2.A, R5.2 and IR1.A,
   R4.1 and Q1.B. R2.1 reaches R7.1 over the empty row 12. As soldered on 2026-12-03 the
   infrared parts and R7 sit one row lower than first drawn: Q1's legs and IR1's short leg are
   on row 16, right above the 5 V bus, so keep those joints small. Both PC817s have pin 1 (the dot, A) at their bottom right,
   red on the drawing: turned half round from the way its print reads. (The drawings of the
   morning of 2026-12-03 had it at the top right, which is the part seen from below; the
   generator now refuses a mirrored optocoupler.) R1.2's wire to U1.A passes over U1.K on the
   back: insulated wire, as every wire here. The XIAO's header strips are 9 long, left long: their two spare sockets each sit
   on rows 7 and 8 and join nothing.
   **The jack (J1):** opening out past the left edge, lugs R (1, 0), S (0, 2), T (4, 1), as
   soldered on 2026-12-03 (columns 5 and 6 stay free beside the XIAO); his meter found all
   three joined where they should be, no shorts.
4. Lay the wires of the list on the back. Where a hole holds a lead and two wires, solder the
   wires to the lead rather than pushing all three through.
5. **Before plugging in, with the meter:** 5 V to ground not shorted; J1's T and R to S open,
   and none of T, R, S joined to the box's ground; D1, D2 and D10 each about 10 kohm to ground;
   D5 to ground open, closed while the button is pressed; J3's empty pin joined to nothing;
   on the diode test, the 5 V bus to J3's 5 V pin about 0.5 to 0.7 V, and open the other way
   round.
6. Copy the box firmware (0.3.0 or later) with `board.txt` set to `xiao-c3-carrier`. Its
   `hello` answers `outputs=bluetooth,cable,infrared`; `fire 1` fires the camera on the
   cable and through the light.

## Wire list, 4 x 6 cm board (the build)

Holes as (column, row): column 0 is the left edge, row 0 the top edge, as on the drawing.

| # | Net | From | To |
| --- | --- | --- | --- |
| 1 | SHUTTER_GPIO3 | XIAO.D1 (7,1) | R1.1 (4,3) |
| 2 | SHUTTER_GPIO3 | R1.1 (4,3) | R6.1 (4,4) |
| 3 | SHUTTER_LED | R1.2 (5,3) | U1.A (5,6) |
| 4 | FOCUS_GPIO4 | XIAO.D2 (7,2) | R2.1 (6,11) |
| 5 | FOCUS_GPIO4 | R2.1 (6,11) | R7.1 (6,13) |
| 6 | FOCUS_LED | R2.2 (6,9) | U2.A (5,9) |
| 7 | TIP_SHUTTER | U1.C (2,6) | J1.T (4,1) |
| 8 | RING_FOCUS | U2.C (2,9) | J1.R (1,0) |
| 9 | SLEEVE_COMMON | U1.E (2,5) | U2.E (2,8) |
| 10 | SLEEVE_COMMON | U2.E (2,8) | J1.S (0,2) |
| 11 | IR_GPIO5 | XIAO.D3 (7,3) | R3.1 (5,13) |
| 12 | IR_BASE | R3.2 (5,15) | Q1.B (3,16) |
| 13 | IR_BASE | Q1.B (3,16) | R4.1 (3,15) |
| 14 | IR_ANODE | R5.2 (1,15) | IR1.A (0,15) |
| 15 | IR_CATHODE | IR1.K (0,16) | Q1.C (4,16) |
| 16 | STATUS_GPIO6 | XIAO.D4 (7,4) | R9.1 (11,11) |
| 17 | STATUS_DATA | R9.2 (11,13) | J3.DI (10,16) |
| 18 | BUTTON_GPIO7 | XIAO.D5 (7,5) | SW1.1 (8,13) |
| 19 | SERVO_GPIO10 | XIAO.D10 (13,3) | R8.1 (10,8) |
| 20 | SERVO_GPIO10 | R8.1 (10,8) | J2.S (13,9) |
| 21 | 5V | XIAO.5V (13,0) | 5V bus (13,17) |
| 22 | 5V | R5.1 (1,13) | 5V bus (1,17) |
| 23 | 5V | J2.+ (13,10) | 5V bus (12,17) |
| 24 | 5V | C1.+ (8,9) | 5V bus (8,17) |
| 25 | 5V through DR1 1N4007 (band at J3.5V) | J3.5V (11,16) | 5V bus (11,17) |
| 26 | GND | XIAO.GND (13,1) | GND bus (13,19) |
| 27 | GND | U1.K (5,5) | GND bus (5,19) |
| 28 | GND | U2.K (5,8) | GND bus (6,19) |
| 29 | GND | Q1.E (2,16) | GND bus (2,19) |
| 30 | GND | R4.2 (3,13) | GND bus (3,19) |
| 31 | GND | R6.2 (2,4) | GND bus (1,19) |
| 32 | GND | R7.2 (6,15) | GND bus (7,19) |
| 33 | GND | R8.2 (10,10) | GND bus (10,19) |
| 34 | GND | SW1.2 (8,15) | GND bus (8,19) |
| 35 | GND | J2.- (13,11) | GND bus (12,19) |
| 36 | GND | C1.- (9,9) | GND bus (9,19) |
| 37 | GND | J3.GND (12,16) | GND bus (11,19) |

## Wire list, 26 x 18 board (the first layout)

Holes as (column, row), as on its drawing.

| # | Net | From | To |
| --- | --- | --- | --- |
| 1 | SHUTTER_GPIO3 | XIAO.D1 (10,1) | R6.1 (8,3) |
| 2 | SHUTTER_GPIO3 | R6.1 (8,3) | R1.1 (7,1) |
| 3 | SHUTTER_LED | R1.2 (7,2) | U1.A (5,2) |
| 4 | FOCUS_GPIO4 | XIAO.D2 (10,2) | R7.1 (8,8) |
| 5 | FOCUS_GPIO4 | R7.1 (8,8) | R2.1 (7,6) |
| 6 | FOCUS_LED | R2.2 (7,7) | U2.A (5,7) |
| 7 | TIP_SHUTTER | U1.C (2,2) | J1.T (0,2) |
| 8 | RING_FOCUS | U2.C (2,7) | J1.R (0,7) |
| 9 | SLEEVE_COMMON | U1.E (2,1) | U2.E (2,6) |
| 10 | SLEEVE_COMMON | U2.E (2,6) | J1.S (0,4) |
| 11 | IR_GPIO5 | XIAO.D3 (10,3) | R3.1 (7,11) |
| 12 | IR_BASE | R3.2 (7,12) | Q1.B (4,12) |
| 13 | IR_BASE | Q1.B (4,12) | R4.1 (4,10) |
| 14 | IR_ANODE | R5.2 (1,12) | IR1.A (0,10) |
| 15 | IR_CATHODE | IR1.K (1,10) | Q1.C (5,12) |
| 16 | STATUS_GPIO6 | XIAO.D4 (10,4) | R9.1 (15,9) |
| 17 | STATUS_DATA | R9.2 (15,10) | J3.DI (15,12) |
| 18 | BUTTON_GPIO7 | XIAO.D5 (10,5) | SW1.1 (12,9) |
| 19 | SERVO_GPIO10 | XIAO.D10 (16,3) | R8.1 (19,5) |
| 20 | SERVO_GPIO10 | R8.1 (19,5) | J2.S (22,3) |
| 21 | 5V | XIAO.5V (16,0) | 5V bus (16,15) |
| 22 | 5V | R5.1 (1,13) | 5V bus (1,15) |
| 23 | 5V | J2.+ (23,3) | 5V bus (23,15) |
| 24 | 5V | C1.+ (22,11) | 5V bus (22,15) |
| 25 | 5V | J3.5V (16,12) | 5V bus (17,15) |
| 26 | GND | XIAO.GND (16,1) | GND bus (16,17) |
| 27 | GND | U1.K (5,1) | GND bus (5,17) |
| 28 | GND | U2.K (5,6) | GND bus (6,17) |
| 29 | GND | Q1.E (3,12) | GND bus (3,17) |
| 30 | GND | R4.2 (3,10) | GND bus (4,17) |
| 31 | GND | R6.2 (8,4) | GND bus (8,17) |
| 32 | GND | R7.2 (8,9) | GND bus (9,17) |
| 33 | GND | R8.2 (19,6) | GND bus (19,17) |
| 34 | GND | SW1.2 (12,11) | GND bus (12,17) |
| 35 | GND | J2.- (24,3) | GND bus (24,17) |
| 36 | GND | C1.- (23,11) | GND bus (23,17) |
| 37 | GND | J3.GND (17,12) | GND bus (17,17) |

## The PCB (KiCad), version 1

**Built and tested (2026-12-18):** the first PCBWay board, with a 12-LED ring on J3 (LED1 empty)
and a four-leg button: the test button fired the shutter cable, the infrared light and the servo,
and the ring showed every state. The build steps are in GUIDE.md section 3.5. Not tested yet: a
PL9823-F5 in LED1.

`kicad/` holds the KiCad project of the same circuit as a printed board for PCBWay (sponsored,
2026-12-04): 2 layers, 40 x 60 mm like the perfboard, four M3 holes in the corners, through-hole
parts only, the XIAO on two 1 x 7 female headers. Made on 2026-12-04 by a generator (in
`notes/carrier/kicad/`, not committed) with KiCad 7's libraries; opened and finished in KiCad 10.

- **The schematic** is drawn from the same nets as the perfboard drawing; its exported netlist
  was checked against the perfboard generator's nets: all 18 the same, plus DR1 (RING_5V).
- **The board** has every part placed and its pads on their nets; **no tracks yet** (routed by
  hand in KiCad 10). The XIAO's USB end on the top edge, the jack and the infrared light pointing
  out past the left edge, the servo header out past the right edge, the ring's socket on the
  bottom edge. A box on User.Drawings marks where the PCBWay logo goes (imported in KiCad 10 from
  the SVG PCBWay sent, onto the front silkscreen).
- **The XIAO's 3D model is not in the repo:** download it from GrabCAD
  (https://grabcad.com/library/seeed-studio-xiao-esp32-c3-1, linked from Seeed's wiki) and save it
  as `kicad/LayerIntervalometer.3dshapes/Seeed Studio XIAO-ESP32-C3.step` (git-ignored). Without
  it the 3D view shows the board without the XIAO; the Gerbers do not use it.
- **Three footprints of our own** (`LayerIntervalometer.pretty`): the XIAO on its sockets (rows
  15.24 mm apart, as on the perfboard; one more hole at the far end of each row, joined to
  nothing, so 1 x 7 or 1 x 8 sockets fit: 7-position ones exist, e.g. Sullins PPTC071LFBN-RC); his 2.5 mm jack (`Jack_2.5mm_3Lug`, measured
  2026-12-04: 11.5 x 4.8 x 4 mm with a 1.5 mm round entrance; blade lugs about 1 x 0.15 mm in
  1.2 mm holes; S 3.2 mm from the entrance's front, 0.5 mm in from the side that is on the right
  seen from the front; R 2 mm further, 0.5 mm in from the other side; T out of the back, in the
  middle; on the perfboard its lugs were bent to fit the grid); a 6 x 6 mm button with four legs
  (6.5 x 4.5 mm, for the kits) or his two (5.08 mm), both fit (`SW_Tactile_6x6mm_2or4Leg`).
- Q1 uses the wide TO-92 footprint (legs 2.54 mm apart, as on the perfboard); resistors lie flat,
  7.62 mm between their pads.
- **His changes of 2026-12-04 evening:** the status light is a 5 mm addressable LED on the board
  (LED1, the PL9823-F5's pin order DIN, VDD, GND, DOUT, leads 1.27 mm apart: **check against the
  LED bought**, makers differ), with three plain holes beside it (J3: data, 5 V, ground) for a ring
  instead; both through DR1. The PCBWay logo turned 90 degrees clockwise along the right edge
  (about 15 x 4.1 mm). His signature along the bottom edge: "By Mauker, with" and a heart of bare
  GND copper (one pad, solder mask open, to be tinned; HRT1 in the schematic).
