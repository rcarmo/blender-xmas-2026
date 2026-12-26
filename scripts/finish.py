"""Denoise an EXR with OIDN, add bloom/vignette, tone-map with AgX and save PNG.

Usage:
  blender -b -P finish.py -- input.exr output.png [--exposure 0.6] [--look LOOK]
                              [--bloom 0.5] [--threshold 1.1] [--no-denoise]
                              [--no-bloom] [--no-vignette]
"""
import sys
import os
import shutil
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OIDN = os.environ.get("OIDN_BIN") or os.path.join(ROOT, "tools", "oidn", "bin", "oidnDenoise")
if not os.path.exists(OIDN):
    OIDN = shutil.which("oidnDenoise") or OIDN

import bpy
import numpy as np


def write_pfm(path, arr):
    arr = np.ascontiguousarray(arr, dtype='<f4')
    h, w, c = arr.shape
    with open(path, 'wb') as f:
        f.write(b'PF\n')
        f.write(f'{w} {h}\n'.encode())
        f.write(b'-1.0\n')
        f.write(arr.tobytes())


def read_pfm(path):
    with open(path, 'rb') as f:
        f.readline().strip()
        dims = f.readline().split()
        w, h = int(dims[0]), int(dims[1])
        scale = float(f.readline())
        dtype = '<f4' if scale < 0 else '>f4'
        data = np.frombuffer(f.read(), dtype=dtype).reshape(h, w, 3)
    return data.astype(np.float32)


def gblur(img, sigma):
    h, w, _ = img.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    k = np.exp(-2.0 * (np.pi ** 2) * (sigma ** 2) * (fx * fx + fy * fy)).astype(np.float32)
    out = np.empty_like(img)
    for c in range(3):
        out[:, :, c] = np.fft.irfft2(np.fft.rfft2(img[:, :, c]) * k, s=(h, w))
    return out


def add_bloom(arr, threshold=1.1, strength=0.5, scales=(5.0, 14.0, 36.0, 90.0)):
    bright = np.maximum(arr - threshold, 0.0)
    if bright.max() <= 0:
        return arr
    weights = (0.30, 0.30, 0.24, 0.16)
    acc = np.zeros_like(arr)
    for s, w in zip(scales, weights):
        acc += w * gblur(bright, s)
    # gentle warm halation on the widest halo
    acc[:, :, 0] *= 1.04
    acc[:, :, 2] *= 0.94
    return arr + acc * strength


def add_vignette(arr, strength=0.34, start=0.45, end=1.25):
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - (w - 1) / 2.0) / (w / 2.0)
    ny = (yy - (h - 1) / 2.0) / (h / 2.0)
    r = np.sqrt(nx * nx + ny * ny) / 1.35
    t = np.clip((r - start) / (end - start), 0.0, 1.0)
    vig = 1.0 - strength * (t ** 1.8)
    return arr * vig[..., None]


def load_exr(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4)[:, :, :3].copy()
    bpy.data.images.remove(img)
    return arr, w, h


def save_png(arr, w, h, out_png, exposure, look):
    scene = bpy.context.scene
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 15
    scene.display_settings.display_device = 'sRGB'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = look
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = 1.0
    img = bpy.data.images.new("FinalLinear", width=w, height=h, alpha=False, float_buffer=True)
    try:
        img.colorspace_settings.name = 'Linear Rec.709'
    except Exception:
        try:
            img.colorspace_settings.name = 'Non-Color'
        except Exception:
            pass
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = arr
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.save_render(out_png, scene=scene)
    bpy.data.images.remove(img)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) < 2:
        print("usage: finish.py -- input.exr output.png [options]")
        return
    in_exr, out_png = argv[0], argv[1]
    exposure, look = 0.65, "AgX - High Contrast"
    bloom_strength, threshold = 0.26, 1.45
    do_denoise, do_bloom, do_vig = True, True, True
    i = 2
    while i < len(argv):
        a = argv[i]
        if a == "--exposure":
            exposure = float(argv[i + 1]); i += 1
        elif a == "--look":
            look = argv[i + 1]; i += 1
        elif a == "--bloom":
            bloom_strength = float(argv[i + 1]); i += 1
        elif a == "--threshold":
            threshold = float(argv[i + 1]); i += 1
        elif a == "--no-denoise":
            do_denoise = False
        elif a == "--no-bloom":
            do_bloom = False
        elif a == "--no-vignette":
            do_vig = False
        i += 1

    t0 = time.time()
    arr, w, h = load_exr(in_exr)
    print(f"[finish] loaded {in_exr} {w}x{h} max={arr.max():.2f} mean={arr.mean():.4f}")
    tmpdir = os.path.join(ROOT, "renders", "tmp")
    os.makedirs(tmpdir, exist_ok=True)
    if do_denoise:
        c_pfm = os.path.join(tmpdir, "color.pfm")
        d_pfm = os.path.join(tmpdir, "denoised.pfm")
        write_pfm(c_pfm, arr)
        t1 = time.time()
        if not os.path.exists(OIDN):
            raise SystemExit("oidnDenoise not found: set OIDN_BIN or install it on PATH "
                             "(or place it at tools/oidn/bin/oidnDenoise)")
        subprocess.run([OIDN, "--hdr", c_pfm, "-o", d_pfm, "-q", "high",
                        "--threads", "12", "--verbose", "0"], check=True)
        arr = read_pfm(d_pfm)
        print(f"[finish] OIDN denoised in {time.time() - t1:.1f}s")
    if do_bloom:
        arr = add_bloom(arr, threshold=threshold, strength=bloom_strength)
    if do_vig:
        arr = add_vignette(arr)
    save_png(arr, w, h, out_png, exposure, look)
    print(f"[finish] saved {out_png} in {time.time() - t0:.1f}s total")


if __name__ == "__main__":
    main()
