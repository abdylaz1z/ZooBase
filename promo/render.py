"""Render a cinematic ZooBase promo from the repository's app screenshots."""
import math, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'promo'
W,H=960,540
FPS=24
DURATION=18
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
 ('06_pedigree_health.png','03 / ЗДОРОВЬЕ','История','здоровья','Вакцинации и обработки в карточке'),
 ('03_tasks.png','04 / ЗАДАЧИ','Планирование','задач','Сроки и напоминания по хозяйству'),
 ('10_passport.png','05 / ПАСПОРТ','Цифровой','паспорт','Родословная и ветеринарная история'),
]
def phone(path):
 src=Image.open(OUT/'assets'/path).convert('RGBA')
 src=src.resize((246,532),Image.Resampling.LANCZOS)
 im=Image.new('RGBA',(264,552))
 d=ImageDraw.Draw(im)
 d.rounded_rectangle((0,0,263,551),radius=30,fill=(108,105,91),outline=(162,151,125),width=2)
 d.rounded_rectangle((4,4,259,547),radius=26,fill=(42,43,35))
 mask=Image.new('L',src.size); ImageDraw.Draw(mask).rounded_rectangle((0,0,245,531),radius=19,fill=255)
 im.paste(src,(9,10),mask)
 return im
phones=[phone(s[0]) for s in scenes]
def detail(index):
 src=Image.open(OUT/'assets'/scenes[index][0]).convert('RGB')
 box=(0,1030,824,1648) if index==2 else (0,0,824,618)
 src=src.crop(box).resize((400,300),Image.Resampling.LANCZOS)
 panel=Image.new('RGBA',(412,312))
 d=ImageDraw.Draw(panel)
 d.rounded_rectangle((0,0,411,311),radius=22,fill=(128,119,97),outline=(173,158,128),width=2)
 mask=Image.new('L',src.size)
 ImageDraw.Draw(mask).rounded_rectangle((0,0,399,299),radius=16,fill=255)
 panel.paste(src,(6,6),mask)
 return panel
details={i:detail(i) for i in (2,3)}
# Warm paper texture and soft directional light.
yy,xx=np.mgrid[0:H,0:W]
base=np.zeros((H,W,3),dtype=np.float32)
base[:]=[237,229,208]
base+=np.exp(-(((xx-W*.30)/(W*.65))**2+((yy-H*.2)/(H*.8))**2))[...,None]*np.array([15,17,23])
base-=np.exp(-(((xx-W*.9)/(W*.4))**2+((yy-H*.9)/(H*.5))**2))[...,None]*np.array([9,11,14])
rng=np.random.default_rng(19)
base+=rng.normal(0,1.25,(H,W,1))
base=np.clip(base,0,255).astype('uint8')
particles=rng.uniform(-1,1,(100,3))
def contours(draw,cx,cy,phase,strength=1):
 # Irregular nested lines recall the contours of a landscape map.
 for j in range(14):
  r=40+j*25
  pts=[]
  for a in np.linspace(0,math.tau,160):
   wobble=1+.09*math.sin(3*a+phase)+.055*math.cos(5*a-phase*.7)
   pts.append((cx+r*1.35*wobble*math.cos(a),cy+r*.67*wobble*math.sin(a)))
  draw.line(pts,fill=(111,119,79,int((53-j*1.8)*strength)),width=1)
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
 d.rounded_rectangle((0,7,27,11),2,fill=(161,82,51))
 d.text((39,0),tag,font=font(15),fill=(104,105,65))
 size=45 if len(a)>10 else 53
 d.text((0,37),a,font=font(size),fill=(37,66,47),stroke_width=0)
 d.text((0,100),b,font=font(53),fill=(157,77,48))
 d.text((2,185),sub,font=font(18,False),fill=(74,82,60))
 return im
cards=[titlecard(i) for i in range(len(scenes))]
def shot(idx,p,t):
 p=clamp(p)
 # Fast approach, orbit, and whip departure on each shot.
 enter=math.exp(-p*15); leave=math.exp(-(1-p)*15)
 direction=1 if idx%2==0 else -1
 yaw=direction*(.52*math.sin(p*math.pi*1.7)-.28 + 1.02*(leave-enter))
 roll=direction*(.075*math.sin(p*math.tau)+.32*(leave-enter))
 dist=5.15+.38*math.cos(p*math.tau)-.65*enter+1.45*leave
 shift=direction*(180 + 130*(enter-leave) + 22*math.sin(p*math.tau))
 cam=(yaw,roll,dist,shift)
 im=Image.fromarray(base).convert('RGBA')
 fx=Image.new('RGBA',(W,H))
 d=ImageDraw.Draw(fx,'RGBA')
 contours(d,W/2+shift*.9, H*.55, p*.45,1.2)
 for j,(x,y,z) in enumerate(particles):
  X=(x*W*.65+W/2+direction*(p-.5)*z*95)%W
  Y=(y*H*.57+H/2+math.sin(t*.7+j)*8)%H
  alpha=int(12+15*(z+1)/2)
  d.ellipse((X,Y,X+1.5,Y+1.5),fill=(110,95,64,alpha))
 im=Image.alpha_composite(im,fx)
 # Extruded bezel under the screen.
 pw,ph=(2.70,2.04) if idx in details else (1.50,3.13)
 verts=[(-pw/2,ph/2),(pw/2,ph/2),(pw/2,-ph/2),(-pw/2,-ph/2)]
 q=[project(x,y,0,cam) for x,y in verts]
 qb=[project(x,y,.12,cam) for x,y in verts]
 face=details.get(idx,phones[idx])
 back=Image.new('RGBA',face.size,(102,91,70,255))
 back.putalpha(face.getchannel('A'))
 im=Image.alpha_composite(im,warp(back,qb))
 im=Image.alpha_composite(im,warp(face,q))
 # Floating typographic layer on the opposite side.
 card=cards[idx]
 if direction<0:
  tx=490
 else: tx=42
 ty=147+int(13*math.sin(p*math.pi*2))
 # Separate lines arrive with a short stagger and settle into place.
 for top,bottom,delay in [(0,30,0),(30,98,.035),(98,172,.07),(172,236,.105)]:
  arrival=smooth((p-delay)/.17)
  opacity=int(255*arrival*min(1,(1-p)*14))
  strip=card.crop((0,top,card.width,bottom))
  strip.putalpha(strip.getchannel('A').point(lambda a:a*opacity//255))
  im.alpha_composite(strip,(tx-direction*int(34*(1-arrival)),ty+top))
 d=ImageDraw.Draw(im,'RGBA')
 d.text((35,25),'ZOOBASE  /  MOBILE',font=font(13),fill=(65,82,53,255))
 d.line((35,49,168,49),fill=(157,77,48,255),width=2)
 for k in range(5):
  d.rounded_rectangle((35+k*22,507,49+k*22,510),2,fill=(157,77,48) if k==idx else (186,178,150))
 return im.convert('RGB')
def brand(p,opening=False):
 p=clamp(p)
 im=Image.fromarray(base).convert('RGBA')
 fx=Image.new('RGBA',(W,H))
 d=ImageDraw.Draw(fx,'RGBA')
 contours(d,W/2,H/2,.5*p,1.5)
 im=Image.alpha_composite(im,fx)
 d=ImageDraw.Draw(im,'RGBA')
 size=int(84+25*math.exp(-p*9))
 f=font(size); word='ZooBase'
 box=d.textbbox((0,0),word,font=f)
 d.text(((W-(box[2]-box[0]))/2,185),word,font=f,fill=(37,66,47))
 sub='Мобильный учёт стада' if opening else 'Добавьте первое животное в ZooBase'
 box=d.textbbox((0,0),sub,font=font(21,False))
 d.text(((W-box[2])/2,310),sub,font=font(21,False),fill=(157,77,48))
 return im.convert('RGB')
def whip(left,right,progress,direction):
 # Integrate several shutter samples while the camera moves between shots.
 result=None
 offsets=np.linspace(-.018,.018,15)
 for j,offset in enumerate(offsets):
  u=smooth(progress+offset)
  dx=int(W*u)
  canvas=Image.new('RGB',(W,H))
  if direction>0:
   canvas.paste(left,(-dx,0)); canvas.paste(right,(W-dx,0))
  else:
   canvas.paste(left,(dx,0)); canvas.paste(right,(dx-W,0))
  result=canvas if result is None else Image.blend(result,canvas,1/(j+1))
 return result
def frame(n):
 t=n/FPS
 boundaries=[1,4,7,10,13,16]
 def at(when):
  if when<1: return brand(when,True)
  if when>=16: return brand((when-16)/2)
  idx=min(4,int((when-1)/3))
  return shot(idx,(when-1-idx*3)/3,when).convert('RGB')
 for i,b in enumerate(boundaries):
  if abs(t-b)<.25:
   # Freeze only the edge of each shot during the half-second whip.
   before=brand(1,True) if i==0 else shot(i-1,.91,t).convert('RGB')
   after=brand(0) if i==5 else shot(i,.09,t).convert('RGB')
   return whip(before,after,(t-b+.25)/.5,1 if i%2==0 else -1)
 return at(t)
def audio():
 sr=44100; count=sr*DURATION
 t=np.arange(count)/sr
 mix=np.zeros(count)
 rand=np.random.default_rng(33)
 def add(start,dur,fn):
  off=int(start*sr); length=min(int(dur*sr),count-off)
  if length>0: mix[off:off+length]+=fn(np.arange(length)/sr)
 for beat in np.arange(0,DURATION,.375):
  add(beat,.22,lambda x: .30*np.sin(2*np.pi*(48*x+38*(1-np.exp(-x*35))/35))*np.exp(-x*19))
 for beat in np.arange(.1875,DURATION,.1875):
  add(beat,.065,lambda x: .065*rand.standard_normal(len(x))*np.exp(-x*75))
 for i,start in enumerate(np.arange(0,DURATION,1.5)):
  freq=[110,130.81,98,146.83][i%4]
  add(start,1.4,lambda x,f=freq: .11*(np.sin(2*np.pi*f*x)+.35*np.sin(2*np.pi*f*2*x))*np.minimum(1,x*15)*np.exp(-x*2))
 for s in [1,4,7,10,13,16]:
  add(s-.22,.45,lambda x: .12*rand.standard_normal(len(x))*np.sin(np.pi*x/.45)**2)
 add(16,1.7,lambda x: .16*(np.sin(2*np.pi*220*x)+.5*np.sin(2*np.pi*329.63*x))*np.minimum(1,x*35)*np.exp(-x*2))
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
