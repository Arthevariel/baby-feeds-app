"""Baby Feeds artwork: a soft 3D baby bottle, rendered with Cycles.
   python3 bottle.py icon  -> icon_fg.png  (1024², transparent, centred for an adaptive icon)
   python3 bottle.py hero  -> hero.png     (tilted bottle + stars, daytime header)
   python3 bottle.py night -> hero-night.png (bottle + crescent moon, night header)
   python3 bottle.py empty -> empty.png    (bottle lying down, "nothing logged yet")
   python3 bottle.py scale -> scale.png    (baby scale, Weight tab header)
"""
import bpy, bmesh, math, sys
from mathutils import Vector

MODES = ('icon', 'hero', 'night', 'empty', 'scale', 'fill')
import os
FILL = float(os.environ.get('FILL', '0.55'))
MODE = sys.argv[-1] if sys.argv[-1] in MODES else 'icon'
try:
    bpy.ops.preferences.addon_enable(module='cycles')
except Exception:
    pass
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def hex_rgb(h, a=1.0):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]  # sRGB -> linear
    return (*lin, a)


def material(name, color, rough=0.35, transmission=0.0, sss=0.0, coat=0.0, emission=None, emission_strength=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = hex_rgb(color)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Transmission Weight'].default_value = transmission
    p.inputs['Subsurface Weight'].default_value = sss
    p.inputs['Subsurface Radius'].default_value = (0.3, 0.15, 0.1)
    p.inputs['Coat Weight'].default_value = coat
    if emission:
        p.inputs['Emission Color'].default_value = hex_rgb(emission)
        p.inputs['Emission Strength'].default_value = emission_strength
    return m


def smooth(obj, bevel=None, subsurf=1):
    if bevel:
        b = obj.modifiers.new('bevel', 'BEVEL'); b.width = bevel; b.segments = 5; b.limit_method = 'ANGLE'
    if subsurf:
        s = obj.modifiers.new('sub', 'SUBSURF'); s.levels = subsurf; s.render_levels = subsurf
    for poly in obj.data.polygons:
        poly.use_smooth = True


def lathe(name, profile, steps=96):
    """Revolve (r, z) points around the Z axis."""
    mesh = bpy.data.meshes.new(name); bm = bmesh.new()
    rings = []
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
    obj = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(obj)
    return obj


ACCENT, ACCENT_DARK, PEACH, MILK, PLASTIC = '#d9713c', '#b85a2b', '#e48a52', '#f3d6b6', '#fffdf8'

# ── bottle ────────────────────────────────────────────────────────────────
root = bpy.data.objects.new('Bottle', None); bpy.context.collection.objects.link(root)

body = lathe('Body', [(0.0, -0.82), (0.40, -0.82), (0.50, -0.74), (0.52, -0.55), (0.49, -0.05),
                      (0.52, 0.45), (0.50, 0.86), (0.46, 0.90), (0.0, 0.90)])
body.data.materials.append(material('Plastic', PLASTIC, rough=0.06, transmission=0.88, coat=0.6))
smooth(body, subsurf=2)

MILK_WALL = [(0.37, -0.78), (0.46, -0.71), (0.48, -0.55), (0.455, -0.05), (0.465, 0.12), (0.49, 0.45), (0.475, 0.66)]
def milk_profile(f):
    top = -0.74 + f * (0.66 + 0.74)
    pts = [(0.0, -0.78)]
    for i, (r, z) in enumerate(MILK_WALL):
        if z < top: pts.append((r, z))
        else:
            r0, z0 = MILK_WALL[i - 1] if i else (0.0, -0.78)
            pts.append((r0 + (r - r0) * (top - z0) / (z - z0), top)); break
    else:
        pts.append((MILK_WALL[-1][0], top))
    pts.append((0.0, top))
    return pts
milk = lathe('Milk', milk_profile(FILL) if MODE == 'fill' else [(0.0, -0.78), (0.37, -0.78), (0.46, -0.71), (0.48, -0.55), (0.455, -0.05),
                      (0.465, 0.12), (0.0, 0.12)])
milk.data.materials.append(material('Milk', MILK, rough=0.3, sss=0.35))
smooth(milk, subsurf=2)

collar = lathe('Collar', [(0.0, 0.84), (0.53, 0.84), (0.56, 0.88), (0.56, 1.10), (0.53, 1.14), (0.0, 1.14)])
collar.data.materials.append(material('Collar', ACCENT, rough=0.3, coat=0.4))
smooth(collar, subsurf=2)
# grip ridges on the collar
for k in range(28):
    a = 2 * math.pi * k / 28
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.565 * math.cos(a), 0.565 * math.sin(a), 0.99))
    r = bpy.context.object; r.scale = (0.018, 0.035, 0.11); r.rotation_euler = (0, 0, a)
    r.data.materials.append(bpy.data.materials['Collar']); r.parent = root
    smooth(r, bevel=0.3, subsurf=1)

teat = lathe('Teat', [(0.0, 1.10), (0.47, 1.10), (0.47, 1.17), (0.40, 1.21), (0.29, 1.27), (0.21, 1.40),
                      (0.15, 1.55), (0.155, 1.66), (0.12, 1.75), (0.06, 1.795), (0.0, 1.80)])
teat.data.materials.append(material('Teat', PEACH, rough=0.35, sss=0.25))
smooth(teat, subsurf=2)

# measuring marks + a little heart on the front (front faces -Y)
mark_mat = material('Marks', ACCENT, rough=0.4)
for z, w in ((-0.45, 0.16), (-0.25, 0.10), (-0.05, 0.16), (0.15, 0.10), (0.35, 0.16), (0.55, 0.10)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.20 - w / 2 + 0.08, -0.515, z))
    m = bpy.context.object; m.scale = (w, 0.02, 0.028); m.data.materials.append(mark_mat); m.parent = root
    smooth(m, bevel=0.4, subsurf=1)
# heart = two spheres + a rotated cube, merged visually
heart_mat = material('Heart', ACCENT, rough=0.3, coat=0.3)
for dx in (-0.045, 0.045):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=(-0.22 + dx, -0.525, 0.33))
    h = bpy.context.object; h.scale = (1, 0.35, 1); h.data.materials.append(heart_mat); h.parent = root; smooth(h, subsurf=0)
bpy.ops.mesh.primitive_cube_add(size=0.1, location=(-0.22, -0.525, 0.285), rotation=(0, math.radians(45), 0))
h = bpy.context.object; h.scale = (1, 0.35, 1); h.data.materials.append(heart_mat); h.parent = root; smooth(h, bevel=0.2, subsurf=1)

for o in (body, milk, collar, teat):
    o.parent = root

def crescent(name, R=0.5, r=0.42, d=0.26, depth=0.16, n=90):
    """Flat crescent in the XZ plane (facing -Y), opening to the right, thick and rounded."""
    x = (R * R - r * r + d * d) / (2 * d); zt = math.sqrt(R * R - x * x)
    ao = math.atan2(zt, x)                 # outer circle: top intersection angle
    ai = math.atan2(zt, x - d)             # inner circle: top intersection angle
    outer = [(R * math.cos(ao + (2 * math.pi - 2 * ao) * t / n), R * math.sin(ao + (2 * math.pi - 2 * ao) * t / n)) for t in range(n + 1)]
    inner = [(d + r * math.cos(-ai + (2 * ai - 2 * math.pi) * t / n), r * math.sin(-ai + (2 * ai - 2 * math.pi) * t / n)) for t in range(1, n)]
    poly = outer + inner
    mesh = bpy.data.meshes.new(name); bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((px, 0, pz)) for px, pz in poly])
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]:
        v.co.y += depth
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, -depth / 2, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh); bm.free()
    o = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(o)
    smooth(o, bevel=0.04, subsurf=0)
    return o


def text(body, loc, size, mat, rot=(math.radians(90), 0, 0), extrude=0.03):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    t = bpy.context.object; t.data.body = body; t.data.size = size; t.data.extrude = extrude
    t.data.bevel_depth = 0.008; t.data.align_x = 'CENTER'; t.data.align_y = 'CENTER'
    t.data.materials.append(mat)
    return t


star = material('Star', '#eea04e', rough=0.3, emission='#f2a650', emission_strength=0.35)
def stars(spots):
    for (x, z, s) in spots:
        bpy.ops.mesh.primitive_ico_sphere_add(radius=s, subdivisions=1, location=(x, 0.3, z))
        st = bpy.context.object; st.data.materials.append(star); st.rotation_euler = (0.4, 0.6, 0.2)

# ── extras per picture ────────────────────────────────────────────────────
if MODE == 'night':
    root.rotation_euler = (0, math.radians(8), math.radians(-18))
    root.location = (0.35, 0, -0.05)
    moon = crescent('Moon')
    moon.data.materials.append(material('Moon', '#f0b04e', rough=0.35, coat=0.4, emission='#f3b457', emission_strength=0.25))
    moon.location = (-0.78, 0.35, 1.3); moon.rotation_euler = (0, math.radians(-30), 0)
    stars(((-1.15, 0.55, 0.05), (0.9, 1.75, 0.055), (1.1, 0.75, 0.04), (-0.35, 1.95, 0.035)))
if MODE == 'empty':
    root.rotation_euler = (0, math.radians(-84), math.radians(-14))
    root.location = (0.0, 0, -0.3)
    zmat = material('Z', ACCENT, rough=0.35, coat=0.3)
    text('z', (0.75, 0.0, 0.55), 0.38, zmat); text('z', (1.05, 0.0, 0.95), 0.28, zmat); text('z', (1.25, 0.0, 1.25), 0.2, zmat)
if MODE == 'scale':
    for o in list(root.children_recursive) + [root]:
        bpy.data.objects.remove(o, do_unlink=True)
    cream = material('Cream', '#fffaf3', rough=0.35, coat=0.5)
    tray_m = material('Tray', '#f0b48a', rough=0.3, coat=0.5, sss=0.1)
    # base: soft rounded block
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.0))
    base = bpy.context.object; base.scale = (1.9, 1.15, 0.42); base.data.materials.append(cream)
    smooth(base, bevel=0.35, subsurf=2)
    # display window + digits on the front face
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.585, 0.0))
    disp = bpy.context.object; disp.scale = (0.78, 0.04, 0.22)
    disp.data.materials.append(material('Display', '#3b2f28', rough=0.15, coat=0.8)); smooth(disp, bevel=0.4, subsurf=1)
    digits = text('5.2', (0, -0.62, 0.0), 0.2, material('Digits', '#ffb36b', rough=0.5, emission='#ff9a4a', emission_strength=3.0), extrude=0.005)
    # little feet
    for x in (-0.75, 0.75):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.08, location=(x, -0.3, -0.24))
        ft = bpy.context.object; ft.data.materials.append(material('Foot', ACCENT_DARK, rough=0.4)); smooth(ft, bevel=0.3, subsurf=1)
    # curved tray (a shallow dish, stretched into an oval)
    tray = lathe('Tray', [(0.0, 0.27), (0.55, 0.30), (0.78, 0.38), (0.9, 0.52), (0.93, 0.6), (0.9, 0.62),
                          (0.84, 0.55), (0.74, 0.44), (0.55, 0.36), (0.0, 0.33)])
    tray.scale = (1.25, 0.72, 1); tray.data.materials.append(tray_m); smooth(tray, subsurf=2)
    # stem between base and tray
    bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=0.12, location=(0, 0, 0.24))
    stem = bpy.context.object; stem.data.materials.append(cream); smooth(stem, bevel=0.3, subsurf=1)
    # heart on the tray rim
    hm = material('Heart2', ACCENT, rough=0.3, coat=0.3)
    for dx in (-0.045, 0.045):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.06, location=(0.62 + dx, -0.62, 0.53))
        h = bpy.context.object; h.scale = (1, 0.35, 1); h.data.materials.append(hm); smooth(h, subsurf=0)
    bpy.ops.mesh.primitive_cube_add(size=0.1, location=(0.62, -0.62, 0.485), rotation=(0, math.radians(45), 0))
    h = bpy.context.object; h.scale = (1, 0.35, 1); h.data.materials.append(hm); smooth(h, bevel=0.2, subsurf=1)
if MODE in ('hero', 'fill'):
    root.rotation_euler = (0, math.radians(-9), math.radians(-20))
    root.location = (0.05, 0, 0)
    if MODE == 'hero': stars(((-0.95, 1.35, 0.075), (-1.15, 0.45, 0.05), (0.95, 1.6, 0.06), (1.05, 0.55, 0.045)))

# soft contact shadow on an invisible floor
# (no floor: a shadow catcher shows as a grey patch on light backgrounds)

# ── light & camera ────────────────────────────────────────────────────────
def area(name, loc, energy, size, color='#ffffff'):
    bpy.ops.object.light_add(type='AREA', location=loc)
    l = bpy.context.object; l.name = name; l.data.energy = energy; l.data.size = size; l.data.color = hex_rgb(color)[:3]
    l.rotation_euler = (Vector((0, 0, 0.4)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

area('Key', (-2.6, -3.2, 3.6), 650, 3.0, '#fff1e2')
area('Fill', (3.2, -2.4, 1.2), 180, 3.0, '#ffe7d6')
area('Rim', (1.2, 3.0, 2.6), 420, 2.0, '#ffffff')

world = bpy.data.worlds.new('World'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = hex_rgb('#fff4e8')
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.55

cam_data = bpy.data.cameras.new('Cam'); cam = bpy.data.objects.new('Cam', cam_data); bpy.context.collection.objects.link(cam)
scene.camera = cam
cam_data.lens = 85
CAM = {'icon': ((0, -11.9, 2.5), 0.47), 'hero': ((0, -11.2, 2.2), 0.55), 'night': ((0, -11.6, 2.2), 0.7),
       'empty': ((0, -11.6, 3.2), 0.3), 'scale': ((0, -7.6, 3.4), 0.18), 'fill': ((0, -9.0, 2.0), 0.5)}
loc, tz = CAM[MODE]
target = Vector((0, 0, tz)); cam.location = Vector(loc)
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()

# ── render ────────────────────────────────────────────────────────────────
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.view_settings.view_transform = 'Standard'
scene.render.resolution_x = scene.render.resolution_y = 512 if MODE == 'icon' else 480
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.filepath = '/home/claude/art/' + ({'icon': 'icon_fg', 'hero': 'hero', 'night': 'hero-night', 'empty': 'empty', 'scale': 'scale'}.get(MODE) or 'fill-%d' % round(FILL * 100)) + '.png'
bpy.ops.render.render(write_still=True)
print('saved', scene.render.filepath)
