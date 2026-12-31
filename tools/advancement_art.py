#!/usr/bin/env python3
"""BirdWatch 进度美术源。运行 python tools/advancement_art.py，需 Pillow。

按 16×16 GUI 网格绘制。鸟种共用底图，优秀、完美和入册角标在物品模型中叠加。
只替换 display 中的图标和根背景，不重建进度树或条件。
"""
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src/main/resources/assets/birdwatch"
ADV = ROOT / "src/main/resources/data/birdwatch/advancement"

# 头像内保留眼部高光和识别羽色，最外一格由程序描边。
COLORS = {
    "k": "111722", "n": "222f42", "s": "3a5169", "b": "6586a4", "a": "98b7c8",
    "p": "ccdee3", "w": "f4f7ee", "H": "ffffff", "z": "080b14",
    "d": "512e29", "e": "834128", "c": "ad592e", "o": "df8037", "t": "dda560",
    "u": "ffcf87", "f": "ffe6bd", "l": "b78c65", "m": "986349", "q": "754c3a",
    "y": "ffd331", "j": "eb981e", "i": "fff38d", "r": "da362d", "R": "ff6551",
    "g": "738d34", "G": "b0bf53", "h": "2f5434", "D": "1e514c", "T": "197a78",
    "L": "31b49f", "A": "78e8d0", "x": "1d5887", "B": "157eb9", "C": "31c4e8",
}
PORTRAITS = {
    "tit": """
.....nnnnn
...nnssnnnn
..nnsnnknnkn
..knHzkwwwpn
..kkzzwwHwwk
ssnkknwHwwpk
..nkkkpwwpkk
...ykkknnkgG
...iykkkggGGg
...iyyknGGbbxs
....yyknbpwwps
....jjyknbbsn
.....jykknss
.......kk
""",
    "sparrow": """
....cccceee
...cooccccee
..cecccccccee
..eeHzdffffee
.skdzzdwfffpq
nnkddfffkkpfq
..nkwfffkkffm
...kkwfffflcm
...fkkpplctce
...pfkfloteqd
....pffltqutc
....lpfmmcoe
.....llfmeq
.......qq
""",
    "skylark": """
.........mc
.......ltce
....tllqtm
...mecmcetm
..tufffflmtq
..mqHzqecflq
luqqzzmlqumm
.tcqtffmccmq
...uffuftqlm
...ftmtmlcqe
...fuqluftmce
....fftfflmq
.....ffplmm
.......ll
""",
    "kingfisher": """
......TBBTx
.....BCAACBBx
....TBBxBCBTTx
....ooHzxnnnxx
...sskzznxTCBx
sssnnknxxoAwwT
knnnnkoooooHpT
.....coooHwwx
.....wffwwTBBx
.....wuuwTBCAT
.....uoooBBTx
......oocBxx
......cocxx
........cx
""",
    "little_egret": """
.......pwwww
......wHHHHHwp
.....wwyywwpp
.....glzzwHwp
.ssssngyywpwwp
knnnnnwwppww
.......pppww
........pwwp
........wwp
.......wwpa
......wHwp
.....wHHHwp
.....pwwwwp
......paa
""",
    "red_crowned_crane": """
........rrr
.......rRRrr
......wwwwwww
.....nkkknnwwp
....syHzkyknwp
.uttlkzzknknwp
ljtlnknnkkknwp
.....kknksnwp
......knnsnwp
......nnkksp
......kknnwp
.....nnknsp
....wwpkknwp
...wpwwppppwp
""",
    "magpie": """
.....nssnnn
....nsxssnnn
...knnnnnnnks
...knHzknnnnn
.ssnkzzkkknnk
nnnnkkkkksknn
..nkkknnknkkx
....nkkksnkbB
....knnkwHppBT
....kknnwwHpxL
.....knnwwwpBT
.....nnwpwpxT
......kksxxx
........nns
""",
    "barn_swallow": """
.....sxxssn
....xBBBxxns
...rRRrxxxxxn
..rroHzknnxsn
..nnkzzkkkknn
knnknkknnknnx
...droorrkknx
....rRRrrknnx
....errdkknxs
....nknnnnxxn
....fwnkkksxn
.....pfwwnnx
......fwpnn
........pn
""",
    "paradise_flycatcher": """
..........nn
......nsnssnnn
....nssxxnknn
...nsnnknnkk
..knCCBknnnks
..nCHzCkknnnn
bBxCzzBknknnk
.xxkBCnknnnns
...knknnknkk
....knknnknwp
....pnnkkkwwpa
....wpnnnHpwp
.....pwwwwpa
......apppa
""",
    "pheasant": """
..........TT
.....DTDTThh
...hTLTTLTD
..ghTTDDhDDh
..rrRrrrhDTh
..ryHzorRhTh
tulrzzrRrhDD
.ltRrrrRhDDh
...erRrhDDDh
....hDDhhhwp
....pwHwwpto
....otceceotm
.....celouce
......edeem
""",
    "great_bustard": """
......paaaa
.....appwppaa
....pwpappapb
....ayHzabaaal
.llllaazzapapb
ttlmmaaaaappb
...fwwlpppapb
....aawwfpaab
....baapwwlpa
....apbpapwwp
....lptopaal
...tcootcoto
....ccoeocm
......eccc
""",
    "owl": """
....qemmmq
..qmmttmmtmq
.qmeqeemdeqmm
.mquffmqffulq
qmuzzfufzzzfmq
quzHzzuzHzzzuq
qlzzzzuzzzzzuq
qtlzzfjffzzltq
.muutujtuutlm
.qmlluctullqm
..qqlufufqqq
..mulmlmlutme
...quflfuemq
.....qtmmq
""",
}

# 图鉴里程碑沿用爪印书封，书脊依次为铜、银、金色。
GENERAL = {
    "photo_first": """
...........i
..........iyi
....ssss...i
...spaaas.ll
.pppppppppppp
.abbasssaabbr
.ssnkkkkknssn
.nkksbBBsknnn
.snkbHACBskks
.snkBLCxBnksn
.bnkBxTxsnkss
.ssnkssnnknnn
..nskkkkknnn
.....sss
""",
    "handbook_first": """
...........GG
..........GiG
......dd.GiGg
.dddttudGiGgh
.tufuffgyGghd
.tffffgGGhffd
.tuupgGghuffd
.tffgghdffffd
.tlgghuduttud
.tghfffdffffd
.uuufffdftuud
.mmluufffuulm
.dccmmtutmmcd
....deedeed
""",
    "bestiary_30": """
...tooooooot
..tuuuuttotto
..udeeeeeeqec
..uqeeeeeeqec
..uqeteeteqec
..uqeeeeeeqec
..uqeeuueeqec
..uqeuffueqec
..uqeuttueqec
..tqqqqqqqqec
..cooooooocec
..cfwwwwffuuc
..ouuuuuuluuc
...ceeeeectt
""",
    "bestiary_70": """
...apppppppa
..pHHHwwpppab
..wnsxxxxxsab
..wnxpxxpxsab
..wnxpxxpxsab
..wpxxxxxxpab
..wnxxwwxxsab
..wnxwHHwxsab
..wnxwppwxsab
..pnnnnnnnnab
..baaaaaaaabb
..bfwwwwffLLb
..auuuuuulLLb
...bsssssbTT
""",
    "bestiary_full": """
...tyyyyyyyt
..tiiiiuuuujj
..iDDTTTTTTjj
..iDTuTTuTDjj
..iDTuTTuTDjj
..iuTTTTTTujj
..iuTTffTTujj
..iDTffffTDjj
..iDuuffuuDjj
..iDDDDDDDDjj
..jooooooorjj
..ofwwwwffrrj
..tuuuuuulrrj
...cooooocrr
""",
}

BADGES = {
    "excellent": """
...p
..pHb
.pHHpa
paHppba
.apaba
..aba
...b
""",
    "perfect": """
...i
...y
iiiyyyy
.iyyyj
..yij
.jyyjj
.j...j
""",
    "handbook": """
.ff..uu
uwwftwwu
uwuftwtu
uwwftwwu
effttffe
.eeooee
""",
}

BACKGROUNDS = {"photo_first": "forest", "handbook_first": "field_notes"}


def sprite(pattern, badge=False):
    rows = pattern.strip().splitlines()
    width, height = max(map(len, rows)), len(rows)
    assert width <= 14 and height <= 14
    off_x, off_y = (15 - width, 15 - height) if badge else (1, 1)
    grid = {(x + off_x, y + off_y): COLORS[key]
            for y, row in enumerate(rows) for x, key in enumerate(row) if key != "."}
    icon = Image.new("RGBA", (16, 16))
    for x, y in grid:
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            icon.putpixel((x + dx, y + dy), (23, 24, 33, 255))
    for point, color in grid.items():
        icon.putpixel(point, (*bytes.fromhex(color), 255))
    return icon


def background(name):
    """进度窗口每 16 像素平铺一次。让叶片和纸纹弱于前景的白色连线。"""
    tile = Image.new("RGB", (16, 16))
    if name == "forest":
        palette = ("1c3734", "1f3d38", "23433d", "284b40", "305446", "385d49")
        # 三簇交错的叶片，越界像素绕回另一侧。
        pattern = [
            "4322211222211234", "5432112211122345", "2543111111234432", "2254311123443222",
            "1222211133222111", "1221112221112211", "1122211122111112", "1111221111221111",
            "0123453222345321", "1234543212345421", "1234422211234421", "0123211111123321",
            "1122112112211121", "1121122221122111", "1122321121112221", "2222112211222112",
        ]
    else:
        palette = ("504133", "564635", "5a4937", "604f3c", "69563f", "735e43")
        # 暖色皮革书封底纹，上压斜向羽毛。
        pattern = [
            "1112111011211111", "2121112111112112", "1112111112322111", "1211111123533111",
            "1111211235432111", "0111123354432110", "1121123543221111", "1211235433211121",
            "1112354432112111", "1123532211111121", "1124321112112111", "1123211121110111",
            "1231111211121112", "1111211112111211", "1211111121111121", "1111211121121111",
        ]
    for y, row in enumerate(pattern):
        assert len(row) == 16
        for x, key in enumerate(row):
            tile.putpixel((x, y), tuple(bytes.fromhex(palette[int(key)])))
    return tile


def write_json(path, data, indent=2):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=indent) + "\n", "utf8", newline="\n")


def bind(key, base, badge=None):
    path = ADV / (key + ".json")
    raw = path.read_text("utf8")
    data = json.loads(raw)
    display = data["display"]
    if key in BACKGROUNDS:
        display["background"] = "birdwatch:gui/advancements/backgrounds/" + BACKGROUNDS[key]
    model_id = "advancement/" + key
    display["icon"].setdefault("components", {})["minecraft:item_model"] = "birdwatch:" + model_id
    write_json(path, data, "\t" if raw.startswith("{\n\t") else 2)
    write_json(ASSETS / f"items/{model_id}.json",
               {"model": {"type": "minecraft:model", "model": "birdwatch:item/" + model_id}})
    textures = {"layer0": "birdwatch:item/advancement/" + base}
    if badge is not None:
        textures["layer1"] = "birdwatch:item/advancement/" + badge
    write_json(ASSETS / f"models/item/{model_id}.json",
               {"parent": "minecraft:item/generated", "textures": textures})


def main():
    icons = ASSETS / "textures/item/advancement"
    tiles = ASSETS / "textures/gui/advancements/backgrounds"
    for folder in (icons, tiles):
        folder.mkdir(parents=True, exist_ok=True)
    for name in BACKGROUNDS.values():
        background(name).save(tiles / f"{name}.png")
    for name, pattern in BADGES.items():
        sprite(pattern, badge=True).save(icons / f"{name}.png")
    for name, pattern in GENERAL.items():
        sprite(pattern).save(icons / f"{name}.png")
        bind(name, name)
    for name, pattern in PORTRAITS.items():
        sprite(pattern).save(icons / f"{name}.png")
        bind(f"{name}_unlock", name)
        bind(f"{name}_excellent", name, "excellent")
        bind(f"{name}_perfect", name, "perfect")
        bind(f"handbook_{name}", name, "handbook")


if __name__ == "__main__":
    main()
