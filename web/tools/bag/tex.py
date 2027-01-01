# The little embroidered bears, as colour + height pictures for the bag's front.
import math, random
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
U=640; W,H=3.6,2.7
img=Image.new("RGBA",(int(W*U),int(H*U)),(0,0,0,0)); hgt=Image.new("L",img.size,0)
random.seed(5); rng=np.random.default_rng(5)
def bear(cx,cz,s,rot):
    n=int(s*U*1.6); S=3; im=Image.new("RGBA",(n*S,n*S),(0,0,0,0)); d=ImageDraw.Draw(im); m=n*S/2; r=s*U*S/2
    e=lambda x,y,a,b,c:d.ellipse([m+(x-a)*r,m+(y-b)*r,m+(x+a)*r,m+(y+b)*r],fill=c)
    dark,mid,ear,muz,ink=(122,76,46,255),(160,105,66,255),(128,80,50,255),(203,156,112,255),(52,32,24,255)
    for x in(-.66,.66): e(x,-.58,.33,.33,dark); e(x,-.58,.26,.26,mid); e(x*.97,-.54,.15,.15,ear)
    e(0,.06,.94,.79,dark); e(0,.06,.87,.72,mid)
    e(0,.33,.38,.29,muz); e(0,.2,.13,.095,ink); e(-.4,.0,.075,.085,ink); e(.4,.0,.075,.085,ink)
    d.line([m,m+.28*r,m,m+.42*r],fill=ink,width=int(.05*r)); d.arc([m-.16*r,m+.28*r,m,m+.47*r],20,160,fill=ink,width=int(.045*r)); d.arc([m,m+.28*r,m+.16*r,m+.47*r],20,160,fill=ink,width=int(.045*r))
    a=np.asarray(im).astype(float).copy(); yy,xx=np.mgrid[0:n*S,0:n*S]
    t=np.sin((xx*.82+yy*.57)/(.0055*U*S)*math.pi*1.0+np.sin(yy/ (0.05*U*S))*1.2)   # satin stitch
    a[...,:3]*= (1+.07*t)[...,None]; im=Image.fromarray(np.clip(a,0,255).astype("uint8"))
    hm=Image.fromarray(np.where(a[...,3]>0,190+45*t,0).clip(0,255).astype("uint8"))
    im=im.rotate(rot,Image.BICUBIC).resize((n,n),Image.LANCZOS); hm=hm.rotate(rot,Image.BICUBIC).resize((n,n),Image.LANCZOS)
    p=(int((cx+W/2)*U-n/2),int((H/2-cz)*U-n/2)); img.alpha_composite(im,(max(p[0],0),max(p[1],0))); hgt.paste(hm,p,hm.point(lambda v:255 if v else 0))
for b in [(-1.38,.32,.36,8),(-.36,1.0,.35,-14),(.22,.42,.36,20),(1.28,.78,.36,10),(-.42,-.28,.36,12),(.16,-.92,.35,-6),(-1.36,-.86,.35,14)]: bear(*b)
img.save("bears.png"); hgt.save("bears_h.png")
