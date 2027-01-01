# Works out the swing: a bag hanging from its straps slides in and stops, and the
# device hangs from a clip on the bag. Prints CSS keyframes. Lengths are in
# thousandths of the picture's width; angles are as CSS measures them.
import math
T=4.4; STOP=1.15; START=1900; DT=.0005; STEPS=72
WB,ZB,LB=2*math.pi/1.45,.17,830          # bag: seconds per swing, damping, length
WD,ZD,LD=2*math.pi/.70,.085,224          # device
RX,RY=302.9,723.7                        # clip, measured from the top of the straps
def x(t): u=min(t/STOP,1); return START*(1-u)**3
def rot(a): return RX*math.cos(a)-RY*math.sin(a), RX*math.sin(a)+RY*math.cos(a)
n=int(T/DT); th=dth=ph=dph=0.0; hx=[];hy=[]; out=[]; v0=(x(DT)-x(0))/DT
def ax(t): return (x(t+1e-3)-2*x(t)+x(t-1e-3))/1e-6 if t>1e-3 else 6*START/STOP**2
GAIN=.34                                 # how strongly the stop throws things; 1 would be violent
p2=p1=None
for i in range(n+1):
    t=i*DT
    a=-WB*WB*math.sin(th)-2*ZB*WB*dth-GAIN*ax(t)/LB*math.cos(th); dth+=a*DT; th+=dth*DT
    cx,cy=rot(-th); p=(cx+GAIN*x(t),cy)
    if p2: hxx=(p[0]-2*p1[0]+p2[0])/DT**2; hyy=(p[1]-2*p1[1]+p2[1])/DT**2
    else: hxx=GAIN*ax(0); hyy=0
    hxx=max(-9e3,min(9e3,hxx)); p2,p1=p1,p
    b=-WD*WD*math.sin(ph)-2*ZD*WD*(dph-dth*.3)-3.4*(hxx*math.cos(ph)-hyy*math.sin(ph))/LD; dph+=b*DT; ph+=dph*DT
    if i%(n//STEPS)==0:
        k=i/n; fade=1 if k<.8 else .5+.5*math.cos(math.pi*(k-.8)/.2)
        out.append((k*100,x(t)/10,-math.degrees(th)*fade,-math.degrees(ph-th)*fade))
f=lambda v:("%.2f"%v).rstrip("0").rstrip(".").replace("-0","0") if abs(v)<.005 else ("%.2f"%v).rstrip("0").rstrip(".")
print("@keyframes bag-in {"); print("\n".join(f"  {f(k)}% {{ translate: {f(a)}%; rotate: {f(b)}deg; }}" for k,a,b,c in out)); print("}")
print("@keyframes bag-dangle {"); print("\n".join(f"  {f(k)}% {{ rotate: {f(c)}deg; }}" for k,a,b,c in out)); print("}")
import sys
print("bag deg",[round(o[2],1) for o in out[::4]],"\ndevice deg",[round(o[3],1) for o in out[::4]],"max",max(abs(o[2]) for o in out),max(abs(o[3]) for o in out),file=sys.stderr)
