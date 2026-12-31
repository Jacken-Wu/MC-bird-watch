#!/usr/bin/env python3
"""鸟音效程序化合成。每种鸟有 3 个鸣叫、受惊及扑翼变体，2 个受伤和死亡变体。

用 numpy/scipy 按物种合成叫声与扇翅风声,ffmpeg 编码 OGG。
确定性种子 → 重复运行结果稳定,可迭代调参。

依赖:Python 3.11 + numpy + scipy + ffmpeg (PATH 中，支持 libvorbis)。
用法:python tools/gen_sounds.py [--new-only]  加参数时仅生成 0.2 新增的九种鸟。
"""

import argparse
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy.signal

SR = 44100
BASE = Path(__file__).resolve().parents[1] / "src" / "main" / "resources" / "assets" / "birdwatch" / "sounds"
OUT_EGRET = BASE / "little_egret"
OUT_SPARROW = BASE / "sparrow"
OUT_TIT = BASE / "tit"


def env(n, attack_s, decay_s):
    """线性起音 + 指数衰减包络"""
    x = np.ones(n)
    a = min(int(attack_s * SR), n)
    if a > 0:
        x[:a] = np.linspace(0.0, 1.0, a)
    rest = n - a
    if rest > 0:
        k = min(int(decay_s * SR), rest)
        x[a:a + k] *= np.exp(-np.linspace(0.0, 4.0, k))
    return x


def saw_glide(f0, f1, dur, jitter, seed):
    """相位积分锯齿波:f0→f1 滑音 + 高斯音高抖动"""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = np.linspace(f0, f1, n) + rng.normal(0.0, jitter, n)
    phase = 2.0 * np.pi * np.cumsum(f) / SR
    return 2.0 * ((phase / (2.0 * np.pi)) % 1.0) - 1.0


def bandpass(x, lo, hi):
    sos = scipy.signal.butter(2, [lo, hi], btype="band", fs=SR, output="sos")
    return scipy.signal.sosfilt(sos, x)


def normalize(x, peak=0.5):
    x = np.asarray(x, dtype=np.float64)
    m = np.max(np.abs(x)) + 1e-9
    return x / m * peak


def croak(f0, f1, n_bursts, burst_len, gap, formant, seed, attack=0.03, decay=0.10):
    """粗哑嘎叫:多个锯齿 burst(音高抖动+下滑),过共振峰带通"""
    parts = []
    for i in range(n_bursts):
        b = saw_glide(f0, f1, burst_len, jitter=8.0, seed=seed + i * 7)
        b *= env(len(b), attack, decay)
        parts.append(b)
        if i < n_bursts - 1:
            parts.append(np.zeros(int(gap * SR)))
    x = np.concatenate(parts)
    x = bandpass(x, max(formant - 400, 50), formant + 400)
    # 整体淡出
    fade = int(0.05 * SR)
    if len(x) > fade:
        x[-fade:] *= np.linspace(1.0, 0.0, fade)
    return normalize(x)


def hurt_sound(seed, dur=0.4):
    """短促尖锐的受伤嘎叫:高频下滑 + 噪声起音"""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    x = saw_glide(480, 240, dur, jitter=15.0, seed=seed) * env(n, 0.02, 0.18)
    noise_n = int(0.04 * SR)
    noise = rng.normal(0.0, 1.0, noise_n) * np.linspace(1.0, 0.0, noise_n)
    x[:noise_n] += bandpass(noise, 800, 3000) * 0.5
    x = bandpass(x, 500, 1400)
    return normalize(x)


def death_sound(seed):
    """垂死长叫:两段下滑嘎叫 + 沙哑噪声尾"""
    rng = np.random.default_rng(seed)
    dur1, gap, dur2 = 0.30, 0.12, 0.55
    x1 = saw_glide(380, 220, dur1, jitter=12.0, seed=seed) * env(int(dur1 * SR), 0.02, 0.12)
    x2 = saw_glide(220, 140, dur2, jitter=10.0, seed=seed + 3) * env(int(dur2 * SR), 0.02, 0.30)
    tail_n = int(0.20 * SR)
    tail = rng.normal(0.0, 1.0, tail_n) * np.linspace(1.0, 0.0, tail_n)
    x = np.concatenate([x1, np.zeros(int(gap * SR)), x2, bandpass(tail, 400, 1200) * 0.4])
    x = bandpass(x, 300, 1200)
    return normalize(x)


def flap_sound(seed, dur=0.20):
    """扇翅:带通噪声 swoosh + 低频噗声"""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    x = rng.normal(0.0, 1.0, n) * env(n, 0.03, 0.12)
    x = bandpass(x, 600, 2500)
    thump_n = int(0.06 * SR)
    t = np.arange(thump_n) / SR
    x[:thump_n] += np.sin(2.0 * np.pi * 70.0 * t) * np.exp(-t * 40.0) * 0.4
    return normalize(x)


def write_ogg(name, samples, out_dir):
    """直接传单声道 PCM，固定 Ogg 流序号以便同版本 ffmpeg 重建相同文件。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    ogg_path = out_dir / f"{name}.ogg"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
         "-fflags", "+bitexact", "-flags:a", "+bitexact",
         "-c:a", "libvorbis", "-q:a", "4", str(ogg_path)],
        input=(samples * 32767).astype("<i2").tobytes(),
        check=True)
    print(f"  {out_dir.name}/{ogg_path.name}  ({len(samples) / SR:.2f}s)")


def cheep(f0, f1, dur, seed, formant, bw=1000, noise=0.25):
    """单声"叽":音高上滑-下滑 + 谐波 + 噪声,带通成形。

    麻雀/山雀通用短促音节:f0→f1 快速滑音(峰值在 1/4 处),轻微音高抖动,
    叠 2 次谐波与噪声增加颗粒感。
    """
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    peak = max(f0, f1) * 1.2
    f = np.interp(t, [0.0, 0.25 * dur, dur], [f0, peak, f1]) + rng.normal(0.0, 30.0, n)
    phase = 2.0 * np.pi * np.cumsum(f) / SR
    x = np.sin(phase) + 0.5 * np.sin(2.0 * phase)
    x += noise * rng.normal(0.0, 1.0, n)
    x = bandpass(x, max(formant - bw, 100), formant + bw)
    x *= env(n, 0.004, 0.09)
    return normalize(x)


def chirp_series(n_notes, f0, f1, note_len, gap, formant, seed, pitch_var=80, noise=0.25):
    """一串"叽叽喳喳":连续多个 cheep,音高逐次轻微随机漂移"""
    rng = np.random.default_rng(seed)
    parts = []
    for i in range(n_notes):
        df = rng.normal(0.0, pitch_var)
        parts.append(cheep(f0 + df, f1 + df, note_len, seed + i * 17, formant, noise=noise))
        parts.append(np.zeros(int(gap * SR)))
    return normalize(np.concatenate(parts))


def whistle(f0, f1, dur, seed, vib=5.0, harm=0.12):
    """清脆哨音:正弦滑音 + 颤音 + 少量二次谐波(山雀特征音)"""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = np.linspace(f0, f1, n) + vib * np.sin(2.0 * np.pi * 7.5 * t)
    phase = 2.0 * np.pi * np.cumsum(f) / SR
    x = np.sin(phase) + harm * np.sin(2.0 * phase)
    x = bandpass(x, 2500, 6000)
    x *= env(n, 0.01, 0.10)
    return normalize(x)


def tit_phrase(seed, tee=3900.0, cher=3200.0, repeats=2, gap=0.07):
    """山雀双音节 'tee-cher' 短语:高音 tee 接低音 cher,重复 repeats 遍"""
    rng = np.random.default_rng(seed)
    parts = []
    for i in range(repeats):
        parts.append(whistle(tee + rng.normal(0.0, 60), tee * 0.97, 0.12, seed + i * 13))
        parts.append(np.zeros(int(0.015 * SR)))
        parts.append(whistle(cher + rng.normal(0.0, 60), cher * 0.96, 0.10, seed + i * 13 + 7))
        parts.append(np.zeros(int(gap * SR)))
    return normalize(np.concatenate(parts))


def sparrow_scared(seed):
    """受惊:更快更密更尖的叽喳串"""
    return chirp_series(8, 3600, 4000, 0.055, 0.035, 4300, seed, pitch_var=120, noise=0.35)


def tit_scared(seed):
    """受惊:急促高音 whistle 串"""
    rng = np.random.default_rng(seed)
    parts = []
    for i in range(7):
        parts.append(whistle(4400 + rng.normal(0.0, 80), 4200, 0.07, seed + i * 11, vib=10.0))
        parts.append(np.zeros(int(0.03 * SR)))
    return normalize(np.concatenate(parts))


def sparrow_hurt(seed, dur=0.16):
    """受伤:短促尖锐下滑吱声"""
    return cheep(3600, 2100, dur, seed, formant=2800, bw=900, noise=0.4)


def tit_hurt(seed, dur=0.15):
    """受伤:短促尖锐下滑哨(带噪声)*"""
    x = cheep(3300, 1900, dur, seed, formant=2500, bw=800, noise=0.35)
    return normalize(x)


def sparrow_death(seed):
    """垂死:两段下滑叽 + 噪声尾"""
    rng = np.random.default_rng(seed)
    x1 = cheep(3400, 2400, 0.16, seed, formant=2900, noise=0.3)
    gap = np.zeros(int(0.09 * SR))
    x2 = cheep(2400, 1500, 0.30, seed + 3, formant=2000, noise=0.4)
    tail_n = int(0.15 * SR)
    tail = rng.normal(0.0, 1.0, tail_n) * np.linspace(1.0, 0.0, tail_n)
    tail = bandpass(tail, 1500, 3500) * 0.3
    return normalize(np.concatenate([x1, gap, x2, tail]))


def tit_death(seed):
    """垂死:下滑长哨 + 噪声尾"""
    rng = np.random.default_rng(seed)
    x1 = whistle(3600, 3000, 0.22, seed, vib=8.0)
    gap = np.zeros(int(0.08 * SR))
    x2 = whistle(3000, 1900, 0.42, seed + 5, vib=10.0)
    tail_n = int(0.12 * SR)
    tail = rng.normal(0.0, 1.0, tail_n) * np.linspace(1.0, 0.0, tail_n)
    tail = bandpass(tail, 1600, 3200) * 0.25
    return normalize(np.concatenate([x1, gap, x2, tail]))


def small_flap(seed, dur=0.12):
    """小鸟扇翅:高频柔和 swoosh + 轻微噗声(比白鹭轻、高)"""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    x = rng.normal(0.0, 1.0, n) * env(n, 0.02, 0.08)
    x = bandpass(x, 1500, 4500)
    thump_n = int(0.04 * SR)
    t = np.arange(thump_n) / SR
    x[:thump_n] += np.sin(2.0 * np.pi * 120.0 * t) * np.exp(-t * 50.0) * 0.25
    return normalize(x, peak=0.35)


def original_birds():
    # ── 白鹭:粗哑嘎叫(见 croak/hurt_sound/death_sound/flap_sound)──
    print("[little_egret]")
    write_ogg("ambient1", croak(280, 250, 2, 0.16, 0.10, 900, seed=1), OUT_EGRET)
    write_ogg("ambient2", croak(290, 260, 3, 0.20, 0.12, 950, seed=2), OUT_EGRET)
    write_ogg("ambient3", croak(270, 240, 4, 0.18, 0.10, 880, seed=3), OUT_EGRET)
    # 受惊:更快更密更高音
    write_ogg("scared1", croak(360, 300, 4, 0.12, 0.06, 1100, seed=4), OUT_EGRET)
    write_ogg("scared2", croak(370, 310, 5, 0.10, 0.05, 1150, seed=5), OUT_EGRET)
    write_ogg("scared3", croak(350, 290, 6, 0.11, 0.05, 1080, seed=6), OUT_EGRET)
    # 受伤:短促尖锐
    write_ogg("hurt1", hurt_sound(seed=7, dur=0.35), OUT_EGRET)
    write_ogg("hurt2", hurt_sound(seed=8, dur=0.45), OUT_EGRET)
    # 死亡:长下滑 + 沙哑尾
    write_ogg("death1", death_sound(seed=9), OUT_EGRET)
    write_ogg("death2", death_sound(seed=10), OUT_EGRET)
    # 扇翅:风声
    write_ogg("flap1", flap_sound(seed=11, dur=0.18), OUT_EGRET)
    write_ogg("flap2", flap_sound(seed=12, dur=0.22), OUT_EGRET)
    write_ogg("flap3", flap_sound(seed=13, dur=0.20), OUT_EGRET)
    # ── 麻雀:叽喳(短促 cheep 串)──
    print("[sparrow]")
    write_ogg("ambient1", chirp_series(4, 2900, 3300, 0.08, 0.05, 3600, seed=21), OUT_SPARROW)
    write_ogg("ambient2", chirp_series(5, 3000, 3400, 0.07, 0.04, 3700, seed=22), OUT_SPARROW)
    write_ogg("ambient3", chirp_series(3, 2800, 3200, 0.10, 0.07, 3500, seed=23), OUT_SPARROW)
    write_ogg("scared1", sparrow_scared(seed=24), OUT_SPARROW)
    write_ogg("scared2", sparrow_scared(seed=25), OUT_SPARROW)
    write_ogg("scared3", sparrow_scared(seed=26), OUT_SPARROW)
    write_ogg("hurt1", sparrow_hurt(seed=27), OUT_SPARROW)
    write_ogg("hurt2", sparrow_hurt(seed=28, dur=0.20), OUT_SPARROW)
    write_ogg("death1", sparrow_death(seed=29), OUT_SPARROW)
    write_ogg("death2", sparrow_death(seed=30), OUT_SPARROW)
    write_ogg("flap1", small_flap(seed=31, dur=0.10), OUT_SPARROW)
    write_ogg("flap2", small_flap(seed=32, dur=0.13), OUT_SPARROW)
    write_ogg("flap3", small_flap(seed=33, dur=0.11), OUT_SPARROW)
    # ── 山雀:清脆哨音(tee-cher 双音)──
    print("[tit]")
    write_ogg("ambient1", tit_phrase(seed=41, tee=3900, cher=3200, repeats=2), OUT_TIT)
    write_ogg("ambient2", tit_phrase(seed=42, tee=4000, cher=3300, repeats=3), OUT_TIT)
    write_ogg("ambient3", tit_phrase(seed=43, tee=3800, cher=3100, repeats=2, gap=0.09), OUT_TIT)
    write_ogg("scared1", tit_scared(seed=44), OUT_TIT)
    write_ogg("scared2", tit_scared(seed=45), OUT_TIT)
    write_ogg("scared3", tit_scared(seed=46), OUT_TIT)
    write_ogg("hurt1", tit_hurt(seed=47), OUT_TIT)
    write_ogg("hurt2", tit_hurt(seed=48, dur=0.18), OUT_TIT)
    write_ogg("death1", tit_death(seed=49), OUT_TIT)
    write_ogg("death2", tit_death(seed=50), OUT_TIT)
    write_ogg("flap1", small_flap(seed=51, dur=0.10), OUT_TIT)
    write_ogg("flap2", small_flap(seed=52, dur=0.12), OUT_TIT)
    write_ogg("flap3", small_flap(seed=53, dur=0.11), OUT_TIT)


@dataclass(frozen=True)
class Voice:
    # 声带模型。谐波幅度从基频开始，气声频带为 Hz。高频小鸟控制响度，避免刺耳。
    partials: tuple[float, ...]
    breath: tuple[int, int]
    roughness: float
    peak: float
    # 翼声参数：每拍秒数、风声中心频率、峰值
    wing: tuple[float, int, float]


VOICES = {
    "skylark": Voice((1, .24, .08), (1700, 7000), .07, .37, (.12, 1700, .34)),
    "kingfisher": Voice((1, .10), (3700, 8500), .04, .29, (.095, 2200, .31)),
    "pheasant": Voice((.25, 1, .84, .64, .48, .28, .22, .15), (550, 3900), .39, .57, (.16, 750, .52)),
    "paradise_flycatcher": Voice((1, .15, .04), (1400, 5200), .04, .36, (.14, 1500, .30)),
    "owl": Voice((1, .07, .055, .02), (300, 1300), .06, .41, (.29, 450, .105)),
    "magpie": Voice((.18, .8, 1, .52, .27), (1100, 5700), .59, .54, (.23, 980, .42)),
    "barn_swallow": Voice((.83, .47, .18), (1500, 6500), .12, .39, (.11, 2000, .27)),
    "red_crowned_crane": Voice((1, .64, .52, .32, .21, .12), (650, 4100), .16, .50, (.36, 480, .49)),
    "great_bustard": Voice((1, .83, .57, .31, .20, .14, .09), (170, 1000), .26, .42, (.33, 390, .53)),
}


def wingbeat(voice, rng):
    """一次下扑 + 较轻的回收。大鸟翼拍慢、风声低，林鸮的羽缘使风声很轻。"""
    period, center, peak = voice.wing
    n = round(period * rng.uniform(.91, 1.09) * SR)
    t = np.linspace(0, 1, n)
    down = np.exp(-((t - .28) / .145) ** 2)
    up = np.exp(-((t - .72) / .13) ** 2)
    noise = rng.standard_normal(n)
    wind = bandpass(noise, center * .26, center * 1.35)
    feathers = bandpass(noise, center * 1.5, center * 3.1)
    x = (down + .36 * up) * wind + (.23 * down + .31 * up) * feathers
    # 翅膀划破空气时的低频脉冲
    x += .12 * np.sin(2 * np.pi * (110 + center / 26) * np.arange(n) / SR) * down
    return normalize(x * np.sin(np.pi * t), peak)


class Phrase:
    """按音节写谱。每个音节有独立滑音曲线、气声、颤音、力度和前后留白。"""

    def __init__(self, voice, rng):
        self.voice = voice
        self.rng = rng
        self.pitch = rng.uniform(.95, 1.05)
        self.parts = []

    def note(self, ms, hz, gap=0, gain=1, trill=0, rasp=0):
        n = round(ms * self.rng.uniform(.95, 1.05) * SR / 1000)
        t = np.linspace(0, 1, n)
        seconds = np.arange(n) / SR
        v = self.voice
        rough = v.roughness + rasp
        # 音高按控制点连续滑动；低频抖动模拟气流不稳，快速抖动增加沙哑质感。
        f = np.interp(t, np.linspace(0, 1, len(hz)), hz) * self.pitch * self.rng.uniform(.98, 1.02)
        drift = self.rng.normal(size=round(ms / 7) + 2)
        f *= 1 + (.004 + rough * .073) * np.interp(t, np.linspace(0, 1, len(drift)), drift)
        f *= 1 + rough * .13 * self.rng.standard_normal(n)
        f *= 1 + .008 * np.sin(2 * np.pi * 8.3 * seconds)
        if trill:
            f *= 1 + .033 * np.sin(2 * np.pi * trill * seconds)
        phase = 2 * np.pi * np.cumsum(f) / SR
        x = sum(vol * np.sin(i * phase) for i, vol in enumerate(v.partials, start=1))
        air = bandpass(self.rng.standard_normal(n), *v.breath)
        x += rough * air / np.std(air)
        envelope = np.sin(np.pi * t) ** .74 * (1.25 - .66 * t)
        if trill:
            envelope *= .68 + .32 * np.sin(2 * np.pi * trill * seconds)
        self.parts.append(normalize(x * envelope, gain * self.rng.uniform(.91, 1.05)))
        if gap:
            self.parts.append(np.zeros(round(gap * self.rng.uniform(.94, 1.06) * SR / 1000)))

    def repeat(self, count, *args, **kwargs):
        for _ in range(count):
            self.note(*args, **kwargs)

    def sound(self):
        # 短反射保留尾音，避免短促音节听起来像纯电子提示音。
        x = np.concatenate(self.parts)
        delay = round(.034 * SR)
        y = np.pad(x, (0, 2 * delay))
        y[delay:delay + len(x)] += .09 * x
        y[2 * delay:] += .035 * x
        return normalize(y, self.voice.peak)


def ambient(p, species, variant):
    """在游戏中的短鸣片段。间隔单位 ms；每个音节的基频折线单位 Hz。"""
    if species == "skylark":
        # 连绵、不断换调的短花腔，夹两组快速颤音
        p.note(110, [2100, 3900, 2600], 12)
        p.repeat(3 + variant, 49, [3750, 2400, 2250], 20, .78)
        p.note(130, [2000, 2520, 4100, 2900], 14, 1, 34)
        p.note(79, [3300, 2200, 4100], 15)
        p.repeat(5 - variant, 73, [1780, 3600, 2750], 19, .9)
        p.note(137, [2950, 4310, 2180, 1900], trill=29)
    elif species == "kingfisher":
        # 短促高音，开头陡升，尾音稍降
        p.repeat(variant, 179, [4800, 5650, 5600, 5460, 5050], 82 if variant > 1 else 0)
    elif species == "pheasant":
        # 雄雉两声短啼，接一阵翅膀拍击
        p.note(184, [350, 615, 550, 475], 50, .92, 29)
        p.note(302, [475, 690, 725, 565, 355], 100, 1, 23)
        for i in range(3 + variant):
            p.parts.append(wingbeat(p.voice, p.rng) * (.81 - .10 * i))
    elif species == "paradise_flycatcher":
        # 寿带反复的高低低三音节
        for _ in range(2 if variant == 1 else 3):
            p.note(65, [2450, 3200, 2900], 19, .85)
            p.note(101, [2430, 2170, 1860], 33)
            p.note(118, [2250, 2100, 1690], 52, .9)
    elif species == "owl":
        # 灰林鸮雄鸟的长呼声，停顿后短呼，再以一串颤音收尾
        p.note(556, [372, 453, 470, 459, 426], 440 + variant * 57)
        p.note(136, [368, 422, 405], 184, .65)
        p.repeat(2 + variant % 2, 95, [395, 455, 411], 15, .86)
        p.note(626, [432, 477, 467, 453, 426, 398, 355], gain=.97, trill=8)
    elif species == "magpie":
        # 强起音、带沙哑颗粒感的短促喳声
        p.repeat(variant + 1, 94, [675, 1040, 870, 560], 49, 1, 55)
        p.note(118, [755, 930, 560], trill=40)
    elif species == "barn_swallow":
        # 连续啁啾，末尾是迅速、机械般的颤响
        p.note(92, [2100, 3100, 2450], 42)
        p.repeat(variant + 1, 76, [1740, 3090, 2700, 1920], 23, .91)
        p.note(136, [1800, 2300, 3700, 2500, 2900], 32)
        p.repeat(5 + variant, 31, [1900, 1520], 14, .85, rasp=.18)
        p.note(58, [2570, 3810], gain=.71)
    elif species == "red_crowned_crane":
        # 颤动的长号音；不同变体以单长音、短音接长音、长音接应答区分
        if variant == 2:
            p.note(230, [600, 947, 888], 100, .85)
        p.note(766, [531, 800, 913, 947, 938, 914, 861, 646], trill=25)
        if variant == 3:
            p.note(359, [775, 1010, 930, 701], gain=.90, trill=29)
    elif species == "great_bustard":
        # 低沉的喉囊鼓鸣，留出间隔
        if variant > 1:
            p.note(286, [91, 124, 112, 88], 164 + variant * 49, .82)
        p.note(348, [98, 123, 117, 112, 79])


def alarm(p, species, variant):
    if species == "skylark":
        p.repeat(2 + variant, 85, [3100, 4400, 2150, 3820], 32, rasp=.22)
    elif species == "kingfisher":
        p.repeat(3 + variant, 92, [5450, 6200, 4690], 43, rasp=.11)
    elif species == "pheasant":
        for _ in range(1 + variant):
            p.note(87, [590, 812, 572], 19, .85)
            p.note(108, [690, 602, 365], 66, 1, 42)
    elif species == "paradise_flycatcher":
        for _ in range(1 + variant):
            p.note(72, [2800, 3200, 2300], 18, .71, rasp=.35)
            p.note(142, [2300, 1860, 1530], 87, 1, 37, .48)
    elif species == "owl":
        p.note(118, [915, 1530, 1180], 38, .87, rasp=.28)
        p.note(233 + 32 * variant, [1120, 1545, 1440, 1040, 640], trill=27, rasp=.39)
    elif species == "magpie":
        p.repeat(5 + variant, 81, [785, 1190, 875, 600], 24, 1, 72, .11)
    elif species == "barn_swallow":
        p.repeat(1 + variant, 122, [2010, 3230, 4010, 3600], 58, 1, 20, .14)
    elif species == "red_crowned_crane":
        p.repeat(1 + variant, 228, [731, 1190, 1085, 715], 95, 1, 30, .17)
    elif species == "great_bustard":
        p.repeat(1 if variant == 1 else 2, 184, [147, 264, 216, 139, 107], 134, 1, 31, .33)


# 受伤与死亡的下滑音沿用各物种的声线，起始频率、时值及颤速与体型和鸣声相配。
DISTRESS = {
    "skylark": (3760, 149, 32), "kingfisher": (5600, 131, 0),
    "pheasant": (660, 235, 35), "paradise_flycatcher": (2850, 169, 18),
    "owl": (1070, 250, 14), "magpie": (1080, 147, 54),
    "barn_swallow": (3150, 139, 37), "red_crowned_crane": (1060, 310, 25),
    "great_bustard": (229, 231, 29),
}


def synthesize(species, event, variant, seed):
    p = Phrase(VOICES[species], np.random.default_rng(seed))
    if event == "flap":
        return wingbeat(p.voice, p.rng)
    if event == "ambient":
        ambient(p, species, variant)
    elif event == "scared":
        alarm(p, species, variant)
    else:
        f, ms, trill = DISTRESS[species]
        if event == "hurt":
            p.note(ms, [f * .86, f * 1.18, f * .87, f * .62], trill=trill, rasp=.32)
        elif event == "death":
            p.note(ms, [f, f * .83, f * .72], 72, 1, trill, .24)
            p.note(ms * 1.9, [f * .78, f * .72, f * .54, f * .43], gain=.66, trill=trill, rasp=.43)
    return p.sound()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new-only", action="store_true", help="保留白鹭、麻雀和山雀的原有文件")
    if not parser.parse_args().new_only:
        original_birds()
    variants = {"ambient": 3, "scared": 3, "hurt": 2, "death": 2, "flap": 3}
    for i, species in enumerate(VOICES, start=1):
        for j, (event, count) in enumerate(variants.items()):
            for variant in range(1, count + 1):
                samples = synthesize(species, event, variant, i * 100 + j * 10 + variant)
                write_ogg(f"{event}{variant}", samples, BASE / species)


if __name__ == "__main__":
    main()
