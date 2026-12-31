#!/usr/bin/env python3
"""只读检查已注册的鸟类资源。python tools/check_birds.py [sparrow tit ...]"""

import json
import re
import struct
import sys
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "src/main"
ASSETS = MAIN / "resources/assets/birdwatch"
ADV = MAIN / "resources/data/birdwatch/advancement"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def registered():
    source = (MAIN / "java/com/birdwatch/bird/SpeciesRegistry.java").read_text(encoding="utf8")
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.S)
    ids = dict(re.findall(r'BirdSpecies\s+(\w+)\s*=\s*new BirdSpecies\(\s*"([\w-]+)"', source))
    entries = re.search(r"\bALL\s*=\s*List\.of\(([^)]*)\)", source)
    require(entries, "找不到 SpeciesRegistry.ALL")
    birds = [ids[key.strip()] for key in entries[1].split(",")]
    require(len(set(birds)) == len(birds), "物种 ID 重复")
    return birds


def check_png(texture, w, h):
    png = (ASSETS / f"textures/{texture}.png").read_bytes()
    require(png.startswith(b"\x89PNG\r\n\x1a\n") and png[16:24] == struct.pack(">II", w, h)
            and b"IDAT" in png and b"IEND" in png, f"{texture} PNG 缺少像素数据或尺寸不符")


def check_advancements():
    """沿进度图标引用链检查物品定义、模型和贴图，两个根还必须提供平铺背景。"""
    icons, backgrounds = set(), set()
    for path in ADV.glob("*.json"):
        data = load(path)
        display = data["display"]
        if "parent" not in data:
            tile = display.get("background", "")
            require(tile.startswith("birdwatch:gui/advancements/backgrounds/"), f"{path.stem} 未指定进度背景")
            check_png(tile.removeprefix("birdwatch:"), 16, 16)
            backgrounds.add(tile)
        key = f"advancement/{path.stem}"
        require(display["icon"]["components"]["minecraft:item_model"] == "birdwatch:" + key, key)
        model = load(ASSETS / f"items/{key}.json")["model"]
        require(model == {"type": "minecraft:model", "model": "birdwatch:item/" + key}, key)
        item = load(ASSETS / f"models/item/{key}.json")
        layers = item["textures"]
        require(item["parent"] == "minecraft:item/generated" and "layer0" in layers, key)
        for layer in layers.values():
            require(layer.startswith("birdwatch:item/"), f"{key} 贴图未纳入物品图集")
            check_png(layer.removeprefix("birdwatch:"), 16, 16)
        signature = tuple(sorted(layers.items()))
        require(signature not in icons, f"{key} 与其他进度图标重复")
        icons.add(signature)
    require(len(backgrounds) == 2, "拍摄、图鉴应分别设置背景")
    print(f"Advancements: {len(icons)} icons, {len(backgrounds)} backgrounds")


def check_bestiary(langs):
    """核对三档阈值与顺序。100% 的进度和条件 ID 对应旧档的获得记录。"""
    parent = "handbook_first"
    for key, percent in (("bestiary_30", 30), ("bestiary_70", 70), ("bestiary_full", 100)):
        data = load(ADV / f"{key}.json")
        require(data["parent"] == f"birdwatch:{parent}", f"{key} 上级进度不符")
        rule = data["criteria"][key]
        require(rule["trigger"] == "birdwatch:bestiary_full"
                and rule["conditions"]["min_percent"] == percent, f"{key} 触发器或阈值不符")
        for field in ("title", "description"):
            text = f"advancements.birdwatch.{key}.{field}"
            require(data["display"][field]["translate"] == text, text)
            for locale, strings in langs.items():
                require(strings.get(text, "").strip(), f"{locale} 缺少 {text}")
                if field == "description":
                    require(f"{percent}%%" in strings[text], f"{locale} {text} 百分比不符")
        parent = key


def check_model(bird):
    model = load(ASSETS / f"geckolib/models/{bird}.geo.json")["minecraft:geometry"][0]
    desc = model["description"]
    require(desc["identifier"] == f"geometry.{bird}", "模型标识不符")
    w, h = desc["texture_width"], desc["texture_height"]
    check_png(f"entity/{bird}", w, h)
    bones = {b["name"] for b in model["bones"]}
    require(len(bones) == len(model["bones"]) and any(b.get("cubes") for b in model["bones"]),
            "模型为空或骨骼重名")
    for bone in model["bones"]:
        if "parent" in bone:
            require(bone["parent"] in bones, f"缺少父骨骼 {bone['parent']}")
        for cube in bone.get("cubes", []):
            uv = cube["uv"]
            require(uv, f"{bone['name']} 缺少 UV")
            if isinstance(uv, list):
                # Box UV 展开图的外接矩形，含反向映射的底面。
                x, y, z = cube["size"]
                uv = {"box": {"uv": uv, "uv_size": [2 * (x + z), y + z]}}
            for face, area in uv.items():
                u, v = area["uv"]
                du, dv = area["uv_size"]
                require(du and dv and 0 <= u <= w and 0 <= u + du <= w
                        and 0 <= v <= h and 0 <= v + dv <= h,
                        f"{bone['name']}.{face} UV 为空或越界 {area}")

    clips = load(ASSETS / f"geckolib/animations/{bird}.animation.json")["animations"]
    for name in ("idle", "walk", "forage", "alert", "fly_takeoff", "fly", "sleep"):
        clip = clips[f"animation.{bird}.{name}"]
        require(clip["animation_length"] > 0 and clip["bones"], f"{name} 为空")
        for bone, tracks in clip["bones"].items():
            require(bone in bones, f"{name} 引用了未知骨骼 {bone}")
            require(tracks.keys() & {"rotation", "position", "scale"} and all(tracks.values()),
                    f"{name}.{bone} 轨道为空")
            for track in tracks.values():
                if isinstance(track, dict) and "vector" not in track:
                    times = [float(t) for t in track]
                    require(times == sorted(set(times)) and 0 <= times[0] <= times[-1] <= clip["animation_length"],
                            f"{name}.{bone} 关键帧时间无序或越界")


def check_content(bird, sounds, langs):
    keys = [f"entity.birdwatch.{bird}"]
    keys += [f"handbook.birdwatch.{bird}.{k}" for k in ("name", "scientific", "habitat", "tip")]
    for kind in ("ambient", "scared", "hurt", "death", "flap"):
        event = f"{bird}_{kind}"
        data = sounds[event]
        require(data["subtitle"] == f"subtitles.birdwatch.{event}" and data["sounds"], event)
        keys.append(data["subtitle"])
        for sound in data["sounds"]:
            name = sound if isinstance(sound, str) else sound["name"]
            require(name.startswith(f"birdwatch:{bird}/{kind}"), f"{event} 引用了 {name}")
            path = ASSETS / "sounds" / (name.removeprefix("birdwatch:") + ".ogg")
            with path.open("rb") as audio:
                header = audio.read(64)
            require(header.startswith(b"OggS") and b"\x01vorbis" in header, f"{path} 格式不符")

    for suffix, score in (("unlock", 60), ("excellent", 80), ("perfect", 95), ("handbook", None)):
        key = f"{bird}_{suffix}" if score else f"handbook_{bird}"
        data = load(ADV / f"{key}.json")
        trigger = "photo_rated" if score else "handbook_unlock"
        rule = data["criteria"][trigger]
        require(rule["trigger"] == f"birdwatch:{trigger}" and rule["conditions"]["species"] == bird
                and rule["conditions"].get("minScore") == score, f"{key} 触发器、物种或分值不符")
        for field in ("title", "description"):
            text = f"advancements.birdwatch.{key}.{field}"
            require(data["display"][field]["translate"] == text, text)
            keys.append(text)
    for locale, strings in langs.items():
        for key in keys:
            require(strings.get(key, "").strip(), f"{locale} 缺少 {key}")


if __name__ == "__main__":
    check_advancements()
    birds = registered()
    targets = sys.argv[1:] or birds
    sounds = load(ASSETS / "sounds.json")
    langs = {lang: load(ASSETS / f"lang/{lang}.json") for lang in ("zh_cn", "en_us")}
    check_bestiary(langs)
    failed = 0
    for bird in targets:
        try:
            require(bird in birds, "未注册")
            check_content(bird, sounds, langs)
            check_model(bird)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            print(f"{bird}: {error}", file=sys.stderr)
            failed += 1
    print(f"BirdWatch: {len(targets) - failed}/{len(targets)} passed")
    sys.exit(int(failed > 0))
