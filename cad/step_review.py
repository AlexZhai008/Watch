"""Export and re-open the CAD review copy only. Does not touch any web assets."""
from pathlib import Path
from build123d import (Axis, Box, Color, Compound, Cylinder, FontStyle, Location,
                       Text, export_step, extrude, import_step)

from cad.export_full import build_full_watch_groups
from cad.params_full import ENVELOPE
from cad.exterior.strap import build_strap_parts

OUTPUT = Path(__file__).resolve().parents[1] / "out/review/VC6000T_2160_v2.step"


def _dial_print():
    # 4 micron pad-print layer in the STEP. The browser has its own dial artwork.
    ink = []
    for r in (16.49,17.31):
        ink.append((Cylinder(r,0.004)-Cylinder(r-0.054,0.012)).move(Location((0,0,5.122))))
    offset = Location((*ENVELOPE.tourbillon_center_xy,0))
    for r in (6.59,6.88):
        ink.append((Cylinder(r,0.004)-Cylinder(r-0.049,0.012)).move(Location((0,0,5.162))).moved(offset))
    for i in range(60):
        tick = Box(0.115 if i%5 == 0 else 0.054,0.76,0.004)
        ink.append(tick.move(Location((0,16.872,5.122))).rotate(Axis.Z,6*i))
        length = 0.24
        tick = Box(0.105 if i%5 == 0 else 0.051,length,0.004)
        ink.append(tick.move(Location((0,6.59+length/2,5.162))).rotate(Axis.Z,6*i)
                   .move(offset))
    for title,size,y in [("VACHERON CONSTANTIN",0.972,7.94),("GENEVE",0.74,6.79),
                         ("SWISS   MADE",0.47,-15.83)]:
        ink.append(extrude(Text(title,size,font="Arial",font_style=FontStyle.BOLD),
                           amount=0.004).move(Location((0,y,5.12))))
    return Compound(ink,label="dial_print",color=Color(0.115,0.099,0.09))


def strap_group():
    parts = build_strap_parts()
    for name,shape in parts.items():
        shape.label = name
        rgb = (0.255,0.153,0.125)
        if "thread" in name:
            rgb = (0.42,0.275,0.199)
        elif "springbars" in name:
            rgb = (0.66,0.69,0.72)
        elif "clasp" in name:
            rgb = (0.90,0.67,0.54)
        shape.color = Color(*rgb)
        assert shape.is_valid and shape.volume > 0, name
    return Compound(label="strap",children=list(parts.values()))


def check_step(path=OUTPUT):
    model = import_step(str(path))
    head = next(c for c in model.children if c.label == "vc6000t_full")
    strap = next(c for c in model.children if c.label == "strap")
    bezel = next(c for c in head.children if c.label == "case_bezel")
    dims = head.bounding_box().size
    diameter = bezel.bounding_box().size.X
    print(f"STEP head: diameter {diameter:.4f}, lug span {dims.Y:.4f}, thickness {dims.Z:.4f} mm")
    assert abs(diameter-41)<0.001 and abs(dims.Y-48.4)<0.001 and abs(dims.Z-10.4)<0.001
    bodies = model.solids()
    bad = [i for i,s in enumerate(bodies) if not s.is_valid or s.volume <= 0]
    print(f"{len(bodies)} solid bodies, invalid: {bad}")
    assert not bad
    assert len(strap.children)==6
    print("STEP PASS",path)


if __name__ == "__main__":
    OUTPUT.parent.mkdir(exist_ok=True,parents=True)
    print("Building head")
    head, _, _ = build_full_watch_groups(step_showcase_pose=True)
    print("Building strap and printing")
    model = Compound(label="VC6000T_review",children=[head,strap_group(),_dial_print()])
    print("Writing",OUTPUT)
    export_step(model,str(OUTPUT))
    print("Checking exported STEP")
    check_step()

