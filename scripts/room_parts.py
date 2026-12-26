"""Moody living room with a snowy window on the left wall, curtains, rug, lamp and lights."""
import bpy
import math
import numpy as np
from scene_lib import (rgb, unit, build_mesh, lathe_data, uv_sphere_data, box_data,
                       tube_arrays, link_object, make_light, mesh_from_pydata)
from materials import (principled, make_glass_mat, make_emission_mat, make_velvet_mat,
                       make_lamp_shade_mat, make_fur_mat)
from tree_parts import radius_profile, Z_BOT, Z_TOP

# window opening in the LEFT wall (inner face of left wall is x = -4.0)
WIN_Y0, WIN_Y1 = -0.45, 1.05
WIN_Z0, WIN_Z1 = 1.02, 2.72
ROOM_X = 4.0
ROOM_Y0, ROOM_Y1 = -6.9, 3.2
CEIL_Z = 3.5
WALL_T = 0.10


def add_box(name, dims, center, mat, bevel=0.0, smooth=False, rot=None):
    V, F = box_data(*dims)
    if rot is not None:
        V = V @ np.asarray(rot).T
    V = V + np.asarray(center)
    ob = build_mesh(name, V, F, smooth=(smooth or bevel > 0), materials=[mat])
    if bevel > 0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(40)
        mod.harden_normals = True
    return ob


def add_boxes(name, pieces, mat, bevel=0.0, smooth=False):
    Vs, Fs, off = [], [], 0
    for dims, center in pieces:
        V, F = box_data(*dims)
        Vs.append(V + np.asarray(center))
        Fs.append(F + off)
        off += len(V)
    ob = build_mesh(name, np.concatenate(Vs), np.concatenate(Fs),
                    smooth=(smooth or bevel > 0), materials=[mat])
    if bevel > 0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(40)
        mod.harden_normals = True
    return ob


# ----------------------------------------------------------------------------
# architecture
# ----------------------------------------------------------------------------
def add_room(mats):
    wall = mats["wall"]
    trim = mats["trim"]
    # floor plane
    floor_v = [(-ROOM_X, ROOM_Y0, 0.0), (ROOM_X, ROOM_Y0, 0.0),
               (ROOM_X, ROOM_Y1, 0.0), (-ROOM_X, ROOM_Y1, 0.0)]
    mesh_from_pydata("Floor", floor_v, [(0, 1, 2, 3)], material=mats["floor"])

    # ---- left wall with window opening ----
    yc = (WIN_Y0 + WIN_Y1) / 2.0
    zc = (WIN_Z0 + WIN_Z1) / 2.0
    xc_wall = -ROOM_X - WALL_T / 2.0
    segs = [
        ((WALL_T, WIN_Y1 - WIN_Y0, WIN_Z0), (xc_wall, yc, WIN_Z0 / 2.0)),
        ((WALL_T, WIN_Y1 - WIN_Y0, CEIL_Z - WIN_Z1), (xc_wall, yc, (WIN_Z1 + CEIL_Z) / 2.0)),
        ((WALL_T, WIN_Y0 - ROOM_Y0, CEIL_Z), (xc_wall, (ROOM_Y0 + WIN_Y0) / 2.0, CEIL_Z / 2.0)),
        ((WALL_T, ROOM_Y1 - WIN_Y1, CEIL_Z), (xc_wall, (WIN_Y1 + ROOM_Y1) / 2.0, CEIL_Z / 2.0)),
    ]
    add_boxes("LeftWall", segs, wall)

    # ---- other walls / ceiling (thick boxes so no light leaks) ----
    add_box("BackWall", (2 * ROOM_X + 0.2, WALL_T, CEIL_Z), (0.0, ROOM_Y1 + WALL_T / 2.0, CEIL_Z / 2.0), wall)
    add_box("RightWall", (WALL_T, ROOM_Y1 - ROOM_Y0 + 0.2, CEIL_Z),
            (ROOM_X + WALL_T / 2.0, (ROOM_Y0 + ROOM_Y1) / 2.0, CEIL_Z / 2.0), wall)
    add_box("FrontWall", (2 * ROOM_X + 0.2, WALL_T, CEIL_Z),
            (0.0, ROOM_Y0 - WALL_T / 2.0, CEIL_Z / 2.0), wall)
    add_box("Ceiling", (2 * ROOM_X + 0.2, ROOM_Y1 - ROOM_Y0 + 0.2, WALL_T),
            (0.0, (ROOM_Y0 + ROOM_Y1) / 2.0, CEIL_Z + WALL_T / 2.0), wall)

    # ---- wainscot / trim ----
    depth = ROOM_Y1 - ROOM_Y0
    # left wall
    add_box("WainscotLeft", (0.024, depth, 0.74), (-ROOM_X + 0.012, (ROOM_Y0 + ROOM_Y1) / 2.0, 0.51),
            mats["wainscot"])
    add_box("ChairRailLeft", (0.05, depth, 0.055), (-ROOM_X + 0.03, (ROOM_Y0 + ROOM_Y1) / 2.0, 0.905),
            trim, bevel=0.008)
    add_box("BaseboardLeft", (0.045, depth, 0.14), (-ROOM_X + 0.025, (ROOM_Y0 + ROOM_Y1) / 2.0, 0.07),
            trim, bevel=0.008)
    # back wall
    add_box("WainscotBack", (2 * ROOM_X, 0.024, 0.74), (0.0, ROOM_Y1 - 0.012, 0.51), mats["wainscot"])
    add_box("ChairRailBack", (2 * ROOM_X, 0.05, 0.055), (0.0, ROOM_Y1 - 0.03, 0.905), trim, bevel=0.008)
    add_box("BaseboardBack", (2 * ROOM_X, 0.045, 0.14), (0.0, ROOM_Y1 - 0.025, 0.07), trim, bevel=0.008)
    # right wall
    add_box("WainscotRight", (0.024, depth, 0.74), (ROOM_X - 0.012, (ROOM_Y0 + ROOM_Y1) / 2.0, 0.51),
            mats["wainscot"])
    add_box("ChairRailRight", (0.05, depth, 0.055), (ROOM_X - 0.03, (ROOM_Y0 + ROOM_Y1) / 2.0, 0.905),
            trim, bevel=0.008)
    add_box("BaseboardRight", (0.045, depth, 0.14), (ROOM_X - 0.025, (ROOM_Y0 + ROOM_Y1) / 2.0, 0.07),
            trim, bevel=0.008)

    # ---- window frame on left wall ----
    ww = WIN_Y1 - WIN_Y0
    wh = WIN_Z1 - WIN_Z0
    fw, fd = 0.085, 0.13
    frames = [
        ((fd, fw, wh + 2 * fw), (-ROOM_X - 0.05, WIN_Y0 - fw / 2.0, zc)),
        ((fd, fw, wh + 2 * fw), (-ROOM_X - 0.05, WIN_Y1 + fw / 2.0, zc)),
        ((fd, ww + 2 * fw, fw), (-ROOM_X - 0.05, yc, WIN_Z1 + fw / 2.0)),
        ((fd, ww + 2 * fw, fw), (-ROOM_X - 0.05, yc, WIN_Z0 - fw / 2.0)),
    ]
    add_boxes("WindowFrame", frames, trim, bevel=0.01)
    # sill protruding into room
    add_box("WindowSill", (0.24, ww + 0.26, 0.045), (-ROOM_X + 0.05, yc, WIN_Z0 - 0.022),
            trim, bevel=0.012)
    # mullions: 1 vertical bar (2 columns), 2 horizontal bars (3 rows)
    mb = 0.030
    mull = [
        ((0.045, mb, wh), (-ROOM_X + 0.005, yc, zc)),
        ((0.045, ww, mb), (-ROOM_X + 0.005, yc, WIN_Z0 + wh / 3.0)),
        ((0.045, ww, mb), (-ROOM_X + 0.005, yc, WIN_Z0 + 2.0 * wh / 3.0)),
    ]
    add_boxes("WindowMullions", mull, trim, bevel=0.005)
    # glass pane (facing +X into room)
    xg = -ROOM_X - 0.055
    gv = [(xg, WIN_Y0, WIN_Z0), (xg, WIN_Y1, WIN_Z0), (xg, WIN_Y1, WIN_Z1), (xg, WIN_Y0, WIN_Z1)]
    glass = mesh_from_pydata("WindowGlass", gv, [(0, 1, 2, 3)], material=mats["glass"])
    glass.visible_shadow = False

    add_curtains(mats)


def add_curtains(mats):
    rod_mat = mats["brass"]
    xr, zr = -ROOM_X + 0.22, 2.99
    n = 12
    ys = np.linspace(-1.02, 1.64, n)
    pts = np.stack([np.full(n, xr), ys, np.full(n, zr)], axis=1)
    Vr, Fr = tube_arrays(pts, np.full(n, 0.017), sides=12)
    build_mesh("CurtainRod", Vr, Fr, smooth=True, materials=[rod_mat])
    Vf, Ff = uv_sphere_data(20, 12)
    tmp = build_mesh("tmp_fin", Vf, Ff, smooth=True, materials=[rod_mat])
    fin_mesh = tmp.data
    bpy.data.objects.remove(tmp, do_unlink=True)
    for ye in (-1.05, 1.67):
        link_object("RodFinial", fin_mesh, location=(xr, ye, zr), scale=(0.042, 0.042, 0.042))

    nu, nv = 54, 44
    u = np.linspace(0.0, 1.0, nu)
    v = np.linspace(0.0, 1.0, nv)
    U, V = np.meshgrid(u, v, indexing='ij')
    for ycp, phase in ((-0.72, 0.3), (1.34, 1.7)):
        width = 0.58 * (0.84 + 0.22 * (1.0 - V))
        y = ycp + (U - 0.5) * width
        fold = (0.040 * np.sin(2.0 * np.pi * 4.6 * U + 0.4 * np.sin(2.3 * V) + phase)
                + 0.013 * np.sin(2.0 * np.pi * 9.2 * U + 1.0 + phase))
        x = -ROOM_X + 0.21 + fold * (0.72 + 0.28 * V)
        z = 0.055 + V * 2.90
        Vc = np.stack([x, y, z], axis=-1).reshape(-1, 3)
        Fc = []
        for i in range(nu - 1):
            for j in range(nv - 1):
                a = i * nv + j
                b = (i + 1) * nv + j
                Fc.append((a, b, b + 1, a + 1))
        ob = build_mesh("CurtainPanel", Vc, Fc, smooth=True, materials=[mats["curtain"]])
        sol = ob.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = 0.004
        sol.offset = 0.0
    print("[room] curtains, left-wall window, walls built")


# ----------------------------------------------------------------------------
# rug
# ----------------------------------------------------------------------------
def add_rug(mats, radius=1.72):
    nseg = 180
    ang = np.linspace(0.0, 2.0 * np.pi, nseg, endpoint=False)
    rings = []
    for f in (0.02, 0.15, 0.32, 0.5, 0.68, 0.84, 0.95, 1.0):
        rings.append((f * radius, 0.023 + 0.002 * (1.0 - f * f)))
    rings.append((radius * 1.004, 0.017))
    rings.append((radius * 1.0, 0.007))
    rings.append((radius * 0.985, 0.002))
    V = []
    for r, z in rings:
        V.append(np.stack([r * np.cos(ang), r * np.sin(ang), np.full(nseg, z)], axis=1))
    V = np.concatenate(V)
    F = []
    nr = len(rings)
    for i in range(nr - 1):
        for j in range(nseg):
            j2 = (j + 1) % nseg
            F.append((i * nseg + j, i * nseg + j2, (i + 1) * nseg + j2, (i + 1) * nseg + j))
    build_mesh("BraidedRug", V, F, smooth=True, materials=[mats["rug"]])
    print("[room] rug built")


# ----------------------------------------------------------------------------
# snowy night outside the left window
# ----------------------------------------------------------------------------
def add_exterior(mats):
    xb = -10.5
    bv = [(xb, 0.0, -1.0), (xb, 9.0, -1.0), (xb, 9.0, 7.0), (xb, 0.0, 7.0)]
    mesh_from_pydata("NightBackdrop", bv, [(0, 1, 2, 3)], material=mats["backdrop"])
    sv = [(-10.5, -1.0, 0.62), (-ROOM_X - 0.1, -1.0, 0.62),
          (-ROOM_X - 0.1, 9.0, 0.62), (-10.5, 9.0, 0.62)]
    mesh_from_pydata("SnowGround", sv, [(0, 1, 2, 3)], material=mats["snow"])

    pine_mat = mats["pine"]
    for (x, y, h, w) in [(-9.6, 5.7, 2.4, 0.62), (-9.3, 6.4, 2.8, 0.70),
                         (-9.2, 3.3, 1.9, 0.52), (-10.1, 5.0, 2.6, 0.65),
                         (-9.9, 6.6, 2.3, 0.58)]:
        prof = []
        for k in range(4):
            zb = 0.55 + h * k * 0.22
            rr = w * (1.0 - k * 0.2)
            prof.extend([(rr, zb), (rr * 0.55, zb + h * 0.28), (0.03, zb + h * 0.30)])
        V, F = lathe_data(prof, 12)
        ob = build_mesh("PineSilhouette", V, F, smooth=True, materials=[pine_mat])
        ob.location = (x, y, 0.0)

    # distant house with warm windows (left pane of the window)
    house_mat = mats["silhouette"]
    add_box("DistantHouse", (1.4, 1.9, 1.05), (-9.8, 4.3, 1.10), house_mat)
    add_box("DistantRoof", (1.6, 2.2, 0.22), (-9.8, 4.3, 1.74), mats["snow"])
    add_box("DistantChimney", (0.22, 0.26, 0.55), (-9.95, 4.62, 1.95), house_mat)
    win_em = make_emission_mat("HouseWindow", "#ffbf70", 10.0)
    for wy in (3.80, 4.3, 4.80):
        add_box("HouseWin", (0.03, 0.20, 0.26), (-9.08, wy, 1.22), win_em)
    porch = make_emission_mat("PorchLight", "#ffd08a", 26.0)
    Vp, Fp = uv_sphere_data(10, 6)
    po = build_mesh("PorchLight", Vp, Fp, smooth=True, materials=[porch])
    po.location = (-9.06, 4.05, 1.95)
    po.scale = (0.035, 0.035, 0.035)

    # warm/cool bokeh lights floating in front of the distant scene
    bokeh = [
        ("#ffb45a", 22.0, [(-9.0, 4.1, 1.15), (-9.05, 4.9, 1.3), (-9.1, 5.7, 1.2),
                           (-9.0, 6.3, 1.45), (-9.15, 3.9, 1.6), (-9.05, 5.2, 1.75),
                           (-9.2, 6.0, 1.6), (-9.1, 4.4, 2.05), (-9.2, 5.6, 2.15)]),
        ("#ffd9a0", 18.0, [(-9.15, 4.6, 2.35), (-9.05, 6.2, 2.3), (-9.2, 5.1, 2.55)]),
        ("#bcd4ff", 16.0, [(-9.1, 4.0, 2.6), (-9.15, 5.9, 2.75), (-9.0, 5.3, 2.95)]),
    ]
    for ci, (hx, strength, pts) in enumerate(bokeh):
        em = make_emission_mat(f"Bokeh_{ci}", hx, strength)
        for pi, p in enumerate(pts):
            V, F = uv_sphere_data(12, 8)
            ob = build_mesh(f"Bokeh_{ci}_{pi}", V, F, smooth=True, materials=[em])
            r = 0.055 + 0.035 * ((pi * 7 + ci * 3) % 4) / 3.0
            ob.location = p
            ob.scale = (r, r, r)

    # gentle snowfall outside
    rng = np.random.default_rng(7)
    snow_em = make_emission_mat("SnowFlake", "#cfe0ff", 1.5)
    Vb, Fb = uv_sphere_data(6, 4)
    Vs, Fs, off = [], [], 0
    for _ in range(80):
        p = np.array([rng.uniform(-9.6, -4.4), rng.uniform(1.8, 6.6), rng.uniform(1.0, 3.4)])
        r = rng.uniform(0.006, 0.014)
        Vs.append(Vb * r + p)
        Fs.append(Fb + off)
        off += len(Vb)
    build_mesh("SnowFlakes", np.concatenate(Vs), np.concatenate(Fs), smooth=True,
               materials=[snow_em])
    print("[exterior] backdrop, snow, silhouettes, bokeh built")


# ----------------------------------------------------------------------------
# table + lamp + books + artwork
# ----------------------------------------------------------------------------
def add_table_lamp(mats):
    tx, ty = 2.16, 2.22
    wood = mats["wainscot"]
    Vt, Ft = lathe_data([(0.02, 0.0), (0.27, 0.0), (0.28, 0.03), (0.075, 0.055),
                         (0.050, 0.13), (0.056, 0.50), (0.085, 0.60), (0.36, 0.64),
                         (0.37, 0.665), (0.36, 0.685)], 40)
    tbl = build_mesh("SideTable", Vt, Ft, smooth=True, materials=[wood])
    tbl.location = (tx, ty, 0.0)
    Vb, Fb = lathe_data([(0.075, 0.0), (0.10, 0.03), (0.115, 0.10), (0.105, 0.20),
                         (0.075, 0.27), (0.045, 0.31), (0.04, 0.35), (0.055, 0.37)], 32)
    base = build_mesh("LampBase", Vb, Fb, smooth=True, materials=[mats["ceramic"]])
    base.location = (tx, ty, 0.685)
    Vn, Fn = lathe_data([(0.012, 0.0), (0.012, 0.16)], 12)
    neck = build_mesh("LampNeck", Vn, Fn, smooth=True, materials=[mats["brass"]])
    neck.location = (tx, ty, 1.04)
    Vs, Fs = lathe_data([(0.195, 0.0), (0.185, 0.05), (0.155, 0.14), (0.125, 0.22),
                         (0.118, 0.25)], 40)
    shade = build_mesh("LampShade", Vs, Fs, smooth=True, materials=[mats["lamp_shade"]])
    shade.location = (tx, ty, 1.06)
    sol = shade.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.004
    add_box("Book1", (0.22, 0.16, 0.035), (tx - 0.21, ty - 0.14, 0.703), mats["book1"], bevel=0.004)
    add_box("Book2", (0.20, 0.145, 0.03), (tx - 0.20, ty - 0.13, 0.737), mats["book2"], bevel=0.004)
    add_box("Book3", (0.17, 0.12, 0.028), (tx - 0.20, ty - 0.14, 0.767), mats["book3"], bevel=0.004)
    print("[room] table lamp built")


def add_artwork(mats):
    xc, zc = 2.16, 2.10
    w, h = 0.72, 0.56
    y = ROOM_Y1 - 0.03
    fw = 0.04
    pieces = [
        ((w + 2 * fw, 0.035, fw), (xc, y, zc + h / 2.0 + fw / 2.0)),
        ((w + 2 * fw, 0.035, fw), (xc, y, zc - h / 2.0 - fw / 2.0)),
        ((fw, 0.035, h), (xc - w / 2.0 - fw / 2.0, y, zc)),
        ((fw, 0.035, h), (xc + w / 2.0 + fw / 2.0, y, zc)),
    ]
    add_boxes("ArtFrame", pieces, mats["art_frame"], bevel=0.006)
    cv = [(xc - w / 2, y - 0.008, zc - h / 2), (xc + w / 2, y - 0.008, zc - h / 2),
          (xc + w / 2, y - 0.008, zc + h / 2), (xc - w / 2, y - 0.008, zc + h / 2)]
    mesh_from_pydata("ArtCanvas", cv, [(0, 1, 2, 3)], material=mats["canvas"])


# ----------------------------------------------------------------------------
# volume haze
# ----------------------------------------------------------------------------
def add_volume(density=0.0012):
    m = bpy.data.materials.new("RoomHaze")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.85, 0.90, 1.0, 1.0)
    vol.inputs["Density"].default_value = density
    vol.inputs["Anisotropy"].default_value = 0.35
    nt.links.new(vol.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    V, F = box_data(2 * ROOM_X - 0.06, ROOM_Y1 - ROOM_Y0 - 0.06, CEIL_Z - 0.06)
    center = np.array([0.0, (ROOM_Y0 + ROOM_Y1) / 2.0, CEIL_Z / 2.0])
    ob = build_mesh("RoomHaze", V + center, F, smooth=False, materials=[m])
    print(f"[room] volume haze density={density}")


# ----------------------------------------------------------------------------
# lighting
# ----------------------------------------------------------------------------
def add_lights(mats, fairy_count=9, rng=None):
    if rng is None:
        rng = np.random.default_rng(11)
    # warm key from off-frame right-front (fireplace / warm lamp glow)
    make_light("KeyWarm", 'AREA', (3.35, -3.5, 2.25), 260.0, color=(1.0, 0.68, 0.42),
               size=1.9, target=(-0.1, 0.0, 1.55))
    # cool moon light through the left window (mullions cast shadows)
    make_light("MoonWindow", 'AREA', (-5.8, 0.30, 1.92), 3200.0, color=(0.34, 0.54, 1.0),
               size=1.35, size_y=1.5, target=(0.2, 0.0, 1.40))
    # cool window wrap/rim from front-left so the visible side of the tree catches blue light
    make_light("MoonRim", 'AREA', (-3.1, -2.4, 2.05), 460.0, color=(0.32, 0.52, 1.0),
               size=1.0, target=(0.0, 0.0, 1.50))
    # soft cool light on the snowy exterior
    make_light("MoonSnow", 'AREA', (-7.4, 1.9, 4.9), 100.0, color=(0.50, 0.66, 1.0),
               size=2.6, target=(-8.8, 5.1, 0.8))
    # warm rim / fireplace glow from back right
    make_light("RimFire", 'AREA', (2.9, 1.9, 1.15), 130.0, color=(1.0, 0.45, 0.18),
               size=1.0, target=(0.0, 0.0, 1.5))
    # low warm firelight from right
    make_light("FireLow", 'AREA', (3.6, -1.6, 0.55), 120.0, color=(1.0, 0.40, 0.14),
               size=1.2, target=(0.0, -0.6, 0.5))
    # subtle cool fill from front left
    make_light("FillCool", 'AREA', (-1.8, -3.6, 2.5), 55.0, color=(0.70, 0.80, 1.0),
               size=2.4, target=(0.0, 0.0, 1.6))

    # fairy light point sources inside the canopy
    for i in range(fairy_count):
        u = (i + 0.5) / fairy_count
        z = 0.75 + u * 1.95
        uu = (z - Z_BOT) / (Z_TOP - Z_BOT)
        r = max(0.08, float(radius_profile(uu)) * rng.uniform(0.42, 0.72))
        th = rng.uniform(0.0, 2.0 * np.pi)
        p = (r * math.cos(th), r * math.sin(th), z)
        make_light(f"FairyPoint_{i}", 'POINT', p, rng.uniform(10.0, 15.0),
                   color=(1.0, 0.50, 0.20), radius=0.07)
    make_light("StarGlow", 'POINT', (0.0, 0.0, 3.05), 10.0, color=(1.0, 0.78, 0.45), radius=0.05)
    make_light("LampPoint", 'POINT', (2.16, 2.22, 1.16), 48.0, color=(1.0, 0.55, 0.28),
               radius=0.06)
    print("[lights] scene lights created")


# ----------------------------------------------------------------------------
# camera
# ----------------------------------------------------------------------------
def setup_camera(loc=(2.2, -4.45, 1.42), target=(-0.12, 0.0, 1.58),
                 focus_point=(-0.12, -0.78, 1.55), lens=30.0, fstop=2.0):
    from mathutils import Vector
    cam_data = bpy.data.cameras.new("CinematicCamera")
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = fstop
    cam_data.dof.aperture_blades = 9
    cam_data.dof.aperture_ratio = 1.0
    cam = bpy.data.objects.new("CinematicCamera", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam
    fe = bpy.data.objects.new("FocusEmpty", None)
    fe.location = focus_point
    bpy.context.scene.collection.objects.link(fe)
    cam_data.dof.focus_object = fe
    return cam
