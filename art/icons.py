"""Baby Feeds small 3D icons, same look as bottle.py (soft plastic, warm light), rendered with Cycles.
   python3 icons.py <name>   name: dropper | tablet | capsule | chart | gear | report | all
   Output: /home/claude/art/icons/<name>.png (transparent, 320 px, auto-framed); set ART_OUT for another folder.
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector

NAMES = ('dropper', 'tablet', 'capsule', 'chart', 'gear', 'cake', 'tin', 'bell', 'heart', 'link', 'medal', 'jar', 'report')
OUT = os.environ.get('ART_OUT', '/home/claude/art/icons')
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
    elif name == 'cake':
        sponge = material('Sponge', '#eec29a', rough=0.6, sss=0.2)
        cream = material('Cream', '#fffaf3', rough=0.35, coat=0.3, sss=0.15)
        peach = material('Drip', '#e07a45', rough=0.25, coat=0.6)
        plate = lathe('Plate', [(0, -0.06), (1.25, -0.06), (1.32, -0.02), (1.3, 0.02), (0, 0.02)])
        plate.data.materials.append(material('Plate', '#d9c6b2', rough=0.3, coat=0.6)); smooth(plate, subsurf=2); plate.parent = root
        body = lathe('Cake', [(0, 0.02), (0.95, 0.02), (1.0, 0.08), (1.0, 0.72), (0.96, 0.78), (0, 0.78)])
        body.data.materials.append(sponge); smooth(body, subsurf=2); body.parent = root
        top = lathe('Top', [(0, 0.76), (0.98, 0.76), (1.03, 0.72), (1.04, 0.64), (1.02, 0.6), (1.0, 0.6), (1.0, 0.8), (0.9, 0.86), (0, 0.87)])
        top.data.materials.append(peach); smooth(top, subsurf=2); top.parent = root
        for k in range(14):
            a = 2 * math.pi * k / 14
            ln = 0.18 + 0.16 * ((k * 7) % 5) / 4
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, location=(1.015 * math.cos(a), 1.015 * math.sin(a), 0.62 - ln / 2))
            d = bpy.context.object; d.scale = (1, 1, ln / 0.14 * 0.9); d.data.materials.append(peach); smooth(d, subsurf=0); d.parent = root
        for k in range(8):
            a = 2 * math.pi * k / 8 + 0.2
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11, location=(0.72 * math.cos(a), 0.72 * math.sin(a), 0.93))
            c = bpy.context.object; c.scale = (1, 1, 0.8); c.data.materials.append(cream); smooth(c, subsurf=0); c.parent = root
        candle = lathe('Candle', [(0, 0.85), (0.075, 0.85), (0.075, 1.45), (0.06, 1.48), (0, 1.48)])
        candle.data.materials.append(material('Candle', ACCENT, rough=0.3, coat=0.5)); smooth(candle, subsurf=1); candle.parent = root
        for z in (0.98, 1.16, 1.34):
            st = lathe('Stripe', [(0.074, z), (0.08, z), (0.08, z + 0.05), (0.074, z + 0.05)])
            st.data.materials.append(cream); smooth(st, subsurf=0); st.parent = root
        flame = lathe('Flame', [(0, 1.5), (0.05, 1.53), (0.07, 1.6), (0.05, 1.7), (0.02, 1.78), (0, 1.82)])
        flame.data.materials.append(material('Flame', '#ffb347', rough=0.3, emission='#ff9a2e', es=3.0)); smooth(flame, subsurf=2); flame.parent = root
        for i, (x, z, col) in enumerate(((-1.3, 1.5, BLUE), (1.35, 1.35, GOLD), (-1.1, 0.4, ACCENT), (1.25, 0.25, BLUE), (0.6, 1.85, ACCENT), (-0.55, 1.95, GOLD))):
            bpy.ops.mesh.primitive_ico_sphere_add(radius=0.06, subdivisions=1, location=(x, -0.3, z))
            o = bpy.context.object; o.data.materials.append(material('Conf%d' % i, col, rough=0.3, coat=0.4))
        root.rotation_euler = (math.radians(14), 0, 0)
    elif name == 'tin':
        body = lathe('Tin', [(0, -0.9), (0.62, -0.9), (0.68, -0.85), (0.7, -0.75), (0.7, 0.62), (0.68, 0.7), (0, 0.7)])
        body.data.materials.append(material('TinBody', '#f3e9dd', rough=0.3, coat=0.6)); smooth(body, subsurf=2); body.parent = root
        band = lathe('Band', [(0.705, -0.45), (0.72, -0.42), (0.72, 0.18), (0.705, 0.21)])
        band.data.materials.append(material('Band', ACCENT, rough=0.3, coat=0.5)); smooth(band, subsurf=1); band.parent = root
        lid = lathe('Lid', [(0, 0.66), (0.72, 0.66), (0.75, 0.7), (0.75, 0.84), (0.72, 0.88), (0, 0.9)])
        lid.data.materials.append(material('Lid', BLUE, rough=0.3, coat=0.6)); smooth(lid, subsurf=2); lid.parent = root
        # little heart on the band
        hm = material('Heart', CREAM, rough=0.3, coat=0.3)
        for dx in (-0.05, 0.05):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.065, location=(dx, -0.72, -0.1))
            h = bpy.context.object; h.scale = (1, 0.35, 1); h.data.materials.append(hm); smooth(h, subsurf=0); h.parent = root
        bpy.ops.mesh.primitive_cube_add(size=0.11, location=(0, -0.72, -0.15), rotation=(0, math.radians(45), 0))
        h = bpy.context.object; h.scale = (1, 0.35, 1); h.data.materials.append(hm); smooth(h, bevel=0.2, subsurf=1); h.parent = root
        # scoop leaning against the tin
        sc = lathe('Scoop', [(0, -0.12), (0.18, -0.12), (0.22, -0.06), (0.23, 0.08), (0.2, 0.08), (0.19, -0.04), (0.15, -0.08), (0, -0.08)])
        sc.data.materials.append(material('Scoop', CREAM, rough=0.3, coat=0.5)); smooth(sc, subsurf=2)
        sc.location = (0.95, -0.25, -0.75)
        handle = cube((0.95, -0.25, -0.38), (0.07, 0.04, 0.6), material('Handle', CREAM, rough=0.3), bevel=0.4)
        root.rotation_euler = (0, 0, math.radians(-12))
    elif name == 'bell':
        gold = material('Bell', GOLD, rough=0.25, coat=0.7)
        bell = lathe('Bell', [(0, 1.0), (0.12, 0.99), (0.3, 0.9), (0.42, 0.7), (0.47, 0.35), (0.55, 0.05), (0.72, -0.1), (0.74, -0.18), (0.66, -0.2), (0.0, -0.2)])
        bell.data.materials.append(gold); smooth(bell, subsurf=2); bell.parent = root
        knob = lathe('Knob', [(0, 0.95), (0.1, 0.97), (0.12, 1.06), (0.08, 1.14), (0, 1.15)])
        knob.data.materials.append(material('Knob', ACCENT, rough=0.3, coat=0.5)); smooth(knob, subsurf=2); knob.parent = root
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(0, 0, -0.3))
        c = bpy.context.object; c.data.materials.append(material('Clap', ACCENT, rough=0.3, coat=0.5)); smooth(c, subsurf=0); c.parent = root
        root.rotation_euler = (math.radians(8), 0, math.radians(-14))
    elif name == 'heart':
        # metaballs: two round lobes and a tapering chain down to the tip, all melted into one shape
        mb = bpy.data.metaballs.new('HeartMB'); mb.resolution = 0.03; mb.render_resolution = 0.02; mb.threshold = 0.6
        for (x, z, r) in ((-0.34, 0.2, 0.5), (0.34, 0.2, 0.5), (-0.2, -0.12, 0.42), (0.2, -0.12, 0.42),
                          (-0.08, -0.4, 0.3), (0.08, -0.4, 0.3), (0, -0.58, 0.2), (0, -0.7, 0.12)):
            e = mb.elements.new(); e.co = (x, 0, z); e.radius = r; e.stiffness = 2.2
        o = bpy.data.objects.new('Heart', mb); bpy.context.collection.objects.link(o)
        o.scale = (1, 0.62, 1); mb.materials.append(material('Heart', ACCENT, rough=0.25, coat=0.7, sss=0.1))
        bpy.context.view_layer.objects.active = o; o.select_set(True)
        bpy.ops.object.convert(target='MESH')
        h = bpy.context.object; smooth(h, subsurf=1); h.parent = root
        root.rotation_euler = (0, 0, math.radians(-10))
    elif name == 'link':
        def ring(loc, rot, mat):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.48, minor_radius=0.15, location=loc, rotation=rot, major_segments=64, minor_segments=24)
            t = bpy.context.object; t.scale = (1, 0.62, 1); t.data.materials.append(mat); smooth(t, subsurf=1); t.parent = root
        ring((-0.38, 0, 0), (math.radians(90), 0, 0), material('LinkA', BLUE, rough=0.25, coat=0.6))
        ring((0.38, 0, 0), (0, 0, 0), material('LinkB', ACCENT, rough=0.25, coat=0.6))
        root.rotation_euler = (math.radians(20), math.radians(-30), math.radians(-8))
    elif name == 'medal':
        goldm = material('Gold', GOLD, rough=0.22, coat=0.8)
        disc = lathe('Disc', [(0, -0.09), (0.52, -0.09), (0.58, -0.04), (0.58, 0.04), (0.52, 0.09), (0.44, 0.09), (0.42, 0.06), (0, 0.06)])
        disc.data.materials.append(goldm); smooth(disc, subsurf=2); disc.rotation_euler = (math.radians(90), 0, 0); disc.parent = root
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, location=(0, -0.08, 0))
        st = bpy.context.object; st.scale = (1, 0.35, 1); st.data.materials.append(material('Star', ACCENT, rough=0.3, coat=0.5)); smooth(st, subsurf=0); st.parent = root
        for side in (-1, 1):
            cube((side * 0.22, 0.05, 0.75), (0.26, 0.06, 0.75), material('Ribbon%d' % side, BLUE if side < 0 else ACCENT, rough=0.4), bevel=0.15,
                 rot=(0, side * math.radians(-18), 0), parent=root)
        root.rotation_euler = (0, 0, math.radians(-10))
    elif name == 'jar':
        glass = material('JarGlass', '#ffffff', rough=0.03, transmission=0.95, coat=0.7)
        puree = material('Puree', '#ff8a1f', rough=0.4, sss=0.15, emission='#ff7a10', es=0.15)
        jar = lathe('Jar', [(0, -0.75), (0.5, -0.75), (0.58, -0.68), (0.6, -0.5), (0.6, 0.35), (0.55, 0.45), (0.47, 0.5), (0.47, 0.58), (0, 0.58)])
        jar.data.materials.append(glass); smooth(jar, subsurf=2); jar.parent = root
        fill = lathe('Fill', [(0, -0.71), (0.48, -0.71), (0.55, -0.64), (0.565, -0.5), (0.565, 0.22), (0.4, 0.26), (0.2, 0.3), (0, 0.29)])
        fill.data.materials.append(puree); smooth(fill, subsurf=2); fill.parent = root
        lid = lathe('Lid', [(0, 0.54), (0.52, 0.54), (0.55, 0.58), (0.55, 0.78), (0.51, 0.82), (0, 0.84)])
        lid.data.materials.append(material('JarLid', BLUE, rough=0.3, coat=0.6)); smooth(lid, subsurf=2); lid.parent = root
        for k in range(24):  # grip ridges
            a = 2 * math.pi * k / 24
            cube((0.555 * math.cos(a), 0.555 * math.sin(a), 0.68), (0.02, 0.04, 0.16), bpy.data.materials['JarLid'], bevel=0.3, rot=(0, 0, a), parent=root)
        band = lathe('JarLabel', [(0.605, -0.42), (0.615, -0.4), (0.615, 0.08), (0.605, 0.1)])
        band.data.materials.append(material('JarPaper', '#fff4dc', rough=0.6)); smooth(band, subsurf=1); band.parent = root
        # a little heart on the label
        hm = material('JarHeart', ACCENT, rough=0.3, coat=0.3)
        for dx in (-0.045, 0.045):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=(dx, -0.62, -0.13))
            h = bpy.context.object; h.scale = (1, 0.35, 1); h.data.materials.append(hm); smooth(h, subsurf=0); h.parent = root
        bpy.ops.mesh.primitive_cube_add(size=0.1, location=(0, -0.62, -0.175), rotation=(0, math.radians(45), 0))
        h = bpy.context.object; h.scale = (1, 0.35, 1); h.data.materials.append(hm); smooth(h, bevel=0.2, subsurf=1); h.parent = root
        root.rotation_euler = (0, 0, math.radians(-14))
    elif name == 'report':
        # clipboard with a page: a little bar chart, two text lines and an orange clip
        def slab(loc, scale, mat, bevel):
            return cube(loc, scale, mat, bevel=bevel, parent=root)
        slab((0, 0, 0), (1.6, 0.18, 2.05), material('Board', BLUE, rough=0.3, coat=0.6), 0.09)
        slab((0, -0.12, -0.08), (1.32, 0.08, 1.7), material('Page', CREAM, rough=0.45, coat=0.2), 0.04)
        clip = material('Clip', ACCENT, rough=0.28, coat=0.7)
        slab((0, -0.17, 0.92), (0.78, 0.22, 0.3), clip, 0.1)
        slab((0, -0.17, 1.1), (0.34, 0.2, 0.24), clip, 0.1)
        for i, (h, col) in enumerate(((0.3, PEACH), (0.48, GOLD), (0.7, ACCENT))):
            slab((-0.36 + i * 0.36, -0.22, -0.12 + h / 2), (0.24, 0.16, h), material(f'RBar{i}', col, rough=0.3, coat=0.5), 0.05)
        ink = material('Ink', '#cdbfae', rough=0.5)
        slab((0, -0.17, -0.38), (0.98, 0.08, 0.11), ink, 0.04)
        slab((-0.16, -0.17, -0.62), (0.66, 0.08, 0.11), ink, 0.04)
        root.rotation_euler = (math.radians(-6), 0, math.radians(-22))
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
    pts = [o.matrix_world @ Vector(c) for o in scene.objects if o.type in ('MESH', 'CURVE') for c in o.bound_box]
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
    if name == 'cake': scene.view_settings.exposure = -0.7
    scene.render.resolution_x = scene.render.resolution_y = 320
    scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGBA'
    os.makedirs(OUT, exist_ok=True)
    scene.render.filepath = f'{OUT}/{name}.png'
    bpy.ops.render.render(write_still=True)
    print('saved', scene.render.filepath)


arg = sys.argv[-1]
for n in (NAMES if arg == 'all' else [arg] if arg in NAMES else []):
    render(n)
