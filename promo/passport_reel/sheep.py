"""Render a small 3-D sheep using analytically shaded ellipsoids."""
import math
import numpy as np
from PIL import Image

def sheep(yaw=0, width=560, height=440):
    rng = np.random.default_rng(12)
    objects = []
    def ell(pos, radii, color, angle=0):
        objects.append((np.array(pos), np.array(radii), np.array(color)/255, angle))
    wool = (242, 228, 197)
    dark = (48, 52, 67)
    # Feet and legs sit below the wool body.
    for x in (-.49,.49):
        for z in (-.68,.65):
            ell((x,-.72,z),(.13,.43,.14),dark)
            ell((x,-1.05,z+.045),(.18,.15,.24),(36,40,51))
    ell((0,.05,-1.12),(.23,.24,.30),wool)
    ell((0,.05,0),(.78,.72,1.07),(213,196,161))
    # Overlapping tufts on an ellipsoid, distributed without visible rows.
    count = 125
    for i in range(count):
        v = 1 - 2*(i+.5)/count
        a = i*math.pi*(3-math.sqrt(5))
        h = math.sqrt(1-v*v)
        pos = (.70*h*math.cos(a), .06+.64*v, .98*h*math.sin(a))
        r = rng.uniform(.15,.23)
        c = tuple(int(k*rng.uniform(.95,1.03)) for k in wool)
        ell(pos,(r*1.10,r*.94,r*1.06),c)
    # Face, ears, eyes and a little forelock.
    ell((0,.25,1.02),(.42,.48,.43),dark)
    ell((0,.03,1.31),(.32,.26,.35),(63,64,76))
    for s in (-1,1):
        ell((s*.54,.42,1.00),(.36,.135,.17),dark,-s*.28)
        ell((s*.57,.435,1.105),(.24,.075,.075),(126,92,86),-s*.28)
        ell((s*.23,.34,1.34),(.115,.135,.095),(25,28,36))
        ell((s*.23-.026,.39,1.413),(.032,.034,.025),(251,245,225))
        ell((s*.12,.015,1.60),(.054,.035,.032),(31,32,39))
    for i in range(14):
        a=i*2.4
        r=.31*math.sqrt((i+.5)/14)
        ell((r*math.cos(a),.64+ .08*(1-r/.31),1.02+r*.72*math.sin(a)),
            (.17,.16,.17),wool)
    cy, sy = math.cos(yaw), math.sin(yaw)
    rot = np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])
    scale = min(width/3.25,height/2.55)
    zbuf = np.full((height,width),-np.inf)
    rgba = np.zeros((height,width,4),dtype=np.uint8)
    light=np.array([-.48,.76,.58]); light/=np.linalg.norm(light)
    for pos, radii, color, tilt in objects:
        ct,st=math.cos(tilt),math.sin(tilt)
        local=np.array([[ct,-st,0],[st,ct,0],[0,0,1]])
        R=rot@local
        center=rot@pos
        Q=R@np.diag(1/radii**2)@R.T
        extent=np.sqrt((R**2)@(radii**2))
        cx=width/2+center[0]*scale
        cyy=height*.51-center[1]*scale
        x0=max(0,int(cx-extent[0]*scale)-2); x1=min(width,int(cx+extent[0]*scale)+3)
        y0=max(0,int(cyy-extent[1]*scale)-2); y1=min(height,int(cyy+extent[1]*scale)+3)
        if x1<=x0 or y1<=y0: continue
        yy,xx=np.mgrid[y0:y1,x0:x1]
        dx=(xx-cx)/scale
        dy=-(yy-cyy)/scale
        A=Q[2,2]
        B=2*(Q[0,2]*dx+Q[1,2]*dy)
        C=Q[0,0]*dx*dx+2*Q[0,1]*dx*dy+Q[1,1]*dy*dy-1
        disc=B*B-4*A*C
        dz=(-B+np.sqrt(np.maximum(disc,0)))/(2*A)
        depth=center[2]+dz
        mask=(disc>=0)&(depth>zbuf[y0:y1,x0:x1])
        if not np.any(mask): continue
        nx=Q[0,0]*dx+Q[0,1]*dy+Q[0,2]*dz
        ny=Q[1,0]*dx+Q[1,1]*dy+Q[1,2]*dz
        nz=Q[2,0]*dx+Q[2,1]*dy+Q[2,2]*dz
        norm=np.sqrt(nx*nx+ny*ny+nz*nz)+1e-9
        diffuse=np.maximum(0,(nx*light[0]+ny*light[1]+nz*light[2])/norm)
        facing=np.maximum(0,nz/norm)
        shade=.40+.53*diffuse+.10*facing
        spec=np.maximum(0,(nx*(-.24)+ny*.40+nz*.88)/norm)**28*.13
        rgb=np.clip(color[None,None,:]*shade[...,None]+spec[...,None]+
                    (1-facing)[...,None]*np.array([.015,.035,.065]),0,1)*255
        region=rgba[y0:y1,x0:x1]
        region[mask,:3]=rgb[mask].astype(np.uint8)
        region[mask,3]=255
        zbuf[y0:y1,x0:x1][mask]=depth[mask]
    return Image.fromarray(rgba)
