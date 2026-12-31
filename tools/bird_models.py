#!/usr/bin/env python3
"""鸟类的 GeckoLib 模型源。运行 python tools/bird_models.py，需 Pillow。

坐标沿用 Blockbench，1 格 = 16 单位，-Z 朝前。box 的 x 为中线，y 为底，z 为前缘。
每个面的小图案从上往下画，侧面统一按喙到尾的顺序，左右共用镜像 UV。
"""
import argparse
import json
from pathlib import Path

from PIL import Image

from bird_animations import animations

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src/main/resources/assets/birdwatch"
SIDES = ((1, "Left"), (-1, "Right"))

# 固定色阶使小尺寸面纹可辨。物种在自己的 palette 中覆盖局部色阶。
COLORS = dict(K="0b101b", N="182334", D="2a394b", G="506179", B="8295a7",
              S="acb9c5", P="d4dfe1", W="f6f7ee", H="ffffff", Y="f6c650",
              T="c68849", R="b03727", E="080a11", X="353236", L="e7bf80")


class Bird:
    def __init__(self, name, hip, palette):
        self.name = name
        self.colors = {**COLORS, **palette}
        self.bones = {}
        self.tiles = {}
        self.atlas = Image.new("RGBA", (64, 64))
        self.u = self.v = self.row = 0
        self.bone("body", (0, hip, 0), None)

    def bone(self, name, pivot, parent="body"):
        assert name not in self.bones and (not parent or parent in self.bones)
        bone = {"name": name, "pivot": pivot, "cubes": []}
        if parent:
            bone["parent"] = parent
        self.bones[name] = bone

    def tile(self, pattern, mirror=False):
        if pattern not in self.tiles:
            rows = pattern.split("/")
            w, h = len(rows[0]), len(rows)
            if self.u + w > 64:
                self.u, self.v, self.row = 0, self.v + self.row, 0
            assert self.v + h <= 64, self.name
            for y, line in enumerate(rows):
                assert len(line) == w, pattern
                for x, key in enumerate(line):
                    self.atlas.putpixel((self.u + x, self.v + y),
                                        tuple(bytes.fromhex(self.colors[key])) + (255,))
            self.tiles[pattern] = self.u, self.v, w, h
            self.u += w
            self.row = max(self.row, h)
        u, v, w, h = self.tiles[pattern]
        return {"uv": [u + w if mirror else u, v], "uv_size": [-w if mirror else w, h]}

    def box(self, bone, x, y, z, w, h, d, base, *, side=None, front=None, back=None,
            top=None, bottom=None, tilt=0):
        cube = {"origin": [x - w / 2, y, z], "size": [w, h, d],
                "uv": {"north": self.tile(front or base), "south": self.tile(back or base),
                       "west": self.tile(side or base), "east": self.tile(side or base, True),
                       "up": self.tile(top or base), "down": self.tile(bottom or base)}}
        if tilt:
            cube.update(pivot=[x, y + h / 2, z + d / 2], rotation=[tilt, 0, 0])
        self.bones[bone]["cubes"].append(cube)

    def legs(self, spread, width, color, toes, *, knee=None, foot_color=None):
        hip = self.bones["body"]["pivot"][1]
        for sign, suffix in SIDES:
            x, bone = spread * sign, "leg" + suffix
            self.bone(bone, [x, hip, 0])
            ankle = bone
            if self.name in ("red_crowned_crane", "little_egret"):
                joint = hip * .52
                self.box(bone, x, joint, -width / 2, width, hip - joint + .2, width, color)
                ankle = "shin" + suffix
                self.bone(ankle, [x, joint, 0], bone)
                self.box(ankle, x, .2, -width / 2, width, joint - .2, width, color)
            else:
                self.box(bone, x, .2, -width / 2, width, hip, width, color)
            if knee:
                self.box(bone, x, hip * .48, -width * .62, width * 1.22, width, width * 1.24, knee)
            self.bone("foot" + suffix, [x, .24, 0], ankle)
            self.box("foot" + suffix, x, 0, -toes * .74, width * 1.35, .32, toes, foot_color or color)

    def wings(self, shoulder, span, chord, length, cover, quills, edge, *, pointed=False):
        """肩羽下垂，初级飞羽绕腕部向后折叠。飞行时先伸腕，三组飞羽错开翼尖。"""
        x, y, z = shoulder
        thick = max(.72, x * .36)
        wrist_y, wrist_z = y - span + .18, z + chord * .34
        for sign, suffix in SIDES:
            wing, tip = "wing" + suffix, "tip" + suffix
            self.bone(wing, [sign * x, y, z + .5])
            self.box(wing, sign * (x + thick * .42), y - span, z, thick, span, chord,
                     edge, side=cover, top=cover, bottom=quills)
            self.bone(tip, [sign * (x + thick * .79), wrist_y, wrist_z], wing)
            # 基础模型也保持折翼，避免首次渲染或编辑器未选动画时翼尖垂到地底。
            self.bones[tip]["rotation"] = [89, 0, 0]
            # 前缘、中段、后缘。燕子的前缘特别长，鸮和鹤则呈宽扇形。
            ratios = (1, .73, .46) if pointed else (.84, 1, .83)
            part = span * .30
            for n, ratio in enumerate(ratios):
                self.box(tip, sign * (x + thick * .80), wrist_y - length * ratio,
                         wrist_z - .08 + n * part, thick * .64, length * ratio + .18,
                         part, edge, side=quills, front=quills, back=quills, bottom=edge)

    def bill(self, z, y, w, h, length, base, tip):
        self.box("head", 0, y, z - length * .62, w, h, length * .66, base, bottom=tip)
        self.box("head", 0, y + h * .14, z - length, w * .63, h * .66, length * .39, tip, top=base)

    def save(self):
        for bone in self.bones.values():
            if not bone["cubes"]:
                del bone["cubes"]
        desc = dict(identifier="geometry." + self.name, texture_width=64, texture_height=64,
                    visible_bounds_width=4, visible_bounds_height=4, visible_bounds_offset=[0, 1, 0])
        geo = {"format_version": "1.12.0", "minecraft:geometry": [
            {"description": desc, "bones": list(self.bones.values())}]}
        anim = {"format_version": "1.8.0", "animations": animations(self.name, self.bones["body"]["pivot"][1])}
        for path, data in [(f"models/{self.name}.geo.json", geo), (f"animations/{self.name}.animation.json", anim)]:
            # 归一化分数尺寸，避免生成 0.30000000000000004 一类坐标。
            data = json.loads(json.dumps(data), parse_float=lambda f: round(float(f), 4))
            (ASSETS / "geckolib" / path).write_text(
                json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")
        self.atlas.save(ASSETS / f"textures/entity/{self.name}.png")


def tit():
    # 大山雀的围嘴延伸到腹底，背部橄榄绿，灰蓝飞羽上有一道浅色翼斑。
    b = Bird("tit", 1.7, dict(a="0f1724", b="233046", c="41618a", d="7297b0",
                              e="677535", f="97a34c", g="ffda40", h="e5a72a",
                              i="ffea70", l="49536b"))
    b.box("body", 0, 1.55, -2.54, 3.16, 3.2, 5.19, "e",
          top="cddc/ceec/effe/fefe/efff", side="aefefe/aggeec/iggggg/giighh",
          front="aaaaaaa/gaaaaag/igaaagi/iggaggi/iggbggi/gghahgg",
          back="cdddc/eecee/hgggh", bottom="igaaagi/iggagig/iggaggi/hggbggg")
    b.legs(.86, .42, "l", 1.4)
    b.bone("head", [0, 3.97, -1.94])
    b.box("head", 0, 3.21, -4.17, 3.36, 2.89, 3.12, "a",
          top="ababa/aabab/aaaaa/baaaa", back="ababa/aaaaa/aabbb/baPPa/eeffe",
          side="aabbbba/aaaaaab/bSEaaaa/aEEWWPa/aWHHHWa/aPWWWWb/aaPPPaa/aaaaaab",
          front="babab/aaaaa/aaaaa/PaaaP/WaaaW/PaaaP/aaaaa", bottom="a")
    b.bill(-4.14, 4.04, .87, .66, 1.22, "D/N", "K")
    b.wings((1.54, 4.61, -1.64), 2.37, 3.8, 3.79,
            "efedcc/fedddd/WPWWWP/dccbdc/cbcbcb", "bcd/WPP/dcb/cbc/bcd", "c")
    b.bone("tail", [0, 3.96, 2.18])
    b.box("tail", 0, 3.69, 2.13, 2.08, .55, 4.48, "d",
          top="PcbcP/dcbcS/dcbcS/dcbcS/cdddS", bottom="PcbcP/ScccS", back="PcbcP")
    return b


def sparrow():
    # 树麻雀的黑颊斑和眼睛之间留一格浅色，飞行时也能看到两道翼斑。
    b = Bird("sparrow", 1.95, dict(a="422e29", b="683923", c="924625", d="b96432",
                                  e="c88b50", f="e2bc86", g="f4e6cb", h="d4c3a9",
                                  i="a9917c", l="b4775e"))
    b.box("body", 0, 1.76, -2.67, 3.58, 3.39, 5.46, "h",
          top="cdedc/ebaeb/edace/cbdeb/gebeg", side="gcedcb/hgeceb/ghhghe/hghhhh/ihhihi",
          front="ggKKKgg/ggKKKgg/ghgKgig/hgggghg/ghhghhg/hihhhih",
          back="edcce/dcbcd/fhehf/hihih", bottom="ghhg/hghh/ihih")
    b.legs(.96, .51, "l", 1.54)
    b.bone("head", [0, 4.41, -2.05])
    b.box("head", 0, 3.73, -4.51, 3.79, 3.07, 3.24, "c",
          top="ccdcb/cdccc/dccdc/ccccc", back="cdcdc/cccbc/bcccb/ggggg/hhehh",
          side="cccdccdc/cdccbccb/cbcccbcb/aSEagggh/KEEggKKg/aggggKKg/Kggggggh/KKhhghhg",
          front="ccdcdcc/bccbccb/abcccba/KgaaagK/ggKKKgg/gKKKKKg/hgKKKgh", bottom="gKKKg")
    b.bill(-4.48, 4.61, 1.28, .98, 1.35, "X/K", "K")
    b.wings((1.76, 4.99, -1.75), 2.56, 4.03, 3.82,
            "edcbbac/cdgegfa/baacbca/fggfgef/cbaebae/bacebce", "acb/aed/bac/fgf", "b")
    b.bone("tail", [0, 4.12, 2.38])
    b.box("tail", 0, 3.79, 2.33, 2.4, .63, 3.59, "e",
          side="dcbea", top="ebabe/dbabd/ebabe/decde", bottom="fbbbf", back="ebabe")
    return b


def skylark():
    b = Bird("skylark", 2.35, dict(a="64422f", b="905e3d", c="b98a55", d="dcb87e",
                                   e="f2dcaf", f="f8eed2", l="bc7650"))
    b.box("body", 0, 2.15, -3.2, 3.9, 3.7, 6.35, "d",
          top="cbcba/abcbc/bcaca/cabcb/bccba", side="cabbcc/dcbdbb/ecdeed/ffffee",
          front="bcccb/dadbd/cdbdc/edede/fefff/fffff", bottom="ffee/efff")
    b.legs(1.08, .53, "l", 1.72)
    b.bone("head", [0, 5.15, -2.45])
    b.box("head", 0, 4.2, -5, 3.18, 3.05, 3.18, "c",
          side="cabcba/ddeeed/bEEaba/dEEcdb/eccabd/fffeed",
          front="acbca/dcccd/cbbbc/edbde/feeef", top="caba/bcab/abcb/cbad")
    b.bill(-4.95, 5.05, 1, .82, 1.7, "c/d", "a")
    b.bone("crest", [0, 7.1, -3.3], "head")
    b.box("crest", 0, 6.95, -3.75, 1.45, .63, 1.98, "b", side="cbca/abcb", tilt=13)
    b.wings((1.93, 5.66, -2.05), 2.85, 4.65, 4.1,
            "bcacaba/dcbcdcb/abacaca/ddcddcd", "acb/cad/bca/dab", "b")
    b.bone("tail", [0, 4.62, 2.65])
    b.box("tail", 0, 4.27, 2.62, 2.66, .68, 4.2, "e",
          top="facaf/eabbe/eabbe/dabbd/dcbcd", back="WabaW", bottom="eabae")
    return b


def kingfisher():
    b = Bird("kingfisher", 1.54, dict(a="075174", b="0879a1", c="139fc2", d="46d4dd",
                                      e="fcaf4a", f="d56925", g="14989a", l="db4923"))
    b.box("body", 0, 1.39, -2.55, 3.8, 4.05, 5.55, "e",
          front="aWWa/WWWW/eeee/efee/feef", side="gbbccc/bcgabg/feefgg/eeeefe/fefeee",
          top="bddb/bcdb/bddc/gccg", bottom="efe/fee")
    b.legs(1, .60, "l", 1.42)
    b.bone("head", [0, 4.64, -1.85])
    b.box("head", 0, 3.64, -4.55, 4.03, 3.52, 4.02, "b",
          side="gbcgbcg/adcacda/eaEEaaa/faEEggg/aaffWPa/WeefWWb/WWaabgg",
          front="gbcgb/adaad/eeaee/aNNNa/WWWWW/PWWWP",
          top="acgca/bdabb/gacag/cgbcg/adaca", back="agcga/gcdcg/abcba")
    b.bill(-4.52, 4.58, 1.02, .89, 4.12, "D/N/K", "K")
    b.box("head", 0, 5.35, -1.1, 3.54, 1.1, 1.62, "g", side="gbc/agc", tilt=-10)
    b.wings((1.89, 5.26, -1.76), 2.96, 4.17, 3.68,
            "gcagcb/bbgaba/adbbca/bacbaa", "ba/ab/ac/aa", "a")
    b.bone("tail", [0, 4.14, 2.69])
    b.box("tail", 0, 3.8, 2.65, 2.13, .69, 2.02, "b", top="acba/bdcb/bdcc", back="aba")
    return b


def barn_swallow():
    b = Bird("barn_swallow", 1.26, dict(a="101e39", b="1c3960", c="355484", d="527aa0",
                                        r="a53923", t="de663c", m="f5dec2", l="56444a"))
    b.box("body", 0, 1.1, -2.72, 3, 2.94, 5.88, "b", top="cbc/bbc/ccb/bbb",
          side="abbcba/aabbbc/ammmWP/mmWWWP", front="arrra/aaaaa/WmaWm/mmmmm", bottom="mWm")
    b.legs(.82, .4, "l", 1.12)
    b.bone("head", [0, 3.45, -2.26])
    b.box("head", 0, 2.7, -4.39, 2.93, 2.68, 2.73, "b", top="bbc/cbc/rrb",
          side="rcbbba/tEEaaa/aEEbbb/rrraab/trraaa",
          front="brrrb/rtttr/aaKaa/rtttr/rrrrr")
    b.bill(-4.36, 3.41, 1.14, .56, 1.09, "N", "K")
    b.wings((1.48, 3.96, -1.85), 2.17, 4.42, 6.5,
            "bccbbb/abcbaa/aaaaaa", "ab/ab/bc/ab/aa", "a", pointed=True)
    b.bone("tail", [0, 3.09, 2.6])
    b.box("tail", 0, 2.82, 2.59, 2.22, .52, 2.4, "a", top="aaba/bcbb")
    for sign, suffix in SIDES:
        fork = "fork" + suffix
        b.bone(fork, [sign * .73, 3.09, 3.75], "tail")
        b.bones[fork]["rotation"] = [0, sign * 12, 0]
        b.box(fork, sign * .75, 2.73, 3.75, 1, .53, 3, "a", side="abWaa", top="aa/WW/ab/ba")
        b.box(fork, sign * .94, 2.78, 6.73, .58, .39, 3.22, "a", top="b/a/a")
    return b

def paradise_flycatcher():
    b = Bird("paradise_flycatcher", 2.22, dict(a="102139", b="223e56", c="218ac2",
                                               d="4de6fa", f="6689a4", l="385775"))
    b.box("body", 0, 2.08, -2.94, 3.65, 3.62, 6.25, "W", top="PPP/WPW/WWW",
          side="aPPWPW/bPSWPW/SWWWWW/PWWWPW", front="aaaa/abbN/SSSS/PWPP/WWWW")
    b.legs(.98, .47, "l", 1.5)
    b.bone("head", [0, 5.02, -2.28])
    b.box("head", 0, 4.28, -4.86, 3.44, 3.38, 3.3, "a",
          side="ababbb/adcdaa/cEEdaa/cEEcab/acdaaa/KaKKNK", top="aba/aab/baa",
          front="baba/aaaa/caac/baab/KKKK")
    b.bill(-4.8, 5.23, 1.23, .81, 1.82, "c", "l")
    b.bone("crest", [0, 7.1, -2.4], "head")
    b.box("crest", 0, 6.91, -3.19, 2.74, 1.04, 3.21, "a", side="abbb/aaaa", tilt=14)
    b.box("crest", 0, 6.51, -2.17, 2.02, .64, 2.46, "b", tilt=7)
    b.wings((1.77, 5.56, -1.87), 2.78, 4.94, 4.88,
            "WPWWPP/WWWPPf/PWWPfG/WPPfGN", "GWP/BWP/BWS/SWW", "G")
    b.bone("tail", [0, 4.76, 2.76])
    b.box("tail", 0, 4.37, 2.73, 2.21, .74, 4.04, "P", top="BWWB/SWWP/WWWW")
    # 中央两枚延长尾羽分别分节，末端略宽，可独立延迟摆动。
    for sign, suffix in SIDES:
        for i, length in enumerate([4.9, 4.65, 4.16]):
            z = [5.3, 10.05, 14.55][i]
            name = f"ribbon{suffix}{i}"
            parent = "tail" if not i else f"ribbon{suffix}{i-1}"
            b.bone(name, [sign * .61, 4.76, z], parent)
            b.box(name, sign * .61, 4.54, z - .05, [1.02, .89, 1.22][i], .44, length,
                  "P", top="WHW/PWW/WWW/PWW", bottom="WPW/WWP")
    return b


def magpie():
    b = Bird("magpie", 3.28, dict(a="121a28", b="233147", c="265175", d="31738a",
                                  f="287578", g="325659", v="373353"))
    b.box("body", 0, 3.02, -4.15, 4.8, 4.81, 8.64, "a", top="abbaa/ababa/aabbN",
          side="aabbaabb/aaabPWPa/aaaWWWWa/aaWWWWPa/aPWWWWPb",
          front="aabaa/aaaaa/aaaab/aaNaa/PPPaP", bottom="WWWW/WPWP/PPWW/Paaa")
    b.legs(1.36, .67, "X", 2.09)
    b.bone("head", [0, 6.88, -3.42])
    b.box("head", 0, 5.8, -6.47, 4.22, 4.13, 4.01, "a",
          side="abbbba/abbabb/bBEaaa/aEEaab/aaaabb/KaKaKa", front="babb/aaaa/bbab/KKKK")
    b.bill(-6.42, 6.88, 1.33, 1.12, 2.78, "D/a", "K")
    b.wings((2.36, 7.58, -2.94), 3.7, 6.16, 6.66,
            "aPWWWPPb/aWWWWWPc/aPWWWPcd/bcPPbcdc/abcddcba", "acW/abW/bcc/ccd/aca", "a")
    b.bone("tail", [0, 6.25, 3.84])
    b.box("tail", 0, 5.85, 3.84, 3.44, .83, 5.74, "b", top="cgggc/ccdgc/bcccb/ababb")
    b.box("tail", 0, 5.937, 9.53, 2.69, .70, 3.14, "c", top="dffg/dgfg/cggg")
    b.box("tail", 0, 5.98, 12.64, 1.68, .56, 2.86, "v", top="vv/vc/cd")
    return b


def owl():
    b = Bird("owl", 2.02, dict(a="462e29", b="684539", c="89573f", d="a97856",
                               e="bf966e", f="dab48b", g="f6dcab", h="60372d", l="af8a63"))
    b.box("body", 0, 1.65, -3.23, 6.19, 7.16, 6.87, "d",
          front="bcdbbdcb/cfgeggfc/egeccege/fcfggfcf/eggeegge/fcegfgcf/gggggffg",
          side="bcbacdb/dfdcabc/cecdfdb/fefcedb/eggfedb/fgfeddb",
          back="bacbcac/cedbadb/bcbcedb/cdbcbab", bottom="efegf")
    b.legs(1.59, .87, "l", 2.2)
    for sign, suffix in SIDES:
        b.box("leg" + suffix, 1.59 * sign, .56, -.81, 1.6, 1.68, 1.65, "e", side="egf/ffg")
    b.bone("head", [0, 8, -1.1])
    # 两瓣浅色面盘、深色大眼、正中鼻梁，无耳簇。
    b.box("head", 0, 7.07, -4.48, 7.08, 5.54, 6.23, "c",
          front="dbccbdbccbcbd/bbaaaabaaabbb/baefgdcdgfeab/aefggeceggfea/afHEEgdgEEHfa/"
                "afEEEgfgEEEfa/aeEEEgfgEEEea/baegggfgggeab/cbaeffgffeabc/dcbaeegeeabcd/bdcbaaaaabcdb",
          side="bcbdbcb/acdcdbd/abcdedc/bdbcbdb/bcecdbd/abeccdb/bacdbdc",
          top="dbcbdcb/bdbcbdb/cbacbcd/dbccbcd/babdbcb", back="bdcccbd/cbdbcdc/bccdecb")
    b.bill(-4.44, 8.37, 1.15, 1.23, .99, "g", "L")
    b.box("head", 0, 7.94, -5.37, .63, .89, .57, "L", tilt=19)
    b.bone("eyelids", [0, 9.83, -4.4], "head")
    for sign in (-1, 1):
        b.box("eyelids", sign * 1.63, 9.01, -4.4, 1.74, 1.62, .13, "f",
              front="gffg/eeee/baab/fgff")
    b.wings((3.03, 8.19, -2.22), 5.58, 5.2, 5.11,
            "bcdccbc/cdbedcd/dfbcbfc/ccdedcb/bedcfcd/bcdbebb",
            "cbcb/edfd/bcbc/edfd/babc", "b")
    b.bone("tail", [0, 4.56, 2.82])
    b.box("tail", 0, 3.98, 2.82, 3.78, 1.14, 3.73, "c", top="bbab/eddd/babb/dcdc")
    return b

def pheasant():
    b = Bird("pheasant", 3.64, dict(a="5b3022", b="863d23", c="af5727", d="d37d38",
                                    e="f0b66d", f="c99571", g="195346", j="0e3437",
                                    r="e63327", t="ab1d1b", l="9c8666"))
    b.box("body", 0, 3.36, -4.92, 5.85, 5.96, 10.12, "b",
          front="ddccddc/cbccbcc/ddcddcd/bccbcbb/cbbcbbb/baababa",
          side="dcceccdffc/cddcdedffc/bccdeebdba/cbcdbcdbaa/bcabcbcbaa/baabbaaaaa",
          top="ababab/bcdecc/cdacab/eccdbd/bcacab", bottom="aba/aaa")
    b.legs(1.62, .79, "l", 2.7, knee="l")
    b.bone("neckLower", [0, 7.38, -3.69])
    b.box("neckLower", 0, 6.52, -5.35, 3.47, 2.35, 3.52, "c", side="bddc/cbcd")
    b.bone("neckUpper", [0, 8.65, -3.69], "neckLower")
    b.box("neckUpper", 0, 8.41, -5.26, 3.19, 2.4, 3.28, "g", side="gjg/jgg")
    b.box("neckUpper", 0, 8.49, -5.35, 3.38, .78, 3.4, "W")
    b.bone("head", [0, 10.49, -3.69], "neckUpper")
    b.box("head", 0, 9.87, -6.34, 3.89, 3.6, 4.02, "g",
          side="gggggjj/rrrtggj/rYEYrgg/rrErrgj/rrrttjj/ttrggjj/jgjjjgj",
          front="ggggg/rgggr/rtjtr/rtjtr/rjjjr/jjjjj", top="gjgj/gjgg/jggg")
    for sign in (-1, 1):
        b.box("head", sign * 1.24, 12.96, -4.0, .84, .93, 2.72, "j", tilt=23)
    b.bill(-6.32, 10.96, 1.4, .96, 1.91, "L", "l")
    b.wings((2.88, 9, -3.35), 4.63, 7.64, 7.08,
            "beccdaac/cbdecebd/dafcafac/bdfdbfde/fefabacc/cbafcbaf",
            "abc/fae/bca/cdb/afc", "b")
    b.bone("tail", [0, 7.39, 4.48])
    for i, (width, length) in enumerate([(3.45, 5.32), (2.59, 5.31), (1.57, 5.09)]):
        b.box("tail", 0, 6.87 + i * .12, 4.46 + i * 5.22, width, 1.04 - i * .21, length,
              "c", side="dcabdca", top="dded/bbbb/cdcd/dedd/baab/ddcd/cddd", bottom="c/a/c/b")
    return b


def great_bustard():
    b = Bird("great_bustard", 5.82, dict(a="583829", b="855330", c="ab6836", d="d49250",
                                         e="e9bc7e", f="efe0be", g="c8bfae", l="a59069"))
    b.box("body", 0, 5.38, -6.88, 8.61, 8.67, 13.93, "d",
          side="bbdbcdacae/cbacdcdbdc/ceccdcbccf/dddbddddee/fdedffefef/WffWWWWWWW/WWWWWPWWWW",
          front="ggggggg/ggSSggg/cdccbcd/dcdddcd/defeefd/fWfWWff/WWWWWWW",
          top="dcadbcdb/cbdedacd/adcadabc/ebecdbac/cdcacadd", bottom="WfW/WWf/WWW")
    b.box("body", 0, 6.85, -7.88, 6.56, 6.27, 3.02, "e", side="gSS/dgc/ccc/ddd/efW",
          front="ggSSSgg/SgggggS/dcbcccd/cddbcdc/edeedee/feWffef")
    b.legs(2.34, 1.07, "l", 3.14, knee="g")
    for sign, suffix in SIDES:
        b.box("leg" + suffix, sign * 2.34, 4.28, -1.05, 2.13, 2.84, 2.13, "W", side="WfW/WWP")
    b.bone("neckLower", [0, 11.74, -5.08])
    b.box("neckLower", 0, 10.63, -7.6, 5.12, 5.09, 5.18, "g",
          side="SgSSP/gggSg/ddgcd/cdcdd/dcbbc", front="SggS/gggg/ddcc/cbcd/ccdd")
    b.bone("neckUpper", [0, 15.14, -5.08], "neckLower")
    b.box("neckUpper", 0, 14.62, -7.04, 4.08, 4.32, 4.22, "S", side="SgSP/SggS/gggS")
    b.bone("head", [0, 18.36, -5.08], "neckUpper")
    b.box("head", 0, 17.45, -8.49, 4.64, 4.39, 5.26, "S", top="ggSS/gSSg/SSSS",
          side="gggSSgg/PSgSSSg/gEEgSSS/gEEPSgg/SSPgggg/gPPWPPg",
          front="gSSg/SSSS/gggg/gggg/PPPP")
    b.bill(-8.44, 18.52, 1.63, 1.18, 2.58, "l", "G")
    # 雄鸟嘴角的两簇白色须羽。
    for sign in (-1, 1):
        b.box("head", sign * 2.42, 16.63, -8.31, .68, 1.32, 4.81,
              "W", side="WWPWP/PWWPP", tilt=-31)
    b.wings((4.23, 13.68, -4.26), 6.68, 10.91, 10.62,
            "dbdacabacd/ccdbdedadc/eabadbcada/cddcddedbd/beabacbacb/dccddcefef/dfefWffWWW",
            "NaN/KNN/WWW/WWP/Pff/eff", "a")
    b.bone("tail", [0, 10.94, 6.06])
    b.box("tail", 0, 10.19, 6.02, 6.62, 1.62, 5.87, "d", side="ecabW",
          top="WWWWWW/aaaaaa/bccacb/dedcdd/abbbab/cddced", bottom="WWWW/aaaa/ffWW/WfWf")
    b.box("tail", 0, 10.27, 11.81, 4.28, 1.37, 1.48, "W", side="aW")
    return b


def little_egret():
    b = Bird("little_egret", 5.46, dict(a="aabfce", b="c9dbe6", c="e6eef3",
                                         d="fbfdfb", e="a7b980", f="ffd143", g="e5ad33"))
    b.box("body", 0, 5.23, -4.12, 4.52, 4.42, 8.76, "c",
          top="cdcdc/ddddd/dcdcd/ddddd/dcddc",
          side="dddddcdc/ddcddddc/ddddcdcb/cdddcbbc/bccbcbbb",
          front="ddddd/cdddc/ddcdd/cdcdc/bcccb", bottom="cbc/bcb/abb")
    b.legs(1.22, .55, "N", 2.46, knee="D", foot_color="f/g")
    for sign, suffix in SIDES:
        b.box("leg" + suffix, sign * 1.22, 4.51, -.56, 1.04, 1.57, 1.12,
              "c", side="ddc/cbc/bab")
    # 下颈探出，中颈回弯，上颈接头。飞行时保留弯折处，区别于伸颈的鹤。
    b.bone("neckLower", [0, 8.34, -3.49])
    b.box("neckLower", 0, 7.48, -4.58, 2.19, 4.15, 2.18, "d",
          side="ddcc/ddcb/cdcb/cdcb", back="b")
    b.bone("neckMiddle", [0, 11.2, -3.49], "neckLower")
    b.box("neckMiddle", 0, 10.82, -4.38, 1.8, 3.44, 1.78, "d",
          side="ddc/cdb/ddc/cdc", back="c")
    b.bone("neckUpper", [0, 13.89, -3.49], "neckMiddle")
    b.box("neckUpper", 0, 13.51, -4.28, 1.62, 3.15, 1.58, "d",
          side="dcb/ddc/ddc/dcb", back="c")
    b.bone("head", [0, 16.35, -3.49], "neckUpper")
    b.box("head", 0, 15.8, -5.64, 2.69, 2.52, 3.28, "d",
          side="dddddddc/dddddcdd/efffcddd/eEEfcddc/eEEgcddc/dggdcccb/cddccbbb",
          front="ddddd/ddddd/eedee/eNNNe/cdddc", bottom="cbc")
    b.bill(-5.6, 16.39, .91, .75, 4.55, "D/N/K", "K")
    # 两枚细长的枕羽随头摆动，羽尖长短错落。
    b.bone("crest", [0, 17.64, -2.64], "head")
    for sign, _ in SIDES:
        b.box("crest", sign * .38, 17.57, -2.76, .32, .26, 3.6 + sign * .41,
              "d", bottom="b", tilt=-10 + sign * 4)
    b.wings((2.19, 9.41, -3.14), 3.57, 7.15, 7.39,
            "dddddcdd/ddcdcdcd/cdddcddc/dcdccdcc/ccbcbbcb", "cbc/cdc/ddc/cdb/bca", "b")
    b.bone("tail", [0, 7.91, 3.92])
    b.box("tail", 0, 7.46, 3.88, 3.43, .91, 3.26, "c",
          top="cdcddc/dcddcd/dddddc", bottom="bcbcb", back="cbcbc")
    b.box("tail", 0, 8.21, 4.07, 2.2, .5, 3.93, "d", side="ddcdc", tilt=-6)
    return b


def red_crowned_crane():
    b = Bird("red_crowned_crane", 9.16, dict(r="e32332", t="b41121", l="9d9964", o="cbc58a"))
    b.box("body", 0, 8.86, -5.73, 6.53, 6.76, 12.45, "W",
          side="WWWPWWWWP/WWWWPWWWW/WWWWWWWPW/WPWPWWPSP/PPWWPPSPP",
          front="WWWW/WPWW/WWWW/PPWP", bottom="PWP/PPW/SPP")
    b.legs(1.88, .82, "N", 3.44, knee="D")
    for sign, suffix in SIDES:
        b.box("leg" + suffix, sign * 1.88, 7.73, -.77, 1.5, 2.46, 1.55, "W", side="WWP/PWW")
    b.bone("neckLower", [0, 13.52, -4.68])
    b.box("neckLower", 0, 13.02, -6.17, 2.97, 7.01, 3.02, "N",
          side="KKNNP/KNNNP/NNKNP/NNKNP/NNNPW/PPWWW", front="KNNK/KNNK/NNNN/NNNN/NPNP", back="P")
    b.bone("neckUpper", [0, 19.63, -4.68], "neckLower")
    b.box("neckUpper", 0, 19.12, -5.86, 2.46, 6.77, 2.56, "N",
          side="KNPPW/KNNPW/KNNPW/KNNPP/NNNNP", front="KNK/KNK/NNN", back="W")
    b.bone("head", [0, 25.45, -4.68], "neckUpper")
    b.box("head", 0, 24.79, -7.81, 3.91, 3.6, 4.59, "W",
          side="PWWWWW/NKWPPW/NYEKPW/KEENPW/KKKNPW/NNNNPW",
          front="PWWP/NNNN/KNNK/KNNK/KKKK", back="WWWW/PWWP")
    b.box("head", 0, 28.27, -7.32, 3.12, .54, 3.25, "r", top="rrtr/rrrr/rrrt/trrr")
    b.bill(-7.73, 25.34, 1.38, 1.09, 5.76, "o/l", "l")
    b.wings((3.18, 15.25, -4.33), 5.43, 10.37, 10.16,
            "WWWWWWPW/WWWPWWWW/WWWWWPPP/PPWWPPNN/WPPPKKNN",
            "KKNN/KNKN/NNND/NNNW/PPWW", "P")
    b.bone("tail", [0, 12.06, 5.58])
    b.box("tail", 0, 11.29, 5.55, 4.54, 1.5, 4.85, "W", side="WWWPP/PWPPW")
    return b


if __name__ == "__main__":
    models = {model.__name__: model for model in (
        little_egret, sparrow, tit, skylark, kingfisher, pheasant, paradise_flycatcher,
        owl, magpie, barn_swallow, red_crowned_crane, great_bustard)}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("species", nargs="*", help="物种 ID，省略时生成全部")
    targets = parser.parse_args().species or models
    for name in targets:
        if name not in models:
            parser.error(f"未知物种 {name}")
    for name in targets:
        models[name]().save()
