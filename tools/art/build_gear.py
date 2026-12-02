# Starcaster gear set in three rarity tiers, rendered as a prop sheet.
# Usage: python3 build_gear.py <tier: common|rare|legendary> <out.png> [--fast]
import bpy, bmesh, math, sys, os
from mathutils import Vector
sys.path.insert(0, os.path.dirname(__file__))
from myo_common import *

def fabric(name, col, sheen='#ffffff', rough=0.75, pattern=None, col2=None, scale=12.0, emit=0.0):
    """Soft cloth: sheen + optional star/stitch pattern."""
    b = NB(name); p = b.node('ShaderNodeBsdfPrincipled')
    p.inputs['Roughness'].default_value = rough; p.inputs['Sheen Weight'].default_value = 1.0
    p.inputs['Sheen Tint'].default_value = hexc(sheen); p.inputs['Sheen Roughness'].default_value = 0.35
    tc = b.node('ShaderNodeTexCoord')
    # knit / weave micro bump
    wv = b.node('ShaderNodeTexWave', wave_type='BANDS', i_Scale=40.0, i_Distortion=2.0); b.ln(tc.outputs['Object'], wv.inputs['Vector'])
    bump = b.node('ShaderNodeBump', i_Strength=0.15); b.ln(wv.outputs['Fac'], bump.inputs['Height']); b.ln(bump.outputs[0], p.inputs['Normal'])
    c = hexc(col)
    if pattern == 'stars' and col2:
        vor = b.node('ShaderNodeTexVoronoi', i_Scale=scale); b.ln(tc.outputs['Object'], vor.inputs['Vector'])
        dot = b.math('LESS_THAN', vor.outputs['Distance'], 0.12)
        cc = b.mix(dot, col, col2); b.ln(cc, p.inputs['Base Color'])
        if emit: b.ln(cc, p.inputs['Emission Color']); b.ln(b.math('MULTIPLY', dot, emit), p.inputs['Emission Strength'])
    elif pattern == 'sky' and col2:
        x, y, z = b.sep(tc.outputs['Generated'])
        g = b.mix(z, col2, col)
        vor = b.node('ShaderNodeTexVoronoi', i_Scale=scale); b.ln(tc.outputs['Object'], vor.inputs['Vector'])
        dot = b.math('LESS_THAN', vor.outputs['Distance'], 0.06)
        cc = b.mix(dot, g, '#fff2c8'); b.ln(cc, p.inputs['Base Color'])
        b.ln(cc, p.inputs['Emission Color']); b.ln(b.math('MULTIPLY', dot, emit or 3.0), p.inputs['Emission Strength'])
    else:
        p.inputs['Base Color'].default_value = c
    b.ln(p.outputs[0], b.out.inputs[0]); return b.m

def wood():
    b = NB('wood'); p = b.node('ShaderNodeBsdfPrincipled'); tc = b.node('ShaderNodeTexCoord')
    w = b.node('ShaderNodeTexWave', wave_type='RINGS', i_Scale=6.0, i_Distortion=6.0); b.ln(tc.outputs['Object'], w.inputs['Vector'])
    c = b.ramp(w.outputs['Fac'], [(0.0, '#8a5a3c'), (1.0, '#b98560')]); b.ln(c, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.6; b.ln(p.outputs[0], b.out.inputs[0]); return b.m

def glowm(col, s=4.0):
    return principled('glow' + col + str(s), col, emit=col, emit_str=s, rough=0.2)

def gem(col):
    return principled('gem' + col, col, rough=0.02, trans=0.8, ior=1.9, coat=1.0, emit=col, emit_str=0.6)

def bevel(o, w=0.01, seg=3):
    m = o.modifiers.new('bv', 'BEVEL'); m.width = w; m.segments = seg; m.limit_method = 'ANGLE'; return o

def stitch_ring(name, z, r, mat, n=28, parent=None, y_squash=1.0):
    for i in range(n):
        a = i / n * math.tau
        o = cyl(name, (math.cos(a) * r, math.sin(a) * r * y_squash, z), 0.004, 0.025, mat=mat, rot=(math.pi / 2, 0, a), verts=6)
        if parent: o.parent = parent

def empty(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    e = link(bpy.data.objects.new(name, None)); e.location = loc; e.rotation_euler = rot
    if parent: e.parent = parent
    return e

def capelet(root, mat, low=-0.2, slit=False, r=0.42):
    me = bpy.data.meshes.new('cape'); bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=r)
    for v in list(bm.verts):
        if v.co.z > 0.16 or v.co.z < low: bm.verts.remove(v); continue
        if slit and v.co.y > 0 and abs(v.co.x) < 0.07 and v.co.z < 0.05: bm.verts.remove(v); continue
    for v in bm.verts:   # flare the hem outward
        t = max(0.0, -v.co.z) / max(0.01, -low)
        v.co.x *= 1 + 0.25 * t; v.co.y *= 1 + 0.25 * t
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new('capelet', me)); o.parent = root; o.location = (0, 0, 0.05)
    sol = o.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.02; subsurf(o, 1)
    for pl in me.polygons: pl.use_smooth = True
    setmat(o, mat); return o

# ---------------------------------------------------------------- pieces
def hat(tier, root):
    if tier == 'common':
        felt = fabric('felt', '#8c86b8', '#d9d2ff', 0.9)
        cyl('brim', (0, 0, 0.03), 0.42, 0.04, mat=felt, verts=48, parent=root, bevel=0.015)
        c = cyl('cone', (0, 0, 0.36), 0.27, 0.62, mat=felt, r2=0.03, verts=48, parent=root); c.rotation_euler = (0.15, 0, 0)
        patch = fabric('patch', '#e8b4a0', rough=0.9)
        p = cyl('patch', (0.0, -0.215, 0.28), 0.08, 0.01, mat=patch, verts=4, rot=(math.pi / 2 + 0.25, 0, 0.3), parent=root, bevel=0.005)
        thread = principled('thread', '#f6eee2', rough=0.9)
        for i in range(8):
            a = i / 8 * math.tau
            cyl('st', (math.cos(a) * 0.085, -0.225, 0.28 + math.sin(a) * 0.085), 0.004, 0.02, mat=thread, rot=(0, a, 0), verts=6, parent=root)
        star_mesh('felt_star', (0.12, -0.2, 0.45), r=0.05, depth=0.015, mat=fabric('feltstar', '#f3d27a', rough=0.9), parent=root, rot=(0.3, 0, 0))
        sphere('pom', (0.03, 0.1, 0.68), (0.06, 0.06, 0.06), mat=fabric('pom', '#f6eee2', rough=1.0), parent=root)
    elif tier == 'rare':
        vel = fabric('velvet', '#4b3ea8', '#b9a8ff', 0.55, 'stars', '#d8dcff', 9.0, 0.0)
        cyl('brim', (0, 0, 0.03), 0.46, 0.035, mat=vel, verts=64, parent=root, bevel=0.012)
        c = cyl('cone', (0, 0, 0.42), 0.28, 0.76, mat=vel, r2=0.02, verts=64, parent=root); c.rotation_euler = (0.22, 0, 0)
        torus('band', (0, 0, 0.11), 0.255, 0.025, mat=silver(), parent=root, rot=(0, 0, 0))
        # crescent pin
        m = torus('moon', (0, -0.27, 0.13), 0.055, 0.018, mat=silver(), parent=root, rot=(math.pi / 2, 0, 0))
        sphere('moongem', (0.0, -0.285, 0.13), (0.025, 0.012, 0.025), mat=gem('#9fc8ff'), parent=root)
        for i in range(3):
            star_mesh('hs', (math.sin(i * 2.1) * 0.15, -0.18 + i * 0.03, 0.3 + i * 0.14), r=0.028, depth=0.01, mat=silver(), parent=root, rot=(0.3, 0, 0))
    else:
        sky = fabric('sky', '#1c1650', '#8f7bff', 0.5, 'sky', '#5a49c8', 26.0, 4.0)
        cyl('brim', (0, 0, 0.03), 0.5, 0.035, mat=sky, verts=64, parent=root, bevel=0.012)
        # curling tip
        pts = [(0, 0, 0.05), (0, 0.0, 0.35), (0.0, 0.04, 0.65), (0.07, 0.12, 0.88), (0.17, 0.16, 0.95)]
        cu = curve_tube('cone', [(p[0], p[1], p[2], 1.0) for p in pts], radius=0.28, mat=sky, parent=root)
        sp = cu.data.splines[0]
        for i, pt in enumerate(sp.points): pt.radius = max(0.05, 1.0 - i / 4 * 0.95)
        cu.data.bevel_resolution = 8
        # gold filigree brim + band
        torus('brimrim', (0, 0, 0.05), 0.5, 0.014, mat=gold(), parent=root)
        torus('band', (0, 0, 0.12), 0.255, 0.03, mat=gold(), parent=root)
        for i in range(10):
            a = i / 10 * math.tau
            curl = [(math.cos(a) * 0.33 + math.cos(a + k * 0.5) * 0.04, math.sin(a) * 0.33 + math.sin(a + k * 0.5) * 0.04, 0.055) for k in range(6)]
            curve_tube('fil', curl, radius=0.006, mat=gold(), parent=root)
        star_mesh('crest', (0, -0.27, 0.16), r=0.06, depth=0.02, mat=gold(), parent=root)
        sphere('crestgem', (0, -0.29, 0.16), (0.025, 0.012, 0.025), mat=gem('#ffd36b'), parent=root)
        # orbiting stars (animated in game)
        torus('orbit', (0, 0, 0.55), 0.45, 0.003, mat=glowm('#ffe7a8', 3.0), parent=root, rot=(0.35, 0.2, 0))
        for i in range(4):
            a = i / 4 * math.tau + 0.4
            star_mesh('os', (math.cos(a) * 0.45, math.sin(a) * 0.45 * math.cos(0.35), 0.55 + math.sin(a) * 0.15), r=0.035, depth=0.012, mat=glowm('#ffe7a8', 6.0), parent=root)

def chest(tier, root):
    if tier == 'common':
        knit = fabric('knit', '#e9a8b8', '#ffe0ea', 0.95)
        torus('scarf', (0, -0.04, 0.22), 0.2, 0.075, mat=knit, parent=root, scale=(1, 1, 1.0), rot=(0.25, 0, 0))
        for s in (-1, 1):
            t = cyl('tail', (s * 0.07, -0.33, 0.0), 0.06, 0.32, mat=knit, verts=16, rot=(0.1, s * 0.15, 0), parent=root, scale=(1.4, 0.45, 1), bevel=0.02)
            for k in range(4): cyl('fr', (s * 0.07 + (k - 1.5) * 0.025, -0.34, -0.19), 0.008, 0.07, mat=knit, verts=6, parent=root)
        stitch_ring('st', 0.27, 0.2, principled('wht', '#ffffff', rough=0.9), n=24, parent=root)
    elif tier == 'rare':
        cape = fabric('capelet', '#5a4ab8', '#c8b8ff', 0.55, 'stars', '#e6e8ff', 14.0, 0.0)
        capelet(root, cape, low=-0.2)
        torus('trim', (0, 0, -0.12), 0.39, 0.016, mat=silver(), parent=root, scale=(1, 1.05, 1))
        torus('collar', (0, 0, 0.2), 0.27, 0.035, mat=fabric('collar', '#e6e2ff', rough=0.8), parent=root)
        torus('clasp', (0, -0.29, 0.17), 0.045, 0.012, mat=silver(), parent=root, rot=(math.pi / 2, 0, 0))
        sphere('claspgem', (0, -0.3, 0.17), (0.028, 0.014, 0.028), mat=gem('#9fc8ff'), parent=root)
    else:
        sky = bpy.data.materials.get('sky') or fabric('sky', '#1c1650', '#8f7bff', 0.5, 'sky', '#5a49c8', 26.0, 4.0)
        capelet(root, sky, low=-0.36, slit=True, r=0.46)
        for s_ in (-1, 1):
            hem = [(s_ * 0.06 + s_ * 0.44 * math.sin(a), 0.44 * math.cos(a) * -1, -0.3) for a in [k / 10 * math.pi for k in range(11)]]
        torus('hem', (0, 0, -0.27), 0.42, 0.016, mat=gold(), parent=root)
        torus('collar', (0, 0, 0.2), 0.27, 0.04, mat=gold(), parent=root)
        for s in (-1, 1):
            sphere('pauldron', (s * 0.3, -0.02, 0.17), (0.13, 0.12, 0.07), mat=gold(), parent=root)
            star_mesh('pst', (s * 0.3, -0.12, 0.2), r=0.04, depth=0.012, mat=glowm('#ffe7a8', 5.0), parent=root)
        heart_mesh('heartclasp', (0, -0.3, 0.18), size=0.06, depth=0.035, mat=gem('#ff9fd0'), parent=root)
        # constellation stitched in gold on the back panels
        for s in (-1, 1):
            pts = [(s * 0.12, 0.38, 0.05), (s * 0.24, 0.36, -0.06), (s * 0.2, 0.4, -0.18), (s * 0.32, 0.32, -0.24)]
            curve_tube('const', pts, radius=0.004, mat=glowm('#ffe7a8', 4.0), parent=root)
            for p in pts: sphere('cs', p, (0.014, 0.014, 0.014), mat=glowm('#fff3c8', 8.0), parent=root)

def weapon(tier, root):
    if tier == 'common':
        w = wood()
        pts = [(0, 0, -0.45), (0.02, 0, -0.1), (-0.015, 0, 0.2), (0.01, 0, 0.42)]
        curve_tube('twig', pts, radius=0.025, mat=w, parent=root)
        curve_tube('fork', [(0.0, 0, 0.3), (0.06, 0, 0.4), (0.09, 0, 0.47)], radius=0.012, mat=w, parent=root)
        rib = fabric('ribbon', '#ff9fbf', rough=0.7)
        torus('tie', (0.005, 0, 0.1), 0.032, 0.012, mat=rib, parent=root, rot=(math.pi / 2, 0, 0))
        for s in (-1, 1): cyl('rb', (s * 0.03, -0.02, 0.03), 0.02, 0.12, mat=rib, verts=8, rot=(0, s * 0.4, 0), parent=root, scale=(1, 0.3, 1))
        star_mesh('tip', (0.01, 0, 0.5), r=0.06, depth=0.02, mat=fabric('feltstar', '#f3d27a', rough=0.9), parent=root)
    elif tier == 'rare':
        cyl('shaft', (0, 0, -0.05), 0.022, 0.8, mat=silver(), verts=16, parent=root)
        for z in (-0.4, 0.15): torus('ring', (0, 0, z), 0.03, 0.01, mat=silver(), parent=root)
        torus('moon', (0, 0, 0.47), 0.11, 0.025, mat=silver(), parent=root, rot=(math.pi / 2, 0, 0.6))
        star_mesh('tip', (0, -0.005, 0.47), r=0.07, depth=0.025, mat=silver(), parent=root)
        sphere('core', (0, -0.03, 0.47), (0.03, 0.02, 0.03), mat=gem('#9fc8ff'), parent=root)
    else:
        cyl('shaft', (0, 0, -0.1), 0.026, 0.9, mat=gold(), verts=16, parent=root)
        for k in range(12):
            z = -0.5 + k * 0.07
            sphere('spiral', (math.cos(k * 1.1) * 0.035, math.sin(k * 1.1) * 0.035, z), (0.012, 0.012, 0.012), mat=glowm('#ffe7a8', 3.0), parent=root)
        # star head inside a ring, floating core
        torus('halo', (0, 0, 0.55), 0.17, 0.014, mat=gold(), parent=root, rot=(math.pi / 2, 0, 0))
        for i in range(8):
            a = i / 8 * math.tau
            cyl('ray', (math.cos(a) * 0.21, 0, 0.55 + math.sin(a) * 0.21), 0.012, 0.06, mat=gold(), r2=0.0, rot=(0, -a + math.pi / 2, 0), verts=8, parent=root)
        star_mesh('star', (0, 0, 0.55), r=0.11, depth=0.04, mat=gem('#ffd36b'), parent=root)
        sphere('core', (0, -0.03, 0.55), (0.04, 0.03, 0.04), mat=glowm('#fff6d8', 10.0), parent=root)
        torus('orbit', (0, 0, 0.55), 0.28, 0.003, mat=glowm('#ffe7a8', 3.0), parent=root, rot=(1.1, 0.3, 0))
        for i in range(3):
            a = i / 3 * math.tau
            sphere('mote', (math.cos(a) * 0.28, math.sin(a) * 0.28 * math.cos(1.1), 0.55 + math.sin(a) * 0.25), (0.02, 0.02, 0.02), mat=glowm('#fff3c8', 8.0), parent=root)

def paws(tier, root):
    for s in (-1, 1):
        r = empty('paw', (s * 0.2, 0, 0), parent=root)
        if tier == 'common':
            knit = bpy.data.materials.get('knit') or fabric('knit', '#e9a8b8', '#ffe0ea', 0.95)
            sphere('sock', (0, -0.04, 0.1), (0.15, 0.2, 0.11), mat=knit, parent=r)
            cyl('cuff', (0, 0, 0.24), 0.13, 0.12, mat=fabric('cuffk', '#f6eee2', rough=1.0), verts=32, parent=r, bevel=0.02)
            for k in range(3): torus('rib', (0, 0, 0.2 + k * 0.04), 0.132, 0.008, mat=bpy.data.materials['cuffk'], parent=r)
        elif tier == 'rare':
            sat = fabric('satin', '#b9b0ff', '#ffffff', 0.35)
            sphere('slipper', (0, -0.04, 0.09), (0.15, 0.21, 0.1), mat=sat, parent=r)
            torus('cuff', (0, 0, 0.17), 0.13, 0.025, mat=silver(), parent=r)
            star_mesh('toe', (0, -0.24, 0.12), r=0.035, depth=0.012, mat=silver(), parent=r)
        else:
            sky = bpy.data.materials.get('sky') or fabric('sky', '#1c1650', '#8f7bff', 0.5, 'sky', '#5a49c8', 26.0, 4.0)
            sphere('boot', (0, -0.04, 0.1), (0.15, 0.21, 0.11), mat=sky, parent=r)
            cyl('shin', (0, 0, 0.25), 0.12, 0.16, mat=sky, verts=32, parent=r)
            torus('cuff', (0, 0, 0.33), 0.125, 0.022, mat=gold(), parent=r)
            torus('ankle', (0, 0, 0.17), 0.14, 0.018, mat=gold(), parent=r)
            sphere('ankgem', (0, -0.15, 0.17), (0.03, 0.015, 0.03), mat=gem('#ffd36b'), parent=r)
            for k in range(2):
                cyl('wingl', (s * 0.13, 0.02, 0.27 + k * 0.04), 0.04 - k * 0.01, 0.005, mat=gold(), rot=(0, math.pi / 2 - 0.5, 0), verts=4, parent=r, scale=(1, 2.5, 1))

def charm(tier, root):
    if tier == 'common':
        b = cyl('button', (0, 0, 0), 0.09, 0.03, mat=wood(), verts=32, rot=(math.pi / 2, 0, 0), parent=root, bevel=0.01)
        for i in range(4): cyl('hole', ((i % 2 - 0.5) * 0.05, -0.016, (i // 2 - 0.5) * 0.05), 0.011, 0.01, mat=principled('hole', '#3a2418'), rot=(math.pi / 2, 0, 0), verts=12, parent=root)
        curve_tube('cord', [(0, 0, 0.09), (-0.12, 0.0, 0.3), (0.0, 0, 0.42), (0.12, 0.0, 0.3), (0, 0, 0.09)], radius=0.006, mat=principled('cord', '#c08a5c', rough=0.9), parent=root)
    elif tier == 'rare':
        heart_mesh('locket', (0, 0, 0), size=0.1, depth=0.045, mat=silver(), parent=root, rot=(0, 0, 0))
        star_mesh('lst', (0, -0.03, 0.0), r=0.035, depth=0.01, mat=gem('#9fc8ff'), parent=root)
        curve_tube('chain', [(0, 0, 0.09), (-0.12, 0, 0.3), (0, 0, 0.42), (0.12, 0, 0.3), (0, 0, 0.09)], radius=0.005, mat=silver(), parent=root)
    else:
        heart_mesh('gemheart', (0, 0, 0), size=0.1, depth=0.07, mat=gem('#ff9fd0'), parent=root)
        heart_mesh('frame', (0, 0.012, 0), size=0.118, depth=0.04, mat=gold(), parent=root)
        torus('halo', (0, 0.02, 0.02), 0.16, 0.004, mat=glowm('#ffd6ef', 5.0), parent=root, rot=(math.pi / 2, 0, 0))
        for i in range(5):
            a = math.pi / 2 + (i - 2) * 0.45
            leaf_ = sphere('leaf', (math.cos(a) * 0.15, 0.01, 0.1 + math.sin(a) * 0.08), (0.025, 0.008, 0.05), mat=gold(), parent=root)
            leaf_.rotation_euler = (0, a - math.pi / 2, 0)
        cyl('drop', (0, 0, -0.14), 0.025, 0.06, mat=gem('#c7adff'), r2=0.0, rot=(math.pi, 0, 0), verts=4, parent=root)

# ---------------------------------------------------------------- sheet
def pedestal(x, col):
    m = principled('ped' + col, col, rough=0.5, coat=0.3)
    cyl('ped', (x, 0, 0.12), 0.42, 0.24, mat=m, verts=64, bevel=0.03)
    torus('pedrim', (x, 0, 0.24), 0.42, 0.012, mat=gold())

if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    tier, out = argv[0], argv[1]; fast = '--fast' in argv
    reset(samples=16 if fast else 96, res=600 if fast else 1400)
    bpy.context.scene.render.resolution_y = int(bpy.context.scene.render.resolution_x * 0.5)
    studio()
    pc = {'common': '#e9dfd2', 'rare': '#d6d2f2', 'legendary': '#2e2a55'}[tier]
    xs = [-2.0, -1.0, 0.0, 1.0, 2.0]
    for x in xs: pedestal(x, pc)
    hat(tier, empty('hat', (xs[0], 0, 0.26)))
    form = principled('form', '#f4ece4', rough=0.8, sheen=0.5)
    sphere('form', (xs[1], 0.0, 0.58), (0.34, 0.36, 0.34), mat=form)
    sphere('formneck', (xs[1], -0.05, 0.86), (0.16, 0.16, 0.12), mat=form)
    chest(tier, empty('chest', (xs[1], 0, 0.66)))
    weapon(tier, empty('weapon', (xs[2], 0, 0.82), rot=(0, 0.2, 0)))
    pw = empty('paws', (xs[3], 0, 0.24)); pw.scale = (1.25, 1.25, 1.25); paws(tier, pw)
    ch = empty('charm', (xs[4], 0, 0.62), rot=(0.1, 0, 0)); ch.scale = (1.8, 1.8, 1.8); charm(tier, ch)
    if tier == 'legendary':
        w = bpy.context.scene.world.node_tree.nodes['Background']; w.inputs[1].default_value = 0.25
    cam = camera(0, 6.6, 0.45, tgt=(0, 0, 0.62), lens=50)
    bpy.context.scene.render.resolution_y = int(bpy.context.scene.render.resolution_x * 0.45)
    render(out)
    print('rendered', tier, flush=True)
