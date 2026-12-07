#!/usr/bin/env python3
"""Studio renders of the SEED CAD models (pyrender + OSMesa + PIL compositing)."""
import os
os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
import math
import numpy as np
import trimesh
import pyrender
from PIL import Image, ImageDraw, ImageFilter
from trimesh.transformations import rotation_matrix as RM

SS = 2                      # supersampling
BG_TOP = (8, 12, 11)
BG_BOTTOM = (22, 31, 27)
FLOOR = 0.0

def rx(deg, axis='x'):
    axes={'x':[1,0,0],'y':[0,1,0],'z':[0,0,1]}
    return RM(math.radians(deg), axes[axis])

def load_glb(path, transform=None, shift=None):
    s = trimesh.load(path, force="scene")
    out = []
    for node in s.graph.nodes_geometry:
        T, name = s.graph.get(node)
        m = s.geometry[name].copy()
        m.apply_transform(T)
        if shift is not None:
            m.apply_translation(shift)
        if transform is not None:
            m.apply_transform(transform)
        col = (0.75, 0.75, 0.72)
        vc = getattr(m.visual, "vertex_colors", None)
        if vc is not None and len(vc):
            col = tuple(np.asarray(vc)[:, :3].mean(0) / 255.0)
        out.append((name, m, col))
    return out

def load_stl_parts(paths, transform, palette):
    out = []
    for path in paths:
        name = os.path.basename(path)[:-4]
        m = trimesh.load(path)
        m.apply_transform(transform)
        c = palette(name)
        out.append((name, m, c))
    return out

def mat_for(name, color):
    n = name.lower()
    rough, metal = 0.55, 0.0
    if any(k in n for k in ("esp32", "ttgo", "cc1101", "pins", "wandler", "lipo", "akku")):
        rough = 0.45
    if "servo" in n:
        rough = 0.40
    if "antenne" in n:
        rough, metal = 0.28, 0.55
    if any(k in n for k in ("led", "oled")):
        rough = 0.25
    mat = pyrender.MetallicRoughnessMaterial(
        baseColorFactor=[*color, 1.0], metallicFactor=metal, roughnessFactor=rough,
    )
    if any(k in n for k in ("led", "oled")):
        mat.emissiveFactor = [*(np.array(color) * 0.8).tolist()]
    return mat

def look(eye, tgt, up=(0, 0, 1)):
    f = np.array(tgt, float) - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = r, u, -f, eye
    return M

def _ssao(color, depth, strength=0.75, radius_px=26, bias=0.0015):
    """Screen-space ambient occlusion from the depth buffer.

    Objects that touch each other get a dark seam; exposed surfaces stay clean.
    depth: float32 metres, 0 = background.
    """
    from PIL import Image, ImageFilter
    from scipy.ndimage import maximum_filter
    h, w = depth.shape
    z = np.where(depth > 0, depth, 0).astype(np.float32)
    near = (z > 0) & (z == maximum_filter(z, size=radius_px))
    occ = near.astype(np.float32)
    occ = np.asarray(Image.fromarray((occ * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius_px / 2)), dtype=np.float32) / 255.0
    ao = 1.0 - strength * np.clip(occ - bias, 0, 1)
    ao[depth <= 0] = 1.0
    return ao


def finish(img_rgba, depth, floor_y, sheet_soft=0.62):
    """Background, soft shadows, reflection and vignette compositing."""
    W, H = img_rgba.size
    img = img_rgba
    alpha = np.asarray(img)[:, :, 3].astype(np.float32) / 255.0

    # --- background: vertical gradient + radial glow
    yy = np.linspace(0, 1, H)[:, None, None]
    bg = (np.array(BG_TOP)[None, None, :] * (1 - yy) + np.array(BG_BOTTOM)[None, None, :] * yy)
    bg = np.repeat(bg, W, axis=1)
    gx, gy = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
    rad = np.exp(-2.2 * (gx ** 2 + (gy * 0.72 + 0.12) ** 2))
    for i, c in enumerate(GLOW):
        bg[:, :, i] += rad * 255 * c
    canvas = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    mask = Image.fromarray((alpha * 255).astype(np.uint8))
    ys = np.where(alpha.max(1) > 0.02)[0]
    bottom = int(ys.max()) if len(ys) else H
    depth_scale = 2600.0

    # --- contact shadow as a very soft black sprite under the object (no hard edge possible)
    cs = Image.new("L", (W, H), 0)
    cs.paste(mask, (0, 0))
    flat_h = max(90, int(H * 0.30))
    cs = cs.filter(ImageFilter.GaussianBlur(70)).resize((W, flat_h), Image.LANCZOS)
    cs = cs.filter(ImageFilter.GaussianBlur(30)).point(lambda v: int(v * sheet_soft))
    sprite = Image.new("RGBA", (W, flat_h), (0, 0, 0, 0))
    sprite.putalpha(cs)
    canvas.alpha_composite(sprite, (0, bottom - int(flat_h * 0.62)))

    # --- floor reflection, faded out quickly
    if REFLECT:
        flip = img.transpose(Image.FLIP_TOP_BOTTOM)
        arr = np.asarray(flip).astype(np.float32)
        fade = (np.linspace(REFLECT, 0.0, H) ** 2)[:, None]
        arr[:, :, 3] *= fade
        arr[:, :, :3] *= 0.5
        refl = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(6))
        canvas.alpha_composite(refl, (0, bottom - (H - bottom)))

    canvas.alpha_composite(img, (0, 0))

    # --- vignette
    vx, vy = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
    vig = 1.0 - 0.42 * np.clip((vx ** 2 * 0.9 + vy ** 2 * 0.75) - 0.25, 0, 2) ** 1.2
    arr = np.asarray(canvas).astype(np.float32)
    arr[:, :, :3] *= vig[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").convert("RGB")


def depth_norm(depth):
    return depth


def render(items, path_out, az, el, margin=1.18, fov=30, W=2400, H=1500,
           target_bias=(0, 0, 0), floor=True, shadow=0.62, reflect=0.20,
           glow=(0.10, 0.22, 0.16), zoom=1.0, fit_items=None, alpha=1.0,
           ao=0.62, exposure=1.0):
    global GLOW, REFLECT
    GLOW, REFLECT = glow, reflect
    lo = np.min([m.bounds[0] for _, m, _ in items], axis=0)
    hi = np.max([m.bounds[1] for _, m, _ in items], axis=0)
    center = (lo + hi) / 2 + np.array(target_bias)
    radius = float(np.linalg.norm(hi - lo)) / 2

    sc = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[0.30, 0.31, 0.30])
    for name, m, c in items:
        mat = mat_for(name, c)
        if alpha < 1.0:
            mat.baseColorFactor = [*mat.baseColorFactor[:3], alpha]
            mat.alphaMode = "BLEND"
        sc.add(pyrender.Mesh.from_trimesh(m, material=mat, smooth=True))

    a, e = math.radians(az), math.radians(el)
    direction = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    d = radius / math.sin(math.radians(fov / 2)) * margin / zoom
    eye = center + d * direction
    pose = look(eye, center)

    # auto-fit against a vertex sample
    samples = []
    for _, m, _ in (fit_items or items):
        v = np.asarray(m.vertices)
        if len(v):
            samples.append(v[:: max(1, len(v) // 2000)])
    pts = np.vstack(samples)
    tan_h = math.tan(math.radians(fov / 2))
    aspect = W / H
    for _ in range(5):
        V = np.linalg.inv(pose)
        p = pts @ V[:3, :3].T + V[:3, 3]
        z = np.maximum(-p[:, 2], 1e-6)
        nx = p[:, 0] / z / (tan_h * aspect)
        ny = p[:, 1] / z / tan_h
        mnx, mxx, mny, mxy = nx.min(), nx.max(), ny.min(), ny.max()
        scale = max((mxx - mnx) / 1.62, (mxy - mny) / 1.42)
        if abs(scale - 1) > 0.01:
            d *= scale
            eye = center + d * direction
            pose = look(eye, center)
            continue
        cx, cy = (mnx + mxx) / 2, (mny + mxy) / 2
        if abs(cx) < 0.01 and abs(cy) < 0.01:
            break
        right = np.array(pose)[:3, 0]
        up = np.array(pose)[:3, 1]
        shift = right * (cx * tan_h * aspect * d) + up * (cy * tan_h * d)
        center = center + shift
        eye = eye + shift
        pose = look(eye, center)

    cam = pyrender.PerspectiveCamera(yfov=math.radians(fov))
    sc.add(cam, pose=pose)

    def dir_light(vec, intensity, color):
        pos = center + np.array(vec, float) * radius
        sc.add(pyrender.DirectionalLight(intensity=intensity, color=color), pose=look(pos, center))

    # big, soft key light from above-front, gentle cool fill, soft green rim from behind
    key_dir = np.array([math.cos(e) * math.cos(a - 0.55), math.cos(e) * math.sin(a - 0.55), math.sin(e) + 1.15])
    dir_light(key_dir, 2.1, (1.0, 0.97, 0.93))
    dir_light([-math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), 0.55], 0.75, (0.58, 0.72, 0.95))
    dir_light([-math.cos(e) * math.cos(a), -math.cos(e) * math.sin(a), 0.35], 1.05, (0.62, 0.9, 0.98))
    dir_light([-direction[0], -direction[1], direction[2] * 0.5], 0.8, (1.0, 0.98, 0.95))

    r = pyrender.OffscreenRenderer(int(W * SS), int(H * SS))
    color, depth = r.render(sc, flags=pyrender.RenderFlags.RGBA)
    color = color.astype(np.float32)

    # ambient occlusion from the depth buffer
    if ao > 0:
        ao_map = _ssao(color, depth, strength=ao)
        ao_map = np.repeat(ao_map[:, :, None], 3, axis=2)
        color[:, :, :3] *= ao_map

    # gentle highlight roll-off instead of hard clipping
    x = color[:, :, :3] / 255.0
    x = np.where(x > 0.80, 0.80 + (1 - np.exp(-(x - 0.80) * 2.6)) * 0.20, x) * exposure
    color[:, :, :3] = np.clip(x, 0, 1) * 255
    color[:, :, 3] = color[:, :, 3]

    img = Image.fromarray(np.clip(color, 0, 255).astype(np.uint8), "RGBA").resize((W, H), Image.LANCZOS)
    al = np.asarray(img)[:, :, 3]
    ys = np.where(al.max(1) > 2)[0]
    floor_y = int(ys.max()) if len(ys) else H
    if not floor:
        floor_y = H
    finish(img, depth, floor_y, sheet_soft=shadow).save(path_out, optimize=True)
    print("wrote", path_out)


def _ssao_unused():
    pass


if __name__ == "__main__":
    print("module")
