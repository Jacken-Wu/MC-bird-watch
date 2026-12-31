#!/usr/bin/env python3
"""将鸟类 GeckoLib 资源导出为可编辑的 Blockbench 5 工程，输出到 build/bird_projects。

python tools/export_bird_projects.py                  # 仅生成内嵌纹理、动画的 .geo.bbmodel
python tools/export_bird_projects.py --with-exports   # 跟旧工程一样附带 PNG、模型和动画 JSON
"""
import argparse
import base64
import json
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src/main/resources/assets/birdwatch"
OUT = ROOT / "build/bird_projects"


def point(xyz):
    return [-xyz[0], xyz[1], xyz[2]]


def rotation(angles):
    return [-angles[0], -angles[1], angles[2]]


def faces(uv):
    result = {}
    for face, data in uv.items():
        u, v = data["uv"]
        w, h = data["uv_size"]
        # Blockbench 在上下两面同时反转两个坐标。保留侧面负宽度的镜像。
        rect = [u + w, v + h, u, v] if face in ("up", "down") else [u, v, u + w, v + h]
        result[face] = {"uv": rect, "texture": 0}
    return result


def cube_element(name, index, cube, uid):
    x, y, z = cube["origin"]
    w, h, d = cube["size"]
    first = [-round(x + w, 6), y, z]
    last = [-x, round(y + h, 6), round(z + d, 6)]
    pivot = cube.get("pivot", [round(a + b / 2, 6) for a, b in zip(cube["origin"], cube["size"])])
    return {
        "type": "cube", "uuid": uid(f"cube/{name}/{index}"),
        "name": name if not index else f"{name}_{index + 1}",
        "from": first, "to": last, "origin": point(pivot),
        "rotation": rotation(cube.get("rotation", [0, 0, 0])),
        "faces": faces(cube["uv"]), "box_uv": False, "autouv": 0,
        "render_order": "default", "locked": False, "export": True, "scope": 0,
        "allow_mirror_modeling": True, "color": 0,
    }


def animation(key, clip, group_ids, uid, bird):
    animators = {}
    for name, group_id in group_ids.items():
        animator = dict(name=name, type="bone", rotation_global=False, quaternion_interpolation=False)
        frames = []
        for channel, track in clip["bones"].get(name, {}).items():
            entries = {"0": track} if "vector" in track else track
            for t, frame in entries.items():
                values = frame["vector"]
                if channel == "rotation":
                    values = rotation(values)
                elif channel == "position":
                    values = point(values)
                data = {axis: str(n or 0) for axis, n in zip("xyz", values)}
                k = dict(channel=channel, data_points=[data], time=float(t), color=-1,
                         interpolation="linear", uuid=uid(f"frame/{key}/{name}/{channel}/{t}"))
                if "easing" in frame:
                    k["easing"] = frame["easing"]
                frames.append(k)
        if frames:
            animator["keyframes"] = frames
        animators[group_id] = animator
    return dict(name=key, uuid=uid(key), loop="loop" if clip.get("loop") else "once",
                override=False, length=clip["animation_length"], snapping=120,
                selected=key.endswith(".idle"), saved=True, path=f"{bird}.animation.json",
                scope=0, anim_time_update="", blend_weight="", start_delay="", loop_delay="",
                animators=animators)


def project(bird, model, clips, png):
    def uid(key):
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"birdwatch/{bird}/{key}"))

    desc = model["description"]
    w, h = desc["texture_width"], desc["texture_height"]
    groups, elements, outliner = [], [], []
    ids = {bone["name"]: uid("bone/" + bone["name"]) for bone in model["bones"]}
    nodes = {name: dict(uuid=key, isOpen=True, children=[]) for name, key in ids.items()}
    for bone in model["bones"]:
        name = bone["name"]
        # 组和方块的枢轴都使用绝对坐标，嵌套关系只在 outliner 中记录。
        groups.append(dict(name=name, uuid=ids[name], export=True, locked=False, scope=0,
                           selected=False, origin=point(bone["pivot"]),
                           rotation=rotation(bone.get("rotation", [0, 0, 0])),
                           color=0, children=[], reset=False, shade=True, mirror_uv=False,
                           visibility=True, autouv=0, isOpen=True, primary_selected=False))
        node = nodes[name]
        if "parent" in bone:
            nodes[bone["parent"]]["children"].append(node)
        else:
            outliner.append(node)
        for index, cube in enumerate(bone.get("cubes", [])):
            element = cube_element(name, index, cube, uid)
            node["children"].append(element["uuid"])
            elements.append(element)
    texture = dict(name=f"{bird}.png", relative_path=f"{bird}.png", folder="", namespace="birdwatch",
                   id="0", group="", scope=0, width=w, height=h, uv_width=w, uv_height=h, particle=True,
                   use_as_default=False, layers_enabled=False, sync_to_project="", file_format="png",
                   render_mode="default", render_sides="auto", wrap_mode="limited", pbr_channel="color",
                   fps=7, frame_time=1, frame_order_type="loop", frame_order="", frame_interpolate=False,
                   visible=True, internal=True, saved=True, uuid=uid("texture"),
                   source="data:image/png;base64," + base64.b64encode(png).decode("ascii"))
    return dict(meta=dict(format_version="5.0", model_format="geckolib_model", box_uv=False),
                name=f"{bird}.geo", model_identifier=bird, resolution=dict(width=w, height=h),
                visible_box=[desc["visible_bounds_width"], desc["visible_bounds_height"],
                             desc["visible_bounds_offset"][1]],
                geckolib_modid="birdwatch", geckolib_model_type="Entity", geckolib_filepath_cache={},
                variable_placeholders="", multi_file_ruleset="", variable_placeholder_buttons=[],
                timeline_setups=[], unhandled_root_fields={}, elements=elements, groups=groups,
                outliner=outliner, textures=[texture],
                animations=[animation(key, clip, ids, uid, bird) for key, clip in clips.items()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-exports", action="store_true")
    args = parser.parse_args()
    for path in sorted((ASSETS / "geckolib/models").glob("*.geo.json")):
        bird = path.name.removesuffix(".geo.json")
        animations = ASSETS / f"geckolib/animations/{bird}.animation.json"
        texture = ASSETS / f"textures/entity/{bird}.png"
        model = json.loads(path.read_bytes())["minecraft:geometry"][0]
        clips = json.loads(animations.read_bytes())["animations"]
        data = project(bird, model, clips, texture.read_bytes())
        target = OUT / bird
        target.mkdir(parents=True, exist_ok=True)
        (target / f"{bird}.geo.bbmodel").write_bytes(json.dumps(data, separators=(",", ":")).encode())
        if args.with_exports:
            for file in (path, animations, texture):
                (target / file.name).write_bytes(file.read_bytes())
        print(f"{bird}: {len(data['groups'])} bones, {len(data['elements'])} cubes, {len(clips)} clips")
