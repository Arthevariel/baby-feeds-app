"""Baby Feeds artwork: a soft 3D baby bottle, rendered with Cycles.
   python3 bottle.py icon  -> icon_fg.png  (1024², transparent, centred for an adaptive icon)
   python3 bottle.py hero  -> hero.png     (1000², transparent, tilted bottle + moon + stars)
"""
import bpy, bmesh, math, sys
from mathutils import Vector

MODE = sys.argv[-1] if sys.argv[-1] in ('icon', 'hero') else 'icon'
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

milk = lathe('Milk', [(0.0, -0.78), (0.37, -0.78), (0.46, -0.71), (0.48, -0.55), (0.455, -0.05),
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

# ── extras for the hero picture ───────────────────────────────────────────
if MODE == 'hero':
    root.rotation_euler = (0, math.radians(-9), math.radians(-20))
    root.location = (0.05, 0, 0)
    star = material('Star', '#eea04e', rough=0.3, emission='#f2a650', emission_strength=0.35)
    for (x, z, s) in ((-0.95, 1.35, 0.075), (-1.15, 0.45, 0.05), (0.95, 1.6, 0.06), (1.05, 0.55, 0.045)):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=s, subdivisions=1, location=(x, 0.3, z))
        st = bpy.context.object; st.data.materials.append(star); st.rotation_euler = (0.4, 0.6, 0.2)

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
target = Vector((0, 0, 0.47 if MODE == 'icon' else 0.55))
cam.location = Vector((0.0, -11.9, 2.5)) if MODE == 'icon' else Vector((0.0, -11.2, 2.2))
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
scene.render.filepath = f'/home/claude/art/{"icon_fg" if MODE == "icon" else "hero"}.png'
bpy.ops.render.render(write_still=True)
print('saved', scene.render.filepath)
