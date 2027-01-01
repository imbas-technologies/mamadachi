import bpy, bmesh, math, sys, os, numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
what=sys.argv[1]; out=sys.argv[2]; scale=float(sys.argv[3]); spp=int(sys.argv[4])
here=os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
HX,HY,HZ,R=1.8,.68,1.35,.24; PITCH=.205; SX=.86; SW=.17
def noise(x,z):
    return .5*np.sin(1.7*x+.6*np.sin(2.1*z))+.3*np.sin(2.9*z+1.3*x+1)+.2*np.sin(5.1*x-3.7*z+2)+.12*np.sin(9.3*z+4*x)
def puff(t,w):                      # one padded channel after another
    f=(t/PITCH+w)%1.0
    return (np.abs(np.sin(np.pi*f))**.5)
def smooth(a,b,v):
    k=np.clip((v-a)/(b-a),0,1); return k*k*(3-2*k)
def displace(p,n):
    x,y,z=p.T; nx,ny,nz=np.abs(n).T
    wob=.10*np.sin(1.9*z+x*1.3)+.05*np.sin(4.7*z+2*x)
    fr=puff(x+.03*np.sin(2.4*z+x),wob); sd=puff(y+.05,wob*.6)
    under=1-smooth(SW+.05,SW-.01,np.abs(np.abs(x)-SX))*(n[:,1]<-.3)
    top=1-.75*nz
    h=(.058*fr*ny**2*under+.048*sd*nx**2)*top
    h+=.20*ny**2*(1-(x/HX)**2).clip(0)*(1-(z/HZ)**2).clip(0)+.07*nx**2*(1-(z/HZ)**2).clip(0)
    h+=.055*noise(x*1.1,z*1.3)*ny**2+.035*noise(y*3,z*1.5)*nx**2
    cre=np.sin(6.2*z+2.6*np.sin(1.7*x+.8)+1.3*x); h-=.009*np.exp(-((cre-.93)/.10)**2)*ny**2*(1-smooth(.1,.9,z))*under   # a few soft creases low down
    cre=np.sin(5.1*z-3.1*np.sin(1.3*x)+2); h-=.008*np.exp(-((cre-.95)/.09)**2)*ny**2*smooth(.2,.9,z)*under
    pocket=(n[:,1]<-.3)*smooth(SX-SW-.01,SX-SW-.06,np.abs(x))*smooth(.24,.20,z-.02*np.sin(3*x))
    h+=.05*pocket*smooth(-1.25,-.8,z)
    return h
def body_points(p):
    inner=np.array([HX-R,HY-R,HZ-R]); c=np.clip(p,-inner,inner); d=p-c; l=np.linalg.norm(d,axis=1,keepdims=True); n=d/np.maximum(l,1e-9)
    q=c+n*R; q=q+n*displace(q,n)[:,None]
    z=q[:,2]; q[:,0]*=1-.035*(z/HZ)-.02*(z/HZ)**2; q[:,1]*=1-.16*smooth(0,1.5,z)
    q[:,2]+=(-.13*(1-np.exp(-((np.abs(q[:,0])-SX)/.42)**2))+.03*np.sin(2.3*q[:,0]+1))*smooth(.5,1.35,z)+.05*np.cos(q[:,0]*1.1)*smooth(-.7,-1.35,z)*-1
    return q
def mesh(name,v,f,mat,smoothit=True):
    m=bpy.data.meshes.new(name); m.from_pydata([tuple(a) for a in v],[],f); m.update()
    if smoothit: m.polygons.foreach_set("use_smooth",[True]*len(m.polygons))
    o=bpy.data.objects.new(name,m); sc.collection.objects.link(o); m.materials.append(mat); return o
# ---- materials
def mat(name,col,rough=.9,sheen=0,metal=0,coat=0,spec=.3):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*col,1); b.inputs["Roughness"].default_value=rough; b.inputs["Metallic"].default_value=metal
    b.inputs["Sheen Weight"].default_value=sheen; b.inputs["Coat Weight"].default_value=coat; b.inputs["Specular IOR Level"].default_value=spec; return m,b
def lin(h): h=h.lstrip("#"); return tuple(((c/255+.055)/1.055)**2.4 if c/255>.04045 else c/255/12.92 for c in(int(h[i:i+2],16) for i in(0,2,4)))
cloth,cb=mat("cloth",lin("#f8f1e6"),.95,.35)
nt=cloth.node_tree; N=nt.nodes.new; L=nt.links.new
tc=N("ShaderNodeTexCoord"); mp=N("ShaderNodeMapping"); mp.inputs["Scale"].default_value=(1/(2*HX),1/(2*HZ),1); mp.inputs["Location"].default_value=(.5,.5,0)
sep=N("ShaderNodeSeparateXYZ"); com=N("ShaderNodeCombineXYZ"); L(tc.outputs["Object"],sep.inputs[0]); L(sep.outputs["X"],com.inputs["X"]); L(sep.outputs["Z"],com.inputs["Y"]); L(com.outputs[0],mp.inputs[0])
def tex(f,cs):
    t=N("ShaderNodeTexImage"); t.image=bpy.data.images.load(os.path.join(here,f)); t.image.colorspace_settings.name=cs; t.extension="CLIP"; L(mp.outputs[0],t.inputs[0]); return t
tb=tex("bears.png","sRGB"); th=tex("bears_h.png","Non-Color")
front=N("ShaderNodeMath"); front.operation="LESS_THAN"; front.inputs[1].default_value=-.3; L(sep.outputs["Y"],front.inputs[0])
fac=N("ShaderNodeMath"); fac.operation="MULTIPLY"; L(tb.outputs["Alpha"],fac.inputs[0]); L(front.outputs[0],fac.inputs[1])
mix=N("ShaderNodeMix"); mix.data_type="RGBA"; L(fac.outputs[0],mix.inputs[0]); mix.inputs[6].default_value=(*lin("#f8f1e6"),1); L(tb.outputs["Color"],mix.inputs[7]); L(mix.outputs[2],cb.inputs["Base Color"])
ns=N("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value=70; ns.inputs["Detail"].default_value=6; L(tc.outputs["Object"],ns.inputs["Vector"])
hm=N("ShaderNodeMath"); hm.operation="MULTIPLY"; L(th.outputs["Color"],hm.inputs[0]); L(front.outputs[0],hm.inputs[1])
ad=N("ShaderNodeMath"); ad.operation="MULTIPLY_ADD"; L(hm.outputs[0],ad.inputs[0]); ad.inputs[1].default_value=1.6; L(ns.outputs[0],ad.inputs[2])
bp=N("ShaderNodeBump"); bp.inputs["Strength"].default_value=.55; bp.inputs["Distance"].default_value=.012; L(ad.outputs[0],bp.inputs["Height"]); L(bp.outputs[0],cb.inputs["Normal"])
web,wb=mat("web",lin("#efe3cc"),.9,.25); nt=web.node_tree; N=nt.nodes.new; L=nt.links.new
uv=N("ShaderNodeUVMap"); w1=N("ShaderNodeTexWave"); w1.wave_type="BANDS"; w1.bands_direction="DIAGONAL"; w1.inputs["Scale"].default_value=34; L(uv.outputs[0],w1.inputs["Vector"])
b2=N("ShaderNodeBump"); b2.inputs["Strength"].default_value=.35; b2.inputs["Distance"].default_value=.008; L(w1.outputs[0],b2.inputs["Height"]); L(b2.outputs[0],wb.inputs["Normal"])
steel,_=mat("steel",(.62,.62,.64),.22,0,1)
# ---- bag body
def face(u,v,w,nu,nv):
    a,b=np.meshgrid(np.linspace(-1,1,nu),np.linspace(-1,1,nv)); p=np.zeros((nu*nv,3)); dims=[HX,HY,HZ]
    p[:,u]=a.ravel()*dims[u]; p[:,v]=b.ravel()*dims[v]; p[:,abs(w)-1]=math.copysign(dims[abs(w)-1],w); 
    i=np.arange(nu*nv).reshape(nv,nu); q=np.stack([i[:-1,:-1],i[:-1,1:],i[1:,1:],i[1:,:-1]],-1).reshape(-1,4); return p,q
V=[];F=[];n0=0
for u,v,w,nu,nv in[(0,2,-2,760,420),(0,2,2,200,120),(1,2,1,300,420),(1,2,-1,300,420),(0,1,3,760,300),(0,1,-3,200,80)]:
    p,q=face(u,v,w,nu,nv); 
    V.append(body_points(p)); F.append(q+n0); n0+=len(p)
bag=[mesh("body",np.concatenate(V),np.concatenate(F).tolist(),cloth)]
for p in bag[0].data.polygons: pass
def on_front(x,z,off=0.0):
    p=np.array([[x,-HY,z]]); q=body_points(p)[0]; return Vector((q[0],q[1]-off,q[2]))
def ribbon(name,path,width,thick,material):
    path=[Vector(p) for p in path]; v=[];f=[];uvs=[]; s=0; M=9
    for i,p in enumerate(path):
        t=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized(); side=t.cross(Vector((0,-1,0))).normalized(); nrm=side.cross(t).normalized()
        if i: s+=(p-path[i-1]).length
        for k in range(M): a=k/(M-1)*2-1; v.append(p+side*a*width/2+nrm*(-.012*a*a)); uvs.append((a*width/2,s))
    for i in range(len(path)-1):
        for k in range(M-1): j=i*M+k; f.append((j,j+1,j+M+1,j+M))
    o=mesh(name,v,f,material); ul=o.data.uv_layers.new(name="UVMap")
    for lp in o.data.loops: ul.data[lp.index].uv=uvs[lp.vertex_index]
    m=o.modifiers.new("s","SOLIDIFY"); m.thickness=thick; m.offset=0; b=o.modifiers.new("b","BEVEL"); b.width=.008; b.segments=2; return o
def strap(y_from_body,sx,yy,apex,lean):
    left=[on_front(-sx,z,.03) for z in np.linspace(-1.33,1.26,60)] if y_from_body else [Vector((-sx,yy,1.0))]
    right=[on_front(sx,z,.03) for z in np.linspace(1.26,-1.33,60)] if y_from_body else [Vector((sx,yy,1.0))]
    a,b=left[-1],right[0]; top=Vector((lean,(a.y+b.y)/2*.3+(.25 if not y_from_body else 0),apex)); arc=[]
    for t in np.linspace(0,1,70)[1:-1]:
        # two nearly straight runs meeting in a small soft fold
        p=a.lerp(top,min(t*2,1)) if t<.5 else top.lerp(b,(t-.5)*2); arc.append(p)
    P=left+arc+right
    for _ in range(4):
        P=[P[0]]+[(P[i-1]+P[i]*2+P[i+1])/4 for i in range(1,len(P)-1)]+[P[-1]]
    return P
bag.append(ribbon("strapF",strap(True,SX,0,4.1,.10),.33,.03,web)); bag.append(ribbon("strapB",strap(False,SX-.1,.42,4.1,.34),.33,.03,web))
# pocket edge and top zip edge
def tube(name,pts,r,material,cyclic=False):
    c=bpy.data.curves.new(name,"CURVE"); c.dimensions="3D"; c.bevel_depth=r; c.bevel_resolution=6; s=c.splines.new("POLY" if len(pts)>12 else "NURBS"); s.points.add(len(pts)-1)
    for a,p in zip(s.points,pts): a.co=(*p,1)
    s.use_cyclic_u=cyclic
    if s.type=="NURBS": s.order_u=3; s.use_endpoint_u=not cyclic; s.resolution_u=12
    for a in [0]: pass
    o=bpy.data.objects.new(name,c); sc.collection.objects.link(o); c.materials.append(material); return o
pe=[on_front(x,.19-.02*math.sin(3*x),.0) for x in np.linspace(-SX+SW+.01,SX-SW-.01,60)]
for _ in range(60): pe=[pe[0]]+[(pe[i-1]+pe[i]*2+pe[i+1])/4 for i in range(1,len(pe)-1)]+[pe[-1]]
bag.append(ribbon("pocketEdge",[p+Vector((0,-.045,0)) for p in pe],.085,.035,web))
# ---- hanging hardware: a tab and ring on the corner, then everything that dangles
corner=body_points(np.array([[HX,-HY,.84]]))[0]; P=Vector((corner[0]+.06,corner[1]-.10,corner[2]-.05))
def ring(name,c,a,b,r,material,rotz=0,n=48):
    return tube(name,[(c[0]+a*math.sin(t)*math.cos(rotz),c[1]+a*math.sin(t)*math.sin(rotz),c[2]+b*math.cos(t)) for t in np.linspace(0,2*math.pi,n,endpoint=False)],r,material,True)
bag.append(ribbon("tab",[Vector((corner[0]-.16,corner[1]-.02,corner[2]+.12)),Vector((corner[0]-.07,corner[1]-.08,corner[2]+.09)),Vector((corner[0]+.03,corner[1]-.11,corner[2]+.05))],.13,.03,web))
bag.append(ring("dring",(P.x,P.y,P.z-.02),.085,.085,.014,steel,.5))
K=1.35*.01                                      # mm to scene, a third larger than life
dang=[]; top=Vector((P.x,P.y-.07,P.z-.10))
dang.append(ring("hook",(top.x,top.y,top.z-.07),.055,.11,.016,steel,.0)); 
dang.append(tube("swivel",[(top.x,top.y,top.z-.17),(top.x,top.y,top.z-.24)],.030,steel)); dang.append(ring("eye",(top.x,top.y,top.z-.285),.055,.055,.013,steel,.0))
import device
K=.0118                                          # mm to scene: about a fifth larger than life
KR=12.5*K                                        # key ring through the slot, seen nearly edge-on
kr=Vector((top.x,top.y,top.z-.325-KR)); turn=math.radians(68)
dang.append(ring("keyring",(kr.x,kr.y,kr.z),KR,KR,.013,steel,turn)); dang.append(ring("keyring2",(kr.x+.012,kr.y,kr.z),KR,KR,.012,steel,turn))
D=Vector((kr.x,kr.y-.12,kr.z-KR-38.0*K))         # the ring carries the bar at the top of the case
dang+=list(device.build(K,D).values())
# ---- light, camera
def area(loc,size,power,col=(1,1,1)):
    l=bpy.data.lights.new("a","AREA"); l.size=size; l.energy=power; l.color=col; o=bpy.data.objects.new("a",l); o.location=loc; o.rotation_euler=(Vector((0,0,.2))-Vector(loc)).to_track_quat("-Z","Y").to_euler(); sc.collection.objects.link(o)
area((-6,-10,6.5),5,790,(1,.975,.94)); area((7,-9,2),8,150,(.96,.97,1)); area((1,4,8),6,150)
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(1,.95,.95,1); w.node_tree.nodes["Background"].inputs[1].default_value=.62
cd=bpy.data.cameras.new("c"); cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
aim=Vector((.16,0,.42)); cam.location=(4.1,-13.5,2.6); cam.rotation_euler=(aim-cam.location).to_track_quat("-Z","Y").to_euler(); cd.type="PERSP"; cd.lens=100; cd.sensor_width=36; cd.sensor_fit='HORIZONTAL'; cd.shift_y=.1
X,Y=1000,1180; sc.render.resolution_x=X; sc.render.resolution_y=Y; sc.render.resolution_percentage=int(100*scale)
if what=="bag":
    for o in dang: o.hide_render=True
elif what=="dangle":
    for o in bag: o.visible_camera=False
elif what=="shadow":
    for o in bag: o.is_shadow_catcher=True
    for o in dang: o.visible_camera=False
from bpy_extras.object_utils import world_to_camera_view as wv
bpy.context.view_layer.update(); c=wv(sc,cam,top+Vector((0,0,.04))); print("PIVOT %.5f %.5f"%(c.x,1-c.y)); c=wv(sc,cam,D+Vector((0,0,3*K))); c2=wv(sc,cam,Vector((.1,-.05,4.1))); print("APEX %.5f %.5f"%(c2.x,1-c2.y)); print("DEVICE %.5f %.5f"%(c.x,1-c.y))
sc.render.engine="CYCLES"; sc.cycles.samples=spp; sc.cycles.use_denoising=True; sc.render.film_transparent=True; sc.view_settings.view_transform="Standard"; sc.cycles.max_bounces=6
pr=bpy.context.preferences.addons["cycles"].preferences
try:
    pr.compute_device_type="CUDA"; pr.get_devices(); g=[d for d in pr.devices if d.type=="CUDA"]; [setattr(d,"use",True) for d in g]
    if g: sc.cycles.device="GPU"; print("GPU",g[0].name)
except Exception as e: print("CPU",e)
sc.render.image_settings.file_format="PNG"; sc.render.image_settings.color_mode="RGBA"; sc.render.filepath=os.path.join(here,out); bpy.ops.render.render(write_still=True)
