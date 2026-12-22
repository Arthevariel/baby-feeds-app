"""Baby Feeds small 3D icons, same look as bottle.py (soft plastic, warm light), rendered with Cycles.
   python3 icons.py <name>   name: dropper | tablet | capsule | chart | gear | all
   Output: /home/claude/art/icons/<name>.png (transparent, 320 px, auto-framed).
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector

NAMES = ('dropper', 'tablet', 'capsule', 'chart', 'gear')
OUT = '/home/claude/art/icons'
try:
    bpy.ops.preferences.addon_enable(module='cycles')
except Exception:
    pass

ACCENT, ACCENT_DARK, PEACH, CREAM, BLUE, GOLD = '#d9713c', '#b85a2b', '#e48a52', '#fffaf3', '#6a8fb5', '#f2b04a'


def hex_rgb(h, a=1.0):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return (*[x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c], a)


def material(name, color, rough=0.35, transmission=0.0, sss=0.0, coat=0.0, emission=None, es=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = hex_rgb(color)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Transmission Weight'].default_value = transmission
    p.inputs['Subsurface Weight'].default_value = sss
    p.inputs['Subsurface Radius'].default_value = (0.3, 0.15, 0.1)
    p.inputs['Coat Weight'].default_value = coat
    if emission:
        p.inputs['Emission Color'].default_value = hex_rgb(emission); p.inputs['Emission Strength'].default_value = es
    return m


def smooth(obj, bevel=None, subsurf=1):
    if bevel:
        b = obj.modifiers.new('bevel', 'BEVEL'); b.width = bevel; b.segments = 5; b.limit_method = 'ANGLE'
    if subsurf:
        s = obj.modifiers.new('sub', 'SUBSURF'); s.levels = subsurf; s.render_levels = subsurf
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def lathe(name, profile, steps=72):
    mesh = bpy.data.meshes.new(name); bm = bmesh.new(); rings = []
    for i in range(steps):
        a = 2 * math.pi * i / steps
        rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile])
    for i in range(steps):
        r0, r1 = rings[i], rings[(i + 1) % steps]
        for j in range(len(profile) - 1):
            bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh); bm.free()
    o = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(o)
    return o


def cube(loc, scale, mat, bevel=0.3, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.scale = scale; o.data.materials.append(mat); smooth(o, bevel=bevel, subsurf=1)
    if parent: o.parent = parent
    return o


def build(name):
    root = bpy.data.objects.new('Root', None); bpy.context.collection.objects.link(root)
    if name == 'dropper':
        # amber glass bottle + white collar + peach rubber bulb, and a golden drop beside it
        glass = material('Glass', '#c9772e', rough=0.08, transmission=0.75, coat=0.6)
        liquid = material('Oil', GOLD, rough=0.2, sss=0.3)
        body = lathe('Body', [(0, -0.9), (0.46, -0.9), (0.55, -0.82), (0.56, 0.25), (0.48, 0.42), (0.27, 0.55), (0.25, 0.68), (0, 0.68)])
        body.data.materials.append(glass); smooth(body, subsurf=2); body.parent = root
        oil = lathe('Oil', [(0, -0.85), (0.43, -0.85), (0.51, -0.78), (0.52, 0.1), (0, 0.1)])
        oil.data.materials.append(liquid); smooth(oil, subsurf=2); oil.parent = root
        collar = lathe('Collar', [(0, 0.6), (0.31, 0.6), (0.33, 0.64), (0.33, 0.9), (0.30, 0.94), (0, 0.94)])
        collar.data.materials.append(material('Collar', CREAM, rough=0.3, coat=0.5)); smooth(collar, subsurf=2); collar.parent = root
        bulb = lathe('Bulb', [(0, 0.92), (0.22, 0.92), (0.24, 1.0), (0.2, 1.18), (0.23, 1.38), (0.2, 1.55), (0.1, 1.62), (0, 1.63)])
        bulb.data.materials.append(material('Bulb', PEACH, rough=0.4, sss=0.25)); smooth(bulb, subsurf=2); bulb.parent = root
        # label band
        band = lathe('Label', [(0.565, -0.45), (0.575, -0.45), (0.575, -0.05), (0.565, -0.05)])
        band.data.materials.append(material('Label', '#fff4dc', rough=0.5)); smooth(band, subsurf=0); band.parent = root
        drop = lathe('Drop', [(0, -0.28), (0.12, -0.25), (0.2, -0.14), (0.21, -0.02), (0.16, 0.1), (0.07, 0.24), (0, 0.34)])
        drop.data.materials.append(material('Drop', GOLD, rough=0.15, coat=0.8, emission='#f6b850', es=0.15)); smooth(drop, subsurf=2)
        drop.location = (0.92, -0.2, -0.45)
        root.rotation_euler = (0, math.radians(-6), math.radians(-18))
    elif name == 'tablet':
        white = material('Tablet', '#f4ece2', rough=0.5, sss=0.1)
        def tablet(loc, rot):
            t = lathe('Tab', [(0, -0.16), (0.62, -0.16), (0.7, -0.1), (0.72, 0), (0.7, 0.1), (0.62, 0.16), (0, 0.19)])
            t.data.materials.append(white); smooth(t, subsurf=2); t.location = loc; t.rotation_euler = rot
            # score line across the top
            g = cube((0, 0, 0.185), (1.3, 0.07, 0.06), material('Score', '#cdbfae', rough=0.6), bevel=0.4)
            g.parent = t
            return t
        tablet((0, 0, 0), (math.radians(48), 0, math.radians(-20)))
        tablet((1.0, 0.5, -0.4), (math.radians(70), math.radians(28), math.radians(15))).scale = (0.85, 0.85, 0.85)
    elif name == 'capsule':
        a = material('CapA', ACCENT, rough=0.25, coat=0.7)
        b = material('CapB', CREAM, rough=0.3, coat=0.6)
        def half(z0, z1, cap_top, mat):
            pts = []
            r = 0.34
            if cap_top:
                pts = [(0, z0), (r, z0)] + [(r * math.cos(t), z1 + r * math.sin(t)) for t in [i * math.pi / 2 / 10 for i in range(11)]]
            else:
                pts = [(r * math.cos(t), z0 - r * math.sin(t)) for t in [i * math.pi / 2 / 10 for i in range(10, -1, -1)]] + [(r, z1), (0, z1)]
            o = lathe('Half', pts); o.data.materials.append(mat); smooth(o, subsurf=2); o.parent = root
        half(-0.02, 0.55, True, a)
        half(-0.55, 0.02, False, b)
        root.rotation_euler = (math.radians(15), math.radians(-48), 0)
    elif name == 'chart':
        plate = cube((0, 0, -0.08), (2.3, 1.0, 0.16), material('Plate', CREAM, rough=0.35, coat=0.5), bevel=0.25)
        for i, (h, col) in enumerate(((0.75, PEACH), (1.25, BLUE), (1.85, ACCENT))):
            x = -0.72 + i * 0.72
            cube((x, 0, h / 2), (0.5, 0.5, h), material(f'Bar{i}', col, rough=0.3, coat=0.5), bevel=0.25)
        root.rotation_euler = (0, 0, math.radians(-22))
        for o in list(bpy.context.scene.objects):
            if o.type == 'MESH' and o.parent is None: o.parent = root
    elif name == 'gear':
        grey = material('Gear', '#eadfd3', rough=0.32, coat=0.6)
        ring = lathe('Ring', [(0.32, -0.18), (0.84, -0.18), (0.88, -0.12), (0.88, 0.12), (0.84, 0.18), (0.32, 0.18), (0.30, 0.12), (0.30, -0.12), (0.32, -0.18)])
        ring.data.materials.append(grey); smooth(ring, subsurf=1); ring.parent = root
        for k in range(8):
            ang = 2 * math.pi * k / 8
            cube((0.86 * math.cos(ang), 0.86 * math.sin(ang), 0), (0.34, 0.34, 0.34), grey, bevel=0.3, rot=(0, 0, ang), parent=root)
        hub = lathe('Hub', [(0.0, -0.1), (0.22, -0.1), (0.25, -0.05), (0.25, 0.22), (0.21, 0.26), (0, 0.26)])
        hub.data.materials.append(material('Hub', ACCENT, rough=0.3, coat=0.5)); smooth(hub, subsurf=2); hub.parent = root
        root.rotation_euler = (math.radians(58), 0, math.radians(18))
    return root


def area(name, loc, energy, size, color='#ffffff'):
    bpy.ops.object.light_add(type='AREA', location=loc)
    l = bpy.context.object; l.data.energy = energy; l.data.size = size; l.data.color = hex_rgb(color)[:3]
    l.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def render(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    build(name)
    bpy.context.view_layer.update()
    # auto-frame: bounding box of all meshes, seen from the camera direction
    pts = [o.matrix_world @ Vector(c) for o in scene.objects if o.type == 'MESH' for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    center = (lo + hi) / 2; size = max((hi - lo).x, (hi - lo).z, (hi - lo).y * 0.6)
    area('Key', (-3, -4, 4.5), 700, 3.5, '#fff1e2')
    area('Fill', (4, -3, 1.5), 200, 3.5, '#ffe7d6')
    area('Rim', (1.5, 4, 3), 450, 2.5)
    world = bpy.data.worlds.new('W'); scene.world = world; world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = hex_rgb('#fff4e8')
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
    cd = bpy.data.cameras.new('Cam'); cam = bpy.data.objects.new('Cam', cd); bpy.context.collection.objects.link(cam)
    scene.camera = cam; cd.type = 'ORTHO'; cd.ortho_scale = size * 1.18
    cam.location = center + Vector((0, -12, 3.2))
    cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = 48; scene.cycles.use_denoising = True
    scene.render.film_transparent = True; scene.view_settings.view_transform = 'Standard'
    scene.render.resolution_x = scene.render.resolution_y = 320
    scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGBA'
    os.makedirs(OUT, exist_ok=True)
    scene.render.filepath = f'{OUT}/{name}.png'
    bpy.ops.render.render(write_still=True)
    print('saved', scene.render.filepath)


arg = sys.argv[-1]
for n in (NAMES if arg == 'all' else [arg] if arg in NAMES else []):
    render(n)
