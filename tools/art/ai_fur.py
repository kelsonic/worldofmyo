# Furred, colored Myo from the Hunyuan3D shape.
# Usage: python3 ai_fur.py <glb> <out_dir> [shots...] [--fast]
import bpy, bmesh, math, sys, os, random
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(__file__))
from myo_common import *
import ai_myo
from build_myo import add_hair, STYLE, heart_mesh, star_mesh, gold, curve_tube, sphere, cyl, principled, eye_mat, PAL

CREAM = Vector(hexc('#fff6ee')[:3]); PINK = Vector(hexc('#ffc0dc')[:3]); LILAC = Vector(hexc('#cdb6ff')[:3]); BLUE = Vector(hexc('#bcd4ff')[:3])
BLUSH = Vector(hexc('#ffb0cc')[:3]); FLOWER = [Vector(hexc(c)[:3]) for c in ('#c9a2ff', '#ffd9c4', '#a9c8ff')]

def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)

def pastel(t):
    t = t % 1.0
    if t < 0.33: return PINK.lerp(LILAC, t / 0.33)
    if t < 0.66: return LILAC.lerp(BLUE, (t - 0.33) / 0.33)
    return BLUE.lerp(PINK, (t - 0.66) / 0.34)

def landmarks(o):
    vs = [v.co for v in o.data.vertices]
    nose = min((v for v in vs if v.z > 1.35), key=lambda v: v.y).copy()
    H = nose + Vector((0.05, 0.42, 0.05))
    n = (nose - H); n.z = 0; n.normalize()
    r = n.cross(Vector((0, 0, 1))).normalized()   # screen-right when looking at the face
    return nose, H, n, r

def classify(o, nose, H, n, r):
    """Per-vertex color + masks. Returns (colors, hair_density, is_wing)."""
    me = o.data; cols = []; dens = []; wing = []
    face_c = nose - n * 0.1 + Vector((0, 0, 0.04))
    cheeks = [nose + r * s * 0.24 - n * 0.12 - Vector((0, 0, 0.05)) for s in (-1, 1)]
    for v in me.vertices:
        p = v.co; d_head = (p - H).length
        c = CREAM.copy(); hair = 1.0; w = False
        nz = noise.noise(p * 2.2) * 0.5 + 0.5
        tint = pastel(noise.noise(p * 0.9 + Vector((3, 1, 2))) * 0.8 + 0.4)
        patch = smooth(0.5, 0.6, nz)
        is_wing = p.z > 1.1 and p.y > -0.25 and p.x > -0.15 and d_head > 0.62
        is_tail = p.x > 0.32 and p.z < 1.25 and p.y > -0.45 and not is_wing
        rel = p - H
        lateral = rel.dot(r)
        is_ear = 0.9 < p.z < 1.95 and abs(lateral) > 0.24 and d_head > 0.27 and rel.dot(n) < 0.2 and not is_wing
        if is_wing:
            w = True; hair = 0.0
            c = PINK.lerp(LILAC, smooth(1.2, 1.9, p.z)).lerp(BLUE, smooth(0.2, 0.9, p.x) * 0.5)
        elif is_tail:
            t = (p - Vector((0.35, 0.3, 0.4))).length
            c = CREAM.lerp(pastel(t * 0.9 + nz * 0.3), smooth(0.05, 0.3, t))
        elif is_ear:
            t = smooth(1.75, 1.15, p.z)
            c = CREAM.lerp(pastel(0.1 + t * 0.7 + nz * 0.3), 0.25 + smooth(0.0, 0.3, t) * 0.7)
        else:
            cream_zone = 0.0
            cream_zone = max(cream_zone, smooth(0.42, 0.3, (p - face_c).length))          # face
            if d_head < 0.5: cream_zone = max(cream_zone, 0.85)                           # head stays mostly cream
            if 0.75 < p.z < 1.4 and rel.dot(n) > 0.25 and abs(lateral) < 0.42: cream_zone = max(cream_zone, 1.0)   # chest ruff
            cream_zone = max(cream_zone, smooth(0.3, 0.18, p.z))                           # paws
            c = CREAM.lerp(tint, patch * (1 - cream_zone))
            for ck in cheeks:
                c = c.lerp(BLUSH, smooth(0.13, 0.04, (p - ck).length) * 0.7)
        # flower clips sculpted on the head: color them and keep them bare
        if p.z > 1.8 and d_head > 0.25 and abs(lateral) > 0.18 and rel.dot(n) > -0.2:
            k = int((p.x * 13 + p.y * 7) * 3) % 3
            c = FLOWER[k]; hair = 0.0
        # face front: short sparse fur so eyes and mouth read
        if (p - face_c).length < 0.2: hair = min(hair, 0.25)
        if p.z < 0.04: hair = 0.0
        cols.append(c); dens.append(hair); wing.append(w)
    return cols, dens, wing

def color_attr(o, cols):
    me = o.data
    a = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
    for i, c in enumerate(cols): a.data[i].color = (c.x, c.y, c.z, 1.0)
    return a

def bake_colors(o, size=1024):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')
    img = bpy.data.images.new('furcol', size, size, float_buffer=False)
    b = NB('bakeemit'); at = b.node('ShaderNodeAttribute', attribute_name='col'); em = b.node('ShaderNodeEmission')
    b.ln(at.outputs['Color'], em.inputs['Color']); b.ln(em.outputs[0], b.out.inputs[0])
    tex = b.node('ShaderNodeTexImage'); tex.image = img; b.nt.nodes.active = tex
    o.data.materials.clear(); o.data.materials.append(b.m)
    sc = bpy.context.scene; sc.cycles.bake_type = 'EMIT'; old = sc.cycles.samples; sc.cycles.samples = 1
    sc.render.bake.margin = 6
    bpy.ops.object.bake(type='EMIT')
    sc.cycles.samples = old
    o.data.materials.clear()
    return img

def body_material(style, img=None):
    s = STYLE[style]; b = NB('ai_fur')
    uv = b.node('ShaderNodeTexCoord')
    tx = b.node('ShaderNodeTexImage'); tx.image = img; b.ln(uv.outputs['UV'], tx.inputs['Vector'])
    col = tx.outputs['Color']
    p = b.node('ShaderNodeBsdfPrincipled'); p.inputs['Roughness'].default_value = 0.7
    p.inputs['Sheen Weight'].default_value = 1.0; p.inputs['Subsurface Weight'].default_value = 0.12
    b.ln(col, p.inputs['Base Color'])
    h = b.node('ShaderNodeBsdfHairPrincipled', parametrization='COLOR'); h.inputs['Roughness'].default_value = s['rough']; h.inputs['Coat'].default_value = 0.3
    b.ln(col, h.inputs['Color'])
    d = b.node('ShaderNodeBsdfDiffuse'); b.ln(col, d.inputs['Color'])
    hm = b.node('ShaderNodeMixShader'); hm.inputs[0].default_value = 0.6; b.ln(h.outputs[0], hm.inputs[1]); b.ln(d.outputs[0], hm.inputs[2])
    hi = b.node('ShaderNodeHairInfo')
    sw = b.node('ShaderNodeMixShader'); b.ln(hi.outputs['Is Strand'], sw.inputs[0]); b.ln(p.outputs[0], sw.inputs[1]); b.ln(hm.outputs[0], sw.inputs[2])
    b.ln(sw.outputs[0], b.out.inputs[0]); return b.m

def wing_mat():
    b = NB('ai_wing'); at = b.node('ShaderNodeAttribute', attribute_name='col')
    p = b.node('ShaderNodeBsdfPrincipled'); b.ln(at.outputs['Color'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.25; p.inputs['Transmission Weight'].default_value = 0.45
    p.inputs['Thin Film Thickness'].default_value = 380.0; p.inputs['Coat Weight'].default_value = 0.5
    b.ln(at.outputs['Color'], p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 0.25
    b.ln(p.outputs[0], b.out.inputs[0]); return b.m

def raycast_place(bvh, origin, direction):
    hit = bvh.ray_cast(origin, direction)
    return hit[0], hit[1]

def face_features(o, nose, H, n, r, wink=True):
    bvh = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())
    up = Vector((0, 0, 1)); lash = principled('lash', '#3a2433', rough=0.45)
    hl = principled('eyehl', '#ffffff', emit='#ffffff', emit_str=5.0)
    yaw = math.atan2(-n.x, -n.y) * -1
    for side, col in ((-1, PAL['eyeR']), (1, PAL['eyeL'])):
        start = nose + r * side * 0.15 + up * 0.13 + n * 0.5
        loc, nrm = raycast_place(bvh, start, -n)
        if loc is None: continue
        f = nrm.normalized()
        R = f.cross(up).normalized(); U = R.cross(f).normalized()   # R points to screen-left in eye space; flip by side as needed
        def P(dx, du, df): return tuple(loc + R * (-dx) + U * du + f * df)
        if wink and side == -1:
            curve_tube('wink', [P(-0.095, 0.0, 0.03), P(-0.045, 0.045, 0.04), P(0.045, 0.045, 0.04), P(0.095, 0.0, 0.03)], radius=0.016, mat=lash)
            for k in range(3):
                curve_tube('wl%d' % k, [P(side * (0.07 + k * 0.014), 0.025 - k * 0.014, 0.035), P(side * (0.1 + k * 0.026), 0.045 - k * 0.026, 0.035)], radius=0.009, mat=lash)
            continue
        e = sphere('eye', tuple(loc + f * 0.005), (0.09, 0.04, 0.1), seg=48, ring=32, mat=eye_mat(col))
        e.rotation_euler = f.to_track_quat('-Y', 'Z').to_euler()
        sphere('eye_hl1', P(-0.03 * side, 0.035, 0.04), (0.02, 0.02, 0.02), mat=hl)
        sphere('eye_hl2', P(0.025 * side, -0.035, 0.04), (0.009, 0.009, 0.009), mat=hl)
        curve_tube('lid', [P(-0.09 * side, 0.0, 0.012), P(-0.05 * side, 0.07, 0.03), P(0.03 * side, 0.085, 0.035), P(0.085 * side, 0.045, 0.02), P(0.105 * side, 0.03, 0.005)], radius=0.011, mat=lash)
        for k in range(3):
            curve_tube('el%d' % k, [P(side * (0.06 + k * 0.02), 0.065 - k * 0.022, 0.028), P(side * (0.085 + k * 0.028), 0.085 - k * 0.028, 0.022)], radius=0.006, mat=lash)
    # nose and smile
    loc, nrm = raycast_place(bvh, nose + n * 0.4, -n)
    f = nrm.normalized(); R = f.cross(up).normalized(); U = R.cross(f).normalized()
    nb = heart_mesh('nose', tuple(loc + f * 0.012), size=0.036, depth=0.028, mat=principled('nose', PAL['nose'], rough=0.3, coat=0.6, sss=0.3))
    nb.rotation_euler = f.to_track_quat('-Y', 'Z').to_euler(); nb.rotation_euler.y += math.pi
    mloc, mn = raycast_place(bvh, nose - up * 0.1 + n * 0.4, -n)
    if mloc is not None:
        mf = mn.normalized(); MR = mf.cross(up).normalized(); MU = MR.cross(mf).normalized()
        def Q(dx, du, df): return tuple(mloc + MR * dx + MU * du + mf * df)
        m = sphere('mouth', Q(0, 0, 0.0), (0.055, 0.03, 0.04), mat=principled('mouth', '#8a2a48', rough=0.6)); m.rotation_euler = mf.to_track_quat('-Y', 'Z').to_euler()
        t = sphere('tongue', Q(0, -0.02, 0.012), (0.035, 0.02, 0.022), mat=principled('tongue', '#ff8fa8', rough=0.35, coat=0.5)); t.rotation_euler = m.rotation_euler
        lip = principled('lip', '#c06080', rough=0.5)
        for s in (-1, 1):
            curve_tube('smile%d' % s, [Q(0, 0.05, 0.01), Q(s * 0.04, 0.03, 0.012), Q(s * 0.075, 0.045, 0.008), Q(s * 0.09, 0.06, 0.0)], radius=0.006, mat=lip)
    # heart pendant on the chest
    cloc, cn = raycast_place(bvh, nose - up * 0.55 + n * 0.8 + r * 0.05, -n)
    if cloc is not None:
        cf = cn.normalized()
        gem = principled('heartgem', '#ffc6e6', rough=0.02, trans=0.6, ior=1.8, coat=1.0, emit='#ffb3d6', emit_str=0.5)
        hm = heart_mesh('heart', tuple(cloc + cf * 0.05), size=0.065, depth=0.04, mat=gem); hm.rotation_euler = cf.to_track_quat('-Y', 'Z').to_euler(); hm.rotation_euler.y += math.pi
        fr = heart_mesh('heartframe', tuple(cloc + cf * 0.035), size=0.078, depth=0.028, mat=gold()); fr.rotation_euler = hm.rotation_euler

if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    glb, out = argv[0], argv[1]; shots = [a for a in argv[2:] if not a.startswith('--')] or ['front']
    fast = '--fast' in argv; style = 'storybook'
    reset(samples=16 if fast else 64, res=500 if fast else 1000)
    studio()
    o = ai_myo.import_shape(glb); ai_myo.decimate(o, 0.12)
    nose, H, n, r = landmarks(o)
    cols, dens, wing = classify(o, nose, H, n, r)
    color_attr(o, cols)
    img = bake_colors(o)
    o.data.materials.append(body_material(style, img)); o.data.materials.append(wing_mat())
    for pl in o.data.polygons:
        if sum(wing[i] for i in pl.vertices) >= 2: pl.material_index = 1
    vg = o.vertex_groups.new(name='dens')
    for i, d in enumerate(dens): vg.add([i], d, 'REPLACE')
    face_features(o, nose, H, n, r)
    add_hair(o, style, 0.05, n=30000, density_vg='dens', clump=0.3, kink=0.0, child=8, normal=1.0)
    os.makedirs(out, exist_ok=True)
    views = {'front': (0, 6.4, 0.4), 'q34': (-30, 6.4, 0.5), 'q34r': (35, 6.4, 0.5), 'side': (90, 6.6, 0.35), 'face': (-15, 3.0, 0.3), 'hero': (-20, 5.6, 0.45)}
    for sname in shots:
        yaw, dist, h = views[sname]
        tgt = (nose.x * 0.6, -0.3, 1.5) if sname == 'face' else (0.05, 0, 1.0)
        camera(yaw, dist, h, tgt=tgt, lens=60 if sname != 'face' else 70)
        render(os.path.join(out, f'aifur_{sname}.png'))
        print('rendered', sname, flush=True)
