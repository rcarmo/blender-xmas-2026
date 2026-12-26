"""Shared helpers for the cinematic Christmas tree scene (Blender 4.3)."""
import bpy
import bmesh
import math
import numpy as np


# ----------------------------------------------------------------------------
# colour helpers
# ----------------------------------------------------------------------------
def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexc(h, alpha=1.0):
    """sRGB hex -> linear RGBA tuple."""
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (_lin(r), _lin(g), _lin(b), alpha)


def rgb(h):
    return hexc(h)[:3]


# ----------------------------------------------------------------------------
# numpy vector helpers
# ----------------------------------------------------------------------------
def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def xform(V, R=None, t=None, s=None):
    V = np.asarray(V, dtype=np.float64)
    if s is not None:
        V = V * np.asarray(s)
    if R is not None:
        V = V @ np.asarray(R).T
    if t is not None:
        V = V + np.asarray(t)
    return V


def basis_from_z(zdir):
    """Rotation matrix whose local +Z maps to zdir."""
    z = unit(zdir)
    ref = np.array([0.0, 0.0, 1.0]) if abs(z[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    x = unit(np.cross(ref, z))
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)


# ----------------------------------------------------------------------------
# mesh builders
# ----------------------------------------------------------------------------
def build_mesh(name, verts, faces, colors=None, uvs=None, smooth=False,
               materials=None, mat_indices=None, collection=None):
    """Fast builder for uniform-face meshes (tris or quads)."""
    verts = np.ascontiguousarray(verts, dtype=np.float32)
    faces = np.ascontiguousarray(faces, dtype=np.int32)
    nv, nf = len(verts), len(faces)
    k = faces.shape[1]
    me = bpy.data.meshes.new(name)
    me.vertices.add(nv)
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(nf * k)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.arange(0, nf * k, k, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(nf, k, dtype=np.int32))
    if mat_indices is not None:
        me.polygons.foreach_set("material_index", np.asarray(mat_indices, dtype=np.int32))
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(nf, dtype=np.bool_))
    me.update(calc_edges=True)
    if colors is not None:
        col = np.ones((nv, 4), dtype=np.float32)
        col[:, :3] = np.asarray(colors, dtype=np.float32)
        attr = me.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
        attr.data.foreach_set("color", col.ravel())
    if uvs is not None:
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", np.asarray(uvs, dtype=np.float32).ravel())
    if materials:
        for m in materials:
            me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def mesh_from_pydata(name, verts, faces, material=None, smooth=False, collection=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update(calc_edges=True)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=np.bool_))
    if material is not None:
        me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def link_object(name, mesh_data, location=(0, 0, 0), rotation=None, scale=(1, 1, 1),
                collection=None):
    ob = bpy.data.objects.new(name, mesh_data)
    ob.location = location
    if rotation is not None:
        ob.rotation_euler = rotation
    ob.scale = scale
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


# ----------------------------------------------------------------------------
# primitive data generators (all return verts, faces with uniform face size)
# ----------------------------------------------------------------------------
def lathe_data(profile, segments=24, close_ends=True):
    """Revolve (radius, z) profile around Z. Profile must have radius > 0.

    Returns quad mesh: V (n*segments,3), F ((n-1)*segments,4). Optional end caps
    are added as tiny fans made of quads (caller can ignore if ends are hidden).
    """
    prof = np.asarray(profile, dtype=np.float64)
    n = len(prof)
    ang = np.linspace(0.0, 2.0 * np.pi, segments, endpoint=False)
    ca, sa = np.cos(ang), np.sin(ang)
    V = np.empty((n, segments, 3), dtype=np.float64)
    for i, (r, z) in enumerate(prof):
        V[i, :, 0] = r * ca
        V[i, :, 1] = r * sa
        V[i, :, 2] = z
    F = []
    for i in range(n - 1):
        for j in range(segments):
            j2 = (j + 1) % segments
            F.append((i * segments + j, i * segments + j2,
                      (i + 1) * segments + j2, (i + 1) * segments + j))
    return V.reshape(-1, 3), np.asarray(F, dtype=np.int32)


def uv_sphere_data(segments=32, rings=20, ribs=0, rib_amp=0.0):
    """Unit sphere with quad faces (tiny rings at the poles)."""
    # polar angle from slightly above -pi/2 to slightly below pi/2, tiny end rings
    th = np.linspace(-np.pi / 2 + 0.045, np.pi / 2 - 0.045, rings)
    ang = np.linspace(0.0, 2.0 * np.pi, segments, endpoint=False)
    V = np.empty((rings, segments, 3), dtype=np.float64)
    for i, t in enumerate(th):
        rr = math.cos(t)
        zz = math.sin(t)
        rib = 1.0 + (rib_amp * math.cos(ribs * 1.0) if ribs else 0.0)
        # ribs vary around the circumference, handled below
        V[i, :, 0] = rr * np.cos(ang) * (1.0 + rib_amp * np.cos(ribs * ang) if ribs else 1.0)
        V[i, :, 1] = rr * np.sin(ang) * (1.0 + rib_amp * np.cos(ribs * ang) if ribs else 1.0)
        V[i, :, 2] = zz
    F = []
    for i in range(rings - 1):
        for j in range(segments):
            j2 = (j + 1) % segments
            F.append((i * segments + j, i * segments + j2,
                      (i + 1) * segments + j2, (i + 1) * segments + j))
    return V.reshape(-1, 3), np.asarray(F, dtype=np.int32)


def torus_data(major=1.0, minor=0.22, seg_major=28, seg_minor=10):
    V = []
    F = []
    for i in range(seg_major):
        a = 2 * np.pi * i / seg_major
        ca, sa = math.cos(a), math.sin(a)
        for j in range(seg_minor):
            b = 2 * np.pi * j / seg_minor
            r = major + minor * math.cos(b)
            V.append((r * ca, r * sa, minor * math.sin(b)))
    for i in range(seg_major):
        i2 = (i + 1) % seg_major
        for j in range(seg_minor):
            j2 = (j + 1) % seg_minor
            F.append((i * seg_minor + j, i2 * seg_minor + j,
                      i2 * seg_minor + j2, i * seg_minor + j2))
    return np.asarray(V, dtype=np.float64), np.asarray(F, dtype=np.int32)


def box_data(w, d, h):
    """Axis aligned box centred at origin. w=X, d=Y, h=Z."""
    x, y, z = w / 2.0, d / 2.0, h / 2.0
    V = np.array([[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z],
                  [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]], dtype=np.float64)
    F = np.array([[0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1],
                  [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]], dtype=np.int32)
    return V, F


def tube_arrays(points, radii, sides=5):
    pts = np.asarray(points, dtype=np.float64)
    n = len(pts)
    radii = np.broadcast_to(np.asarray(radii, dtype=np.float64), (n,))
    T = np.gradient(pts, axis=0)
    T = unit(T)
    ref = np.array([0.0, 0.0, 1.0])
    A = np.cross(T, ref)
    bad = np.linalg.norm(A, axis=1) < 1e-4
    if bad.any():
        A[bad] = np.cross(T[bad], np.array([1.0, 0.0, 0.0]))
    A = unit(A)
    B = np.cross(T, A)
    ang = np.linspace(0.0, 2.0 * np.pi, sides, endpoint=False)
    ca, sa = np.cos(ang), np.sin(ang)
    V = pts[:, None, :] + radii[:, None, None] * (
        ca[None, :, None] * A[:, None, :] + sa[None, :, None] * B[:, None, :])
    V = V.reshape(-1, 3)
    F = []
    for i in range(n - 1):
        for j in range(sides):
            j2 = (j + 1) % sides
            F.append((i * sides + j, i * sides + j2,
                      (i + 1) * sides + j2, (i + 1) * sides + j))
    return V, np.asarray(F, dtype=np.int32)


def sample_polyline(pts, s):
    """Sample points and unit tangents at arc lengths s along polyline pts."""
    pts = np.asarray(pts, dtype=np.float64)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = cum[-1]
    s = np.clip(np.asarray(s, dtype=np.float64), 0.0, total)
    idx = np.clip(np.searchsorted(cum, s, side='right') - 1, 0, len(seg) - 1)
    f = (s - cum[idx]) / np.maximum(seg[idx], 1e-12)
    P = pts[idx] + (pts[idx + 1] - pts[idx]) * f[:, None]
    T = unit(pts[idx + 1] - pts[idx])
    return P, T, total


def make_cylinder_between(name, p1, p2, radius, material, sides=8):
    p1 = np.asarray(p1, dtype=np.float64)
    p2 = np.asarray(p2, dtype=np.float64)
    pts = np.stack([p1, p2])
    V, F = tube_arrays(pts, np.array([radius, radius]), sides=sides)
    return build_mesh(name, V, F, smooth=True, materials=[material])


def make_light(name, ltype, location, energy, color=(1, 1, 1), size=None, size_y=None,
               target=None, radius=None, spot_size=None, spot_blend=0.4):
    ld = bpy.data.lights.new(name, type=ltype)
    ld.energy = energy
    ld.color = color
    if ltype == 'AREA':
        if size is not None:
            ld.size = size
        if size_y is not None:
            ld.shape = 'RECTANGLE'
            ld.size_y = size_y
    if ltype == 'POINT' and radius is not None:
        ld.shadow_soft_size = radius
    if ltype == 'SPOT':
        if spot_size is not None:
            ld.spot_size = spot_size
        ld.spot_blend = spot_blend
        if radius is not None:
            ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = location
    bpy.context.scene.collection.objects.link(ob)
    if target is not None:
        d = np.asarray(target, dtype=np.float64) - np.asarray(location, dtype=np.float64)
        from mathutils import Vector
        ob.rotation_euler = Vector(d).to_track_quat('-Z', 'Y').to_euler()
    return ob
