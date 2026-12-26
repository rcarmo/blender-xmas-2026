"""Build and render the cinematic Christmas tree scene.

Usage:
  blender -b -P cinematic_tree.py -- [draft|preview|final] [--out path.exr] [--no-render]
"""
import sys
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy
import numpy as np

from scene_lib import rgb
from materials import (make_needle_mat, make_bark_mat, make_ribbon_edge_mat, make_velvet_mat,
                       make_fur_mat, make_star_mat, make_paper_mat, make_satin_mat,
                       make_wall_mat, make_trim_mat, make_wood_mat, make_floor_mat,
                       make_rug_mat, make_glass_mat, make_backdrop_mat, make_lamp_shade_mat,
                       make_canvas_mat, make_pine_mat, principled)
from tree_parts import generate_tree, place_ornaments, add_fairy_lights
from decor_parts import add_ribbon, add_star, add_skirt, add_gifts
from room_parts import (add_room, add_exterior, add_rug, add_table_lamp, add_artwork,
                        add_lights, setup_camera, add_volume)

MODES = {
    "draft": dict(res=(960, 540), samples=24, adaptive=0.08, density=0.5,
                  bulb_density=0.55, orn_scale=0.8, volume_density=0.0, name="tree_draft"),
    "preview": dict(res=(1280, 720), samples=64, adaptive=0.05, density=1.05,
                    bulb_density=0.9, orn_scale=1.0, volume_density=0.0010, name="tree_preview"),
    "final": dict(res=(1920, 1080), samples=144, adaptive=0.025, density=1.3,
                  bulb_density=1.0, orn_scale=1.08, volume_density=0.0010, name="tree_final"),
}


def build_materials():
    mats = {
        "needles": make_needle_mat(),
        "bark": make_bark_mat(),
        "ribbon": make_ribbon_edge_mat("RibbonVelvet", "#2c0508", "#9e7a38"),
        "skirt_velvet": make_velvet_mat("SkirtVelvet", "#3d060d", "#7a1a26"),
        "fur": make_fur_mat(),
        "star": make_star_mat(),
        "paper_red": make_paper_mat("PaperRed", "#7a1218", "plain"),
        "paper_green": make_paper_mat("PaperGreen", "#173d26", "plain"),
        "paper_cream": make_paper_mat("PaperCream", "#cdbfa3", "stripes", "#c99a3f"),
        "paper_navy": make_paper_mat("PaperNavy", "#141c3a", "dots", "#d4b05a"),
        "paper_kraft": make_paper_mat("PaperKraft", "#7a5433", "plain"),
        "ribbon_gold": make_satin_mat("RibbonGold", "#c99a3f", 0.24),
        "ribbon_cream": make_satin_mat("RibbonCream", "#d8cdb4", 0.30),
        "ribbon_red": make_satin_mat("RibbonRed", "#8a1620", 0.26),
        "ribbon_green": make_satin_mat("RibbonGreen", "#1e4a2e", 0.26),
        "wall": make_wall_mat(),
        "trim": make_trim_mat(),
        "wainscot": make_wood_mat("WainscotWood", "#2a180c", "#55331b", grain_scale=9.0,
                                  stretch=(6.0, 6.0, 0.6), rough=0.40, coat=0.25),
        "floor": make_floor_mat(),
        "rug": make_rug_mat(),
        "glass": make_glass_mat(),
        "backdrop": make_backdrop_mat(),
        "snow": principled("Snow", rgb("#6a7c9a"), rough=0.6, sheen=0.3)[0],
        "silhouette": principled("PineSilhouette", rgb("#0a141c"), rough=0.9)[0],
        "pine": make_pine_mat(),
        "curtain": make_velvet_mat("CurtainVelvet", "#103024", "#286448", rough=0.82),
        "lamp_shade": make_lamp_shade_mat(),
        "ceramic": principled("LampCeramic", rgb("#2f5a4a"), rough=0.15, coat=0.9)[0],
        "brass": principled("Brass", rgb("#b08a4a"), rough=0.26, metallic=1.0)[0],
        "book1": principled("Book1", rgb("#5a1a1e"), rough=0.6)[0],
        "book2": principled("Book2", rgb("#1e3a2e"), rough=0.6)[0],
        "book3": principled("Book3", rgb("#a09070"), rough=0.7)[0],
        "art_frame": make_wood_mat("ArtFrame", "#1e120a", "#3a2414", grain_scale=18.0,
                                   rough=0.35, coat=0.3),
        "canvas": make_canvas_mat(),
    }
    return mats


def configure_render(scene, cfg, out_exr):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = cfg["samples"]
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = cfg["adaptive"]
    try:
        scene.cycles.adaptive_min_samples = 16
    except Exception:
        pass
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 8.0
    scene.cycles.sample_clamp_direct = 0.0
    scene.cycles.use_light_tree = True
    scene.cycles.use_fast_gi = False
    scene.render.resolution_x = cfg["res"][0]
    scene.render.resolution_y = cfg["res"][1]
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '16'
    scene.render.image_settings.exr_codec = 'ZIP'
    scene.render.filepath = out_exr
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 0.6
    scene.view_settings.gamma = 1.0


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = "draft"
    out_exr = None
    do_render = True
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in MODES:
            mode = a
        elif a == "--out" and i + 1 < len(argv):
            out_exr = argv[i + 1]
            i += 1
        elif a == "--no-render":
            do_render = False
        elif a == "--no-volume":
            MODES[mode] = dict(MODES[mode]); MODES[mode]["volume_density"] = 0.0
        elif a == "--density" and i + 1 < len(argv):
            MODES[mode] = dict(MODES[mode]); MODES[mode]["density"] = float(argv[i + 1]); i += 1
        elif a == "--samples" and i + 1 < len(argv):
            MODES[mode] = dict(MODES[mode]); MODES[mode]["samples"] = int(argv[i + 1]); i += 1
        elif a == "--res" and i + 1 < len(argv):
            w_, h_ = argv[i + 1].lower().split("x")
            MODES[mode] = dict(MODES[mode]); MODES[mode]["res"] = (int(w_), int(h_)); i += 1
        i += 1
    cfg = MODES[mode]
    renders_dir = os.path.join(ROOT, "renders")
    os.makedirs(renders_dir, exist_ok=True)
    if out_exr is None:
        out_exr = os.path.join(renders_dir, cfg["name"] + ".exr")

    t0 = time.time()
    bpy.ops.wm.read_homefile(use_empty=True)
    scene = bpy.context.scene
    rng = np.random.default_rng(20251224)

    # world
    world = bpy.data.worlds.new("NightWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.004, 0.007, 0.014, 1.0)
    bg.inputs[1].default_value = 0.35

    mats = build_materials()
    print(f"[main] mode={mode} res={cfg['res']} samples={cfg['samples']}")

    tree = generate_tree(rng, mats, density=cfg["density"])
    ribbon_pts = add_ribbon(rng, mats["ribbon"])
    add_skirt(rng, mats["skirt_velvet"], mats["fur"])
    add_star(mats["star"])
    cam_pos = (2.05, -4.70, 1.50)
    place_ornaments(rng, tree["branches"], ribbon_pts, cam_pos, mats, count_scale=cfg["orn_scale"])
    add_fairy_lights(rng, mats, density=cfg["bulb_density"])
    add_gifts(rng, mats)
    add_rug(mats)
    add_room(mats)
    add_exterior(mats)
    add_table_lamp(mats)
    add_artwork(mats)
    add_lights(mats, fairy_count=9, rng=rng)
    if cfg.get("volume_density", 0.0) > 0.0:
        add_volume(cfg["volume_density"])
    setup_camera(loc=cam_pos, target=(-0.24, 0.0, 1.50),
                 focus_point=(-0.24, -0.80, 1.48), lens=28.5, fstop=2.0)

    configure_render(scene, cfg, out_exr)
    blend_path = os.path.join(ROOT, "christmas_tree_cinematic.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[main] build finished in {time.time() - t0:.1f}s, saved {blend_path}")
    if do_render:
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[main] rendered {out_exr} in {time.time() - t1:.1f}s")


if __name__ == "__main__":
    main()
