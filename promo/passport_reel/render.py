"""Render the vertical ZooBase passport reel with a moving perspective camera."""
import argparse
import json
import math
import os
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from sheep import sheep

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
SCENES = json.loads((ROOT / "scenes.json").read_text())
W, H, FPS = 720, 1280, 24
FONT = REPO / "zoobase/assets/fonts/DejaVuSans-Bold.ttf"
REG = REPO / "zoobase/assets/fonts/DejaVuSans.ttf"
WHITE, GOLD, INK = (247, 251, 255), (255, 184, 30), (8, 27, 62)
RESAMPLE = Image.Resampling.BICUBIC

def clamp(x): return min(1, max(0, x))
def ease(x):
    x = clamp(x)
    return x*x*(3-2*x)
def out(x): return 1-(1-clamp(x))**3
def font(n, bold=True): return ImageFont.truetype(str(FONT if bold else REG), n)

def shadow_text(text, size, color, max_width=665):
    f=font(size)
    b=f.getbbox(text)
    mask=Image.new("L",(b[2]-b[0]+12,b[3]-b[1]+12))
    ImageDraw.Draw(mask).text((6-b[0],6-b[1]),text,font=f,fill=255,stroke_width=1)
    # Condensed lettering, as in the reference.
    width=min(max_width, round(mask.width*.79))
    mask=mask.resize((width,mask.height),Image.Resampling.LANCZOS)
    layer=Image.new("RGBA",(width+16,mask.height+18))
    shade=Image.new("L",layer.size)
    shade.paste(mask,(8,12))
    shade=shade.filter(ImageFilter.GaussianBlur(4))
    layer.paste((5,23,56,210),(0,0),shade)
    fill=Image.new("RGBA",mask.size,color+(255,))
    layer.paste(fill,(8,3),mask)
    return layer

def pill(text):
    f=font(23)
    box=f.getbbox(text)
    w=box[2]-box[0]+42
    im=Image.new("RGBA",(w,49))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((1,2,w-2,47),radius=22,fill=GOLD)
    d.text((w/2,24),text,font=f,fill=INK,anchor="mm")
    return im

def make_background(seed):
    bw,bh=850,1460
    yy,xx=np.mgrid[:bh,:bw]
    y=yy/bh
    glow=np.exp(-((xx-bw*.38)/(bw*.68))**2-((yy-bh*.31)/(bh*.39))**2)
    top=np.array([16,58,117]); bottom=np.array([5,23,58])
    rgb=top[None,None,:]*(1-y[...,None])+bottom[None,None,:]*y[...,None]
    rgb=rgb+glow[...,None]*np.array([26,82,125])
    rng=np.random.default_rng(seed)
    rgb+=rng.normal(0,1.15,(bh,bw,1))
    im=Image.fromarray(np.clip(rgb,0,255).astype("uint8")).convert("RGBA")
    layer=Image.new("RGBA",im.size)
    d=ImageDraw.Draw(layer)
    # Angular mountain silhouettes and broad rays of light.
    d.polygon([(0,480),(230,300),(400,525),(610,350),(850,505),(850,760),(0,760)],fill=(76,150,228,43))
    d.polygon([(0,575),(190,420),(340,590),(570,440),(850,610),(850,900),(0,900)],fill=(15,57,116,100))
    d.polygon([(0,575),(190,420),(118,565)],fill=(122,185,244,55))
    d.polygon([(340,590),(570,440),(502,589)],fill=(98,169,236,60))
    d.polygon([(0,760),(185,640),(330,730),(650,555),(850,690),(850,1100),(0,1100)],fill=(7,38,87,90))
    d.polygon([(650,555),(850,690),(723,660)],fill=(66,128,199,70))
    for k in range(6):
        x=70+k*160
        d.polygon([(x,-20),(x+22,-20),(x-330,850),(x-420,850)],fill=(108,181,255,10))
    for _ in range(135):
        x=rng.uniform(0,bw); y0=rng.uniform(0,bh)
        r=rng.choice([1,1,1,2])
        d.ellipse((x,y0,x+r,y0+r),fill=(182,218,255,int(rng.uniform(35,115))))
    return Image.alpha_composite(im,layer).convert("RGB")

BACKS=[make_background(i+3) for i in range(3)]
TITLES=[(shadow_text(s["title"][0],76,WHITE),shadow_text(s["title"][1],76,GOLD),pill(s["tag"])) for s in SCENES]

def phone_face(scene, index):
    src=Image.open(ROOT/"assets"/scene["screen"]).convert("RGB")
    if index==6:
        src=Image.open(ROOT/"assets"/"10_passport.png").convert("RGB")
    # Keep the full width of the real interface. The header stays visible
    # while the content scrolls to the relevant section.
    sw,sh=src.size
    offsets={3:205,4:700}
    if index in offsets:
        offset=offsets[index]
        header=src.crop((0,0,sw,126))
        scrolled=Image.new("RGB",(sw,sh),src.getpixel((sw//2,sh-2)))
        scrolled.paste(src.crop((0,offset,sw,sh)),(0,126))
        scrolled.paste(header,(0,0))
        src=scrolled
    w,h=430,930
    im=Image.new("RGBA",(w,h))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,w-1,h-1),radius=46,fill=(71,99,137),outline=(139,177,216),width=3)
    d.rounded_rectangle((4,4,w-5,h-5),radius=42,fill=(9,17,33))
    screen=src.resize((w-18,h-20),Image.Resampling.LANCZOS)
    mask=Image.new("L",screen.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,screen.width-1,screen.height-1),radius=35,fill=255)
    im.paste(screen,(9,10),mask)
    return im
PHONES=[phone_face(s,i) for i,s in enumerate(SCENES)]

def mini_card(index):
    # A magnified piece of the actual app screen, in a floating frame.
    if index not in (1,2,3,4,5): return None
    scene=SCENES[index]
    src=Image.open(ROOT/"assets"/scene["screen"]).convert("RGB")
    boxes={1:(28,725,796,820),2:(28,540,796,930),
           3:(28,250,796,760),4:(28,1200,796,1560),5:(0,0,824,700)}
    src=src.crop(boxes[index])
    w=204
    h=max(45,min(155,round(w*src.height/src.width)))
    src=src.resize((w,h),Image.Resampling.LANCZOS)
    panel=Image.new("RGBA",(w+12,h+12))
    d=ImageDraw.Draw(panel)
    d.rounded_rectangle((0,0,w+11,h+11),radius=14,fill=(255,192,43),outline=(255,229,160),width=2)
    mask=Image.new("L",src.size)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),radius=9,fill=255)
    panel.paste(src,(6,6),mask)
    return panel
CARDS=[mini_card(i) for i in range(len(SCENES))]

def project(im, cx, cy, width, height, yaw, roll, perspective=.16):
    # Perspective projection of a plane, with a small edge-on depth.
    pts=[]
    c,s=math.cos(yaw),math.sin(yaw)
    cr,sr=math.cos(roll),math.sin(roll)
    for x,y in [(-width/2,-height/2),(width/2,-height/2),(width/2,height/2),(-width/2,height/2)]:
        z=-x*s
        factor=1/(1+z*perspective/width)
        u=x*c*factor; v=y*factor
        pts.append((cx+cr*u-sr*v,cy+sr*u+cr*v))
    x0=max(0,int(min(x for x,y in pts))-2); y0=max(0,int(min(y for x,y in pts))-2)
    x1=min(W,int(max(x for x,y in pts))+3); y1=min(H,int(max(y for x,y in pts))+3)
    if x0>=x1 or y0>=y1: return None,(0,0)
    A=[]; B=[]
    for (x,y),(u,v) in zip(pts,[(0,0),(im.width,0),(im.width,im.height),(0,im.height)]):
        x-=x0; y-=y0
        A.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
        B.extend([u,v])
    coeff=np.linalg.solve(np.array(A),np.array(B))
    return im.transform((x1-x0,y1-y0),Image.Transform.PERSPECTIVE,coeff,RESAMPLE),(x0,y0)

def place_project(im, obj, *args):
    part,pos=project(obj,*args)
    if part: im.alpha_composite(part,pos)

def pdf_face():
    src=Image.open(ROOT/"assets"/"15_passport_pdf.png").convert("RGB")
    page=Image.new("RGBA",(460,650),(251,252,255,255))
    page.paste(src.resize((448,638),Image.Resampling.LANCZOS),(6,6))
    return page
PDF=pdf_face()

def make_symbol(index):
    # Bevelled, lit symbols for the feature highlights.
    im=Image.new("RGBA",(180,180))
    d=ImageDraw.Draw(im)
    for j in range(12,0,-1):
        d.ellipse((17,17+j,163,163+j),fill=(143+j*3,75+j*3,13,255))
    d.ellipse((16,15,164,163),fill=(255,188,34),outline=(255,225,136),width=4)
    d.ellipse((26,25,154,153),fill=(14,53,104),outline=(255,216,107),width=2)
    c=(255,202,69)
    if index==2:
        d.rounded_rectangle((50,57,130,119),radius=9,outline=c,width=5)
        d.ellipse((61,69,81,89),fill=c)
        d.line((91,76,119,76),fill=c,width=5)
        d.line((61,103,118,103),fill=c,width=5)
    elif index==3:
        d.line((90,72,90,91,58,91,58,111),fill=c,width=5)
        d.line((90,91,122,91,122,111),fill=c,width=5)
        for x,y in [(90,62),(58,117),(122,117)]:
            d.ellipse((x-11,y-11,x+11,y+11),fill=c)
    elif index==4:
        d.rounded_rectangle((80,51,100,125),radius=4,fill=c)
        d.rounded_rectangle((53,78,127,98),radius=4,fill=c)
    elif index==5:
        d.rounded_rectangle((59,48,120,127),radius=6,outline=c,width=5)
        for y in (72,88,104): d.line((72,y,107,y),fill=c,width=4)
    return im
SYMBOLS={i:make_symbol(i) for i in (2,3,4,5)}

def sheep_sprites():
    return [sheep(math.radians(a)) for a in range(-75,76,5)]

def sprite_at(sprites, angle):
    idx=clamp((math.degrees(angle)+75)/150)*(len(sprites)-1)
    a=int(idx); b=min(a+1,len(sprites)-1)
    return Image.blend(sprites[a],sprites[b],idx-a) if a!=b else sprites[a]

def paste_scaled(im, obj, x, y, width, angle=0):
    h=round(obj.height*width/obj.width)
    obj=obj.resize((int(width),h),Image.Resampling.BICUBIC)
    if angle: obj=obj.rotate(angle,Image.Resampling.BICUBIC,expand=True)
    im.alpha_composite(obj,(round(x-obj.width/2),round(y-obj.height/2)))

def make_scene(i,p,t,sprites):
    # Independent camera paths make every shot drift, orbit and gently push in.
    direction=1 if i%2==0 else -1
    back=BACKS[i%len(BACKS)]
    zoom=1.025+.025*math.sin(p*math.pi)
    cw=round(W/zoom); ch=round(H/zoom)
    bx=round((back.width-cw)/2+direction*13*math.sin(p*math.tau))
    by=round((back.height-ch)/2+10*math.cos(p*math.pi))
    im=back.crop((bx,by,bx+cw,by+ch)).resize((W,H),Image.Resampling.BILINEAR).convert("RGBA")
    # Upper brand line remains on the same visual grid across shots.
    d=ImageDraw.Draw(im)
    d.text((34,28),"ZooBase",font=font(23),fill=WHITE)
    d.rounded_rectangle((145,34,171,38),radius=2,fill=GOLD)
    d.text((686,37),f"{i+1:02} / 08",font=font(17),fill=(178,209,245),anchor="rm")
    title1,title2,tag=TITLES[i]
    for obj,y,delay in [(title1,92,0),(title2,173,.035),(tag,273,.075)]:
        enter=out((p-delay)/.13) if i else 1
        if enter<=0: continue
        layer=obj.copy()
        if enter<1: layer.putalpha(layer.getchannel("A").point(lambda a:int(a*enter)))
        im.alpha_composite(layer,((W-layer.width)//2,round(y+(1-enter)*26)))
    # A phone rises into view and rotates around its vertical axis.
    settle=out(p/.16) if i else 1
    yaw=direction*(.16+.42*math.sin(p*math.tau*.85-.7))
    roll=direction*(.060*math.sin(p*math.tau)-.025)
    cx=W/2+direction*26*math.sin(p*math.tau*.7)
    cy=780+(1-settle)*68+12*math.sin(p*math.pi*1.6)
    scale=.95+(.15 if i in (3,4,6) else .10)*math.sin(p*math.pi)
    pw,ph=350*scale,757*scale
    # Soft projected shadow behind the handset.
    sh=Image.new("RGBA",(W,H))
    sd=ImageDraw.Draw(sh)
    sd.ellipse((cx-200,cy+335,cx+220,cy+410),fill=(1,12,37,150))
    im=Image.alpha_composite(im,sh.filter(ImageFilter.GaussianBlur(19)))
    place_project(im,PHONES[i],cx+5,cy+4,pw,ph,yaw,roll,.24)
    if i==6:
        # A real exported PDF moves forward from the phone.
        place_project(im,PDF,374+15*math.sin(p*math.pi),795,430,608,-.10+.10*math.sin(p*math.pi),-.05,.10)
    if CARDS[i]:
        side=-1 if i%2 else 1
        x=115 if side<0 else 605
        y=795+46*math.sin(p*math.tau*.75)
        card=CARDS[i]
        shadow=Image.new("RGBA",(card.width+24,card.height+24))
        ImageDraw.Draw(shadow).rounded_rectangle((12,12,card.width+12,card.height+12),radius=15,fill=(0,13,43,145))
        paste_scaled(im,shadow.filter(ImageFilter.GaussianBlur(7)),x,y+8,220)
        paste_scaled(im,card,x+side*8*math.cos(p*math.tau),y,204,side*(4+2*math.sin(p*math.tau)))
    if i in SYMBOLS:
        side=1 if i%2 else -1
        x=613 if side>0 else 107
        y=600+20*math.sin(p*math.tau*.8+i)
        paste_scaled(im,SYMBOLS[i],x,y,111,side*(7+5*math.sin(p*math.tau)))
    # Foreground sheep have an independent orbit and parallax.
    angle=direction*(.30+.50*math.sin(p*math.tau*.60))
    s=sprite_at(sprites,angle)
    # Soft contact shadows anchor the foreground figures.
    ground=Image.new("RGBA",(W,H))
    gd=ImageDraw.Draw(ground)
    gd.ellipse((10,1140,295,1171),fill=(0,10,34,155))
    gd.ellipse((435,1142,706,1173),fill=(0,10,34,145))
    im=Image.alpha_composite(im,ground.filter(ImageFilter.GaussianBlur(10)))
    if i in (0,7):
        paste_scaled(im,s,156+12*math.sin(p*math.pi),1083,300,-2)
        paste_scaled(im,sprite_at(sprites,-angle-.32),566,1096,262,3)
    else:
        x=115 if i%2==0 else 608
        paste_scaled(im,s,x+direction*8*math.sin(p*math.tau),1085,205,(-2 if i%2 else 2))
    d=ImageDraw.Draw(im)
    # A short progress rail and an unobtrusive scene caption.
    d.rounded_rectangle((34,1227,686,1232),radius=3,fill=(67,105,158))
    d.rounded_rectangle((34,1227,34+652*(i+p)/len(SCENES),1232),radius=3,fill=GOLD)
    d.text((360,1192),"ЦИФРОВОЙ ПАСПОРТ  /  ZOOBASE",font=font(16),fill=(195,219,251),anchor="mm")
    return im.convert("RGB")

def transition(a,b,u,index):
    u=ease(u)
    if index in (3,6):
        # A push through the picture, with an expanding incoming frame.
        z=1+.35*u
        crop=a.crop((round((W-W/z)/2),round((H-H/z)/2),
                     round((W+W/z)/2),round((H+H/z)/2))).resize((W,H),RESAMPLE)
        incoming=b.resize((round(W*(.76+.24*u)),round(H*(.76+.24*u))),RESAMPLE)
        layer=crop.copy()
        layer.paste(incoming,((W-incoming.width)//2,(H-incoming.height)//2))
        canvas=Image.blend(crop,layer,u)
    else:
        dx=round(W*u)
        canvas=Image.new("RGB",(W,H))
        if index==5:
            dy=round(H*u)
            canvas.paste(a,(0,-dy)); canvas.paste(b,(0,H-dy))
            edge=H-dy
        elif index%2:
            canvas.paste(a,(-dx,0)); canvas.paste(b,(W-dx,0))
            edge=W-dx
        else:
            canvas.paste(a,(dx,0)); canvas.paste(b,(dx-W,0))
            edge=dx
    blur=4*math.sin(math.pi*u)
    if blur>1: canvas=canvas.filter(ImageFilter.GaussianBlur(blur))
    d=ImageDraw.Draw(canvas,"RGBA")
    alpha=int(210*math.sin(math.pi*u))
    if index not in (3,6):
        if index==5:
            d.polygon([(0,edge-3),(W,edge+15),(W,edge+20),(0,edge+3)],fill=(255,189,37,alpha))
        else:
            d.polygon([(edge-3,0),(edge+3,0),(edge-22,H),(edge-28,H)],fill=(255,189,37,alpha))
    return canvas

def audio_and_timing(tmp):
    # Slightly quicken narration without changing its pitch.
    sr=44100
    voices=[]; lengths=[]
    for i in range(len(SCENES)):
        dest=tmp/f"voice{i}.wav"
        subprocess.run(["ffmpeg","-loglevel","error","-y","-i",str(ROOT/"voice"/f"{i:02}.wav"),
                        "-af","atempo=1.10,highpass=f=75,lowpass=f=10500",
                        "-ar",str(sr),"-ac","1",str(dest)],check=True)
        with wave.open(str(dest)) as f:
            v=np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").astype(float)/32768
        # Trim leading/trailing silence while retaining a natural tail.
        nz=np.flatnonzero(np.abs(v)>.012)
        if len(nz): v=v[max(0,nz[0]-int(.08*sr)):min(len(v),nz[-1]+int(.16*sr))]
        voices.append(v)
        lengths.append(math.ceil((len(v)/sr+.72)*FPS))
    starts=np.cumsum([0]+lengths)
    duration=starts[-1]/FPS
    count=round(duration*sr)
    mix=np.zeros(count)
    rng=np.random.default_rng(41)
    t=np.arange(count)/sr
    # Original synthesized percussion, bass and restrained transition effects.
    for beat in np.arange(0,duration,.5):
        k=round(beat*sr); n=min(round(.28*sr),count-k)
        x=np.arange(n)/sr
        mix[k:k+n]+=.15*np.sin(2*np.pi*(49*x+1.2*(1-np.exp(-32*x))))*np.exp(-15*x)
    for beat in np.arange(.25,duration,.5):
        k=round(beat*sr); n=min(round(.075*sr),count-k); x=np.arange(n)/sr
        mix[k:k+n]+=.025*rng.standard_normal(n)*np.exp(-60*x)
    for j,beat in enumerate(np.arange(0,duration,2)):
        k=round(beat*sr); n=min(round(1.8*sr),count-k); x=np.arange(n)/sr
        f=[82.41,98,73.42,110][j%4]
        mix[k:k+n]+=.045*(np.sin(2*np.pi*f*x)+.22*np.sin(4*np.pi*f*x))*np.minimum(1,x*12)*np.exp(-2*x)
    for st in starts[1:-1]/FPS:
        k=max(0,round((st-.18)*sr)); n=min(round(.43*sr),count-k); x=np.arange(n)/sr
        mix[k:k+n]+=.045*rng.standard_normal(n)*np.sin(np.pi*x/.43)**2
    for i,v in enumerate(voices):
        k=round((starts[i]/FPS+.29)*sr)
        n=min(len(v),count-k)
        mix[k:k+n]+=v[:n]*.88
    mix*=np.minimum(1,t*12)*np.minimum(1,(duration-t)*4)
    peak=max(1,np.max(np.abs(mix))/.96)
    out=tmp/"mix.wav"
    with wave.open(str(out),"wb") as f:
        f.setparams((1,2,sr,0,"NONE","not compressed"))
        f.writeframes((mix/peak*32767).astype("<i2").tobytes())
    return starts,out

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",default=str(ROOT/"ZooBase-digital-passport.mp4"))
    parser.add_argument("--preview",action="store_true",help="write a contact sheet of scene midpoints")
    parser.add_argument("--limit",type=int,default=0,help="render only this many frames for testing")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as td:
        starts,audio=audio_and_timing(Path(td))
        sprites=sheep_sprites()
        if args.preview:
            sheet=Image.new("RGB",(4*270,2*480))
            for i in range(len(SCENES)):
                im=make_scene(i,.48,(starts[i]+(starts[i+1]-starts[i])*.48)/FPS,sprites)
                sheet.paste(im.resize((270,480),Image.Resampling.LANCZOS),((i%4)*270,(i//4)*480))
            sheet.save("/tmp/passport-contact.png")
            return
        cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24",
             "-s",f"{W}x{H}","-r",str(FPS),"-i","-","-i",str(audio),
             "-vf","scale=1080:1920:flags=lanczos","-c:v","libx264","-preset","veryfast","-threads","6","-crf","19",
             "-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart","-shortest",args.output]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        total=int(starts[-1])
        try:
            for n in range(min(total,args.limit or total)):
                i=min(len(SCENES)-1,int(np.searchsorted(starts,n,side="right")-1))
                p=(n-starts[i])/(starts[i+1]-starts[i])
                im=make_scene(i,p,n/FPS,sprites)
                if i>0 and n-starts[i]<round(.45*FPS):
                    prev=make_scene(i-1,.98,n/FPS,sprites)
                    im=transition(prev,im,(n-starts[i])/(.45*FPS),i)
                proc.stdin.write(im.tobytes())
                if n%240==0: print(f"{n}/{total}",flush=True)
        finally:
            proc.stdin.close()
        if proc.wait(): raise RuntimeError("ffmpeg failed")
if __name__=="__main__": main()
