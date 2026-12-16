# Turbolader-Verdichter-Generator

Erzeugt eine komplett ausgelegte Radialverdichterstufe (Verdichterseite eines Turboladers)
als STEP – jedes Teil einzeln und als Baugruppe:

| Datei | Teil |
|---|---|
| `Turbolader_Verdichter_Baugruppe.stp` | alle Teile, eingebaut, mit Namen und Farben |
| `01_Verdichterrad.stp` | offenes Rad, Haupt- und Zwischenschaufeln, rückgekrümmt |
| `02_Verdichtergehaeuse.stp` | Saugstutzen, Deckkontur, Diffusor, Spirale, Druckstutzen, Gewindelöcher |
| `03_Rueckwand.stp` | Dichtplatte mit Radtasche, Zentrierbund, O-Ring-Nut, Schraubenflansch |
| `04_Welle.stp` | Wellenstumpf mit Schulter |
| `05_Wellenmutter.stp` | Sechskantmutter ISO 4032 |

Dazu `Auslegungsbericht.md` (Betriebspunkt, Leistung, Machzahlen, Festigkeit, Massen,
Kollisionsprüfung, Stückliste, Fertigungshinweise) und Vorschaubilder.

## Starten

```
pip install cadquery
python generator.py --d2 60
```

Windows: `start.bat --d2 60` (installiert CadQuery beim ersten Start).
Laufzeit 1–3 Minuten. Ergebnis im Ordner `ausgabe/` (ändern mit `--ausgabe ordner`).

## HTML-Version mit freier Farbwahl

`generator.html` im Browser öffnen (Internet nötig für die 3D-Bibliothek), keine Installation.

- gleiche Auslegung wie `auslegung.py`, Modell aller fünf Teile in 3D (drehen, zoomen)
- Farbe und Oberfläche je Teil frei wählbar, Farbschemata, Hintergrundfarbe
- Halbschnitt, Explosionsansicht, Spaltprüfung, Massen, Bericht
- Export: STEP-Baugruppe und Einzelteile mit Farben, STL, ZIP mit allem, Bild (PNG)
- STEP/STL aus dem Browser sind Netzmodelle (Dreiecke). Exakte Flächen: „Parameter (JSON)“
  speichern und `python generator.py --parameter parameter_verwendet.json` – die gewählten
  Farben werden übernommen.

## Farben

Jedes Teil hat einen Farbparameter (Hex `#rrggbb`), z. B.
`python generator.py --farbe_gehaeuse "#c8371e" --farbe_rad "#d6d9de"`.
Parameter: `farbe_rad`, `farbe_gehaeuse`, `farbe_rueckwand`, `farbe_welle`, `farbe_mutter`.

## Größe und Betriebspunkt

Die Baugröße folgt aus diesen Werten (alles andere wird ausgelegt):

| Vorgabe | Ergebnis |
|---|---|
| `--d2 60` | Drehzahl und Massenstrom passend zum Druckverhältnis |
| `--druckverhaeltnis 2.5 --massenstrom 0.25` | D2 und Drehzahl (optimale spez. Drehzahl) |
| `--drehzahl 100000 --massenstrom 0.2` | D2 |
| `--d2 80 --drehzahl 90000` | Druckverhältnis wird berechnet |

Wichtige weitere Parameter: `--schaufeln`, `--zwischenschaufeln`, `--rueckneigung`,
`--werkstoff_rad` (2618-T61, 7075-T6, AlSi10Mg-AM, Ti6Al4V, 17-4PH), `--drehrichtung`,
`--spitzenspalt`, `--wandstaerke`, `--einlass_durchmesser`, `--auslass_durchmesser`,
`--regelflaeche` (flankenfräsbare Schaufeln).

Alle Parameter mit Erklärung: `python generator.py --liste`
Parameter aus Datei: `python generator.py --parameter beispiel_parameter.json`

Jeder Geometriewert, der leer bleibt, wird berechnet; ein gesetzter Wert überschreibt die Rechnung.

## Koordinaten

z = Drehachse, positiv zum Einlass. z = 0 ist die hintere Diffusorwand. Einheit mm.

## Grenzen

1D-Auslegung mit Erfahrungswerten. Vor dem Bau Kennfeld (CFD) und Festigkeit (FEM) nachweisen.
Die Turbinenseite ist nicht enthalten. Gewinde sind nur als Kernlöcher modelliert.
Ein berstendes Verdichterrad ist lebensgefährlich: Erstlauf nur hinter einem Berstschutz.
