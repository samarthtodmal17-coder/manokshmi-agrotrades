#!/usr/bin/env python3
"""Draws the Agrotrades icon (deep green circle, cream onion, gold sprout and leaf) - same family as the other Manokshmi icons."""
from PIL import Image, ImageDraw
S=2048
GREEN=(20,53,42,255);GOLD=(197,138,0,255);CREAM=(248,246,240,255);LEAF=(91,191,138,255)
def draw():
    im=Image.new('RGBA',(S,S),(0,0,0,0));d=ImageDraw.Draw(im);k=S/1024
    d.ellipse([30*k,30*k,994*k,994*k],fill=GREEN)
    # onion body + pointed top
    d.ellipse([262*k,380*k,762*k,840*k],fill=CREAM)
    d.polygon([(420*k,470*k),(604*k,470*k),(540*k,300*k),(484*k,300*k)],fill=CREAM)
    # sprout
    d.polygon([(500*k,310*k),(524*k,310*k),(540*k,200*k),(508*k,200*k)],fill=GOLD)
    d.ellipse([520*k,150*k,700*k,250*k],fill=LEAF)
    # onion ribs
    for x0 in (370,450,574,654):
        d.arc([x0*k-60*k,420*k,x0*k+60*k,820*k],start=90,end=270 if x0<512 else 450,fill=GREEN,width=int(10*k)) if False else None
    for x in (400,470,554,624):
        d.line([(512*k+(x-512)*0.35*k,500*k),(x*k,780*k)],fill=(215,208,190,255),width=int(9*k))
    d.rounded_rectangle([392*k,860*k,632*k,880*k],radius=10*k,fill=GOLD)
    return im
big=draw()
out='src-tauri/icons/'
for n,px in (('icon-32.png',32),('icon-192.png',192),('icon-512.png',512)):
    big.resize((px,px),Image.LANCZOS).save(out+n)
big.resize((256,256),Image.LANCZOS).save(out+'icon.ico',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
print('icons written')
