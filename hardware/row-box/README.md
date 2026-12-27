# Row box: modular CNC enclosure

A CNC-cut MDF box for the ESP32 controller, a 4-channel relay board and four earthed 220V sockets. It is two boxes bolted side by side: a **core box** (ESP32, breadboard) and a **power box** (relays, 5V supply, sockets). A second power box can be bolted on later for 8 relays.

![The finished box](../../assets/hero.jpg)

> [!WARNING]
> This box switches 220V. Keep the plug out of the wall while you work inside, and have an electrician do or check the 220V wiring. Fit a 5A fuse, keep the total under 1000 W, and do not use heaters, irons or kettles on it.

**Status:** checked in 3D, not yet built. The socket holes follow the BTicino Magic size, so print the [A4 test page](cutting/a4-test-page.pdf) at 100% and check your real parts before paying for cutting.

## Contents

| Folder | What is in it |
| :--- | :--- |
| [`cutting/`](cutting) | DXF and SVG for the CNC shop (both open in CorelDRAW), a 1:1 drawing, and the A4 test page |
| [`wiring/`](wiring) | Nine wiring charts (SVG and PNG) and the script that draws them |
| [`models/`](models) | Blender file, STL of the wood, and a GLB with all parts and wires |
| [`images/`](images) | Numbered views, renders and earlier concepts |

## Shopping list

| Item | Qty |
| :--- | :--- |
| MDF 12 mm, 1200 x 684 mm area | 1 |
| Clear or colored acrylic 3 mm, 220 x 133 mm area | 1 |
| 3-module Magic box, frame and cover | 4 each |
| Schuko socket, 2 modules, earthed | 4 |
| Blank module, 1 module | 4 |
| 4-channel 5V relay board with JD-VCC jumper, 75 x 55 mm | 1 |
| ESP32, 38 pins, up to 55 x 28 mm | 1 |
| 4-channel level converter, 3.3V to 5V | 1 |
| Mean Well RS-15-5 supply, 5V 3A | 1 |
| Capacitor, 1000 µF, 10V or more | 1 |
| Panel fuse holder (12.5 mm hole) and 5A fuse | 1 |
| PG11 cable gland (19 mm hole) | 1 |
| Lever connector, 5-way | 5 |
| 3-core 1.5 mm² cable with earthed plug | 1 |
| 1.5 mm² wire in brown, blue and green/yellow | as needed |
| 8-wire link cable with plug | 1 |
| Screws 3.5 x 30 mm, M4 screws and nuts, M6 x 40 mm bolts, 8 mm spacers, cable ties, rubber feet | as needed |

## Numbered parts

![Numbered parts](images/numbered-parts.jpg)

| No. | Part | Qty | Size (mm) | Box |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Bottom | 1 | 200 x 200 | Core |
| 2 | Front | 1 | 200 x 136 | Core |
| 3 | Back | 1 | 200 x 136 | Core |
| 4 | Side | 2 | 176 x 136 | Core |
| 5 | Lift-out plate | 1 | 170 x 151 | Core |
| 6 | Lid | 1 | 200 x 200 | Core |
| 7 | Bottom | 1 | 384 x 200 | Power |
| 8 | Front, 4 socket holes | 1 | 384 x 136 | Power |
| 9 | Back, fuse and cable holes | 1 | 384 x 136 | Power |
| 10 | Side with cable slot | 1 | 176 x 136 | Power |
| 11 | Plain side | 1 | 176 x 136 | Power |
| 12 | Lift-out plate | 1 | 354 x 88 | Power |
| 13 | Lid | 1 | 384 x 200 | Power |
| 14 | Plate rail | 4 | 88 x 20 | 2 in each |
| 15 | Lid block | 8 | 30 x 30 | 4 in each |
| 16 | Long divider, 3 mm acrylic | 1 | 118 x 109 | Power |
| 17 | Short divider, 3 mm acrylic | 1 | 51 x 109 | Power |

**For the CNC shop:** red is cut through, blue is drilled through, green is a 7 mm deep pocket. Scale is 1:1 in millimetres, for a 6 mm bit. Total cut length is about 19.3 m, with 83 drilled holes.

## Build the box

Dry-fit everything before gluing. Drill 2.5 mm pilot holes into the MDF edges so they do not split.

### Core box

![Core box, exploded](images/core-exploded.jpg)

1. Fix two rails (14) on the bottom (1), front to back. Leave 2 mm to each side wall and 36 mm to the back wall.
2. Stand the front (2), back (3) and two sides (4) on the bottom. The slots face up, and the slots in 4 sit nearer the back.
3. Glue the joints and screw up through the bottom.
4. Glue four lid blocks (15) inside the top corners, level with the top edge, with an M4 nut under each hole.
5. Rest the plate (5) on the rails and mark its two screw holes.

### Power box

![Power box, exploded](images/power-exploded.jpg)

1. Fix two rails (14) on the bottom (7). Leave 10 mm to each side wall and 32 mm to the back wall.
2. As you face the sockets, side 10 goes on the left and side 11 on the right.
3. Fit the back (9) with its two round pockets facing inside.
4. Glue, screw, and add four lid blocks (15).
5. Slide the four Magic boxes upright into the front (8), level with the wood, and screw them through their sides.
6. Fit the cable gland and fuse holder.

### Paint and join

1. Seal the MDF edges with thinned wood glue, sand, then paint.
2. Bolt side 4 to side 10 with two M6 bolts.
3. Cover the unused slot and holes on the far side of the core box.
4. Glue plastic insect mesh behind the air slots and add rubber feet.

## Wiring

### 1. Everything together
![Overview](wiring/1-overview.png)

### 2. 220V
L is live, N is neutral, E is earth. Only live passes through the fuse and relays. N and E use two connectors each, because each has 6 wires plus a joining wire.

![220V wiring](wiring/2-220v.png)

### 3. One relay and one socket
![One relay](wiring/3-one-relay.png)

### 4. Low-voltage power
Remove the yellow JD-VCC jumper. The two 5V sources share GND only. The 1000 µF capacitor's striped side goes to GND.

![Low-voltage power](wiring/4-low-voltage-power.png)

### 5. Relay signals
All the low-voltage wires in one picture are in [chart 9](wiring/9-low-voltage-complete.png).

![Relay signals](wiring/5-relay-signals.png)

### 6. Link cable
![Link cable](wiring/6-link-cable.png)

### 7. IR modules
Both modules stay outside the box. Their cables leave through the small slot in the core back (3).

![IR modules](wiring/7-ir.png)

### Inside, wired
![Inside view](images/inside-wired.jpg)

## Test before closing

1. With the plug out, check that no bare copper shows and every wire holds when pulled gently.
2. With a multimeter on continuity, L, N and E at the plug must not beep with each other.
3. For this test only, disconnect the 5V supply's two output wires and feed JD-VCC and GND from a 5V 2A phone charger.
4. Connect USB and switch on all four relays. You should hear four clicks.
5. Switch everything off, remove the charger and reconnect the 5V supply.
6. After the electrician's check, close the lids, plug in 220V, and try one lamp in each socket.

If a relay's red light turns on without a click, its coil is not getting enough 5V. Check chart 4.

## Add 4 more relays

1. Cut parts 7 to 13, 16 and 17 again, plus two of 14 and four of 15.
2. Build a mirror image: side 10 on the right and plate 12 turned over.
3. Bolt it to the left of the core box.
4. Add its own relay board, level converter, 5V supply, fuse and plug.
5. Add GPIO 18, 19, 21 and 22 to the firmware, proxy and dashboard.

![Four more relays](wiring/8-four-more-relays.png)

## Earlier concepts

Not built, kept for reference in [`images/concepts/`](images/concepts): a stackable 3D-printed tower, a mini rack, and the three CNC ideas this design came from. The Blender file still has all of them as separate scenes.
