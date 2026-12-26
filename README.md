# Blender Xmas 2026

A cinematic, fully procedural Christmas tree scene for Blender 4.3 (Cycles CPU), evolved from a simple baseline script into a modular scene builder with a 16-bit EXR → OIDN → AgX → film-grain finishing pipeline.

![Final render](assets/tree_final.png)

*Final render — 1920×1080, Cycles CPU, 144 adaptive samples, 16-bit EXR, Intel OIDN denoise, AgX High Contrast, bloom/vignette, film grain.*

![Before / after](assets/before_after.png)

*Left: original `tree_scene.py` baseline. Right: final `cinematic_tree.py` pipeline.*

Everything is generated procedurally — no external models, textures or HDRIs.

## Repository layout

```
.
├── README.md
├── LICENSE
├── .gitignore
├── assets/
│   ├── tree_final.png        # final 1920×1080 render (screenshot of finished product)
│   ├── before_after.png      # baseline vs final comparison
│   └── christmas_tree.png    # original baseline render
└── scripts/
    ├── cinematic_tree.py     # main entry point: builds the scene, saves .blend, renders EXR
    ├── scene_lib.py          # shared color/vector/mesh/light helpers
    ├── materials.py          # all procedural node materials
    ├── tree_parts.py         # fir tree, needles, ornaments, fairy lights
    ├── decor_parts.py        # ribbon, star topper, tree skirt, wrapped gifts
    ├── room_parts.py         # room, window, curtains, exterior, rug, lamp, art, lights, camera
    ├── finish.py             # EXR → PFM → OIDN → bloom/vignette → AgX PNG (runs inside Blender)
    ├── post.py               # split-tone, sharpen, film grain (Pillow + numpy)
    └── tree_scene.py         # original standalone baseline script
```

Generated outputs (`renders/`, `*.blend`, `__pycache__/`) are git-ignored.

## Requirements

- **Blender 4.3+** (tested with 4.3.2, Cycles CPU, Linux aarch64; no GPU required)
- **numpy** importable from Blender's Python (e.g. `apt install python3-numpy`)
- **Intel Open Image Denoise** CLI (`oidnDenoise`, tested with v2.5.1) for `finish.py`:
  - either `oidnDenoise` on `PATH`,
  - or set `OIDN_BIN=/path/to/oidnDenoise`,
  - or place it at `tools/oidn/bin/oidnDenoise`.
- **Python 3 + numpy + Pillow** for `post.py`

## Quick start

```sh
# 1. Build the scene and render the 1920×1080 16-bit linear EXR (~11 min on 12 cores)
blender -b -P scripts/cinematic_tree.py -- final

# 2. Denoise + bloom + vignette + AgX display transform -> renders/tree_final_raw.png
blender -b -P scripts/finish.py -- renders/tree_final.exr renders/tree_final_raw.png

# 3. Split-tone + unsharp + film grain -> final PNG
python3 scripts/post.py renders/tree_final_raw.png renders/tree_final.png --grain 0.010 --sharpen 0.22
```

Outputs are written to the repository root:

- `christmas_tree_cinematic.blend`
- `renders/tree_final.exr`
- `renders/tree_final_raw.png`
- `renders/tree_final.png`

### Modes

`blender -b -P scripts/cinematic_tree.py -- [draft|preview|final]`

| Mode | Resolution | Samples | Adaptive | Needle density | Ornaments | Volume | Output |
|---|---:|---:|---:|---:|---:|---:|---|
| `draft` | 960×540 | 24 | 0.08 | 0.5 | 0.8× | off | `renders/tree_draft.exr` |
| `preview` | 1280×720 | 64 | 0.05 | 1.05 | 1.0× | 0.0010 | `renders/tree_preview.exr` |
| `final` | 1920×1080 | 144 | 0.025 | 1.3 | 1.08× | 0.0010 | `renders/tree_final.exr` |

Optional flags: `--out path.exr`, `--no-render`, `--no-volume`, `--density X`, `--samples N`, `--res WxH`.

`finish.py` flags: `--exposure`, `--look`, `--bloom`, `--threshold`, `--no-denoise`, `--no-bloom`, `--no-vignette`.

### Original baseline

```sh
blender -b -P scripts/tree_scene.py -- cycles assets/christmas_tree.png
```

`tree_scene.py` is the original standalone script: a simple three-cone tree with basic sphere ornaments, a flat star and Principled materials. It is independent of the cinematic pipeline and kept for reference/comparison.

## Rendering workflow

```mermaid
flowchart TD
    A["CLI: blender -b -P scripts/cinematic_tree.py -- mode ...<br/>options: --out, --no-render, --no-volume, --density, --samples, --res"] --> B["main(): empty Blender file + NightWorld<br/>rng seed 20251224"]
    B --> C["build_materials()<br/>needles, bark, ornaments, velvet, paper, wood, floor, rug, glass, ..."]
    C --> D["generate_tree(rng, mats, density)<br/>219 branches, ~148k needles, wood + trunk"]
    D --> E["add_ribbon(rng, ribbon mat)<br/>spiral centerline points"]
    E --> F["add_skirt() + add_star()"]
    F --> G["place_ornaments(rng, branches, ribbon_pts, camera)<br/>61 ornaments, 7 color classes"]
    G --> H["add_fairy_lights(rng, mats, density)<br/>spiral wire + 230 emission bulbs"]
    H --> I["add_gifts(rng, mats)<br/>7 wrapped gifts with bands + bows"]
    I --> J["add_rug() + add_room()<br/>floor, 4 walls, left window + mullions, glass, curtains"]
    J --> K["add_exterior()<br/>night backdrop, snow ground, frosted pines, house, bokeh, snowflakes"]
    K --> L["add_table_lamp() + add_artwork()"]
    L --> M["add_lights()<br/>KeyWarm, MoonWindow, MoonRim, MoonSnow, RimFire, FireLow, FillCool<br/>9 fairy points + StarGlow + LampPoint"]
    M --> N{"volume_density > 0 ?"}
    N -->|"yes"| O["add_volume()<br/>Principled Volume haze cube"]
    N -->|"no"| P["setup_camera()<br/>28.5 mm, f/2.0, DOF focus empty"]
    O --> P
    P --> Q["configure_render()<br/>Cycles CPU, adaptive samples, bounces, clamp, light tree<br/>16-bit OpenEXR ZIP, linear output"]
    Q --> R["save christmas_tree_cinematic.blend"]
    R --> S{"--no-render ?"}
    S -->|"yes"| Z["stop after build"]
    S -->|"no"| T["Cycles renders -> renders/tree_final.exr<br/>1920 x 1080, ~11 min"]
    T --> U["finish.py: load EXR via bpy -> linear numpy array<br/>write renders/tmp/color.pfm"]
    U --> V["oidnDenoise --hdr color.pfm -o denoised.pfm<br/>-q high --threads 12"]
    V --> W["read denoised.pfm -> FFT bloom, 4 scales<br/>strength 0.26, threshold 1.45 -> vignette 0.34"]
    W --> X["save_png(): Blender save_render<br/>AgX High Contrast, exposure 0.65 -> renders/tree_final_raw.png"]
    X --> Y["post.py: split-tone, saturation x1.045<br/>unsharp mask 0.22, film grain 0.010"]
    Y --> Z2["renders/tree_final.png"]
```

## Script relationships

```mermaid
flowchart TD
    subgraph ENTRY["Entry points"]
        TS["scripts/tree_scene.py<br/>original standalone script - 176 lines"]
        CT["scripts/cinematic_tree.py<br/>orchestrator - 197 lines"]
    end

    subgraph LIBS["Shared libraries"]
        SL["scripts/scene_lib.py - 287 lines<br/>colors, vectors, mesh builders, lights"]
        MAT["scripts/materials.py - 570 lines<br/>procedural shader node graphs"]
    end

    subgraph BUILD["Scene builder modules"]
        TP["scripts/tree_parts.py - 399 lines<br/>generate_tree · place_ornaments · add_fairy_lights"]
        DP["scripts/decor_parts.py - 254 lines<br/>add_ribbon · add_star · add_skirt · add_gifts"]
        RP["scripts/room_parts.py - 409 lines<br/>add_room · add_exterior · add_rug · add_table_lamp<br/>add_artwork · add_volume · add_lights · setup_camera"]
    end

    subgraph POST["Post-render pipeline"]
        FIN["scripts/finish.py - 165 lines<br/>Blender + numpy: EXR to PFM, OIDN, bloom, vignette, AgX PNG"]
        OIDN["oidnDenoise<br/>external OIDN v2.5.1 CLI"]
        POSTP["scripts/post.py - 56 lines<br/>Python + Pillow: split-tone, sharpen, grain"]
    end

    subgraph OUT["Artifacts"]
        ORIG["assets/christmas_tree.png<br/>original 1024 x 1024 preview"]
        BLEND["christmas_tree_cinematic.blend"]
        EXR["renders/tree_draft / tree_preview / tree_final .exr<br/>16-bit linear OpenEXR"]
        RAW["renders/tree_final_raw.png<br/>AgX display PNG"]
        FINAL["assets/tree_final.png<br/>1920 x 1080 final"]
    end

    TS -->|"renders baseline"| ORIG

    CT -->|"imports"| SL
    CT -->|"build_materials()"| MAT
    CT -->|"generate_tree, place_ornaments, add_fairy_lights"| TP
    CT -->|"add_ribbon, add_star, add_skirt, add_gifts"| DP
    CT -->|"add_room, add_exterior, add_rug, add_lights, setup_camera ..."| RP

    TP -->|"mesh builders"| SL
    TP -->|"ornament + emission mats"| MAT
    DP -->|"mesh builders"| SL
    DP -->|"Z_BOT, Z_TOP, radius_profile"| TP
    RP -->|"mesh builders"| SL
    RP -->|"material factories"| MAT
    RP -->|"Z_BOT, Z_TOP, radius_profile"| TP
    MAT -->|"hexc, rgb"| SL

    CT -->|"saves"| BLEND
    CT -->|"Cycles CPU render"| EXR
    EXR --> FIN
    FIN -->|"writes color.pfm + invokes"| OIDN
    OIDN -->|"denoised.pfm"| FIN
    FIN --> RAW
    RAW --> POSTP
    POSTP --> FINAL
```

## Scene and pipeline notes

- **Tree**: 23 tiers, 219 main branches with side twigs, ~148k needle quads with per-needle vertex-color variation, procedural bark and trunk.
- **Decorations**: 61 glass/velvet/gold ornaments in 7 color classes placed avoiding collisions and the ribbon; spiral wire with 230 emissive bulbs and 9 warm interior point lights; a gold-edged velvet ribbon; beveled gold star topper; velvet tree skirt with fur trim; 7 wrapped gifts with ribbon bands and bows.
- **Room**: walls, wainscot, chair rail, baseboards, a 6-pane left-wall window with glass, sill and velvet curtains; braided rug; pedestal side table with green ceramic lamp and books; framed procedural artwork; distant house with warm windows, frosted pine silhouettes, warm/cool bokeh spheres, snow ground and falling snow; subtle volumetric haze.
- **Lighting**: warm off-frame key, cool moon through the window (mullions cast shadows), cool rim/fill, warm fireplace rim and low fill, table lamp point, fairy points and star glow.
- **Camera**: 28.5 mm at f/2.0 with depth of field focused on the front of the tree.
- **Finishing**: 16-bit linear EXR → OIDN high-quality denoise → 4-scale FFT bloom + vignette → AgX High Contrast at exposure 0.65 → split-tone, saturation, unsharp mask and fine film grain.
- **Render cost**: final 1920×1080 frame took about 11 minutes on a 12-core ARM CPU with no GPU.

## Acknowledgements

- [Blender](https://www.blender.org/) — Cycles renderer and AgX view transform
- [Intel Open Image Denoise](https://www.openimagedenoise.org/) — denoising

All geometry, materials and lighting are procedural and generated by the scripts in this repository.

## License

MIT — see [LICENSE](LICENSE).
