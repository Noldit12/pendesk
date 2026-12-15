"""CAD-Modell des Verdichtergehäuses: Saugstutzen, Deckkontur mit Spitzenspalt,
schaufelloser Diffusor, Spirale mit wachsendem Kreisquerschnitt (A/R), Zunge,
tangentialer Druckstutzen mit Kegeldiffusor und Schlauchwülsten,
Zentrierbohrung für die Rückwand mit Gewindekernlöchern.
"""
from __future__ import annotations

import math

import numpy as np
import cadquery as cq

from auslegung import Auslegung
from verdichterrad import _bezier, _revolve


def _versatz(P: np.ndarray, d: float) -> np.ndarray:
    """Kurve (r, z) um d nach außen versetzen (Deckkontur -> Gehäusewand)."""
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    N = np.column_stack([-T[:, 1], T[:, 0]])
    return P + d * N


def wulst(punkt, richtung, r: float, h: float, b: float) -> cq.Solid:
    """Schlauchwulst (Ring mit Fasen) auf einem Rohr mit Außenradius r."""
    p = cq.Vector(*punkt)
    d = cq.Vector(*richtung).normalized()
    f = min(h, 0.45 * b)
    teile = [cq.Solid.makeCone(r, r + h, f, p, d),
             cq.Solid.makeCylinder(r + h, b - 2 * f, p + d * f, d),
             cq.Solid.makeCone(r + h, r, f, p + d * (b - f), d)]
    return teile[0].fuse(teile[1], teile[2])


def kernloch(punkt, richtung, d: float, tiefe: float) -> cq.Solid:
    """Bohrung mit 118°-Bohrspitze."""
    p = cq.Vector(*punkt)
    n = cq.Vector(*richtung).normalized()
    spitze = (d / 2) / math.tan(math.radians(59))
    return cq.Solid.makeCylinder(d / 2, tiefe, p, n).fuse(cq.Solid.makeCone(d / 2, 0.0, spitze, p + n * tiefe, n))


class Spiralgeometrie:
    def __init__(self, a: Auslegung):
        self.a = a
        sp = a.spirale
        self.sp = sp
        self.theta_a = np.linspace(sp.theta_start, 180.0, 19)
        self.theta_b = np.linspace(180.0, 360.0, 19)
        self.rcE = sp.mitte(360.0)
        self.RE = sp.radius(360.0)

    def _kreis(self, theta, extra):
        sp = self.sp
        w = cq.Wire.makeCircle(sp.radius(theta) + extra, cq.Vector(sp.mitte(theta), 0, sp.z_c), cq.Vector(0, 1, 0))
        return w.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), float(theta))

    def koerper(self, extra: float, stutzen_zugabe: float = 0.0):
        """Spirale + Druckstutzen als zwei Lofts (Trennung bei 180°, deckungsgleicher Kreis).
        Der zweite Loft läuft ohne Naht vom Spiralteil in den geraden Stutzen, den Kegeldiffusor
        (glatter Radiusverlauf) und das Rohr."""
        a, sp = self.a, self.sp
        teile = [cq.Solid.makeLoft([self._kreis(t, extra) for t in self.theta_a])]
        draehte = [self._kreis(t, extra) for t in self.theta_b]
        ende = a.l_gerade + a.l_kegel + a.l_rohr
        schritt = self.rcE * math.radians(self.theta_b[1] - self.theta_b[0])
        ys = np.linspace(0.0, ende, max(4, int(math.ceil(ende / schritt)) + 1))[1:]
        for y in ys:
            r = float(a.stutzen_radius(y))
            draehte.append(cq.Wire.makeCircle(r + extra, cq.Vector(self.rcE, float(y), sp.z_c), cq.Vector(0, 1, 0)))
        if stutzen_zugabe > 0:
            draehte.append(cq.Wire.makeCircle(a.r_aus + extra, cq.Vector(self.rcE, ende + stutzen_zugabe, sp.z_c),
                                              cq.Vector(0, 1, 0)))
        teile.append(cq.Solid.makeLoft(draehte))
        return teile


def erstelle_gehaeuse(a: Auslegung) -> cq.Shape:
    t = a.wand
    sp = a.spirale

    # ---- Saugstutzen
    l_vor = max(2.0, 0.08 * a.d2)                        # zylindrisch vor der Vorderkante
    l_konus = (a.r_ein - a.r_ind) / math.tan(math.radians(12.0))
    z_k1 = a.l_ax + l_vor
    z_k2 = z_k1 + l_konus
    wulst_h = max(1.0, 0.025 * 2 * a.r_ein)
    wulst_b = 2.5 * wulst_h
    wulst_abst = max(3.0, 0.15 * 2 * a.r_ein)
    z_ende = max(a.l_ax + a.l_ein, z_k2 + wulst_abst + wulst_b + 3.0)
    a.z_einlass = z_ende

    deck = _bezier(a.deck_bezier, np.linspace(0, 1, 60))
    innen = _versatz(deck, a.spitzenspalt)
    aussen = _versatz(deck, a.spitzenspalt + t)
    innen_pts = [(float(r), float(z)) for r, z in innen[1:]]
    aussen_pts = [(float(r), float(z)) for r, z in aussen[1:]]
    innen_pts[-1] = (a.r2, a.z_diff)
    aussen_pts[-1] = (a.r2, a.z_diff + t)
    tang = [(0, -1), (1, 0)]

    huelle = [(0.0, z_ende), (a.r_ein + t, z_ende), (a.r_ein + t, z_k2), (a.r_ind + t, z_k1),
              (a.r_ind + t, a.l_ax), aussen_pts[-1], (a.r3, a.z_diff + t), (a.r3, a.z_rueck), (0.0, a.z_rueck)]
    kern = _revolve(huelle, {5: (aussen_pts, tang)}).val()

    r_aus_diff = a.r3 + sp.r_min
    hohl = [(0.0, z_ende + 1.0), (a.r_ein, z_ende + 1.0), (a.r_ein, z_k2), (a.r_ind, z_k1),
            (a.r_ind, a.l_ax), innen_pts[-1], (r_aus_diff, a.z_diff), (r_aus_diff, 0.0),
            (a.r_zentrier, 0.0), (a.r_zentrier, a.z_rueck - 1.0), (0.0, a.z_rueck - 1.0)]
    raum = _revolve(hohl, {5: (innen_pts, tang)}).val()

    # ---- Spirale + Druckstutzen
    spg = Spiralgeometrie(a)
    schale = spg.koerper(t)
    kanal = spg.koerper(0.0, stutzen_zugabe=1.0)
    y_wulst = a.l_gerade + a.l_kegel + a.l_rohr - wulst_abst - wulst_b
    aus_wulst = wulst((spg.rcE, y_wulst, sp.z_c), (0, 1, 0), a.r_aus + t,
                      max(1.0, 0.025 * 2 * a.r_aus), 2.5 * max(1.0, 0.025 * 2 * a.r_aus))
    ein_wulst = wulst((0, 0, z_ende - wulst_abst - wulst_b), (0, 0, 1), a.r_ein + t, wulst_h, wulst_b)

    voll = kern.fuse(*schale, aus_wulst, ein_wulst)
    leer = raum.fuse(*kanal)
    geh = voll.cut(leer)

    # ---- Gewindekernlöcher für die Rückwandschrauben
    loecher = []
    for i in range(a.p.schrauben_anzahl):
        w = 2 * math.pi * (i + 0.5) / a.p.schrauben_anzahl
        loecher.append(kernloch((a.r_schraubenkreis * math.cos(w), a.r_schraubenkreis * math.sin(w), a.z_rueck - 0.01),
                                (0, 0, 1), a.kernloch, a.gewindetiefe + 0.01))
    geh = geh.cut(*loecher)
    a.spiralgeometrie = spg
    return geh
