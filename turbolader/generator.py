#!/usr/bin/env python3
"""Turbolader-Verdichter-Generator.

Erzeugt aus wenigen Parametern (Druckverhältnis, Massenstrom, Drehzahl oder
Laufraddurchmesser) eine komplette, ausgelegte Verdichterstufe als STEP:
Verdichterrad, Spiralgehäuse, Rückwand, Welle, Wellenmutter - einzeln und als
Baugruppe - plus Auslegungsbericht und Vorschaubilder.

Beispiele:
    python generator.py                          # Standardauslegung
    python generator.py --d2 60                  # Baugröße über Laufraddurchmesser
    python generator.py --druckverhaeltnis 2.8 --massenstrom 0.25
    python generator.py --d2 80 --drehzahl 90000 # Druckverhältnis wird berechnet
    python generator.py --parameter meine_werte.json --ausgabe ausgabe_80mm
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import typing
from dataclasses import fields

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)

from parameter import Parameter  # noqa: E402
from auslegung import Auslegung, METRISCH, DICHTE_STAHL  # noqa: E402

# Teil -> Farbparameter (Hex #rrggbb, frei wählbar, auch im HTML-Generator)
FARB_PARAMETER = {
    "Verdichterrad": "farbe_rad",
    "Verdichtergehaeuse": "farbe_gehaeuse",
    "Rueckwand": "farbe_rueckwand",
    "Welle": "farbe_welle",
    "Wellenmutter": "farbe_mutter",
}


def hex_farbe(text: str) -> tuple[float, float, float]:
    """'#rrggbb' oder 'rrggbb' -> (r, g, b) im Bereich 0..1."""
    h = str(text).strip().lstrip("#")
    if len(h) != 6 or any(c not in "0123456789abcdefABCDEF" for c in h):
        raise ValueError(f"Ungültige Farbe '{text}': erwartet wird #rrggbb, z. B. #c8371e.")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def farben(p: Parameter) -> dict[str, tuple[float, float, float]]:
    return {teil: hex_farbe(getattr(p, name)) for teil, name in FARB_PARAMETER.items()}


def _cli() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Turbolader-Verdichter-Generator (STEP)",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("--parameter", help="JSON-Datei mit Parametern (Befehlszeile hat Vorrang)")
    ap.add_argument("--ausgabe", default=os.path.join(HIER, "ausgabe"), help="Ausgabeordner")
    ap.add_argument("--keine-vorschau", action="store_true", help="keine PNG-Vorschaubilder")
    ap.add_argument("--liste", action="store_true", help="alle Parameter mit Erklärung anzeigen")
    hints = typing.get_type_hints(Parameter)
    for f in fields(Parameter):
        md = f.metadata
        typ = hints[f.name]
        hilfe = f"{md['hilfe']} [{md['einheit']}] (Standard: {f.default})"
        if typ is bool:
            ap.add_argument(f"--{f.name}", action="store_true", default=None, help=hilfe)
        else:
            basis = typing.get_args(typ)[0] if typing.get_origin(typ) is typing.Union else typ
            ap.add_argument(f"--{f.name}", type=basis, default=None, choices=md.get("auswahl"), help=hilfe)
    return ap


def _liste():
    hints = typing.get_type_hints(Parameter)
    gruppe = None
    for f in fields(Parameter):
        md = f.metadata
        if md["gruppe"] != gruppe:
            gruppe = md["gruppe"]
            print(f"\n[{gruppe}]")
        std = "berechnet" if f.default is None else f.default
        print(f"  --{f.name:<26} {md['hilfe']} [{md['einheit']}]  Standard: {std}")
        if md.get("auswahl"):
            print(f"  {'':<28} Auswahl: {', '.join(md['auswahl'])}")
    del hints


def massen(shape, dichte):
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    from OCP.gp import gp_Ax1, gp_Pnt, gp_Dir
    pr = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, pr)
    vol = pr.Mass()                                      # mm³
    j = pr.MomentOfInertia(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)))  # mm^5
    c = pr.CentreOfMass()
    m = vol * 1e-9 * dichte
    return dict(volumen=vol, masse=m, traegheit=j * 1e-15 * dichte, schwerpunkt=(c.X(), c.Y(), c.Z()),
                exzentrizitaet=math.hypot(c.X(), c.Y()))


def z(x: float, nk: int = 2) -> str:
    """Zahl im deutschen Format: Dezimalkomma, schmales Leerzeichen als Tausendertrenner."""
    s = f"{x:,.{nk}f}"
    return s.replace(",", "\u202f").replace(".", ",")


def _std_laenge(l_min, l_max):
    for l in (6, 8, 10, 12, 14, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80):
        if l_min - 1e-9 <= l <= l_max + 1e-9:
            return l
    return round(l_min)


def bericht(a: Auslegung, teile: dict, pruef: dict, pfad: str, dateien: list[str], dauer: float):
    p = a.p
    rad_m = teile["Verdichterrad"]["m"]
    L = []
    w = L.append
    w("# Auslegungsbericht Turbolader-Verdichterstufe\n")
    w(f"Erzeugt mit `generator.py` in {z(dauer, 0)} s. Alle Maße in mm, sofern nicht anders angegeben.\n")
    if a.warnungen:
        w("## ⚠ Warnungen\n")
        for x in a.warnungen:
            w(f"- {x}")
        w("")
    w("## Betriebspunkt\n")
    w("| Größe | Wert |\n|---|---|")
    w(f"| Totaldruckverhältnis π_tt | **{z(a.pi_tt, 2)}** |")
    w(f"| Überdruck am Austritt (gegen {z(p.eintrittsdruck / 1e5, 3)} bar) | **{z((a.p02 - p.eintrittsdruck) / 1e5, 2)} bar** |")
    w(f"| Massenstrom | {z(a.mdot, 3)} kg/s ({z(a.mdot / a.rho01 * 60, 1)} m³/min angesaugt) |")
    w(f"| Drehzahl | **{z(a.n, 0)} 1/min** |")
    w(f"| Umfangsgeschwindigkeit u2 | {z(a.u2, 0)} m/s |")
    w(f"| Spezifische Drehzahl n_s | {z(a.ns, 2)} |")
    w(f"| Antriebsleistung (Welle) | **{z(a.leistung / 1000, 1)} kW** |")
    w(f"| Drehmoment | {z(a.moment, 2)} Nm |")
    w(f"| Austrittstemperatur (total) | {z(a.T02 - 273.15, 0)} °C |")
    w(f"| Angenommener Wirkungsgrad η_tt | {z(p.wirkungsgrad, 2)} |\n")
    w("## Verdichterrad\n")
    w("| Größe | Wert |\n|---|---|")
    w(f"| Außendurchmesser D2 | **{z(a.d2, 2)}** |")
    w(f"| Induktor D1 (Spitze) / Nabe D1h | {z(2 * a.r_s1, 2)} / {z(2 * a.r_h1, 2)} |")
    w(f"| Trim (D1/D2)² | {z(a.trim, 0)} |")
    w(f"| Austrittsbreite b2 | {z(a.b2, 2)} |")
    w(f"| Axiale Länge (Vorderkante bis Austritt) | {z(a.l_ax, 2)} |")
    w(f"| Schaufeln | {p.schaufeln} + {p.zwischenschaufeln} Zwischenschaufeln |")
    w(f"| Schaufelwinkel Eintritt Spitze / Nabe (gg. axial) | {z(a.beta1s, 1)}° / {z(a.beta1h, 1)}° |")
    w(f"| Rückneigung Austritt | {z(a.beta2, 1)}° |")
    w(f"| Umschlingung Deck / Nabe | {z(a.umschlingung_deck, 1)}° / {z(a.umschlingung_nabe, 1)}° |")
    w(f"| Schaufeldicke Spitze / Nabe / Fußverstärkung | {z(a.t_spitze, 2)} / {z(a.t_nabe, 2)} / {z(a.fuss, 2)} |")
    w(f"| Radscheibe / Bohrung | {z(a.t_scheibe, 2)} / Ø{a.d_welle} |")
    w(f"| Minderleistungsfaktor (Wiesner) / Arbeitszahl | {z(a.minderleistung, 3)} / {z(a.arbeitszahl, 3)} |")
    w(f"| Relative Machzahl Eintritt Spitze | {z(a.Mw1s, 2)} |")
    w(f"| Absolute Machzahl Austritt | {z(a.M2, 2)} |")
    w(f"| Strömungswinkel Austritt (gg. Umfang) | {z(a.alpha2, 1)}° |")
    w(f"| Werkstoff | {a.werkstoff_rad_name} |")
    w(f"| Masse / Trägheitsmoment | {z(rad_m['masse'] * 1000, 1)} g / {z(rad_m['traegheit'] * 1e6, 2)} kg·mm² |")
    w(f"| Schwerpunktabweichung (Modell) | {z(rad_m['exzentrizitaet'] * 1000, 2)} µm |\n")
    w("### Festigkeit (Richtwert, ersetzt keine FEM)\n")
    w(f"Vergleichsspannung ≈ {z(a.sigma_ref / 1e6, 0)} MPa bei u2 = {z(a.u2, 0)} m/s; "
      f"Rp0,2 = {z(a.rp02_rad / 1e6, 0)} MPa → **Sicherheit {z(a.sicherheit, 2)}**. "
      f"Grenz-Umfangsgeschwindigkeit ≈ {z(a.u2_grenz, 0)} m/s "
      f"(entspricht {z(a.u2_grenz * 60 / (math.pi * a.d2 / 1000), 0)} 1/min).\n")
    w("## Gehäuse\n")
    w("| Größe | Wert |\n|---|---|")
    w(f"| Spitzenspalt / Rückspalt / Radialspalt | {z(a.spitzenspalt, 2)} / {z(a.rueckspalt, 2)} / {z(a.radialspalt, 2)} |")
    w(f"| Schaufelloser Diffusor r3/r2, Breite | {z(a.r3 / a.r2, 2)}, {z(a.z_diff, 2)} |")
    w(f"| Spirale A/R am Ende | {z(a.spirale.ar_360, 1)} mm ({z(a.spirale.ar_360 / 25.4, 2)} in) |")
    w(f"| Spirale Endquerschnitt | Ø{z(2 * a.R_end, 1)} |")
    w(f"| Saugstutzen innen / Länge | Ø{z(2 * a.r_ein, 1)} / {z(a.z_einlass - a.l_ax, 1)} |")
    w(f"| Druckstutzen innen | Ø{z(2 * a.r_aus, 1)} (≈ {z(a.c_aus, 0)} m/s), Kegeldiffusor mittl. Halbwinkel {z(p.auslass_kegelwinkel, 1)}° |")
    w(f"| Wandstärke | {z(a.wand, 1)} |")
    w(f"| Werkstoff | {a.werkstoff_geh_name} |")
    w(f"| Masse | {z(teile['Verdichtergehaeuse']['m']['masse'] * 1000, 0)} g |\n")
    rich = "gegen den Uhrzeigersinn" if p.drehrichtung == "gegen_uhrzeiger" else "im Uhrzeigersinn"
    gew = "Rechtsgewinde" if p.drehrichtung == "gegen_uhrzeiger" else "Linksgewinde"
    w(f"Drehrichtung: {rich}, vom Einlass aus gesehen.\n")
    w("## Kollisions- und Spaltprüfung (am CAD-Modell)\n")
    w("| Paar | Überschneidung [mm³] | kleinster Abstand [mm] |\n|---|---|---|")
    for k, (v, d) in pruef.items():
        w(f"| {k} | {z(v, 4)} | {'-' if d is None else f'{z(d, 3)}'} |")
    w("")
    w("## Stückliste\n")
    l_schr = _std_laenge(a.h_flansch + 1.2 * a.m_schraube, a.h_flansch + a.gewindetiefe - 0.5)
    di = 2 * (a.r_zentrier - a.nut_tiefe)
    w("| Pos | Benennung | Menge | Datei / Norm | Werkstoff | Masse |\n|---|---|---|---|---|---|")
    w(f"| 1 | Verdichterrad | 1 | 01_Verdichterrad.stp | {p.werkstoff_rad} | {z(rad_m['masse'] * 1000, 1)} g |")
    w(f"| 2 | Verdichtergehäuse | 1 | 02_Verdichtergehaeuse.stp | {p.werkstoff_gehaeuse} | {z(teile['Verdichtergehaeuse']['m']['masse'] * 1000, 0)} g |")
    w(f"| 3 | Rückwand | 1 | 03_Rueckwand.stp | {p.werkstoff_gehaeuse} | {z(teile['Rueckwand']['m']['masse'] * 1000, 0)} g |")
    w(f"| 4 | Welle (Wellenstumpf) | 1 | 04_Welle.stp | 42CrMo4 | {z(teile['Welle']['m']['masse'] * 1000, 0)} g |")
    w(f"| 5 | Wellenmutter M{a.d_welle} ({gew}) | 1 | 05_Wellenmutter.stp, ISO 4032 | Stahl 8 | {z(teile['Wellenmutter']['m']['masse'] * 1000, 1)} g |")
    w(f"| 6 | Zylinderschraube M{a.m_schraube}×{l_schr} | {p.schrauben_anzahl} | ISO 4762 | 8.8 | - |")
    w(f"| 7 | O-Ring {z(di, 1)}×{z(a.oring, 1)} | 1 | ISO 3601 (nächste Normgröße) | FKM | - |\n")
    w("## Farben (STEP)\n")
    for teil, name in FARB_PARAMETER.items():
        w(f"- {teil}: `{getattr(p, name)}`")
    w("")
    w("## Fertigungshinweise\n")
    w(f"- Zentrierung Rückwand im Gehäuse: Ø{z(2 * a.r_zentrier, 2)} H7/g6, O-Ring-Nut {z(a.nut_breite, 2)} × {z(a.nut_tiefe, 2)}.")
    w(f"- Gewinde im Gehäuse: M{a.m_schraube}, Kernloch Ø{a.kernloch}, nutzbare Tiefe {z(a.gewindetiefe, 1)}, "
      f"auf Teilkreis Ø{z(2 * a.r_schraubenkreis, 2)}. Im STEP sind nur Kernlöcher modelliert.")
    w(f"- Radbohrung Ø{a.d_welle} H6/g5 (oder Presspassung nach Drehzahl), Mutter mit {gew}: zieht sich beim Hochlaufen fest.")
    w("- Verdichterrad auswuchten nach ISO 21940-11, Gütestufe G 1 oder besser, Rad und Welle zusammen.")
    w("- Schaufelfuß: Fußverstärkung ist modelliert; zusätzlich Ausrundung r ≥ 0,5 mm vorsehen.")
    w(f"- Deckkontur des Gehäuses auf Spitzenspalt {z(a.spitzenspalt, 2)} mm fertigen (Rundlauf ≤ 0,02 mm).")
    w("- Berstschutz: Erstinbetriebnahme nur hinter einer Schutzwand, Drehzahl langsam steigern.\n")
    if a.hinweise:
        w("## Hinweise\n")
        for x in a.hinweise:
            w(f"- {x}")
        w("")
    w("## Dateien\n")
    for d in dateien:
        w(f"- `{d}`")
    w("\n## Grenzen des Modells\n")
    w("Eindimensionale Auslegung mit Erfahrungswerten (Wirkungsgrad, Minderleistung, Spannungsbeiwert). "
      "Kennfeld, Pumpgrenze und Festigkeit vor dem Bau mit CFD und FEM nachweisen.")
    with open(pfad, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def main(argv=None):
    ap = _cli()
    args = ap.parse_args(argv)
    if args.liste:
        _liste()
        return 0
    p = Parameter.aus_json(args.parameter) if args.parameter else Parameter()
    for f in fields(Parameter):
        v = getattr(args, f.name)
        if v is not None:
            setattr(p, f.name, v)

    FARBEN = farben(p)                               # früh prüfen, bevor die lange CAD-Erzeugung startet

    import cadquery as cq
    from verdichterrad import erstelle_verdichterrad
    from gehaeuse import erstelle_gehaeuse
    from teile import erstelle_rueckwand, erstelle_welle, erstelle_mutter

    t0 = time.time()
    a = Auslegung(p)
    print(f"Auslegung: D2 = {a.d2:.2f} mm, n = {a.n:.0f} 1/min, π = {a.pi_tt:.2f}, "
          f"ṁ = {a.mdot:.3f} kg/s, P = {a.leistung / 1000:.1f} kW")
    print("Erzeuge Verdichterrad ...")
    rad, bs = erstelle_verdichterrad(a)
    a.umschlingung_deck, a.umschlingung_nabe = bs.umschlingung_deck, bs.umschlingung_nabe
    print("Erzeuge Gehäuse ...")
    geh = erstelle_gehaeuse(a)
    print("Erzeuge Rückwand, Welle, Mutter ...")
    rw = erstelle_rueckwand(a)
    welle = erstelle_welle(a)
    mutter = erstelle_mutter(a)
    if p.drehrichtung == "uhrzeiger":
        rad = rad.mirror("XZ")
        geh = geh.mirror("XZ")

    teile = {
        "Verdichterrad": dict(s=rad, rho=a.dichte_rad),
        "Verdichtergehaeuse": dict(s=geh, rho=a.dichte_geh),
        "Rueckwand": dict(s=rw, rho=a.dichte_geh),
        "Welle": dict(s=welle, rho=DICHTE_STAHL),
        "Wellenmutter": dict(s=mutter, rho=DICHTE_STAHL),
    }
    for name, t in teile.items():
        if not t["s"].isValid():
            a.warnungen.append(f"CAD: {name} ist kein gültiger Volumenkörper.")
        t["m"] = massen(t["s"], t["rho"])

    print("Prüfe Kollisionen und Spalte ...")
    pruef = {}
    paare = [("Verdichterrad", "Verdichtergehaeuse", True), ("Verdichterrad", "Rueckwand", True),
             ("Verdichtergehaeuse", "Rueckwand", False), ("Welle", "Rueckwand", True),
             ("Welle", "Verdichterrad", False), ("Wellenmutter", "Verdichterrad", False),
             ("Wellenmutter", "Verdichtergehaeuse", True)]
    for n1, n2, abstand in paare:
        s1, s2 = teile[n1]["s"], teile[n2]["s"]
        v = s1.intersect(s2).Volume()
        d = s1.distance(s2) if abstand else None
        pruef[f"{n1} / {n2}"] = (v, d)
        if v > 1e-3:
            a.warnungen.append(f"Kollision {n1} / {n2}: {v:.3f} mm³")

    os.makedirs(args.ausgabe, exist_ok=True)
    dateien = []
    baugruppe = cq.Assembly(name="Turbolader_Verdichter")
    for i, (name, t) in enumerate(teile.items(), start=1):
        farbe = cq.Color(*FARBEN[name])
        einzel = cq.Assembly(t["s"], name=name, color=farbe)
        datei = f"{i:02d}_{name}.stp"
        einzel.export(os.path.join(args.ausgabe, datei), exportType="STEP")
        dateien.append(datei)
        baugruppe.add(t["s"], name=f"{i:02d}_{name}", color=farbe)
    datei = "Turbolader_Verdichter_Baugruppe.stp"
    baugruppe.export(os.path.join(args.ausgabe, datei), exportType="STEP")
    dateien.insert(0, datei)

    with open(os.path.join(args.ausgabe, "parameter_verwendet.json"), "w", encoding="utf-8") as f:
        json.dump(p.als_dict(), f, indent=2, ensure_ascii=False)
    dateien.append("parameter_verwendet.json")

    if not args.keine_vorschau:
        print("Erzeuge Vorschaubilder ...")
        try:
            import vorschau
            liste = [(t["s"], FARBEN[n]) for n, t in teile.items()]
            r = a.r3 + 2 * a.R_end
            ok = vorschau.bild(liste, os.path.join(args.ausgabe, "vorschau_baugruppe.png"),
                               (1.6 * r, -2.2 * r, 2.0 * r), (0, 0, 0))
            if ok:
                schnitt = [(vorschau.halbschnitt(t["s"]), FARBEN[n]) for n, t in teile.items()]
                vorschau.bild(schnitt, os.path.join(args.ausgabe, "vorschau_halbschnitt.png"),
                              (0.9 * r, 3.0 * r, 0.6 * r), (0, 0, 0.1 * a.l_ax))
                vorschau.bild([(rad, FARBEN["Verdichterrad"])], os.path.join(args.ausgabe, "vorschau_verdichterrad.png"),
                              (1.2 * a.d2, -1.6 * a.d2, 1.6 * a.d2), (0, 0, 0.3 * a.l_ax), toleranz=0.02)
                dateien += ["vorschau_baugruppe.png", "vorschau_halbschnitt.png", "vorschau_verdichterrad.png"]
            else:
                print("  VTK nicht verfügbar - keine Vorschaubilder.")
        except Exception as e:                     # Vorschau ist optional
            print(f"  Vorschau nicht möglich: {e}")

    dateien.append("Auslegungsbericht.md")
    bericht(a, teile, pruef, os.path.join(args.ausgabe, "Auslegungsbericht.md"), dateien, time.time() - t0)
    print(f"Fertig in {time.time() - t0:.0f} s -> {os.path.abspath(args.ausgabe)}")
    for x in a.warnungen:
        print(f"  WARNUNG: {x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
