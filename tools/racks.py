"""Batch static hardware by material. Keep service parts as separate nodes."""

from math import cos, sin, pi

import bpy
from mathutils import Vector

from robowire.station import BUTTON, CENTER, HEIGHT, RAIL, SLOT, SPACING, U


class Parts:
    def __init__(self):
        self.points, self.faces, self.colors = [], [], []

    def box(self, x, y, z, w, d, h, color):
        start = len(self.points)
        self.points.extend((x+i*w/2, y+j*d/2, z+k*h/2)
                           for k in (-1, 1) for i, j in [(-1,-1),(1,-1),(1,1),(-1,1)])
        for face in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            self.faces.append(tuple(start+i for i in face))
            self.colors.append(color)

    def cable(self, points, radius, color):
        for n, p in enumerate(points):
            tangent = Vector(points[min(n+1,len(points)-1)])-Vector(points[max(0,n-1)])
            a = tangent.cross(Vector((0,1,0))).normalized()
            b = tangent.normalized().cross(a)
            start = len(self.points)
            for i in range(6):
                t = i*pi/3
                self.points.append(Vector(p)+radius*(cos(t)*a+sin(t)*b))
                if n:
                    j, k = start+i, start+(i+1)%6
                    self.faces.append((j-6,k-6,k,j))
                    self.colors.append(color)

    def mesh(self, name, materials):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.points, [], self.faces)
        names = list(dict.fromkeys(self.colors))
        for key in names:
            data.materials.append(materials[key])
        data.polygons.foreach_set("material_index", [names.index(c) for c in self.colors])
        data.update()
        return data


def module(parts, z, service=False):
    b = parts.box
    if service:
        # Cut through the fascia and body: no solid box across the drive bay.
        b(0,-.052,z,.445,.556,.085,"case")
        for x,w in [(-.192,.06),(.077,.29)]:
            b(x,-.428,z,w,.196,.085,"case")
            b(x,-.531,z,w,.009,.082,"metal")
        for direction in (-1,1):
            b(-.115,-.454,z+direction*.037,.095,.19,.008,"silver")
        b(-.115,-.491,z-.019,.093,.142,.01,"metal")
    else:
        b(0, -.15, z, .445, .752, 2*U-.003, "case")
        b(0, -.527, z, RAIL, .009, .083, "metal")
    for side in (-1, 1):
        b(side*.228, -.12, z, .009, .86, .032, "metal")
        b(side*.23, -.545, z, .018, .021, .062, "rubber")
        for direction in (-1, 1):
            b(side*.23, -.558, z+direction*.02, .009, .005, .007, "silver")
    for j in range(6):
        x = -.175+j*.07
        if service and j < 2:
            continue
        b(x, -.535, z, .066, .012, .072, "rubber")
        b(x, -.543, z, .057, .006, .055, "case")
        b(x-.022, -.549, z, .007, .007, .05, "metal")
        b(x+.019, -.549, z+.015, .005, .004, .012, "led")
        for line in range(4):
            b(x-.002, -.548, z-.019+line*.012, .028, .004, .005, "rubber")
    for side in (-1,1):
        b(.132*side, .256, z, .156, .075, .066, "rubber")
        b(.132*side, .297, z, .082, .008, .022, "metal")
        b(.175*side, .30, z, .006, .01, .009, "led")


def cabinet(materials, variant=0, units=42, width=.79, depth=1.16):
    if width < .60 or depth < 1.12 or units < 32:
        raise ValueError("Service chassis requires at least 600 x 1120 mm and 32 U")
    p = Parts()
    b, top = p.box, .12+U*units
    for side in (-1,1):
        x = side*(width/2-.014)
        b(x, 0, top/2, .025, depth-.015, top, "case")
        b(x, -.565, top/2, .031, .024, top, "metal")
        b(side*.25, -.511, top/2, .022, .045, top, "silver")
        b(side*.301, -.464, top/2, .079, .099, top, "rubber")
        b(side*.316, .45, top/2, .052, .084, top, "rubber")
        for j in range(units):
            z = .12+(j+.5)*U
            b(side*.25, -.536, z, .01, .008, .012, "rubber")
            b(side*.316, .502, z, .028, .022, .026, "metal")
        for k in range(5):
            b(side*(.279+.012*k), -.53, top/2, .008, .009, top-.08,
              ("blue","rubber","teal","rubber","orange")[k])
        for k in range(12):
            b(side*.303, -.54, .17+k*.15, .076, .015, .013, "case")
    b(0, 0, .053, width, depth, .106, "rubber")
    b(0, 0, top+.061, width, depth, .122, "case")
    for k in range(18):
        b(0, -.355+k*.042, top+.124, .52, .023, .004, "rubber")
    for i in range(0,units-4,2):
        z = .12+(i+1)*U
        if variant == 3 and i in (20,24,28):
            continue
        if (i+2*variant)%10==2 or i > units-10:
            b(0, -.11, z, RAIL, .86, .082, "rubber")
            for j in range(20):
                b(-.2+.021*j, -.546, z, .009, .009, .058, "metal")
        else:
            module(p,z)
    for n in range(2):
        z = top-(n*2+1)*U
        b(0, -.2, z, RAIL, .66, .084, "metal")
        for i in range(24):
            x = -.212+.0184*i
            b(x, -.534, z, .015, .011, .032, "rubber")
            b(x, -.54, z+.024, .008, .005, .005, "led")
            if i%3 == variant%3:
                end = -.295 if x < 0 else .295
                p.cable([(x,-.542,z), (x,-.568,z-.016), (x*.8+end*.2,-.584,z-.042),
                         (x*.3+end*.7,-.584,z-.067), (end,-.55,z-.095)],
                        .004, ("blue","orange","teal")[(n+i//3)%3])
    return p.mesh(f"Rack_{variant}",materials)


def service_parts(parent, materials):
    def attach(name, p, pos):
        obj = bpy.data.objects.new(name, p.mesh(name, materials))
        bpy.context.scene.collection.objects.link(obj)
        obj.parent, obj.location = parent, pos
        return obj

    for offset, name in [(0, "Server_U25"), (SPACING,"SpareBay"), (-SPACING,"ReturnBay")]:
        p = Parts()
        module(p,0,True)
        attach(name,p,(0,0,HEIGHT+offset))
    for name, offset in [("SSD_A",0),("SSD_B",SPACING)]:
        p = Parts()
        p.box(0,.084,0,.069,.106,.028,"silver")
        p.box(0,.034,0,.074,.012,.031,"rubber")
        p.box(0,.012,0,.034,.047,.022,"metal")
        p.box(0,-.012,0,.03,.004,.018,"orange" if name=="SSD_A" else "teal")
        p.box(0,-.015,0,.017,.002,.004,"rubber")
        attach(name,p,(CENTER-SLOT,-.585,HEIGHT+offset))
    p = Parts()
    p.box(0,0,0,.023,.018,.023,"orange")
    attach("ReleaseButton",p,(CENTER-BUTTON,-.555,HEIGHT))
    for side in (-1,1):
        p = Parts()
        p.box(0,-.206,0,.19,.32,.072,"case")
        p.box(0,-.046,0,.19,.008,.069,"rubber")
        for j in range(10):
            p.box(-.085+j*.006,-.04,0,.003,.007,.05,"metal")
        p.box(.063,-.042,0,.042,.009,.027,"silver")
        p.box(.063,-.036,0,.036,.006,.021,"rubber")
        p.box(.043,-.036,.024,.007,.008,.005,"led")
        p.box(0,-.016,0,.04,.06,.027,"orange")
        p.box(0,.015,0,.029,.004,.01,"rubber")
        attach(f"PSU_{'A' if side<0 else 'B'}",p,(side*.107,.585,HEIGHT))
    for side in (-1,1):
        p = Parts()
        p.box(0,0,0,.008,.86,.033,"silver")
        attach(f"Rail_{'L' if side<0 else 'R'}",p,(side*.235,-.09,HEIGHT))
    p = Parts()
    for x in (.012,.738):
        p.box(x,0,1,.023,.024,1.99,"metal")
    for z in (.015,1.982):
        p.box(.375,0,z,.75,.024,.03,"metal")
    for i in range(66):
        p.box(.375,0,.044+i*.029,.72,.012,.008,"rubber")
    p.box(.68,-.022,1,.028,.028,.165,"silver")
    door = attach("ServiceDoor",p,(.376,-.61,0))
    door.rotation_euler.z = -pi/2
