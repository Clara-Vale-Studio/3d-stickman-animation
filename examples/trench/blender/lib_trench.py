"""Build the trench set for film.py, which owns the camera and render loop."""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHARS = os.path.join(ROOT, "chars", "out")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            return argv[i + 1]
        return True
    return default


random.seed(7)
FPS = 30
SHOT = 90  # frames per shot
YB, YG = 0.0, 28.0          # british / german trench centre lines (trenches run along X)
HALF_W, DEPTH = 0.95, 2.0
FLOOR = -DEPTH

# ---------------------------------------------------------------- reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, SHOT * 3


def link(obj, coll=None):
    (coll or scene.collection).objects.link(obj)
    return obj


def new_coll(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


C_WORLD = new_coll("world")
C_TERRAIN = new_coll("terrain")
C_CHARS = new_coll("chars")

# ---------------------------------------------------------------- materials


def nodes_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], nt.nodes["Material Output"].inputs[0])
    return m, nt, bsdf


def ramp(nt, src, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], (*stops[0][1], 1)
    el[1].position, el[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = el.new(pos)
        e.color = (*col, 1)
    nt.links.new(src, r.inputs[0])
    return r


def bump(nt, bsdf, height, strength=0.4, dist=0.05):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = dist
    nt.links.new(height, b.inputs["Height"])
    nt.links.new(b.outputs[0], bsdf.inputs["Normal"])


def mat_mud():
    m, nt, bsdf = nodes_mat("mud")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 0.35
    n1.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    col = ramp(nt, n1.outputs["Fac"], [(0.35, (0.105, 0.072, 0.045)), (0.55, (0.19, 0.135, 0.085)),
                                       (0.7, (0.25, 0.2, 0.13))])
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 9
    n2.inputs["Detail"].default_value = 8
    n2.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 3.5
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMath")
    mix.operation = "ADD"
    nt.links.new(n2.outputs["Fac"], mix.inputs[0])
    nt.links.new(vor.outputs["Distance"], mix.inputs[1])
    # dark wet patches from the fine noise
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 0.5
    nt.links.new(col.outputs[0], mul.inputs["A"])
    nt.links.new(ramp(nt, n2.outputs["Fac"], [(0.3, (0.55, 0.55, 0.55)), (0.7, (1, 1, 1))]).outputs[0], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    bump(nt, bsdf, mix.outputs[0], 0.55, 0.06)
    return m


def mat_wood(name="wood", base=(0.25, 0.19, 0.13)):
    m, nt, bsdf = nodes_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 14, 14)   # grain runs along local X
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (0.6, 25, 25)
    wave = nt.nodes.new("ShaderNodeTexNoise")
    wave.inputs["Scale"].default_value = 1.2
    wave.inputs["Detail"].default_value = 10
    wave.inputs["Roughness"].default_value = 0.6
    nt.links.new(mp.outputs[0], wave.inputs["Vector"])
    info = nt.nodes.new("ShaderNodeObjectInfo")
    hue = ramp(nt, info.outputs["Random"], [(0, (0.75, 0.7, 0.62)), (1, (1.15, 1.05, 0.95))])
    c = ramp(nt, wave.outputs["Fac"], [(0.3, tuple(v * 0.6 for v in base)), (0.7, base)])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1
    nt.links.new(c.outputs[0], mul.inputs["A"])
    nt.links.new(hue.outputs[0], mul.inputs["B"])
    # mud splash at the bottom of planks
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    bump(nt, bsdf, wave.outputs["Fac"], 0.25, 0.01)
    return m


def mat_sandbag():
    m, nt, bsdf = nodes_mat("sandbag")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    info = nt.nodes.new("ShaderNodeObjectInfo")
    c = ramp(nt, info.outputs["Random"], [(0, (0.085, 0.07, 0.045)), (0.5, (0.15, 0.12, 0.075)), (1, (0.07, 0.06, 0.04))])
    wv = nt.nodes.new("ShaderNodeTexWave")   # weave
    wv.inputs["Scale"].default_value = 60
    wv.inputs["Distortion"].default_value = 0.3
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 5
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    dirt = ramp(nt, n.outputs["Fac"], [(0.35, (0.55, 0.48, 0.4)), (0.65, (1, 1, 1))])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1
    nt.links.new(c.outputs[0], mul.inputs["A"])
    nt.links.new(dirt.outputs[0], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.95
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    nt.links.new(wv.outputs["Fac"], add.inputs[0])
    nt.links.new(n.outputs["Fac"], add.inputs[1])
    bump(nt, bsdf, add.outputs[0], 0.3, 0.02)
    return m


def mat_flat(name, col, rough=0.6, metal=0.0, emit=None, strength=0.0):
    m, nt, bsdf = nodes_mat(name)
    bsdf.inputs["Base Color"].default_value = (*col, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = strength
    return m


M_MUD = mat_mud()
M_WOOD = mat_wood()
M_WOOD_D = mat_wood("wood_dark", (0.16, 0.12, 0.08))
M_BAG = mat_sandbag()
M_WIRE = mat_flat("wire", (0.08, 0.07, 0.06), 0.5, 0.8)
M_TIN = mat_flat("tin", (0.45, 0.47, 0.45), 0.35, 0.9)
M_GLOW = mat_flat("lamp_glow", (1, 0.7, 0.35), 0.4, 0, (1.0, 0.62, 0.28), 30)

# ---------------------------------------------------------------- terrain
CRATERS = [(random.uniform(-25, 25), random.uniform(4.5, 23.5), random.uniform(1.2, 3.2), random.uniform(0.4, 1.0))
           for _ in range(26)]


def smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def ground_h(x, y):
    z = 0.28 * noise.noise(Vector((x * 0.12, y * 0.12, 0.3))) + 0.07 * noise.noise(Vector((x * 0.7, y * 0.7, 1.7)))
    for cx, cy, r, d in CRATERS:
        dd = math.hypot(x - cx, y - cy)
        if dd < r:
            z -= d * (1 - (dd / r) ** 2)
        elif dd < r * 1.5:
            z += 0.22 * d * math.sin(math.pi * (dd - r) / (0.5 * r))
    # parapets (earth thrown toward the enemy) and lower parados behind
    for yc, s in ((YB, 1), (YG, -1)):
        u = (y - yc) * s          # >0 toward no man's land
        z += 0.55 * smooth(0.9, 1.3, u) * (1 - smooth(1.8, 3.2, u))
        z += 0.25 * smooth(-0.9, -1.3, u) * (1 - smooth(-1.8, -2.8, u))
    return z


def terrain_h(x, y):
    z = ground_h(x, y)
    for yc in (YB, YG):
        d = abs(y - yc)
        if d < HALF_W + 0.08:
            k = smooth(HALF_W + 0.08, HALF_W - 0.02, d)
            z = z * (1 - k) + FLOOR * k
    return z


def build_terrain():
    x0, x1, y0, y1, step = -40, 40, -16, 80, 0.2
    nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    verts, faces = [], []
    for j in range(ny):
        y = y0 + j * step
        for i in range(nx):
            x = x0 + i * step
            verts.append((x, y, terrain_h(x, y)))
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    me = bpy.data.meshes.new("terrain")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new("terrain", me), C_TERRAIN)
    ob.data.materials.append(M_MUD)
    return ob


build_terrain()

# ---------------------------------------------------------------- reusable meshes


def rounded_box_mesh(name, bevel=0.25, segs=3, subsurf=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=bevel, segments=segs, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


ME_BOARD = rounded_box_mesh("board", 0.08, 1)
ME_BAG = rounded_box_mesh("bag", 0.42, 3)
ME_BOARD.materials.append(M_WOOD)
ME_BAG.materials.append(M_BAG)


def place(me, loc, scale, rot=(0, 0, 0), mat=None, name="o", coll=None):
    ob = link(bpy.data.objects.new(name, me), coll or C_WORLD)
    ob.location = loc
    ob.scale = scale
    ob.rotation_euler = rot
    if mat:
        ob.material_slots[0].link = "OBJECT"
        ob.material_slots[0].material = mat
    return ob


def jitter(a):
    return random.uniform(-a, a)


# ---------------------------------------------------------------- trench dressing


def dress_trench(yc, facing, xr=(-14, 14)):
    """facing = +1 if the enemy is toward +y."""
    x = xr[0]
    # revetment boards on both walls
    for side in (-1, 1):
        wy = yc + side * (HALF_W - 0.03)
        zz = FLOOR
        while zz < -0.05:
            xx = xr[0]
            while xx < xr[1]:
                ln = random.uniform(1.6, 2.6)
                place(ME_BOARD, (xx + ln / 2, wy + jitter(0.012), zz + 0.11), (ln, 0.035, 0.2),
                      (jitter(0.015), 0, jitter(0.01)), name="plank")
                xx += ln + random.uniform(0.0, 0.05)
            zz += 0.215
        # posts
        xx = xr[0]
        while xx < xr[1]:
            place(ME_BOARD, (xx, wy - side * 0.05, FLOOR + 1.05), (0.11, 0.1, 2.3), (jitter(0.03), jitter(0.03), 0),
                  M_WOOD_D, name="post")
            xx += random.uniform(1.3, 1.7)
    # duckboards
    xx = xr[0]
    for ry in (-0.35, 0.35):
        place(ME_BOARD, (0, yc + ry, FLOOR + 0.06), (xr[1] - xr[0], 0.07, 0.07), name="rail", mat=M_WOOD_D)
    while xx < xr[1]:
        place(ME_BOARD, (xx, yc + jitter(0.03), FLOOR + 0.115), (0.11, 1.25, 0.035), (0, 0, jitter(0.04)), name="slat")
        xx += 0.16
    # fire step on the enemy side
    fy = yc + facing * (HALF_W - 0.25)
    place(ME_BOARD, (0, fy, FLOOR + 0.55), (xr[1] - xr[0], 0.42, 0.07), name="firestep")
    # sandbag parapet on top of the enemy-side lip
    for row in range(3):
        xx = xr[0] + (0.31 if row % 2 else 0)
        while xx < xr[1]:
            by = yc + facing * (HALF_W + 0.28 + jitter(0.04))
            gz = max(ground_h(xx, by), ground_h(xx, yc + facing * HALF_W)) - 0.02
            place(ME_BAG, (xx, by, gz + 0.1 + row * 0.19), (0.6 + jitter(0.04), 0.33, 0.21),
                  (jitter(0.05), jitter(0.06), jitter(0.12)), name="bag")
            xx += 0.62
    # a lower row of bags on the parados
    xx = xr[0]
    while xx < xr[1]:
        by = yc - facing * (HALF_W + 0.25)
        place(ME_BAG, (xx, by, ground_h(xx, by) + 0.08), (0.6, 0.33, 0.2), (0, 0, jitter(0.2)), name="bag")
        xx += random.uniform(0.62, 1.6)


dress_trench(YB, +1)
dress_trench(YG, -1)

# ---------------------------------------------------------------- barbed wire


def wire_line(y, x0, x1):
    xs = []
    x = x0
    while x < x1:
        xs.append(x + jitter(0.3))
        x += 2.4
    tops = []
    for x in xs:
        gz = ground_h(x, y)
        h = 1.15 + jitter(0.15)
        tilt = (jitter(0.12), jitter(0.12), 0)
        place(ME_BOARD, (x, y, gz + h / 2 - 0.1), (0.07, 0.07, h), tilt, M_WOOD_D, name="wpost")
        tops.append((x, gz))
    cu = bpy.data.curves.new("wire", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.006
    for k, hz in enumerate((0.3, 0.6, 0.95)):
        sp = cu.splines.new("POLY")
        pts = []
        for i in range(len(tops) - 1):
            (xa, za), (xb, zb) = tops[i], tops[i + 1]
            for t in range(8):
                f = t / 8
                sag = 0.12 * math.sin(math.pi * f)
                pts.append((xa + (xb - xa) * f, y + 0.08 * math.sin(f * 9 + k), za + (zb - za) * f + hz - sag))
        sp.points.add(len(pts) - 1)
        for p, co in zip(sp.points, pts):
            p.co = (*co, 1)
    # loose coils between
    for i in range(len(tops) - 1):
        (xa, za), (xb, zb) = tops[i], tops[i + 1]
        sp = cu.splines.new("POLY")
        pts = []
        for t in range(90):
            f = t / 89
            a = f * 2 * math.pi * 9
            pts.append((xa + (xb - xa) * f, y + 0.32 * math.cos(a), za + (zb - za) * f + 0.38 + 0.32 * math.sin(a)))
        sp.points.add(len(pts) - 1)
        for p, co in zip(sp.points, pts):
            p.co = (*co, 1)
    ob = link(bpy.data.objects.new("wire", cu), C_WORLD)
    ob.data.materials.append(M_WIRE)


wire_line(5.0, -22, 22)
wire_line(23.0, -22, 22)

# ---------------------------------------------------------------- no man's land detail
M_WATER = mat_flat("puddle", (0.06, 0.045, 0.03), 0.08, 0.0)
M_WATER.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.8
for cx, cy, rr, d in CRATERS:
    if d > 0.55 and rr > 1.6:
        wz = ground_h(cx, cy) + d * 0.35
        bpy.ops.mesh.primitive_circle_add(vertices=40, radius=rr * 0.78, fill_type="NGON", location=(cx, cy, wz))
        w = bpy.context.active_object
        w.scale = (1, 0.85 + jitter(0.1), 1)
        w.data.materials.append(M_WATER)
        for c in w.users_collection:
            c.objects.unlink(w)
        C_WORLD.objects.link(w)
# shattered tree stumps
for _ in range(9):
    x, y = random.uniform(-14, 14), random.uniform(8, 21)
    h = random.uniform(0.6, 2.2)
    bpy.ops.mesh.primitive_cone_add(vertices=7, radius1=0.2, radius2=0.15, depth=h,
                                    location=(x, y, ground_h(x, y) + h / 2 - 0.1),
                                    rotation=(jitter(0.25), jitter(0.25), random.uniform(0, 6)))
    st = bpy.context.active_object
    st.data.materials.append(M_WOOD_D)
    for c in st.users_collection:
        c.objects.unlink(st)
    C_WORLD.objects.link(st)
# scattered planks / debris
for _ in range(40):
    x, y = random.uniform(-16, 16), random.uniform(3, 25)
    place(ME_BOARD, (x, y, ground_h(x, y) + 0.03), (random.uniform(0.6, 1.8), 0.15, 0.04),
          (jitter(0.3), jitter(0.3), random.uniform(0, 6.3)), M_WOOD_D if random.random() < 0.5 else None,
          name="debris")

# ---------------------------------------------------------------- props (british trench)
# lantern on a post against the back wall
lan_y = YB - (HALF_W - 0.12)
place(ME_BOARD, (1.2, lan_y, -0.75), (0.16, 0.16, 0.22), mat=M_GLOW, name="lantern")
place(ME_BOARD, (1.2, lan_y, -0.6), (0.2, 0.2, 0.03), mat=M_WIRE, name="lantern_cap")
L = bpy.data.lights.new("lantern", "POINT")
L.energy = 70
L.color = (1.0, 0.62, 0.3)
L.shadow_soft_size = 0.08
link(bpy.data.objects.new("lantern_light", L)).location = (1.2, lan_y + 0.15, -0.75)
# crate + ladder
place(ME_BOARD, (-0.9, YB - 0.55, FLOOR + 0.35), (0.6, 0.45, 0.45), (0, 0, 0.2), M_WOOD_D, name="crate")
for k in range(2):
    place(ME_BOARD, (2.4 + k * 0.45, YB + HALF_W - 0.15, FLOOR + 1.3), (0.06, 0.06, 2.6), (-0.25, 0, 0), M_WOOD_D,
          name="ladder")
for r in range(7):
    place(ME_BOARD, (2.625, YB + HALF_W - 0.22 + r * 0.075 * 0.25, FLOOR + 0.3 + r * 0.33), (0.5, 0.05, 0.05),
          mat=M_WOOD_D, name="rung")


def look_rot(loc, target, roll=0.0):
    d = Vector(target) - Vector(loc)
    q = d.to_track_quat("-Z", "Y")
    e = q.to_euler()
    if roll:
        e.rotate_axis("Z", math.radians(roll))
    return e

# ---------------------------------------------------------------- light & world
sun_d = bpy.data.lights.new("sun", "SUN")
sun_d.energy = 5.5
sun_d.color = (1.0, 0.74, 0.5)
sun_d.angle = math.radians(2.5)
sun = link(bpy.data.objects.new("sun", sun_d))
sun.rotation_euler = look_rot((0, 0, 0), (-0.85, 0.35, -0.3))   # low sun from +x/-y behind cam

world = bpy.data.worlds.new("dusk")
scene.world = world
world.use_nodes = True
wn = world.node_tree
for n in list(wn.nodes):
    if n.type != "OUTPUT_WORLD":
        wn.nodes.remove(n)
tc = wn.nodes.new("ShaderNodeTexCoord")
sep = wn.nodes.new("ShaderNodeSeparateXYZ")
wn.links.new(tc.outputs["Generated"], sep.inputs[0])
zm = wn.nodes.new("ShaderNodeMapRange")
zm.inputs["From Min"].default_value = -1
wn.links.new(sep.outputs["Z"], zm.inputs["Value"])
sky = ramp(wn, zm.outputs[0], [(0.45, (0.25, 0.17, 0.12)), (0.5, (1.0, 0.66, 0.4)), (0.56, (0.92, 0.6, 0.5)),
                                (0.7, (0.5, 0.48, 0.62)), (1.0, (0.18, 0.24, 0.42))])
bg = wn.nodes.new("ShaderNodeBackground")
bg.inputs["Strength"].default_value = 0.5
wn.links.new(sky.outputs[0], bg.inputs[0])
wn.links.new(bg.outputs[0], wn.nodes["World Output"].inputs["Surface"])
vol = wn.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.0025
vol.inputs["Color"].default_value = (0.95, 0.78, 0.62, 1)
vol.inputs["Anisotropy"].default_value = 0.3
wn.nodes.remove(vol)
if not arg("--novol"):
    # EEVEE: a world volume absorbs all sun/world light, so use a big fog box instead
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 20, 6))
    fog = bpy.context.active_object
    fog.name = "fog"
    fog.scale = (110, 130, 22)
    fm = bpy.data.materials.new("fog")
    fm.use_nodes = True
    fnt = fm.node_tree
    fnt.nodes.remove(fnt.nodes["Principled BSDF"])
    pv = fnt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = 0.0032
    pv.inputs["Color"].default_value = (1.0, 0.8, 0.62, 1)
    pv.inputs["Anisotropy"].default_value = 0.35
    fnt.links.new(pv.outputs[0], fnt.nodes["Material Output"].inputs["Volume"])
    fog.data.materials.append(fm)
    fog.visible_shadow = False

# ---------------------------------------------------------------- render settings
r = scene.render
r.engine = "BLENDER_EEVEE"
r.resolution_x, r.resolution_y = 1080, 1920
ee = scene.eevee
ee.taa_render_samples = 48
for attr, val in (("use_raytracing", True), ("use_shadows", True), ("volumetric_end", 120.0),
                  ("volumetric_tile_size", "4"), ("use_volumetric_shadows", True), ("use_fast_gi", True)):
    try:
        setattr(ee, attr, val)
    except Exception as ex:  # attribute names shift between versions
        print("skip", attr, ex)
vs = scene.view_settings
vs.view_transform = "AgX"
for look in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Base Contrast"):
    try:
        vs.look = look
        break
    except Exception:
        pass
vs.exposure = 0.35


CARD_H = 1.72
CARD_W = CARD_H * 0.6


def card_mesh():
    # vertical plane, normal -Y, bottom at z = -(25/1000)*H so soles (y=975 px) sit at z=0
    me = bpy.data.meshes.new("card")
    z0 = -0.025 * CARD_H
    v = [(-CARD_W / 2, 0, z0), (CARD_W / 2, 0, z0), (CARD_W / 2, 0, z0 + CARD_H), (-CARD_W / 2, 0, z0 + CARD_H)]
    me.from_pydata(v, [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for li, co in zip(range(4), [(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[li].uv = co
    return me
