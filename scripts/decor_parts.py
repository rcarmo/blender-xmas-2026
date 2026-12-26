"""Velvet ribbon, star topper, tree skirt and wrapped gifts."""
import bpy
import bmesh
import math
import numpy as np
from scene_lib import (rgb, unit, build_mesh, lathe_data, torus_data, tube_arrays, box_data,
                       link_object, rot_z, basis_from_z)
from tree_parts import Z_BOT, Z_TOP, radius_profile


# ----------------------------------------------------------------------------
# ribbon wound around the tree
# ----------------------------------------------------------------------------
def add_ribbon(rng, mat, turns=3.1, width=0.054):
    n = 1500
    th = np.linspace(0.0, turns * 2.0 * np.pi, n) + 0.85
    v = np.linspace(0.0, 1.0, n)
    z_base = 0.66 + v * (2.70 - 0.66)
    u = (z_base - Z_BOT) / (Z_TOP - Z_BOT)
    R = radius_profile(u) * 0.93 + 0.022
    attach = 2.0 * np.pi / 7.0
    frac = (th / attach) % 1.0
    sag = 0.042 * np.sin(np.pi * frac) ** 1.3
    z = z_base - sag
    R = R + 0.022 * np.sin(np.pi * frac)
    pts = np.stack([R * np.cos(th), R * np.sin(th), z], axis=1)
    T = unit(np.gradient(pts, axis=0))
    O = unit(np.stack([pts[:, 0], pts[:, 1], np.full(n, 0.5)], axis=1))
    Wd = unit(np.cross(O, T))
    Nn = np.cross(T, Wd)
    twist = 0.55 * np.sin(1.7 * th + 0.4) + 0.22 * np.sin(3.1 * th + 1.0)
    W2 = unit(Wd * np.cos(twist)[:, None] + Nn * np.sin(twist)[:, None])
    N2 = unit(np.cross(T, W2))
    half = width / 2.0
    V = np.empty((n, 3, 3))
    V[:, 0, :] = pts - W2 * half
    V[:, 1, :] = pts + N2 * 0.003
    V[:, 2, :] = pts + W2 * half
    V = V.reshape(-1, 3)
    arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    vv = arc / 0.35
    F, UV = [], []
    for i in range(n - 1):
        a = i * 3
        b = (i + 1) * 3
        F.append((a, a + 1, b + 1, b))
        UV.extend([(0.0, vv[i]), (0.5, vv[i]), (0.5, vv[i + 1]), (0.0, vv[i + 1])])
        F.append((a + 1, a + 2, b + 2, b + 1))
        UV.extend([(0.5, vv[i]), (1.0, vv[i]), (1.0, vv[i + 1]), (0.5, vv[i + 1])])
    ob = build_mesh("VelvetRibbon", V, F, uvs=np.array(UV), smooth=True, materials=[mat])
    sol = ob.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.0016
    sol.offset = 0.0
    print(f"[ribbon] length={arc[-1]:.1f}m turns={turns}")
    return pts


# ----------------------------------------------------------------------------
# star topper
# ----------------------------------------------------------------------------
def add_star(mat, center=(0.0, 0.0, 3.0), outer=0.175, inner=0.07, thickness=0.036,
             bevel=0.008, yaw=0.47):
    bm = bmesh.new()
    n = 10
    vf, vb = [], []
    for i in range(n):
        ang = math.pi / 2.0 + i * math.pi / 5.0
        rad = outer if i % 2 == 0 else inner
        x = rad * math.cos(ang)
        z = rad * math.sin(ang)
        vf.append(bm.verts.new((x, -thickness / 2.0, z)))
        vb.append(bm.verts.new((x, thickness / 2.0, z)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vf[i], vf[j], vb[j], vb[i]])
    bm.faces.new(list(reversed(vf)))
    bm.faces.new(vb)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, offset_type='OFFSET',
                    segments=3, profile=0.5, affect='EDGES', clamp_overlap=True)
    me = bpy.data.meshes.new("StarTopper")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    try:
        me.set_sharp_from_angle(angle=math.radians(32))
    except Exception:
        pass
    ob = bpy.data.objects.new("StarTopper", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = center
    ob.rotation_euler = (0.0, 0.0, yaw)
    # small gold mount between foliage and star
    Vm, Fm = lathe_data([(0.020, -0.10), (0.032, -0.02), (0.024, 0.03)], 16)
    mount = build_mesh("StarMount", Vm, Fm, smooth=True, materials=[mat])
    mount.location = (0.0, 0.0, 2.86)
    return ob


# ----------------------------------------------------------------------------
# tree skirt + fur trim
# ----------------------------------------------------------------------------
def add_skirt(rng, velvet_mat, fur_mat):
    R0 = 0.80
    nr, nseg = 26, 180
    f = np.linspace(0.06, 1.0, nr)
    ang = np.linspace(0.0, 2.0 * np.pi, nseg, endpoint=False)
    F_, A_ = np.meshgrid(f, ang, indexing='ij')
    hem = R0 * (1.0 + 0.025 * np.sin(7.0 * A_ + 0.4))
    rr = F_ * hem * (1.0 + 0.02 * F_ ** 2 * np.sin(11.0 * A_ + 0.6))
    z = (0.020 + 0.010 * F_ ** 2 + 0.016 * F_ ** 1.8 * np.sin(9.0 * A_ + 2.2 * F_ + 0.7)
         + 0.006 * F_ * np.sin(3.0 * A_))
    V = np.stack([rr * np.cos(A_), rr * np.sin(A_), z], axis=-1).reshape(-1, 3)
    Fq = []
    for i in range(nr - 1):
        for j in range(nseg):
            j2 = (j + 1) % nseg
            Fq.append((i * nseg + j, i * nseg + j2, (i + 1) * nseg + j2, (i + 1) * nseg + j))
    ob = build_mesh("TreeSkirt", V, Fq, smooth=True, materials=[velvet_mat])
    sol = ob.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.003
    sol.offset = 0.0

    # fluffy trim ring around the hem
    hem_r = R0 * (1.0 + 0.025 * np.sin(7.0 * ang + 0.4))
    trim_pts = np.stack([hem_r * np.cos(ang), hem_r * np.sin(ang),
                         0.034 + 0.006 * np.sin(9.0 * ang + 0.3)], axis=1)
    trim_pts = np.vstack([trim_pts, trim_pts[0]])
    radii = 0.022 * (1.0 + 0.18 * np.sin(19.0 * ang + 0.5) + 0.1 * np.sin(31.0 * ang))
    radii = np.append(radii, radii[0])
    Vf, Ff = tube_arrays(trim_pts, radii, sides=10)
    build_mesh("SkirtFur", Vf, Ff, smooth=True, materials=[fur_mat])
    return ob


# ----------------------------------------------------------------------------
# wrapped gifts with bows
# ----------------------------------------------------------------------------
def _loop_strip(R, yaw, w_bow, top_z, segs=26):
    t = np.linspace(0.0, 2.0 * np.pi, segs)
    x = R * (1.0 - np.cos(t))
    z = 0.36 * R + 0.46 * R * np.sin(t) + 0.14 * R * (1.0 - np.cos(t))
    wid = w_bow * (0.55 + 0.45 * np.sin(t / 2.0) ** 0.7)
    local = np.stack([x, np.zeros_like(x), z], axis=1)
    Rz = rot_z(yaw)
    local = local @ Rz.T + np.array([0.0, 0.0, top_z])
    side = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
    A = local - side[None, :] * (wid / 2.0)[:, None]
    B = local + side[None, :] * (wid / 2.0)[:, None]
    V = np.concatenate([A, B], axis=0)
    n = len(t)
    F = []
    for i in range(n - 1):
        F.append((i, i + 1, n + i + 1, n + i))
    return V, np.asarray(F, dtype=np.int32)


def _tail_strip(yaw, length, width, top_z, segs=10):
    s = np.linspace(0.0, 1.0, segs)
    d = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    side = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
    path = np.stack([d[0] * length * s, d[1] * length * s,
                     top_z + 0.02 * (1.0 - s) ** 1.5 + 0.004 * s], axis=1)
    w = width * (1.0 - 0.15 * s)
    A = path - side[None, :] * (w / 2.0)[:, None]
    B = path + side[None, :] * (w / 2.0)[:, None]
    V = np.concatenate([A, B], axis=0)
    n = len(s)
    F = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    return V, np.asarray(F, dtype=np.int32)


def make_gift(name, center_xy, dims, yaw, z_base, paper_mat, ribbon_mat, rng):
    w, d, h = dims
    Rz = rot_z(yaw)
    center = np.array([center_xy[0], center_xy[1], z_base + h / 2.0])
    V, F = box_data(w, d, h)
    ob = build_mesh(name + "_Box", V, F, smooth=True, materials=[paper_mat])
    ob.location = tuple(center)
    ob.rotation_euler = (0.0, 0.0, yaw)
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.width = min(0.009, min(dims) * 0.055)
    mod.segments = 3
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(40)
    mod.harden_normals = True

    # --- wrapping ribbon bands (box-local coords) ---
    rbw, th, e = 0.038, 0.0022, 0.0018
    pieces = [
        ((rbw, d + 2 * e, th), (0, 0, h / 2 + e)),
        ((rbw, d + 2 * e, th), (0, 0, -h / 2 - e)),
        ((rbw, th, h + 2 * e), (0, -d / 2 - e, 0)),
        ((rbw, th, h + 2 * e), (0, d / 2 + e, 0)),
        ((w + 2 * e, rbw, th), (0, 0, h / 2 + e)),
        ((w + 2 * e, rbw, th), (0, 0, -h / 2 - e)),
        ((th, rbw, h + 2 * e), (-w / 2 - e, 0, 0)),
        ((th, rbw, h + 2 * e), (w / 2 + e, 0, 0)),
    ]
    Vb_all, Fb_all, off = [], [], 0
    for dd, tt in pieces:
        Vp, Fp = box_data(*dd)
        Vb_all.append(Vp + np.array(tt))
        Fb_all.append(Fp + off)
        off += len(Vp)
    Vb = np.concatenate(Vb_all) @ Rz.T + center
    Fb = np.concatenate(Fb_all)
    build_mesh(name + "_Bands", Vb, Fb, smooth=False, materials=[ribbon_mat])

    # --- bow (box-local coords then transform) ---
    top_z = h / 2.0 + e + 0.0015
    Rbow = float(np.clip(min(w, d) * 0.26, 0.060, 0.100))
    w_bow = 0.046
    Vs, Fs, off = [], [], 0
    loops = [(0.50, Rbow), (-0.50, Rbow), (1.55, Rbow * 0.86), (-1.55, Rbow * 0.86),
             (2.55, Rbow * 0.70), (-2.55, Rbow * 0.70)]
    for yw, rr in loops:
        Vl, Fl = _loop_strip(rr, yw, w_bow, top_z)
        Vs.append(Vl)
        Fs.append(Fl + off)
        off += len(Vl)
    for yw in (0.30, -0.30):
        Vl, Fl = _tail_strip(yw, min(0.20, 0.52 * max(w, d)), w_bow * 0.95, top_z)
        Vs.append(Vl)
        Fs.append(Fl + off)
        off += len(Vl)
    Vk, Fk = box_data(0.052, 0.038, 0.036)
    Vk = Vk + np.array([0.0, 0.0, top_z + 0.36 * Rbow * 0.8])
    Vs.append(Vk)
    Fs.append(Fk + off)
    Vbow = np.concatenate(Vs) @ Rz.T + center
    Fbow = np.concatenate(Fs)
    bow = build_mesh(name + "_Bow", Vbow, Fbow, smooth=True, materials=[ribbon_mat])
    sol = bow.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.0012
    sol.offset = 0.0
    return ob


def add_gifts(rng, mats):
    gifts = [
        # name, (x, y), (w, d, h), yaw, z_base, paper, ribbon
        ("GiftRed", (-0.74, -0.72), (0.50, 0.40, 0.32), math.radians(14), 0.024, "paper_red", "ribbon_gold"),
        ("GiftGreen", (0.28, -0.56), (0.40, 0.34, 0.28), math.radians(-20), 0.024, "paper_green", "ribbon_cream"),
        ("GiftNavy", (-0.22, -0.78), (0.38, 0.30, 0.13), math.radians(28), 0.024, "paper_navy", "ribbon_gold"),
        ("GiftKraft", (-0.30, -0.38), (0.24, 0.22, 0.20), math.radians(-8), 0.024, "paper_kraft", "ribbon_red"),
        ("GiftSlim", (-0.98, -0.22), (0.22, 0.22, 0.40), math.radians(25), 0.024, "paper_navy", "ribbon_gold"),
        ("GiftCream", (0.86, -0.44), (0.30, 0.26, 0.19), math.radians(-35), 0.024, "paper_cream", "ribbon_green"),
        ("GiftStack", (0.29, -0.58), (0.28, 0.22, 0.09), math.radians(8), 0.024 + 0.28, "paper_cream", "ribbon_red"),
    ]
    for name, xy, dims, yaw, zb, pk, rk in gifts:
        make_gift(name, xy, dims, yaw, zb, mats[pk], mats[rk], rng)
    print(f"[gifts] {len(gifts)} gifts")
