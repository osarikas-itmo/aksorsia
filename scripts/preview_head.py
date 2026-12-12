#!/usr/bin/env python3
"""Render the real six-sided Minecraft head, not a rotated flat image. Pillow + FFmpeg only."""
from pathlib import Path
import math
import subprocess
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'src/freehand/web'
OUT = ROOT / 'dist/previews'
OUT.mkdir(parents=True, exist_ok=True)
skin = Image.open(ROOT / 'assets/brand/osarikas-skin.png').convert('RGBA')
boxes = {'front': (8,8), 'back': (24,8), 'left': (16,8), 'right': (0,8), 'top': (8,0), 'bottom': (16,0)}
faces = {}
for name, (x,y) in boxes.items():
    faces[name] = []
    for layer, dx, dy in [('base',0,0),('hat',32,0)]:
        image = skin.crop((x+dx,y+dy,x+dx+8,y+dy+8))
        image.save(WEB / f'head-{name}-{layer}.png')
        faces[name].append(image)

def coord(name,u,v):
    a,b=2*u-1,2*v-1
    return {'front':(a,b,1),'back':(-a,b,-1),'left':(1,b,-a),
            'right':(-1,b,a),'top':(a,-1,b),'bottom':(a,1,-b)}[name]

def transform(p,yaw):
    x,y,z=p
    c,s=math.cos(yaw),math.sin(yaw)
    x,z=x*c+z*s,-x*s+z*c
    c,s=math.cos(-.28),math.sin(-.28)
    y,z=y*c-z*s,y*s+z*c
    return x,y,z

fontpath=subprocess.check_output(['fc-match','-f','%{file}','sans']).decode()
font=ImageFont.truetype(fontpath,42);small=ImageFont.truetype(fontpath,16)
output=OUT/'aksorsia-head-3d.mp4'
proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x720','-r','24',
                       '-i','pipe:0','-an','-c:v','libx264','-threads','2','-crf','18','-pix_fmt','yuv420p',
                       '-movflags','+faststart',str(output)],stdin=subprocess.PIPE)
frames=[]
normals={'front':(0,0,1),'back':(0,0,-1),'left':(1,0,0),'right':(-1,0,0),'top':(0,-1,0),'bottom':(0,1,0)}
for i in range(192):
    yaw=-.45+2*math.pi*i/192
    # 2x supersampling smooths silhouette, while UVs remain exact Minecraft pixels.
    im=Image.new('RGB',(1440,1440),'#111617'); draw=ImageDraw.Draw(im); polys=[]
    for name,layers in faces.items():
        n=transform(normals[name],yaw)
        if n[2]<=0: continue
        for layer,tex in enumerate(layers):
            scale=1 if layer==0 else 1.125
            for y in range(8):
                for x in range(8):
                    color=tex.getpixel((x,y))
                    if color[3]<128: continue
                    p=[transform(tuple(c*scale for c in coord(name,(x+a)/8,(y+b)/8)),yaw)
                       for a,b in [(0,0),(1,0),(1,1),(0,1)]]
                    pts=[(720+px*260*5/(5-pz),620+py*260*5/(5-pz)) for px,py,pz in p]
                    light=.78+.22*n[2]
                    polys.append((sum(q[2] for q in p)/4,pts,tuple(round(c*light) for c in color[:3])))
    for _,points,color in sorted(polys,key=lambda p:p[0]):draw.polygon(points,fill=color)
    im=im.resize((720,720),Image.Resampling.LANCZOS);draw=ImageDraw.Draw(im)
    draw.text((360,566),'Aksorsia',font=font,fill='#e6eceb',anchor='mm')
    draw.text((360,613),'OSARIKAS  /  TEXTURED 3D HEAD',font=small,fill='#91a4a0',anchor='mm')
    proc.stdin.write(im.tobytes())
    if i%4==0:frames.append(im.resize((480,480),Image.Resampling.LANCZOS))
proc.stdin.close();assert proc.wait()==0
frames[0].save(OUT/'aksorsia-head-3d.gif',save_all=True,append_images=frames[1:],duration=167,loop=0,optimize=True)
print(output)
