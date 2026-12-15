"""CAD-Modell des offenen Verdichterrads (Haupt- und Zwischenschaufeln).

Koordinaten: z = Drehachse, positiv zum Einlass. z = 0 ist die Ebene der
hinteren Diffusorwand (Nabe am Austritt). Drehung gegen den Uhrzeigersinn,
von +z (Einlass) gesehen; bei Bedarf wird am Ende gespiegelt.
"""
from __future__ import annotations

import math

import numpy as np
import cadquery as cq
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections

from auslegung import Auslegung


def _bezier(P, t):
    P = np.asarray(P, float)
    t = np.asarray(t, float)[:, None]
    return (1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3]


def _bezier1(b, m):
    m = np.clip(m, 0.0, 1.0)
    return (1 - m) ** 3 * b[0] + 3 * (1 - m) ** 2 * m * b[1] + 3 * (1 - m) * m ** 2 * b[2] + m ** 3 * b[3]


class Meridian:
    """Meridiankurve (Nabe oder Deckkontur) mit radialer Verlängerung über r2 hinaus."""

    def __init__(self, P, verlaengerung: float, n: int = 600):
        t = np.linspace(0.0, 1.0, n)
        pts = _bezier(P, t)
        k = 40
        r_ext = pts[-1, 0] + verlaengerung * np.linspace(0, 1, k)[1:]
        self.r = np.concatenate([pts[:, 0], r_ext])
        self.z = np.concatenate([pts[:, 1], np.full(k - 1, pts[-1, 1])])
        dl = np.hypot(np.diff(self.r), np.diff(self.z))
        self.l = np.concatenate([[0.0], np.cumsum(dl)])
        self.l_te = self.l[n - 1]
        self.l_end = self.l[-1]
        self.u_te = self.l_te / self.l_end
        self.theta = np.zeros_like(self.l)
        self.beta = np.zeros_like(self.l)

    def wickeln(self, b_ctrl):
        """Schaufelwinkelverlauf (Bezier über m) -> Umschlingungswinkel theta(l)."""
        m = self.l / self.l_te
        beta = _bezier1(b_ctrl, m)
        beta[m > 1.0] = b_ctrl[3]
        f = -np.tan(np.radians(beta)) / self.r
        th = np.concatenate([[0.0], np.cumsum(0.5 * (f[1:] + f[:-1]) * np.diff(self.l))])
        self.beta, self.theta = beta, th
        return th[np.searchsorted(self.l, self.l_te)]

    def bei(self, u):
        lq = np.asarray(u) * self.l_end
        return (np.interp(lq, self.l, self.r), np.interp(lq, self.l, self.z),
                np.interp(lq, self.l, self.theta), np.interp(lq, self.l, self.beta))


class Beschaufelung:
    def __init__(self, a: Auslegung):
        self.a = a
        self.ext = max(1.5, 0.05 * a.d2)
        self.nabe = Meridian(a.nabe_bezier, self.ext)
        self.deck = Meridian(a.deck_bezier, self.ext)
        b2 = a.beta2
        self.b_deck = [a.beta1s, a.beta1s, b2, b2]
        th_s = self.deck.wickeln(self.b_deck)
        rake = math.tan(math.radians(a.p.austrittsneigung)) * a.b2 / a.r2
        ziel = th_s + rake

        def f(x):
            return self.nabe.wickeln([a.beta1h, x, x, b2]) - ziel

        lo, hi = -60.0, 85.0
        flo, fhi = f(lo), f(hi)
        if flo * fhi > 0:
            x = lo if abs(flo) < abs(fhi) else hi
            a.warnungen.append("Umschlingung von Nabe und Deckkontur nicht abgleichbar: Hinterkante geneigt.")
        else:
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                fm = f(mid)
                if flo * fm <= 0:
                    hi, fhi = mid, fm
                else:
                    lo, flo = mid, fm
            x = 0.5 * (lo + hi)
        self.b_nabe = [a.beta1h, x, x, b2]
        self.nabe.wickeln(self.b_nabe)
        self.umschlingung_deck = -math.degrees(th_s)
        self.umschlingung_nabe = -math.degrees(self.nabe.theta[np.searchsorted(self.nabe.l, self.nabe.l_te)])

    def dicke(self, s):
        """Normale Schaufeldicke über der relativen Spannweite (glatt, damit der Loft exakt bleibt)."""
        a = self.a
        t = a.t_nabe + (a.t_spitze - a.t_nabe) * s
        t = max(t, 0.5 * a.t_spitze)
        return t + a.fuss * math.exp(-(max(s, 0.0) / 0.14) ** 2)

    def _profil(self, phi, s, u0, dtheta):
        """Punkte eines Schaufelschnitts bei relativer Spannweite s (0 = Nabe, 1 = Spitze).
        phi läuft einmal um das Profil: 0 = Vorderkante, pi = Hinterkante."""
        c = 0.5 * (1.0 - np.cos(phi))
        K = 3.0
        fdk = np.tanh(K * np.sin(phi)) / np.tanh(K)        # abgerundete Kanten
        u = u0 + c * (1.0 - u0)
        rh, zh, thh, bh = self.nabe.bei(u)
        rs, zs, ths, bs = self.deck.bei(u)
        r = rh + s * (rs - rh)
        z = zh + s * (zs - zh)
        th = thh + s * (ths - thh) + dtheta
        be = np.radians(np.clip(bh + s * (bs - bh), -75.0, 75.0))
        T = th + fdk * 0.5 * float(self.dicke(s)) / (r * np.cos(be))
        return np.column_stack([r * np.cos(T), r * np.sin(T), z])

    def schaufel(self, u0: float, dtheta: float) -> cq.Solid:
        a = self.a
        n = max(16, int(a.p.feinheit) // 2)
        if a.p.regelflaeche:
            spannen = [-0.12, 1.12]
        else:
            spannen = list(np.linspace(-0.12, 1.12, 11))       # gleichmäßig: Loft bleibt formtreu
        eps = 1e-6
        draehte = []
        for s in spannen:
            kanten = []
            for p0, p1 in ((0.0, np.pi), (np.pi, 2 * np.pi)):       # Saug- und Druckseite
                phi = np.linspace(p0, p1, n + 1)
                P = self._profil(phi, s, u0, dtheta)
                # Ableitung nach dem Kurvenparameter t = (phi - p0) / (p1 - p0)
                d0 = (self._profil(np.array([p0 + eps]), s, u0, dtheta)[0]
                      - self._profil(np.array([p0 - eps]), s, u0, dtheta)[0]) / (2 * eps) * (p1 - p0)
                d1 = (self._profil(np.array([p1 + eps]), s, u0, dtheta)[0]
                      - self._profil(np.array([p1 - eps]), s, u0, dtheta)[0]) / (2 * eps) * (p1 - p0)
                kanten.append(_spline(P, (phi - p0) / (p1 - p0), d0, d1))
            draehte.append(cq.Wire.assembleEdges(kanten))
        # Mantel der Schaufel; die Endschnitte sind räumlich gekrümmt, daher eigene Deckel
        # (sie liegen in der Nabe bzw. außerhalb der Deckkontur und werden später weggeschnitten)
        mantel = _mantel(draehte, a.p.regelflaeche)
        deckel = []
        for w in (draehte[0], draehte[-1]):
            e1, e2 = w.Edges()
            deckel.append(cq.Face.makeRuledSurface(e1, cq.Edge(e2.wrapped.Reversed())))
        koerper = cq.Solid.makeSolid(cq.Shell.makeShell(mantel[:2] + deckel))
        if koerper.Volume() < 0:
            koerper = cq.Solid(koerper.wrapped.Reversed())
        return koerper


def _spline(P, par, t0, t1) -> cq.Edge:
    """Interpolierender Spline. Gleiche Parameterwerte in allen Schnitten, damit der Loft
    gleiche Profilstellen verbindet (sonst verzogene Flächen zwischen den Schnitten)."""
    return cq.Edge.makeSpline([cq.Vector(*map(float, q)) for q in P],
                              tangents=[cq.Vector(*map(float, t0)), cq.Vector(*map(float, t1))],
                              parameters=list(map(float, par)), scale=False)


def _mantel(draehte, regel: bool):
    """Loft ohne automatische Umsortierung der Kanten (sonst verdrehte Flächen)."""
    b = BRepOffsetAPI_ThruSections(False, regel)
    b.CheckCompatibility(False)
    for w in draehte:
        b.AddWire(w.wrapped)
    b.Build()
    return cq.Shape.cast(b.Shape()).Faces()


def _revolve(punkte_rz, splines=None) -> cq.Workplane:
    """Rotationskörper um z aus einer Kontur (r, z). splines: {index: (pts, tangenten)} ersetzt Segment."""
    wp = cq.Workplane("XZ").moveTo(*punkte_rz[0])
    for i, pt in enumerate(punkte_rz[1:], start=1):
        if splines and i in splines:
            pts, tang = splines[i]
            wp = wp.spline(pts, tangents=tang, includeCurrent=True)
        else:
            wp = wp.lineTo(*pt)
    return wp.close().revolve(360.0, (0, 0, 0), (0, 1, 0))


def nabe_profil(a: Auslegung, ext: float):
    hub = _bezier(a.nabe_bezier, np.linspace(0, 1, 40))
    hub_pts = [(float(r), float(z)) for r, z in hub[1:]]
    fa = min(0.6, 0.15 * a.r_h1)
    pts = [(0.0, a.z_nase), (a.r_h1 - fa, a.z_nase), (a.r_h1, a.z_nase - fa), (a.r_h1, a.l_ax),
           hub_pts[-1], (a.r2 + ext, 0.0), (a.r2 + ext, -a.t_scheibe),
           (a.r_bund, -a.t_scheibe), (a.r_bund, a.z_schulter), (0.0, a.z_schulter)]
    return pts, {4: (hub_pts, [(0, -1), (1, 0)])}


def erstelle_verdichterrad(a: Auslegung):
    bs = Beschaufelung(a)
    p = a.p
    pts, spl = nabe_profil(a, bs.ext)
    nabe = _revolve(pts, spl).val()

    # Hüllkörper: Deckkontur + Außendurchmesser schneiden Nabe und Schaufeln exakt zu
    deck = _bezier(a.deck_bezier, np.linspace(0, 1, 40))
    deck_pts = [(float(r), float(z)) for r, z in deck[1:]]
    oben, unten = a.z_nase + 20.0, a.z_schulter - 20.0
    huelle = _revolve([(0.0, oben), (a.r_s1, oben), (a.r_s1, a.l_ax), deck_pts[-1],
                       (a.r2, unten), (0.0, unten)],
                      {3: (deck_pts, [(0, -1), (1, 0)])}).val()

    teilung = 2 * math.pi / p.schaufeln
    u_split = p.zwischenschaufel_start * bs.deck.u_te
    schaufeln = []
    haupt = bs.schaufel(0.0, 0.0).intersect(huelle)
    for i in range(p.schaufeln):
        schaufeln.append(haupt.rotate((0, 0, 0), (0, 0, 1), math.degrees(i * teilung)))
    if p.zwischenschaufeln:
        if p.zwischenschaufeln != p.schaufeln:
            a.warnungen.append("Zwischenschaufelzahl ungleich Hauptschaufelzahl: Zwischenschaufeln werden "
                               "gleichmäßig verteilt, nicht mittig im Kanal.")
        tz = 2 * math.pi / p.zwischenschaufeln
        zw = bs.schaufel(u_split, 0.5 * teilung).intersect(huelle)
        for i in range(p.zwischenschaufeln):
            schaufeln.append(zw.rotate((0, 0, 0), (0, 0, 1), math.degrees(i * tz)))

    rad = nabe.intersect(huelle).fuse(*schaufeln)        # kein clean(): zerstört hier die Topologie
    bohrung = cq.Solid.makeCylinder(a.d_welle / 2.0, oben - unten + 10, cq.Vector(0, 0, unten - 5))
    rad = rad.cut(bohrung)
    return rad, bs
