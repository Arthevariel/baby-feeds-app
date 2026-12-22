"""Baby Feeds mascot: a soft little lamb (original character), same look as the other icons.
   python3 lamb.py sleep|bottle|happy|all  ->  /home/claude/art/icons/lamb-<pose>.png
"""
import bpy, math, sys, os, random
from mathutils import Vector
sys.argv = sys.argv[:1] + ['none']           # keep icons.py from rendering on import
sys.path.insert(0, '/home/claude/art')
from icons import material, smooth, lathe, cube, area, hex_rgb, ACCENT, PEACH, CREAM, BLUE, GOLD

POSES = ('sleep', 'bottle', 'happy')
OUT = '/home/claude/art/icons'


def sphere(loc, r, mat, scale=(1, 1, 1), parent=None, seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg // 2)
    o = bpy.context.object; o.scale = scale; o.data.materials.append(mat); smooth(o, subsurf=0)
    if parent: o.parent = parent
    return o


def lamb(pose):
    root = bpy.data.objects.new('Lamb', None); bpy.context.collection.objects.link(root)
    wool = material('Wool', '#f4ece2', rough=0.8, sss=0.3)
    face = material('Face', '#f2d6bf', rough=0.5, sss=0.3)
    dark = material('Dark', '#4a3a33', rough=0.35, coat=0.4)
    pink = material('Pink', '#f3b2a0', rough=0.5, sss=0.2)
    hoof = material('Hoof', '#9c7f6c', rough=0.45)
    rnd = random.Random(7)
    lying = pose == 'sleep'
    by = 0.0; bz = 0.55 if not lying else 0.42
    # fluffy body: a core plus lots of wool puffs on its surface
    sphere((0, by, bz), 0.62, wool, scale=(1.15, 0.9, 0.85), parent=root)
    for i in range(70):
        u = rnd.uniform(0, 2 * math.pi); v = rnd.uniform(-0.75, 1.0)
        x = 1.15 * 0.62 * math.cos(u) * math.sqrt(1 - v * v * 0.7); y = 0.9 * 0.62 * math.sin(u) * math.sqrt(1 - v * v * 0.7); z = 0.85 * 0.62 * v
        sphere((x, by + y, bz + z), rnd.uniform(0.13, 0.19), wool, parent=root, seg=20)
    # legs (hidden when lying)
    if not lying:
        for x in (-0.38, 0.38):
            for y in (-0.22, 0.25):
                leg = lathe('Leg', [(0, -0.02), (0.1, -0.02), (0.11, 0.05), (0.09, 0.35), (0, 0.36)]); leg.location = (x, y, 0)
                leg.data.materials.append(face); smooth(leg, subsurf=1); leg.parent = root
                sphere((x, y - 0.01, 0.02), 0.1, hoof, scale=(1, 1, 0.55), parent=root, seg=20)
    # head
    hx, hz = (-0.82, bz + 0.45) if not lying else (-0.86, bz + 0.18)
    head = bpy.data.objects.new('Head', None); bpy.context.collection.objects.link(head); head.parent = root
    head.location = (hx, 0.0, hz); head.scale = (1.3, 1.3, 1.3)
    if lying: head.rotation_euler = (0, math.radians(6), math.radians(4))
    sphere((0, 0, 0), 0.36, face, scale=(0.95, 0.85, 1.05), parent=head)
    for (x, z, r) in ((0.05, 0.3, 0.16), (-0.1, 0.28, 0.13), (0.18, 0.26, 0.13), (0.02, 0.4, 0.12)):  # wool tuft
        sphere((x, 0.02, z), r, wool, parent=head, seg=20)
    for side in (-1, 1):  # ears
        ear = sphere((0.02, side * 0.36, 0.06), 0.16, face, scale=(0.55, 1.25, 0.32), parent=head)
        ear.rotation_euler = (side * math.radians(25), 0, 0)
        inner = sphere((0.0, side * 0.38, 0.065), 0.1, pink, scale=(0.4, 1.2, 0.2), parent=head)
        inner.rotation_euler = (side * math.radians(25), 0, 0)
    # eyes: open, or closed (thin arcs) when sleeping
    for side in (-1, 1):
        if lying:
            e = sphere((-0.3, side * 0.13, 0.05), 0.075, dark, scale=(0.3, 1.25, 0.2), parent=head)
        else:
            sphere((-0.27, side * 0.13, 0.07), 0.065, dark, scale=(0.7, 1, 1.1), parent=head)
            sphere((-0.315, side * 0.13 - 0.02, 0.1), 0.018, material('Shine%d' % side, '#ffffff', rough=0.1, emission='#ffffff', es=1.0), parent=head, seg=12)
        sphere((-0.24, side * 0.2, -0.06), 0.05, pink, scale=(0.5, 1, 0.7), parent=head, seg=16)  # cheeks
    sphere((-0.33, 0, -0.07), 0.04, dark, scale=(0.7, 1.2, 0.7), parent=head, seg=16)  # nose
    # tail
    sphere((0.72, by, bz + 0.18), 0.14, wool, parent=root, seg=20)

    if pose == 'sleep':
        zm = material('Z', BLUE, rough=0.35, coat=0.3)
        for i, (x, z, s) in enumerate(((0.1, 1.35, 0.24), (0.4, 1.6, 0.19), (0.65, 1.8, 0.15))):
            bpy.ops.object.text_add(location=(x, -0.3, z), rotation=(math.radians(90), 0, math.radians(-8)))
            t = bpy.context.object; t.data.body = 'z'; t.data.size = s; t.data.extrude = 0.03; t.data.bevel_depth = 0.008
            t.data.align_x = 'CENTER'; t.data.materials.append(zm)
        root.rotation_euler = (0, 0, math.radians(58))
    elif pose == 'bottle':
        # a little bottle standing in front of the lamb, which looks at it
        glass = material('Glass', '#fffdf8', rough=0.06, transmission=0.85, coat=0.6)
        milk = material('Milk', '#f3d6b6', rough=0.3, sss=0.35)
        b = bpy.data.objects.new('Bottle', None); bpy.context.collection.objects.link(b)
        b.parent = root; b.location = (-1.05, 0.62, 0.0); b.scale = (0.45, 0.45, 0.45); b.rotation_euler = (0, 0, 0)
        for name, prof, mat in (('Body', [(0, 0), (0.42, 0), (0.5, 0.08), (0.5, 1.5), (0.46, 1.55), (0, 1.55)], glass),
                                ('Milk', [(0, 0.05), (0.4, 0.05), (0.46, 0.12), (0.46, 1.0), (0, 1.0)], milk),
                                ('Collar', [(0, 1.5), (0.53, 1.5), (0.55, 1.55), (0.55, 1.78), (0, 1.78)], material('Collar', ACCENT, rough=0.3, coat=0.4)),
                                ('Teat', [(0, 1.76), (0.44, 1.76), (0.36, 1.86), (0.2, 2.0), (0.15, 2.2), (0.1, 2.32), (0, 2.35)], material('Teat', PEACH, rough=0.35, sss=0.25))):
            o = lathe(name, prof); o.data.materials.append(mat); smooth(o, subsurf=2); o.parent = b
        root.rotation_euler = (0, 0, math.radians(48))
    elif pose == 'happy':
        hat = lathe('Hat', [(0, 0), (0.17, 0), (0.0, 0.42)]); hat.data.materials.append(material('Hat', ACCENT, rough=0.3, coat=0.5))
        smooth(hat, subsurf=1); hat.parent = head; hat.location = (0.02, 0.05, 0.38); hat.rotation_euler = (math.radians(12), math.radians(-10), 0)
        for i, (x, z, col) in enumerate(((-1.4, 1.5, BLUE), (0.9, 1.65, GOLD), (-1.3, 0.5, ACCENT), (1.05, 0.9, BLUE), (-0.3, 1.95, ACCENT), (0.4, 2.0, GOLD), (-1.6, 1.0, GOLD))):
            bpy.ops.mesh.primitive_cube_add(size=0.09, location=(x, -0.4, z), rotation=(i, i * 0.7, i * 1.3))
            c = bpy.context.object; c.scale = (1, 0.3, 1.6); c.data.materials.append(material('Conf%d' % i, col, rough=0.3))
        root.rotation_euler = (0, 0, math.radians(55))
    return root


def render(pose):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    lamb(pose)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in scene.objects if o.type in ('MESH', 'FONT', 'CURVE') for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    center = (lo + hi) / 2; size = max((hi - lo).x, (hi - lo).z)
    area('Key', (-3, -4, 4.5), 700, 3.5, '#fff1e2'); area('Fill', (4, -3, 1.5), 220, 3.5, '#ffe7d6'); area('Rim', (1.5, 4, 3), 450, 2.5)
    world = bpy.data.worlds.new('W'); scene.world = world; world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = hex_rgb('#fff4e8')
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
    cd = bpy.data.cameras.new('Cam'); cam = bpy.data.objects.new('Cam', cd); bpy.context.collection.objects.link(cam)
    scene.camera = cam; cd.type = 'ORTHO'; cd.ortho_scale = size * 1.12
    cam.location = center + Vector((0, -12, 2.8)); cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = 48; scene.cycles.use_denoising = True
    scene.render.film_transparent = True; scene.view_settings.view_transform = 'Standard'; scene.view_settings.exposure = -0.6
    scene.render.resolution_x = scene.render.resolution_y = 400
    scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGBA'
    os.makedirs(OUT, exist_ok=True); scene.render.filepath = f'{OUT}/lamb-{pose}.png'
    bpy.ops.render.render(write_still=True); print('saved', scene.render.filepath)


ARG = os.environ.get('POSE', 'all')
for p in (POSES if ARG == 'all' else [ARG]):
    render(p)
