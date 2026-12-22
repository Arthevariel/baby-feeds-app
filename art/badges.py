"""Baby Feeds badges: a shaped medal per kind of milestone, rim in bronze / silver / gold / diamond.
   python3 badges.py          -> renders frames, puts the 3D objects on them: art/badges/<kind>-<tier>.png
"""
import bpy, math, sys, os
from mathutils import Vector
sys.argv = sys.argv[:1] + ['none']
sys.path.insert(0, '/home/claude/art')
from icons import material, smooth, lathe, area, hex_rgb
from PIL import Image, ImageFilter, ImageChops, ImageEnhance

A = '/home/claude/art/'; OUT = A + 'badges/'; FR = A + 'badges/frames/'
os.makedirs(FR, exist_ok=True)
METAL = {1: ('#b8683a', .30), 2: ('#c3cad3', .22), 3: ('#f0b030', .22), 4: ('#8fdcf5', .10)}
polar = lambda f, n=180: [(f(2 * math.pi * i / n) * math.sin(2 * math.pi * i / n), f(2 * math.pi * i / n) * math.cos(2 * math.pi * i / n)) for i in range(n)]

def rounded(pts, it=4):
    for _ in range(it):  # Chaikin: soft corners
        pts = [q for i in range(len(pts)) for a, b in [(pts[i], pts[(i + 1) % len(pts)])]
               for q in ((a[0] * .8 + b[0] * .2, a[1] * .8 + b[1] * .2), (a[0] * .2 + b[0] * .8, a[1] * .2 + b[1] * .8))]
    return pts
ngon = lambda n, r=1.0, rot=0: [(r * math.sin(2 * math.pi * i / n + rot), r * math.cos(2 * math.pi * i / n + rot)) for i in range(n)]
star = [((1.16 if i % 2 == 0 else .82) * math.sin(math.pi * i / 6), (1.16 if i % 2 == 0 else .82) * math.cos(math.pi * i / 6)) for i in range(12)]
heart = [(x / 15.5, z / 15.5 + .1) for x, z in [(16 * math.sin(t) ** 3, 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) for t in [2 * math.pi * (i + .5) / 70 for i in range(70)]]]
KINDS = {  # outline, enamel colour
    'feeds':   (polar(lambda t: 1.0), '#ea8a52'),
    'milk':    (polar(lambda t: .97 + .055 * math.cos(12 * t)), '#5b93c9'),
    'big':     (rounded(star, 3), '#2f9a92'),
    'night':   (polar(lambda t: .94 + .10 * abs(math.cos(3.5 * t))), '#33417f'),
    'streak':  (rounded([(-.92, .85), (0, 1.05), (.92, .85), (.92, -.1), (.55, -.75), (0, -1.12), (-.55, -.75), (-.92, -.1)]), '#5fa56c'),
    'kg':      (rounded(ngon(6, 1.12), 3), '#8b6cb8'),
    'first':   (heart, '#e0728c'),
    'jars':    (rounded([(-.98, .98), (.98, .98), (.98, -.98), (-.98, -.98)], 4), '#cf4f3c'),
    'flavors': (polar(lambda t: .93 + .12 * math.cos(5 * t)), '#a3b63c'),
}

def curve(name, pts, y, mat, fill, depth, extrude=0):
    c = bpy.data.curves.new(name, 'CURVE'); c.dimensions = '2D' if fill else '3D'
    if fill: c.fill_mode = 'BOTH'
    c.bevel_depth = depth; c.bevel_resolution = 6; c.extrude = extrude
    sp = c.splines.new('POLY'); sp.points.add(len(pts) - 1); sp.use_cyclic_u = True
    for p, (x, z) in zip(sp.points, pts): p.co = (x, z, 0, 1)
    o = bpy.data.objects.new(name, c); bpy.context.collection.objects.link(o)
    o.rotation_euler = (math.radians(90), 0, 0); o.location.y = y; c.materials.append(mat)
    return o

def scene_setup(px, scale):
    s = bpy.context.scene
    area('Key', (-3, -5, 4.5), 620, 3, '#fff1e2'); area('Fill', (4, -4, 0), 160, 4, '#ffe7d6'); area('Rim', (1, 3, 4), 300, 2.5)
    w = bpy.data.worlds.new('W'); s.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']; bg.inputs['Color'].default_value = hex_rgb('#fff4e8'); bg.inputs['Strength'].default_value = .55
    cd = bpy.data.cameras.new('C'); cam = bpy.data.objects.new('C', cd); bpy.context.collection.objects.link(cam); s.camera = cam
    cd.type = 'ORTHO'; cd.ortho_scale = scale; cam.location = (0, -10, 0); cam.rotation_euler = (math.radians(90), 0, 0)
    s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = 24; s.cycles.use_denoising = True
    s.render.film_transparent = True; s.view_settings.view_transform = 'Standard'; s.view_settings.exposure = -.35
    s.render.resolution_x = s.render.resolution_y = px; s.render.image_settings.color_mode = 'RGBA'

def shot(path):
    bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)

def frames():
    for kind, (pts, col) in KINDS.items():
        for tier, (mc, rough) in METAL.items():
            if kind == 'first' and tier != 3 or kind == 'flavors' and tier == 4: continue
            bpy.ops.wm.read_factory_settings(use_empty=True)
            m = material('Metal', mc, rough=rough, coat=.8); m.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = .35
            curve('Plate', [(x * .97, z * .97) for x, z in pts], 0, material('Enamel', col, rough=.3, coat=.8), True, 0, .05)
            curve('Rim', pts, -.03, m, False, .105)
            curve('Bead', [(x * .84, z * .84) for x, z in pts], -.05, m, False, .022)
            scene_setup(288, 2.62); shot(f'{FR}{kind}-{tier}.png')
    bpy.ops.wm.read_factory_settings(use_empty=True)   # a drop of milk
    d = lathe('Drop', [(0, -.62), (.25, -.58), (.45, -.42), (.53, -.18), (.48, .08), (.33, .38), (.16, .68), (.05, .9), (0, .97)])
    d.data.materials.append(material('Milk', '#fffaf1', rough=.2, sss=.2, coat=.9)); smooth(d, subsurf=2)
    scene_setup(288, 1.9); shot(FR + 'drop.png')

def crop(im):
    im = im.convert('RGBA'); return im.crop(im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox())
def tint(im, deg, sat=1.0):
    h, s, v = im.convert('RGB').convert('HSV').split(); h = h.point(lambda x: (x + round(deg / 360 * 256)) % 256)
    out = ImageEnhance.Color(Image.merge('HSV', (h, s, v)).convert('RGB')).enhance(sat).convert('RGBA'); out.putalpha(im.getchannel('A')); return out

def blank_display(im):  # the scale's screen without digits: the number is on the badge itself
    px = im.load(); W, H = im.size
    for y in range(int(H * .60), int(H * .97)):
        for x in range(int(W * .39), int(W * .61)):
            near = [px[i, j] for i in range(max(0, x - 9), min(W, x + 10), 3) for j in range(max(0, y - 6), min(H, y + 7), 3)]
            r, g, b, al = px[x, y]
            if al > 200 and r - b > 45 and sum(1 for n in near if max(n[:3]) < 110) >= 6: px[x, y] = (62, 50, 42, al)
    return im
def objects():
    o = lambda f: crop(Image.open(A + f))
    b, jar = o('fill-100.png'), o('icons/jar.png')
    # kind -> [(image, centre x, centre y, height)] in 0..1 of the badge
    return {'feeds': [(o('fill-60.png'), .36, .47, .44), (o('fill-60.png'), .64, .47, .44), (b, .5, .47, .54)],
            'milk': [(o('badges/frames/drop.png'), .5, .45, .50)], 'big': [(b, .5, .46, .60)],
            'night': [(o('icons/lamb-sleep.png'), .5, .45, .46)], 'streak': [(o('icons/dropper.png'), .5, .44, .54)],
            'kg': [(blank_display(o('scale.png')), .5, .46, .34)], 'first': [(jar, .5, .46, .46)],
            'jars': [(jar, .34, .47, .36), (jar, .66, .47, .36), (jar, .5, .47, .46)],
            'flavors': [(tint(jar, 40, .9), .34, .47, .36), (tint(jar, -30, 1.2), .66, .47, .36), (jar, .5, .47, .46)]}

def compose():
    obj = objects(); N = 288
    for f in sorted(os.listdir(FR)):
        if f == 'drop.png': continue
        im = Image.open(FR + f).convert('RGBA'); kind = f.split('-')[0]
        for pic, cx, cy, h in obj[kind]:
            hh = round(N * h); p = pic.resize((max(1, round(pic.width * hh / pic.height)), hh), Image.LANCZOS)
            x, y = round(N * cx - p.width / 2), round(N * cy - hh / 2)
            a = Image.new('L', (N, N)); a.paste(p.getchannel('A'), (x + 3, y + 6))
            a = ImageChops.multiply(a.filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(v * .45)), im.getchannel('A'))
            sh = Image.new('RGBA', (N, N), (30, 15, 10, 255)); sh.putalpha(a); im.alpha_composite(sh)
            im.alpha_composite(p, (x, y))
        im.resize((168, 168), Image.LANCZOS).save(OUT + f)

if os.environ.get('FRAMES', '1') == '1': frames()
compose()
