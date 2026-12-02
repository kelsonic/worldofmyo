# Import the Hunyuan3D shape, normalize it, and render a clay or furred look.
# Usage: python3 ai_myo.py <glb> <out_dir> <mode: clay|fur> [shots...] [--fast]
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(__file__))
from myo_common import *

def import_shape(path, height=2.1):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o not in before]
    o = join(objs, 'myo_ai') if len(objs) > 1 else objs[0]
    o.parent = None
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # glTF is Y-up; the importer converts to Z-up. Model faces +Y after import (glTF +Z forward) -> turn to face -Y.
    me = o.data
    vs = [v.co for v in me.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    s = height / (mx.z - mn.z)
    c = (mn + mx) / 2
    M = Matrix.Scale(s, 4) @ Matrix.Translation((-c.x, -c.y, -mn.z))
    me.transform(M)
    me.update()
    for pl in me.polygons: pl.use_smooth = True
    return o

def decimate(o, ratio):
    m = o.modifiers.new('dec', 'DECIMATE'); m.ratio = ratio; apply_mods(o); return o

if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    glb, out, mode = argv[0], argv[1], argv[2]; shots = [a for a in argv[3:] if not a.startswith('--')] or ['front']
    fast = '--fast' in argv; rot = 0.0
    for a in argv:
        if a.startswith('--rot='): rot = float(a[6:])
    reset(samples=16 if fast else 64, res=500 if fast else 1000)
    studio()
    o = import_shape(glb)
    o.rotation_euler = (0, 0, math.radians(rot)); apply_mods(o)
    bpy.ops.object.transform_apply(rotation=True)
    decimate(o, 0.12)
    print('faces', len(o.data.polygons), 'dims', tuple(round(d, 2) for d in o.dimensions), flush=True)
    if mode == 'clay':
        setmat(o, principled('clay', '#e9e2ef', rough=0.6))
    os.makedirs(out, exist_ok=True)
    views = {'front': (0, 6.4, 0.4), 'q34': (35, 6.4, 0.5), 'side': (90, 6.6, 0.35), 'back': (180, 6.6, 0.6), 'face': (10, 3.2, 0.3)}
    for sname in shots:
        yaw, dist, h = views[sname]
        tgt = (0, -0.2, 1.45) if sname == 'face' else (0, 0, 1.0)
        camera(yaw, dist, h, tgt=tgt, lens=60 if sname != 'face' else 70)
        render(os.path.join(out, f'ai_{mode}_{sname}.png'))
        print('rendered', sname, flush=True)
