// EDTH Hackathon Berlin – Funk-Mesh: alle 3D-Druckteile (OpenSCAD, parametrisch)
//
// Ein Teil als STL exportieren:
//   openscad -o case_bottom.stl -D "part=\"case_bottom\"" parts.scad
// Teile: case_bottom, case_lid, gondola, groundplane_hub, mast_adapter, bike_mount, tether_reel_half
// part = "all" legt alle Teile zur Ansicht nebeneinander.
//
// Alle Maße in mm. Die Innenmaße des Gehäuses VOR dem Druck an die echten Platinen + Akku anpassen.

part = "all";
$fn = 48;

// ---------------------------------------------------------------- Knoten-Gehäuse
wall  = 2.0;
in_l  = 58;    // innen: Akku 503450 (50 x 34 x 5) flach unten, Lochraster mit XIAO + CC1101 darüber
in_w  = 38;
in_h  = 22;
lid_h = 2.4;
lip_h = 4;
lip_t = 1.2;
tol   = 0.3;   // Spiel zwischen Deckel-Lippe und Wand

sma_d = 6.8;   // SMA-Einbaubuchse (Gewinde 1/4"-36 = 6,35 mm) + Spiel
usb_w = 11;    // USB-C-Ausschnitt
usb_h = 5.5;
usb_z = 14;    // Mitte des USB-Ausschnitts über Gehäuseboden (XIAO liegt auf dem Lochraster über dem Akku)
sw_w  = 9;     // Schiebeschalter SS12D00
sw_h  = 4.5;
strap = 22;    // Klettband 20 mm + Spiel

module rbox(l, w, h, r = 2) {
  hull() for (x = [r, l - r], y = [r, w - r]) translate([x, y, 0]) cylinder(r = r, h = h);
}

module case_bottom() {
  L = in_l + 2 * wall;
  W = in_w + 2 * wall;
  H = in_h + wall;
  difference() {
    union() {
      rbox(L, W, H);
      // Gurtschlaufen an beiden Längsseiten: Klettband läuft unter dem Boden durch und um Mast / Lenker
      for (y0 = [-6, W]) translate([L / 2 - (strap + 6) / 2, y0, 0])
        difference() {
          cube([strap + 6, 6, 3]);
          translate([3, 1.5, -1]) cube([strap, 3, 5]);
        }
    }
    translate([wall, wall, wall]) cube([in_l, in_w, in_h + 1]);
    // USB-C an der Stirnseite x = 0
    translate([-1, W / 2 - usb_w / 2, usb_z - usb_h / 2]) cube([wall + 2, usb_w, usb_h]);
    // SMA-Buchse an der Stirnseite x = L (unterhalb der Deckel-Lippe)
    translate([L - wall - 1, W / 2, H - lip_h - 6]) rotate([0, 90, 0]) cylinder(d = sma_d, h = wall + 2);
    // Schiebeschalter an der Längsseite y = 0
    translate([L * 0.7 - sw_w / 2, -1, wall + 8]) cube([sw_w, wall + 2, sw_h]);
    // Lichtloch für die Status-LED (mit Klebeband/Folie abdecken)
    translate([L * 0.25, -1, H - lip_h - 4]) rotate([-90, 0, 0]) cylinder(d = 3, h = wall + 2);
  }
}

module case_lid() {
  L = in_l + 2 * wall;
  W = in_w + 2 * wall;
  li = in_l - 2 * tol;
  wi = in_w - 2 * tol;
  difference() {
    union() {
      rbox(L, W, lid_h);
      // Lippe greift ins Unterteil (Presspassung, zusätzlich Klebeband)
      translate([wall + tol, wall + tol, lid_h]) difference() {
        cube([li, wi, lip_h]);
        translate([lip_t, lip_t, -1]) cube([li - 2 * lip_t, wi - 2 * lip_t, lip_h + 2]);
      }
    }
    // Durchführung für Draht-Antenne (Alternative zur SMA-Buchse), Lage über dem ANT-Pad anpassen
    translate([L * 0.8, W / 2, -1]) cylinder(d = 2.5, h = lid_h + 2);
  }
}

// ---------------------------------------------------------------- Ballon-Gondel
// Leichtbau-Schale für XIAO + CC1101 + 300–500-mAh-Akku. Ziel: < 8 g (PLA, 2 Perimeter, 10 % Infill).
g_l = 50; g_w = 26; g_h = 10; g_wall = 1.2; g_floor = 1.2;

module gondola() {
  GL = g_l + 2 * g_wall;
  GW = g_w + 2 * g_wall;
  difference() {
    union() {
      rbox(GL, GW, g_h, 2);
      // Aufhänge-Ösen an den vier Ecken
      for (x = [0, GL], y = [0, GW]) translate([x, y, g_h - 3]) cylinder(d = 6, h = 3);
      // Röhrchen für den unteren Dipol-Arm
      translate([GL / 2, GW / 2, -12]) cylinder(d = 5, h = 12);
    }
    translate([g_wall, g_wall, g_floor]) cube([g_l, g_w, g_h]);
    for (x = [0, GL], y = [0, GW]) translate([x, y, g_h - 4]) cylinder(d = 2.5, h = 5);
    // Antennendraht-Durchführung
    translate([GL / 2, GW / 2, -13]) cylinder(d = 2.2, h = 20);
    // Leichtbau-Löcher im Boden (lassen die Mitte für das Röhrchen frei)
    for (x = [6, 16, 34, 44], y = [7, 19]) translate([g_wall + x, g_wall + y, -1]) cylinder(d = 7, h = g_floor + 2);
    // Schlitze für Kabelbinder 2,5 mm (Akku und Platine festzurren)
    for (x = [g_l * 0.3, g_l * 0.7], y = [-1, GW - g_wall - 1])
      translate([g_wall + x - 2, y, g_floor + 2]) cube([4, g_wall + 2, 2.2]);
  }
}

// ---------------------------------------------------------------- Groundplane-Nabe (Bodenstation)
// SMA-Einbaubuchse mittig, Strahler 8,2 cm nach oben, vier Radials 8,6 cm unter 45° nach unten.
module groundplane_hub() {
  difference() {
    union() {
      cylinder(d = 32, h = 6);
      // Lasche mit Schlitz für Kabelbinder / Klett am Stativ
      translate([-6, 14, 0]) cube([12, 14, 4]);
    }
    translate([0, 0, -1]) cylinder(d = sma_d, h = 8);
    for (a = [45 : 90 : 315]) rotate([0, 0, a]) translate([6, 0, 4]) rotate([0, 135, 0]) cylinder(d = 1.8, h = 25);
    translate([-4, 19, -1]) cube([8, 4, 6]);
  }
}

// ---------------------------------------------------------------- Mast-/Stativ-Adapter
// 1/4"-20-Mutter wird von oben eingepresst, Gehäuse per Klettband durch die Schlitze befestigt.
nut_af = 11.2;   // Schlüsselweite 7/16" + Spiel
nut_t  = 5.6;

module mast_adapter() {
  difference() {
    translate([-22, -22, 0]) cube([44, 44, 8]);
    translate([0, 0, -1]) cylinder(d = 6.8, h = 10);
    translate([0, 0, 8 - nut_t]) cylinder(d = nut_af / cos(30), h = nut_t + 1, $fn = 6);
    for (x = [-17, 14]) translate([x, -strap / 2, -1]) cube([3, strap, 10]);
  }
}

// ---------------------------------------------------------------- Lenker-Halter (Fahrrad, Ø 22–32 mm)
module bike_mount() {
  difference() {
    translate([-20, -15, 0]) cube([40, 30, 12]);
    // Mulde für den Lenker (Lenker liegt entlang x)
    translate([-25, 0, -11]) rotate([0, 90, 0]) cylinder(r = 16, h = 50);
    // Kanäle für Kabelbinder um den Lenker (quer zum Lenker)
    for (x = [-12, 12]) translate([x - 3, -16, 5]) cube([6, 32, 2.6]);
    // Schlitz für das Klettband des Gehäuses (oben, quer)
    translate([-strap / 2, -16, 9]) cube([strap, 32, 1.6]);
  }
}

// ---------------------------------------------------------------- Fessel-Haspel (2 gleiche Hälften, verkleben)
module tether_reel_half() {
  difference() {
    union() {
      cylinder(d = 80, h = 2.4);
      cylinder(d = 34, h = 11);
    }
    translate([0, 0, -1]) cylinder(d = 8.5, h = 14);      // Achse: M8-Schraube
    translate([28, 0, -1]) cylinder(d = 12, h = 5);       // Griffloch in der Flanke
    translate([0, 0, 7]) rotate([0, 90, 0]) cylinder(d = 2, h = 20); // Schnur-Ankerloch
  }
}

// ---------------------------------------------------------------- Auswahl
if (part == "case_bottom")          case_bottom();
else if (part == "case_lid")        case_lid();
else if (part == "gondola")         gondola();
else if (part == "groundplane_hub") groundplane_hub();
else if (part == "mast_adapter")    mast_adapter();
else if (part == "bike_mount")      bike_mount();
else if (part == "tether_reel_half") tether_reel_half();
else {
  case_bottom();
  translate([0, 60, 0])    case_lid();
  translate([90, 0, 12])   gondola();
  translate([110, 70, 0])  groundplane_hub();
  translate([170, 20, 0])  mast_adapter();
  translate([170, 90, 0])  bike_mount();
  translate([260, 40, 0])  tether_reel_half();
}
