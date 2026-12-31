"""GeckoLib 数值关键帧。动作长度单位秒，角度沿用 .geo.json（正 X 低头）。"""
from dataclasses import dataclass
from math import cos, pi, radians, sin


@dataclass(frozen=True)
class Motion:
    step: float          # 跨两步或双脚蹦一次的时长
    beat: float          # 巡航振翅周期
    glide: float         # 两次拍翼后的滑翔时长
    spread: float        # 展翼后沿羽轴伸展的比例
    scan: int            # 张望角
    tail: int            # 静止的尾羽角度
    feed: float          # 觅食循环
    dip: tuple           # 觅食最深处，躯干、头、各节颈骨的绝对俯角
    stride: int          # 腿摆幅
    lift: float          # 抬腿幅度


MOTION = {
    "tit": Motion(.38, .22, .18, 1.16, 52, 9, 1.96, (23, 63), 25, .38),
    "sparrow": Motion(.41, .24, .09, 1.14, 42, -11, 1.67, (25, 66), 24, .36),
    "little_egret": Motion(1.26, .64, .58, 1.32, 36, -8, 4.05,
                           (18, 41, 125, 72, 144), 17, .73),
    "skylark": Motion(.48, .29, .1, 1.16, 39, -10, 2.1, (24, 62), 28, .39),
    "kingfisher": Motion(.48, .23, 0, 1.15, 33, -27, 3.7, (13, 34), 19, .25),
    "pheasant": Motion(.69, .36, .38, 1.23, 43, 10, 2.5, (30, 48, 122, 139), 24, .52),
    "paradise_flycatcher": Motion(.5, .30, .21, 1.16, 50, -9, 2.6, (14, 32), 20, .4),
    "owl": Motion(.94, .56, .88, 1.32, 86, -34, 4.1, (15, 38), 15, .24),
    "magpie": Motion(.58, .38, .28, 1.17, 39, -12, 2.4, (24, 62), 26, .45),
    "barn_swallow": Motion(.45, .24, .46, 1.15, 37, -5, 1.7, (18, 52), 19, .23),
    "red_crowned_crane": Motion(1.55, .75, .44, 1.38, 35, -9, 4.8, (27, 42, 105, 126), 15, 1.05),
    "great_bustard": Motion(1.13, .64, .67, 1.36, 31, 24, 3.3, (35, 46, 112, 136), 18, .71)
}
# 从颈根到头部的绝对角度。白鹭多一节回弯，飞行时收成 S 形。
NECK = {"pheasant": (14, 19), "red_crowned_crane": (-6, 16), "great_bustard": (4, 12),
        "little_egret": (28, -26, 36)}
WADERS = ("little_egret", "red_crowned_crane")
# 跳高、落脚缓冲的前后行程、起跳时的尾羽摆幅。单位分别为模型像素、像素、度。
HOPS = {
    "tit": (1.82, 1.27, 13),
    "sparrow": (1.55, 1.13, 9),
    "paradise_flycatcher": (1.74, 1.22, 6),
    "kingfisher": (1.02, .77, 7),
    "barn_swallow": (.85, .7, 5),
}
SIDES = ((1, "Left"), (-1, "Right"))


class Clip:
    def __init__(self, length):
        self.length = round(length, 4)
        self.bones = {}

    def set(self, bone, channel, vector):
        self.bones.setdefault(bone, {})[channel] = {"vector": vector}

    def key(self, bone, channel, t, vector, smooth=False):
        frame = {"vector": vector}
        if smooth:
            frame["easing"] = "easeInOutSine"
        track = self.bones.setdefault(bone, {}).setdefault(channel, {})
        track[str(round(t, 4))] = frame

    def turn(self, bone, t, x=0, y=0, z=0, smooth=False):
        self.key(bone, "rotation", t, [x, y, z], smooth)

    def export(self):
        # 静止部位只保留一个常量，避免给运行时增加重复插值。
        for channels in self.bones.values():
            for name, track in channels.items():
                if "vector" not in track:
                    values = [v["vector"] for v in track.values()]
                    if all(v == values[0] for v in values):
                        channels[name] = {"vector": values[0]}
                    else:
                        channels[name] = {t: track[t] for t in sorted(track, key=float)}
        return {"loop": True, "animation_length": self.length, "bones": self.bones}


def pose(clip, bird, t, body, pitch, yaw=0, roll=0, *, neck=None, smooth=True):
    """颈关节逐段抵消父骨骼角度，视线、头颈与身体可以分别稳定。"""
    clip.turn("body", t, body, smooth=smooth)
    parent = body
    if bird in NECK:
        chain = ("neckLower", "neckMiddle", "neckUpper") if bird == "little_egret" else ("neckLower", "neckUpper")
        for joint, angle in zip(chain, neck or NECK[bird], strict=True):
            clip.turn(joint, t, angle - parent, smooth=smooth)
            parent = angle
    clip.turn("head", t, pitch - parent, yaw, roll, smooth=smooth)


def ground(clip, bird, t, body, pitch, yaw=0, roll=0, *, neck=None, tail=0):
    pose(clip, bird, t, body, pitch, yaw, roll, neck=neck)
    clip.turn("tail", t, MOTION[bird].tail - body + tail, smooth=True)
    for _, suffix in SIDES:
        clip.turn("leg" + suffix, t, -body, smooth=True)


def look(bird, alert):
    m = MOTION[bird]
    length = (1.31 if alert else 3.8) + m.step * (1 if alert else 2)
    clip = Clip(length)
    angle = m.scan * (1.22 if alert else 1)
    hold = -8 if alert else 0
    # 先转头、定睛、再扫向另一侧。鸮歪头，云雀竖冠，喜鹊频繁挑尾。
    for f, yaw, nod, tilt, flick in [(0, 0, 0, 0, 0), (.14, 0, 2, 0, 0), (.21, 1, 4, .6, 3),
                                     (.38, 1, -3, 1, 2), (.49, .14, 0, 0, -1), (.64, .14, 2, 0, 0),
                                     (.70, -.75, 1, -.6, 3), (.84, -.75, -4, 0, 0), (1, 0, 0, 0, 0)]:
        t = f * length
        neck = None
        if bird == "little_egret":
            angles = (10, -9, 14) if alert else NECK[bird]
            neck = tuple(a + nod for a in angles)
        elif bird in NECK:
            low, high = NECK[bird]
            neck = (low + nod, high * (.37 if alert else 1) + nod)
        if bird == "tit":
            tilt *= 2.7
            flick *= 3
        ground(clip, bird, t, hold + nod * .28, nod + hold * .48, yaw * angle,
               tilt * (15 if bird == "owl" else 6), neck=neck,
               tail=flick * (3.1 if bird == "magpie" else 1))
        if bird in ("skylark", "paradise_flycatcher"):
            clip.turn("crest", t, (25 if alert else 0) + flick * 2, smooth=True)
    return clip


def hop(bird):
    """双足同时蹬地。支撑期躯干向后缓冲导航位移，腾空时前探，落下后屈腿。"""
    m = MOTION[bird]
    clip = Clip(m.step)
    height, travel, flick = HOPS[bird]
    for f, rise, shift, swing, pitch in [
            (0, 0, 0, 0, 3), (.13, -.24, .26, 0, 11), (.24, 0, .48, 0, -5),
            (.33, .56, .35, .9, -6), (.42, .89, .18, .65, -3), (.51, 1, 0, .1, 2),
            (.6, .89, -.17, -.52, 5), (.69, .56, -.36, -.8, 8), (.78, 0, -.44, 0, 9),
            (.87, -.2, -.26, 0, 11), (1, 0, 0, 0, 3)]:
        t, angle = f * m.step, swing * m.stride
        ground(clip, bird, t, pitch, pitch * .36, tail=rise * flick)
        clip.key("body", "position", t, [0, height * rise, travel * shift])
        for _, suffix in SIDES:
            clip.turn("leg" + suffix, t, angle - pitch, smooth=True)
            clip.turn("foot" + suffix, t, -angle + swing * 12, smooth=True)
            lift = -height * rise if rise < 0 else m.lift * rise
            clip.key("leg" + suffix, "position", t, [0, lift, 0])
    return clip


def walk(bird, hip):
    if bird in HOPS:
        return hop(bird)
    m = MOTION[bird]
    clip = Clip(m.step)
    for i in range(17):
        t, phase = m.step * i / 16, pi * i / 8
        swing, height = cos(phase), sin(phase)
        bob = sin(2 * phase)
        # 涉禽抬腿时保持视线稳定，地面鸟随每次落脚点头。
        pitch = 4 + bob * (1.3 if bird in WADERS else 2.4)
        pose(clip, bird, t, pitch, 4 - bob * (1 if bird in WADERS else 4), smooth=False)
        # 重心随落脚下沉。支撑脚始终平贴地面，只有迈步侧提踝。
        sink = (hip - .24) * (1 - cos(radians(m.stride * swing)))
        clip.key("body", "position", t, [0, -sink, 0])
        clip.turn("tail", t, m.tail - pitch + 2 * bob, 3 * swing)
        for sign, suffix in SIDES:
            leg = "leg" + suffix
            step = max(0, sign * height)
            angle = sign * m.stride * swing
            bend = 14 * step if bird in WADERS else 0
            if bird in WADERS:
                clip.turn("shin" + suffix, t, -2 * bend)
            clip.turn(leg, t, angle + bend - pitch)
            # 后脚先离跟，越过身体时放平，落地前抬起脚尖，避免长趾插地。
            clip.turn("foot" + suffix, t, -angle + bend + step * sign * swing * 10)
            clip.key(leg, "position", t, [0, m.lift * step, 0])
    return clip


def forage(bird):
    m = MOTION[bird]
    clip = Clip(m.feed)
    # 一次探水、连啄、停栖观察飞虫和侧耳定位使用不同的关键帧节奏。
    if bird == "little_egret":
        beats = [(0, .04, 0), (.26, .23, -10), (.49, .36, 0), (.59, .38, 0),
                 (.65, 1, 0), (.69, .99, 0), (.8, .19, 0), (.92, .05, 9), (1, .04, 0)]
    elif bird == "kingfisher":
        beats = [(0, .24, 0), (.26, .35, -12), (.55, .41, -3), (.61, 1, 0),
                 (.66, .99, 0), (.76, .04, 0), (.88, .1, 12), (1, .24, 0)]
    elif bird in ("owl", "paradise_flycatcher"):
        beats = [(0, 0, 10), (.24, .45, 38), (.46, .52, 38), (.58, 1, 0),
                 (.68, .94, 0), (.78, -.23, -33), (.92, -.08, -33), (1, 0, 10)]
    elif bird in ("great_bustard", "red_crowned_crane"):
        beats = [(0, .06, 0), (.2, .34, 0), (.45, .86, 0), (.53, 1, 0),
                 (.61, .92, 0), (.68, 1, 0), (.89, .11, 0), (1, .06, 0)]
    else:
        beats = [(0, .09, 0), (.15, .29, 10), (.24, 1, 0), (.34, .48, 0),
                 (.43, 1, 0), (.51, .58, 0), (.65, .04, -17), (.84, .09, -17), (1, .09, 0)]
    for f, dip, yaw in beats:
        neck = None
        if bird in NECK:
            neck = tuple(start + (end - start) * dip for start, end in zip(NECK[bird], m.dip[2:]))
        ground(clip, bird, f * m.feed, m.dip[0] * dip, m.dip[1] * dip, yaw,
               yaw * .41 if bird == "owl" else 0, neck=neck, tail=dip * 11)
    return clip


def sleep(bird):
    clip = Clip(4.8)
    neck = {"red_crowned_crane": (-66, 61), "little_egret": (98, -65, 38), "pheasant": (-15, 27),
            "great_bustard": (-19, 31)}.get(bird)
    for f, breath in [(0, 0), (.45, 1), (1, 0)]:
        t = clip.length * f
        yaw = 5 if bird in WADERS else 16 if bird == "owl" else 92 if neck else 64
        ground(clip, bird, t, 4 - breath, 28 + 4 * breath, yaw, 9, neck=neck, tail=4)
        down = .28 if bird == "barn_swallow" else .46
        clip.key("body", "position", t, [0, -down + .1 * breath, 0], True)
        for _, suffix in SIDES:
            clip.key("leg" + suffix, "position", t, [0, down - .1 * breath, 0], True)
            clip.turn("wing" + suffix, t, 2 + 2 * breath, smooth=True)
    if bird in WADERS:
        clip.set("legLeft", "rotation", [39, 0, 0])
        clip.set("shinLeft", "rotation", [-171, 0, 0])
        clip.set("footLeft", "rotation", [37, 0, 0])
    if bird == "owl":
        clip.set("eyelids", "position", [0, 0, -.13])
    return clip

def flight(bird, takeoff):
    m = MOTION[bird]
    period = m.beat * (.75 if takeoff else 1)
    glide = 0 if takeoff else m.glide
    cycles = 2 if glide else 1
    clip = Clip(period * cycles + glide)
    # 翅尖滞后于肩；下拍伸腕，上拍屈腕，滑翔期收小振幅。
    frames = [(0, 99, 13, 7), (.21, 146, 8, -13), (.42, 100, -6, 14),
              (.65, 46 if takeoff else 58, 4, 5), (.83, 61, 28, -11), (1, 99, 13, 7)]
    for cycle in range(cycles):
        for f, root, wrist, flex in frames:
            t = period * (cycle + f)
            bob = sin(f * 2 * pi)
            for sign, suffix in SIDES:
                clip.turn("wing" + suffix, t, 0, sign * 4, -sign * root)
                clip.turn("tip" + suffix, t, wrist - 89, sign * -7, -sign * flex)
            clip.key("body", "position", t, [0, -.23 * bob, 0])
            pitch = (-15 if takeoff else -2) + 1.7 * bob
            if bird == "owl":
                pitch += 22
            neck = {"red_crowned_crane": (83 + pitch, 91 + pitch),
                    "little_egret": (122 + pitch, -54 + pitch, 87 + pitch),
                    "pheasant": (64 + pitch, 78 + pitch),
                    "great_bustard": (67 + pitch, 85 + pitch)}.get(bird)
            pose(clip, bird, t, pitch, -6 if takeoff else 2, neck=neck, smooth=False)
            clip.turn("tail", t, 2 - pitch + 4 * bob)
            for _, suffix in SIDES:
                leg = 94 if bird in WADERS else 108
                clip.turn("leg" + suffix, t, leg - pitch)
    if glide:
        for track in clip.bones.values():
            for points in track.values():
                points[str(clip.length)] = points["0.0"]
        for sign, suffix in SIDES:
            for t in (cycles * period + glide * .24, clip.length - glide * .24):
                clip.turn("wing" + suffix, t, 0, sign * 2, -sign * 96)
                clip.turn("tip" + suffix, t, -88, sign * -2, -sign * 3)
    for _, suffix in SIDES:
        clip.set("wing" + suffix, "scale", [1, m.spread, 1])
        # 长腿和脚趾一同向后伸，短腿贴腹收起。
        clip.set("leg" + suffix, "position", [0, .65, 1.53 if bird in WADERS else 0])
        clip.set("foot" + suffix, "rotation", [86 if bird in WADERS else 72, 0, 0])
    if bird not in NECK:
        down = {"owl": 2.65, "kingfisher": 1.1, "barn_swallow": .53}.get(bird, .98)
        clip.set("head", "position", [0, -down, -(.6 if bird != "owl" else 1.38)])
    return clip


def plumage(clip, bird, name):
    flying = name in ("fly", "fly_takeoff")
    if bird == "little_egret":
        for i in range(9):
            phase = i * pi / 4
            clip.turn("crest", clip.length * i / 8, (7 if flying else 0) + 4 * sin(phase))
    for sign, suffix in SIDES:
        if bird == "barn_swallow":
            # 起飞张开、滑翔微调燕尾，地面两叉依然可辨。
            angle = 17 if name == "fly_takeoff" else 5 if flying else 0
            for i in range(5):
                clip.turn("fork" + suffix, clip.length * i / 4, 0,
                          sign * (angle + (6 if flying else 2) * sin(i * pi / 2)))
        if bird == "paradise_flycatcher":
            for part in range(3):
                for i in range(9):
                    phase = i * pi / 4 - part * .85
                    clip.turn(f"ribbon{suffix}{part}", clip.length * i / 8,
                              (5 if flying else 3) * sin(phase),
                              sign * (4 if part == 0 else 0) + 4 * cos(phase), sign * 7 * sin(phase))


def animations(bird, hip):
    result = {}
    for name, clip in [("idle", look(bird, False)), ("walk", walk(bird, hip)),
                       ("forage", forage(bird)), ("alert", look(bird, True)),
                       ("fly_takeoff", flight(bird, True)), ("fly", flight(bird, False)),
                       ("sleep", sleep(bird))]:
        plumage(clip, bird, name)
        result[f"animation.{bird}.{name}"] = clip.export()
    return result
