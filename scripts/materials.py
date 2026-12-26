"""Materials for the cinematic Christmas tree scene."""
import bpy
from scene_lib import hexc, rgb


def _new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes, nt.links


def _node(nodes, kind, loc=(0, 0), **props):
    n = nodes.new(kind)
    n.location = loc
    for k, v in props.items():
        setattr(n, k, v)
    return n


def _set(bsdf, **kw):
    for k, v in kw.items():
        bsdf.inputs[k].default_value = v


def principled(name, color, rough=0.5, metallic=0.0, coat=0.0, coat_rough=0.03,
               sheen=0.0, sheen_rough=0.5, sheen_tint=None, emission=None,
               emission_strength=0.0, spec=0.5, ior=1.5, transmission=0.0,
               subsurface=0.0, alpha=1.0):
    m, nt, nodes, links = _new(name)
    b = nodes["Principled BSDF"]
    _set(b, **{
        "Base Color": (*color, 1.0) if len(color) == 3 else color,
        "Roughness": rough,
        "Metallic": metallic,
        "IOR": ior,
        "Coat Weight": coat,
        "Coat Roughness": coat_rough,
        "Sheen Weight": sheen,
        "Sheen Roughness": sheen_rough,
        "Specular IOR Level": spec,
        "Transmission Weight": transmission,
        "Subsurface Weight": subsurface,
        "Alpha": alpha,
    })
    if sheen_tint is not None:
        b.inputs["Sheen Tint"].default_value = (*sheen_tint, 1.0) if len(sheen_tint) == 3 else sheen_tint
    if emission is not None:
        b.inputs["Emission Color"].default_value = (*emission, 1.0) if len(emission) == 3 else emission
        b.inputs["Emission Strength"].default_value = emission_strength
    return m, nt, nodes, links, b


# ----------------------------------------------------------------------------
# tree materials
# ----------------------------------------------------------------------------
def make_needle_mat():
    m, nt, nodes, links, b = principled("Needles", (0.03, 0.09, 0.025), rough=0.48, spec=0.45,
                                        coat=0.14, coat_rough=0.20)
    attr = _node(nodes, "ShaderNodeAttribute", (-620, 160), attribute_name="Col")
    links.new(attr.outputs["Color"], b.inputs["Base Color"])
    # brighten for translucency
    mul = _node(nodes, "ShaderNodeMixRGB", (-380, -120), blend_type='MULTIPLY')
    mul.inputs[0].default_value = 1.0
    links.new(attr.outputs["Color"], mul.inputs[1])
    mul.inputs[2].default_value = (0.95, 1.25, 0.8, 1.0)
    trans = _node(nodes, "ShaderNodeBsdfTranslucent", (-140, -160))
    links.new(mul.outputs[0], trans.inputs["Color"])
    mix = _node(nodes, "ShaderNodeMixShader", (120, 60))
    mix.inputs[0].default_value = 0.10
    links.new(b.outputs[0], mix.inputs[1])
    links.new(trans.outputs[0], mix.inputs[2])
    out = nodes["Material Output"]
    links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def make_bark_mat():
    m, nt, nodes, links, b = principled("Bark", (0.06, 0.032, 0.016), rough=0.85)
    tc = _node(nodes, "ShaderNodeTexCoord", (-900, 0))
    noise = _node(nodes, "ShaderNodeTexNoise", (-660, 60))
    noise.inputs["Scale"].default_value = 16.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.62
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = _node(nodes, "ShaderNodeValToRGB", (-420, 80))
    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[0].color = (*rgb("#24140b"), 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (*rgb("#5c3d24"), 1.0)
    links.new(noise.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = _node(nodes, "ShaderNodeBump", (-140, -180))
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.02
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_ornament_mat(name, color_hex, metallic=0.0, rough=0.08, coat=1.0,
                      sheen=0.0, spec=0.6):
    m, nt, nodes, links, b = principled(name, rgb(color_hex), rough=rough, metallic=metallic,
                                        coat=coat, coat_rough=0.02, sheen=sheen, spec=spec)
    # very subtle surface ripple so reflections are not perfectly CG
    tc = _node(nodes, "ShaderNodeTexCoord", (-720, -240))
    noise = _node(nodes, "ShaderNodeTexNoise", (-500, -240))
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 2.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = _node(nodes, "ShaderNodeBump", (-260, -220))
    bump.inputs["Strength"].default_value = 0.035
    bump.inputs["Distance"].default_value = 0.002
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Coat Normal"])
    return m


def make_emission_mat(name, color_hex, strength):
    m, nt, nodes, links = _new(name)
    nodes.remove(nodes["Principled BSDF"])
    em = _node(nodes, "ShaderNodeEmission", (-160, 0))
    em.inputs["Color"].default_value = (*rgb(color_hex), 1.0)
    em.inputs["Strength"].default_value = strength
    links.new(em.outputs[0], nodes["Material Output"].inputs["Surface"])
    return m


def make_star_mat():
    m, nt, nodes, links, b = principled("StarGold", rgb("#ffb233"), rough=0.16, metallic=0.85,
                                        coat=0.4, emission=rgb("#ff9e22"), emission_strength=1.8)
    return m


def make_velvet_mat(name, color_hex, sheen_tint_hex=None, rough=0.82):
    tint = rgb(sheen_tint_hex) if sheen_tint_hex else rgb(color_hex)
    tint = tuple(min(1.0, c * 2.2 + 0.02) for c in tint)
    m, nt, nodes, links, b = principled(name, rgb(color_hex), rough=rough, sheen=1.0,
                                        sheen_rough=0.35, sheen_tint=tint, spec=0.25)
    tc = _node(nodes, "ShaderNodeTexCoord", (-700, -220))
    noise = _node(nodes, "ShaderNodeTexNoise", (-480, -220))
    noise.inputs["Scale"].default_value = 320.0
    noise.inputs["Detail"].default_value = 2.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = _node(nodes, "ShaderNodeBump", (-240, -200))
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.0008
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_ribbon_edge_mat(name, velvet_hex, gold_hex):
    """Velvet ribbon with thin metallic gold edges, driven by UV.x."""
    m, nt, nodes, links = _new(name)
    nodes.remove(nodes["Principled BSDF"])
    vel = _node(nodes, "ShaderNodeBsdfPrincipled", (-360, 260))
    _set(vel, **{"Base Color": (*rgb(velvet_hex), 1.0), "Roughness": 0.84,
                 "Sheen Weight": 0.8, "Sheen Roughness": 0.32, "Specular IOR Level": 0.22})
    vel.inputs["Sheen Tint"].default_value = (0.28, 0.05, 0.07, 1.0)
    gold = _node(nodes, "ShaderNodeBsdfPrincipled", (-360, -180))
    _set(gold, **{"Base Color": (*rgb(gold_hex), 1.0), "Roughness": 0.22,
                  "Metallic": 1.0, "Coat Weight": 0.2})
    uv = _node(nodes, "ShaderNodeUVMap", (-720, 200), uv_map="UVMap")
    sep = _node(nodes, "ShaderNodeSeparateXYZ", (-520, 200))
    links.new(uv.outputs[0], sep.inputs[0])
    lt = _node(nodes, "ShaderNodeMath", (-320, 240), operation='LESS_THAN')
    lt.inputs[1].default_value = 0.12
    links.new(sep.outputs[0], lt.inputs[0])
    gt = _node(nodes, "ShaderNodeMath", (-320, 120), operation='GREATER_THAN')
    gt.inputs[1].default_value = 0.88
    links.new(sep.outputs[0], gt.inputs[0])
    mx = _node(nodes, "ShaderNodeMath", (-140, 180), operation='MAXIMUM')
    links.new(lt.outputs[0], mx.inputs[0])
    links.new(gt.outputs[0], mx.inputs[1])
    mix = _node(nodes, "ShaderNodeMixShader", (80, 80))
    links.new(mx.outputs[0], mix.inputs[0])
    links.new(vel.outputs[0], mix.inputs[1])
    links.new(gold.outputs[0], mix.inputs[2])
    out = nodes["Material Output"]
    out.location = (320, 80)
    links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def make_satin_mat(name, color_hex, rough=0.28):
    m, nt, nodes, links, b = principled(name, rgb(color_hex), rough=rough, sheen=0.6,
                                        sheen_rough=0.3, coat=0.25, spec=0.5)
    tc = _node(nodes, "ShaderNodeTexCoord", (-700, -220))
    noise = _node(nodes, "ShaderNodeTexNoise", (-480, -220))
    noise.inputs["Scale"].default_value = 420.0
    noise.inputs["Detail"].default_value = 2.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = _node(nodes, "ShaderNodeBump", (-240, -200))
    bump.inputs["Strength"].default_value = 0.1
    bump.inputs["Distance"].default_value = 0.0006
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


# ----------------------------------------------------------------------------
# room materials
# ----------------------------------------------------------------------------
def make_wall_mat():
    m, nt, nodes, links, b = principled("WallPlaster", rgb("#36433f"), rough=0.88)
    tc = _node(nodes, "ShaderNodeTexCoord", (-900, 0))
    noise = _node(nodes, "ShaderNodeTexNoise", (-660, 80))
    noise.inputs["Scale"].default_value = 2.4
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.6
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = _node(nodes, "ShaderNodeValToRGB", (-420, 100))
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (*rgb("#263431"), 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (*rgb("#394843"), 1.0)
    links.new(noise.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    noise2 = _node(nodes, "ShaderNodeTexNoise", (-660, -220))
    noise2.inputs["Scale"].default_value = 28.0
    noise2.inputs["Detail"].default_value = 5.0
    links.new(tc.outputs["Object"], noise2.inputs["Vector"])
    bump = _node(nodes, "ShaderNodeBump", (-380, -220))
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.008
    links.new(noise2.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_trim_mat():
    m, nt, nodes, links, b = principled("TrimCream", rgb("#b7ac96"), rough=0.42, coat=0.15,
                                        coat_rough=0.15)
    tc = _node(nodes, "ShaderNodeTexCoord", (-760, -160))
    noise = _node(nodes, "ShaderNodeTexNoise", (-540, -160))
    noise.inputs["Scale"].default_value = 120.0
    noise.inputs["Detail"].default_value = 3.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = _node(nodes, "ShaderNodeBump", (-300, -160))
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.001
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_wood_mat(name, dark_hex="#2c1a0e", light_hex="#5c3a20", grain_scale=14.0,
                  stretch=(1.0, 1.0, 1.0), rough=0.45, coat=0.25):
    m, nt, nodes, links, b = principled(name, rgb(light_hex), rough=rough, coat=coat,
                                        coat_rough=0.12)
    tc = _node(nodes, "ShaderNodeTexCoord", (-960, 0))
    mp = _node(nodes, "ShaderNodeMapping", (-760, 0))
    mp.inputs["Scale"].default_value = stretch
    links.new(tc.outputs["Object"], mp.inputs["Vector"])
    noise = _node(nodes, "ShaderNodeTexNoise", (-540, 60))
    noise.inputs["Scale"].default_value = grain_scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.62
    noise.inputs["Distortion"].default_value = 0.6
    links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    ramp = _node(nodes, "ShaderNodeValToRGB", (-320, 80))
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (*rgb(dark_hex), 1.0)
    ramp.color_ramp.elements[1].position = 0.74
    ramp.color_ramp.elements[1].color = (*rgb(light_hex), 1.0)
    links.new(noise.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = _node(nodes, "ShaderNodeBump", (-120, -180))
    bump.inputs["Strength"].default_value = 0.15
    bump.inputs["Distance"].default_value = 0.004
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_floor_mat():
    m, nt, nodes, links, b = principled("FloorOak", rgb("#3a2415"), rough=0.3, coat=0.25,
                                        coat_rough=0.08, spec=0.5)
    tc = _node(nodes, "ShaderNodeTexCoord", (-1100, 0))
    mp = _node(nodes, "ShaderNodeMapping", (-900, 80))
    mp.inputs["Scale"].default_value = (1.0 / 0.17, 1.0 / 1.5, 1.0)
    links.new(tc.outputs["Object"], mp.inputs["Vector"])
    brick = _node(nodes, "ShaderNodeTexBrick", (-660, 140))
    brick.offset = 0.5
    brick.offset_frequency = 2
    brick.squash = 1.0
    brick.squash_frequency = 2
    brick.inputs["Color1"].default_value = (*rgb("#4b2f1b"), 1.0)
    brick.inputs["Color2"].default_value = (*rgb("#2c190d"), 1.0)
    brick.inputs["Mortar"].default_value = (*rgb("#0d0704"), 1.0)
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.006
    brick.inputs["Mortar Smooth"].default_value = 0.2
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 1.0
    links.new(mp.outputs["Vector"], brick.inputs["Vector"])
    # stretched grain noise
    mp2 = _node(nodes, "ShaderNodeMapping", (-900, -260))
    mp2.inputs["Scale"].default_value = (16.0, 1.6, 1.0)
    links.new(tc.outputs["Object"], mp2.inputs["Vector"])
    noise = _node(nodes, "ShaderNodeTexNoise", (-660, -260))
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.6
    noise.inputs["Distortion"].default_value = 0.8
    links.new(mp2.outputs["Vector"], noise.inputs["Vector"])
    grain = _node(nodes, "ShaderNodeValToRGB", (-420, -260))
    grain.color_ramp.elements[0].position = 0.28
    grain.color_ramp.elements[0].color = (0.42, 0.36, 0.30, 1.0)
    grain.color_ramp.elements[1].position = 0.72
    grain.color_ramp.elements[1].color = (1.0, 0.96, 0.88, 1.0)
    links.new(noise.outputs["Fac"], grain.inputs[0])
    mixg = _node(nodes, "ShaderNodeMixRGB", (-160, 60), blend_type='MULTIPLY')
    mixg.inputs[0].default_value = 0.85
    links.new(brick.outputs["Color"], mixg.inputs[1])
    links.new(grain.outputs["Color"], mixg.inputs[2])
    links.new(mixg.outputs[0], b.inputs["Base Color"])
    # roughness: varnish + grain + seams
    r1 = _node(nodes, "ShaderNodeMapRange", (-420, -520))
    r1.inputs["From Min"].default_value = 0.2
    r1.inputs["From Max"].default_value = 0.8
    r1.inputs["To Min"].default_value = 0.2
    r1.inputs["To Max"].default_value = 0.38
    links.new(noise.outputs["Fac"], r1.inputs["Value"])
    addm = _node(nodes, "ShaderNodeMath", (-200, -520), operation='MULTIPLY_ADD')
    links.new(brick.outputs["Fac"], addm.inputs[0])
    addm.inputs[1].default_value = 0.35
    links.new(r1.outputs[0], addm.inputs[2])
    links.new(addm.outputs[0], b.inputs["Roughness"])
    # bump
    inv = _node(nodes, "ShaderNodeMath", (-420, -740), operation='SUBTRACT')
    inv.inputs[0].default_value = 1.0
    links.new(brick.outputs["Fac"], inv.inputs[1])
    hsum = _node(nodes, "ShaderNodeMath", (-220, -740), operation='MULTIPLY_ADD')
    links.new(noise.outputs["Fac"], hsum.inputs[0])
    hsum.inputs[1].default_value = 0.18
    links.new(inv.outputs[0], hsum.inputs[2])
    bump = _node(nodes, "ShaderNodeBump", (20, -620))
    bump.inputs["Strength"].default_value = 0.3
    bump.inputs["Distance"].default_value = 0.004
    links.new(hsum.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_rug_mat(radius=1.78):
    m, nt, nodes, links, b = principled("BraidedRug", rgb("#4f4538"), rough=0.96, sheen=0.12,
                                        sheen_rough=0.5, spec=0.18)
    tc = _node(nodes, "ShaderNodeTexCoord", (-1400, 0))
    sep = _node(nodes, "ShaderNodeSeparateXYZ", (-1200, 0))
    links.new(tc.outputs["Object"], sep.inputs[0])
    x, y = sep.outputs[0], sep.outputs[1]
    xx = _node(nodes, "ShaderNodeMath", (-1000, 120), operation='MULTIPLY')
    links.new(x, xx.inputs[0]); links.new(x, xx.inputs[1])
    yy = _node(nodes, "ShaderNodeMath", (-1000, 0), operation='MULTIPLY')
    links.new(y, yy.inputs[0]); links.new(y, yy.inputs[1])
    add = _node(nodes, "ShaderNodeMath", (-840, 60), operation='ADD')
    links.new(xx.outputs[0], add.inputs[0]); links.new(yy.outputs[0], add.inputs[1])
    rad = _node(nodes, "ShaderNodeMath", (-680, 60), operation='SQRT')
    links.new(add.outputs[0], rad.inputs[0])
    th = _node(nodes, "ShaderNodeMath", (-1000, -200), operation='ARCTAN2')
    links.new(y, th.inputs[0]); links.new(x, th.inputs[1])
    # ring colour variation
    comb = _node(nodes, "ShaderNodeCombineXYZ", (-500, 200))
    rmul = _node(nodes, "ShaderNodeMath", (-680, 240), operation='MULTIPLY')
    links.new(rad.outputs[0], rmul.inputs[0]); rmul.inputs[1].default_value = 3.4
    links.new(rmul.outputs[0], comb.inputs[0])
    comb.inputs[1].default_value = 4.7
    rn = _node(nodes, "ShaderNodeTexNoise", (-320, 200))
    rn.inputs["Scale"].default_value = 1.0
    rn.inputs["Detail"].default_value = 0.0
    links.new(comb.outputs[0], rn.inputs["Vector"])
    ramp = _node(nodes, "ShaderNodeValToRGB", (-120, 240))
    ramp.color_ramp.interpolation = 'CONSTANT'
    palette = ["#5a4030", "#3e2c22", "#2e2620", "#4a3d2e", "#664e36", "#362a22", "#4b3a2c"]
    els = ramp.color_ramp.elements
    els[0].position = 0.0
    els[0].color = (*rgb(palette[0]), 1.0)
    els[1].position = 0.18
    els[1].color = (*rgb(palette[1]), 1.0)
    for i, col in enumerate(palette[2:], start=2):
        e = els.new(0.18 + 0.13 * (i - 1))
        e.color = (*rgb(col), 1.0)
    links.new(rn.outputs["Fac"], ramp.inputs[0])
    # braid bump
    braid = _node(nodes, "ShaderNodeMath", (-680, -240), operation='SINE')
    bmul = _node(nodes, "ShaderNodeMath", (-860, -240), operation='MULTIPLY_ADD')
    links.new(th.outputs[0], bmul.inputs[0])
    bmul.inputs[1].default_value = 48.0
    links.new(rad.outputs[0], bmul.inputs[2])
    links.new(bmul.outputs[0], braid.inputs[0])
    braid2 = _node(nodes, "ShaderNodeMath", (-680, -380), operation='SINE')
    b2mul = _node(nodes, "ShaderNodeMath", (-860, -380), operation='MULTIPLY')
    links.new(rad.outputs[0], b2mul.inputs[0])
    b2mul.inputs[1].default_value = 72.0
    links.new(b2mul.outputs[0], braid2.inputs[0])
    bsum = _node(nodes, "ShaderNodeMath", (-500, -300), operation='ADD')
    links.new(braid.outputs[0], bsum.inputs[0])
    links.new(braid2.outputs[0], bsum.inputs[1])
    bump = _node(nodes, "ShaderNodeBump", (-300, -340))
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.006
    links.new(bsum.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    # darken grooves with braid
    gr = _node(nodes, "ShaderNodeMapRange", (-300, -100))
    gr.inputs["From Min"].default_value = -2.0
    gr.inputs["From Max"].default_value = 2.0
    gr.inputs["To Min"].default_value = 0.78
    gr.inputs["To Max"].default_value = 1.04
    links.new(bsum.outputs[0], gr.inputs["Value"])
    mulc = _node(nodes, "ShaderNodeMixRGB", (80, 180), blend_type='MULTIPLY')
    mulc.inputs[0].default_value = 1.0
    links.new(ramp.outputs["Color"], mulc.inputs[1])
    links.new(gr.outputs[0], mulc.inputs[2])
    links.new(mulc.outputs[0], b.inputs["Base Color"])
    return m


def make_glass_mat():
    """Cheap architectural glass: transparent with glossy reflections."""
    m, nt, nodes, links = _new("WindowGlass")
    nodes.remove(nodes["Principled BSDF"])
    trans = _node(nodes, "ShaderNodeBsdfTransparent", (-320, 80))
    trans.inputs["Color"].default_value = (0.96, 0.98, 1.0, 1.0)
    gloss = _node(nodes, "ShaderNodeBsdfGlossy", (-320, -60))
    gloss.inputs["Color"].default_value = (0.8, 0.9, 1.0, 1.0)
    gloss.inputs["Roughness"].default_value = 0.02
    lw = _node(nodes, "ShaderNodeLayerWeight", (-560, -220))
    lw.inputs["Blend"].default_value = 0.12
    mix = _node(nodes, "ShaderNodeMixShader", (-80, 0))
    links.new(lw.outputs["Facing"], mix.inputs[0])
    links.new(trans.outputs[0], mix.inputs[1])
    links.new(gloss.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["Material Output"].inputs["Surface"])
    return m


def make_paper_mat(name, color_hex, pattern="plain", accent_hex="#d4a84f"):
    m, nt, nodes, links, b = principled(name, rgb(color_hex), rough=0.44, spec=0.38, coat=0.14)
    tc = _node(nodes, "ShaderNodeTexCoord", (-900, 0))
    base_socket = None
    if pattern == "dots":
        vor = _node(nodes, "ShaderNodeTexVoronoi", (-660, 120))
        vor.inputs["Scale"].default_value = 34.0
        vor.inputs["Randomness"].default_value = 0.3
        links.new(tc.outputs["Object"], vor.inputs["Vector"])
        mask = _node(nodes, "ShaderNodeMath", (-440, 120), operation='LESS_THAN')
        mask.inputs[1].default_value = 0.085
        links.new(vor.outputs["Distance"], mask.inputs[0])
        mix = _node(nodes, "ShaderNodeMixRGB", (-200, 120))
        mix.inputs[1].default_value = (*rgb(color_hex), 1.0)
        mix.inputs[2].default_value = (*rgb(accent_hex), 1.0)
        links.new(mask.outputs[0], mix.inputs[0])
        links.new(mix.outputs[0], b.inputs["Base Color"])
        b.inputs["Metallic"].default_value = 0.15
    elif pattern == "stripes":
        wave = _node(nodes, "ShaderNodeTexWave", (-660, 120))
        wave.wave_type = 'BANDS'
        wave.bands_direction = 'X'
        wave.inputs["Scale"].default_value = 26.0
        wave.inputs["Distortion"].default_value = 0.0
        links.new(tc.outputs["Object"], wave.inputs["Vector"])
        mask = _node(nodes, "ShaderNodeMath", (-440, 120), operation='GREATER_THAN')
        mask.inputs[1].default_value = 0.9
        links.new(wave.outputs["Fac"], mask.inputs[0])
        mix = _node(nodes, "ShaderNodeMixRGB", (-200, 120))
        mix.inputs[1].default_value = (*rgb(color_hex), 1.0)
        mix.inputs[2].default_value = (*rgb(accent_hex), 1.0)
        links.new(mask.outputs[0], mix.inputs[0])
        links.new(mix.outputs[0], b.inputs["Base Color"])
        b.inputs["Metallic"].default_value = 0.2
    # paper fibre bump
    noise = _node(nodes, "ShaderNodeTexNoise", (-660, -240))
    noise.inputs["Scale"].default_value = 260.0
    noise.inputs["Detail"].default_value = 2.0
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = _node(nodes, "ShaderNodeBump", (-360, -240))
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.001
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_fur_mat():
    m, nt, nodes, links, b = principled("FauxFur", rgb("#d6ccba"), rough=0.9, sheen=1.0,
                                        sheen_rough=0.6, sheen_tint=(0.9, 0.85, 0.75),
                                        spec=0.2)
    tc = _node(nodes, "ShaderNodeTexCoord", (-760, -160))
    noise = _node(nodes, "ShaderNodeTexNoise", (-520, -160))
    noise.inputs["Scale"].default_value = 90.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.7
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = _node(nodes, "ShaderNodeBump", (-260, -160))
    bump.inputs["Strength"].default_value = 0.9
    bump.inputs["Distance"].default_value = 0.01
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_lamp_shade_mat():
    m, nt, nodes, links, b = principled("LampShade", rgb("#e8d2a8"), rough=0.8,
                                        emission=rgb("#ffb066"), emission_strength=3.2)
    return m


def make_backdrop_mat():
    m, nt, nodes, links = _new("NightBackdrop")
    nodes.remove(nodes["Principled BSDF"])
    tc = _node(nodes, "ShaderNodeTexCoord", (-820, 0))
    sep = _node(nodes, "ShaderNodeSeparateXYZ", (-620, 0))
    links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = _node(nodes, "ShaderNodeValToRGB", (-400, 0))
    els = ramp.color_ramp.elements
    els[0].position = 0.0
    els[0].color = (*rgb("#20365c"), 1.0)
    els[1].position = 0.45
    els[1].color = (*rgb("#0e1c38"), 1.0)
    e2 = els.new(0.8)
    e2.color = (*rgb("#060d1e"), 1.0)
    links.new(sep.outputs[2], ramp.inputs[0])
    em = _node(nodes, "ShaderNodeEmission", (-100, 0))
    em.inputs["Strength"].default_value = 1.1
    links.new(ramp.outputs["Color"], em.inputs["Color"])
    links.new(em.outputs[0], nodes["Material Output"].inputs["Surface"])
    return m


def make_pine_mat():
    """Dark snowy pine silhouette with snow on upward-facing surfaces."""
    m, nt, nodes, links, b = principled("PineSilhouette", rgb("#0a141c"), rough=0.9)
    geo = _node(nodes, "ShaderNodeNewGeometry", (-760, 160))
    sep = _node(nodes, "ShaderNodeSeparateXYZ", (-560, 160))
    links.new(geo.outputs["Normal"], sep.inputs[0])
    mr = _node(nodes, "ShaderNodeMapRange", (-360, 160))
    mr.inputs["From Min"].default_value = 0.35
    mr.inputs["From Max"].default_value = 0.90
    links.new(sep.outputs[2], mr.inputs["Value"])
    mix = _node(nodes, "ShaderNodeMixRGB", (-140, 160))
    mix.inputs[1].default_value = (*rgb("#0a141c"), 1.0)
    mix.inputs[2].default_value = (*rgb("#5f7190"), 1.0)
    links.new(mr.outputs[0], mix.inputs[0])
    links.new(mix.outputs[0], b.inputs["Base Color"])
    return m


def make_canvas_mat():
    m, nt, nodes, links, b = principled("ArtCanvas", rgb("#3a3f45"), rough=0.7)
    tc = _node(nodes, "ShaderNodeTexCoord", (-900, 0))
    noise = _node(nodes, "ShaderNodeTexNoise", (-660, 0))
    noise.inputs["Scale"].default_value = 2.2
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Distortion"].default_value = 1.5
    links.new(tc.outputs["Object"], noise.inputs["Vector"])
    ramp = _node(nodes, "ShaderNodeValToRGB", (-420, 0))
    els = ramp.color_ramp.elements
    els[0].position = 0.28
    els[0].color = (*rgb("#132235"), 1.0)
    els[1].position = 0.76
    els[1].color = (*rgb("#b98a4a"), 1.0)
    e2 = els.new(0.52)
    e2.color = (*rgb("#2f5a63"), 1.0)
    links.new(noise.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return m
