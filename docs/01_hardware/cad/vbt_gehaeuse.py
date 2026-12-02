"""
VBT Tracker, Gehaeuse-Entwurf v0.7 (parametrisch, CadQuery)
Stand 02.12.2026, Hardware-Agent. ENTWURF, nicht gedruckt, nicht getestet.

Koordinaten wie in docs/shared/schnittstellen.md (H3):
  X = lange Kante (parallel zur Stangenachse), Y = Breite, Z = weg von der Stange.
  z = 0 ist die Auflageflaeche (Magnetseite) des Gehaeuses.

Aufruf:  python3 vbt_gehaeuse.py   -> schreibt nach ./out
[B] = belegt, [A] = Annahme. Alle [A]-Masse vor dem Druck am echten Bauteil messen.

Aenderungen v0.2 gegenueber v0.1:
  - Board nach Seeed-KiCad-Datei "XIAO nRF52840 v1.3" (Umriss, Lage von USB, LED, Reset,
    Antenne, IMU, Akku-Pads, D1). Quelle: github.com/Seeed-Studio/OPL_Kicad_Library
  - Schalter nach Typ SS-12D00-G3, dadurch Gehaeuse 1 mm schmaler (30 statt 31 mm)
  - Magnete und Litzen weg von der Antenne, Litzen direkt vom Akku zu den Pads
  - Adapter mit Taschen (rund halb so schwer) und Fuehrung fuer ein Klettband
  - Deckel: LED-Fenster an der echten LED-Lage, Loch fuer den Reset-Taster, Halter fuer den Schalter

Aenderungen v0.3 gegenueber v0.2:
  - Taster liegt unter dem Deckel und wird von oben ueber eine Federzunge gedrueckt
    (Druck geht auf die Stange statt quer dazu). Standardtaster 6 x 6 x 4.3 mm.
  - TPU-Band reicht ueber die Deckelfuge (Staubschutz), keine Oeffnung mehr fuer den Taster in der Wand
  - Fasen an Bodenkante und Deckelkante
  - Neues Druckteil: Kalibrierhalter mit 6 Auflageflaechen fuer die 6-Lagen-Kalibrierung

Aenderungen v0.4 gegenueber v0.3:
  - Magnete nach Bestellung von Juan: RS PRO Neodym-Scheibe 8 x 4 mm statt 12 x 3 mm.
    Je 3 Stueck in Gehaeuse und Adapter (auf der Mittellinie), 2 im Kalibrierhalter.
  - Boden dadurch 1 mm dicker, Gehaeusehoehe 13.2 statt 12.2 mm. Innenraum unveraendert.
  - Adapter 1 mm hoeher, damit die Flanken des Prismas gleich lang bleiben.

Aenderungen v0.5 gegenueber v0.4:
  - Magnete neu verteilt: 3 auf der Mittellinie (halten an der Stange) und 1 am Board-Ende
    (gegen Abkippen). Je 4 in Gehaeuse und Adapter, 2 im Kalibrierhalter.
    Sperrzonen: Chip-Antenne und Spule des Spannungswandlers auf dem Board.
  - Litzenschacht zwischen Akku und Board von 3.9 auf 6.3 mm verbreitert.
  - Litzenfuehrung als Linienzuege im Modell (nur Darstellung), Teile-Infos fuer die 3D-Ansicht.

Aenderungen v0.6 gegenueber v0.5 (Vorgabe Juan):
  - Adapter: 4 Magnete in den Schraegen des Prismas, senkrecht zur Flanke, direkt an der Stange.
    Sie werden nach dem Druck von oben in Schlitze gelegt und geklebt, keine Druckpause.
  - Gehaeuse und Adapter: 3 Magnetpaare im Dreieck an den Seiten statt einer Reihe in der Mitte.
  - Kalibrierhalter ohne Magnete (alle 10 sind verplant), dafuer mit engerem Sitz.

Aenderungen v0.7 gegenueber v0.6 (Rueckmeldung Juan: TPU-Band rutscht nach unten weg):
  - Band liegt in einer Nut 0.4 mm tief. Unten haelt der Fuss des Unterteils, oben die Kante des Deckels.
    Montage: Band von oben auf das Unterteil schieben, dann Deckel aufsetzen. Das Band ist danach gefangen.
"""
import json, math, os
import cadquery as cq

VERSION = "0.7"

# ---------------------------------------------------------------- Parameter
L, W, H = 53.0, 30.0, 13.2        # Aussenmasse Gehaeuse ohne TPU-Band
WALL = 1.6                        # Wandstaerke
LID_T = 1.2                       # Deckelplatte
R_OUT = 2.5                       # Aussenradius vertikale Kanten
SKIN, MAG_POCKET, COVER = 0.6, 4.2, 0.6
FLOOR_T = SKIN + MAG_POCKET + COVER          # 5.4, Innenboden
MAG_D, MAG_H = 8.0, 4.0           # RS PRO Neodym-Scheibe 8 x 4 mm, 1.49 kg (Haendlerangabe) [B]
MAG_FIT = 0.3                     # Durchmesserzugabe Tasche
MAG_POS = ((6.0, 5.5), (6.0, 24.5),      # Dreieck: zwei Ecken am Akku-Ende
           (39.6, 23.8))                 # und die Ecke bei USB-C, weg von Antenne und Spule des Boards
FLANK_X = (16.0, 30.0)                   # Magnete in den Schraegen des Adapters, je Flanke bei diesen X
FLANK_S = 4.5                            # Mitte des Magnets, gemessen entlang der Flanke ab der Mittelflaeche
FLANK_SKIN = 0.5                         # Kunststoff zwischen Magnet und Stange (senkrecht zur Flanke)
YC = W / 2

# Bauteile
BAT = (30.0, 20.0, 5.0)           # LP502030 [B]
BRD = (17.78, 20.955, 1.2)        # XIAO: Umriss aus KiCad [B], Dicke 1.2 (Messung Dritter) [A]
BRD_TOP = 3.3                     # USB-C ueber Leiterplatte, Gesamtdicke 4.5 (Messung Dritter) [A]
USB_W, USB_OVER = 8.94, 1.5       # USB-C Buchse, Ueberstand ueber die Kante [A]
SW = (8.8, 4.2, 3.9)              # SS-12D00-G3 liegend: Laenge, Koerperhoehe, Breite (Haendlerangaben) [B/A]
SW_LEVER = 3.0                    # Hebel G3 = 3 mm [B]
BTN = (6.0, 6.0, 3.5)             # Taster 6x6 liegend, Koerper 3.5 hoch [A]
BTN_ACT = 0.8                     # Stoessel ueber Koerper (Bauhoehe 4.3 mm, Standardtyp) [A]

# Lagen auf dem Board aus der KiCad-Datei, relativ zur Board-Ecke (rx entlang Gehaeuse-X, ry entlang Gehaeuse-Y) [B]
K_USB_RX = 8.89
K_ANT = (7.09, 1.07)              # Chip-Antenne 3.2 x 1.6, am Ende gegenueber USB
K_IMU = (4.32, 12.07)             # LSM6DS3TR-C, 3.0 (X) x 2.5 (Y)
K_MCU = (9.53, 8.26)              # nRF52840
K_LED_RGB, K_LED_CHG = (14.61, 18.16), (14.61, 20.32)
K_RESET = (3.18, 19.05)
K_BAT_PLUS, K_BAT_GND = (4.44, 10.80), (4.44, 12.70)     # Pads auf der Unterseite
K_D1 = (0.6, 15.56)               # Randpad D1 (P0.03) fuer den Taster
K_IND = (14.29, 10.5)             # Spule 10 uH des Spannungswandlers

# abgeleitete Lage
XI0, XI1, YI0, YI1 = WALL, L - WALL, WALL, W - WALL      # Innenraum
BAT_X0, BAT_Y0 = XI0 + 0.35, YI1 - 0.25 - BAT[1]
DIV_X0, DIV_X1 = XI0 + BAT[0] + 0.7, XI0 + BAT[0] + 1.5  # Trennsteg Akku/Board
RIB_Y0, RIB_Y1 = YI1 - 20.5 - 0.8, YI1 - 20.5            # Steg Akku/Bedienstreifen
BRD_X0, BRD_Y0 = DIV_X1 + 0.25, YI1 - 0.2 - BRD[1]
BRD_Z0 = FLOOR_T + 1.6                                   # Platz fuer Loetstellen und Litzen
PCB_TOP = BRD_Z0 + BRD[2]
BRD_XC = BRD_X0 + K_USB_RX
USB_ZC = PCB_TOP + BRD_TOP / 2
Z_LID = H - LID_T                                        # Unterkante Deckelplatte
LIP_Z = Z_LID - 1.2                                      # Unterkante Deckelrand
SCREWS = ((4.3, 4.3), (48.7, 4.3))                       # M2 x 6
SW_X0, BTN_X0 = 8.0, 26.0
SW_ZC = FLOOR_T + SW[2] / 2
BTN_Y0, BTN_Z0 = YI0 - 0.35, FLOOR_T + 1.5              # Taster 0.35 in die Wand eingelassen, auf Auflagen
TNG_X0 = 18.0                                            # Wurzel der Federzunge im Deckel
NOTCH_Y = (BRD_Y0 + 8.6, BRD_Y0 + 14.9)                  # Litzenschacht zu den Akku-Pads, 6.3 mm breit

# TPU-Band und Hantel-Adapter
BAND_T, BAND_REC = 1.2, 0.4                               # Banddicke, Tiefe der Nut in Unterteil und Deckel
BAND_Z0, BAND_Z1 = 1.5, H - LID_T + 0.6                  # Nut von Fuss bis Deckelkante, reicht ueber die Fuge
BAND_OUT = BAND_T - BAND_REC                              # Ueberstand des Bands ueber die Gehaeusewand
RIM_T, RIM_H, RIM_GAP = 1.2, 1.2, 0.2
AD_TC = 0.6 + MAG_POCKET + 0.4            # Dicke Adapter in der Mitte (Haut, Tasche, Deckschicht)
AD_H = 13.0                        # Hoehe Adapter ohne Rand
BAR_D = 29.0                       # Auslegung fuer 29 mm, passt auch fuer 28 mm
BAR_GAP = 0.35                     # Luft Stange zu Flaeche bei 29 mm
V_FLAT = (BAR_D / 2) * (math.sqrt(2) - 1) - BAR_GAP      # halbe Breite der Flaeche, 90-Grad-Prisma
V_END = V_FLAT + (AD_H - AD_TC)    # Ende der Flanke, danach Standflaeche
AD_WALL, AD_FLANK_T = 1.8, 2.0     # Aussenwand und Flankendicke (senkrecht gemessen) der Taschen
STRAP_W = 21.0                     # Fuehrung fuer Klettband 20 mm
JIG_WALL, JIG_GAP, JIG_FLOOR = 2.0, 0.15, 2.0              # Kalibrierhalter, ohne Magnete, Sitz ueber das TPU-Band


# ---------------------------------------------------------------- Helfer
def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def rbox(x0, x1, y0, y1, z0, z1, r):
    return box(x0, x1, y0, y1, z0, z1).edges("|Z").fillet(r)


def cyl(x, y, z0, z1, d):
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


def cyl_y(x, z, y0, y1, d):
    return (cq.Workplane("XZ").circle(d / 2).extrude(-(y1 - y0))
            .translate((x, y0, z)))


def union(*parts):
    out = parts[0]
    for p in parts[1:]:
        out = out.union(p)
    return out


def brd(k, dx=0.0, dy=0.0):
    """Board-Koordinate (rx, ry) -> Gehaeuse (X, Y)"""
    return BRD_X0 + k[0] + dx, BRD_Y0 + k[1] + dy


# ---------------------------------------------------------------- Unterteil
def make_tray():
    t = rbox(0, L, 0, W, 0, Z_LID, R_OUT).faces("<Z").chamfer(0.4)
    t = t.cut(box(XI0, XI1, YI0, YI1, FLOOR_T, H))
    f = FLOOR_T
    add = [
        # Steg zwischen Akku und Bedienstreifen, am Ende offen fuer die Litzen
        box(XI0, 19.5, RIB_Y0, RIB_Y1, f, f + 3.0),
        # Trennsteg Akku / Board, fuehrt das Board in X. Luecke = Litzendurchgang zu den Akku-Pads
        box(DIV_X0, DIV_X1, RIB_Y0, YI1, f, f + 3.0)
        .cut(box(DIV_X0 - 0.1, DIV_X1 + 0.1, NOTCH_Y[0], NOTCH_Y[1], f, f + 3.1)),
        # Auflage Board (Rahmen), Board liegt starr auf. Kein Durchgang auf der Antennenseite.
        box(DIV_X1, XI1, BRD_Y0 - 0.2, YI1, f, BRD_Z0)
        .cut(box(DIV_X1 + 1.3, XI1 - 1.3, BRD_Y0 + 1.1, YI1 - 1.3, f, BRD_Z0))
        .cut(box(DIV_X1 - 0.1, DIV_X1 + 1.4, NOTCH_Y[0], NOTCH_Y[1], f, BRD_Z0 + 0.1))
        .cut(box(brd(K_ANT)[0] - 2.6, brd(K_ANT)[0] + 2.6, BRD_Y0 - 0.3, BRD_Y0 + 1.2, f, BRD_Z0 + 0.1)),  # frei unter der Antenne
        # Anschlaege Board in -Y
        box(DIV_X1, DIV_X1 + 2.4, BRD_Y0 - 1.2, BRD_Y0 - 0.2, f, f + 3.0),
        box(XI1 - 2.4, XI1, BRD_Y0 - 1.2, BRD_Y0 - 0.2, f, f + 3.0),
        # Schraubdome (Eckbloecke)
        box(XI0, 6.9, YI0, 6.8, f, f + 5.0),
        box(46.1, XI1, YI0, 6.8, f, f + 5.0),
        # Schalter: seitliche Fuehrung, niedriger Anschlag hinten (Pins und Laschen bleiben frei)
        box(7.1, 7.9, YI0, YI0 + SW[1], f, f + 3.0),
        box(SW_X0, SW_X0 + SW[0], YI0 + SW[1] + 0.1, RIB_Y0, f, f + 1.2),
        box(SW_X0 + SW[0] + 0.2, SW_X0 + SW[0] + 1.0, YI0, YI0 + SW[1], f, f + 3.0),
        # Taster liegend unter dem Deckel: zwei Auflagen (Pins und Litzen dazwischen), Rueckwand, Fuehrungen
        box(BTN_X0, BTN_X0 + BTN[0], YI0, BTN_Y0 + 0.95, f, BTN_Z0),
        box(BTN_X0, BTN_X0 + BTN[0], BTN_Y0 + BTN[1] - 0.95, BTN_Y0 + BTN[1] + 0.05, f, BTN_Z0),
        box(BTN_X0 - 0.2, BTN_X0 + BTN[0] + 0.3, BTN_Y0 + BTN[1] + 0.05, RIB_Y1, f, f + 5.0),
        box(BTN_X0 - 0.8, BTN_X0 - 0.2, YI0, YI0 + 1.0, f, f + 5.0),              # -X, Mitte offen fuer Litzen
        box(BTN_X0 - 0.8, BTN_X0 - 0.2, BTN_Y0 + BTN[1] - 1.2, RIB_Y1, f, f + 5.0),
        box(BTN_X0 + BTN[0] + 0.2, BTN_X0 + BTN[0] + 0.8, YI0, RIB_Y0, f, f + 5.0),
    ]
    t = union(t, *add)
    for mx, my in MAG_POS:                              # Magnettaschen (Druckpause bei z = SKIN + MAG_POCKET)
        t = t.cut(cyl(mx, my, SKIN, SKIN + MAG_POCKET, MAG_D + MAG_FIT))
    cuts = [
        # USB-C: Schlitz nach oben offen, aussen 0.8 mm Senke fuer den Steckergriff
        box(BRD_XC - 4.7, BRD_XC + 4.7, YI1 - 0.1, W + 0.1, USB_ZC - 1.9, H),
        box(BRD_XC - 6.5, BRD_XC + 6.5, W - 0.8, W + 0.1, USB_ZC - 3.6, H),
        # Schlitz Schalterhebel (nach oben offen)
        box(SW_X0 + SW[0] / 2 - 2.5, SW_X0 + SW[0] / 2 + 2.5, -0.1, YI0 + 0.1, SW_ZC - 1.1, H),
        # Wand beim Taster innen 0.4 mm zurueckgesetzt (Taster ist 6.0 breit, Streifen 5.5)
        box(BTN_X0 - 0.2, BTN_X0 + BTN[0] + 0.2, YI0 - 0.4, YI0 + 0.01, BTN_Z0, H),
        # Rastnuten fuer den Deckel in der +Y- und der +X-Wand
        box(4.5, 30.5, YI1 - 0.01, YI1 + 0.3, Z_LID - 1.05, Z_LID - 0.45),
        box(XI1 - 0.01, XI1 + 0.3, 11.5, 26.5, Z_LID - 1.05, Z_LID - 0.45),
    ]
    for c in cuts:
        t = t.cut(c)
    for sx, sy in SCREWS:                               # Kernloch M2
        t = t.cut(cyl(sx, sy, FLOOR_T + 0.2, H, 1.7))
    t = t.cut(band_groove(BAND_Z0, Z_LID + 0.01))       # Nut fuer das TPU-Band, Fuss bleibt stehen
    return t


def band_groove(z0, z1):
    """Ring aussen am Gehaeuse, BAND_REC tief: hier liegt das TPU-Band."""
    return (rbox(-0.1, L + 0.1, -0.1, W + 0.1, z0, z1, R_OUT + 0.1)
            .cut(rbox(BAND_REC, L - BAND_REC, BAND_REC, W - BAND_REC, z0 - 0.1, z1 + 0.1, R_OUT - BAND_REC)))


# ---------------------------------------------------------------- Deckel
def make_lid():
    lz = LIP_Z
    d = rbox(0, L, 0, W, Z_LID, H, R_OUT).faces(">Z").chamfer(0.5)
    lip = (box(XI0 + 0.15, XI1 - 0.15, YI0 + 0.15, YI1 - 0.15, lz, Z_LID)
           .cut(box(XI0 + 1.15, XI1 - 1.15, YI0 + 1.15, YI1 - 1.15, lz, Z_LID)))
    lip = lip.cut(box(DIV_X1 - 0.1, XI1, YI1 - 1.4, YI1, lz, Z_LID))            # frei fuer USB-C
    lip = lip.cut(box(TNG_X0 - 0.5, BTN_X0 + BTN[0] + 1.0, YI0, YI0 + 1.3, lz, Z_LID))  # frei unter der Federzunge
    hold_z = PCB_TOP + 0.1                                                       # Niederhalter, 0.1 mm Luft
    xa, xb = BRD_X0 + 0.05, BRD_X0 + BRD[0] - 0.95
    d = union(
        d, lip,
        box(XI0 + 0.15, 6.9, YI0 + 0.15, 6.8, FLOOR_T + 5.0, Z_LID),             # Gegenstuecke Schraubdome
        box(46.1, XI1 - 0.15, YI0 + 0.15, 6.8, FLOOR_T + 5.0, Z_LID),
        # Niederhalter ueber den Laengskanten der Leiterplatte. Akkuseite geteilt: frei bei Litzen und Pad D1
        box(xa, xa + 0.8, BRD_Y0 + 3.0, BRD_Y0 + 8.4, hold_z, Z_LID),
        box(xa, xa + 0.8, BRD_Y0 + 17.2, BRD_Y0 + 19.6, hold_z, Z_LID),
        box(xb, xb + 0.8, BRD_Y0 + 4.0, BRD_Y0 + 16.0, hold_z, Z_LID),
        # Halter hinter dem Schalter (oberhalb der Pins)
        box(SW_X0 + 1.0, SW_X0 + SW[0] - 1.0, YI0 + SW[1] + 0.1, YI0 + SW[1] + 1.1, FLOOR_T + 2.9, Z_LID),
        box(5.0, 30.0, YI1 - 0.15, YI1 + 0.2, Z_LID - 1.0, Z_LID - 0.5),         # Rastnase +Y
        box(XI1 - 0.15, XI1 + 0.2, 12.0, 26.0, Z_LID - 1.0, Z_LID - 0.5),        # Rastnase +X
        # Druckstueck an der Federzunge, 0.1 mm ueber dem Tasterstoessel
        cyl(BTN_X0 + BTN[0] / 2, BTN_Y0 + BTN[1] / 2, BTN_Z0 + BTN[2] + BTN_ACT + 0.1, Z_LID, 3.0),
    )
    # Federzunge ueber dem Taster: drei Schlitze 0.5 mm, Wurzel bei TNG_X0
    ty0, ty1 = BTN_Y0 + BTN[1] / 2 - 2.2, BTN_Y0 + BTN[1] / 2 + 2.2
    tx1 = BTN_X0 + BTN[0]
    for c in (box(TNG_X0, tx1 + 0.5, ty0 - 0.5, ty0, Z_LID - 0.1, H + 0.1),
              box(TNG_X0, tx1 + 0.5, ty1, ty1 + 0.5, Z_LID - 0.1, H + 0.1),
              box(tx1, tx1 + 0.5, ty0 - 0.5, ty1 + 0.5, Z_LID - 0.1, H + 0.1)):
        d = d.cut(c)
    d = d.cut(box(BRD_XC - 6.5, BRD_XC + 6.5, W - 0.8, W + 0.1, Z_LID - 0.01, H + 0.1))  # Senke USB
    lx, ly = brd(K_LED_RGB)
    d = d.cut(box(lx - 1.4, lx + 1.4, ly - 1.3, min(brd(K_LED_CHG)[1] + 1.1, YI1 - 0.2),
                  Z_LID - 0.01, H - 0.4))                                        # LED-Fenster 0.4 mm
    rx, ry = brd(K_RESET)
    d = d.cut(cyl(rx, ry, Z_LID - 0.1, H + 0.1, 1.8))                            # Loch fuer Reset (Bueroklammer)
    for sx, sy in SCREWS:
        d = d.cut(cyl(sx, sy, FLOOR_T + 4.9, H + 0.1, 2.2))
        d = d.cut(cyl(sx, sy, H - 1.3, H + 0.1, 4.2))
    d = d.cut(band_groove(Z_LID - 0.01, BAND_Z1))       # Nut fuer das Band, oben haelt die Deckelkante
    return d


# ---------------------------------------------------------------- TPU-Band
def make_band():
    b = (rbox(-BAND_OUT, L + BAND_OUT, -BAND_OUT, W + BAND_OUT, BAND_Z0, BAND_Z1, R_OUT + BAND_OUT)
         .cut(rbox(BAND_REC, L - BAND_REC, BAND_REC, W - BAND_REC, BAND_Z0 - 1, BAND_Z1 + 1, R_OUT - BAND_REC)))
    b = b.cut(box(BRD_XC - 7.0, BRD_XC + 7.0, W - BAND_REC - 0.1, W + BAND_OUT + 0.1, USB_ZC - 3.8, BAND_Z1 + 0.1))
    b = b.cut(box(SW_X0 + SW[0] / 2 - 2.7, SW_X0 + SW[0] / 2 + 2.7, -BAND_OUT - 0.1, BAND_REC + 0.1,
                  SW_ZC - 1.3, SW_ZC + 1.3))
    return b


# ---------------------------------------------------------------- Hantel-Adapter
def make_adapter():
    half = W / 2 + RIM_GAP + RIM_T
    x0, x1 = -(RIM_GAP + RIM_T), L + RIM_GAP + RIM_T
    z_land = -AD_H
    pts = [(YC - half, 0), (YC + half, 0), (YC + half, z_land), (YC + V_END, z_land),
           (YC + V_FLAT, -AD_TC), (YC - V_FLAT, -AD_TC), (YC - V_END, z_land), (YC - half, z_land)]
    a = cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).translate((x0, 0, 0))
    a = a.edges("|Z").fillet(R_OUT)
    rim = (rbox(x0, x1, YC - half, YC + half, 0, RIM_H, R_OUT)
           .cut(rbox(-RIM_GAP, L + RIM_GAP, -RIM_GAP, W + RIM_GAP, -0.1, RIM_H + 0.1, R_OUT + RIM_GAP)))
    a = a.union(rim)
    solid = a
    # Taschen von oben (offen), Flanke und Aussenwand bleiben stehen. Spart rund die Haelfte des Materials.
    d_in = MAG_D / 2 + MAG_FIT / 2 + 1.2
    d_out = half - AD_WALL
    c = -AD_TC + V_FLAT + AD_FLANK_T                    # Taschenboden parallel zur Flanke: z = c - d
    z_b = z_land + 1.2
    d_star = min(c - z_b, d_out)
    xm = L / 2
    for s in (1, -1):
        prof = [(YC + s * d_in, 0.1), (YC + s * d_out, 0.1), (YC + s * d_out, max(z_b, c - d_out)),
                (YC + s * d_star, max(z_b, c - d_star)), (YC + s * d_in, c - d_in)]
        for xa, xb in ((x0 + 1.6, xm - 0.6), (xm + 0.6, x1 - 1.6)):
            a = a.cut(cq.Workplane("YZ").polyline(prof).close().extrude(xb - xa).translate((xa, 0, 0)))
        # Fuehrung fuer ein Klettband (fuer nicht magnetische Stangen)
        ys = sorted((YC + s * (half - 0.5), YC + s * (half + 0.1)))
        a = a.cut(box(xm - STRAP_W / 2, xm + STRAP_W / 2, ys[0], ys[1], z_land - 0.1, RIM_H + 0.1))
    for mx, my in MAG_POS:                              # Sockel fuer Magnete neben der Mittellinie (in der Tasche)
        if abs(my - YC) > 0.1:
            a = a.union(cyl(mx, my, z_land, 0, MAG_D + MAG_FIT + 3.2).intersect(solid))
    # Magnete in den Schraegen: massiver Block in der Tasche, dann Schlitz von oben mit 45-Grad-Sitz
    r = (MAG_D + MAG_FIT) / 2
    g = flank_geo()
    for sg in (1, -1):
        for fx in FLANK_X:
            ya, yb = sorted((YC + sg * d_in, YC + sg * (d_out + 0.01)))
            a = a.union(box(fx - r - 1.6, fx + r + 1.6, ya, yb, z_land, 0).intersect(solid))
    for mx, my in MAG_POS:                              # Taschen der oberen Magnete, Druckpause bei z = -0.4
        a = a.cut(cyl(mx, my, -AD_TC + 0.6, -0.4, MAG_D + MAG_FIT))
    for sg in (1, -1):
        for fx in FLANK_X:
            poly = [(YC + sg * d, z) for d, z in g["slot"]]
            a = a.cut(cq.Workplane("YZ").polyline(poly).close().extrude(2 * r).translate((fx - r, 0, 0)))
    return a, z_land


def flank_geo():
    """Lage der Flankenmagnete im Schnitt (d = Abstand von der Mittelebene, z)."""
    q = math.sqrt(0.5)
    r, hp = (MAG_D + MAG_FIT) / 2, MAG_H + 0.15
    pd, pz = V_FLAT + FLANK_S * q, -AD_TC - FLANK_S * q            # Punkt auf der Flanke unter der Magnetmitte
    q1 = (pd - r * q + FLANK_SKIN * q, pz + r * q + FLANK_SKIN * q)
    q2 = (pd + r * q + FLANK_SKIN * q, pz - r * q + FLANK_SKIN * q)
    q3 = (q2[0] + hp * q, q2[1] + hp * q)
    apex = -AD_TC + V_FLAT                                          # gedachte Spitze des Prismas
    gap = {str(dia): round(math.hypot(pd, pz - (apex - dia / 2 * math.sqrt(2))) - dia / 2, 3) for dia in (29, 28)}
    return {"slot": [q1, q2, q3, (q3[0], 0.1), (q1[0], 0.1)], "base": (pd + FLANK_SKIN * q, pz + FLANK_SKIN * q),
            "aussen": q3[0], "luft_mitte": gap}


# ---------------------------------------------------------------- Kalibrierhalter
def make_jig():
    """Offene Schale mit 6 ebenen Aussenflaechen. Der Sensor sitzt wie auf dem Adapter (Rand + 2 Magnete)."""
    g = BAND_OUT + JIG_GAP
    x0, x1, y0, y1 = -g - JIG_WALL, L + g + JIG_WALL, -g - JIG_WALL, W + g + JIG_WALL
    zt = H + 0.6
    j = box(x0, x1, y0, y1, -JIG_FLOOR, zt)
    j = j.cut(rbox(-RIM_GAP, L + RIM_GAP, -RIM_GAP, W + RIM_GAP, 0, 1.31, R_OUT + RIM_GAP))   # Sitz fuer die Bodenkante
    j = j.cut(rbox(-g, L + g, -g, W + g, 1.3, zt + 1, R_OUT + g))                             # Raum fuer Sensor mit Band
    xs = SW_X0 + SW[0] / 2
    j = j.cut(box(xs - 3.5, xs + 3.5, y0 - 0.1, -g + 0.1, 3.5, zt + 0.1))                     # frei fuer den Schalterhebel
    for ya, yb in ((y0 - 0.1, -g + 0.1), (W + g - 0.1, y1 + 0.1)):                             # Griffmulden
        j = j.cut(box(L / 2 - 2, L / 2 + 16, ya, yb, 4.0, zt + 0.1))
    return j


# ---------------------------------------------------------------- Bauteile (Platzhalter)
def make_components():
    c = {}
    c["akku"] = box(BAT_X0, BAT_X0 + BAT[0], BAT_Y0, BAT_Y0 + BAT[1], FLOOR_T, FLOOR_T + BAT[2])
    pz = PCB_TOP
    ax, ay = brd(K_ANT)
    mx_, my_ = brd(K_MCU)
    lx, ly = brd(K_LED_RGB)
    cx, cy = brd(K_LED_CHG)
    rx, ry = brd(K_RESET)
    c["board"] = union(
        box(BRD_X0, BRD_X0 + BRD[0], BRD_Y0, BRD_Y0 + BRD[1], BRD_Z0, pz),
        box(mx_ - 3.6, mx_ + 3.6, my_ - 3.6, my_ + 3.6, pz, pz + 1.9),                  # Abschirmblech [A]
        box(BRD_XC - USB_W / 2, BRD_XC + USB_W / 2, BRD_Y0 + BRD[1] - 7.0,
            BRD_Y0 + BRD[1] + USB_OVER, pz, pz + BRD_TOP),                              # USB-C
        box(ax - 1.6, ax + 1.6, ay - 0.8, ay + 0.8, pz, pz + 1.04),                     # Antenne [B]
        box(lx - 0.5, lx + 0.5, ly - 0.5, ly + 0.5, pz, pz + 0.5),                      # RGB-LED [B]
        box(cx - 0.5, cx + 0.5, cy - 0.3, cy + 0.3, pz, pz + 0.4),                      # Lade-LED [B]
        box(rx - 1.3, rx + 1.3, ry - 0.8, ry + 0.8, pz, pz + 0.53),                     # Reset-Taster [B]
    )
    ix, iy = brd(K_IMU)
    c["imu"] = box(ix - 1.5, ix + 1.5, iy - 1.25, iy + 1.25, pz, pz + 0.86)
    c["schalter"] = union(
        box(SW_X0, SW_X0 + SW[0], YI0, YI0 + SW[1], FLOOR_T, FLOOR_T + SW[2]),
        box(SW_X0 + SW[0] / 2 - 2.0, SW_X0 + SW[0] / 2, YI0 - SW_LEVER, YI0, SW_ZC - 0.75, SW_ZC + 0.75),
    )
    c["taster"] = union(
        box(BTN_X0, BTN_X0 + BTN[0], BTN_Y0, BTN_Y0 + BTN[1], BTN_Z0, BTN_Z0 + BTN[2]),
        cyl(BTN_X0 + BTN[0] / 2, BTN_Y0 + BTN[1] / 2, BTN_Z0 + BTN[2], BTN_Z0 + BTN[2] + BTN_ACT, 3.5),
    )
    c["magnete_gehaeuse"] = union(*[cyl(mx, my, SKIN, SKIN + MAG_H, MAG_D) for mx, my in MAG_POS])
    c["magnete_adapter"] = union(*[cyl(mx, my, -AD_TC + 0.6, -AD_TC + 0.6 + MAG_H, MAG_D) for mx, my in MAG_POS])
    g = flank_geo()
    fl = []
    for sg in (1, -1):
        for fx in FLANK_X:                              # Zylinder um die X-Achse gekippt, Achse senkrecht zur Flanke
            m = cq.Workplane("XY").circle(MAG_D / 2).extrude(MAG_H).rotate((0, 0, 0), (1, 0, 0), -45 * sg)
            fl.append(m.translate((fx, YC + sg * g["base"][0], g["base"][1])))
    c["magnete_flanke"] = union(*fl)
    c["schrauben"] = union(*[cyl(sx, sy, H - 1.3, H, 3.8).union(cyl(sx, sy, H - 7.3, H - 1.3, 2.0))
                             for sx, sy in SCREWS])
    bar_zc = (-AD_TC + V_FLAT) - (BAR_D / 2) * math.sqrt(2)
    c["stange"] = (cq.Workplane("YZ").circle(BAR_D / 2).extrude(100)
                   .translate((L / 2 - 50, YC, bar_zc)))
    return c, bar_zc


# ---------------------------------------------------------------- Litzen (nur Darstellung, keine Koerper)
def make_wires():
    """Linienzuege der Litzen in Gehaeuse-Koordinaten. Fuehrung ist ein Vorschlag [A], nicht gebaut."""
    f = FLOOR_T
    zt = f + BAT[2] + 0.6                               # Lage ueber dem Akku
    bx = BAT_X0 + BAT[0]                                # Akku-Ende beim Board
    sx = (bx + BRD_X0) / 2                              # Mitte Litzenschacht
    zu = f + 0.8                                        # unter dem Board
    gnd = (brd(K_BAT_GND)[0], brd(K_BAT_GND)[1], BRD_Z0 - 0.1)
    vbat = (brd(K_BAT_PLUS)[0], brd(K_BAT_PLUS)[1], BRD_Z0 - 0.1)
    d1 = (brd(K_D1)[0], brd(K_D1)[1], PCB_TOP + 0.15)
    swm, swo = SW_X0 + SW[0] / 2, SW_X0 + SW[0] / 2 + 2.5
    swy, swz = YI0 + SW[1] + 0.6, f + 2.2
    y0 = NOTCH_Y[0]
    return [
        {"id": "litze_akku_minus", "name": "Akku Minus an BAT- (GND)", "farbe": "schwarz", "color": [0.08, 0.09, 0.1],
         "von": "Akku, schwarze Litze", "nach": "Board, Pad BAT- (GND) auf der Unterseite",
         "text": "Geht waagrecht durch den Litzenschacht unter das Board. Bleibt immer verbunden.",
         "pts": [(bx - 0.6, y0 + 3.6, f + 2.4), (sx, y0 + 3.6, f + 1.2), (BRD_X0 + 2.2, gnd[1] + 0.3, zu), gnd]},
        {"id": "litze_akku_plus", "name": "Akku Plus an Schalter", "farbe": "rot", "color": [0.85, 0.2, 0.15],
         "von": "Akku, rote Litze", "nach": "Schalter, aeusserer Pin",
         "text": "Steigt im Litzenschacht hoch und laeuft ueber die Akku-Oberseite zum Schalter.",
         "pts": [(bx - 0.6, y0 + 1.2, f + 2.6), (sx, y0 + 1.0, f + 2.8), (sx, y0 + 1.0, zt), (26.0, 14.0, zt),
                 (17.5, 10.0, zt), (swo + 0.6, RIB_Y1 + 0.6, zt - 0.4), (swo, swy, swz)]},
        {"id": "litze_schalter_bat", "name": "Schalter an BAT+", "farbe": "rot", "color": [0.85, 0.2, 0.15],
         "von": "Schalter, mittlerer Pin", "nach": "Board, Pad BAT+ auf der Unterseite",
         "text": "Zurueck ueber den Akku, im Litzenschacht hinunter und unter das Board. Der Schalter trennt hier den Akku.",
         "pts": [(swm, swy, swz), (swm - 0.4, RIB_Y1 + 0.8, zt - 0.4), (16.0, 12.5, zt), (27.0, 17.5, zt),
                 (sx, y0 + 2.3, zt), (sx, y0 + 2.3, f + 1.2), (BRD_X0 + 2.2, vbat[1], zu), vbat]},
        {"id": "litze_taster_d1", "name": "Taster an D1", "farbe": "gelb", "color": [0.9, 0.72, 0.1],
         "von": "Taster, Pin 1", "nach": "Board, Randpad D1 (P0.03)",
         "text": "Signal des Tasters. Kommt von oben an das Randpad.",
         "pts": [(BTN_X0 - 0.9, YI0 + 2.2, f + 0.8), (22.6, YI0 + 3.8, f + 1.0), (22.3, RIB_Y1 + 0.1, f + 2.6),
                 (22.8, BAT_Y0 + 0.8, zt), (29.0, d1[1] - 1.5, zt), (sx, d1[1], zt), d1]},
        {"id": "litze_taster_gnd", "name": "Taster an GND", "farbe": "schwarz", "color": [0.08, 0.09, 0.1],
         "von": "Taster, diagonal gegenueberliegender Pin", "nach": "Board, Pad BAT- (GND), gemeinsam mit Akku Minus",
         "text": "Masse des Tasters. Teilt sich das Pad mit der schwarzen Akkulitze.",
         "pts": [(BTN_X0 - 0.9, YI0 + 3.6, f + 0.8), (24.0, YI0 + 4.6, f + 1.0), (23.8, RIB_Y1 + 0.1, f + 2.6),
                 (24.4, BAT_Y0 + 0.8, zt), (29.5, y0 + 4.2, zt), (sx, y0 + 5.0, zt), (sx, y0 + 5.0, f + 1.2),
                 (BRD_X0 + 2.2, gnd[1] - 0.3, zu), gnd]},
    ]


def part_info():
    """Texte fuer die Info-Karte der 3D-Ansicht."""
    ix, iy = brd(K_IMU)
    mag = "RS PRO Neodym-Scheibe Ø %g x %g mm, Haftkraft 1,49 kg pro Stück laut Händler" % (MAG_D, MAG_H)
    return {
        "unterteil": {"mat": "PETG, gedruckt", "text": "Wanne des Sensors. Im Boden sitzen %d Magnete, darüber Akkufach, Auflage für das Board und der Bedienstreifen mit Schalter und Taster." % len(MAG_POS),
                      "an": ["USB-C: Schlitz in der Längswand (+Y)", "Schalterhebel: Fenster in der Längswand (−Y)", "Deckel: 2 Kernlöcher für M2 und 2 Rastnuten",
                             "Druckpause bei z = %.1f mm zum Einlegen der Magnete" % (SKIN + MAG_POCKET)]},
        "deckel": {"mat": "PETG, gedruckt", "text": "Platte %.1f mm mit umlaufendem Rand. Hält das Board nieder, ohne es zu klemmen." % LID_T,
                   "an": ["Federzunge über dem Taster: von oben drücken", "LED-Fenster: 0,4 mm dünne Stelle über den LEDs", "Loch Ø 1,8 mm über dem Reset-Taster (Büroklammer, Doppeltipp = Bootloader)", "2 Schrauben M2 x 6"]},
        "tpu_band": {"mat": "TPU 95A, gedruckt", "text": "Stossschutz rund um das Gehäuse, deckt die Deckelfuge ab. Liegt in einer Nut 0,4 mm tief: unten hält der Fuss des Unterteils, oben die Deckelkante. Erst das Band aufschieben, dann den Deckel schliessen.",
                     "an": ["Fenster für den Schalterhebel", "Aussparung für USB-C"]},
        "hantel_adapter": {"mat": "PETG, gedruckt", "text": "Sitzt mit einem 90-Grad-Prisma auf Stangen Ø 28 bis 29 mm. Das Gehäuse steht im Rand und wird von den Magneten gehalten.",
                           "an": ["%d Magnete in den Schrägen: nach dem Druck von oben in die Schlitze legen und kleben" % (2 * len(FLANK_X)), "%d Magnete oben für das Gehäuse, Druckpause bei z = %.1f mm" % (len(MAG_POS), AD_H - 0.4),
                                  "Führung für ein Klettband 20 mm (nicht magnetische Stangen)", "Rand 1,2 mm hoch als Formschluss zum Gehäuse"]},
        "akku": {"mat": "LiPo 3,7 V, 250 mAh, Akyga LP502030", "gewicht": 6.0, "text": "Mit Schutzschaltung. Geladen wird über USB-C am Board mit 50 mA, eine volle Ladung dauert rund 5 bis 6 Stunden. [A]",
                 "an": ["Rot (+): über den Schalter an Pad BAT+", "Schwarz (−): direkt an Pad BAT− (GND)", "Der Stecker wird abgeschnitten, die Litzen werden gelötet"]},
        "board": {"mat": "Seeed XIAO nRF52840 Sense", "gewicht": 3.0, "text": "Mikrocontroller nRF52840 mit Bluetooth, IMU, Akkulader und USB-C. Leiterplatte 21 x 17,8 mm.",
                  "an": ["USB-C: laden, Firmware aufspielen, serielle Ausgabe", "Pads BAT+ und BAT− (Unterseite): Akku", "Randpad D1 (P0.03): Taster", "D4 (SDA) und D5 (SCL): I2C für externe Sensoren, im Gehäuse unbenutzt",
                         "3V3, GND, 5V und die übrigen Pins D0, D2, D3, D6 bis D10: frei", "SWD-Pads (Unterseite): Programmer, falls der Bootloader einmal nicht mehr geht", "Reset-Taster neben USB-C"]},
        "imu": {"mat": "ST LSM6DS3TR-C (Beschleunigung und Drehrate)", "text": "Sitzt fest auf dem Board, intern über I2C angebunden (Adresse 0x6A). Mitte im Gehäuse bei X %.1f / Y %.1f / Z %.1f mm." % (ix, iy, PCB_TOP + 0.43),
                "an": ["Keine eigenen Anschlüsse, Teil des Boards", "Einstellung laut Schnittstelle: ±16 g, ±2000 °/s, 208 oder 416 Hz"]},
        "schalter": {"mat": "Schiebeschalter SS-12D00-G3", "text": "Hauptschalter in der Plusleitung des Akkus. In Stellung AUS ist der Akku ganz getrennt, dann wird auch nicht geladen.",
                     "an": ["3 Pins: der mittlere und einer der äusseren werden gebraucht", "Mittlerer Pin: an Pad BAT+", "Äusserer Pin: an Akku Plus", "Der dritte Pin bleibt frei"]},
        "taster": {"mat": "Kurzhubtaster 6 x 6 mm, Höhe 4,3 mm", "text": "Wird von oben über die Federzunge im Deckel gedrückt. Wofür er dient, legt die Software fest (noch offen).",
                   "an": ["4 Pins, je zwei sind intern verbunden", "Sicher ist: zwei diagonal gegenüberliegende Pins nehmen", "Ein Pin an D1, der andere an GND", "Kein Widerstand nötig, der Pull-up kommt aus dem Mikrocontroller [A]"]},
        "magnete_gehaeuse": {"mat": mag, "gewicht": 1.5 * len(MAG_POS), "text": "%d Stück im Boden, 0,6 mm unter der Aussenfläche, als Dreieck an den Seiten: zwei Ecken am Akku-Ende, eine bei USB-C. Unter Antenne und Spule des Boards liegt keiner." % len(MAG_POS),
                             "an": ["Alle gleich gepolt einlegen", "Halten das Gehäuse direkt auf Stahl (Gewichtsstapel) oder am Adapter"]},
        "magnete_adapter": {"mat": mag, "gewicht": 1.5 * len(MAG_POS), "text": "%d Stück oben im Hantel-Adapter, genau unter den Magneten des Gehäuses. Sie halten und zentrieren das Gehäuse im Adapter. Mit der Stange haben sie nichts zu tun." % len(MAG_POS),
                            "an": ["Zum Gehäusemagnet: 1,0 mm Abstand", "Polung so, dass sie die Gehäusemagnete anziehen", "Druckpause bei z = %.1f mm" % (AD_H - 0.4)]},
        "magnete_flanke": {"mat": mag, "gewicht": 1.5 * 2 * len(FLANK_X), "text": "%d Stück in den beiden Schrägen des Prismas, senkrecht zur Flanke. Sie ziehen den Adapter an die Stahlstange und zentrieren ihn. Zwischen Magnet und Stange liegen %.1f mm Kunststoff." % (2 * len(FLANK_X), FLANK_SKIN),
                           "an": ["Nach dem Druck von oben in die Schlitze legen, mit Sekundenkleber sichern", "Alle vier gleich gepolt, zum Beispiel Nordpol zur Stange", "Keine Druckpause nötig, später austauschbar"]},
        "schrauben": {"mat": "2 Schrauben M2 x 6, Stahl", "text": "Halten den Deckel zusammen mit den Rastnasen. Schneiden sich ins PETG, kein Gewinde-Einsatz.", "an": ["Kopf höchstens Ø 3,8 mm"]},
        "stange": {"mat": "Stahl, Ø 29 mm (Referenz)", "text": "Nur zur Orientierung gezeichnet. Der Adapter passt auch auf Ø 28 mm.", "an": []},
        "kalibrierhalter": {"mat": "PETG, gedruckt", "text": "Offene Schale mit 6 ebenen Aussenflächen. Der Sensor wird eingesetzt, dann legt man den Halter nacheinander auf alle 6 Seiten. So lassen sich Offset und Skalierung der IMU bestimmen.",
                            "an": ["Ohne Magnete: der Sensor sitzt mit dem TPU-Band eng in der Schale", "Falls er zu locker sitzt: mit Klebeband sichern", "Bleibt zu Hause, gehört nicht an die Hantel"]},
    }


# ---------------------------------------------------------------- Ausgabe
def vol(s):
    return s.val().Volume()


def main():
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
    os.makedirs(out, exist_ok=True)
    tray, lid, band = make_tray(), make_lid(), make_band()
    adapter, z_land = make_adapter()
    comps, bar_zc = make_components()
    jig = make_jig()
    JIG_OFFSET = (0, 52, 0)                             # nur fuer Ansicht und Baugruppe: neben dem Sensor

    printed = {"unterteil": tray, "deckel": lid, "tpu_band": band, "hantel_adapter": adapter}

    # --- Kollisionspruefung
    report = {"version": VERSION, "kollisionen": [], "volumen_mm3": {}, "masse": {}}
    names = list(printed) + [k for k in comps if k != "stange"]
    allp = {**printed, **comps}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = allp[a].intersect(allp[b]).val().Volume()
            if v > 0.02:
                report["kollisionen"].append([a, b, round(v, 2)])
    report["stange_in_adapter_mm3"] = round(allp["stange"].intersect(adapter).val().Volume(), 3)
    report["kollisionen_kalibrierhalter"] = []          # Sensor mit Band im Halter (ohne Adapter)
    for b in ("unterteil", "deckel", "tpu_band", "schalter", "taster", "schrauben", "magnete_gehaeuse", "akku", "board"):
        v = jig.intersect(allp[b]).val().Volume()
        if v > 0.02:
            report["kollisionen_kalibrierhalter"].append([b, round(v, 2)])
    allp["kalibrierhalter"] = jig
    printed["kalibrierhalter"] = jig
    for k, s in allp.items():
        report["volumen_mm3"][k] = round(vol(s), 1)

    bb = adapter.val().BoundingBox()
    jb = jig.val().BoundingBox()
    ax, ay = brd(K_ANT)
    ix, iy = brd(K_IMU)
    report["masse"] = {
        "gehaeuse_ohne_band": [L, W, H],
        "gehaeuse_mit_band": [L + 2 * BAND_OUT, W + 2 * BAND_OUT, H],
        "adapter": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)],
        "kalibrierhalter": [round(jb.xlen, 1), round(jb.ylen, 1), round(jb.zlen, 1)],
        "magnete": {"d": MAG_D, "h": MAG_H, "lage_xy": [list(m) for m in MAG_POS], "gehaeuse": len(MAG_POS), "adapter": len(MAG_POS),
                    "flanke": 2 * len(FLANK_X), "flanke_x": list(FLANK_X), "kalibrierhalter": 0,
                    "pause_unterteil_z": SKIN + MAG_POCKET, "pause_adapter_z": round(AD_H - 0.4, 2),
                    "flanke_luft_zur_stange": flank_geo()["luft_mitte"], "flanke_haut": FLANK_SKIN,
                    "flanke_aussenwand": round(W / 2 + RIM_GAP + RIM_T - 0.5 - flank_geo()["aussen"], 2),
                    "stange_in_flankenmagnet_mm3": round(allp["stange"].intersect(allp["magnete_flanke"]).val().Volume(), 3),
                    "zu_spule_mitte": round(min(math.hypot(brd(K_IND)[0] - mx, brd(K_IND)[1] - my) for mx, my in MAG_POS) - MAG_D / 2, 2)},
        "litzenschacht": [round(BRD_X0 - BAT_X0 - BAT[0], 2), round(NOTCH_Y[1] - NOTCH_Y[0], 2)],
        "luft_taster_druckstueck": 0.1, "zunge_laenge": round(BTN_X0 + BTN[0] / 2 - TNG_X0, 1),
        "hoehe_ueber_stange_29": round(H - (bar_zc + BAR_D / 2), 2),
        "luft_stange_flaeche_29": round(-AD_TC - (bar_zc + BAR_D / 2), 2),
        "luft_stange_flaeche_28": round(-AD_TC - ((-AD_TC + V_FLAT) - 14 * math.sqrt(2) + 14), 2),
        "v_flaeche_breite": round(2 * V_FLAT, 2),
        "innenboden_z": FLOOR_T, "deckel_unterkante_z": Z_LID,
        "board_oberkante_z": round(PCB_TOP + BRD_TOP, 2), "akku_oberkante_z": FLOOR_T + BAT[2],
        "luft_board_deckel": round(Z_LID - (PCB_TOP + BRD_TOP), 2),
        "imu_mitte_xyz": [round(ix, 2), round(iy, 2), round(PCB_TOP + 0.43, 2)],
        "imu_hoehe_ueber_stangenmitte_29": round(PCB_TOP + 0.43 - bar_zc, 2),
        "antenne_mitte_xy": [round(ax, 2), round(ay, 2)],
        "antenne_zu_magnetrand": round(min(math.hypot(max(abs(ax - mx) - 1.6, 0), max(abs(ay - my) - 0.8, 0))
                                           for mx, my in MAG_POS) - MAG_D / 2, 2),
        "antenne_zu_schraube": round(min(math.hypot(ax - sx, ay - sy) for sx, sy in SCREWS), 2),
        "antenne_zu_akkukante": round(ax - 1.6 - (BAT_X0 + BAT[0]), 2),
    }
    dens = {"unterteil": 1.27, "deckel": 1.27, "hantel_adapter": 1.27, "tpu_band": 1.21, "kalibrierhalter": 1.27}
    report["gewicht_voll_g"] = {k: round(report["volumen_mm3"][k] * d / 1000, 1) for k, d in dens.items()}

    # --- STEP-Baugruppe
    col = {"unterteil": (0.22, 0.24, 0.27), "deckel": (0.30, 0.33, 0.37), "tpu_band": (0.95, 0.45, 0.10),
           "hantel_adapter": (0.22, 0.24, 0.27), "akku": (0.75, 0.75, 0.80), "board": (0.10, 0.45, 0.25),
           "imu": (0.85, 0.2, 0.2), "schalter": (0.1, 0.1, 0.1), "taster": (0.1, 0.1, 0.1),
           "magnete_gehaeuse": (0.8, 0.8, 0.82), "magnete_adapter": (0.8, 0.8, 0.82),
           "schrauben": (0.6, 0.6, 0.6), "stange": (0.55, 0.57, 0.6), "kalibrierhalter": (0.55, 0.5, 0.42),
           "magnete_flanke": (0.25, 0.7, 0.62)}
    asm = cq.Assembly(name="vbt_tracker_v0_6")
    for k, s in allp.items():
        loc = cq.Location(cq.Vector(*JIG_OFFSET)) if k in ("kalibrierhalter", "magnete_halter") else cq.Location()
        asm.add(s, name=k, color=cq.Color(*col[k]), loc=loc)
    asm.save(os.path.join(out, f"vbt_tracker_v{VERSION}_baugruppe.step"))

    # --- STL in Drucklage
    tol = dict(tolerance=0.02, angularTolerance=0.2)
    cq.exporters.export(tray, os.path.join(out, "druck_unterteil_petg.stl"), **tol)
    lid_p = lid.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, W, H))
    cq.exporters.export(lid_p, os.path.join(out, "druck_deckel_petg.stl"), **tol)
    cq.exporters.export(band.translate((0, 0, -BAND_Z0)), os.path.join(out, "druck_band_tpu.stl"), **tol)
    cq.exporters.export(adapter.translate((0, 0, -z_land)), os.path.join(out, "druck_hantel_adapter_petg.stl"), **tol)
    cq.exporters.export(jig.translate((0, 0, JIG_FLOOR)), os.path.join(out, "druck_kalibrierhalter_petg.stl"), **tol)
    for k, s in printed.items():
        cq.exporters.export(s, os.path.join(out, f"{k}.step"))

    # --- Netz fuer die 3D-Ansicht
    meta = {                                            # Name, Gruppe, Explosionsrichtung (x, y, z)
        "unterteil": ("Unterteil", "gehaeuse", [0, 0, 0]),
        "deckel": ("Deckel", "deckel", [0, 0, 1.9]),
        "tpu_band": ("TPU-Band", "band", [0, 0, 1.45]),
        "hantel_adapter": ("Hantel-Adapter", "adapter", [0, 0, -1.65]),
        "akku": ("Akku 250 mAh", "bauteile", [0, 0, 0.8]),
        "board": ("Board XIAO nRF52840 Sense", "bauteile", [0, 0, 1.0]),
        "imu": ("IMU LSM6DS3TR-C", "bauteile", [0, 0, 1.0]),
        "schalter": ("Schiebeschalter", "bauteile", [0, 0, 0.45]),
        "taster": ("Taster", "bauteile", [0, 0, 0.45]),
        "magnete_gehaeuse": ("Magnete im Gehäuse (%d)" % len(MAG_POS), "magnete", [0, 0, -0.45]),
        "magnete_adapter": ("Magnete im Adapter, oben (%d)" % len(MAG_POS), "magnete", [0, 0, -0.85]),
        "magnete_flanke": ("Magnete in den Schrägen (%d)" % (2 * len(FLANK_X)), "magnete", [0, 0, -1.2]),
        "schrauben": ("Schrauben M2 x 6", "deckel", [0, 0, 2.4]),
        "stange": ("Hantelstange Ø 29", "stange", [0, 0, -2.3]),
        "kalibrierhalter": ("Kalibrierhalter", "halter", [0, 0, 0]),
    }
    info = part_info()
    dens_all = dict(dens)
    parts = []
    for k, s in allp.items():
        verts, tris = s.val().tessellate(0.04, 0.25)
        pos = [round(c, 3) for v in verts for c in (v.x, v.y, v.z)]
        idx = [i for t in tris for i in t]
        box_ = s.val().BoundingBox()
        inf = dict(info.get(k, {}))
        inf["masse"] = [round(box_.xlen, 1), round(box_.ylen, 1), round(box_.zlen, 1)]
        if k in dens_all:
            inf["gewicht"] = report["gewicht_voll_g"][k]
        parts.append({"id": k, "name": meta[k][0], "group": meta[k][1], "explode": meta[k][2], "info": inf,
                      "offset": list(JIG_OFFSET) if k in ("kalibrierhalter", "magnete_halter") else [0, 0, 0],
                      "color": [round(c, 3) for c in col[k]], "pos": pos, "idx": idx})
    with open(os.path.join(out, "model.json"), "w") as f:
        wires = [dict(w, pts=[[round(c, 2) for c in p_] for p_ in w["pts"]]) for w in make_wires()]
        json.dump({"version": VERSION, "size": [L, W, H], "parts": parts, "wires": wires}, f, separators=(",", ":"))
    with open(os.path.join(out, "pruefbericht.json"), "w") as f:
        json.dump(report, f, indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
