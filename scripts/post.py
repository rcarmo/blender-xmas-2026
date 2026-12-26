"""Final display-space polish: subtle split-tone, saturation, sharpening and film grain.

Usage: python3.13 post.py in.png out.png [--grain 0.012] [--sharpen 0.22] [--no-grade]
"""
import sys
import numpy as np
from PIL import Image, ImageFilter


def main():
    argv = sys.argv[1:]
    src, dst = argv[0], argv[1]
    grain = 0.012
    sharpen = 0.22
    grade = True
    i = 2
    while i < len(argv):
        if argv[i] == "--grain":
            grain = float(argv[i + 1]); i += 1
        elif argv[i] == "--sharpen":
            sharpen = float(argv[i + 1]); i += 1
        elif argv[i] == "--no-grade":
            grade = False
        i += 1
    im = Image.open(src).convert("RGB")
    img = np.asarray(im).astype(np.float32) / 255.0
    h, w, _ = img.shape
    if grade:
        lum = (0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2])
        sh = (1.0 - lum) ** 2
        hi = lum ** 2
        img[:, :, 0] *= 1.0 + 0.030 * hi - 0.018 * sh
        img[:, :, 1] *= 1.0 + 0.006 * hi + 0.004 * sh
        img[:, :, 2] *= 1.0 - 0.028 * hi + 0.030 * sh
        lum = (0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2])[:, :, None]
        img = lum + (img - lum) * 1.045
        img = np.clip(img, 0.0, 1.0)
    if sharpen > 0:
        pil = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        blur = np.asarray(pil.filter(ImageFilter.GaussianBlur(1.0))).astype(np.float32) / 255.0
        img = np.clip(img + sharpen * (img - blur), 0.0, 1.0)
    if grain > 0:
        rng = np.random.default_rng(1234)
        lum = (0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2])
        amp = grain * (0.55 + 0.55 * (1.0 - lum))
        n_mono = rng.normal(0.0, 1.0, (h, w)).astype(np.float32)
        n_chroma = rng.normal(0.0, 1.0, (h, w, 3)).astype(np.float32)
        n = (n_mono[:, :, None] + 0.28 * n_chroma) * amp[:, :, None]
        img = np.clip(img + n, 0.0, 1.0)
    out = (np.clip(img, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    Image.fromarray(out).save(dst, optimize=True)
    print(f"[post] saved {dst} grain={grain} sharpen={sharpen}")


if __name__ == "__main__":
    main()
