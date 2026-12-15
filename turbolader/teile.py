"""Rückwand (Dichtplatte), Welle und Wellenmutter."""
from __future__ import annotations

import math

import cadquery as cq

from auslegung import Auslegung
from verdichterrad import _revolve


def erstelle_rueckwand(a: Auslegung) -> cq.Shape:
    f = 0.5
    zn = a.z_rueck / 2.0
    z1, z2 = zn + a.nut_breite / 2, zn - a.nut_breite / 2
    rz = a.r_zentrier
    profil = [(a.r_wellenloch, a.z_tasche), (a.r_tasche, a.z_tasche), (a.r_tasche, 0.0),
              (rz - f, 0.0), (rz, -f), (rz, z1), (rz - a.nut_tiefe, z1), (rz - a.nut_tiefe, z2),
              (rz, z2), (rz, a.z_rueck), (a.r_flansch - f, a.z_rueck), (a.r_flansch, a.z_rueck - f),
              (a.r_flansch, a.z_rueck - a.h_flansch + f), (a.r_flansch - f, a.z_rueck - a.h_flansch),
              (a.r_wellenloch, a.z_rueck - a.h_flansch)]
    rw = _revolve(profil).val()
    loecher = []
    for i in range(a.p.schrauben_anzahl):
        w = 2 * math.pi * (i + 0.5) / a.p.schrauben_anzahl
        loecher.append(cq.Solid.makeCylinder(a.durchgangsloch / 2, a.h_flansch + 2,
                                             cq.Vector(a.r_schraubenkreis * math.cos(w), a.r_schraubenkreis * math.sin(w),
                                                       a.z_rueck - a.h_flansch - 1)))
    return rw.cut(*loecher)


def erstelle_welle(a: Auslegung) -> cq.Shape:
    r, rb = a.d_welle / 2.0, a.r_bund
    f = min(0.5, 0.1 * a.d_welle)
    profil = [(0.0, a.z_welle_vorn), (r - f, a.z_welle_vorn), (r, a.z_welle_vorn - f), (r, a.z_schulter),
              (rb, a.z_schulter), (rb, a.z_welle_ende + f), (rb - f, a.z_welle_ende), (0.0, a.z_welle_ende)]
    return _revolve(profil).val()


def erstelle_mutter(a: Auslegung) -> cq.Shape:
    s, m = a.mutter_sw, a.mutter_h
    eck = s / math.sqrt(3.0)
    sechskant = cq.Workplane("XY").polygon(6, 2 * eck).extrude(m).val()
    rw = 0.475 * s
    re = eck + 0.2
    h = (re - rw) * math.tan(math.radians(30))
    fase = _revolve([(0.0, 0.0), (rw, 0.0), (re, h), (re, m - h), (rw, m), (0.0, m)]).val()
    mutter = sechskant.intersect(fase)
    bohrung = cq.Solid.makeCylinder(a.d_welle / 2.0, m + 2, cq.Vector(0, 0, -1))
    return mutter.cut(bohrung).translate(cq.Vector(0, 0, a.z_nase))
