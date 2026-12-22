"""Full short "live and let live": builds every set, card, effect, light change and camera from the voice timing.

  Blender -b --factory-startup -P blender/film.py -- --stills 0.5 [--frames a,b,c]   # one still per shot (default)
  Blender -b --factory-startup -P blender/film.py -- --anim 1.0 [--range 1-600]      # PNG frames -> renders/film/
Writes renders/cues.json (sound-effect events) on every run.
"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_trench as T  # noqa: E402  (builds the trench world on import)

ROOT = T.ROOT
FX = os.path.join(ROOT, "fx", "out")
CH = os.path.join(ROOT, "chars", "out")
arg = T.arg
scene = T.scene
FPS = 30
WORDS = json.load(open(os.path.join(ROOT, "voice", "words.json")))
TOTAL_F = int(math.ceil(WORDS["total"] * FPS))
scene.frame_start, scene.frame_end = 1, TOTAL_F
F = T.FLOOR + 0.13          # duckboard top
YB, YG = T.YB, T.YG
CUES = []                   # (time, kind, gain)


def fr(t):
    return int(math.floor(t * FPS + 0.5)) + 1


def word_t(seg_id, word, nth=0):
    for s in WORDS["segments"]:
        if s["id"] == seg_id:
            hits = [w for w in s["words"] if w["w"].strip(".,'").lower() == word.lower()]
            return hits[nth]["s"]
    raise KeyError(seg_id + ":" + word)


def gh(x, y):
    return T.ground_h(x, y)


# ------------------------------------------------------------------ animation helpers
def fcurves_of(idb):
    ad = idb.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out += list(cb.fcurves)
    return out


def set_interp(idb, kind="CONSTANT", path_contains=None):
    for fc in fcurves_of(idb):
        if path_contains and path_contains not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = kind


def visible(ob, f_on, f_off):
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=1)
    ob.hide_render = False
    ob.keyframe_insert("hide_render", frame=f_on)
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=f_off)
    if ob.data and hasattr(ob.data, "energy"):
        pass
    set_interp(ob, "CONSTANT", "hide_render")


# ------------------------------------------------------------------ cards
MAT_CACHE = {}
CARD_OBJS = []


def img(path):
    return bpy.data.images.load(path, check_existing=True)


def card_material(name, blink_frames, emit=0.22):
    m, nt, bsdf = T.nodes_mat("card_" + name)
    ta = nt.nodes.new("ShaderNodeTexImage")
    ta.image = img(os.path.join(CH, name + ".png"))
    tb = nt.nodes.new("ShaderNodeTexImage")
    tb.image = img(os.path.join(CH, name + "_blink.png"))
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.name = "blink"
    nt.links.new(ta.outputs["Color"], mix.inputs["A"])
    nt.links.new(tb.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Emission Color"])
    nt.links.new(ta.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Emission Strength"].default_value = emit
    bsdf.inputs["Roughness"].default_value = 0.9
    m.surface_render_method = "DITHERED"
    sock = mix.inputs["Factor"]
    sock.default_value = 0
    sock.keyframe_insert("default_value", frame=1)
    for f in blink_frames:
        for ff, v in ((f - 1, 0), (f, 1), (f + 3, 1), (f + 4, 0)):
            sock.default_value = v
            sock.keyframe_insert("default_value", frame=ff)
    set_interp(m.node_tree, "CONSTANT")
    return m


def card(name, loc, t_on, t_off, path=None, bob=0.0, scale=1.0, emit=0.22, seed=0):
    """Camera-facing character card visible in [t_on, t_off). path: list of (t, (x,y,z)) linear moves."""
    rnd = random.Random(hash((name, t_on, seed)) & 0xffff)
    f_on, f_off = fr(t_on), fr(t_off)
    blinks, f = [], f_on + rnd.randint(10, 40)
    while f < f_off - 6:
        blinks.append(f)
        f += rnd.randint(45, 80)
    me = T.card_mesh()
    ob = T.link(bpy.data.objects.new(f"{name}@{t_on:.1f}", me), T.C_CHARS)
    ob.scale = (scale, scale, scale)
    ob.data.materials.append(card_material(name, blinks, emit))
    con = ob.constraints.new("LOCKED_TRACK")
    con.target = CAMDIR
    con.track_axis = "TRACK_NEGATIVE_Y"
    con.lock_axis = "LOCK_Z"
    keys = path or [(t_on, loc)]
    # walking: bob on the way
    if bob and path:
        for ff in range(f_on, f_off):
            t = (ff - 1) / FPS
            p = lerp_path(keys, t)
            ob.location = (p[0], p[1], p[2] + bob * abs(math.sin(t * math.pi * 3.2)))
            ob.keyframe_insert("location", frame=ff)
    else:
        for t, p in keys:
            ob.location = p
            ob.keyframe_insert("location", frame=fr(t))
        set_interp(ob, "LINEAR", "location")
    visible(ob, f_on, f_off)
    CARD_OBJS.append(ob)
    return ob


def lerp_path(keys, t):
    if t <= keys[0][0]:
        return keys[0][1]
    for (ta, pa), (tb, pb) in zip(keys, keys[1:]):
        if ta <= t <= tb:
            u = (t - ta) / (tb - ta)
            return tuple(a + (b - a) * u for a, b in zip(pa, pb))
    return keys[-1][1]


def hop(ob, t, h=0.12, d=0.35):
    """small jump (startle / nod) on a card that has static location keys."""
    base = tuple(ob.location)
    f0 = fr(t)
    n = int(d * FPS)
    for k in range(n + 1):
        u = k / n
        ob.location = (base[0], base[1], base[2] + h * math.sin(math.pi * u))
        ob.keyframe_insert("location", frame=f0 + k)


SEQ_MATS = {}


def seq_card(prefix, n, loc, t0, size, loop=False, emit=0.3, aspect=1.0, alpha_mult=1.0, light=None):
    """Sprite sequence on a camera-facing card, bottom-centre at loc. Plays from t0 (once, or looping)."""
    f0 = fr(t0)
    me = bpy.data.meshes.new(prefix)
    w, h = size * aspect, size
    me.from_pydata([(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for li, co in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[li].uv = co
    ob = T.link(bpy.data.objects.new(f"fx_{prefix}@{t0:.1f}", me), T.C_CHARS)
    ob.location = loc
    m, nt, bsdf = T.nodes_mat(f"fx_{prefix}_{f0}")
    tex = nt.nodes.new("ShaderNodeTexImage")
    im = bpy.data.images.load(os.path.join(FX, f"{prefix}_0001.png"))
    im.source = "SEQUENCE"
    tex.image = im
    iu = tex.image_user
    iu.frame_duration = n
    iu.frame_start = f0
    iu.frame_offset = 0
    iu.use_cyclic = loop
    iu.use_auto_refresh = True
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    if alpha_mult != 1.0:
        mm = nt.nodes.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        mm.inputs[1].default_value = alpha_mult
        nt.links.new(tex.outputs["Alpha"], mm.inputs[0])
        nt.links.new(mm.outputs[0], bsdf.inputs["Alpha"])
    else:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Emission Strength"].default_value = emit
    bsdf.inputs["Roughness"].default_value = 1.0
    m.surface_render_method = "DITHERED"
    ob.data.materials.append(m)
    ob.visible_shadow = False
    con = ob.constraints.new("LOCKED_TRACK")
    con.target = CAMDIR
    con.track_axis = "TRACK_NEGATIVE_Y"
    con.lock_axis = "LOCK_Z"
    if not loop:
        visible(ob, f0, f0 + n)
    return ob


def flash_light(loc, t, energy=4000, color=(1.0, 0.7, 0.4), dur=0.35, radius=0.5):
    L = bpy.data.lights.new("flash", "POINT")
    L.color = color
    L.shadow_soft_size = radius
    ob = T.link(bpy.data.objects.new("flash", L))
    ob.location = loc
    f0 = fr(t)
    for ff, e in ((1, 0), (f0 - 1, 0), (f0, energy), (f0 + int(dur * FPS), 0)):
        L.energy = e
        L.keyframe_insert("energy", frame=max(1, ff))
    return ob


def boom(loc, t, size=5.0, energy=6000, gain=1.0):
    seq_card("boom", 16, loc, t, size, emit=0.35)
    flash_light((loc[0], loc[1], loc[2] + size * 0.3), t, energy)
    CUES.append((t, "boom", gain))


def puff(loc, t, size=0.5, gain=1.0):
    seq_card("puff", 12, (loc[0], loc[1], loc[2] - size / 2), t, size, emit=0.4)
    CUES.append((t, "ricochet", gain))


def muzzle(loc, t, size=0.6, gain=0.8):
    seq_card("flash", 4, (loc[0], loc[1], loc[2] - size / 2), t, size, emit=3.0)
    flash_light(loc, t, 600, (1, 0.8, 0.5), 0.12, 0.1)
    CUES.append((t, "shot", gain))


# ------------------------------------------------------------------ cameras / shots
SHOTS = []   # (cam, t0, t1)


def look_rot(loc, target, roll=0.0):
    q = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    e = q.to_euler()
    if roll:
        e.rotate_axis("Z", math.radians(roll))
    return e


def shot(name, t0, t1, keys, fstop=None, focus=None, shake=None):
    """keys: list of (u, loc, target, roll, lens), u in [0,1] across the shot."""
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24
    cd.clip_start = 0.03
    cd.clip_end = 500
    ob = T.link(bpy.data.objects.new(name, cd))
    f0, f1 = fr(t0), fr(t1) - 1
    for u, loc, tgt, roll, lens in keys:
        f = f0 + round(u * (f1 - f0))
        ob.location = loc
        ob.rotation_euler = look_rot(loc, tgt, roll)
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_euler", frame=f)
        cd.lens = lens
        cd.keyframe_insert("lens", frame=f)
    for fc in fcurves_of(ob) + fcurves_of(cd):
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        fl = Vector(focus) - Vector(keys[0][1])
        cd.dof.focus_distance = fl.length
        if len(keys) > 1:
            cd.dof.keyframe_insert("focus_distance", frame=f0)
            cd.dof.focus_distance = (Vector(focus) - Vector(keys[-1][1])).length
            cd.dof.keyframe_insert("focus_distance", frame=f1)
    if shake:
        for ts, dur, amp in shake:
            for fc in fcurves_of(ob):
                if fc.data_path == "location":
                    mod = fc.modifiers.new("NOISE")
                    mod.scale = 1.6
                    mod.strength = amp
                    mod.phase = random.uniform(0, 50)
                    mod.use_restricted_range = True
                    mod.frame_start = fr(ts)
                    mod.frame_end = fr(ts + dur)
                    mod.blend_in = 1
                    mod.blend_out = int(dur * FPS * 0.7)
    mk = scene.timeline_markers.new(name, frame=f0)
    mk.camera = ob
    SHOTS.append((ob, t0, t1))
    CUES.append((t0, "whoosh", 0.25))
    return ob


# camera-direction empty: per frame it sits at the active camera so cards face the lens
CAMDIR = T.link(bpy.data.objects.new("CamDir", None))

# ------------------------------------------------------------------ extra trench-world dressing
# sign "1915" stuck in the mud just in front of the british wire
M_SIGN, nt_s, b_s = T.nodes_mat("sign")
tx = nt_s.nodes.new("ShaderNodeTexImage")
tx.image = img(os.path.join(FX, "sign_1915.png"))
nt_s.links.new(tx.outputs["Color"], b_s.inputs["Base Color"])
b_s.inputs["Roughness"].default_value = 0.85
SIGN = (-6.4, 3.0)
sg = gh(*SIGN)
T.place(T.ME_BOARD, (SIGN[0], SIGN[1] + 0.03, sg + 0.6), (0.08, 0.06, 1.4), (0.05, 0, 0), T.M_WOOD_D, name="signpost")
bpy.ops.mesh.primitive_plane_add(size=1, location=(SIGN[0], SIGN[1], sg + 1.05), rotation=(math.radians(88), 0.0, 0.06))
sign = bpy.context.active_object
sign.scale = (0.9, 0.45, 1)
sign.data.materials.append(M_SIGN)

# ruined brick wall behind the british trench (the snipers' target)
M_BRICK, ntb, bb = T.nodes_mat("brick")
br = ntb.nodes.new("ShaderNodeTexBrick")
br.inputs["Scale"].default_value = 9.0
br.inputs["Color1"].default_value = (0.42, 0.2, 0.13, 1)
br.inputs["Color2"].default_value = (0.32, 0.15, 0.1, 1)
br.inputs["Mortar"].default_value = (0.5, 0.45, 0.38, 1)
br.inputs["Mortar Size"].default_value = 0.025
tcb = ntb.nodes.new("ShaderNodeTexCoord")
ntb.links.new(tcb.outputs["Object"], br.inputs["Vector"])
ntb.links.new(br.outputs["Color"], bb.inputs["Base Color"])
T.bump(ntb, bb, br.outputs["Fac"], 0.4, 0.02)
bb.inputs["Roughness"].default_value = 0.9
ME_CUBE = bpy.data.meshes.new("cube")
ME_CUBE.from_pydata([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)], [],
                    [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
ME_CUBE.materials.append(T.M_WOOD)


def box(loc, size, mat, rot=(0, 0, 0), name="box", coll=None):
    return T.place(ME_CUBE, loc, size, rot, mat, name=name, coll=coll)


WALL_X, WALL_Y = -7.5, -1.95
wz = gh(WALL_X, WALL_Y)
for k, (x0, w, h) in enumerate(((-9.1, 0.8, 2.5), (-8.3, 1.0, 2.9), (-7.3, 1.1, 2.6), (-6.2, 0.7, 1.9),
                                 (-5.5, 0.6, 1.2))):
    ob = box((x0 + w / 2, WALL_Y, wz + h / 2 - 0.2), (w, 0.32, h), M_BRICK, name="wall")
SPOT = (WALL_X + 0.15, WALL_Y + 0.17, wz + 1.0)       # the sniper's favourite brick
M_HOLE = T.mat_flat("hole", (0.03, 0.02, 0.02), 0.9)

# ------------------------------------------------------------------ interiors (far away from the trench world)


def mat_img(name, path, emit=0.0, rough=0.7):
    m, nt, b = T.nodes_mat(name)
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img(path)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if emit:
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = emit
    b.inputs["Roughness"].default_value = rough
    return m


def plane(loc, size, mat, rot=(0, 0, 0), name="plane"):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    p = bpy.context.active_object
    p.name = name
    p.scale = (size[0], size[1], 1)
    p.data.materials.append(mat)
    return p


def room(x0, w, d, h, wall_mat, floor_mat, window=None):
    """Closed room centred at (x0, 0); camera looks toward +y. window = (x, z, w, h) in back wall."""
    box((x0, 0, -0.05), (w, d, 0.1), floor_mat, name="floor")
    box((x0, 0, h + 0.05), (w, d, 0.1), wall_mat, name="ceiling")
    box((x0 - w / 2 - 0.05, 0, h / 2), (0.1, d, h), wall_mat, name="wallL")
    box((x0 + w / 2 + 0.05, 0, h / 2), (0.1, d, h), wall_mat, name="wallR")
    box((x0, -d / 2 - 0.05, h / 2), (w, 0.1, h), wall_mat, name="wallF")
    yb = d / 2 + 0.05
    if window:
        wx, wzc, ww, wh = window
        box((x0, yb, (wzc - wh / 2) / 2), (w, 0.1, wzc - wh / 2), wall_mat)
        top = wzc + wh / 2
        box((x0, yb, (top + h) / 2), (w, 0.1, h - top), wall_mat)
        lw = (x0 + wx - ww / 2) - (x0 - w / 2)
        box((x0 - w / 2 + lw / 2, yb, wzc), (lw, 0.1, wh), wall_mat)
        rw = (x0 + w / 2) - (x0 + wx + ww / 2)
        box((x0 + w / 2 - rw / 2, yb, wzc), (rw, 0.1, wh), wall_mat)
        # sky behind the window + light coming in
        sky = T.mat_flat("winsky", (0.6, 0.75, 0.95), 0.5, 0, (0.75, 0.85, 1.0), 2.5)
        plane((x0 + wx, yb + 1.5, wzc), (ww * 3, wh * 3), sky, (math.radians(90), 0, 0))
        A = bpy.data.lights.new("window", "AREA")
        A.shape = "RECTANGLE"
        A.size, A.size_y = ww, wh
        A.energy = 450
        A.color = (1.0, 0.92, 0.8)
        la = T.link(bpy.data.objects.new("window_light", A))
        la.location = (x0 + wx, yb - 0.1, wzc)
        la.rotation_euler = (math.radians(-90), 0, 0)
        # frame
        for dx in (-ww / 2, 0, ww / 2):
            box((x0 + wx + dx, yb - 0.06, wzc), (0.06, 0.06, wh), T.M_WOOD_D)
        for dz in (-wh / 2, wh / 2):
            box((x0 + wx, yb - 0.06, wzc + dz), (ww, 0.06, 0.06), T.M_WOOD_D)
    else:
        box((x0, yb, h / 2), (w, 0.1, h), wall_mat, name="wallB")


def point(loc, energy, color=(1, 0.85, 0.65), r=0.2):
    L = bpy.data.lights.new("lamp", "POINT")
    L.energy = energy
    L.color = color
    L.shadow_soft_size = r
    o = T.link(bpy.data.objects.new("lamp", L))
    o.location = loc
    return o


def mat_stripes(name, c1, c2, scale=18):
    m, nt, b = T.nodes_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.bands_direction = "X"
    wv.inputs["Scale"].default_value = scale
    wv.inputs["Distortion"].default_value = 0
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    r = T.ramp(nt, wv.outputs["Fac"], [(0.49, c1), (0.51, c2)])
    nt.links.new(r.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8
    return m


def mat_checker(name, c1, c2, scale):
    m, nt, b = T.nodes_mat(name)
    ck = nt.nodes.new("ShaderNodeTexChecker")
    ck.inputs["Scale"].default_value = scale
    ck.inputs["Color1"].default_value = (*c1, 1)
    ck.inputs["Color2"].default_value = (*c2, 1)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Generated"], ck.inputs["Vector"])
    nt.links.new(ck.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35
    return m


# --- HQ chateau room (x = 200)
HQ = 200.0
M_WALLP = mat_stripes("wallpaper", (0.42, 0.3, 0.22), (0.36, 0.25, 0.18), 22)
M_PARQ = T.mat_wood("parquet", (0.3, 0.18, 0.1))
room(HQ, 6.0, 6.0, 3.4, M_WALLP, M_PARQ, window=(0.0, 1.9, 1.3, 1.9))
box((HQ, 0.2, 0.78), (2.6, 1.3, 0.08), T.M_WOOD_D, name="table")
for dx in (-1.2, 1.2):
    for dy in (-0.55, 0.55):
        box((HQ + dx, 0.2 + dy, 0.38), (0.08, 0.08, 0.76), T.M_WOOD_D)
plane((HQ, 0.15, 0.83), (1.9, 1.15), mat_img("map", os.path.join(FX, "map.png"), rough=0.8), name="map")
M_RED = T.mat_flat("curtain", (0.45, 0.06, 0.06), 0.8)
for dx in (-1.05, 1.05):
    box((HQ + dx, 2.88, 1.9), (0.5, 0.12, 2.8), M_RED, name="curtain")
M_BRASS = T.mat_flat("brass", (0.7, 0.55, 0.25), 0.3, 1.0)
box((HQ + 0.9, 0.5, 0.95), (0.06, 0.06, 0.3), M_BRASS)
box((HQ + 0.9, 0.5, 1.15), (0.3, 0.3, 0.16), T.mat_flat("shade", (0.3, 0.45, 0.25), 0.6, 0, (1, 0.8, 0.5), 3))
point((HQ + 0.9, 0.5, 1.0), 80)
point((HQ - 1.5, -1.5, 2.9), 120, (1, 0.8, 0.6), 0.6)
# portrait on side wall
box((HQ - 2.94, 0.5, 2.0), (0.04, 0.9, 1.1), T.mat_flat("frame", (0.5, 0.38, 0.15), 0.4, 0.8))

# --- shared-flat kitchen (x = 300)
KX = 300.0
M_TILE = mat_checker("tiles", (0.85, 0.84, 0.78), (0.78, 0.8, 0.74), 30)
M_KWALL = T.mat_flat("kwall", (0.72, 0.8, 0.72), 0.8)
M_FLOORK = mat_checker("kfloor", (0.2, 0.2, 0.22), (0.78, 0.76, 0.7), 12)
room(KX, 6.0, 6.0, 2.8, M_KWALL, M_FLOORK, window=(-1.6, 1.6, 1.2, 1.1))
M_WHITE = T.mat_flat("fridge", (0.86, 0.86, 0.84), 0.25)
FR = (KX + 1.4, 2.4)
box((FR[0], FR[1], 0.95), (0.85, 0.75, 1.9), M_WHITE, name="fridge")
box((FR[0], FR[1] - 0.36, 0.95), (0.79, 0.02, 1.84), T.mat_flat("fridge_in", (0.95, 0.96, 0.98), 0.3, 0,
                                                                  (0.9, 0.95, 1.0), 0.6), name="fridge_inside")
door = box((FR[0] - 0.43 - 0.36, FR[1] - 0.75, 0.95), (0.04, 0.8, 1.86), M_WHITE, (0, 0, math.radians(-35)),
           name="fridge_door")
for z in (0.6, 1.0, 1.4):
    box((FR[0], FR[1] - 0.15, z), (0.75, 0.5, 0.02), T.mat_flat("glass", (0.85, 0.9, 0.95), 0.1))
M_CUP = T.mat_flat("cup", (0.97, 0.97, 0.95), 0.4)
M_LID = T.mat_flat("lid", (0.9, 0.3, 0.45), 0.3, 0.6)
for k in range(5):
    x = FR[0] - 0.28 + k * 0.14
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.045, depth=0.1, location=(x, FR[1] - 0.25, 1.06))
    bpy.context.active_object.data.materials.append(M_CUP)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.048, depth=0.01, location=(x, FR[1] - 0.25, 1.115))
    bpy.context.active_object.data.materials.append(M_LID)
plane((FR[0] - 0.1, FR[1] - 0.385, 1.55), (0.22, 0.22), mat_img("note", os.path.join(FX, "note.png")),
      (math.radians(90), 0, 0), name="note")
point((FR[0], FR[1] - 0.6, 1.2), 25, (0.85, 0.92, 1.0), 0.3)
# counter + cupboards along back wall
box((KX - 0.3, 2.65, 0.45), (2.2, 0.6, 0.9), T.mat_flat("cupboard", (0.35, 0.5, 0.62), 0.5))
box((KX - 0.3, 2.65, 0.92), (2.25, 0.65, 0.05), T.M_WOOD)
box((KX - 0.3, 2.78, 2.0), (2.2, 0.35, 0.7), T.mat_flat("cupboard2", (0.35, 0.5, 0.62), 0.5))
# table + chairs
KT = (KX - 1.0, 0.6)
box((KT[0], KT[1], 0.75), (1.4, 0.9, 0.06), T.M_WOOD, name="ktable")
for dx in (-0.62, 0.62):
    for dy in (-0.38, 0.38):
        box((KT[0] + dx, KT[1] + dy, 0.37), (0.06, 0.06, 0.74), T.M_WOOD_D)
for dx in (-0.4, 0.4):
    box((KT[0] + dx, KT[1] + 0.75, 0.45), (0.45, 0.45, 0.05), T.M_WOOD_D)
    box((KT[0] + dx, KT[1] + 0.96, 0.75), (0.45, 0.05, 0.6), T.M_WOOD_D)
bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.045, depth=0.1, location=(KT[0] - 0.2, KT[1] - 0.2, 0.83))
bpy.context.active_object.data.materials.append(M_CUP)
box((KT[0], KT[1], 2.25), (0.4, 0.4, 0.2), T.mat_flat("pendant", (0.9, 0.6, 0.2), 0.5, 0, (1, 0.8, 0.5), 2))
point((KT[0], KT[1], 2.0), 160, (1, 0.85, 0.65), 0.3)
point((KX + 1.0, -1.5, 2.5), 60, (0.9, 0.95, 1.0), 0.8)

# --- 1980 computer room (x = 400)
CX = 400.0
M_BEIGE = T.mat_flat("beige", (0.7, 0.66, 0.56), 0.6)
M_CAB = T.mat_flat("cabinet", (0.55, 0.6, 0.66), 0.45)
M_DARK = T.mat_flat("darkpanel", (0.08, 0.08, 0.1), 0.4)
room(CX, 7.0, 6.0, 3.0, M_BEIGE, mat_checker("rfloor", (0.6, 0.6, 0.58), (0.52, 0.53, 0.52), 14))
REELS = []
for k in range(6):
    x = CX - 2.6 + k * 0.95
    box((x, 2.55, 0.95), (0.85, 0.7, 1.9), M_CAB, name="cabinet")
    box((x, 2.19, 1.35), (0.7, 0.02, 0.8), M_DARK)
    for dz, sp in ((1.55, 1), (1.15, -1)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.17, depth=0.03, location=(x, 2.17, dz),
                                            rotation=(math.radians(90), 0, 0))
        r = bpy.context.active_object
        r.data.materials.append(T.mat_flat("reel", (0.75, 0.75, 0.78), 0.3, 0.7))
        REELS.append((r, sp))
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.06, depth=0.04, location=(x, 2.16, dz),
                                            rotation=(math.radians(90), 0, 0))
        bpy.context.active_object.data.materials.append(M_DARK)
    for j in range(5):
        col = random.choice(((1, 0.2, 0.1), (0.2, 1, 0.3), (1, 0.8, 0.2)))
        box((x - 0.25 + j * 0.12, 2.19, 0.55), (0.05, 0.02, 0.05), T.mat_flat(f"led{k}{j}", col, 0.3, 0, col, 6))
# terminal desk + CRT + printer
box((CX + 1.7, 0.0, 0.74), (1.6, 0.8, 0.05), M_BEIGE, name="desk")
for dx in (-0.75, 0.75):
    box((CX + 1.7 + dx, 0.0, 0.37), (0.05, 0.7, 0.74), M_DARK)
box((CX + 1.4, 0.15, 1.0), (0.5, 0.45, 0.45), M_BEIGE, name="crt")
plane((CX + 1.4, -0.08, 1.0), (0.38, 0.29), mat_img("crt", os.path.join(FX, "crt.png"), emit=2.5),
      (math.radians(90), 0, 0), name="screen")
box((CX + 1.4, -0.1, 0.8), (0.55, 0.22, 0.04), M_DARK, name="keyboard")
PAPER = (CX + 2.05, -0.12, 0.77)
plane(PAPER, (0.36, 0.52), mat_img("printout", os.path.join(FX, "printout.png"), rough=0.9), (0, 0, 0.08),
      name="printout")
box((CX - 2.2, -0.6, 0.5), (0.9, 0.6, 1.0), M_CAB, name="printer")
for zz in range(4):
    x = CX - 2.5 + zz * 1.6
    box((x, 0.5, 2.96), (1.2, 0.3, 0.04), T.mat_flat("tube", (1, 1, 1), 0.3, 0, (0.95, 1.0, 0.95), 6))
A = bpy.data.lights.new("fluo", "AREA")
A.size, A.size_y = 6.0, 4.0
A.shape = "RECTANGLE"
A.energy = 900
A.color = (0.92, 1.0, 0.95)
T.link(bpy.data.objects.new("fluo", A)).location = (CX, 0.3, 2.9)

# ------------------------------------------------------------------ light presets (trench world)
sun = bpy.data.objects["sun"]
world = scene.world
bg = [n for n in world.node_tree.nodes if n.type == "BACKGROUND"][0]
PRESETS = {
    "dusk": dict(e=5.5, c=(1.0, 0.74, 0.5), w=0.5, d=(-0.85, 0.35, -0.3)),
    "evening": dict(e=3.2, c=(1.0, 0.6, 0.38), w=0.32, d=(-0.9, 0.3, -0.16)),
    "night": dict(e=0.7, c=(0.55, 0.65, 1.0), w=0.05, d=(0.3, 0.5, -0.8)),
    "golden": dict(e=6.0, c=(1.0, 0.68, 0.42), w=0.45, d=(-0.8, 0.5, -0.2)),
}


def light_key(t, name, interp="CONSTANT"):
    p = PRESETS[name]
    f = fr(t)
    sun.data.energy = p["e"]
    sun.data.color = p["c"]
    sun.rotation_euler = look_rot((0, 0, 0), p["d"])
    bg.inputs["Strength"].default_value = p["w"]
    sun.data.keyframe_insert("energy", frame=f)
    sun.data.keyframe_insert("color", frame=f)
    sun.keyframe_insert("rotation_euler", frame=f)
    bg.inputs["Strength"].keyframe_insert("default_value", frame=f)


def custom_light(t, e, c, w, d):
    f = fr(t)
    sun.data.energy, sun.data.color = e, c
    sun.rotation_euler = look_rot((0, 0, 0), d)
    bg.inputs["Strength"].default_value = w
    sun.data.keyframe_insert("energy", frame=f)
    sun.data.keyframe_insert("color", frame=f)
    sun.keyframe_insert("rotation_euler", frame=f)
    bg.inputs["Strength"].keyframe_insert("default_value", frame=f)


# ------------------------------------------------------------------ the film
T_ = {s["id"]: s for s in WORDS["segments"]}
TOM = (0.0, YB - 0.05, F)
FRITZ_PEEK = (3.0, YG + 0.55, 0.05)


def flat_spot(cx, cy):
    best = None
    for dx in [i * 0.5 for i in range(-16, 17)]:
        for dy in [i * 0.5 for i in range(-8, 9)]:
            x, y = cx + dx, cy + dy
            ok = all(math.hypot(x - c[0], y - c[1]) > c[2] * 1.7 + 1.5 for c in T.CRATERS)
            if ok and abs(y - 5) > 1.5 and abs(y - 23) > 1.5:
                dd = dx * dx + dy * dy
                if best is None or dd < best[0]:
                    best = (dd, x, y)
    return best[1], best[2]


MX, MY = flat_spot(0, 14)
MZ = gh(MX, MY)

# cut times (anchored to the voice words)
def seg_start(seg_id):
    return T_[seg_id]["words"][0]["s"] - 0.12


SHOT_ORDER = [
    ("s01_hook", 0.0),
    ("s03_map", word_t("hook", "and", 1) - 0.1),
    ("s04_orders", seg_start("orders")),
    ("s05_food", seg_start("food")),
    ("s06_nofire", word_t("food", "and") - 0.1),
    ("s07_guns", seg_start("guns")),
    ("s08_watch", word_t("guns", "so") - 0.1),
    ("s09_sniper", word_t("guns", "and") - 0.1),
    ("s10_prove", word_t("guns", "just") - 0.1),
    ("s11_shell", seg_start("shell")),
    ("s12_sorry", word_t("shell", "and") - 0.1),
    ("s15_dilemma", seg_start("dilemma")),
    ("s16_days", word_t("dilemma", "but") - 0.1),
    ("s17a_fire", word_t("dilemma", "so") - 0.1),
    ("s17b_back", word_t("dilemma", "they") - 0.1),
    ("s17_exchange", word_t("dilemma", "and") - 0.1),
    ("s21_rules", seg_start("rule")),
    ("s13_hq", seg_start("generals")),
    ("s14a_raid", seg_start("raids")),
    ("s14b_raid", word_t("raids", "and") - 0.1),
    ("s22_end", seg_start("callback")),
    ("s23_hq_end", word_t("callback", "it") - 0.1),
]
C = [round(t, 3) for _, t in SHOT_ORDER] + [WORDS["total"]]
T0 = {n: C[i] for i, (n, _) in enumerate(SHOT_ORDER)}
T1 = {n: C[i + 1] for i, (n, _) in enumerate(SHOT_ORDER)}

# ------------------------------------------------------------------ crowds (both armies, for the wide shots)
CROWD_MATS = {}
CROWD_ME = None


def crowd_mat(name):
    if name not in CROWD_MATS:
        m, nt, bsdf = T.nodes_mat("crowd_" + name)
        ta = nt.nodes.new("ShaderNodeTexImage")
        ta.image = img(os.path.join(CH, name + ".png"))
        nt.links.new(ta.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(ta.outputs["Color"], bsdf.inputs["Emission Color"])
        nt.links.new(ta.outputs["Alpha"], bsdf.inputs["Alpha"])
        bsdf.inputs["Emission Strength"].default_value = 0.25
        bsdf.inputs["Roughness"].default_value = 0.9
        m.surface_render_method = "DITHERED"
        CROWD_MATS[name] = m
    return CROWD_MATS[name]


def extra(name, loc, ranges, mirror=False, scale=1.0):
    """static crowd card, visible in the given list of (t0, t1)."""
    global CROWD_ME
    if CROWD_ME is None:
        CROWD_ME = T.card_mesh()
        CROWD_ME.materials.append(crowd_mat(name))
    ob = T.link(bpy.data.objects.new("crowd_" + name, CROWD_ME), T.C_CHARS)
    ob.material_slots[0].link = "OBJECT"
    ob.material_slots[0].material = crowd_mat(name)
    ob.location = loc
    ob.scale = (-scale if mirror else scale, scale, scale)
    con = ob.constraints.new("LOCKED_TRACK")
    con.target = CAMDIR
    con.track_axis = "TRACK_NEGATIVE_Y"
    con.lock_axis = "LOCK_Z"
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=1)
    for t0, t1 in ranges:
        ob.hide_render = False
        ob.keyframe_insert("hide_render", frame=fr(t0))
        ob.hide_render = True
        ob.keyframe_insert("hide_render", frame=fr(t1))
    set_interp(ob, "CONSTANT", "hide_render")
    return ob


def build_crowds(ranges_line, ranges_mugs, skip_x=()):
    """soldiers along both firesteps + reserve groups behind each line.
    ranges_line: shots with the normal (watchful) crowd; ranges_mugs: shots where everyone raises a mug."""
    rnd = random.Random(7)
    step_z = T.FLOOR + 0.59
    t_pool = ["tommy_rifle", "tommy_idle", "tommy_rifle", "tommy_watch", "tommy_mess", "tommy_idle", "tommy_rifle"]
    f_pool = ["fritz_peek", "fritz_rifle_angry", "fritz_idle", "fritz_peek", "fritz_pot", "fritz_idle"]
    lines = [(YB + (T.HALF_W - 0.3), t_pool, "tommy_mug"), (YG - (T.HALF_W - 0.3), f_pool, "fritz_mug")]
    for y, pool, mug in lines:
        x = -12.5 + rnd.uniform(0, 0.6)
        while x < 12.5:
            if not any(a <= x <= b for a, b in skip_x):
                name = rnd.choice(pool)
                loc = (x, y + rnd.uniform(-0.08, 0.08), step_z + rnd.uniform(-0.04, 0.06))
                mir = rnd.random() < 0.45
                extra(name, loc, ranges_line, mir, rnd.uniform(0.95, 1.04))
                extra(mug, loc, ranges_mugs, mir, rnd.uniform(0.95, 1.04))
            x += rnd.uniform(1.0, 1.6)
    # each army's reserve company standing in loose ranks on open ground behind its line
    masses = [((-7.5, 7.5), (YB - 6.8, YB - 2.3), t_pool, "tommy_mug"),
              ((-7.5, 7.5), (YG + 2.3, YG + 6.8), f_pool, "fritz_mug")]
    for (x0, x1), (y0, y1), pool, mug in masses:
        yy = y0
        while yy <= y1:
            xx = x0 + rnd.uniform(0, 0.5)
            while xx <= x1:
                x, y = xx + rnd.uniform(-0.2, 0.2), yy + rnd.uniform(-0.25, 0.25)
                if rnd.random() < 0.85:
                    name = rnd.choice([q for q in pool if "peek" not in q])
                    mir = rnd.random() < 0.5
                    loc = (x, y, gh(x, y) - 0.03)
                    extra(name, loc, ranges_line, mir, rnd.uniform(0.95, 1.05))
                    extra(mug, loc, ranges_mugs, mir, rnd.uniform(0.95, 1.05))
                xx += rnd.uniform(1.0, 1.35)
            yy += 1.15

# 1 hook: crane from the British company, over no man's land, to the German company
a, b = T0["s01_hook"], T1["s01_hook"]
shot("s01_hook", a, b, [(0, (2.5, -12.5, 3.6), (0.0, -3.5, 0.6), 3.0, 22),
                        (0.5, (1.5, -2.0, 7.5), (0.3, 16.0, -0.5), 2.0, 22),
                        (1, (0.8, 15.0, 5.5), (0.5, 32.0, 0.3), 1.0, 24)])
card("tommy_rifle", (-3.2, YB + 0.15, F), a, b)
sm1 = seq_card("smoke", 24, (-9, 17, gh(-9, 17) - 0.2), 0, 6.0, loop=True, emit=0.1, aspect=0.5, alpha_mult=0.6)
visible(sm1, 1, fr(b))

# 2 "...and spent months trying very hard not to kill each other": reverse overview from behind the German line
a, b = T0["s03_map"], T1["s03_map"]
shot("s03_map", a, b, [(0, (-3.0, 42.0, 15.0), (0.0, 13.0, -2.0), -4, 20),
                       (1, (-2.0, 40.0, 13.0), (0.0, 12.0, -2.0), -2, 20)])

# 3 orders
a, b = T0["s04_orders"], T1["s04_orders"]
shot("s04_orders", a, b, [(0, (3.3, 0.25, F + 0.35), (0.3, 0.0, F + 1.25), -4, 24),
                          (1, (2.8, 0.2, F + 0.4), (0.3, 0.0, F + 1.25), -5, 24)],
     fstop=2.8, focus=(0.8, 0.1, F + 1.2))
card("officer_point", (0.8, 0.12, F), a, b)
card("tommy_rifle", (-0.5, -0.25, F), a, word_t("orders", "shoot"))
card("tommy_rifle_angry", (-0.5, -0.25, F), word_t("orders", "shoot"), b)

# 4 food in the british trench
a, b = T0["s05_food"], T1["s05_food"]
p0, p1 = (-4.6, 0.0, F), (-1.4, 0.0, F)
shot("s05_food", a, b, [(0, (1.6, 0.25, F + 0.5), (-3.2, 0.0, F + 1.1), -3, 26),
                        (1, (1.2, 0.2, F + 0.5), (-1.2, 0.0, F + 1.1), -4, 26)],
     fstop=2.8, focus=(-2.6, 0, F + 1.1))
card("tommy_mess", p0, a, b, path=[(a, p0), (b, p1)], bob=0.03)
stm = seq_card("steam", 24, (0, 0, 0), a, 0.9, loop=True, emit=0.6, aspect=0.5, alpha_mult=0.8)
for ff in range(fr(a), fr(b)):
    pp = lerp_path([(a, p0), (b, p1)], (ff - 1) / FPS)
    stm.location = (pp[0], pp[1] - 0.05, pp[2] + 0.66)
    stm.keyframe_insert("location", frame=ff)
visible(stm, fr(a), fr(b))

# 5 nobody shot at the food: fritz strolls with his pot in plain view
a, b = T0["s06_nofire"], T1["s06_nofire"]
fy = YG - 2.4
q0, q1 = (-0.6, fy, gh(-0.6, fy)), (1.4, fy, gh(1.4, fy))
shot("s06_nofire", a, b, [(0, (-1.4, 0.8, 1.45), (0.2, fy, gh(0.2, fy) + 1.0), 2, 110),
                          (1, (-1.35, 0.85, 1.46), (0.6, fy, gh(0.6, fy) + 1.0), 2.5, 125)],
     fstop=2.0, focus=(0.4, fy, 1.0))
card("fritz_pot", q0, a, b, path=[(a, q0), (b, q1)], bob=0.03)
stm2 = seq_card("steam", 24, (0, 0, 0), a, 0.9, loop=True, emit=0.6, aspect=0.5, alpha_mult=0.8)
for ff in range(fr(a), fr(b)):
    pp = lerp_path([(a, q0), (b, q1)], (ff - 1) / FPS)
    stm2.location = (pp[0], pp[1] - 0.05, pp[2] + 0.66)
    stm2.keyframe_insert("location", frame=ff)
visible(stm2, fr(a), fr(b))

# 6 the guns hit the same empty field at the same time
a, b = T0["s07_guns"], T1["s07_guns"]
shot("s07_guns", a, b, [(0, (-2.0, 1.0, 1.7), (0.0, 14.0, 0.2), 0, 30),
                        (1, (-1.8, 1.4, 1.65), (0.2, 14.0, 0.2), 1.5, 32)])
for (bx, by), w in (((-3.5, 13.0), ("guns", "hit")), ((3.0, 16.0), ("guns", "time"))):
    boom((bx, by, gh(bx, by) - 0.3), word_t(*w), 6.5)

# 7 ...so regularly the British set their watches by it
a, b = T0["s08_watch"], T1["s08_watch"]
shot("s08_watch", a, b, [(0, (1.7, 0.25, F + 0.55), (0.0, 0.0, F + 1.3), -4, 30),
                         (1, (1.25, 0.2, F + 0.6), (0.0, 0.0, F + 1.35), -5, 34)],
     fstop=2.4, focus=(0, 0, F + 1.3))
w_ = card("tommy_watch", TOM, a, b)
hop(w_, word_t("guns", "by") + 0.05, -0.04, 0.3)
flash_light((-3, 12, 4), word_t("guns", "by"), 30000, (1, 0.6, 0.3), 0.5, 2)
CUES.append((word_t("guns", "by"), "boom_far", 0.6))
CUES.append((a + 0.1, "tick", 0.6))

# 8 snipers hit the same spot on a wall
a, b = T0["s09_sniper"], T1["s09_sniper"]
TW = (WALL_X - 0.1, -0.15, F)
shot("s09_sniper", a, b, [(0, (-5.0, 0.6, -0.8), (-7.5, -0.55, -0.05), 3, 17),
                          (1, (-5.3, 0.58, -0.75), (-7.5, -0.55, 0.0), 3.5, 18)])
t_hitw = word_t("guns", "hit", 1)
idle_wall = card("tommy_idle", TW, a, t_hitw + 0.05)
card("tommy_wide", TW, t_hitw + 0.05, T1["s10_prove"] + 0.01)
hits = [word_t("guns", "spot"), word_t("guns", "over"), word_t("guns", "and", 1), word_t("guns", "over", 1), t_hitw]
rnd = random.Random(4)
for k, ht in enumerate(hits):
    puff(SPOT, ht, 0.55)
    bpy.ops.mesh.primitive_circle_add(vertices=10, radius=0.03, fill_type="NGON",
                                      location=(SPOT[0] + rnd.uniform(-0.04, 0.04), SPOT[1] - 0.005,
                                                SPOT[2] + rnd.uniform(-0.04, 0.04)),
                                      rotation=(math.radians(90), 0, 0))
    hole = bpy.context.active_object
    hole.data.materials.append(M_HOLE)
    hole.hide_render = True
    hole.keyframe_insert("hide_render", frame=1)
    hole.hide_render = False
    hole.keyframe_insert("hide_render", frame=fr(ht) + 1)
    set_interp(hole, "CONSTANT")

# 9 just to show they could have hit you
a, b = T0["s10_prove"], T1["s10_prove"]
shot("s10_prove", a, b, [(0, (-5.7, 0.62, -0.95), (-7.45, -0.6, -0.2), 4, 21),
                         (1, (-5.9, 0.6, -0.92), (-7.45, -0.6, -0.15), 4.5, 23)],
     fstop=3.5, focus=(-7.5, -0.15, F + 1.4))

# 10 a shell lands in the british trench
a, b = T0["s11_shell"], T1["s11_shell"]
TS = (3.6, 0.0, F)
t_land = word_t("shell", "landed")
shot("s11_shell", a, b, [(0, (6.3, 0.22, F + 0.6), (3.4, 0.0, F + 1.1), -3, 26),
                         (1, (6.0, 0.2, F + 0.62), (3.4, 0.0, F + 1.1), -4, 26)],
     shake=[(t_land, 0.9, 0.06)])
card("tommy_idle", TS, a, t_land + 0.15)
soot = card("tommy_soot", TS, t_land + 0.15, b)
hop(soot, t_land + 0.15, 0.18, 0.35)
boom((1.4, 0.0, F), t_land, 4.0, 9000, 1.3)
sm2 = seq_card("smoke", 24, (1.4, 0.0, F), t_land + 0.4, 3.0, loop=True, emit=0.1, aspect=0.5, alpha_mult=0.7)
visible(sm2, fr(t_land + 0.4), fr(b))

# 11 a german climbs up and apologises
a, b = T0["s12_sorry"], T1["s12_sorry"]
PX, PY = 1.0, YG - 1.25
pz = max(gh(PX, PY), gh(PX, YG - T.HALF_W)) + 0.62
t_bl = word_t("shell", "artillery's")
shot("s12_sorry", a, b, [(0, (-0.8, 0.8, 1.5), (PX, PY, pz + 1.0), 1.5, 95),
                         (1, (-0.75, 0.85, 1.52), (PX, PY, pz + 1.05), 2.0, 110)],
     fstop=2.2, focus=(PX, PY, pz + 1))
card("fritz_cup", (PX, PY, pz), a, t_bl)
card("fritz_pointback", (PX, PY, pz), t_bl, b)

# 12 the dilemma: two soldiers meet in no man's land
a, b = T0["s15_dilemma"], T1["s15_dilemma"]
t_bet = word_t("dilemma", "shooting")
shot("s15_dilemma", a, b, [(0, (MX, MY - 4.4, MZ + 1.25), (MX, MY, MZ + 1.0), 0, 30),
                           (1, (MX, MY - 3.7, MZ + 1.2), (MX, MY, MZ + 1.0), 1.5, 30)],
     fstop=4.0, focus=(MX, MY, MZ + 1))
card("tommy_idle", (MX - 0.85, MY, MZ), a, t_bet)
card("fritz_idle", (MX + 0.85, MY, MZ), a, t_bet)
card("tommy_sly", (MX - 0.85, MY, MZ), t_bet, b)
card("fritz_sly", (MX + 0.85, MY, MZ), t_bet, b)

# 13 ...woke up facing each other every single day: time-lapse
a, b = T0["s16_days"], T1["s16_days"]
shot("s16_days", a, b, [(0, (-8.0, -11.0, 9.0), (0.5, 12.0, -1.0), 0, 22),
                        (1, (-6.0, -12.0, 10.0), (0.8, 12.0, -1.0), 0, 22)])
card("fritz_peek", FRITZ_PEEK, a, b)

# 14 fire today (british open up) -> they fire back tomorrow (german reply) -> hold fire, so do they (quiet wide)
a, b = T0["s17a_fire"], T1["s17a_fire"]
shot("s17a_fire", a, b, [(0, (2.4, 0.15, F + 0.35), (-0.4, 0.2, F + 1.4), -5, 22),
                         (1, (2.1, 0.12, F + 0.4), (-0.4, 0.2, F + 1.45), -6, 22)],
     shake=[(word_t("dilemma", "fire"), 0.4, 0.03)])
card("tommy_rifle_angry", (-0.9, -0.15, F), a, b)
card("tommy_rifle_angry", (0.4, 0.62, F + 0.46), a, b, seed=2)
t_f = word_t("dilemma", "fire")
muzzle((0.62, 0.7, F + 0.46 + 1.5), t_f, 0.9, 0.7)
muzzle((-0.68, -0.05, F + 1.5), t_f + 0.12, 0.9, 0.6)
a, b = T0["s17b_back"], T1["s17b_back"]
shot("s17b_back", a, b, [(0, (-1.2, 0.85, 1.5), (0.5, 22.0, 0.4), 0, 40),
                         (1, (-1.1, 1.0, 1.52), (0.6, 22.0, 0.45), 1, 44)])
card("fritz_rifle_angry", (0.9, YG - 0.2, -0.45), a, b)
t_fb = word_t("dilemma", "fire", 1)
for k, x in enumerate((-2.5, 0.2, 2.8)):
    muzzle((x, YG - 1.3, gh(x, YG - 1.3) + 0.95), t_fb + 0.1 + k * 0.12, 0.9, 0.5)
a, b = T0["s17_exchange"], T1["s17_exchange"]
shot("s17_exchange", a, b, [(0, (1.8, -6.5, 5.2), (0.2, 16.0, -0.6), 2.0, 26),
                            (1, (1.3, -4.5, 5.0), (0.2, 18.0, -0.6), 1.0, 28)])

# 15 the strategy: be nice first, hit back once, then forgive
a, b = T0["s21_rules"], T1["s21_rules"]
t_nice, t_hit, t_forg = word_t("rule", "be"), word_t("rule", "hit"), word_t("rule", "then")
shot("s21_rules", a, b, [(0, (MX + 0.9, MY - 4.4, MZ + 1.0), (MX, MY, MZ + 1.0), 2, 30),
                         (1, (MX + 0.6, MY - 3.2, MZ + 0.95), (MX, MY, MZ + 1.0), 2.5, 30)],
     fstop=4.0, focus=(MX, MY, MZ + 1))
card("tommy_idle", (MX - 0.75, MY, MZ), a, t_nice)
card("fritz_idle", (MX + 0.85, MY, MZ), a, t_hit)
card("tommy_wave", (MX - 0.75, MY, MZ), t_nice, t_hit)
card("tommy_fists", (MX - 0.75, MY, MZ), t_hit, t_forg)
card("fritz_wide", (MX + 0.85, MY, MZ), t_hit, t_forg)
puff((MX + 0.6, MY - 0.05, MZ + 1.5), t_hit + 0.3, 0.6, 0.6)
card("tommy_shake", (MX - 0.6, MY, MZ), t_forg, b)
card("fritz_smile", (MX + 0.55, MY, MZ), t_forg, b)

# 16 the generals found out
a, b = T0["s13_hq"], T1["s13_hq"]
t_found = word_t("generals", "found")
shot("s13_hq", a, b, [(0, (HQ + 0.45, -2.9, 0.95), (HQ, 1.05, 1.45), -3, 26),
                      (1, (HQ + 0.3, -2.1, 1.0), (HQ, 1.05, 1.5), -4, 28)],
     fstop=2.8, focus=(HQ, 1.05, 1.4))
card("general_read", (HQ, 1.05, 0.0), a, t_found)
g_ = card("general_angry", (HQ, 1.05, 0.0), t_found, b)
hop(g_, t_found, 0.12, 0.3)
CUES.append((t_found, "sting", 0.7))

# 17/18 night raids
a, b = T0["s14a_raid"], T1["s14a_raid"]
t_kill, t_ans = word_t("raids", "kills"), word_t("raids", "answer")
shot("s14a_raid", a, b, [(0, (2.4, 0.15, F + 0.35), (-0.4, 0.2, F + 1.4), -5, 22),
                         (1, (2.0, 0.12, F + 0.4), (-0.4, 0.2, F + 1.45), -6, 22)])
card("tommy_rifle_angry", (-0.9, -0.15, F), a, b)
card("tommy_rifle_angry", (0.4, 0.62, F + 0.46), a, b, seed=1)
FL = point((0.0, 14.0, 18.0), 0, (1.0, 0.86, 0.6), 1.0)
c_end = T1["s14b_raid"]
for ff, e in ((1, 0), (fr(a) - 1, 0), (fr(a), 60000), (fr(b) - 1, 50000), (fr(b), 9000),
              (fr(c_end) - 6, 7000), (fr(c_end), 0)):
    FL.data.energy = e
    FL.data.keyframe_insert("energy", frame=ff)
set_interp(FL.data, "LINEAR")
FL.location = (0.0, 14.0, 18.0)
FL.keyframe_insert("location", frame=fr(a))
FL.location = (3.0, 12.0, 11.0)
FL.keyframe_insert("location", frame=fr(c_end))
CUES.append((a + 0.1, "flare", 0.6))
a, b = T0["s14b_raid"], T1["s14b_raid"]
shot("s14b_raid", a, b, [(0, (-1.2, 0.85, 1.5), (0.5, 22.0, 0.4), 0, 40),
                         (1, (-1.1, 1.0, 1.52), (0.6, 22.0, 0.45), 1, 44)])
for k, x in enumerate((-2.5, 0.2, 2.8)):
    muzzle((x, YG - 1.3, gh(x, YG - 1.3) + 0.95), t_kill + k * 0.12, 0.9)
card("fritz_rifle_angry", (0.9, YG - 0.2, -0.45), a, b)
boom((-1.5, YG - 2.6, gh(-1.5, YG - 2.6) - 0.2), t_ans, 5.5, 9000, 1.2)

# 19 the peace didn't die because the soldiers stopped trusting each other: mugs raised, crane out
a, b = T0["s22_end"], T1["s22_end"]
TM = (0.3, 0.62, F + 0.46)
shot("s22_end", a, b, [(0, (2.3, -0.35, F + 0.7), (0.3, 0.6, F + 1.75), -4, 24),
                       (0.45, (2.0, -3.0, 3.2), (0.6, 10.0, 0.6), -2, 24),
                       (1, (1.4, -9.5, 13.5), (0.5, 13.0, -1.0), 0, 24)])
card("tommy_mug", TM, a, b)
card("fritz_mug", (PX, PY, pz), a, b)
CUES.append((a + 0.6, "clink", 0.5))

# 20 it died because the men giving the orders never had to face the other side: the general, warm and safe
a, b = T0["s23_hq_end"], T1["s23_hq_end"]
shot("s23_hq_end", a, b, [(0, (HQ + 0.25, -1.4, 1.1), (HQ, 1.05, 1.45), -2, 30),
                          (1, (HQ + 0.6, -2.9, 1.05), (HQ, 1.05, 1.4), -3, 26)],
     fstop=2.8, focus=(HQ, 1.05, 1.4))
card("general_sly", (HQ, 1.05, 0.0), a, b)

# ------------------------------------------------------------------ crowds on the wide shots
build_crowds([(T0["s01_hook"], T1["s03_map"]), (T0["s06_nofire"], T1["s07_guns"]),
              (T0["s12_sorry"], T1["s12_sorry"]), (T0["s16_days"], T1["s17_exchange"])],
             [(T0["s22_end"], T1["s22_end"])],
             skip_x=((-0.7, 1.4), (-3.8, -2.6), (2.4, 3.6)))

# ------------------------------------------------------------------ lighting timeline
for nm, preset in (("s01_hook", "dusk"), ("s07_guns", "evening"), ("s09_sniper", "dusk"), ("s15_dilemma", "golden"),
                   ("s17a_fire", "golden"), ("s21_rules", "dusk"), ("s14a_raid", "night"), ("s22_end", "golden")):
    light_key(T0[nm], preset)
# time-lapse: two quick day/night cycles during s16
d0, d1 = T0["s16_days"], T1["s16_days"]
n = fr(d1) - fr(d0)
for k in range(0, n + 1, 2):
    u = k / n
    ang = u * 2 * 2 * math.pi
    el = math.sin(ang)
    d = (-math.cos(ang) * 0.9, 0.35, -max(0.08, el))
    day = max(0.0, el)
    custom_light(d0 + k / FPS, 0.8 + 6 * day, (1.0, 0.7 + 0.25 * day, 0.5 + 0.4 * day), 0.06 + 0.5 * day, d)
light_key(d1, "golden")
for idb in (sun, sun.data, world.node_tree):
    set_interp(idb, "CONSTANT")
for fc in fcurves_of(sun) + fcurves_of(sun.data) + fcurves_of(world.node_tree):
    for kp in fc.keyframe_points:
        if fr(d0) <= kp.co[0] < fr(d1):
            kp.interpolation = "LINEAR"

# ------------------------------------------------------------------ cards face the active camera
for cam, t0, t1 in SHOTS:
    for ff in range(fr(t0), fr(t1)):
        scene.frame_set(ff)
        CAMDIR.location = cam.matrix_world.translation
        CAMDIR.keyframe_insert("location", frame=ff)
set_interp(CAMDIR, "CONSTANT")
scene.camera = SHOTS[0][0]

# ------------------------------------------------------------------ render settings
r = scene.render
r.use_freestyle = False
scene.eevee.taa_render_samples = int(arg("--samples", 16))

json.dump({"fps": FPS, "frames": TOTAL_F, "cuts": C, "shots": T0,
           "cues": sorted([{"t": round(t, 3), "kind": k, "gain": g} for t, k, g in CUES], key=lambda c: c["t"])},
          open(os.path.join(ROOT, "renders", "cues.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "film.blend"))

if arg("--stills"):
    r.resolution_percentage = int(float(arg("--stills")) * 100)
    if arg("--frames"):
        frames = [int(x) for x in str(arg("--frames")).split(",")]
    else:
        frames = [fr((t0 + t1) / 2) for _, t0, t1 in SHOTS]
    os.makedirs(os.path.join(ROOT, "stills", "film"), exist_ok=True)
    for f in frames:
        scene.frame_set(f)
        r.filepath = os.path.join(ROOT, "stills", "film", f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
elif arg("--anim"):
    r.resolution_percentage = int(float(arg("--anim")) * 100)
    r.image_settings.file_format = "PNG"
    r.filepath = os.path.join(ROOT, "renders", "film", "f_")
    if arg("--range"):
        a, b = str(arg("--range")).split("-")
        scene.frame_start, scene.frame_end = int(a), int(b)
    bpy.ops.render.render(animation=True)
