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

def render(items, path_out, az, el, margin=1.18, fov=30, W=2400, H=1500,
           target_bias=(0, 0, 0), floor=True, shadow=0.55, reflect=0.22,
           glow=(0.10, 0.22, 0.16), zoom=1.0, fit_items=None, alpha=1.0):
    # --- scene bounds
    lo = np.min([m.bounds[0] for _, m, _ in items], axis=0)
    hi = np.max([m.bounds[1] for _, m, _ in items], axis=0)
    center = (lo + hi) / 2 + np.array(target_bias)
    radius = float(np.linalg.norm(hi - lo)) / 2

    sc = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[0.13, 0.14, 0.13])
    for name, m, c in items:
        mat = mat_for(name, c)
        if alpha < 1.0:
            mat.baseColorFactor = [*mat.baseColorFactor[:3], alpha]
            mat.alphaMode = 'BLEND'
        sc.add(pyrender.Mesh.from_trimesh(m, material=mat, smooth=True))

    a, e = math.radians(az), math.radians(el)
    direction = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    d = radius / math.sin(math.radians(fov / 2)) * margin / zoom
    eye = center + d * direction
    pose = look(eye, center)

    # auto-fit: project a vertex sample, fit the silhouette into the frame and centre it
    samples = []
    for _, m, _ in (fit_items or items):
        v = np.asarray(m.vertices)
        if len(v):
            samples.append(v[:: max(1, len(v) // 2000)])
    pts = np.vstack(samples)
    tan_h = math.tan(math.radians(fov / 2))
    aspect = W / H
    for _ in range(4):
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
        # keep the camera looking along the same direction, move the whole rig
        center = center + shift
        eye = eye + shift
        pose = look(eye, center)
    cam = pyrender.PerspectiveCamera(yfov=math.radians(fov))
    sc.add(cam, pose=pose)

    # three-point light rig, relative to the camera
    def dir_light(vec, intensity, color):
        pos = center + np.array(vec, float) * radius
        sc.add(pyrender.DirectionalLight(intensity=intensity, color=color), pose=look(pos, center))

    key_dir = np.array([math.cos(e) * math.cos(a - 0.7), math.cos(e) * math.sin(a - 0.7), math.sin(e) + 0.55])
    dir_light(key_dir, 3.0, (1.0, 0.96, 0.90))
    dir_light([-math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), 0.35], 0.85, (0.55, 0.72, 1.0))
    dir_light([-math.cos(e) * math.cos(a), -math.cos(e) * math.sin(a), 0.15], 1.45, (0.55, 0.9, 0.95))

    r = pyrender.OffscreenRenderer(int(W * SS), int(H * SS))
    color, depth = r.render(sc, flags=pyrender.RenderFlags.RGBA)
    img = Image.fromarray(color, "RGBA").resize((W, H), Image.LANCZOS)
    alpha = np.asarray(img)[:, :, 3].astype(np.float32) / 255.0

    # --- projected floor line: lowest visible point of the object
    ys = np.where(alpha.max(1) > 0.02)[0]
    floor_y = int(ys.max()) if len(ys) else H

    # --- background: vertical gradient + radial glow
    yy = np.linspace(0, 1, H)[:, None, None]
    bg = (np.array(BG_TOP)[None, None, :] * (1 - yy) + np.array(BG_BOTTOM)[None, None, :] * yy)
    bg = np.repeat(bg, W, axis=1)
    gx, gy = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
    rad = np.exp(-2.2 * (gx ** 2 + (gy * 0.72 + 0.12) ** 2))
    for i, c in enumerate(glow):
        bg[:, :, i] += rad * 255 * c
    bg = np.clip(bg, 0, 255)
    canvas = Image.fromarray(bg.astype(np.uint8), "RGB").convert("RGBA")

    # --- soft contact shadow from the object silhouette
    if floor:
        sh = Image.new("L", (W, H), 0)
        mask = Image.fromarray((alpha * 255).astype(np.uint8))
        sh.paste(mask, (0, 0))
        sh = sh.filter(ImageFilter.GaussianBlur(22))
        sh = sh.point(lambda v: int(v * shadow))
        shadow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shadow_layer.putalpha(sh)
        # squash the shadow toward the floor line
        shadow_layer = shadow_layer.resize((int(W * 1.02), int(H * 0.55)), Image.LANCZOS)
        canvas.alpha_composite(shadow_layer, (-int(W * 0.01), floor_y - int(H * 0.55) + int(H * 0.16)))

    # --- fake floor reflection
    if reflect:
        flip = img.transpose(Image.FLIP_TOP_BOTTOM)
        arr = np.asarray(flip).astype(np.float32)
        h = arr.shape[0]
        fade = np.linspace(reflect, 0.0, h)[:, None]
        arr[:, :, 3] *= fade
        arr[:, :, :3] *= 0.55
        refl = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        refl = refl.filter(ImageFilter.GaussianBlur(3))
        canvas.alpha_composite(refl, (0, floor_y - (H - floor_y)))

    canvas.alpha_composite(img, (0, 0))

    # --- vignette
    vx, vy = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
    vig = 1.0 - 0.45 * np.clip((vx ** 2 * 0.9 + vy ** 2 * 0.75) - 0.25, 0, 2) ** 1.2
    arr = np.asarray(canvas).astype(np.float32)
    arr[:, :, :3] *= vig[:, :, None]
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA").convert("RGB").save(path_out, optimize=True)
    print("wrote", path_out)

if __name__ == "__main__":
    print("module")
