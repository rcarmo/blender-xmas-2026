"""Procedural fir tree, glass ornaments and fairy lights."""
import bpy
import math
import numpy as np
from scene_lib import (hexc, rgb, unit, build_mesh, lathe_data, uv_sphere_data, torus_data,
                       tube_arrays, sample_polyline, link_object, make_cylinder_between,
                       basis_from_z, mesh_from_pydata)
from materials import (make_ornament_mat, make_emission_mat, principled)

Z_BOT, Z_TOP = 0.52, 2.82
R_BASE = 1.05

NEEDLE_PALETTE = [rgb(h) for h in (
    "#0a2110", "#0e2813", "#133016", "#153517", "#0f2a14",
    "#183a1a", "#113017", "#0b2312", "#0f2b15")]


def radius_profile(u):
    u = np.clip(u, 0.0, 1.0)
    return R_BASE * (1.0 - u) ** 0.88


# ----------------------------------------------------------------------------
# needles
# ----------------------------------------------------------------------------
def needle_arrays(pts, s_start, spacing, per_point, len_range, width_range, rng,
                  density=1.0, twig_radius=0.0025):
    pts = np.asarray(pts, dtype=np.float64)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    total = float(seg.sum())
    if total <= 1e-6:
        return None, None, None
    spacing = spacing / max(density, 0.05)
    s0 = min(max(s_start, 0.0), total * 0.95)
    n_s = int((total - s0) / spacing)
    if n_s < 1:
        return None, None, None
    s = s0 + (np.arange(n_s) + 0.5) * spacing
    s = s + rng.uniform(-0.25, 0.25, n_s) * spacing
    s = np.clip(s, 0.001, total - 0.001)
    P, T, _ = sample_polyline(pts, s)
    P = np.repeat(P, per_point, axis=0)
    T = np.repeat(T, per_point, axis=0)
    n = len(P)
    phi = rng.uniform(0.0, 2.0 * np.pi, n)
    alpha = rng.uniform(0.85, 1.38, n)
    A = np.cross(T, np.array([0.0, 0.0, 1.0]))
    bad = np.linalg.norm(A, axis=1) < 1e-4
    if bad.any():
        A[bad] = np.cross(T[bad], np.array([1.0, 0.0, 0.0]))
    A = unit(A)
    B = np.cross(T, A)
    radial = np.cos(phi)[:, None] * A + np.sin(phi)[:, None] * B
    dirs = np.cos(alpha)[:, None] * T + np.sin(alpha)[:, None] * radial
    dirs = unit(dirs)
    lens = rng.uniform(len_range[0], len_range[1], n)
    base = P + radial * (twig_radius * rng.uniform(0.5, 1.1, (n, 1)))
    up = np.array([0.0, 0.0, 1.0])
    p1 = base + dirs * (lens * 0.55)[:, None] + up[None, :] * (lens * 0.035)[:, None]
    p2 = (base + dirs * lens[:, None] - up[None, :] * (lens * 0.15)[:, None]
          + radial * (lens * 0.03)[:, None])
    roll = rng.uniform(0.0, 2.0 * np.pi, n)
    N1 = np.cross(dirs, up)
    bad1 = np.linalg.norm(N1, axis=1) < 1e-4
    if bad1.any():
        N1[bad1] = np.cross(dirs[bad1], np.array([1.0, 0.0, 0.0]))
    N1 = unit(N1)
    N2 = np.cross(dirs, N1)
    W = np.cos(roll)[:, None] * N1 + np.sin(roll)[:, None] * N2
    wmid = rng.uniform(width_range[0], width_range[1], n)
    w0, w1, w2 = wmid * 0.7, wmid, wmid * 0.14
    v0a = base - W * w0[:, None]
    v0b = base + W * w0[:, None]
    v1a = p1 - W * w1[:, None]
    v1b = p1 + W * w1[:, None]
    v2a = p2 - W * w2[:, None]
    v2b = p2 + W * w2[:, None]
    V = np.stack([v0a, v0b, v1a, v1b, v2a, v2b], axis=1).reshape(-1, 3)
    idx = np.arange(n)[:, None] * 6
    F1 = idx + np.array([[0, 1, 3, 2]])
    F2 = idx + np.array([[2, 3, 5, 4]])
    F = np.concatenate([F1, F2], axis=0)
    pal = np.asarray(NEEDLE_PALETTE)
    ci = rng.integers(0, len(pal), n)
    bright = rng.uniform(0.68, 1.0, n)
    basecol = pal[ci] * bright[:, None]
    sec = np.array([[0.68, 0.68, 1.0, 1.0, 1.14, 1.14]])
    C = (basecol[:, None, :] * sec[:, :, None]).reshape(-1, 3)
    return V, F, C


# ----------------------------------------------------------------------------
# tree generation
# ----------------------------------------------------------------------------
def generate_tree(rng, mats, density=1.0):
    needle_V, needle_F, needle_C = [], [], []
    wood_V, wood_F = [], []
    nv_n = 0
    nv_w = 0
    branches = []

    def add_wood(pts, r0, r1, sides):
        nonlocal nv_w
        n = len(pts)
        radii = np.linspace(r0, r1, n)
        V, F = tube_arrays(pts, radii, sides=sides)
        wood_V.append(V)
        wood_F.append(F + nv_w)
        nv_w += len(V)

    def add_needles(pts, s_start, spacing, per_point, len_range, width_range, twig_radius=0.0025):
        nonlocal nv_n
        V, F, C = needle_arrays(pts, s_start, spacing, per_point, len_range,
                                width_range, rng, density=density, twig_radius=twig_radius)
        if V is None:
            return
        needle_V.append(V)
        needle_F.append(F + nv_n)
        needle_C.append(C)
        nv_n += len(V)

    n_tiers = 23
    for i in range(n_tiers):
        u = i / (n_tiers - 1)
        z0 = Z_BOT + u * (Z_TOP - Z_BOT) + rng.uniform(-0.018, 0.018)
        uu = (z0 - Z_BOT) / (Z_TOP - Z_BOT)
        R_tier = float(radius_profile(uu))
        n_br = int(round(12 - 5.0 * uu))
        az0 = i * 2.39996 + rng.uniform(0.0, 0.3)
        for b in range(n_br):
            theta = az0 + 2.0 * math.pi * b / n_br + rng.uniform(-0.13, 0.13)
            L = R_tier * rng.uniform(0.84, 1.04)
            if uu < 0.12:
                L *= 0.9 + 0.1 * (uu / 0.12)
            L = max(L, 0.075)
            r_start = max(0.016, 0.072 * (1.0 - z0 / 3.1))
            rise = rng.uniform(0.07, 0.14) + 0.06 * uu
            droop = rng.uniform(0.20, 0.33) * (1.0 - 0.35 * uu)
            tipcurl = rng.uniform(0.02, 0.05)
            sweep = rng.uniform(-0.12, 0.12)
            t = np.linspace(0.0, 1.0, 8)
            ang = theta + sweep * t * t
            rad = r_start + L * t
            zz = z0 + L * (rise * t - droop * t * t + tipcurl * 4.0 * np.maximum(0.0, t - 0.78) ** 2)
            pts = np.stack([rad * np.cos(ang), rad * np.sin(ang), zz], axis=1)
            add_wood(pts, 0.016 * (0.65 + 0.35 * min(1.0, L)), 0.0028, 5)
            main_len = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
            add_needles(pts, 0.24 * main_len, 0.0105, 4, (0.034, 0.050),
                        (0.0016, 0.0024), twig_radius=0.006)
            # twigs
            n_tw = max(2, int(round(L / 0.080)))
            ts = np.linspace(0.24, 0.94, n_tw) + rng.uniform(-0.02, 0.02, n_tw)
            ts = np.sort(np.clip(ts, 0.2, 0.97))
            sign = 1.0 if rng.random() < 0.5 else -1.0
            for ti in ts:
                if rng.random() < 0.12:
                    sign = -sign
                Pb, Tb, _ = sample_polyline(pts, [ti * main_len])
                base = Pb[0]
                T = Tb[0]
                side = np.cross(T, np.array([0.0, 0.0, 1.0]))
                if np.linalg.norm(side) < 1e-4:
                    side = np.array([1.0, 0.0, 0.0])
                side = unit(side)
                beta = rng.uniform(0.62, 0.95)
                upbias = rng.uniform(0.05, 0.18)
                d = unit(math.cos(beta) * T + math.sin(beta) * (sign * side)
                         + upbias * np.array([0.0, 0.0, 1.0]))
                ltw = L * (0.11 + 0.16 * math.sin(math.pi * min(1.0, ti * 1.05))) * rng.uniform(0.85, 1.15)
                ltw = max(0.045, ltw)
                s = np.linspace(0.0, 1.0, 4)
                droop2 = rng.uniform(0.06, 0.12)
                bend = rng.uniform(0.03, 0.08)
                tw_pts = (base[None, :] + d[None, :] * (ltw * s)[:, None]
                          + np.array([0.0, 0.0, -1.0])[None, :] * (ltw * droop2 * s ** 2)[:, None]
                          + (sign * side)[None, :] * (ltw * bend * s ** 2)[:, None])
                add_wood(tw_pts, 0.0045, 0.0012, 4)
                add_needles(tw_pts, 0.07 * ltw, 0.0088, 3, (0.028, 0.044),
                            (0.0014, 0.0021), twig_radius=0.0022)
                sign = -sign
            branches.append({"pts": pts, "L": L, "u": uu, "theta": theta, "z0": z0})

    # top leader spike
    lead_pts = np.array([[0.0, 0.0, 2.70], [0.008, 0.004, 2.78],
                         [0.004, -0.004, 2.86], [0.0, 0.0, 2.93]])
    add_wood(lead_pts, 0.012, 0.002, 4)
    add_needles(lead_pts, 0.0, 0.008, 4, (0.036, 0.058), (0.0020, 0.0030), twig_radius=0.004)
    # a few short upward branches near the top
    for k in range(8):
        zt = 2.70 + 0.026 * k
        th = k * 2.1 + 0.4
        Lt = 0.16 - 0.014 * k
        tt = np.linspace(0.0, 1.0, 5)
        rr = 0.02 + Lt * tt
        zz = zt + Lt * (0.55 * tt - 0.08 * tt * tt)
        p = np.stack([rr * np.cos(th + 0.2 * tt), rr * np.sin(th + 0.2 * tt), zz], axis=1)
        add_wood(p, 0.006, 0.0015, 4)
        add_needles(p, 0.0, 0.009, 3, (0.032, 0.050), (0.0018, 0.0026), twig_radius=0.003)

    print(f"[tree] needles={nv_n // 6}, needle tris={nv_n * 2}, wood verts={nv_w}, branches={len(branches)}")

    needles = build_mesh("FirNeedles", np.concatenate(needle_V), np.concatenate(needle_F),
                         colors=np.concatenate(needle_C), smooth=False,
                         materials=[mats["needles"]])
    wood = build_mesh("FirWood", np.concatenate(wood_V), np.concatenate(wood_F),
                      smooth=True, materials=[mats["bark"]])

    # trunk
    ntr = 10
    ztr = np.linspace(0.06, 2.78, ntr)
    rtr = 0.078 * (1.0 - (ztr - 0.06) / 2.9) + 0.012
    tr_pts = np.stack([0.012 * np.sin(ztr * 1.1), 0.012 * np.cos(ztr * 0.9), ztr], axis=1)
    Vt, Ft = tube_arrays(tr_pts, rtr, sides=12)
    trunk = build_mesh("FirTrunk", Vt, Ft, smooth=True, materials=[mats["bark"]])
    return {"branches": branches, "needles": needles, "wood": wood, "trunk": trunk}


# ----------------------------------------------------------------------------
# ornaments
# ----------------------------------------------------------------------------
def _mesh_data(name, V, F, material, smooth=True):
    ob = build_mesh(name, V, F, smooth=smooth, materials=[material])
    me = ob.data
    me.name = name
    bpy.data.objects.remove(ob, do_unlink=True)
    return me


def _drop_profile():
    s = np.linspace(0.008, 0.992, 28)
    z = -1.25 + 2.25 * s
    r = np.sin(np.pi * s) ** 0.82
    r = r / r.max()
    return list(zip(r, z))


def place_ornaments(rng, branches, ribbon_pts, camera_pos, mats, count_scale=1.0):
    colors = [
        ("crimson", "#820c13", 0.15, 0.07, 1.0, 0.22, 0.0),
        ("gold", "#e3a532", 1.0, 0.11, 0.35, 0.19, 0.0),
        ("royal", "#12339a", 0.75, 0.07, 1.0, 0.14, 0.0),
        ("silver", "#d6d0c2", 1.0, 0.13, 0.3, 0.13, 0.0),
        ("emerald", "#0f6a2a", 0.55, 0.07, 1.0, 0.11, 0.0),
        ("pearl", "#e6d8bc", 0.0, 0.21, 0.85, 0.11, 0.0),
        ("burgundy", "#4a0d18", 0.0, 0.5, 0.25, 0.10, 0.5),
    ]
    orn_mats = {}
    for name, hx, met, rough, coat, w, sheen in colors:
        orn_mats[name] = make_ornament_mat("Orn_" + name, hx, metallic=met, rough=rough,
                                           coat=coat, sheen=sheen)
    cap_mat = make_ornament_mat("OrnCapGold", "#d9a03c", metallic=1.0, rough=0.22, coat=0.3)
    string_mat = principled("OrnString", rgb("#2a2018"), rough=0.8)[0]

    shapes = {"ball": uv_sphere_data(48, 26),
              "ribbed": uv_sphere_data(48, 26, ribs=12, rib_amp=0.022),
              "drop": lathe_data(_drop_profile(), 40)}
    mesh_cache = {}

    def get_body_mesh(shape, color):
        key = (shape, color)
        if key not in mesh_cache:
            V, F = shapes[shape]
            mesh_cache[key] = _mesh_data(f"OrnMesh_{shape}_{color}", V, F, orn_mats[color], smooth=True)
        return mesh_cache[key]

    cap_mesh = _mesh_data("OrnCapMesh", *lathe_data(
        [(0.72, -0.5), (1.0, -0.32), (1.0, 0.34), (0.78, 0.5)], 20), cap_mat, smooth=True)
    loop_mesh = _mesh_data("OrnLoopMesh", *torus_data(1.0, 0.22, 20, 8), cap_mat, smooth=True)

    # candidate hang points from branches (outer part)
    cands = []
    for bi, br in enumerate(branches):
        total = float(np.linalg.norm(np.diff(br["pts"], axis=0), axis=1).sum())
        P, T, _ = sample_polyline(br["pts"], [0.84 * total])
        p = P[0]
        az = math.atan2(p[1], p[0])
        cam_az = math.atan2(camera_pos[1], camera_pos[0])
        d = abs(((az - cam_az + math.pi) % (2 * math.pi)) - math.pi)
        w = 1.0 if d < 1.55 else (0.45 if d < 2.2 else 0.06)
        cands.append((bi, p, w))
    cw = np.array([c[2] for c in cands], dtype=np.float64)
    cw /= cw.sum()
    ribbon = np.asarray(ribbon_pts, dtype=np.float64)

    size_classes = [(0.080, 0.094, 9), (0.060, 0.073, 19), (0.042, 0.055, 28)]
    specs = []
    for lo, hi, cnt in size_classes:
        for _ in range(int(round(cnt * count_scale))):
            specs.append(rng.uniform(lo, hi))
    rng.shuffle(specs)
    color_names = [c[0] for c in colors]
    color_w = np.array([c[5] for c in colors], dtype=np.float64)
    color_w /= color_w.sum()

    placed = []
    used_branches = set()
    tries = 0
    for r in specs:
        for _ in range(120):
            tries += 1
            ci = int(rng.choice(len(cands), p=cw))
            bi, hang, _ = cands[ci]
            if bi in used_branches:
                continue
            radial = unit(np.array([hang[0], hang[1], 0.0]))
            string_len = rng.uniform(0.012, 0.032)
            center = hang + radial * rng.uniform(-0.01, 0.015)
            center[2] = hang[2] - 1.21 * r - string_len
            if center[2] - 1.25 * r < 0.56 or center[2] + r > 2.72:
                continue
            if math.hypot(center[0], center[1]) < 0.28:
                continue
            ok = True
            for (pc, pr, _) in placed:
                if np.linalg.norm(center - pc) < (r + pr) * 1.06 + 0.025:
                    ok = False
                    break
            if not ok:
                continue
            if len(ribbon) and np.linalg.norm(ribbon - center, axis=1).min() < r + 0.03:
                continue
            color = str(rng.choice(color_names, p=color_w))
            shape = str(rng.choice(["ball", "ribbed", "drop"], p=[0.5, 0.27, 0.23]))
            if shape == "drop" and r > 0.075:
                shape = "ball"
            placed.append((center, r, (color, shape, hang, string_len)))
            used_branches.add(bi)
            break

    for k, (center, r, (color, shape, hang, string_len)) in enumerate(placed):
        body = link_object(f"Orn_{k}", get_body_mesh(shape, color),
                           location=tuple(center), rotation=(0, 0, rng.uniform(0, 2 * math.pi)),
                           scale=(r, r, r))
        cap_z = center[2] + r * 1.03
        link_object(f"OrnCap_{k}", cap_mesh, location=(center[0], center[1], cap_z),
                    scale=(0.17 * r, 0.17 * r, 0.16 * r))
        loop_z = center[2] + r * 1.11 + 0.05 * r
        link_object(f"OrnLoop_{k}", loop_mesh, location=(center[0], center[1], loop_z),
                    rotation=(math.pi / 2, 0, 0), scale=(0.05 * r, 0.05 * r, 0.05 * r))
        top = np.array([center[0], center[1], center[2] + 1.21 * r])
        make_cylinder_between(f"OrnString_{k}", top, np.asarray(hang), 0.0011, string_mat, sides=6)
    print(f"[ornaments] placed {len(placed)} of {len(specs)} (tries {tries})")
    return placed


# ----------------------------------------------------------------------------
# fairy lights
# ----------------------------------------------------------------------------
def add_fairy_lights(rng, mats, density=1.0):
    wire_mat = principled("LightWire", rgb("#0b1a10"), rough=0.45)[0]
    em_mats = [
        make_emission_mat("BulbWarm", "#ffbf75", 29.0),
        make_emission_mat("BulbAmber", "#ff9a45", 25.0),
        make_emission_mat("BulbGold", "#ffd38f", 35.0),
    ]
    # spiral wire around the tree
    n = 520
    v = np.linspace(0.0, 1.0, n)
    z = Z_BOT + 0.05 + (Z_TOP - Z_BOT - 0.12) * v
    u = (z - Z_BOT) / (Z_TOP - Z_BOT)
    turns = 7.5
    th = 0.6 + turns * 2.0 * np.pi * v
    R = radius_profile(u) * 0.87 + 0.02 + 0.03 * np.sin(2.7 * th + 1.1) + 0.015 * np.sin(6.3 * th)
    R = np.maximum(R, 0.06)
    z = z + 0.02 * np.sin(4.1 * th)
    pts = np.stack([R * np.cos(th), R * np.sin(th), z], axis=1)
    Vw, Fw = tube_arrays(pts, np.full(n, 0.0022), sides=4)
    build_mesh("FairyWire", Vw, Fw, smooth=True, materials=[wire_mat])

    # bulb base mesh (axis +Z: tip at -Z, socket at +Z)
    prof = [(0.0010, -0.0105), (0.0036, -0.0088), (0.0054, -0.0044), (0.0058, 0.0),
            (0.0051, 0.0035), (0.0034, 0.0062), (0.0023, 0.0088), (0.0020, 0.0115)]
    Vb, Fb = lathe_data(prof, 10)
    total_len = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
    spacing = 0.108 / max(density, 0.2)
    ns = int(total_len / spacing)
    s = (np.arange(ns) + 0.5) * spacing
    P, T, _ = sample_polyline(pts, s)
    nb = len(P)
    allV, allF, mat_idx = [], [], []
    v_off = 0
    for i in range(nb):
        p = P[i]
        radial = unit(np.array([p[0], p[1], 0.0]))
        pos = p + radial * rng.uniform(0.0, 0.03) + np.array([0, 0, rng.uniform(-0.032, -0.006)])
        pos = pos + T[i] * rng.uniform(-0.02, 0.02)
        tipdir = unit(radial * rng.uniform(0.15, 0.6) + np.array([0, 0, -rng.uniform(0.7, 1.2)])
                      + T[i] * rng.uniform(-0.25, 0.25))
        Rm = basis_from_z(-tipdir)
        Vt = Vb @ Rm.T + pos
        allV.append(Vt)
        allF.append(Fb + v_off)
        mi = int(rng.choice([0, 1, 2], p=[0.55, 0.25, 0.20]))
        mat_idx.append(np.full(len(Fb), mi, dtype=np.int32))
        v_off += len(Vt)
    build_mesh("FairyBulbs", np.concatenate(allV), np.concatenate(allF), smooth=True,
               materials=em_mats, mat_indices=np.concatenate(mat_idx))
    print(f"[lights] wire len={total_len:.1f}m bulbs={nb}")
    return pts
