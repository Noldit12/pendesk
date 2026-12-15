"""Vorschaubilder (PNG) der Baugruppe: Ansicht und Halbschnitt. Benötigt VTK (kommt mit CadQuery)."""
from __future__ import annotations

import cadquery as cq

try:
    import vtk
except ImportError:          # pragma: no cover
    vtk = None


def _actor(shape: cq.Shape, farbe, toleranz: float):
    poly = shape.toVtkPolyData(toleranz, 0.15, normals=True)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(poly)
    act = vtk.vtkActor()
    act.SetMapper(mapper)
    pr = act.GetProperty()
    pr.SetColor(*farbe)
    pr.SetSpecular(0.35)
    pr.SetSpecularPower(30)
    pr.SetDiffuse(0.8)
    pr.SetAmbient(0.15)
    return act


def bild(teile, pfad: str, position, fokus=(0, 0, 0), oben=(0, 0, 1), groesse=(1400, 1050),
         toleranz: float = 0.05, zoom: float = 1.0):
    """teile: Liste (shape, (r, g, b)). Kamera in Modellkoordinaten (mm)."""
    if vtk is None:
        return False
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    ren.SetBackground2(0.86, 0.89, 0.93)
    ren.GradientBackgroundOn()
    for shape, farbe in teile:
        ren.AddActor(_actor(shape, farbe, toleranz))
    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.AddRenderer(ren)
    win.SetSize(*groesse)
    win.SetMultiSamples(8)
    cam = ren.GetActiveCamera()
    cam.SetPosition(*position)
    cam.SetFocalPoint(*fokus)
    cam.SetViewUp(*oben)
    ren.ResetCamera()
    cam.Zoom(zoom)
    ren.ResetCameraClippingRange()
    win.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(win)
    w2i.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(pfad)
    wr.SetInputConnection(w2i.GetOutputPort())
    wr.Write()
    return True


def halbschnitt(shape: cq.Shape, groesse: float = 2000.0) -> cq.Shape:
    """Entfernt die Hälfte y > 0 (Schnittebene XZ)."""
    kasten = cq.Solid.makeBox(groesse, groesse, groesse, cq.Vector(-groesse / 2, 0, -groesse / 2))
    return shape.cut(kasten)
