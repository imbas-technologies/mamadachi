# The Mamadachi, built from the enclosure's own CAD parts (STL files in egg/, in
# millimetres: x right seen from the keys, y up, z towards the keys).
import bpy, math, os
from mathutils import Matrix, Vector
HERE=os.path.dirname(os.path.abspath(__file__))
KEYS=["#f0875a","#f0875a","#f0875a","#4cc495","#4cc495","#5b97e6","#f4bd45","#dd6fa0"]   # button 1 to 8
def lin(h): h=h.lstrip("#"); return tuple(((c/255+.055)/1.055)**2.4 if c/255>.04045 else c/255/12.92 for c in(int(h[i:i+2],16) for i in(0,2,4)))
def plain(name,col,rough=.45,metal=0,coat=.12):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value=(*lin(col),1)
    b.inputs["Roughness"].default_value=rough; b.inputs["Metallic"].default_value=metal; b.inputs["Coat Weight"].default_value=coat; b.inputs["Coat Roughness"].default_value=.25; return m
def build(K=1.0,at=(0,0,0),flip=False):
    """Returns {name: object}. Stands upright facing -Y, or showing its back if flip."""
    col={"FrontShell":"#f6b3c2","BackShell":"#f5e6d3","PCB":"#1d5a3a","Switches":"#222222","BoardParts":"#555555","XIAO":"#b9bcc0","Panel":"#26383c","PanelActiveArea":"#eceee6"}
    for i,c in enumerate(KEYS): col["Key%d"%(i+1)]=c
    M=Matrix(((1,0,0,0),(0,0,-1,8.6),(0,1,0,0),(0,0,0,1)))
    if flip: M=Matrix.Rotation(math.pi,4,"Z")@M
    out={}
    for n,c in col.items():
        bpy.ops.wm.stl_import(filepath=os.path.join(HERE,"egg",n+".stl")); o=bpy.context.selected_objects[0]; o.name=n
        bpy.context.view_layer.objects.active=o; bpy.ops.object.shade_smooth_by_angle(angle=math.radians(18))
        o.data.materials.clear(); o.data.materials.append(plain(n,c,.35 if n=="XIAO" else .45,.7 if n=="XIAO" else 0))
        o.matrix_world=Matrix.Translation(Vector(at))@Matrix.Scale(K,4)@M; out[n]=o
    steel=plain("screw","#c9ccd0",.25,1,0); dark=plain("hex","#2a2c2e",.5,1,0)
    for x,y in[(21.5,6),(-21.5,6),(9,27),(-9,27)]:                    # M2 countersunk screws in the back
        for r,d,z,m,v in[(1.95,.5,.75,steel,48),(.75,.5,.68,dark,6)]:
            bpy.ops.mesh.primitive_cylinder_add(vertices=v,radius=r,depth=d); o=bpy.context.object; o.data.materials.append(m)
            o.matrix_world=Matrix.Translation(Vector(at))@Matrix.Scale(K,4)@M@Matrix.Translation((x,y,z)); out["Screw%d%d%d"%(x,y,v)]=o
    return out
if __name__=="__main__":                                              # flat-on pictures for the page
    import sys
    what,name,width,spp=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; o=build(.1,flip=what=="back")
    def area(loc,size,power,c=(1,1,1)):
        l=bpy.data.lights.new("a","AREA"); l.size=size; l.energy=power; l.color=c; q=bpy.data.objects.new("a",l); q.location=loc; q.rotation_euler=(-Vector(loc)).to_track_quat("-Z","Y").to_euler(); sc.collection.objects.link(q)
    area((-8,-13,13),10,1750,(1,.97,.94)); area((12,-12,2),10,420,(.95,.97,1)); area((0,-6,-14),8,160)
    w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; w.node_tree.nodes["Background"].inputs[0].default_value=(1,.97,.97,1); w.node_tree.nodes["Background"].inputs[1].default_value=.62
    for n,q in o.items():
        key=n.startswith("Key")
        if what=="shell" and key: q.visible_camera=False
        if what=="keys" and not key: q.is_holdout=True
    cd=bpy.data.cameras.new("c"); cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam; cd.type="ORTHO"; cd.ortho_scale=7.72; cam.location=(0,-40,.34); cam.rotation_euler=(math.pi/2,0,0)
    sc.render.resolution_x=width; sc.render.resolution_y=round(width*77.2/60)
    sc.render.engine="CYCLES"; sc.cycles.samples=spp; sc.cycles.use_denoising=True; sc.render.film_transparent=True; sc.view_settings.view_transform="Standard"
    pr=bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type="CUDA"; pr.get_devices(); g=[d for d in pr.devices if d.type=="CUDA"]; [setattr(d,"use",True) for d in g]
    if g: sc.cycles.device="GPU"
    sc.render.image_settings.file_format="PNG"; sc.render.image_settings.color_mode="RGBA"; sc.render.filepath=os.path.join(HERE,name); bpy.ops.render.render(write_still=True)
