# Shared helpers for the World of Myo art pipeline (headless Blender, bpy).
# Axes: Blender z up. Myo faces -Y. 1 unit = 1 game unit.
import bpy, bmesh, math
from mathutils import Vector, Matrix, Euler

def reset(samples=48, res=900):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 16
    sc.render.resolution_x = res; sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Base Contrast'
    sc.render.threads_mode = 'AUTO'
    return sc

def link(o, col=None):
    (col or bpy.context.scene.collection).objects.link(o); return o

def hexc(h, a=1.0):
    h = h.lstrip('#'); r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), a)

# ---------------------------------------------------------------- node helpers
class NB:
    """Tiny node-builder for materials."""
    def __init__(self, name):
        self.m = bpy.data.materials.new(name); self.m.use_nodes = True
        self.nt = self.m.node_tree; self.n = self.nt.nodes; self.l = self.nt.links
        self.n.clear(); self.out = self.n.new('ShaderNodeOutputMaterial')
    def node(self, t, **kw):
        nd = self.n.new(t)
        for k, v in kw.items():
            if k.startswith('i_'):
                key = k[2:].replace('__', ' ')
                nd.inputs[key].default_value = v
            else: setattr(nd, k, v)
        return nd
    def ln(self, a, b):
        self.l.new(a, b); return b
    def math(self, op, a, b=None, c=None, clamp=False):
        nd = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b, c)):
            if x is None: continue
            if isinstance(x, (int, float)): nd.inputs[i].default_value = x
            else: self.ln(x, nd.inputs[i])
        return nd.outputs[0]
    def mix(self, fac, a, b):
        nd = self.node('ShaderNodeMix', data_type='RGBA', blend_type='MIX')
        for sock, v in ((nd.inputs['Factor'], fac), (nd.inputs[6], a), (nd.inputs[7], b)):
            if isinstance(v, str): v = hexc(v)
            if isinstance(v, (int, float)): sock.default_value = v
            elif isinstance(v, tuple): sock.default_value = v
            else: self.ln(v, sock)
        return nd.outputs[2]
    def ramp(self, src, stops):
        nd = self.node('ShaderNodeValToRGB'); el = nd.color_ramp.elements
        while len(el) > 1: el.remove(el[-1])
        el[0].position, el[0].color = stops[0][0], (stops[0][1] if isinstance(stops[0][1], tuple) else hexc(stops[0][1]))
        for p, c in stops[1:]:
            e = el.new(p); e.color = c if isinstance(c, tuple) else hexc(c)
        self.ln(src, nd.inputs[0]); return nd.outputs[0]
    def sep(self, vec):
        nd = self.node('ShaderNodeSeparateXYZ'); self.ln(vec, nd.inputs[0]); return nd.outputs

def principled(name, color, rough=0.5, metal=0.0, coat=0.0, sheen=0.0, sheen_tint=None, emit=None, emit_str=0.0, trans=0.0, ior=1.45, alpha=1.0, sss=0.0):
    b = NB(name); p = b.node('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value = hexc(color) if isinstance(color, str) else color
    p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Sheen Weight'].default_value = sheen
    if sheen_tint: p.inputs['Sheen Tint'].default_value = hexc(sheen_tint)
    if emit: p.inputs['Emission Color'].default_value = hexc(emit); p.inputs['Emission Strength'].default_value = emit_str
    p.inputs['Transmission Weight'].default_value = trans; p.inputs['IOR'].default_value = ior
    p.inputs['Alpha'].default_value = alpha
    p.inputs['Subsurface Weight'].default_value = sss
    b.ln(p.outputs[0], b.out.inputs[0])
    return b.m

def gold():
    if 'gold' in bpy.data.materials: return bpy.data.materials['gold']
    return principled('gold', '#f2c46b', rough=0.22, metal=1.0, coat=0.3)

def silver():
    if 'silver' in bpy.data.materials: return bpy.data.materials['silver']
    return principled('silver', '#e4e6f0', rough=0.18, metal=1.0, coat=0.3)

def setmat(o, m):
    o.data.materials.clear(); o.data.materials.append(m); return o

# ---------------------------------------------------------------- geometry helpers
def sphere(name, loc, scale=(1, 1, 1), r=1.0, seg=32, ring=20, mat=None, parent=None, rot=(0, 0, 0), smooth=True):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=ring, radius=r)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.location = loc; o.scale = scale; o.rotation_euler = rot
    if smooth:
        for pl in me.polygons: pl.use_smooth = True
    if mat: setmat(o, mat)
    if parent: o.parent = parent
    return o

def torus(name, loc, R, r, mat=None, rot=(0, 0, 0), seg=48, mseg=12, parent=None, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=seg, minor_segments=mseg, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.scale = scale
    bpy.ops.object.shade_smooth()
    if mat: setmat(o, mat)
    if parent: o.parent = parent
    return o

def cyl(name, loc, r, depth, mat=None, rot=(0, 0, 0), verts=32, r2=None, parent=None, scale=(1, 1, 1), bevel=0.0):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=depth, vertices=verts, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name; o.scale = scale
    if bevel:
        m = o.modifiers.new('bev', 'BEVEL'); m.width = bevel; m.segments = 3; m.limit_method = 'ANGLE'
    bpy.ops.object.shade_smooth()
    if mat: setmat(o, mat)
    if parent: o.parent = parent
    return o

def subsurf(o, lv=2):
    m = o.modifiers.new('sub', 'SUBSURF'); m.levels = lv; m.render_levels = lv; return o

def star_mesh(name, loc, r=0.05, depth=0.02, points=5, inner=0.45, mat=None, rot=(0, 0, 0), parent=None):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    vs = []
    for i in range(points * 2):
        a = math.pi / 2 + i * math.pi / points; rr = r if i % 2 == 0 else r * inner
        vs.append(bm.verts.new((math.cos(a) * rr, 0, math.sin(a) * rr)))
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]: v.co.y += depth
    # puff: move center of both faces outward for a pillowy star
    bmesh.ops.poke(bm, faces=bm.faces[:])
    for v in bm.verts:
        if v.co.x == 0 and v.co.z == 0: v.co.y += (depth * 0.9 if v.co.y > depth / 2 else -depth * 0.9)
    bmesh.ops.translate(bm, verts=bm.verts[:], vec=(0, -depth / 2, 0))
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.location = loc; o.rotation_euler = rot
    m = o.modifiers.new('bev', 'BEVEL'); m.width = r * 0.08; m.segments = 2
    if mat: setmat(o, mat)
    if parent: o.parent = parent
    return o

def heart_mesh(name, loc, size=0.1, depth=0.06, mat=None, rot=(0, 0, 0), parent=None, puff=0.6):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); vs = []
    N = 48
    for i in range(N):
        t = i / N * math.tau
        x = 16 * math.sin(t) ** 3
        z = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        vs.append(bm.verts.new((x / 17 * size, 0, z / 17 * size)))
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]: v.co.y += depth
    bmesh.ops.translate(bm, verts=bm.verts[:], vec=(0, -depth / 2, 0))
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.location = loc; o.rotation_euler = rot
    m = o.modifiers.new('bev', 'BEVEL'); m.width = depth * 0.45; m.segments = 5; m.limit_method = 'NONE'
    for pl in me.polygons: pl.use_smooth = True
    if mat: setmat(o, mat)
    if parent: o.parent = parent
    return o

def curve_tube(name, pts, radius=0.01, mat=None, parent=None, taper=None, closed=False, res=12):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = radius; cu.bevel_resolution = 4; cu.resolution_u = res
    sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        w = c[3] if len(c) > 3 else 1.0
        p.co = (c[0], c[1], c[2], 1.0); p.radius = w
    sp.use_endpoint_u = True; sp.order_u = min(4, len(pts)); sp.use_cyclic_u = closed
    cu.use_fill_caps = True
    o = link(bpy.data.objects.new(name, cu))
    if mat: o.data.materials.append(mat)
    if parent: o.parent = parent
    return o

def to_mesh(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.convert(target='MESH'); return bpy.context.active_object

def apply_mods(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    return o

def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); o = bpy.context.active_object; o.name = name; return o

def voxel_remesh(o, size=0.015, smooth_iters=6):
    o.data.remesh_voxel_size = size
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.voxel_remesh()
    if smooth_iters:
        m = o.modifiers.new('sm', 'SMOOTH'); m.iterations = smooth_iters; m.factor = 0.6
        apply_mods(o)
    for pl in o.data.polygons: pl.use_smooth = True
    return o

# ---------------------------------------------------------------- studio
def studio(bg_top='#f4e4f4', bg_bot='#c9b2e2', floor=True, floor_col='#e8d8ee'):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bgn = nt.nodes['Background']; bgn.inputs[1].default_value = 0.35
    bgn.inputs[0].default_value = hexc('#f6f0ff')
    def area(name, loc, rot, size, energy, col='#ffffff'):
        L = bpy.data.lights.new(name, 'AREA'); L.size = size; L.energy = energy; L.color = hexc(col)[:3]
        o = link(bpy.data.objects.new(name, L)); o.location = loc; o.rotation_euler = rot; return o
    def aim(o, tgt=(0, 0, 0.9)):
        d = Vector(tgt) - o.location; o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    k = area('key', (-3.2, -4.0, 4.2), (0, 0, 0), 3.0, 480, '#ffeedd'); aim(k)
    f = area('fill', (4.0, -3.0, 2.0), (0, 0, 0), 4.0, 140, '#e3ecff'); aim(f)
    r = area('rim', (1.5, 4.0, 3.5), (0, 0, 0), 2.5, 500, '#ffe0f4'); aim(r)
    r2 = area('rim2', (-3.0, 3.0, 2.0), (0, 0, 0), 2.0, 200, '#e8dcff'); aim(r2)
    if floor:
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0)); fl = bpy.context.active_object; fl.name = 'floor'
        # curved backdrop: a big cylinder segment behind
        b = NB('floor'); p = b.node('ShaderNodeBsdfPrincipled'); p.inputs['Roughness'].default_value = 0.6
        p.inputs['Base Color'].default_value = hexc(floor_col); b.ln(p.outputs[0], b.out.inputs[0]); setmat(fl, b.m)
        bpy.ops.mesh.primitive_cylinder_add(radius=12, depth=20, location=(0, 22, 6), vertices=96)
        bd = bpy.context.active_object; bd.name = 'backdrop'
        b2 = NB('backdrop'); p2 = b2.node('ShaderNodeBsdfPrincipled'); p2.inputs['Roughness'].default_value = 0.9
        tc = b2.node('ShaderNodeTexCoord'); s = b2.sep(tc.outputs['Generated'])
        col = b2.ramp(s[2], [(0.0, bg_bot), (0.6, bg_top)])
        b2.ln(col, p2.inputs['Base Color']); b2.ln(p2.outputs[0], b2.out.inputs[0]); setmat(bd, b2.m)
        bd.visible_shadow = False

def camera(yaw_deg=25, dist=6.0, h=1.25, tgt=(0, 0, 0.95), lens=60):
    sc = bpy.context.scene
    if 'cam' in bpy.data.objects: cam = bpy.data.objects['cam']
    else:
        cd = bpy.data.cameras.new('cam'); cam = link(bpy.data.objects.new('cam', cd)); sc.camera = cam
    cam.data.lens = lens
    a = math.radians(yaw_deg)
    # yaw 0 = looking at Myo's face (Myo faces -Y)
    cam.location = (math.sin(a) * dist + tgt[0], -math.cos(a) * dist + tgt[1], h + tgt[2])
    d = Vector(tgt) - cam.location; cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return cam

def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
