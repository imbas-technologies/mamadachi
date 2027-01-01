# Packs the renders for the page: the device with its soft shadow, cut to size.
import re
from PIL import Image, ImageChops, ImageDraw, ImageFilter
P=[float(v) for v in re.search(r'PIVOT ([\d.-]+) ([\d.-]+)',open('geo0.txt').read()).groups()]
g,d,s=[Image.open('f_%s.png'%n).convert('RGBA') for n in('bag','dangle','shadow')]; W,H=g.size
x0,y0,x1,y1=d.getchannel('A').point(lambda v:255 if v>8 else 0).getbbox()
m=Image.new('L',g.size,0); ImageDraw.Draw(m).rounded_rectangle([x0-40,y0+20,x1+6,y1+22],60,fill=255); m=m.filter(ImageFilter.GaussianBlur(16))
a=s.getchannel('A').point(lambda v:0 if v<7 else min(int((v-7)*.7),90)).filter(ImageFilter.GaussianBlur(3))
sa=ImageChops.multiply(ImageChops.multiply(a,g.getchannel('A')),m)
sh=Image.new('RGBA',g.size,(80,58,48,0)); sh.putalpha(sa); c=sh.copy(); c.alpha_composite(d)
b=c.getchannel('A').point(lambda v:255 if v>2 else 0).getbbox(); c=c.crop(b); c.save('dangle.webp',quality=90,method=6); g.save('bag.webp',quality=82,method=6)
print('left %.3f top %.3f width %.3f'%(b[0]/W*100,b[1]/H*100,(b[2]-b[0])/W*100),'origin %.2f %.2f'%((P[0]*W-b[0])/(b[2]-b[0])*100,(P[1]*H-b[1])/(b[3]-b[1])*100),c.size)
for n,o in(('shell','case-front'),('keys','case-keys'),('back','case-back')): Image.open('d_%s.png'%n).save(o+'.webp',quality=88,method=6)
