"""Synthetic anisotropic .splat background in the station's Three.js frame."""

import random
import struct
from pathlib import Path

output = Path(__file__).resolve().parents[1]/"assets/aisle.splat"
rng = random.Random(74)
cloud = bytearray()


def add(x,y,z,w,h,d,color):
    rgb = [max(0,min(255,c+rng.randint(-5,5))) for c in color]
    cloud.extend(struct.pack("<6f8B",x,y,z,w,h,d,*rgb,240,255,128,128,128))


def row(x,z):
    for j in range(14):
        mid = z+.8*j
        for k in range(35):
            y = .08+k*.057
            add(x,y,mid,.03,.035,.32,(22,30,44))
            for l in range(5):
                add(x-.035,y,mid-.23+l*.118,.009,.016,.048,(50,61,76))
            add(x-.045,y,mid+.25,.007,.007,.009,rng.choice([(68,236,209),(88,145,246),(52,82,96)]))
        for side in (-.37,.37):
            for k in range(22):
                add(x-.05,k*.097,mid+side,.03,.07,.021,(73,84,94))
        add(x-.08,2.1,mid,.06,.06,.3,(89,103,128))
        for k in range(7):
            add(x-.19,2.61+.022*k,mid,.023,.017,.49,(40,85,174) if k%3 else (219,129,42))


row(2.35,-5.4)
for j in range(95):
    x = -5+j*.09
    for k in range(44):
        add(x,.08*k,-4.2,.064,.059,.02,(153,165,185))
        add(x,3.25,-4.2+k*.22,.067,.022,.14,(153,168,185))
    for z in (-3,-1.5,0,1.5,3):
        add(x,3.18,z,.055,.023,.047,(244,252,255) if j%19<15 else (58,70,90))
    for i in range(3):
        add(x,2.72+i*.092,-3.83,.065,.039,.04,(34,67,118))
output.write_bytes(cloud)
print(len(cloud)//32,"Gaussian primitives")
