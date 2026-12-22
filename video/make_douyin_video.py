#!/usr/bin/env python3
"""Generate 1080x1920 vertical Douyin promo video for 《中小学生 AI 成长全图解教程 v2》.

- Font: open-source Noto Sans CJK SC (Bold & Regular) in video/fonts/
- Voice: edge-tts zh-CN-XiaoxiaoNeural (rate +6%), synced per-scene via ffprobe durations
- BGM: original soft marimba/electric-piano chord pad synthesized purely with numpy (zero copyright risk)
- Compliance: GB 45438-2025 explicit corner badge ("含 AI 辅助生成内容"), no external URL, no superlative ads
- Douyin Safe Zone: avoids right icon rail (x > 940) and bottom caption zone (y > 1580)
"""

from __future__ import annotations

import asyncio
import json
import math
import pathlib
import subprocess
import sys
import wave
from dataclasses import dataclass
from typing import List, Tuple

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
VIDEO_DIR = ROOT / "video"
BUILD_DIR = VIDEO_DIR / "build"
RENDERS_DIR = BUILD_DIR / "renders"
AUDIO_DIR = BUILD_DIR / "audio"
FONT_BOLD = VIDEO_DIR / "fonts" / "NotoSansCJKsc-Bold.otf"
FONT_REG = VIDEO_DIR / "fonts" / "NotoSansCJKsc-Regular.otf"
OUT_MP4 = VIDEO_DIR / "中小学生AI成长教程-抖音推广版.mp4"

W, H = 1080, 1920
FPS = 30
VOICE = "zh-CN-XiaoxiaoNeural"
RATE = "+6%"


@dataclass
class Scene:
    idx: int
    badge: str
    title: str
    subtitle: str
    accent: Tuple[int, int, int]
    narration: str
    caption_lines: List[str]
    image_paths: List[pathlib.Path]
    layout: str  # "single", "stack2", "cta"


SCENES: List[Scene] = [
    Scene(
        idx=1,
        badge="免费开源 · 中小学生 AI 教程",
        title="孩子用 AI 只会抄作业？",
        subtitle="30 幅高清图解 · 从入门到会用",
        accent=(37, 99, 235),
        narration="担心孩子用AI只会抄作业吗？这套免费开源的三十图全解教程，教中小学生真正驾驭AI！",
        caption_lines=["担心孩子用 AI 只会抄作业？", "免费开源 30 图教程，帮孩子真正驾驭 AI！"],
        image_paths=[ROOT / "assets" / "images" / "00-cover-ai-journey.png"],
        layout="single",
    ),
    Scene(
        idx=2,
        badge="六阶螺旋 · 真实学习顺序",
        title="不死背公式，先戴头盔再启航",
        subtitle="安全 → 发现 → 提问 → 懂理 → 辨伪 → 造物",
        accent=(20, 184, 166),
        narration="它不死背枯燥公式，而是按中小学生真实认知节奏，重排了六阶螺旋路线，先戴安全头盔再启航！",
        caption_lines=["不死背公式！按真实认知重排六阶螺旋", "先戴好安全头盔，再一步步向上探索"],
        image_paths=[RENDERS_DIR / "d01.png"],
        layout="single",
    ),
    Scene(
        idx=3,
        badge="卷首安检 · 隐私保护前置",
        title="开机第一分钟先学隐私五不发",
        subtitle="真名、住址、正脸、验证码全脱敏",
        accent=(220, 38, 38),
        narration="打开AI第一分钟，先学会隐私五不发和日记化名脱敏，把真名、住址和验证码牢牢保护好。",
        caption_lines=["开机第一分钟先学「隐私五不发」", "改日记前先把真名、住址换成化名脱敏"],
        image_paths=[RENDERS_DIR / "d03.png"],
        layout="single",
    ),
    Scene(
        idx=4,
        badge="第二阶 · 速赢好提问",
        title="四色积木提问法，告别直接甩答案",
        subtitle="R 角色 + C 背景 + T 任务 + F 约束",
        accent=(14, 165, 233),
        narration="学会R-C-T-F四色积木提问法，加一句先别剧透，立刻把抄答案神器变成耐心私教教练！",
        caption_lines=["学会 R-C-T-F 四色积木提问法", "把直接甩答案，变成「不剧透」私教教练"],
        image_paths=[RENDERS_DIR / "d06.png", RENDERS_DIR / "d07.png"],
        layout="stack2",
    ),
    Scene(
        idx=5,
        badge="第三阶 · 5 秒看懂原理",
        title="拆开黑盒子，一眼看懂大模型",
        subtitle="四层套娃 · 简史 · 分词概率接龙",
        accent=(37, 99, 235),
        narration="带着好奇拆开黑盒子：四层套娃、七十年简史、词语接龙概率桥，抽象大模型原理一眼看懂！",
        caption_lines=["四层套娃 · 70年简史 · 词语接龙概率桥", "抽象的大模型原理，看图一眼就懂！"],
        image_paths=[RENDERS_DIR / "d09.png", RENDERS_DIR / "d12.png"],
        layout="stack2",
    ),
    Scene(
        idx=6,
        badge="第四阶 · 辨伪防骗守界",
        title="防换脸诈骗 · 识国标 · 守红绿灯",
        subtitle="GB 45438-2025 双重标识必知",
        accent=(124, 58, 237),
        narration="懂了AI为什么会瞎编，紧接着练三步查证、防换脸诈骗三招、国标内容标识，牢守学习红绿灯。",
        caption_lines=["三招防换脸诈骗 · 国标 GB 45438-2025", "看清绿灯鼓励区，远离代写抄答案红灯！"],
        image_paths=[RENDERS_DIR / "d15.png", RENDERS_DIR / "d16.png"],
        layout="stack2",
    ),
    Scene(
        idx=7,
        badge="第五/六阶 · 学科赋能与造 AI",
        title="小学到高中分级实战，还能写代码",
        subtitle="五大学科闭环 · 决策树 · Python 分类器",
        accent=(249, 115, 22),
        narration="覆盖小学、初中、高中！五大学科四步学习闭环，还能动手做视觉分类、决策树和Python情绪分类器。",
        caption_lines=["五大学科闭环 + 视觉分类与决策树", "高中还有可运行纯 Python 情绪分类器！"],
        image_paths=[RENDERS_DIR / "d17.png", RENDERS_DIR / "d18.png"],
        layout="stack2",
    ),
    Scene(
        idx=8,
        badge="超全交付 · 开箱即学",
        title="3.6 万字 + 30 图，配套工具全齐",
        subtitle="PDF 电子书 · 互动网页 · 家庭公约 · 自评表",
        accent=(202, 138, 4),
        narration="全书三点六万字、三十幅高清图解，附可打印PDF、离线互动网页、家庭公约和自动算分自评表。",
        caption_lines=["3.6 万字 · 30 幅高清图解 · 全套即用", "含 PDF、互动网页、家庭公约与算分自评表"],
        image_paths=[RENDERS_DIR / "s09.png"],
        layout="single",
    ),
    Scene(
        idx=9,
        badge="完全免费开源 · 欢迎收藏转发",
        title="GitHub 搜索即可获取学习",
        subtitle="wanmwli / k12-ai-tutorial",
        accent=(20, 184, 166),
        narration="完全免费开源！在GitHub搜索仓库名 wanmwli 斜杠 k12-ai-tutorial 即可下载学习，快收藏分享给家长和老师吧！",
        caption_lines=["在 GitHub 搜索：wanmwli/k12-ai-tutorial", "欢迎先收藏，分享给需要的家长和老师！"],
        image_paths=[ROOT / "assets" / "images" / "00-cover-ai-journey.png"],
        layout="cta",
    ),
]


def load_font(path: pathlib.Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def rounded_rect_shadow(
    canvas: Image.Image,
    xy: Tuple[int, int, int, int],
    radius: int,
    fill: Tuple[int, int, int, int],
    outline: Tuple[int, int, int, int] | None = None,
    width: int = 3,
) -> None:
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    x0, y0, x1, y1 = xy
    od.rounded_rectangle((x0 + 4, y0 + 10, x1 + 4, y1 + 10), radius=radius, fill=(15, 23, 42, 34))
    od.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)
    canvas.alpha_composite(overlay)


def fit_paste_image(
    canvas: Image.Image,
    img_path: pathlib.Path,
    box: Tuple[int, int, int, int],
    radius: int = 24,
    pad: int = 12,
    border_color: Tuple[int, int, int] = (203, 213, 225),
) -> None:
    bx0, by0, bx1, by1 = box
    rounded_rect_shadow(
        canvas,
        box,
        radius=radius,
        fill=(255, 255, 255, 255),
        outline=(*border_color, 255),
        width=4,
    )
    with Image.open(img_path) as im:
        im = im.convert("RGBA")
        max_w = (bx1 - bx0) - pad * 2
        max_h = (by1 - by0) - pad * 2
        scale = min(max_w / im.width, max_h / im.height)
        nw = max(1, int(im.width * scale))
        nh = max(1, int(im.height * scale))
        resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
        # Round corners slightly
        mask = Image.new("L", (nw, nh), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, nw, nh), radius=max(8, radius - 10), fill=255)
        px = bx0 + ((bx1 - bx0) - nw) // 2
        py = by0 + ((by1 - by0) - nh) // 2
        canvas.paste(resized, (px, py), mask)


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int],
    center_x: int = 510,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((center_x - tw / 2, y - bbox[1]), text, font=font, fill=fill)
    return th


def build_base_frame(scene: Scene, fonts: dict) -> Image.Image:
    # Subtle warm cream gradient background matching tutorial theme
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    t = np.linspace(0, 1, H)[:, None]
    r = (255 * (1 - t) + 239 * t).astype(np.uint8)
    g = (253 * (1 - t) + 246 * t).astype(np.uint8)
    b = (247 * (1 - t) + 255 * t).astype(np.uint8)
    arr[:, :, 0] = r
    arr[:, :, 1] = g
    arr[:, :, 2] = b
    canvas = Image.fromarray(arr, mode="RGB").convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    # Decorative soft pastel circles (far corners)
    deco = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    ac = scene.accent
    dd.ellipse((-120, -100, 380, 400), fill=(*ac, 26))
    dd.ellipse((780, 1180, 1260, 1660), fill=(250, 204, 21, 30))
    dd.ellipse((760, 80, 1180, 500), fill=(20, 184, 166, 22))
    canvas.alpha_composite(deco)
    draw = ImageDraw.Draw(canvas)

    # Safe horizontal center biased gently left so right Douyin icons stay completely clear
    cx = 515
    left_x, right_x = 46, 984

    # Top explicit GB 45438-2025 compliance badge
    gb_text = "含 AI 辅助生成内容"
    gb_font = fonts["gb"]
    gb_box = draw.textbbox((0, 0), gb_text, font=gb_font)
    gw = gb_box[2] - gb_box[0] + 34
    draw.rounded_rectangle((46, 76, 46 + gw, 122), radius=12, fill=(15, 23, 42, 218))
    draw.text((46 + 17, 86), gb_text, font=gb_font, fill=(255, 255, 255))

    # Top-right scene indicator pill
    pg_text = f"{scene.idx:02d} / {len(SCENES):02d}"
    pg_font = fonts["gb"]
    pb = draw.textbbox((0, 0), pg_text, font=pg_font)
    pw = pb[2] - pb[0] + 30
    draw.rounded_rectangle((984 - pw, 76, 984, 122), radius=12, fill=(255, 255, 255, 235), outline=(*ac, 255), width=2)
    draw.text((984 - pw + 15, 86), pg_text, font=pg_font, fill=ac)

    # Category pill
    bb = draw.textbbox((0, 0), scene.badge, font=fonts["badge"])
    bw = bb[2] - bb[0] + 46
    bx0 = int(cx - bw / 2)
    draw.rounded_rectangle((bx0, 162, bx0 + bw, 222), radius=30, fill=(*ac, 255))
    draw.text((bx0 + 23, 174), scene.badge, font=fonts["badge"], fill=(255, 255, 255))

    # Main Title + Subtitle
    th = draw_centered_text(draw, 252, scene.title, fonts["title"], (15, 23, 42), center_x=cx)
    draw_centered_text(draw, 252 + th + 20, scene.subtitle, fonts["sub"], (71, 85, 105), center_x=cx)

    # Visual Area (y: 392..1310)
    if scene.layout == "single":
        fit_paste_image(canvas, scene.image_paths[0], (left_x, 510, right_x, 1120), radius=30, pad=14, border_color=ac)
        # Small key-highlight tags below image for scene 1 & 8
        draw = ImageDraw.Draw(canvas)
        if scene.idx == 1:
            tags = [("6 阶科学路径", (20, 184, 166)), ("30 幅高清图示", (37, 99, 235)), ("小/初/高分级", (249, 115, 22))]
            tx = 82
            for label, col in tags:
                draw.rounded_rectangle((tx, 1168, tx + 266, 1232), radius=32, fill=(255, 255, 255), outline=col, width=3)
                tb = draw.textbbox((0, 0), label, font=fonts["tag"])
                draw.text((tx + (266 - (tb[2] - tb[0])) / 2, 1183), label, font=fonts["tag"], fill=col)
                tx += 296
        elif scene.idx == 8:
            tags = [("可打印 PDF", (37, 99, 235)), ("互动网页版", (20, 184, 166)), ("公约+自评表", (202, 138, 4))]
            tx = 82
            for label, col in tags:
                draw.rounded_rectangle((tx, 1168, tx + 266, 1232), radius=32, fill=(255, 255, 255), outline=col, width=3)
                tb = draw.textbbox((0, 0), label, font=fonts["tag"])
                draw.text((tx + (266 - (tb[2] - tb[0])) / 2, 1183), label, font=fonts["tag"], fill=col)
                tx += 296

    elif scene.layout == "stack2":
        fit_paste_image(canvas, scene.image_paths[0], (left_x, 396, right_x, 842), radius=24, pad=10, border_color=ac)
        fit_paste_image(canvas, scene.image_paths[1], (left_x, 868, right_x, 1322), radius=24, pad=10, border_color=(148, 163, 184))

    elif scene.layout == "cta":
        fit_paste_image(canvas, scene.image_paths[0], (148, 398, 882, 818), radius=28, pad=12, border_color=ac)
        # Giant GitHub Search Box
        rounded_rect_shadow(
            canvas,
            (left_x + 12, 858, right_x - 12, 1082),
            radius=28,
            fill=(15, 23, 42, 255),
            outline=(250, 204, 21, 255),
            width=5,
        )
        draw = ImageDraw.Draw(canvas)
        draw_centered_text(draw, 892, "打开 GitHub 搜索开源仓库名", fonts["cta_hint"], (203, 213, 225), center_x=cx)
        draw_centered_text(draw, 954, "wanmwli/k12-ai-tutorial", fonts["cta_repo"], (250, 204, 21), center_x=cx)

        # 3 Clean Checklist Bullets
        bullets = [
            "✓ 全部免费开源 · 含 PDF + 离线互动网页版",
            "✓ 3.6 万字 · 30 幅高清插画与中文知识图示",
            "✓ 收藏转发给需要的家长、同学和老师",
        ]
        by = 1126
        for bt in bullets:
            draw.rounded_rectangle((left_x + 28, by, right_x - 28, by + 62), radius=18, fill=(255, 255, 255), outline=(20, 184, 166), width=2)
            draw.text((left_x + 56, by + 13), bt, font=fonts["bullet"], fill=(15, 23, 42))
            by += 76

    # Synced Caption Box (Douyin safe zone y: 1365..1540, leaving y > 1580 clear!)
    rounded_rect_shadow(
        canvas,
        (left_x, 1368, right_x, 1528),
        radius=26,
        fill=(15, 23, 42, 236),
        outline=(*ac, 255),
        width=3,
    )
    draw = ImageDraw.Draw(canvas)
    y_cap = 1392
    for idx_ln, ln in enumerate(scene.caption_lines):
        col = (255, 255, 255) if idx_ln == 0 else (253, 224, 71)
        draw_centered_text(draw, y_cap, ln, fonts["caption"], col, center_x=cx)
        y_cap += 58

    # Subtle small compliance footnote right below caption box (still well above bottom rail)
    if scene.idx in (1, 9):
        note = "本视频部分插画与配音由 AI 辅助生成 · 仅供科普学习交流"
        draw_centered_text(draw, 1548, note, fonts["tiny"], (100, 116, 139), center_x=cx)

    return canvas


async def synth_voice(scene: Scene, out_mp3: pathlib.Path) -> None:
    comm = edge_tts.Communicate(scene.narration, VOICE, rate=RATE)
    await comm.save(str(out_mp3))


def probe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def generate_soft_bgm(total_sec: float, out_wav: pathlib.Path, sr: int = 44100) -> None:
    """Synthesize a warm, original royalty-free ambient electric-piano chord loop."""
    n_samples = int((total_sec + 1.0) * sr)
    t = np.arange(n_samples, dtype=np.float64) / sr
    audio = np.zeros(n_samples, dtype=np.float64)

    # Bright hopeful progression: Cmaj7 - Am7 - Fmaj7 - G6 (4s per chord)
    chords = [
        [261.63, 329.63, 392.00, 493.88],
        [220.00, 261.63, 329.63, 392.00],
        [174.61, 220.00, 261.63, 329.63],
        [196.00, 246.94, 293.66, 329.63],
    ]
    bar = 4.0
    n_bars = int(math.ceil(total_sec / bar)) + 1
    for i in range(n_bars):
        freqs = chords[i % len(chords)]
        start_s = i * bar
        i0 = int(start_s * sr)
        i1 = min(n_samples, int((start_s + bar) * sr))
        if i0 >= n_samples:
            break
        lt = np.arange(i1 - i0, dtype=np.float64) / sr
        env = np.minimum(1.0, lt / 0.18) * np.exp(-lt * 0.55)
        sig = np.zeros_like(lt)
        for j, f in enumerate(freqs):
            # Gentle arpeggio onset + warm sine + soft 2nd harmonic
            delay = j * 0.16
            mask = lt >= delay
            dt = np.maximum(0.0, lt - delay)
            note_env = np.where(mask, np.minimum(1.0, dt / 0.04) * np.exp(-dt * 0.85), 0.0)
            sig += note_env * (0.75 * np.sin(2 * math.pi * f * dt) + 0.18 * np.sin(2 * math.pi * 2 * f * dt))
        audio[i0:i1] += sig * env * 0.12

    # Gentle fade in / fade out
    fi = min(n_samples, int(1.2 * sr))
    fo = min(n_samples, int(2.2 * sr))
    audio[:fi] *= np.linspace(0, 1, fi)
    audio[-fo:] *= np.linspace(1, 0, fo)

    pcm = np.clip(audio * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


async def main() -> int:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    if not FONT_BOLD.exists() or not FONT_REG.exists():
        print("ERROR: Open-source Noto Sans CJK fonts missing!", file=sys.stderr)
        return 1

    fonts = {
        "gb": load_font(FONT_BOLD, 24),
        "badge": load_font(FONT_BOLD, 30),
        "title": load_font(FONT_BOLD, 56),
        "sub": load_font(FONT_REG, 32),
        "tag": load_font(FONT_BOLD, 28),
        "caption": load_font(FONT_BOLD, 38),
        "tiny": load_font(FONT_REG, 22),
        "cta_hint": load_font(FONT_REG, 32),
        "cta_repo": load_font(FONT_BOLD, 58),
        "bullet": load_font(FONT_BOLD, 30),
    }

    print("[1/4] Synthesizing edge-tts narration clips...")
    durations: List[float] = []
    audio_files: List[pathlib.Path] = []
    for sc in SCENES:
        mp3 = AUDIO_DIR / f"s{sc.idx:02d}.mp3"
        await synth_voice(sc, mp3)
        dur = probe_duration(mp3) + 0.45  # comfortable breathing tail
        durations.append(dur)
        audio_files.append(mp3)
        print(f"  Scene {sc.idx:02d}: {dur:.2f}s | {sc.title}")

    total_sec = sum(durations)
    print(f"  => Total target duration: {total_sec:.2f}s")

    print("[2/4] Rendering static high-res frames...")
    frame_paths: List[pathlib.Path] = []
    for sc in SCENES:
        im = build_base_frame(sc, fonts)
        fp = BUILD_DIR / f"scene_{sc.idx:02d}.png"
        im.save(fp, "PNG")
        frame_paths.append(fp)

    print("[3/4] Generating original soft chord BGM and encoding per-scene MP4 segments...")
    bgm_wav = AUDIO_DIR / "bgm.wav"
    generate_soft_bgm(total_sec, bgm_wav)

    seg_files: List[pathlib.Path] = []
    t_acc = 0.0
    for sc, fp, mp3, dur in zip(SCENES, frame_paths, audio_files, durations):
        seg = BUILD_DIR / f"seg_{sc.idx:02d}.mp4"
        t_start = t_acc
        t_acc += dur
        # Animated top progress bar overlay via ffmpeg drawbox + subtle fade in/out
        bar_expr = f"max(10, min({W}, {W}*({t_start:.3f}+t)/{total_sec:.3f}))"
        vf = (
            f"fps={FPS},format=yuv420p,"
            f"drawbox=x=0:y=0:w={W}:h=12:color=#CBD5E1@0.6:t=fill,"
            f"drawbox=x=0:y=0:w='{bar_expr}':h=12:color=#2563EB:t=fill,"
            f"fade=t=in:st=0:d=0.22,fade=t=out:st={max(0.1, dur-0.22):.3f}:d=0.22"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(fp),
            "-i", str(mp3),
            "-filter_complex",
            f"[0:v]{vf}[v];[1:a]aresample=48000,apad=whole_dur={dur:.3f}[a]",
            "-map", "[v]", "-map", "[a]",
            "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            str(seg),
        ]
        subprocess.run(cmd, check=True)
        seg_files.append(seg)

    print("[4/4] Concatenating segments and mixing original soft BGM...")
    concat_txt = BUILD_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
    merged = BUILD_DIR / "merged_no_bgm.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c", "copy", str(merged),
        ],
        check=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(merged), "-i", str(bgm_wav),
            "-filter_complex",
            "[1:a]aresample=48000,volume=0.24[bgm];[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        check=True,
    )

    info = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height,codec_name",
            "-of", "json", str(OUT_MP4),
        ],
        text=True,
    )
    parsed = json.loads(info)
    print("\nDONE! Output:", OUT_MP4)
    print(f"  Size: {OUT_MP4.stat().st_size:,} bytes | Duration: {float(parsed['format']['duration']):.2f}s")
    for st in parsed["streams"]:
        print("  Stream:", st.get("codec_type"), st.get("codec_name"), st.get("width"), st.get("height"))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
