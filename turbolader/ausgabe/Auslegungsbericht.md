# Auslegungsbericht Turbolader-Verdichterstufe

Erzeugt mit `generator.py` in 63 s. Alle Maße in mm, sofern nicht anders angegeben.

## Betriebspunkt

| Größe | Wert |
|---|---|
| Totaldruckverhältnis π_tt | **2,20** |
| Überdruck am Austritt (gegen 1,013 bar) | **1,22 bar** |
| Massenstrom | 0,107 kg/s (5,4 m³/min angesaugt) |
| Drehzahl | **122 421 1/min** |
| Umfangsgeschwindigkeit u2 | 385 m/s |
| Spezifische Drehzahl n_s | 0,85 |
| Antriebsleistung (Welle) | **10,3 kW** |
| Drehmoment | 0,80 Nm |
| Austrittstemperatur (total) | 115 °C |
| Angenommener Wirkungsgrad η_tt | 0,78 |

## Verdichterrad

| Größe | Wert |
|---|---|
| Außendurchmesser D2 | **60,00** |
| Induktor D1 (Spitze) / Nabe D1h | 33,13 / 11,40 |
| Trim (D1/D2)² | 30 |
| Austrittsbreite b2 | 3,38 |
| Axiale Länge (Vorderkante bis Austritt) | 19,20 |
| Schaufeln | 6 + 6 Zwischenschaufeln |
| Schaufelwinkel Eintritt Spitze / Nabe (gg. axial) | 56,5° / 27,3° |
| Rückneigung Austritt | 35,0° |
| Umschlingung Deck / Nabe | 68,9° / 68,9° |
| Schaufeldicke Spitze / Nabe / Fußverstärkung | 0,50 / 1,25 / 0,75 |
| Radscheibe / Bohrung | 2,10 / Ø6 |
| Minderleistungsfaktor (Wiesner) / Arbeitszahl | 0,841 / 0,645 |
| Relative Machzahl Eintritt Spitze | 0,74 |
| Absolute Machzahl Austritt | 0,72 |
| Strömungswinkel Austritt (gg. Umfang) | 23,5° |
| Werkstoff | EN AW-2618A T61 (AlCu2Mg1,5Ni), geschmiedet |
| Masse / Trägheitsmoment | 45,4 g / 12,79 kg·mm² |
| Schwerpunktabweichung (Modell) | 0,59 µm |

### Festigkeit (Richtwert, ersetzt keine FEM)

Vergleichsspannung ≈ 184 MPa bei u2 = 385 m/s; Rp0,2 = 330 MPa → **Sicherheit 1,80**. Grenz-Umfangsgeschwindigkeit ≈ 515 m/s (entspricht 164 076 1/min).

## Gehäuse

| Größe | Wert |
|---|---|
| Spitzenspalt / Rückspalt / Radialspalt | 0,30 / 0,36 / 0,48 |
| Schaufelloser Diffusor r3/r2, Breite | 1,60, 3,68 |
| Spirale A/R am Ende | 9,2 mm (0,36 in) |
| Spirale Endquerschnitt | Ø26,2 |
| Saugstutzen innen / Länge | Ø40,5 / 32,3 |
| Druckstutzen innen | Ø34,0 (≈ 59 m/s), Kegeldiffusor mittl. Halbwinkel 4,5° |
| Wandstärke | 3,0 |
| Werkstoff | EN AC-AlSi7Mg0,3 T6 (Guss) |
| Masse | 442 g |

Drehrichtung: gegen den Uhrzeigersinn, vom Einlass aus gesehen.

## Kollisions- und Spaltprüfung (am CAD-Modell)

| Paar | Überschneidung [mm³] | kleinster Abstand [mm] |
|---|---|---|
| Verdichterrad / Verdichtergehaeuse | 0,0000 | 0,300 |
| Verdichterrad / Rueckwand | 0,0000 | 0,300 |
| Verdichtergehaeuse / Rueckwand | 0,0000 | - |
| Welle / Rueckwand | 0,0000 | 0,300 |
| Welle / Verdichterrad | 0,0000 | - |
| Wellenmutter / Verdichterrad | 0,0000 | - |
| Wellenmutter / Verdichtergehaeuse | 0,0000 | 11,089 |

## Stückliste

| Pos | Benennung | Menge | Datei / Norm | Werkstoff | Masse |
|---|---|---|---|---|---|
| 1 | Verdichterrad | 1 | 01_Verdichterrad.stp | 2618-T61 | 45,4 g |
| 2 | Verdichtergehäuse | 1 | 02_Verdichtergehaeuse.stp | AlSi7Mg0.3 | 442 g |
| 3 | Rückwand | 1 | 03_Rueckwand.stp | AlSi7Mg0.3 | 139 g |
| 4 | Welle (Wellenstumpf) | 1 | 04_Welle.stp | 42CrMo4 | 34 g |
| 5 | Wellenmutter M6 (Rechtsgewinde) | 1 | 05_Wellenmutter.stp, ISO 4032 | Stahl 8 | 2,3 g |
| 6 | Zylinderschraube M5×12 | 6 | ISO 4762 | 8.8 | - |
| 7 | O-Ring 62,0×2,0 | 1 | ISO 3601 (nächste Normgröße) | FKM | - |

## Fertigungshinweise

- Zentrierung Rückwand im Gehäuse: Ø64,96 H7/g6, O-Ring-Nut 2,70 × 1,50.
- Gewinde im Gehäuse: M5, Kernloch Ø4.2, nutzbare Tiefe 7,5, auf Teilkreis Ø73,86. Im STEP sind nur Kernlöcher modelliert.
- Radbohrung Ø6 H6/g5 (oder Presspassung nach Drehzahl), Mutter mit Rechtsgewinde: zieht sich beim Hochlaufen fest.
- Verdichterrad auswuchten nach ISO 21940-11, Gütestufe G 1 oder besser, Rad und Welle zusammen.
- Schaufelfuß: Fußverstärkung ist modelliert; zusätzlich Ausrundung r ≥ 0,5 mm vorsehen.
- Deckkontur des Gehäuses auf Spitzenspalt 0,30 mm fertigen (Rundlauf ≤ 0,02 mm).
- Berstschutz: Erstinbetriebnahme nur hinter einer Schutzwand, Drehzahl langsam steigern.

## Hinweise

- Massenstrom aus der spezifischen Drehzahl berechnet.
- Diffusor auf r3/r2 = 1.60 vergrößert (Platz für Schrauben).

## Dateien

- `Turbolader_Verdichter_Baugruppe.stp`
- `01_Verdichterrad.stp`
- `02_Verdichtergehaeuse.stp`
- `03_Rueckwand.stp`
- `04_Welle.stp`
- `05_Wellenmutter.stp`
- `parameter_verwendet.json`
- `vorschau_baugruppe.png`
- `vorschau_halbschnitt.png`
- `vorschau_verdichterrad.png`
- `Auslegungsbericht.md`

## Grenzen des Modells

Eindimensionale Auslegung mit Erfahrungswerten (Wirkungsgrad, Minderleistung, Spannungsbeiwert). Kennfeld, Pumpgrenze und Festigkeit vor dem Bau mit CFD und FEM nachweisen.
