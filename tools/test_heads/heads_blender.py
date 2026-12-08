"""(Studio 0.67, B13) Lifelike test heads with a known 3D shape, made with MakeHuman's MPFB add-on and rendered in
Cycles. Measuring only: nothing here is shipped. Run inside Blender:
    blender --background --python heads_blender.py -- <heads.json> <out folder>
heads.json: [{name, macro {gender, age, muscle, weight, proportions, height, race {asian, caucasian, african}},
              targets {target name: weight}, skin, eyes, brows, hair (or null), clothes (or null),
              light {key, fill, rim, warm, bg}, views [{name, yaw (degrees), lens (mm), dist (m), pitch (degrees)}]}]
Writes per head: <name>.f32 (the body's 13,380 points, metres, Blender's world axes), <name>_<view>.jpg and one
<name>.json (each view's camera: world-to-camera matrix and pixel intrinsics). Once: topology.json (the body's
triangles) next to them."""
import json, math, os, sys
import bpy
from mathutils import Matrix, Vector
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService
from bl_ext.user_default.mpfb.services.locationservice import LocationService

BODY = 13380   # (MakeHuman's base mesh: the body's own points come first, then the helpers)
W, H = 768, 1024
args = sys.argv[sys.argv.index("--") + 1:]
spec, out = json.load(open(args[0], encoding="utf-8")), args[1]
only = set(args[2:])
os.makedirs(out, exist_ok=True)
DATA = LocationService.get_user_data()


def asset(kind, name, ext):
    return os.path.join(DATA, kind, name, name + ext)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def points(base):
    """The body's points with every shape key mixed in and no modifiers (so helpers keep their place), world metres."""
    keep = [(m, m.show_viewport) for m in base.modifiers]
    for m, _ in keep:
        m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    ev = base.evaluated_get(dg)
    me = ev.to_mesh()
    mw = base.matrix_world
    pts = [mw @ me.vertices[i].co for i in range(BODY)]
    tris = None
    if not os.path.exists(os.path.join(out, "topology.json")):
        me.calc_loop_triangles()
        tris = [list(t.vertices) for t in me.loop_triangles if max(t.vertices) < BODY]
    ev.to_mesh_clear()
    for m, v in keep:
        m.show_viewport = v
    return pts, tris


def light(kind, loc, power, size, colour):
    d = bpy.data.lights.new(kind, "AREA")
    d.energy, d.size, d.color = power, size, colour
    o = bpy.data.objects.new(kind, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    return o


def aim(o, target):
    o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()


for h in spec:
    if only and h["name"] not in only:
        continue
    clear()
    sc = bpy.context.scene
    base = HumanService.create_human(macro_detail_dict=h["macro"])
    for t, w in h.get("targets", {}).items():
        p = TargetService.target_full_path(t)
        if p is None:
            raise SystemExit(f"no target {t}")
        TargetService.load_target(base, p, weight=w)
    HumanService.set_character_skin(asset("skins", h["skin"], ".mhmat"), base, skin_type="ENHANCED_SSS")
    HumanService.add_mhclo_asset(os.path.join(DATA, "eyes", "high-poly", "high-poly.mhclo"), base, asset_type="Eyes", subdiv_levels=0)
    HumanService.add_mhclo_asset(asset("eyebrows", h.get("brows", "eyebrow001"), ".mhclo"), base, asset_type="Eyebrows", subdiv_levels=0)
    HumanService.add_mhclo_asset(asset("eyelashes", "eyelashes01", ".mhclo"), base, asset_type="Eyelashes", subdiv_levels=0)
    if h.get("hair"):
        HumanService.add_mhclo_asset(asset("hair", h["hair"], ".mhclo"), base, asset_type="Hair", subdiv_levels=0)
    if h.get("clothes"):
        HumanService.add_mhclo_asset(asset("clothes", h["clothes"], ".mhclo"), base, asset_type="Clothes", subdiv_levels=0)
    bpy.context.view_layer.update()
    pts, tris = points(base)
    if tris is not None:
        json.dump({"tris": tris}, open(os.path.join(out, "topology.json"), "w"))
    import array
    array.array("f", [c for p in pts for c in p]).tofile(open(os.path.join(out, h["name"] + ".f32"), "wb"))
    # the head's middle and size from its own points: the top eighth of the body by height, in front of the neck
    zs = sorted(p.z for p in pts)
    top = zs[-1]
    headpts = [p for p in pts if p.z > top - 0.25]
    mid = sum(headpts, Vector()) / len(headpts)
    mid.z += 0.03   # (a little above the nose, so the hair has room)
    # lights (key from the left-front and above, fill from the right, rim behind), the background a plain colour
    L = h.get("light", {})
    key = light("key", mid + Vector((-1.2 * L.get("side", 1), -1.4, 0.9)), L.get("key", 120), 0.9, (1.0, 0.96, 0.9) if L.get("warm") else (1, 1, 1))
    fill = light("fill", mid + Vector((1.4, -1.1, 0.2)), L.get("fill", 45), 1.4, (1, 1, 1))
    rim = light("rim", mid + Vector((0.4, 1.4, 0.8)), L.get("rim", 60), 0.6, (1, 1, 1))
    for o in (key, fill, rim):
        aim(o, mid)
    world = bpy.data.worlds.new("w")
    sc.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = L.get("bg", [0.32, 0.33, 0.35])
    world.node_tree.nodes["Background"].inputs[0].default_value = (*bg, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    sc.render.engine = "CYCLES"
    sc.cycles.samples = h.get("samples", 96)
    sc.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev
            prefs.get_devices()
            for d in prefs.devices:
                d.use = d.type != "CPU"
            sc.cycles.device = "GPU"
            break
        except TypeError:
            continue
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 90
    sc.view_settings.view_transform = "AgX"
    cams = {}
    for v in h["views"]:
        cd = bpy.data.cameras.new(v["name"])
        cd.lens, cd.sensor_width, cd.sensor_fit = v["lens"], 36.0, "AUTO"
        cam = bpy.data.objects.new(v["name"], cd)
        sc.collection.objects.link(cam)
        yaw, pitch = math.radians(v.get("yaw", 0)), math.radians(v.get("pitch", 0))
        # the human faces -Y; the camera goes round the head (the same as the head turning the other way)
        cam.location = mid + Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch))) * v["dist"]
        aim(cam, mid)
        sc.camera = cam
        bpy.context.view_layer.update()
        sc.render.filepath = os.path.join(out, f"{h['name']}_{v['name']}.jpg")
        bpy.ops.render.render(write_still=True)
        f = cd.lens / 36.0 * max(W, H)   # (sensor fitted to the longer side)
        cams[v["name"]] = {"world_to_cam": [list(r) for r in cam.matrix_world.inverted()], "fx": f, "fy": f, "cx": W / 2, "cy": H / 2,
                           "w": W, "h": H, "yaw": v.get("yaw", 0), "pitch": v.get("pitch", 0), "lens": v["lens"], "dist": v["dist"]}
    json.dump({"name": h["name"], "spec": h, "mid": list(mid), "cams": cams}, open(os.path.join(out, h["name"] + ".json"), "w"), indent=1)
    print("made", h["name"], flush=True)
