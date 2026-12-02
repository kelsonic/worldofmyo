# Builds the high-fidelity Myo mock from the concept art.
# Usage: python3 build_myo.py <style: plush|storybook> <out_dir> [shots...] [--gear tier] [--fast]
import bpy, bmesh, math, sys, os, random
from mathutils import Vector, Euler, Matrix
sys.path.insert(0, os.path.dirname(__file__))
from myo_common import *

PAL = dict(fur='#fff8f2', pink='#ffc2dc', lilac='#d4bfff', blue='#bfd6ff', pad='#ff9fbf', nose='#ff9aa8',
           eyeL='#3f7dff', eyeR='#9b52ff')

STYLE = {
    'plush':     dict(hair_len=0.022, hair_n=9000, child=12, kink=0.0, clump=0.25, rough=0.62, ear_len=0.05, tail_len=0.07, eye_gloss=0.25, patch_soft=0.04),
    'storybook': dict(hair_len=0.07, hair_n=9000, child=14, kink=0.15, clump=0.55, rough=0.35, ear_len=0.11, tail_len=0.16, eye_gloss=0.02, patch_soft=0.10),
}

# ---------------------------------------------------------------- fur material (shared by skin + hair)
def fur_material(name, style, region='body'):
    s = STYLE[style]
    b = NB(name)
    tc = b.node('ShaderNodeTexCoord')
    co = tc.outputs['Object']
    x, y, z = b.sep(co)
    # patches: distorted voronoi blobs
    nz = b.node('ShaderNodeTexNoise', i_Scale=3.0, i_Detail=2.0); b.ln(co, nz.inputs['Vector'])
    warp = b.node('ShaderNodeVectorMath', operation='MULTIPLY_ADD'); b.ln(nz.outputs['Color'], warp.inputs[0])
    warp.inputs[1].default_value = (0.35, 0.35, 0.35); b.ln(co, warp.inputs[2])
    vor = b.node('ShaderNodeTexVoronoi', feature='F1', i_Scale=2.6, i_Randomness=1.0); b.ln(warp.outputs[0], vor.inputs['Vector'])
    blob = b.math('SUBTRACT', 0.42 + s['patch_soft'], vor.outputs['Distance'])
    blob = b.math('DIVIDE', blob, s['patch_soft'] * 2 + 0.02, clamp=True)
    # which tint per patch (vor color) -> pink / lilac / blue
    tint = b.ramp(b.sep(vor.outputs['Color'])[0], [(0.0, PAL['pink']), (0.33, PAL['pink']), (0.34, PAL['lilac']), (0.66, PAL['lilac']), (0.67, PAL['blue'])])
    # within-patch gradient so patches read pink->lilac->blue like the art
    g2 = b.ramp(nz.outputs['Fac'], [(0.3, PAL['pink']), (0.5, PAL['lilac']), (0.72, PAL['blue'])])
    tint = b.mix(0.45, tint, g2)
    if region == 'body':
        # keep face, chest and paws cream
        face = b.math('LESS_THAN', y, -0.62)                      # head front
        headz = b.math('GREATER_THAN', z, 1.0)
        face = b.math('MULTIPLY', face, headz)
        chest = b.math('MULTIPLY', b.math('LESS_THAN', y, -0.15), b.math('LESS_THAN', b.math('ABSOLUTE', x), 0.26))
        chest = b.math('MULTIPLY', chest, b.math('GREATER_THAN', z, 0.55))
        paws = b.math('LESS_THAN', z, 0.24)
        head_top = b.math('GREATER_THAN', z, 1.25)
        keep = b.math('MAXIMUM', b.math('MAXIMUM', face, chest), b.math('MAXIMUM', paws, head_top))
        blob = b.math('MULTIPLY', blob, b.math('SUBTRACT', 1.0, keep))
        # legs get band patches: boost blob on legs
        legband = b.math('MULTIPLY', b.math('LESS_THAN', z, 0.6), b.math('GREATER_THAN', z, 0.28))
        bandn = b.math('SINE', b.math('MULTIPLY', z, 18.0))
        bandn = b.math('MULTIPLY', b.math('GREATER_THAN', bandn, 0.1), legband)
        blob = b.math('MAXIMUM', blob, b.math('MULTIPLY', bandn, b.math('SUBTRACT', 1.0, keep)))
        col = b.mix(blob, PAL['fur'], tint)
        for cxs in (-1, 1):
            d = b.node('ShaderNodeVectorMath', operation='DISTANCE'); b.ln(co, d.inputs[0]); d.inputs[1].default_value = (cxs * 0.29, -1.02, 1.36)
            ck = b.math('SUBTRACT', 1.0, b.math('DIVIDE', d.outputs['Value'], 0.14), clamp=True)
            col = b.mix(b.math('MULTIPLY', ck, 0.75), col, '#ffb0cc')
    elif region == 'ear':
        # cream root to pastel tip, by object z (ears hang down: tip is negative z)
        t = b.math('MULTIPLY_ADD', z, -1.0, 0.0, clamp=True)
        grad = b.ramp(b.math('ADD', t, b.math('MULTIPLY', nz.outputs['Fac'], 0.35)), [(0.12, PAL['fur']), (0.32, PAL['pink']), (0.5, PAL['lilac']), (0.62, PAL['fur']), (0.78, PAL['pink']), (0.95, PAL['lilac'])])
        col = grad
    else:  # tail: cream base, pastel plume
        t = b.math('MULTIPLY_ADD', z, 1.15, -1.05, clamp=True)
        grad = b.ramp(b.math('ADD', t, b.math('MULTIPLY', nz.outputs['Fac'], 0.3)), [(0.0, PAL['fur']), (0.25, PAL['pink']), (0.5, PAL['lilac']), (0.7, PAL['blue']), (0.9, PAL['pink']), (1.0, PAL['fur'])])
        col = grad
    # surface shader (skin under the hair)
    p = b.node('ShaderNodeBsdfPrincipled'); p.inputs['Roughness'].default_value = 0.7
    p.inputs['Sheen Weight'].default_value = 1.0; p.inputs['Sheen Roughness'].default_value = 0.4
    p.inputs['Subsurface Weight'].default_value = 0.15; p.inputs['Subsurface Radius'].default_value = (0.3, 0.2, 0.2)
    b.ln(col, p.inputs['Base Color'])
    # hair shader
    h = b.node('ShaderNodeBsdfHairPrincipled', parametrization='COLOR')
    h.inputs['Roughness'].default_value = s['rough']; h.inputs['Radial Roughness'].default_value = 0.6; h.inputs['Coat'].default_value = 0.35
    b.ln(col, h.inputs['Color'])
    # brighten hair a bit with a soft diffuse mix (pastel, not realistic dark fur)
    d = b.node('ShaderNodeBsdfDiffuse'); b.ln(col, d.inputs['Color'])
    hm = b.node('ShaderNodeMixShader'); hm.inputs[0].default_value = 0.6; b.ln(h.outputs[0], hm.inputs[1]); b.ln(d.outputs[0], hm.inputs[2])
    hi = b.node('ShaderNodeHairInfo')
    sw = b.node('ShaderNodeMixShader'); b.ln(hi.outputs['Is Strand'], sw.inputs[0]); b.ln(p.outputs[0], sw.inputs[1]); b.ln(hm.outputs[0], sw.inputs[2])
    b.ln(sw.outputs[0], b.out.inputs[0])
    return b.m

def add_hair(o, style, length, n=None, density_vg=None, length_vg=None, clump=None, kink=None, child=None, rough_end=0.0, normal=1.0, gravity_down=0.0):
    s = STYLE[style]
    m = o.modifiers.new('fur', 'PARTICLE_SYSTEM'); ps = o.particle_systems[-1]; st = ps.settings
    st.type = 'HAIR'; st.count = n or s['hair_n']; st.use_advanced_hair = True
    st.normal_factor = normal; st.factor_random = 0.0; st.tangent_factor = 0.0
    st.root_radius = 1.0; st.tip_radius = 0.1; st.radius_scale = 0.0035
    st.child_type = 'INTERPOLATED'; st.child_percent = 1; st.rendered_child_count = child or s['child']
    st.clump_factor = clump if clump is not None else s['clump']; st.clump_shape = 0.3
    st.roughness_1 = 0.008; st.roughness_1_size = 1.0; st.roughness_endpoint = rough_end; st.roughness_end_shape = 1.0
    st.kink = 'CURL' if (kink if kink is not None else s['kink']) > 0 else 'NO'
    if st.kink == 'CURL': st.kink_amplitude = 0.01; st.kink_frequency = 2.0
    st.length_random = 0.35 if False else 0.0
    st.display_step = 3; st.render_step = 4
    st.use_hair_bspline = True
    st.child_length = 1.0; st.child_length_threshold = 0.0
    if density_vg: ps.vertex_group_density = density_vg
    if length_vg: ps.vertex_group_length = length_vg
    st.material_slot = o.material_slots[0].name if o.material_slots else ''
    if gravity_down:
        st.use_rotations = False
    st.hair_length = length * (1.0 if normal >= 0.99 else 1.0)
    m.show_viewport = True
    return ps

def vgroup(o, name, fn):
    vg = o.vertex_groups.new(name=name)
    for v in o.data.vertices:
        w = max(0.0, min(1.0, fn(v.co)))
        vg.add([v.index], w, 'REPLACE')
    return name

# ---------------------------------------------------------------- body
def meta_body(pose='stand'):
    mb = bpy.data.metaballs.new('myo_meta'); mb.resolution = 0.035; mb.render_resolution = 0.025; mb.threshold = 0.6
    o = link(bpy.data.objects.new('myo_meta', mb))
    def E(loc, r, sx=1, sy=1, sz=1, stiff=2.0, neg=False):
        e = mb.elements.new(); e.type = 'ELLIPSOID'; e.co = loc; e.radius = r; e.stiffness = stiff
        e.size_x, e.size_y, e.size_z = sx, sy, sz; e.use_negative = neg; return e
    # torso and chest ruff
    E((0, 0.08, 0.78), 0.5, 0.85, 1.2, 0.8)
    E((0, -0.32, 0.88), 0.42, 0.85, 0.8, 0.95)
    E((0, 0.45, 0.82), 0.4, 0.9, 0.8, 0.8)          # rump
    # neck + head (big)
    E((0, -0.52, 1.18), 0.3, 1.0, 1.0, 1.0)
    E((0, -0.62, 1.52), 0.56, 1.0, 0.86, 0.9, stiff=2.4)
    for s in (-1, 1): E((s * 0.27, -0.94, 1.36), 0.21, 1.0, 0.8, 0.85)   # cheeks
    E((0, -1.04, 1.36), 0.16, 1.0, 0.8, 0.7)        # muzzle
    # legs
    def leg(x, y, top, front, raise_=0.0):
        if front:
            pts = [(x, y, top), (x, y - 0.02, top - 0.18), (x, y - 0.03, 0.36), (x, y - 0.04, 0.2)]
        else:
            E((x * 1.05, y + 0.02, 0.62), 0.3, 1.0, 1.1, 1.0)   # haunch
            pts = [(x, y, top - 0.05), (x, y - 0.02, 0.4), (x, y - 0.02, 0.22)]
        if raise_:
            # bend at the elbow, paw raised and forward
            pts = [(x, y, top), (x, y - 0.18, top - 0.05), (x, y - 0.36, top + 0.12 + raise_ * 0.2)]
        for p in pts: E(p, 0.2, 1.0, 1.0, 1.0)
        px, py, pz = pts[-1]
        if raise_: E((px, py - 0.06, pz + 0.05), 0.2, 1.0, 0.9, 1.05)
        else: E((px, py - 0.08, 0.12), 0.24, 1.0, 1.2, 0.62)
        return pts[-1]
    paw_tips = []
    paw_tips.append(leg(-0.25, -0.38, 0.72, True, 0.0))
    paw_tips.append(leg(0.25, -0.38, 0.72, True, 1.0 if pose == 'wave' else 0.0))
    paw_tips.append(leg(-0.28, 0.46, 0.7, False))
    paw_tips.append(leg(0.28, 0.46, 0.7, False))
    return o, paw_tips

def build_body(style, pose='stand'):
    o, paws = meta_body(pose)
    o = to_mesh(o); o.name = 'myo_body'
    voxel_remesh(o, 0.018, 4)
    setmat(o, fur_material('fur_body', style, 'body'))
    s = STYLE[style]
    # fur length map: short on face front and paw pads, longer on chest ruff and cheeks
    def length_fn(c):
        w = 1.0
        if c.z > 1.05 and c.y < -0.85: w = 0.3                 # face front
        if c.z > 1.05 and c.y < -0.95 and abs(c.x) < 0.2: w = 0.12
        if c.z < 0.08: w = 0.0                                  # pad bottoms
        if c.y < -0.3 and 0.6 < c.z < 1.15 and abs(c.x) < 0.35: w = 1.5 / 1.5   # chest ruff (full)
        if c.z > 1.85: w = 1.3                                   # tuft on top of head
        return w
    def dens_fn(c):
        # no hair where eyes / nose / mouth sit
        if c.z > 1.28 and c.z < 1.72 and c.y < -0.96 and abs(c.x) < 0.42: return 0.15
        if c.z < 0.06: return 0.0
        return 1.0
    vgroup(o, 'len', length_fn); vgroup(o, 'dens', dens_fn)
    add_hair(o, style, s['hair_len'], n=s['hair_n'], density_vg='dens', length_vg='len')
    return o, paws

# ---------------------------------------------------------------- face
def eye_mat(col):
    b = NB('eye_' + col)
    tc = b.node('ShaderNodeTexCoord'); ex, ey, ez = b.sep(tc.outputs['Object'])
    rr = b.math('SQRT', b.math('ADD', b.math('MULTIPLY', ex, ex), b.math('MULTIPLY', ez, ez)))
    base = hexc(col); light = tuple(min(1, c * 1.8 + 0.1) for c in base[:3]) + (1,); dark = tuple(c * 0.2 for c in base[:3]) + (1,)
    vert = b.math('MULTIPLY_ADD', ez, -0.7, 0.5, clamp=True)            # darker at the top, bright at the bottom
    c = b.mix(vert, light, dark)
    ring = b.math('GREATER_THAN', rr, 0.86)
    c = b.mix(ring, c, dark)
    c = b.mix(b.math('LESS_THAN', rr, 0.42), c, hexc('#0d0818'))
    p = b.node('ShaderNodeBsdfPrincipled'); b.ln(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.05; p.inputs['Coat Weight'].default_value = 1.0; p.inputs['Coat Roughness'].default_value = 0.0
    b.ln(c, p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 0.35
    b.ln(p.outputs[0], b.out.inputs[0]); return b.m

def eye(side, col, style, wink=False):
    x = side * 0.19; z = 1.5
    loc = Vector((x, -1.09 + abs(x) * 0.28, z))
    lash = principled('lash', '#3a2433', rough=0.45)
    yaw = side * 0.35
    def P(dx, dy, dz):   # local offset rotated with the face curvature
        return (loc.x + dx * math.cos(yaw) - dy * math.sin(yaw), loc.y + dx * math.sin(yaw) + dy * math.cos(yaw), loc.z + dz)
    if wink:
        # closed happy eye: a curved lash line with a little flick
        curve_tube('wink', [P(-0.075, -0.02, -0.005), P(-0.035, -0.035, 0.028), P(0.02, -0.035, 0.03), P(0.07, -0.02, 0.0)], radius=0.011, mat=lash)
        for k in range(3):
            a = 0.5 + k * 0.35
            curve_tube('wl%d' % k, [P(side * (0.045 + k * 0.012), -0.025, 0.02 - k * 0.012), P(side * (0.07 + k * 0.022), -0.02, 0.035 - k * 0.02)], radius=0.006, mat=lash)
        return
    e = sphere('eye', tuple(loc), (0.092, 0.042, 0.102), seg=48, ring=32, mat=eye_mat(col)); e.rotation_euler = (0, 0, yaw)
    hl = principled('eyehl', '#ffffff', emit='#ffffff', emit_str=5.0)
    sphere('eye_hl1', P(-0.03 * side, -0.04, 0.035), (0.02, 0.006, 0.022), mat=hl)
    sphere('eye_hl2', P(0.025 * side, -0.04, -0.035), (0.009, 0.004, 0.009), mat=hl)
    # upper lid line + lashes at the outer corner (almond shape)
    curve_tube('lid', [P(-0.09 * side, -0.012, 0.0), P(-0.05 * side, -0.036, 0.07), P(0.03 * side, -0.04, 0.085), P(0.085 * side, -0.02, 0.045), P(0.105 * side, -0.005, 0.03)], radius=0.011, mat=lash)
    for k in range(3):
        curve_tube('el%d' % k, [P(side * (0.06 + k * 0.02), -0.028, 0.065 - k * 0.022), P(side * (0.085 + k * 0.028), -0.022, 0.085 - k * 0.028)], radius=0.006, mat=lash)
    # lower lid: soft fur-colored ledge so the eye looks set in, not stuck on
    lid = principled('lowlid', '#fbe7e4', rough=0.7, sss=0.2)
    curve_tube('lowlid', [P(-0.08 * side, -0.02, -0.04), P(0.0, -0.03, -0.085), P(0.08 * side, -0.02, -0.045)], radius=0.016, mat=lid)
    return e

def face(style, expression='smile', wink=True):
    nose_m = principled('nose', PAL['nose'], rough=0.3, coat=0.6, sss=0.3)
    nb = heart_mesh('nose', (0, -1.165, 1.375), size=0.038, depth=0.03, mat=nose_m, rot=(0.15, 0, math.pi))
    nb.scale = (1.15, 1.0, 0.8)
    lip = principled('lip', '#c06080', rough=0.5)
    mouth_in = principled('mouth', '#8a2a48', rough=0.6)
    tongue = principled('tongue', '#ff8fa8', rough=0.35, coat=0.5, sss=0.3)
    # open smile: dark half-moon mouth, tongue resting on the lower lip
    m = sphere('mouth', (0, -1.12, 1.285), (0.06, 0.03, 0.04), mat=mouth_in)
    sphere('tongue', (0, -1.14, 1.265), (0.04, 0.02, 0.022), mat=tongue)
    curve_tube('philtrum', [(0, -1.16, 1.355), (0, -1.155, 1.33)], radius=0.005, mat=lip)
    for s_ in (-1, 1):
        curve_tube('smile%d' % s_, [(0, -1.155, 1.33), (s_ * 0.04, -1.145, 1.315), (s_ * 0.075, -1.12, 1.33), (s_ * 0.09, -1.1, 1.345)], radius=0.006, mat=lip)
        cyl('fang%d' % s_, (s_ * 0.035, -1.142, 1.31), 0.008, 0.018, mat=principled('fang', '#ffffff', rough=0.2), r2=0.0, rot=(math.pi, 0, 0), verts=10)
    blush = NB('blush'); tc = blush.node('ShaderNodeTexCoord'); g = blush.node('ShaderNodeTexGradient', gradient_type='SPHERICAL'); blush.ln(tc.outputs['Object'], g.inputs[0])
    tr = blush.node('ShaderNodeBsdfTransparent'); em = blush.node('ShaderNodeBsdfPrincipled'); em.inputs['Base Color'].default_value = hexc('#ff9fc0'); em.inputs['Roughness'].default_value = 0.8
    mx = blush.node('ShaderNodeMixShader'); f = blush.math('MULTIPLY', blush.math('POWER', g.outputs['Fac'], 1.5), 0.7)
    blush.ln(f, mx.inputs[0]); blush.ln(tr.outputs[0], mx.inputs[1]); blush.ln(em.outputs[0], mx.inputs[2]); blush.ln(mx.outputs[0], blush.out.inputs[0])
    for s_ in (-1, 1):
        b = sphere('blush%d' % s_, (s_ * 0.3, -1.06, 1.33), (0.12, 0.04, 0.08), mat=blush.m); b.rotation_euler = (0, 0, s_ * 0.55)
    eye(-1, PAL['eyeL'], style)
    eye(1, PAL['eyeR'], style, wink=wink)

# ---------------------------------------------------------------- ears, tail, wings, jewelry
def ears(style):
    s = STYLE[style]; out = []
    m = fur_material('fur_ear', style, 'ear')
    for side in (-1, 1):
        me = bpy.data.meshes.new('ear'); bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
        for v in bm.verts:
            x, y, z = v.co
            # teardrop: narrow at the root (z=1), wide at the bottom (z=-1)
            w = 0.07 + 0.08 * (1 - z) / 2 + 0.04 * math.sin((1 - z) / 2 * math.pi)
            v.co = Vector((x * w, y * 0.045, z * 0.5 - 0.5))
            # curl outward and back towards the tip
            t = (1 - z) / 2
            v.co.x += side * 0.10 * t * t
            v.co.y += 0.06 * t
        bm.to_mesh(me); bm.free()
        for pl in me.polygons: pl.use_smooth = True
        o = link(bpy.data.objects.new('ear%d' % side, me))
        o.location = (side * 0.44, -0.58, 1.86); o.rotation_euler = (0.1, 0, side * 0.12)
        setmat(o, m)
        add_hair(o, style, s['ear_len'], n=3000, clump=0.6, child=14, normal=0.6)
        out.append(o)
    return out

def tail(style):
    s = STYLE[style]
    mb = bpy.data.metaballs.new('tail_meta'); mb.resolution = 0.03; mb.render_resolution = 0.025; mb.threshold = 0.6
    o = link(bpy.data.objects.new('tail_meta', mb))
    path = []
    for i in range(16):
        t = i / 15
        y = 0.7 + math.sin(t * 2.4) * 0.55 + t * 0.15
        z = 0.95 + t * 0.95 - (t ** 3) * 0.15
        r = 0.08 + math.sin(min(t, 0.92) / 0.92 * math.pi * 0.85) * 0.2
        e = mb.elements.new(); e.type = 'BALL'; e.co = (0, y, z); e.radius = r * 1.15
        path.append((0, y, z, r))
    o = to_mesh(o); o.name = 'tail'; voxel_remesh(o, 0.02, 3)
    setmat(o, fur_material('fur_tail', style, 'tail'))
    add_hair(o, style, s['tail_len'], n=6000, clump=0.7, child=14, normal=0.8, rough_end=0.02)
    g = gold()
    cp = [(0.18 + 0.1 * (k / 5), path[3 + k * 2][1] + 0.02, path[3 + k * 2][2] + 0.05) for k in range(6)]
    curve_tube('tail_chain', cp, radius=0.006, mat=g)
    for k, c in enumerate(cp[1:]):
        star_mesh('tail_star%d' % k, (c[0] + 0.03, c[1], c[2]), r=0.05 + 0.012 * (k % 2), depth=0.02, mat=g, rot=(0, 0, math.pi / 2))
    return o

def wing_shape(kind):
    # 2D outline in local xz (x outward, z up), returns list of points
    if kind == 'up':
        ctrl = [(0, 0), (0.25, 0.35), (0.6, 0.78), (0.95, 0.95), (1.12, 0.8), (1.05, 0.45), (0.8, 0.18), (0.4, 0.02)]
    else:
        ctrl = [(0, 0), (0.3, -0.05), (0.62, -0.25), (0.72, -0.52), (0.55, -0.66), (0.3, -0.5), (0.1, -0.2)]
    # Catmull-Rom closed smooth outline
    pts = []; n = len(ctrl)
    for i in range(n):
        p0, p1, p2, p3 = ctrl[i - 1], ctrl[i], ctrl[(i + 1) % n], ctrl[(i + 2) % n]
        for k in range(10):
            t = k / 10; t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            z = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            pts.append((x, z))
    return pts

def wing_material():
    if 'wing' in bpy.data.materials: return bpy.data.materials['wing']
    b = NB('wing'); tc = b.node('ShaderNodeTexCoord'); x, y, z = b.sep(tc.outputs['Object'])
    rr = b.math('SQRT', b.math('ADD', b.math('MULTIPLY', x, x), b.math('MULTIPLY', z, z)))
    col = b.ramp(rr, [(0.0, '#fff2fb'), (0.3, '#ffd0ea'), (0.62, '#e2c8ff'), (0.95, '#c4d6ff')])
    # glitter dots
    vor = b.node('ShaderNodeTexVoronoi', i_Scale=60.0); b.ln(tc.outputs['Object'], vor.inputs['Vector'])
    dots = b.math('LESS_THAN', vor.outputs['Distance'], 0.08)
    # vein lines
    ang = b.node('ShaderNodeMath', operation='ARCTAN2'); b.ln(z, ang.inputs[0]); b.ln(x, ang.inputs[1])
    veins = b.math('GREATER_THAN', b.math('ABSOLUTE', b.math('SINE', b.math('MULTIPLY', ang.outputs[0], 14.0))), 0.985)
    p = b.node('ShaderNodeBsdfPrincipled'); b.ln(col, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.3; p.inputs['Transmission Weight'].default_value = 0.35; p.inputs['IOR'].default_value = 1.1
    p.inputs['Thin Film Thickness'].default_value = 380.0; p.inputs['Thin Film IOR'].default_value = 1.4
    p.inputs['Alpha'].default_value = 0.72
    em = b.math('MAXIMUM', dots, b.math('MULTIPLY', veins, 0.15))
    b.ln(col, p.inputs['Emission Color']); b.ln(b.math('MULTIPLY', em, 2.5), p.inputs['Emission Strength'])
    b.ln(p.outputs[0], b.out.inputs[0])
    b.m.surface_render_method = 'BLENDED' if hasattr(b.m, 'surface_render_method') else None
    return b.m

def wings():
    out = []; g = gold(); wm = wing_material()
    for side in (-1, 1):
        root = bpy.data.objects.new('wingroot%d' % side, None); link(root)
        root.location = (side * 0.18, 0.15, 1.2); root.rotation_euler = (0.2, 0, side * -0.6); root.scale = (0.78, 0.78, 0.78)
        for kind, sc in (('up', 1.0), ('lo', 1.0)):
            pts = wing_shape(kind)
            me = bpy.data.meshes.new('wing'); bm = bmesh.new()
            vs = [bm.verts.new((side * x, 0, z)) for x, z in pts]
            f = bm.faces.new(vs); bmesh.ops.triangulate(bm, faces=[f])
            bm.to_mesh(me); bm.free()
            w = link(bpy.data.objects.new('wing_' + kind + str(side), me)); w.parent = root
            sol = w.modifiers.new('sol', 'SOLIDIFY'); sol.thickness = 0.008
            setmat(w, wm)
            # gold rim
            rim = [(side * x, 0, z) for x, z in pts[::2]] + [(side * pts[0][0], 0, pts[0][1])]
            r = curve_tube('wrim_' + kind + str(side), rim, radius=0.008, mat=g, parent=root, closed=True)
            # gold swirl filigree + stars
            if kind == 'up':
                sw = [(side * (0.2 + 0.6 * t), -0.005, 0.1 + 0.62 * t + 0.08 * math.sin(t * 6)) for t in [i / 7 for i in range(8)]]
                curve_tube('wsw' + str(side), sw, radius=0.006, mat=g, parent=root)
                curl = [(side * (0.85 + 0.08 * math.cos(a)), -0.005, 0.78 + 0.08 * math.sin(a)) for a in [i * 0.7 for i in range(10)]]
                curve_tube('wcurl' + str(side), curl, radius=0.006, mat=g, parent=root)
                for i, (x, z) in enumerate(((0.55, 0.45), (0.78, 0.62), (0.38, 0.25))):
                    star_mesh('wstar%d%d' % (side, i), (side * x, -0.01, z), r=0.05 - i * 0.01, depth=0.015, mat=g, parent=root)
            else:
                for i, (x, z) in enumerate(((0.4, -0.3), (0.55, -0.45))):
                    star_mesh('wlstar%d%d' % (side, i), (side * x, -0.01, z), r=0.035, depth=0.012, mat=g, parent=root)
        out.append(root)
    return out

def flower(loc, col, scale=1.0, rot=(0, 0, 0), parent=None, petals=5):
    root = link(bpy.data.objects.new('flower', None)); root.location = loc; root.rotation_euler = rot; root.scale = (scale,) * 3
    if parent: root.parent = parent
    pm = principled('petal' + col, col, rough=0.45, sheen=0.6, sss=0.2)
    for i in range(petals):
        a = i / petals * math.tau
        p = sphere('petal', (math.cos(a) * 0.045, 0, math.sin(a) * 0.045), (0.045, 0.012, 0.03), mat=pm, parent=root, seg=16, ring=10)
        p.rotation_euler = (0, -a, 0)
    sphere('fc', (0, -0.01, 0), (0.02, 0.012, 0.02), mat=gold(), parent=root, seg=12, ring=8)
    return root

def leaf(loc, rot, size=0.06, parent=None):
    l = sphere('leaf', loc, (size * 0.45, size * 0.1, size), mat=gold(), seg=16, ring=10, parent=parent); l.rotation_euler = rot
    return l

def hair_clips():
    for side in (-1, 1):
        base = (side * 0.38, -0.74, 1.88)
        cols = ['#c9a2ff', '#ffe2d0', '#ffffff'] if side < 0 else ['#a9c8ff', '#ffe2d0', '#ffd0e6']
        flower(base, cols[0], 0.85, rot=(0.3, 0, side * 0.3))
        flower((base[0] + side * 0.1, base[1] + 0.05, base[2] + 0.06), cols[1], 0.7, rot=(0.3, 0, side * 0.4))
        flower((base[0] - side * 0.02, base[1] + 0.04, base[2] - 0.09), cols[2], 0.45, rot=(0.3, 0, side * 0.2))
        for i in range(4):
            a = side * (0.4 + i * 0.35)
            leaf((base[0] + side * (0.05 + 0.03 * i), base[1] + 0.03, base[2] + 0.06 - 0.03 * i), (0.4, a, 0), 0.045)

def heart_necklace(pendant=True):
    g = gold()
    # leaf chain around the neck, in a plane tilted forward
    cx, cy, cz, rx, ry, tilt = 0.0, -0.66, 1.08, 0.37, 0.36, 0.5
    def ring(a):
        x = math.sin(a) * rx; y = -math.cos(a) * ry
        return Vector((cx + x, cy + y * math.cos(tilt), cz + y * math.sin(tilt) * 0.9))
    pts = [ring(a) for a in [(-1.4 + 2.8 * i / 20) for i in range(21)]]
    curve_tube('chain', [tuple(p) for p in pts], radius=0.005, mat=g)
    for i in range(1, 20, 1):
        p = pts[i]; t = (pts[i + 1] - pts[i - 1]).normalized()
        q = t.to_track_quat('Z', 'Y').to_euler()
        l = leaf(tuple(p), (0, 0, 0), 0.05); l.rotation_euler = q
        l.location.y -= 0.01
    if pendant:
        gem = NB('heartgem'); tc = gem.node('ShaderNodeTexCoord'); x, y, z = gem.sep(tc.outputs['Object'])
        col = gem.ramp(gem.math('ADD', x, z), [(-0.1, '#ffb3d6'), (0.0, '#c7adff'), (0.08, '#a9e0ff')])
        p = gem.node('ShaderNodeBsdfPrincipled'); gem.ln(col, p.inputs['Base Color'])
        p.inputs['Roughness'].default_value = 0.02; p.inputs['Transmission Weight'].default_value = 0.6; p.inputs['IOR'].default_value = 1.8
        p.inputs['Thin Film Thickness'].default_value = 500.0
        gem.ln(col, p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 0.4
        gem.ln(p.outputs[0], gem.out.inputs[0])
        heart_mesh('heart', (0, -1.03, 0.86), size=0.07, depth=0.04, mat=gem.m, rot=(0.25, 0, 0))
        fr = heart_mesh('heartframe', (0, -1.015, 0.86), size=0.082, depth=0.028, mat=g, rot=(0.25, 0, 0))
        cyl('drop', (0, -1.02, 0.77), 0.018, 0.04, mat=gem.m, r2=0.0, rot=(math.pi, 0, 0), verts=4)

# ---------------------------------------------------------------- assemble
def build(style, pose='stand', expression='smile', necklace=True, clips=True):
    body, paws = build_body(style, pose)
    face(style, expression)
    ears(style); tail(style); wings()
    if clips: hair_clips()
    heart_necklace(necklace)
    # paw pads on the raised paw (visible in the wave pose)
    if pose == 'wave':
        pad = principled('pad', PAL['pad'], rough=0.35, coat=0.4, sss=0.3)
        px, py, pz = paws[1]
        root = link(bpy.data.objects.new('pads', None)); root.location = (px, py - 0.25, pz + 0.07); root.rotation_euler = (-1.2, 0, 0)
        heart_mesh('padheart', (0, 0, -0.02), size=0.075, depth=0.04, mat=pad, parent=root, rot=(math.pi / 2, 0, 0))
        for i, a in enumerate((-0.9, -0.3, 0.3, 0.9)):
            sphere('toe', (math.sin(a) * 0.11, 0, 0.08 + math.cos(a) * 0.04), (0.035, 0.02, 0.04), mat=pad, parent=root)
    return body

if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    style = argv[0]; out = argv[1]; shots = argv[2:] or ['front']
    fast = '--fast' in shots; shots = [s for s in shots if not s.startswith('--')]
    reset(samples=16 if fast else 64, res=500 if fast else 1000)
    studio()
    pose = 'stand'
    build(style, pose)
    os.makedirs(out, exist_ok=True)
    views = {'front': (0, 6.2, 0.35), 'q34': (35, 6.2, 0.5), 'side': (90, 6.4, 0.35), 'back': (160, 6.4, 0.6), 'hero': (28, 6.0, 0.55), 'face': (12, 3.0, 0.45)}
    for s in shots:
        yaw, dist, h = views[s]
        tgt = (0, -0.2, 1.4) if s == 'face' else (0, 0, 0.95)
        camera(yaw, dist, h, tgt=tgt, lens=60 if s != 'face' else 70)
        render(os.path.join(out, f'{style}_{s}.png'))
        print('rendered', s, flush=True)
