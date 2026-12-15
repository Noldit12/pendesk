"""Eindimensionale Auslegung der Radialverdichterstufe.

Liefert aus dem Betriebspunkt alle Hauptabmessungen für die CAD-Geometrie
(Laufrad, Gehäuse mit Spirale, Rückwand, Welle, Mutter) und die Kennwerte
für den Bericht. Verfahren: Euler-Gleichung mit Minderleistung nach Wiesner,
Induktor auf minimale relative Spitzengeschwindigkeit, Spirale nach
Drallerhaltung (A/R), Festigkeit als Richtwert über die Umfangsgeschwindigkeit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from parameter import Parameter

# Metrisches Regelgewinde: d, Schlüsselweite (ISO 4032), Mutterhöhe, Kernloch, Durchgangsloch (mittel)
METRISCH = {
    4: (7.0, 3.2, 3.3, 4.5),
    5: (8.0, 4.7, 4.2, 5.5),
    6: (10.0, 5.2, 5.0, 6.6),
    8: (13.0, 6.8, 6.8, 9.0),
    10: (16.0, 8.4, 8.5, 11.0),
    12: (18.0, 10.8, 10.2, 13.5),
    14: (21.0, 12.8, 12.0, 15.5),
    16: (24.0, 14.8, 14.0, 17.5),
    20: (30.0, 18.0, 17.5, 22.0),
}

WERKSTOFFE_RAD = {
    "2618-T61": ("EN AW-2618A T61 (AlCu2Mg1,5Ni), geschmiedet", 2760.0, 330e6),
    "7075-T6": ("EN AW-7075 T6 (AlZn5,5MgCu)", 2810.0, 400e6),
    "AlSi10Mg-AM": ("AlSi10Mg, 3D-Druck (LPBF), spannungsarmgeglüht", 2670.0, 200e6),
    "Ti6Al4V": ("Ti-6Al-4V (3.7165)", 4430.0, 830e6),
    "17-4PH": ("X5CrNiCuNb16-4 (17-4PH, H1025)", 7800.0, 1000e6),
}
WERKSTOFFE_GEH = {
    "AlSi7Mg0.3": ("EN AC-AlSi7Mg0,3 T6 (Guss)", 2680.0),
    "EN-AW-6082": ("EN AW-6082 T6 (aus dem Vollen)", 2700.0),
    "AlSi10Mg-AM": ("AlSi10Mg, 3D-Druck (LPBF)", 2670.0),
}
DICHTE_STAHL = 7850.0
# Spannungsbeiwert offenes Verdichterrad mit Radscheibe: sigma_max ~ K * rho * u2^2 (Richtwert)
K_SPANNUNG = 0.45


def _metrisch_ab(d_min: float) -> int:
    for d in sorted(METRISCH):
        if d >= d_min - 1e-9:
            return d
    return max(METRISCH)


@dataclass
class Spirale:
    r3: float        # Radius Diffusoraustritt = innerster Punkt der Spirale  [mm]
    z_c: float       # Axiale Lage der Querschnittsmittelpunkte                  [mm]
    exz: float       # Mittelpunkt bei r3 + exz*R
    r_min: float     # Kleinster Querschnittsradius (Zunge)                      [mm]
    ar_360: float    # A/R am Spiralende                                         [mm]
    theta_start: float

    def radius(self, theta_grad: float) -> float:
        ar = self.ar_360 * max(theta_grad, 0.0) / 360.0
        e = self.exz
        r = (ar * e + math.sqrt((ar * e) ** 2 + 4.0 * math.pi * ar * self.r3)) / (2.0 * math.pi) if ar > 0 else 0.0
        return (r ** 4 + self.r_min ** 4) ** 0.25

    def mitte(self, theta_grad: float) -> float:
        return self.r3 + self.exz * self.radius(theta_grad)


class Auslegung:
    """Alle berechneten Größen. Längen in mm, Winkel in Grad (wo nicht anders vermerkt)."""

    def __init__(self, p: Parameter):
        self.p = p
        self.warnungen: list[str] = []
        self.hinweise: list[str] = []
        self._thermodynamik()
        self._laufrad()
        self._gehaeuse()
        self._rueckwand_welle()

    # ----------------------------------------------------------------------
    def _thermodynamik(self):
        p = self.p
        k, R = p.kappa, p.gaskonstante
        self.cp = cp = k * R / (k - 1.0)
        kx = (k - 1.0) / k
        T01, p01 = p.eintrittstemperatur, p.eintrittsdruck
        self.rho01 = p01 / (R * T01)
        self.a01 = math.sqrt(k * R * T01)

        b2b = math.radians(p.rueckneigung)
        z2 = p.schaufeln + p.zwischenschaufeln
        self.minderleistung = 1.0 - math.sqrt(math.cos(b2b)) / z2 ** 0.7       # Wiesner
        self.arbeitszahl = self.minderleistung - p.durchflusszahl_austritt * math.tan(b2b)  # c_u2/u2
        if self.arbeitszahl <= 0.2:
            raise ValueError("Arbeitszahl zu klein: Rückneigung oder Durchflusszahl verringern.")

        d2 = p.d2 / 1000.0 if p.d2 else None
        n = p.drehzahl
        mdot = p.massenstrom
        if d2 and n:
            self.u2 = math.pi * d2 * n / 60.0
            self.dh = self.arbeitszahl * self.u2 ** 2
            self.dh_is = p.wirkungsgrad * self.dh
            self.pi_tt = (1.0 + self.dh_is / (cp * T01)) ** (1.0 / kx)
            self.hinweise.append("D2 und Drehzahl vorgegeben: Druckverhältnis wurde daraus berechnet "
                                 f"(Vorgabe {p.druckverhaeltnis:.2f} ignoriert).")
        else:
            self.pi_tt = p.druckverhaeltnis
            self.dh_is = cp * T01 * (self.pi_tt ** kx - 1.0)
            self.dh = self.dh_is / p.wirkungsgrad
            self.u2 = math.sqrt(self.dh / self.arbeitszahl)
            if d2:
                n = 60.0 * self.u2 / (math.pi * d2)
            elif n:
                d2 = 60.0 * self.u2 / (math.pi * n)
        if mdot is None and not (d2 and n):
            mdot = 0.18
        if n is None:                                   # aus optimaler spezifischer Drehzahl
            q1 = mdot / self.rho01
            w = p.spezifische_drehzahl * self.dh_is ** 0.75 / math.sqrt(q1)
            n = w * 60.0 / (2.0 * math.pi)
            d2 = 60.0 * self.u2 / (math.pi * n)
        w = 2.0 * math.pi * n / 60.0
        if mdot is None:                                # Massenstrom aus spezifischer Drehzahl
            q1 = (p.spezifische_drehzahl * self.dh_is ** 0.75 / w) ** 2
            mdot = q1 * self.rho01
            self.hinweise.append("Massenstrom aus der spezifischen Drehzahl berechnet.")
        self.n, self.omega, self.mdot = n, w, mdot
        self.d2 = d2 * 1000.0
        self.r2 = self.d2 / 2.0
        self.ns = w * math.sqrt(mdot / self.rho01) / self.dh_is ** 0.75
        if not 0.5 <= self.ns <= 1.1:
            self.warnungen.append(f"Spezifische Drehzahl n_s = {self.ns:.2f} liegt außerhalb 0,5-1,1: "
                                  "Wirkungsgrad deutlich schlechter als angenommen.")

        self.leistung = mdot * self.dh
        self.moment = self.leistung / w
        self.T02 = T01 + self.dh / cp
        self.p02 = p01 * self.pi_tt

        # Laufradaustritt
        self.c_u2 = self.arbeitszahl * self.u2
        self.c_m2 = p.durchflusszahl_austritt * self.u2
        self.c2 = math.hypot(self.c_u2, self.c_m2)
        self.alpha2 = math.degrees(math.atan2(self.c_m2, self.c_u2))   # gegen Umfangsrichtung
        p02_rad = p01 * (1.0 + p.wirkungsgrad_laufrad * self.dh / (cp * T01)) ** (1.0 / kx)
        self.T2 = self.T02 - self.c2 ** 2 / (2.0 * cp)
        self.p2 = p02_rad * (self.T2 / self.T02) ** (1.0 / kx)
        self.rho2 = self.p2 / (R * self.T2)
        self.M2 = self.c2 / math.sqrt(k * R * self.T2)
        if self.M2 > 1.0:
            self.warnungen.append(f"Austritts-Machzahl M2 = {self.M2:.2f} > 1: Druckverhältnis für eine Stufe zu hoch.")

    # ----------------------------------------------------------------------
    def _laufrad(self):
        p = self.p
        d2, r2 = self.d2, self.r2
        k, R, cp = p.kappa, p.gaskonstante, self.cp
        T01 = p.eintrittstemperatur

        # Welle / Bohrung
        self.d_welle = p.wellendurchmesser or _metrisch_ab(max(4.0, 0.1 * d2))
        if self.d_welle not in METRISCH:
            self.d_welle = _metrisch_ab(self.d_welle)
            self.hinweise.append(f"Wellendurchmesser auf Normgewinde M{self.d_welle} gerundet.")
        self.r_bund = 0.85 * self.d_welle                     # Radius Nabenbund hinten
        self.r_h1_min = max(0.95 * self.d_welle, self.d_welle / 2.0 + 1.5)

        # Spalte, Dicken
        self.spitzenspalt = p.spitzenspalt if p.spitzenspalt is not None else max(0.25, 0.005 * d2)
        self.rueckspalt = p.rueckspalt if p.rueckspalt is not None else max(0.3, 0.006 * d2)
        self.radialspalt = p.radialspalt if p.radialspalt is not None else max(0.4, 0.008 * d2)
        self.t_spitze = p.schaufeldicke_spitze or max(0.5, 0.008 * d2)
        self.t_nabe = p.schaufeldicke_nabe or 2.5 * self.t_spitze
        self.fuss = 0.0 if p.regelflaeche else (p.fussverstaerkung if p.fussverstaerkung is not None else 0.6 * self.t_nabe)
        self.t_scheibe = p.radscheibe or max(1.5, 0.035 * d2)
        self.l_nase = p.nabenlaenge_vorn or max(3.0, 0.06 * d2)

        # Austrittsbreite aus Kontinuität
        if p.b2:
            self.b2 = p.b2
        else:
            a2 = self.mdot / (self.rho2 * self.c_m2 * p.versperrung_austritt)      # m²
            self.b2 = a2 / (math.pi * d2 / 1000.0) * 1000.0
        if not 0.02 <= self.b2 / d2 <= 0.12:
            self.warnungen.append(f"b2/D2 = {self.b2 / d2:.3f} ungewöhnlich (üblich 0,03-0,08).")

        # Induktor: minimale relative Geschwindigkeit an der Schaufelspitze
        w = self.omega
        best = None
        ind_grenze = False

        def strom(rs_mm):
            rh_mm = max(p.nabenverhaeltnis * rs_mm, self.r_h1_min)
            if rh_mm >= 0.85 * rs_mm:
                return None
            A = math.pi * ((rs_mm / 1000) ** 2 - (rh_mm / 1000) ** 2) * 0.97
            c = self.mdot / (self.rho01 * A)
            for _ in range(200):
                T = T01 - c * c / (2 * cp)
                if T <= 0:
                    return None
                rho = self.rho01 * (T / T01) ** (1 / (k - 1))
                c_neu = self.mdot / (rho * A)
                if abs(c_neu - c) < 1e-7:
                    break
                c = 0.5 * (c + c_neu)
            else:
                return None
            M = c / math.sqrt(k * R * T)
            if M > 0.75:
                return None
            ws = math.hypot(c, w * rs_mm / 1000)
            return dict(rs=rs_mm, rh=rh_mm, c1=c, T1=T, rho1=rho, w1s=ws)

        if p.d1:
            best = strom(p.d1 / 2.0)
            if best is None:
                raise ValueError("Vorgegebener Induktordurchmesser zu klein (Eintritt sperrt).")
        else:
            for i in range(1, 601):
                rs = r2 * (0.25 + i * (p.induktor_max - 0.25) / 600.0)
                s = strom(rs)
                if s and (best is None or s["w1s"] < best["w1s"]):
                    best = s
            if best is None:
                raise ValueError("Kein Induktor möglich: Massenstrom für diese Baugröße zu groß.")
            ind_grenze = best["rs"] > r2 * (p.induktor_max - 0.002)
        if ind_grenze:
            self.warnungen.append("Induktor an der Grenze D1/D2 = induktor_max: Baugröße für den Massenstrom knapp "
                                  "(größeres D2 oder höhere Drehzahl wählen).")
        self.r_s1, self.r_h1 = best["rs"], best["rh"]
        self.c1, self.T1, self.rho1, self.w1s = best["c1"], best["T1"], best["rho1"], best["w1s"]
        self.Mw1s = self.w1s / math.sqrt(k * R * self.T1)
        if self.Mw1s > 1.25:
            self.warnungen.append(f"Relative Eintritts-Machzahl {self.Mw1s:.2f} > 1,25: Stoßverluste, kleiner Kennfeldbereich.")
        self.trim = (self.r_s1 / r2) ** 2 * 100.0
        u1s = w * self.r_s1 / 1000
        u1h = w * self.r_h1 / 1000
        self.beta1s_str = math.degrees(math.atan2(u1s, self.c1))
        self.beta1h_str = math.degrees(math.atan2(u1h, self.c1))
        self.beta1s = self.beta1s_str - p.inzidenz
        self.beta1h = self.beta1h_str - p.inzidenz
        self.beta2 = p.rueckneigung
        self.l_ax = p.axiallaenge or 0.32 * d2
        if self.l_ax < self.b2 * 2.5:
            raise ValueError("Axiallänge zu klein im Verhältnis zur Austrittsbreite.")

        # Meridiankontur (kubische Bezierkurven, Punkte (r, z))
        L, b2 = self.l_ax, self.b2
        self.nabe_bezier = [(self.r_h1, L), (self.r_h1, L - 0.55 * L),
                            (r2 - 0.62 * (r2 - self.r_h1), 0.0), (r2, 0.0)]
        self.deck_bezier = [(self.r_s1, L), (self.r_s1, L - 0.42 * (L - b2)),
                            (r2 - 0.50 * (r2 - self.r_s1), b2), (r2, b2)]

        # Festigkeit (Richtwert)
        name, rho_w, rp = WERKSTOFFE_RAD[p.werkstoff_rad]
        self.werkstoff_rad_name, self.dichte_rad, self.rp02_rad = name, rho_w, rp
        self.sigma_ref = K_SPANNUNG * rho_w * self.u2 ** 2
        self.sicherheit = rp / self.sigma_ref
        self.u2_grenz = math.sqrt(rp / (K_SPANNUNG * rho_w))
        if self.sicherheit < 1.0:
            self.warnungen.append(f"FESTIGKEIT: u2 = {self.u2:.0f} m/s über der Grenze des Werkstoffs "
                                  f"(~{self.u2_grenz:.0f} m/s). Rad würde bersten.")
        elif self.sicherheit < 1.3:
            self.warnungen.append(f"Festigkeit knapp: Sicherheit {self.sicherheit:.2f} (< 1,3). FEM-Nachweis zwingend.")

    # ----------------------------------------------------------------------
    def _gehaeuse(self):
        p = self.p
        r2, d2 = self.r2, self.d2
        self.wand = p.wandstaerke or max(3.0, 0.05 * d2)
        self.z_diff = self.b2 + self.spitzenspalt          # Diffusorbreite (vordere Wand bei z_diff)
        self.r3 = p.diffusor_verhaeltnis * r2

        ar = p.spirale_ar if p.spirale_ar else (2.0 * math.pi * self.b2 * self.c_m2 / self.c_u2 * p.spirale_faktor)
        self.spirale = Spirale(r3=self.r3, z_c=self.z_diff / 2.0, exz=0.8, r_min=0.65 * self.z_diff,
                               ar_360=ar, theta_start=8.0)
        self.R_end = self.spirale.radius(360.0)
        self.alpha3 = math.degrees(math.atan(ar / (2 * math.pi * self.z_diff)))

        # Stutzen
        self.r_ind = self.r_s1 + self.spitzenspalt
        d_ein = p.einlass_durchmesser or round(2.4 * self.r_ind * 2) / 2.0
        self.r_ein = max(d_ein / 2.0, self.r_ind)
        self.l_ein = p.einlass_laenge or max(15.0, 0.5 * d2)
        rho_aus = self.p02 / (p.gaskonstante * self.T02)
        if p.auslass_durchmesser:
            d_aus = p.auslass_durchmesser
        else:
            a = self.mdot / (rho_aus * p.auslassgeschwindigkeit)
            d_aus = math.ceil(math.sqrt(4 * a / math.pi) * 1000.0 * 2) / 2.0
        self.r_aus = max(d_aus / 2.0, self.R_end)
        if self.r_aus > self.R_end + 1e-6:
            self.l_kegel = (self.r_aus - self.R_end) / math.tan(math.radians(p.auslass_kegelwinkel))
        else:
            self.l_kegel = 0.0
        self.l_rohr = max(20.0, 1.0 * 2 * self.r_aus)
        self.c_aus = self.mdot / (rho_aus * math.pi * (self.r_aus / 1000) ** 2)

    # ----------------------------------------------------------------------
    def stutzen_radius(self, y, y_kegel=None):
        """Innenradius des Druckstutzens über der Lauflänge y ab Spiralende (glatter Übergang)."""
        y0 = self.l_gerade if y_kegel is None else y_kegel
        if self.l_kegel <= 0:
            return np.full_like(np.asarray(y, float), self.R_end)
        s = np.clip((np.asarray(y, float) - y0) / self.l_kegel, 0.0, 1.0)
        return self.R_end + (self.r_aus - self.R_end) * (3 * s ** 2 - 2 * s ** 3)

    # ----------------------------------------------------------------------
    def _rueckwand_welle(self):
        p = self.p
        r2, d2 = self.r2, self.d2
        t = self.wand
        # Schraubengröße
        self.m_schraube = p.schrauben_groesse or (4 if d2 < 45 else 5 if d2 < 70 else 6 if d2 < 110 else 8 if d2 < 180 else 10)
        if self.m_schraube not in METRISCH:
            self.m_schraube = _metrisch_ab(self.m_schraube)
        _, _, kern, durchgang = METRISCH[self.m_schraube]
        self.kernloch, self.durchgangsloch = kern, durchgang

        self.r_tasche = r2 + self.radialspalt
        self.z_tasche = -(self.t_scheibe + self.rueckspalt)
        self.r_zentrier = self.r_tasche + max(2.0, 0.04 * r2)              # Zentrierbund Rückwand
        # Diffusoraußenradius so lange vergrößern, bis der Schraubenkreis Platz hat
        for _ in range(400):
            R_max = self.spirale.radius(360.0)
            self.r_flansch = self.r3 - 0.2 * R_max - t - 1.0                 # Flansch passt unter die Spirale
            if self.r_flansch - self.r_zentrier >= durchgang + 3.0:
                break
            self.r3 += 0.5
            self.spirale.r3 = self.r3
        else:
            raise ValueError("Kein Platz für den Schraubenkreis.")
        if abs(self.r3 - p.diffusor_verhaeltnis * r2) > 1e-6:
            self.hinweise.append(f"Diffusor auf r3/r2 = {self.r3 / r2:.2f} vergrößert (Platz für Schrauben).")
        self.R_end = self.spirale.radius(360.0)
        self.r_schraubenkreis = 0.5 * (self.r_zentrier + self.r_flansch)
        self.gewindetiefe = 1.5 * self.m_schraube
        self.h_zentrier = max(self.gewindetiefe + 3.0, -self.z_tasche + 4.0)  # Tiefe Zentrierbund
        self.z_rueck = -self.h_zentrier                                   # Gehäuse-Rückseite
        self.h_flansch = max(4.0, 1.0 * self.m_schraube)
        self.r_wellenloch = self.r_bund + max(0.3, 0.004 * d2)
        # O-Ring am Zentrierbund (radial dichtend)
        self.oring = p.oring_schnur or (1.5 if d2 < 50 else 2.0 if d2 < 100 else 2.5 if d2 < 160 else 3.0)
        self.nut_tiefe = 0.75 * self.oring
        self.nut_breite = 1.35 * self.oring
        if self.h_zentrier < self.nut_breite + 3.0:
            self.h_zentrier = self.nut_breite + 3.0
            self.z_rueck = -self.h_zentrier

        # Spirale: gerades Stück, damit der Austrittskegel nicht mit dem Rückwandflansch kollidiert
        rcE = self.spirale.mitte(360.0)
        innen = rcE - self.r_aus - t
        l_min = max(0.6 * self.R_end, math.sqrt(max(0.0, (self.r_flansch + 2.0) ** 2 - innen ** 2)))
        # ... und der Kegel nicht den Spiralanfang berührt (Zunge bleibt im geraden Stück)
        tan_k = math.tan(math.radians(p.auslass_kegelwinkel))

        th = np.radians(np.linspace(self.spirale.theta_start, 180.0, 240))[:, None]
        psi = np.linspace(0.0, 2 * np.pi, 48, endpoint=False)[None, :]
        rc = np.array([self.spirale.mitte(math.degrees(x)) for x in th[:, 0]])[:, None]
        Rs = np.array([self.spirale.radius(math.degrees(x)) for x in th[:, 0]])[:, None] + t
        rho = rc + Rs * np.cos(psi)
        px, py, pz = rho * np.cos(th), rho * np.sin(th), self.spirale.z_c + Rs * np.sin(psi)
        abst = np.hypot(px - rcE, pz - self.spirale.z_c)

        def frei(y_c):
            """Außenhaut der Spirale (Punkte) gegen Kegel/Rohr-Außenhaut (Rotationsfläche um die Stutzenachse)."""
            m = py > y_c - 1.0
            R_d = self.stutzen_radius(py, y_c) + t
            return bool(np.all(abst[m] >= R_d[m] + 1.0))

        y_c = l_min
        while not frei(y_c):
            y_c += 1.0
        self.l_gerade = y_c

        # Welle und Mutter
        s, m_h, _, _ = METRISCH[self.d_welle]
        self.mutter_sw, self.mutter_h = s, m_h
        self.z_nase = self.l_ax + self.l_nase
        self.l_bund = max(2.0, 0.05 * d2)
        self.z_schulter = -self.t_scheibe - self.l_bund
        self.welle_hinten = p.wellenlaenge_hinten or max(20.0, 0.5 * d2)
        self.z_welle_ende = self.z_rueck - self.h_flansch - self.welle_hinten
        self.z_welle_vorn = self.z_nase + self.mutter_h + max(1.5, 0.25 * self.d_welle)
        if 2 * self.r_h1 < s * 0.9:
            self.hinweise.append("Mutter ist breiter als der Nabenzapfen (optisch, funktional unkritisch).")
        name, rho_g = WERKSTOFFE_GEH[p.werkstoff_gehaeuse]
        self.werkstoff_geh_name, self.dichte_geh = name, rho_g
