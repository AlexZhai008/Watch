"""Open presentation pose, millimetres. The unpictured lengths and clasp are estimates."""
from math import exp, sin, cos, atan2, degrees, dist
from build123d import (Axis, Box, Compound, Cylinder, Face, Location, Plane,
                       Shell, Solid, fillet)
from cad.exterior.case_crystal import _build_crown_maltese_relief

PIN_Y = 22.15
PIN_Z = -0.62
# Small gaps between leather, shoulders and the two blind holes.
HALF = 10.395
EDGE = 1.73
KNOTS = (0., .018, .17, .51, .83, .982, 1.)


def _height(y):
    s = y - PIN_Y
    return PIN_Z - 0.198*s + 0.00078*s*s


def _width(y):
    return HALF - 1.44*(1-exp(-max(0,y-24)/27))


def _end_y(x, y, end, long):
    if y == 20.76:
        return y - 1.83*(x/HALF)**2
    if y == end:
        return y - (7.8 if long else 0.28)*(x/_width(y))**2
    return y


def _panel(y0, y1, row, col, sign, end, long):
    # Each scale is a double-curved Bezier patch. Adjacent control nets share
    # boundaries exactly. Low, gently wandering valleys follow the belly cut.
    grid = []
    for j,v in enumerate(KNOTS):
        y = y0 + (y1-y0)*v
        half = _width(y)
        rim = half-EDGE
        split = 0.82*sin(1.49*(row+v)+0.7*long) + 0.24*cos(4.3*(row+v))
        bounds = (-half,-rim,split,rim,half)
        strip = []
        for i,u in enumerate(KNOTS):
            x = bounds[col]*(1-u)+bounds[col+1]*u
            yy = _end_y(x,y,end,long)
            inner = col in (1,2)
            if inner:
                # Irregular transverse creases, with continuous boundaries at each row.
                f = (row+v)
                twist = (0.5*sin(1.75*f+0.45*x)+0.22*cos(f*2.2-0.64*x))
                yy += twist*(1-(x/rim)**2)*min(1,f,end-y)
            edge = 0.96
            if inner:
                bulge = (0.94 if sign>0 else 0.23)*exp(-max(y-PIN_Y,0)/53)
                edge += bulge*(1-(x/rim)**2)
                if i not in (0,6) and j not in (0,6):
                    edge += (0.148 if sign>0 else 0.108)*(1+0.12*sin(row*3.2+col))
            else:
                k = i if col == 0 else 6-i
                edge -= (0.34,0.082,0.,0.,0.,0.,0.)[k]
            strip.append((x,yy,_height(yy)+sign*edge))
        grid.append(strip)
    return grid


def _bar(radius, length, x, y, z):
    return Cylinder(radius,length).rotate(Axis.Y,90).move(Location((x,y,z)))


def _hide(long):
    rows = [20.76,25.7,33.6,43.8,51.3,60.7,68.6,79.4]
    rows += [88.6,98.2,109.3,117.8,136.3] if long else [87.1,96.5]
    faces = []
    def close(p,q):
        faces.append(Face.make_bezier_surface([p,q]))
    for row,(y0,y1) in enumerate(zip(rows,rows[1:])):
        for col in range(4):
            front,back = [_panel(y0,y1,row,col,s,rows[-1],long) for s in (1,-1)]
            faces.extend(Face.make_bezier_surface(net) for net in (front,back))
            if row == 0:
                close(front[0],back[0])
            if y1 == rows[-1]:
                close(front[-1],back[-1])
            if col in (0,3):
                k = 0 if col == 0 else -1
                close([r[k] for r in front],[r[k] for r in back])
    body = Solid(Shell(faces))
    body -= _bar(0.68,22,0,PIN_Y,PIN_Z)
    if long:
        holes = [Cylinder(0.94,6).move(Location((0,y,_height(y))))
                 for y in (87,93.5,100,106.5,113,119.5,126)]
        body -= Compound(children=holes)
    else:
        body -= _bar(0.64,21,0,94.95,_height(94.95))
    return body


def _stitches(long):
    # Hand saddle stitch, slightly oblique on both faces. Keep the fold clear.
    stitches = []
    for sign in (1,-1):
        for side in (1,-1):
            for i in range(47 if long else 32):
                y = 25.94 + i*2.085
                def point(yy, shift):
                    return (side*(_width(yy)-0.92+shift), yy, _height(yy)+sign*1.095)
                a,b = point(y,-0.092),point(y+1.84,0.092)
                thread = Cylinder(0.137,dist(a,b))
                thread = fillet(thread.edges().filter_by(Plane.XY), radius=0.115)
                thread = thread.rotate(Axis.X,-90+degrees(atan2(b[2]-a[2],b[1]-a[1])))
                thread = thread.rotate(Axis.Z,-degrees(atan2(b[0]-a[0],b[1]-a[1])))
                stitches.append(thread.move(Location(tuple((u+v)/2 for u,v in zip(a,b)))))
    return Compound(children=stitches)


def _spring_bar():
    body = _bar(0.65,20.92,0,PIN_Y,PIN_Z)
    return body + _bar(0.39,23.02,0,PIN_Y,PIN_Z)


def _clasp():
    """Rose gold folding buckle, shown open. Dimensions inferred, not a production drawing."""
    z = _height(94.95)
    def rail(w,l,h,x,y,d,r):
        blank = Box(w,l,h)
        return fillet(blank.edges(),radius=r).move(Location((x,y,z+d)))
    endpin = _bar(0.59,19.76,0,94.95,z)
    frame = rail(20.55,3.9,2.10,0,101.55,0,0.49)
    for side in (-1,1):
        frame += rail(1.11,8.5,2.02,side*9.72,97.75,0,0.47)
    frame += endpin
    # Nested blades under the clasp cover and a barrel hinge at the fold.
    for side in (-1,1):
        frame += rail(1.46,19.8,0.98,side*7.6,112.05,-0.28,0.32)
    frame += _bar(0.86,16.36,0,121.62,z-0.28)
    frame += rail(10.8,2.5,0.95,0,120.82,-0.28,0.33)
    for side in (-1,1):
        frame += rail(1.76,15.8,0.88,side*4.6,113.32,-0.32,0.31)
    frame += rail(11.9,2.5,1.26,0,105.74,-0.27,0.32)
    frame += rail(7.0,5.45,1.28,0,102.85,0.53,0.44)
    emblem = _build_crown_maltese_relief(0,0.34,0,2.37).rotate(Axis.Y,-90)
    return frame + emblem.move(Location((0,102.84,z+1.15)))


def build_strap_parts():
    return {
        "strap_leather_12": _hide(False),
        "strap_leather_6": _hide(True).rotate(Axis.Z,180),
        "strap_thread_12": _stitches(False),
        "strap_thread_6": _stitches(True).rotate(Axis.Z,180),
        "strap_springbars": Compound(children=[_spring_bar(), _spring_bar().rotate(Axis.Z,180)]),
        "strap_clasp": _clasp(),
    }

