# Headless Blender Christmas tree scene
# Usage: blender -b -P tree_scene.py -- [eevee|cycles|auto] [output.png]
import bpy
import bmesh
import math
import random
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
engine_pref = argv[0].lower() if len(argv) > 0 else "auto"
out_path = argv[1] if len(argv) > 1 else "christmas_tree.png"

random.seed(42)

# --- clean scene ---
bpy.ops.wm.read_homefile(use_empty=True)
scene = bpy.context.scene


def make_mat(name, color, rough=0.5, metal=0.0, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return m


green = make_mat("tree_green", (0.04, 0.30, 0.07), rough=0.9)
brown = make_mat("trunk_brown", (0.23, 0.11, 0.05), rough=0.9)
snow = make_mat("snow", (0.92, 0.94, 0.99), rough=0.55)
gold = make_mat("gold", (0.95, 0.72, 0.12), rough=0.25, metal=1.0,
                emit=(1.0, 0.75, 0.2), emit_strength=3.0)
orn_mats = [
    make_mat("orn_red", (0.75, 0.04, 0.04), rough=0.15),
    make_mat("orn_blue", (0.05, 0.18, 0.75), rough=0.15),
    make_mat("orn_gold", (0.95, 0.72, 0.12), rough=0.2, metal=1.0),
    make_mat("orn_purple", (0.45, 0.08, 0.6), rough=0.15),
]

# --- ground (snow) ---
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
ground = bpy.context.object
ground.data.materials.append(snow)

# --- trunk ---
bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=1.0, location=(0, 0, 0.5))
trunk = bpy.context.object
trunk.data.materials.append(brown)

# --- foliage: three stacked cones ---
tiers = [  # (base_radius, depth, base_z)
    (1.7, 1.7, 0.8),
    (1.3, 1.5, 1.9),
    (0.9, 1.4, 2.9),
]
for r, d, z in tiers:
    bpy.ops.mesh.primitive_cone_add(radius1=r, depth=d, vertices=48,
                                    location=(0, 0, z + d / 2))
    cone = bpy.context.object
    cone.data.materials.append(green)

# --- ornaments on cone surfaces ---
orn_r = 0.09
for r, d, z in tiers:
    apex = z + d
    n = 10
    for i in range(n):
        h = z + d * random.uniform(0.15, 0.85)
        surf_r = r * (apex - h) / d
        ang = random.uniform(0, 2 * math.pi)
        loc = (surf_r * math.cos(ang) * 1.02,
               surf_r * math.sin(ang) * 1.02,
               h)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=orn_r, segments=24,
                                             ring_count=16, location=loc)
        orn = bpy.context.object
        bpy.ops.object.shade_smooth()
        orn.data.materials.append(random.choice(orn_mats))

# --- star topper (5-point star, extruded, standing upright) ---
mesh = bpy.data.meshes.new("star")
bm = bmesh.new()
pts = 5
outer, inner = 0.38, 0.16
verts = []
for i in range(pts * 2):
    ang = i * math.pi / pts - math.pi / 2
    rad = outer if i % 2 == 0 else inner
    verts.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), 0)))
face = bm.faces.new(verts)
ret = bmesh.ops.extrude_face_region(bm, geom=[face])
new_verts = [v for v in ret["geom"] if isinstance(v, bmesh.types.BMVert)]
bmesh.ops.translate(bm, verts=new_verts, vec=(0, 0, 0.09))
bm.to_mesh(mesh)
bm.free()
star = bpy.data.objects.new("star", mesh)
scene.collection.objects.link(star)
star.data.materials.append(gold)
star.rotation_euler = (math.pi / 2, 0, math.radians(20))
star.location = (0, 0, 4.55)

# --- camera ---
bpy.ops.object.empty_add(location=(0, 0, 2.1))
target = bpy.context.object
bpy.ops.object.camera_add(location=(5.4, -5.4, 2.7))
cam = bpy.context.object
cam.data.lens = 45
con = cam.constraints.new(type="TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"
scene.camera = cam

# --- lights ---
world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.012, 0.02, 0.055, 1.0)  # night sky
bg.inputs[1].default_value = 1.0

bpy.ops.object.light_add(type="SUN", location=(6, -4, 9))
sun = bpy.context.object
sun.data.energy = 3.0
sun.data.angle = math.radians(4)
sun.rotation_euler = (math.radians(48), 0, math.radians(35))

bpy.ops.object.light_add(type="AREA", location=(3.5, -3.5, 3.0))
fill = bpy.context.object
fill.data.energy = 120
fill.data.size = 3.0
fill.data.color = (1.0, 0.85, 0.65)  # warm fill
con = fill.constraints.new(type="TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"

# --- render settings ---
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = out_path


def configure(engine):
    if engine == "EEVEE":
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        scene.eevee.taa_render_samples = 64
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 96
        scene.cycles.use_denoising = True
        scene.cycles.device = "CPU"


def render(engine):
    configure(engine)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_WITH", engine)


if engine_pref == "EEVEE":
    render("EEVEE")
elif engine_pref == "CYCLES":
    render("CYCLES")
else:  # auto: try EEVEE, fall back to Cycles CPU
    try:
        render("EEVEE")
    except Exception as e:
        print("EEVEE failed:", e, "-- falling back to Cycles CPU")
        render("CYCLES")