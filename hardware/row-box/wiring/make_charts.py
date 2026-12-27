"""Draws every wiring chart for the Row box as SVG + PNG.  pip install cairosvg && python make_charts.py"""
import cairosvg, os
OUT = os.path.dirname(os.path.abspath(__file__))
L, N, E = '#8a4b14', '#1f5fd0', '#2e8b3a'
V5, V3, GND, COIL = '#d02020', '#8a35b5', '#222222', '#e07800'
SIG = ['#c79a00', '#0f8f8f', '#c2347f', '#5a6b7b']


class Chart:
    def __init__(s, title, w=1470, h=730):
        s.w, s.h, s.back, s.front = w, h, [], []
        s.text(30, 50, title, 30, bold=True)

    def text(s, x, y, t, size=16, color='#111', anchor='start', bold=False):
        t = t.replace('&', '&amp;').replace('<', '&lt;')
        s.front.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}"'
                       f'{" font-weight=" + chr(34) + "bold" + chr(34) if bold else ""}>{t}</text>')

    def box(s, x, y, w, h, title, sub='', fill='#fff', stroke='#333', ty=None):
        s.back.append(('box', f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>'))
        cy = ty if ty else y + h / 2 + (-4 if sub else 7)
        s.text(x + w / 2, cy, title, 21, anchor='middle', bold=True)
        if sub:
            s.text(x + w / 2, cy + 24, sub, 16, '#444', 'middle')

    def wire(s, color, *p, dash=False):
        s.back.append(('wire', f'<polyline points="{" ".join(f"{a},{b}" for a, b in p)}" fill="none" stroke="{color}" '
                       f'stroke-width="5" stroke-linejoin="round"{" stroke-dasharray=" + chr(34) + "12 8" + chr(34) if dash else ""}/>'))

    def dot(s, color, x, y):
        s.back.append(('wire', f'<circle cx="{x}" cy="{y}" r="7" fill="{color}"/>'))

    def drop(s, color, x, y0, y1):
        s.wire(color, (x, y0), (x, y1)); s.dot(color, x, y0)

    def legend(s, items, note='A dot = joined. Lines that cross without a dot do not touch.'):
        x, y = 30, s.h - 30
        for c, t in items:
            s.back.append(('wire', f'<line x1="{x}" y1="{y}" x2="{x+42}" y2="{y}" stroke="{c}" stroke-width="6"/>'))
            s.text(x + 52, y + 7, t, 18); x += 82 + 10.5 * len(t)
        if note:
            s.text(s.w - 30, y + 7, note, 16, '#444', 'end')

    def save(s, name):
        body = ''.join(v for k, v in s.back if k == 'wire') + ''.join(v for k, v in s.back if k == 'box') + ''.join(s.front)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{s.w}" height="{s.h}" viewBox="0 0 {s.w} {s.h}" '
               f'font-family="DejaVu Sans, Arial, sans-serif"><rect width="{s.w}" height="{s.h}" fill="#fff"/>{body}</svg>')
        open(os.path.join(OUT, name + '.svg'), 'w', encoding='utf-8').write(svg)
        cairosvg.svg2png(bytestring=svg.encode(), write_to=os.path.join(OUT, name + '.png'), scale=1.2)


LOADS = ['Main light', 'Fairy light', 'Fan', 'Backlight']

# 1 ---------------------------------------------------------------- overview
c = Chart('1. Everything together')
c.wire(GND, (190, 170), (300, 170)); c.text(245, 158, 'USB', 16, '#444', 'middle')
c.wire(SIG[0], (490, 170), (600, 170)); c.text(545, 158, 'link', 16, '#444', 'middle')
c.wire(SIG[0], (790, 170), (900, 170)); c.text(845, 158, 'IN1-4', 16, '#444', 'middle')
c.wire(L, (1090, 170), (1220, 170)); c.text(1155, 158, 'NO x4', 16, '#444', 'middle')
c.wire(SIG[2], (350, 225), (350, 300), (120, 300), (120, 350)); c.wire(SIG[1], (440, 225), (440, 350))
c.text(130, 292, 'GPIO 27', 16, '#444'); c.text(450, 292, 'GPIO 23', 16, '#444')
c.wire(COIL, (695, 350), (695, 300), (940, 300), (940, 225)); c.text(705, 292, '5V for the relay coils', 16, '#444')
c.wire(L, (190, 570), (300, 570)); c.wire(L, (490, 570), (600, 570)); c.wire(N, (190, 632), (600, 632)); c.wire(E, (190, 650), (600, 650)); c.wire(L, (790, 590), (1045, 590), (1045, 225))
c.text(1055, 480, 'Live to COM', 16, '#444')
c.wire(L, (670, 535), (670, 460)); c.wire(N, (695, 535), (695, 460)); c.wire(E, (720, 535), (720, 460))
c.wire(N, (790, 610), (1300, 610), (1300, 225)); c.wire(E, (790, 630), (1350, 630), (1350, 225)); c.text(1130, 655, 'Neutral and earth go straight to the sockets', 16, '#444', 'middle')
c.box(30, 115, 160, 110, 'Linux server', 'runs the proxy'); c.box(300, 115, 190, 110, 'ESP32', 'core box', '#e9f5ea', E)
c.box(600, 115, 190, 110, 'Level converter', '3.3V to 5V'); c.box(900, 115, 190, 110, '4 relays', 'power box', '#dbe6ff', '#1c3f94')
c.box(1220, 115, 220, 110, '4 sockets', 'lights and fan')
c.box(30, 350, 180, 110, 'AC IR', 'points at the AC'); c.box(350, 350, 180, 110, 'LED strip IR', 'beside the strip'); c.box(600, 350, 190, 110, '5V supply', 'RS-15-5', '#eee')
c.box(30, 530, 160, 135, '220V plug', 'earthed', '#f3f3f3'); c.box(300, 530, 190, 80, 'Fuse', '5A', '#fff6d6'); c.box(600, 530, 190, 135, 'L, N, E', 'lever connectors')
c.legend([(L, 'Live'), (N, 'Neutral'), (E, 'Earth'), (COIL, 'Coil 5V'), (SIG[0], 'Signals')], 'Overview only. Exact pins are in charts 2 to 8.')
c.save('1-overview')

# 2 ---------------------------------------------------------------- 220V
c = Chart('2. 220V: only live goes through the relays'); X = [640, 850, 1060, 1270]
c.wire(L, (170, 150), (1290, 150)); c.wire(N, (170, 390), (1360, 390)); c.wire(E, (170, 490), (1390, 490))
for i, x in enumerate(X):
    c.drop(L, x+20, 150, 200); c.wire(L, (x+60, 290), (x+60, 560)); c.drop(N, x+90, 390, 560); c.drop(E, x+120, 490, 560)
    c.box(x, 200, 150, 90, f'Relay {i+1}', 'switches L only', '#dbe6ff', '#1c3f94'); c.box(x, 560, 150, 90, f'Socket {i+1}', LOADS[i])
    c.text(x+12, 193, 'COM', 15, '#444', 'end'); c.text(x+52, 312, 'NO', 15, '#444', 'end')
c.wire(L, (440, 185), (440, 215), (330, 215), (330, 560)); c.wire(N, (440, 425), (440, 440), (370, 440), (370, 560)); c.wire(E, (440, 520), (440, 542), (410, 542), (410, 560))
c.box(30, 110, 140, 420, '220V plug', '', '#f3f3f3', ty=290)
for y, k, t in ((150, L, 'L'), (390, N, 'N'), (490, E, 'E')): c.text(150, y+7, t, 22, k, 'middle', True)
c.box(230, 120, 110, 60, 'Fuse 5A', '', '#fff6d6'); c.box(400, 115, 80, 70, 'L', '', '#f6e6d8', L); c.box(400, 355, 80, 70, 'N N', '', '#dfe9fb', N); c.box(400, 455, 80, 70, 'E E', '', '#dff2e2', E)
c.box(290, 560, 150, 90, '5V supply', 'RS-15-5', '#eee')
c.legend([(L, 'Live (L)'), (N, 'Neutral (N)'), (E, 'Earth (E)')]); c.save('2-220v')

# 3 ---------------------------------------------------------------- one relay close up
c = Chart('3. One relay and one socket, close up'); c.wire(L, (230, 270), (560, 270)); c.wire(L, (860, 200), (1130, 200))
c.wire(N, (230, 430), (1130, 430)); c.wire(E, (230, 530), (1130, 530))
c.text(395, 258, 'Live comes in', 16, '#444', 'middle'); c.text(995, 188, 'Live goes out when ON', 16, '#444', 'middle')
c.text(700, 418, 'Neutral never touches the relay', 16, '#444', 'middle'); c.text(700, 518, 'Earth never touches the relay', 16, '#444', 'middle')
c.box(560, 130, 300, 230, 'Relay screws', '', '#dbe6ff', '#1c3f94', ty=165)
c.text(575, 277, 'COM', 20, L, bold=True); c.text(845, 207, 'NO', 20, L, 'end', True); c.text(845, 327, 'NC', 20, '#777', 'end', True); c.text(875, 327, 'leave empty', 18, '#777')
c.box(50, 235, 180, 70, 'L connector', '', '#f6e6d8', L); c.box(50, 395, 180, 70, 'N connector', '', '#dfe9fb', N); c.box(50, 495, 180, 70, 'E connector', '', '#dff2e2', E)
c.box(1130, 130, 290, 460, 'Socket', '', ty=360); c.text(1145, 207, 'L', 22, L, bold=True); c.text(1145, 437, 'N', 22, N, bold=True); c.text(1145, 537, 'E', 22, E, bold=True)
c.text(30, 645, 'Repeat for all 4. With the power out, a multimeter beeps between COM and NC, and stays silent between COM and NO.', 18, '#444')
c.legend([(L, 'Live (L)'), (N, 'Neutral (N)'), (E, 'Earth (E)')], ''); c.save('3-one-relay')

# 4 ---------------------------------------------------------------- low-voltage power
c = Chart('4. Low-voltage power: two separate 5V sources')
c.wire(V5, (210, 140), (960, 140)); c.wire(V3, (210, 210), (620, 210)); c.wire(GND, (210, 280), (1320, 280)); c.wire(COIL, (210, 410), (1260, 410))
c.wire(GND, (210, 480), (330, 480), (330, 280)); c.dot(GND, 330, 280)
c.drop(V5, 560, 140, 540); c.drop(V3, 620, 210, 540); c.drop(GND, 680, 280, 540)
c.drop(V5, 960, 140, 540); c.drop(GND, 1030, 280, 540); c.drop(COIL, 1100, 410, 540)
c.drop(COIL, 1260, 410, 540); c.drop(GND, 1320, 280, 540)
c.box(30, 100, 180, 220, 'ESP32', 'USB power', '#e9f5ea', E, ty=205); c.box(30, 370, 180, 150, '5V supply', 'RS-15-5', '#eee', ty=430)
for y, k, t in ((140, V5, '5V'), (210, V3, '3.3V'), (280, GND, 'GND'), (410, COIL, '+V'), (480, GND, '-V')): c.text(225, y-10, t, 18, k, bold=True)
c.box(510, 540, 220, 110, 'Level converter', '', ty=620); c.box(910, 540, 250, 110, 'Relay board', '', '#dbe6ff', '#1c3f94', ty=620); c.box(1210, 540, 170, 110, '1000 µF', '', ty=620)
for x, k, t in ((560, V5, 'HV'), (620, V3, 'LV'), (680, GND, 'GND'), (960, V5, 'VCC'), (1030, GND, 'GND'), (1100, COIL, 'JD-VCC'), (1260, COIL, '+'), (1320, GND, '-')): c.text(x, 568, t, 17, k, 'middle', True)
c.text(1200, 120, 'Remove the yellow jumper first.', 20, V5, 'middle', True); c.text(1200, 150, 'Never join red and orange.', 20, V5, 'middle', True)
c.legend([(V5, 'ESP32 5V'), (V3, '3.3V'), (GND, 'GND'), (COIL, 'Supply 5V')]); c.save('4-low-voltage-power')


# 5 + 8 ------------------------------------------------------------ relay signals
def signals(title, pins, first, loads, name, note):
    c = Chart(title); Y = [180, 290, 400, 510]
    for i, y in enumerate(Y):
        c.wire(SIG[i], (250, y), (480, y)); c.wire(SIG[i], (720, y), (930, y)); c.wire(L, (1130, y), (1230, y))
    c.box(40, 105, 210, 465, 'ESP32', '', '#e9f5ea', E, ty=137); c.box(480, 105, 240, 465, 'Level converter', '', ty=137)
    c.box(930, 105, 200, 465, 'Relay board', '', '#dbe6ff', '#1c3f94', ty=137)
    for i, y in enumerate(Y):
        yy = y + 7
        c.text(235, yy, f'GPIO {pins[i]}', 19, SIG[i], 'end', True); c.text(495, yy, f'LV{i+1}', 19, SIG[i], bold=True); c.text(705, yy, f'HV{i+1}', 19, SIG[i], 'end', True)
        c.text(945, yy, f'IN{i+1}', 19, SIG[i], bold=True); c.box(1230, y-38, 210, 76, f'Socket {first+i}', loads[i])
    c.text(30, 625, note, 18, '#444'); c.legend([(SIG[0], 'Signals'), (L, 'Live, 220V side')], 'Power wires are in chart 4.'); c.save(name)


signals('5. Relay signals: one wire per relay', [25, 26, 33, 32], 1, LOADS, '5-relay-signals', 'Pin order is 25, 26, 33, 32. The last two are easy to swap by mistake.')

# 6 ---------------------------------------------------------------- link cable
c = Chart('6. Link cable: core box to power box')
R = [('5V', V5, 'Converter HV and relay VCC'), ('GND', GND, 'Converter GND and relay GND'), ('3.3V', V3, 'Converter LV'), ('GPIO 25', SIG[0], 'Converter LV1'), ('GPIO 26', SIG[1], 'Converter LV2'),
     ('GPIO 33', SIG[2], 'Converter LV3'), ('GPIO 32', SIG[3], 'Converter LV4'), ('Not used', '#aaaaaa', 'Spare')]
for i, (a, k, b) in enumerate(R):
    y = 175 + i * 55; c.wire(k, (330, y), (900, y), dash=i == 7)
c.box(40, 95, 290, 520, 'ESP32, core box', '', '#e9f5ea', E, ty=130); c.box(900, 95, 530, 520, 'Power box', '', '#dbe6ff', '#1c3f94', ty=130)
for i, (a, k, b) in enumerate(R):
    y = 182 + i * 55; c.text(315, y, a, 19, k if i < 7 else '#777', 'end', True); c.text(915, y, b, 19, '#111' if i < 7 else '#777'); c.text(615, y - 15, f'wire {i+1}', 15, '#444', 'middle')
c.text(30, 655, 'Use an 8-wire plug, and mark wire 1 on both ends. The 5V supply is not in this cable: it stays inside the power box.', 18, '#444')
c.legend([], ''); c.save('6-link-cable')

# 7 ---------------------------------------------------------------- IR
c = Chart('7. The two IR modules')
P = '#d02020'; c.wire(SIG[2], (230, 160), (590, 160), (590, 480)); c.wire(SIG[1], (230, 230), (1080, 230), (1080, 480)); c.wire(P, (230, 310), (1160, 310)); c.wire(GND, (230, 390), (1240, 390))
c.drop(P, 670, 310, 480); c.drop(GND, 750, 390, 480); c.drop(P, 1160, 310, 480); c.drop(GND, 1240, 390, 480)
c.box(30, 110, 200, 330, 'ESP32', '', '#e9f5ea', E, ty=280)
for y, k, t in ((160, SIG[2], 'GPIO 27'), (230, SIG[1], 'GPIO 23'), (310, P, 'Power'), (390, GND, 'GND')): c.text(245, y-10, t, 18, k, bold=True)
c.box(540, 480, 260, 130, 'AC module', 'points at the AC', ty=555); c.box(1030, 480, 260, 130, 'LED strip module', 'beside the strip', ty=555)
for x, k, t in ((590, SIG[2], 'signal'), (670, P, '+'), (750, GND, '-'), (1080, SIG[1], 'signal'), (1160, P, '+'), (1240, GND, '-')): c.text(x, 508, t, 17, k, 'middle', True)
c.text(30, 650, 'Power: use the same ESP32 pin your modules use today. Pin order differs between modules, so follow the letters printed on yours.', 18, '#444')
c.legend([(SIG[2], 'AC signal'), (SIG[1], 'LED signal'), (P, 'Power'), (GND, 'GND')]); c.save('7-ir')

signals('8. Later: 4 more relays', [18, 19, 21, 22], 5, ['new'] * 4, '8-four-more-relays', 'Second converter, relay board, 5V supply, fuse and plug. Update the firmware, proxy and dashboard first.')

# 9 ---------------------------------------------------------------- complete low-voltage schematic (also /wiring_diagram.jpg)
c = Chart('ESP32, level converter, relay board and IR: complete low-voltage wiring', h=930); Y = [170, 220, 270, 320]
for i, y in enumerate(Y):
    c.wire(SIG[i], (250, y), (520, y)); c.wire(SIG[i], (760, y), (1000, y))
c.wire(V3, (250, 400), (520, 400))
c.wire(V5, (250, 450), (450, 450), (450, 600), (880, 600), (880, 400)); c.wire(V5, (760, 400), (1000, 400)); c.dot(V5, 880, 400)
c.wire(GND, (250, 500), (400, 500), (400, 650), (1340, 650), (1340, 720))
for x in (640, 1060): c.wire(GND, (x, 650), (x, 540)); c.dot(GND, x, 650)
c.wire(COIL, (1250, 720), (1250, 540)); c.wire(SIG[2], (250, 720), (520, 720)); c.wire(SIG[1], (250, 805), (520, 805))
c.box(40, 95, 210, 755, 'ESP32', '', '#e9f5ea', E, ty=130); c.box(520, 95, 240, 445, 'Level converter', '', ty=130)
c.box(1000, 95, 430, 445, '4-channel relay board', '', '#dbe6ff', '#1c3f94', ty=130)
c.box(520, 685, 330, 70, 'AC IR module, signal'); c.box(520, 770, 330, 70, 'LED strip IR module, signal'); c.box(1170, 720, 260, 110, '5V 3A supply', '', '#eee', ty=790)
for y, k, t in [(Y[i], SIG[i], f'GPIO {p}') for i, p in enumerate((25, 26, 33, 32))] + [(400, V3, '3.3V'), (450, V5, '5V'), (500, GND, 'GND'), (720, SIG[2], 'GPIO 27'), (805, SIG[1], 'GPIO 23')]:
    c.text(235, y+7, t, 19, k, 'end', True)
for i, y in enumerate(Y):
    c.text(535, y+7, f'LV{i+1}', 19, SIG[i], bold=True); c.text(745, y+7, f'HV{i+1}', 19, SIG[i], 'end', True); c.text(1015, y+7, f'IN{i+1}', 19, SIG[i], bold=True); c.text(1415, y+7, LOADS[i], 18, '#444', 'end')
c.text(535, 407, 'LV', 19, V3, bold=True); c.text(745, 407, 'HV', 19, V5, 'end', True); c.text(1015, 407, 'VCC', 19, V5, bold=True)
c.text(640, 528, 'GND', 18, GND, 'middle', True); c.text(1060, 528, 'GND', 18, GND, 'middle', True); c.text(1250, 528, 'JD-VCC', 18, COIL, 'middle', True)
c.text(1250, 748, '+V', 18, COIL, 'middle', True); c.text(1340, 748, '-V', 18, GND, 'middle', True)
c.text(1415, 455, 'Yellow jumper removed', 17, V5, 'end', True); c.text(870, 727, '+ and - also go to the', 16, '#444'); c.text(870, 750, 'ESP32: see chart 7', 16, '#444')
c.legend([(V5, 'ESP32 5V'), (V3, '3.3V'), (GND, 'GND'), (COIL, 'Supply 5V')]); c.save('9-low-voltage-complete')
