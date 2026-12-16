"""Alle Eingabeparameter des Turbolader-Verdichter-Generators.

Jeder Wert mit ``None`` wird aus der Auslegung (Thermodynamik + Faustregeln)
berechnet. Wird ein Wert gesetzt, überschreibt er die Berechnung.
Längen in mm, Winkel in Grad, sonst SI-Einheiten.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, fields, asdict
from typing import Optional


def _p(default, hilfe: str, einheit: str = "-", gruppe: str = "", auswahl=None):
    return field(default=default, metadata={"hilfe": hilfe, "einheit": einheit,
                                            "gruppe": gruppe, "auswahl": auswahl})


@dataclass
class Parameter:
    # ------------------------------------------------------------ Betriebspunkt
    druckverhaeltnis: float = _p(2.2, "Totaldruckverhältnis p02/p01 im Auslegungspunkt", "-", "Betriebspunkt")
    massenstrom: Optional[float] = _p(None, "Massenstrom; leer = 0,18 kg/s bzw. aus spez. Drehzahl, wenn D2 oder Drehzahl gesetzt", "kg/s", "Betriebspunkt")
    drehzahl: Optional[float] = _p(None, "Drehzahl; leer = aus D2 bzw. aus optimaler spez. Drehzahl", "1/min", "Betriebspunkt")
    d2: Optional[float] = _p(None, "Laufrad-Außendurchmesser (Hauptgröße); leer = berechnet", "mm", "Betriebspunkt")
    eintrittsdruck: float = _p(101325.0, "Totaldruck am Verdichtereintritt", "Pa", "Betriebspunkt")
    eintrittstemperatur: float = _p(293.15, "Totaltemperatur am Verdichtereintritt", "K", "Betriebspunkt")
    kappa: float = _p(1.4, "Isentropenexponent des Gases", "-", "Betriebspunkt")
    gaskonstante: float = _p(287.05, "Spezifische Gaskonstante", "J/(kg K)", "Betriebspunkt")

    # ------------------------------------------------------ Auslegungsannahmen
    wirkungsgrad: float = _p(0.78, "Isentroper Stufenwirkungsgrad total-total (Annahme)", "-", "Annahmen")
    wirkungsgrad_laufrad: float = _p(0.90, "Isentroper Laufradwirkungsgrad (Annahme)", "-", "Annahmen")
    durchflusszahl_austritt: float = _p(0.28, "c_m2/u2 am Laufradaustritt", "-", "Annahmen")
    spezifische_drehzahl: float = _p(0.85, "Spez. Drehzahl n_s = w*sqrt(Q1)/dh_is^0,75 (Optimum 0,6-0,9)", "-", "Annahmen")
    versperrung_austritt: float = _p(0.90, "Versperrungsfaktor am Austritt (Schaufeln + Grenzschicht)", "-", "Annahmen")
    inzidenz: float = _p(2.0, "Inzidenz an der Vorderkante (Strömungs- minus Schaufelwinkel)", "°", "Annahmen")
    auslassgeschwindigkeit: float = _p(60.0, "Zielgeschwindigkeit im Druckstutzen", "m/s", "Annahmen")

    # ------------------------------------------------------------------ Laufrad
    schaufeln: int = _p(6, "Anzahl Hauptschaufeln", "-", "Laufrad")
    zwischenschaufeln: int = _p(6, "Anzahl Zwischenschaufeln (Splitter), 0 = keine", "-", "Laufrad")
    rueckneigung: float = _p(35.0, "Schaufelrückneigung am Austritt (gegen radial)", "°", "Laufrad")
    nabenverhaeltnis: float = _p(0.30, "Mindest-Nabenverhältnis r_h1/r_s1 am Eintritt", "-", "Laufrad")
    induktor_max: float = _p(0.78, "Größtes zulässiges Verhältnis D1/D2 (Trim)", "-", "Laufrad")
    d1: Optional[float] = _p(None, "Induktor-Durchmesser (Schaufelspitze Eintritt); leer = min. Relativgeschwindigkeit", "mm", "Laufrad")
    b2: Optional[float] = _p(None, "Schaufelhöhe am Austritt; leer = aus Kontinuität", "mm", "Laufrad")
    axiallaenge: Optional[float] = _p(None, "Axiale Länge Vorderkante bis Austritt (Nabe); leer = 0,32*D2", "mm", "Laufrad")
    schaufeldicke_spitze: Optional[float] = _p(None, "Schaufeldicke an der Spitze; leer = max(0,5; 0,008*D2)", "mm", "Laufrad")
    schaufeldicke_nabe: Optional[float] = _p(None, "Schaufeldicke an der Nabe; leer = 2,5 * Spitze", "mm", "Laufrad")
    fussverstaerkung: Optional[float] = _p(None, "Zusätzliche Dicke am Schaufelfuß (wirkt wie Ausrundung); leer = 0,6 * Nabendicke", "mm", "Laufrad")
    zwischenschaufel_start: float = _p(0.30, "Beginn der Zwischenschaufel (Anteil der Meridianlänge)", "-", "Laufrad")
    austrittsneigung: float = _p(0.0, "Neigung (Rake) der Hinterkante gegen axial", "°", "Laufrad")
    radscheibe: Optional[float] = _p(None, "Dicke der Radscheibe am Außendurchmesser; leer = 0,035*D2", "mm", "Laufrad")
    wellendurchmesser: Optional[float] = _p(None, "Wellen-/Gewindedurchmesser (metrisch); leer = Norm >= 0,1*D2", "mm", "Laufrad")
    nabenlaenge_vorn: Optional[float] = _p(None, "Länge des Nabenzapfens vor der Vorderkante; leer = 0,06*D2", "mm", "Laufrad")
    regelflaeche: bool = _p(False, "Schaufeln als Regelfläche (flankenfräsbar), ohne Fußverstärkung", "ja/nein", "Laufrad")

    # ------------------------------------------------------------------- Spalte
    spitzenspalt: Optional[float] = _p(None, "Spalt Schaufelspitze-Gehäuse; leer = max(0,25; 0,005*D2)", "mm", "Spalte")
    rueckspalt: Optional[float] = _p(None, "Axialspalt Radrücken-Rückwand; leer = max(0,3; 0,006*D2)", "mm", "Spalte")
    radialspalt: Optional[float] = _p(None, "Radialspalt Radscheibe-Rückwandtasche; leer = max(0,4; 0,008*D2)", "mm", "Spalte")

    # ------------------------------------------------------------------ Gehäuse
    diffusor_verhaeltnis: float = _p(1.55, "Außenradius des schaufellosen Diffusors r3/r2", "-", "Gehäuse")
    spirale_faktor: float = _p(1.0, "Skalierung der Spiralquerschnitte (1 = Drallerhaltung)", "-", "Gehäuse")
    spirale_ar: Optional[float] = _p(None, "A/R der Spirale am Ende (360°); leer = berechnet", "mm", "Gehäuse")
    wandstaerke: Optional[float] = _p(None, "Wandstärke Gehäuse; leer = max(3; 0,05*D2)", "mm", "Gehäuse")
    einlass_durchmesser: Optional[float] = _p(None, "Innendurchmesser Saugstutzen; leer = 1,2 * Induktor", "mm", "Gehäuse")
    einlass_laenge: Optional[float] = _p(None, "Länge Saugstutzen ab Vorderkante; leer = 0,5*D2", "mm", "Gehäuse")
    auslass_durchmesser: Optional[float] = _p(None, "Innendurchmesser Druckstutzen; leer = aus Zielgeschwindigkeit", "mm", "Gehäuse")
    auslass_kegelwinkel: float = _p(4.5, "Mittlerer halber Öffnungswinkel des Austrittsdiffusors (glatter Verlauf)", "°", "Gehäuse")
    drehrichtung: str = _p("gegen_uhrzeiger", "Drehrichtung, vom Einlass aus gesehen", "-", "Gehäuse",
                           ["gegen_uhrzeiger", "uhrzeiger"])

    # ------------------------------------------------------ Rückwand / Welle
    schrauben_anzahl: int = _p(6, "Anzahl Schrauben Rückwand-Gehäuse", "-", "Rückwand")
    schrauben_groesse: Optional[int] = _p(None, "Schraubengröße M..; leer = nach Baugröße", "mm", "Rückwand")
    oring_schnur: Optional[float] = _p(None, "Schnurstärke O-Ring am Zentrierbund; leer = nach Baugröße", "mm", "Rückwand")
    wellenlaenge_hinten: Optional[float] = _p(None, "Wellenüberstand hinter der Rückwand; leer = 0,5*D2", "mm", "Welle")

    # --------------------------------------------------------------- Werkstoffe
    werkstoff_rad: str = _p("2618-T61", "Werkstoff Verdichterrad", "-", "Werkstoffe",
                            ["2618-T61", "7075-T6", "AlSi10Mg-AM", "Ti6Al4V", "17-4PH"])
    werkstoff_gehaeuse: str = _p("AlSi7Mg0.3", "Werkstoff Gehäuse und Rückwand", "-", "Werkstoffe",
                                 ["AlSi7Mg0.3", "EN-AW-6082", "AlSi10Mg-AM"])

    # ------------------------------------------------------------------- Farben
    farbe_rad: str = _p("#ccd1db", "Farbe Verdichterrad im STEP (Hex #rrggbb)", "-", "Farben")
    farbe_gehaeuse: str = _p("#8c99ab", "Farbe Verdichtergehäuse im STEP (Hex #rrggbb)", "-", "Farben")
    farbe_rueckwand: str = _p("#667385", "Farbe Rückwand im STEP (Hex #rrggbb)", "-", "Farben")
    farbe_welle: str = _p("#4d4d54", "Farbe Welle im STEP (Hex #rrggbb)", "-", "Farben")
    farbe_mutter: str = _p("#bf9e40", "Farbe Wellenmutter im STEP (Hex #rrggbb)", "-", "Farben")

    # ------------------------------------------------------------------ Ausgabe
    feinheit: int = _p(64, "Stützpunkte je Schaufelprofil (Genauigkeit der Flächen)", "-", "Ausgabe")

    # --------------------------------------------------------------------------
    @classmethod
    def aus_json(cls, pfad: str) -> "Parameter":
        with open(pfad, encoding="utf-8") as f:
            daten = json.load(f)
        bekannt = {f.name for f in fields(cls)}
        fremd = set(daten) - bekannt
        if fremd:
            raise ValueError(f"Unbekannte Parameter in {pfad}: {', '.join(sorted(fremd))}")
        return cls(**daten)

    def als_dict(self) -> dict:
        return asdict(self)
