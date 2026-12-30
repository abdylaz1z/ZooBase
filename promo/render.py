"""Render a cinematic ZooBase promo from the repository's app screenshots."""
import math, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'promo'
W,H=960,540
FPS=24
DURATION=15
FONT=ROOT/'zoobase/assets/fonts/DejaVuSans-Bold.ttf'
REG=ROOT/'zoobase/assets/fonts/DejaVuSans.ttf'
def font(size,bold=True): return ImageFont.truetype(str(FONT if bold else REG),size)
def clamp(x): return max(0.,min(1.,x))
def smooth(x):
 x=clamp(x); return x*x*(3-2*x)
def rgb(c,a): return tuple(int(v*a) for v in c)
scenes=[
 ('02_home.png','01 / ОБЗОР','Хозяйство','под контролем','Главный экран и задачи хозяйства'),
 ('05_animal_card.png','02 / УЧЁТ','Карточка','животного','Номер, порода, происхождение'),
 ('08_health_record.png','03 / ЗДОРОВЬЕ','История','здоровья','Вакцинации, болезни и обработки'),
 ('09_lambing.png','04 / РЕПРОДУКЦИЯ','Планирование','ягнения','События случки и ягнения'),
 ('10_passport.png','05 / ПАСПОРТ','Цифровой','паспорт','Родословная и ветеринарная история'),
]
def phone(path):
 src=Image.open(OUT/'assets'/path).convert('RGBA')
 src=src.resize((246,532),Image.Resampling.LANCZOS)
 im=Image.new('RGBA',(264,552))
 d=ImageDraw.Draw(im)
 d.rounded_rectangle((0,0,263,551),radius=30,fill=(85,110,121),outline=(162,206,210),width=2)
 d.rounded_rectangle((4,4,259,547),radius=26,fill=(7,15,22))
 mask=Image.new('L',src.size); ImageDraw.Draw(mask).rounded_rectangle((0,0,245,531),radius=19,fill=255)
 im.paste(src,(9,10),mask)
 return im
phones=[phone(s[0]) for s in scenes]
# Precomputed vignette / colored light field.
yy,xx=np.mgrid[0:H,0:W]
base=np.zeros((H,W,3),dtype=np.float32)
base[:]=[5,12,23]
base+=np.exp(-(((xx-W*.65)/(W*.48))**2+((yy-H*.42)/(H*.68))**2)*2)[...,None]*np.array([0,39,45])
base+=np.exp(-(((xx-W*.1)/(W*.42))**2+((yy-H*.1)/(H*.5))**2)*1.5)[...,None]*np.array([15,10,37])
base=np.clip(base,0,255).astype('uint8')
rng=np.random.default_rng(19)
particles=rng.uniform(-1,1,(100,3))
def project(x,y,z,cam):
 yaw,roll,dist,shift=cam
 c,s=math.cos(yaw),math.sin(yaw)
 X=c*x+s*z; Z=-s*x+c*z
 depth=max(1.1,dist+Z)
 u= X*680/depth; v= -y*680/depth
 c,s=math.cos(roll),math.sin(roll)
 return (W/2+shift+c*u-s*v,H/2+s*u+c*v)
def warp(im,quad):
 # PIL expects output-to-input projective mapping.
 src=[(0,0),(im.width,0),(im.width,im.height),(0,im.height)]
 A=[]; B=[]
 for (x,y),(u,v) in zip(quad,src):
  A.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
  B.extend([u,v])
 try: co=np.linalg.solve(np.array(A),np.array(B))
 except np.linalg.LinAlgError: return Image.new('RGBA',(W,H))
 return im.transform((W,H),Image.Transform.PERSPECTIVE,co,Image.Resampling.BICUBIC)
def titlecard(index):
 _,tag,a,b,sub=scenes[index]
 im=Image.new('RGBA',(465,236)); d=ImageDraw.Draw(im)
 d.rounded_rectangle((0,7,27,11),2,fill=(53,240,207))
 d.text((39,0),tag,font=font(15),fill=(74,239,210))
 size=45 if len(a)>10 else 53
 d.text((0,37),a,font=font(size),fill=(243,249,250),stroke_width=0)
 d.text((0,100),b,font=font(53),fill=(76,238,207))
 d.text((2,185),sub,font=font(15,False),fill=(172,197,208))
 return im
cards=[titlecard(i) for i in range(len(scenes))]
def frame(n):
 t=n/FPS
 idx=min(4,int(t/2.7)) if t<13.5 else 5
 if idx==5: return finale(t,n)
 p=(t-idx*2.7)/2.7
 # Fast approach, orbit, and whip departure on each shot.
 enter=math.exp(-p*15); leave=math.exp(-(1-p)*15)
 direction=1 if idx%2==0 else -1
 yaw=direction*(.52*math.sin(p*math.pi*1.7)-.28 + 1.02*(leave-enter))
 roll=direction*(.075*math.sin(p*math.tau)+.32*(leave-enter))
 dist=5.15+.38*math.cos(p*math.tau)-.65*enter+1.45*leave
 shift=direction*(170 + 155*(enter-leave))
 cam=(yaw,roll,dist,shift)
 im=Image.fromarray(base).convert('RGBA')
 fx=Image.new('RGBA',(W,H))
 d=ImageDraw.Draw(fx,'RGBA')
 # perspective floor and architecture sweep past the lens
 for k in range(-12,13):
  pts=[project(k*.72,-2.15,z, (yaw*.35,roll*.45,8.7,shift*.24)) for z in (-5,0,5,10,16)]
  d.line(pts,fill=(40,176,174,20),width=1)
 for k in range(-6,24):
  z=k*.75-p*.75
  d.line([project(x,-2.15,z,(yaw*.35,roll*.45,8.7,shift*.24)) for x in (-9,0,9)],fill=(40,176,174,18),width=1)
 for j in range(3):
  rad=2.1+j*.42
  pts=[project(rad*math.cos(a),rad*.72*math.sin(a),1.8+j*.25,(yaw*.7,roll*.7,8.8,shift*.65)) for a in np.linspace(0,math.tau,100)]
  d.line(pts,fill=(34,208,184,52-j*12),width=2)
 for j,(x,y,z) in enumerate(particles):
  X=(x*W*.65+W/2+direction*(p-.5)*z*95)%W
  Y=(y*H*.57+H/2+math.sin(t*.7+j)*8)%H
  alpha=int(35+45*(z+1)/2)
  d.line((X,Y,X+direction*(2+9*abs(z))*(.4+enter+leave),Y),fill=(76,239,207,alpha),width=1)
 im=Image.alpha_composite(im,fx)
 d=ImageDraw.Draw(im,'RGBA')
 # Extruded bezel under the screen.
 pw,ph=1.78,3.72
 verts=[(-pw/2,ph/2),(pw/2,ph/2),(pw/2,-ph/2),(-pw/2,-ph/2)]
 q=[project(x,y,0,cam) for x,y in verts]
 qb=[project(x,y,.12,cam) for x,y in verts]
 d.polygon(qb,fill=(21,52,60,255))
 for k in range(4):
  d.polygon([q[k],q[(k+1)%4],qb[(k+1)%4],qb[k]],fill=(39,83,88,255))
 im=Image.alpha_composite(im,warp(phones[idx],q))
 # Floating typographic layer on the opposite side.
 card=cards[idx].copy()
 if direction<0:
  tx=490
 else: tx=42
 ty=147+int(13*math.sin(p*math.pi*2))
 opacity=int(255*min(1,p*12,(1-p)*12))
 card.putalpha(card.getchannel('A').point(lambda a:a*opacity//255))
 im.alpha_composite(card,(tx,ty))
 d=ImageDraw.Draw(im,'RGBA')
 d.text((35,25),'ZOOBASE  /  MOBILE',font=font(13),fill=(178,220,218,230))
 d.line((35,49,168,49),fill=(57,215,193,180),width=2)
 for k in range(5):
  d.rounded_rectangle((35+k*22,507,49+k*22,510),2,fill=(62,234,202,230 if k==idx else 65))
 # Whip light streak on shot boundaries.
 flash=max(enter,leave)
 if flash>.08:
  for k in range(7):
   y=45+k*75
   d.line((0,y,W,y+direction*20),fill=(80,248,220,int(90*flash)),width=max(1,int(3*flash)))
 return im.convert('RGB')
def finale(t,n):
 p=clamp((t-13.5)/1.5)
 im=Image.fromarray(base).convert('RGBA')
 fx=Image.new('RGBA',(W,H))
 d=ImageDraw.Draw(fx,'RGBA')
 for j in range(12):
  r=35+j*36+18*math.sin(p*math.pi)
  d.ellipse((W/2-r*1.5,H/2-r*.52,W/2+r*1.5,H/2+r*.52),outline=(40,219,186,max(12,90-j*6)),width=2)
 im=Image.alpha_composite(im,fx)
 d=ImageDraw.Draw(im,'RGBA')
 size=int(84+25*math.exp(-p*9))
 f=font(size); word='ZooBase'
 box=d.textbbox((0,0),word,font=f)
 d.text(((W-(box[2]-box[0]))/2,185),word,font=f,fill=(238,251,249))
 sub='Учёт стада в одном приложении'
 box=d.textbbox((0,0),sub,font=font(21,False))
 d.text(((W-box[2])/2,310),sub,font=font(21,False),fill=(80,235,204))
 return im.convert('RGB')
def audio():
 sr=44100; count=sr*DURATION
 t=np.arange(count)/sr
 mix=np.zeros(count)
 rand=np.random.default_rng(33)
 def add(start,dur,fn):
  off=int(start*sr); length=min(int(dur*sr),count-off)
  if length>0: mix[off:off+length]+=fn(np.arange(length)/sr)
 for beat in np.arange(0,DURATION,.375):
  add(beat,.22,lambda x: .48*np.sin(2*np.pi*(48*x+38*(1-np.exp(-x*35))/35))*np.exp(-x*19))
 for beat in np.arange(.1875,DURATION,.1875):
  add(beat,.065,lambda x: .065*rand.standard_normal(len(x))*np.exp(-x*75))
 for i,start in enumerate(np.arange(0,DURATION,1.5)):
  freq=[110,130.81,98,146.83][i%4]
  add(start,1.4,lambda x,f=freq: .11*(np.sin(2*np.pi*f*x)+.35*np.sin(2*np.pi*f*2*x))*np.minimum(1,x*15)*np.exp(-x*2))
 for s in [2.7,5.4,8.1,10.8,13.5]:
  add(s-.22,.45,lambda x: .12*rand.standard_normal(len(x))*np.sin(np.pi*x/.45)**2)
 mix*=np.minimum(1,t*12)*np.minimum(1,(DURATION-t)*4)
 mix=np.clip(mix,-.95,.95)
 with wave.open(str(OUT/'sound.wav'),'wb') as f:
  f.setparams((1,2,sr,0,'NONE','not compressed')); f.writeframes((mix*32767).astype('<i2').tobytes())
if __name__=='__main__':
 audio()
 cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(OUT/'sound.wav'),'-c:v','libx264','-preset','ultrafast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',str(OUT/'ZooBase-promo.mp4')]
 proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
 for n in range(FPS*DURATION):
  im=frame(n)
  if n in (20,85,150,220,340): im.save(OUT/f'preview-{n}.png')
  proc.stdin.write(im.tobytes())
 proc.stdin.close()
 if proc.wait(): raise SystemExit('ffmpeg failed')
