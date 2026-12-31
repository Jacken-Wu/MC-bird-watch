#!/usr/bin/env python3
"""鸟模型审查图。依赖 numpy 和 Pillow，直接从模组读取 GeckoLib 资源。

python tools/preview_birds.py
python tools/preview_birds.py sparrow tit --clip fly --yaw 15 --time 0 --time .125
python tools/preview_birds.py little_egret --clip forage --time 1.5 --yaw 90 --pitch 0

所有格子共用比例尺，同一行对齐地面。仅预览数值关键帧，不模拟 AI 状态切换或 Molang。
"""

import argparse
import json
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src/main/resources/assets/birdwatch"
MODELS = ASSETS / "geckolib/models"
ZERO = (0, 0, 0)


def sample(track, time):
    """取常量或时间序列的当前值。缓动类型来自终点关键帧。"""
    if not isinstance(track, dict) or "vector" in track:
        return np.array(track["vector"] if isinstance(track, dict) else track, dtype=float)
    keys = sorted((float(t), key) for t, key in track.items())
    start, previous = keys[0]
    if time <= start:
        return sample(previous, time)
    for end, key in keys[1:]:
        if time <= end:
            f = (time - start) / (end - start)
            easing = key.get("easing", "linear") if isinstance(key, dict) else "linear"
            if easing == "easeInOutQuad":
                f = 2 * f * f if f < .5 else 1 - 2 * (1 - f) ** 2
            elif easing == "easeInOutSine":
                f = (1 - np.cos(np.pi * f)) / 2
            elif easing != "linear":
                raise ValueError(f"Unsupported easing: {easing}")
            return (1 - f) * sample(previous, time) + f * sample(key, time)
        start, previous = end, key
    return sample(previous, time)


def transform(part, animation, time):
    # GeckoLib 5.5.3 将 X 坐标镜像，旋转 Rz(z) Ry(-y) Rx(-x)。
    # 这里始终用 geo.json 原坐标，因此共轭变换得到 Rz(-z) Ry(y) Rx(-x)。
    angles = part.get("rotation", ZERO) + sample(animation.get("rotation", ZERO), time)
    radians = np.radians(angles * [-1, 1, -1])
    cx, cy, cz = np.cos(radians)
    sx, sy, sz = np.sin(radians)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    pivot = np.array(part.get("pivot", ZERO))
    matrix = np.eye(4)
    matrix[:3, :3] = rz @ ry @ rx * sample(animation.get("scale", 1), time)
    matrix[:3, 3] = pivot + sample(animation.get("position", ZERO), time) - matrix[:3, :3] @ pivot
    return matrix


# 每面按 UV 左上、右上、左下列出单位立方体三个顶点。+X 面在 GeckoLib 中为 west。
FACES = {
    "west":  [[1, 1, 0], [1, 1, 1], [1, 0, 0]],
    "east":  [[0, 1, 1], [0, 1, 0], [0, 0, 1]],
    "north": [[0, 1, 0], [1, 1, 0], [0, 0, 0]],
    "south": [[1, 1, 1], [0, 1, 1], [1, 0, 1]],
    "up":    [[0, 1, 1], [1, 1, 1], [0, 1, 0]],
    "down":  [[0, 0, 0], [1, 0, 0], [0, 0, 1]],
}


def box_uv(uv, size):
    u, v = uv
    x, y, z = size
    return {
        "east":  ((u, v + z), (z, y)),
        "north": ((u + z, v + z), (x, y)),
        "west":  ((u + z + x, v + z), (z, y)),
        "south": ((u + z + x + z, v + z), (x, y)),
        "up":    ((u + z, v), (x, z)),
        "down":  ((u + z + x, v + z), (x, -z)),
    }


def mesh(model, tracks, time):
    bones = {b["name"]: b for b in model["bones"]}

    @cache
    def bone_matrix(name):
        bone = bones[name]
        matrix = transform(bone, tracks.get(name, {}), time)
        return bone_matrix(bone["parent"]) @ matrix if "parent" in bone else matrix

    for name, bone in bones.items():
        for cube in bone.get("cubes", []):
            matrix = bone_matrix(name) @ transform(cube, {}, time)
            inflate = cube.get("inflate", bone.get("inflate", 0))
            origin = np.array(cube["origin"]) - inflate
            size = np.array(cube["size"]) + 2 * inflate
            uv = cube["uv"]
            is_box = isinstance(uv, list)
            if is_box:
                uv = box_uv(uv, cube["size"])
            for face, data in uv.items():
                start, extent = data if is_box else (data["uv"], data["uv_size"])
                corners = np.array([[1, 0], [0, 0], [0, 1], [1, 1]])
                if cube.get("mirror", bone.get("mirror", False)):
                    swap = {"east": "west", "west": "east"}
                    if not is_box:
                        swap.update(up="down", down="up")
                    face = swap.get(face, face)
                    corners[:, 0] = 1 - corners[:, 0]
                turns = 0 if is_box else int(data.get("uv_rotation", 0)) // 90
                tex = start + np.roll(corners, -turns, axis=0)[[1, 0, 2]] * extent
                vertices = origin + FACES[face] * size
                yield vertices @ matrix[:3, :3].T + matrix[:3, 3], tex


@cache
def assets(species):
    model = json.loads((MODELS / f"{species}.geo.json").read_text("utf8"))["minecraft:geometry"][0]
    clips = ASSETS / f"geckolib/animations/{species}.animation.json"
    with Image.open(ASSETS / f"textures/entity/{species}.png") as texture:
        pixels = np.asarray(texture.convert("RGBA"))
    desc = model["description"]
    if pixels.shape[:2] != (desc["texture_height"], desc["texture_width"]):
        raise ValueError(f"{species}: texture size does not match model")
    return model, json.loads(clips.read_text("utf8"))["animations"], pixels


def project(species, clip, time, view):
    model, animations, texture = assets(species)
    sequence = animations[f"animation.{species}.{clip}"]
    if sequence.get("loop") is True:
        time %= sequence["animation_length"]
    faces = []
    for vertices, uv in mesh(model, sequence["bones"], time):
        points = vertices @ view.T
        a, b, c = points
        # 视图坐标的深度正向朝向相机，投影矩阵反转了绕序。
        normal = np.cross(c - a, b - a)
        if normal[2] <= 1e-8:
            continue
        normal /= np.linalg.norm(normal)
        light = .76 + .31 * max(0, normal @ [-.44, .77, .46])
        faces.append((points, uv, light))
    vertices = np.concatenate([np.vstack((p, p[1] + p[2] - p[0])) for p, _, _ in faces])
    return faces, texture, vertices.min(axis=0), vertices.max(axis=0)


def raster(pixels, depth, texture, points, uv, light):
    """正交投影保留平行四边形，直接反求纹理坐标和深度，逐像素做遮挡检测。"""
    a, b, c = points
    corners = np.vstack((points, b + c - a))
    x0, y0 = np.floor(corners[:, :2].min(axis=0)).astype(int)
    x1, y1 = np.ceil(corners[:, :2].max(axis=0)).astype(int)
    y, x = np.ogrid[y0:y1, x0:x1]
    x, y = x + .5 - a[0], y + .5 - a[1]
    du, dv = b - a, c - a
    inv = np.linalg.inv(np.array([du[:2], dv[:2]]).T)
    u, v = inv[0, 0] * x + inv[0, 1] * y, inv[1, 0] * x + inv[1, 1] * y
    z = a[2] + u * du[2] + v * dv[2]
    mask = (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1) & (z > depth[y0:y1, x0:x1])
    row, col = np.where(mask)
    coords = uv[0] + np.column_stack((u[mask], v[mask])) @ (uv[1:] - uv[0])
    coords = np.clip(coords, uv.min(axis=0), uv.max(axis=0) - 1e-7).astype(int)
    colors = texture[coords[:, 1], coords[:, 0]]
    opaque = colors[:, 3] >= 26
    target = row[opaque] + y0, col[opaque] + x0
    depth[target] = z[mask][opaque]
    pixels[target] = np.minimum(255, colors[opaque, :3] * light)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("species", nargs="*", help="物种 ID，默认预览全部")
    parser.add_argument("--clip", default="idle")
    parser.add_argument("--time", type=float, action="append", help="秒，可重复指定")
    parser.add_argument("--yaw", type=float, default=58, help="水平角，0 正面，90 侧面")
    parser.add_argument("--pitch", type=float, default=12, help="俯视角")
    parser.add_argument("--scale", type=int, default=12, help="每模型单位的像素数")
    parser.add_argument("--columns", type=int, help="默认每行 3 只，多时间点时每只一行")
    parser.add_argument("--out", type=Path, default=ROOT / "build/birds.png")
    args = parser.parse_args()
    if args.scale <= 0 or (args.columns is not None and args.columns <= 0):
        parser.error("--scale 和 --columns 必须为正数")
    birds = args.species or sorted(p.name.removesuffix(".geo.json") for p in MODELS.glob("*.geo.json"))
    times = args.time or [0.]
    jobs = [(bird, time) for bird in birds for time in times]
    columns = min(args.columns or (len(times) if len(times) > 1 else 3), len(jobs))
    cy, cp = np.cos(np.radians([args.yaw, args.pitch]))
    sy, sp = np.sin(np.radians([args.yaw, args.pitch]))
    view = np.array([[cy, 0, sy], [-sy * sp, cp, cy * sp], [sy * cp, sp, -cy * cp]])
    scenes = [project(bird, args.clip, t, view) for bird, t in jobs]
    scale = args.scale
    # 同一只鸟在不同帧固定原点，方便观察头部位移和振翅时的重心起伏。
    bounds = {}
    for (bird, _), (_, _, lo, hi) in zip(jobs, scenes):
        left, right = bounds.get(bird, (np.inf, -np.inf))
        bounds[bird] = min(left, lo[0]), max(right, hi[0])
    width = max(210, 48 + int(scale * max(right - left for left, right in bounds.values())))
    layout = []
    sheet_height = 0
    for first in range(0, len(jobs), columns):
        row = scenes[first:first + columns]
        baseline = 24 + int(scale * max(hi[1] for _, _, _, hi in row))
        height = baseline + 70 - int(scale * min(lo[1] for _, _, lo, _ in row))
        layout.append((sheet_height, baseline, height))
        sheet_height += height
    sheet = Image.new("RGB", (columns * width, sheet_height), "#dbe5e8")
    try:
        title = ImageFont.truetype("msyhbd.ttc", 19)
        names = json.loads((ASSETS / "lang/zh_cn.json").read_text("utf8"))
    except OSError:
        title = ImageFont.load_default()
        names = json.loads((ASSETS / "lang/en_us.json").read_text("utf8"))
    for i, ((bird, time), (faces, texture, lo, hi)) in enumerate(zip(jobs, scenes)):
        top, baseline, height = layout[i // columns]
        dx = (width - scale * sum(bounds[bird])) / 2
        tile = Image.new("RGB", (width - 2, height - 2), "#eef3f4")
        if args.clip not in ("fly", "fly_takeoff"):
            radius = scale * min(3.5, (hi[0] - lo[0]) / 4)
            ImageDraw.Draw(tile).ellipse((dx - radius, baseline - 4, dx + radius, baseline + 4), "#ccdadd")
        pixels = np.array(tile)
        depth = np.full(pixels.shape[:2], -np.inf)
        for points, uv, light in faces:
            projected = points * [scale, -scale, 1] + [dx, baseline, 0]
            raster(pixels, depth, texture, projected, uv, light)
        tile = Image.fromarray(pixels)
        draw = ImageDraw.Draw(tile)
        label = names.get(f"entity.birdwatch.{bird}", bird)
        if len(times) > 1:
            label += f"   {time:g}s"
        draw.text((width / 2, height - 35), label, font=title, fill="#234650", anchor="mm")
        sheet.paste(tile, (i % columns * width + 1, top + 1))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out)
    print(args.out)


if __name__ == "__main__":
    main()
