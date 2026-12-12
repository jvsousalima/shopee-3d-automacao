#!/usr/bin/env python3
"""Gera video MP4 (1080x1080, 12-15s, <30MB) para anuncios Shopee a partir das imagens do produto."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIZE = 1080
FPS = 24
SECONDS_PER_SLIDE = 3.0
FADE_SECONDS = 0.35

FONT_BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
]
FONT_REG_CANDIDATES = [
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\calibri.ttf",
]


def _load_font(candidates: Iterable[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(text: str, font: ImageFont.ImageFont, max_width: int, draw: ImageDraw.ImageDraw, max_lines: int = 2) -> list[str]:
    words = text.strip().split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
            if len(lines) >= max_lines - 1:
                break
    # Append remaining words if we hit max_lines - 1
    used_words = sum(len(l.split()) for l in lines)
    rem = " ".join(words[used_words:])
    if rem:
        while True:
            bbox = draw.textbbox((0, 0), rem, font=font)
            if bbox[2] - bbox[0] <= max_width or len(rem) <= 4:
                break
            rem = rem[:-4].rstrip() + "..."
        lines.append(rem)
    return lines[:max_lines]


def _prepare_base_canvas(img_path: Path) -> Image.Image:
    """Loads image and produces a clean 1200x1200 master canvas for Ken Burns zoom."""
    master_size = int(SIZE * 1.12)
    with Image.open(img_path) as raw:
        im = raw.convert("RGB")

    # Blurred background fill
    bg = im.resize((master_size, master_size), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(radius=28))
    # Darken background slightly so foreground pops
    bg_arr = (np.asarray(bg, dtype=np.float32) * 0.55).astype(np.uint8)
    canvas = Image.fromarray(bg_arr)

    # Fit foreground inside master_size with aspect ratio preserved
    scale = min(master_size / im.width, master_size / im.height)
    fg_w = max(1, int(im.width * scale))
    fg_h = max(1, int(im.height * scale))
    fg = im.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
    offset_x = (master_size - fg_w) // 2
    offset_y = (master_size - fg_h) // 2
    canvas.paste(fg, (offset_x, offset_y))
    return canvas


def _build_overlay(
    title: str,
    subtitle: str,
    badge_text: str,
    cta_text: str | None = None,
) -> Image.Image:
    """Builds a transparent RGBA overlay with top Shopee badge and bottom info bar."""
    overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top pill badge
    font_badge = _load_font(FONT_BOLD_CANDIDATES, 28)
    badge_bbox = draw.textbbox((0, 0), badge_text, font=font_badge)
    bw = (badge_bbox[2] - badge_bbox[0]) + 48
    bh = 56
    bx = 36
    by = 32
    draw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=28, fill=(238, 77, 45, 235))
    draw.text((bx + 24, by + 11), badge_text, font=font_badge, fill=(255, 255, 255, 255))

    # Bottom gradient bar (y = 760 .. 1080)
    bar_top = 770
    grad = np.zeros((SIZE - bar_top, SIZE, 4), dtype=np.uint8)
    alphas = np.linspace(0, 225, SIZE - bar_top, dtype=np.uint8)
    grad[:, :, 0] = 12
    grad[:, :, 1] = 14
    grad[:, :, 2] = 20
    grad[:, :, 3] = alphas[:, None]
    grad_img = Image.fromarray(grad, mode="RGBA")
    overlay.alpha_composite(grad_img, (0, bar_top))

    # Re-create draw after alpha_composite
    draw = ImageDraw.Draw(overlay)
    font_title = _load_font(FONT_BOLD_CANDIDATES, 40)
    font_sub = _load_font(FONT_REG_CANDIDATES, 28)
    lines = _wrap_text(title, font_title, SIZE - 80, draw, max_lines=2)

    y_cursor = 875 if len(lines) == 2 else 920
    for line in lines:
        draw.text((40, y_cursor), line, font=font_title, fill=(255, 255, 255, 255))
        y_cursor += 50

    if subtitle:
        sub_lines = _wrap_text(subtitle, font_sub, SIZE - 80, draw, max_lines=1)
        if sub_lines:
            draw.text((40, y_cursor + 6), sub_lines[0], font=font_sub, fill=(255, 210, 120, 255))

    if cta_text:
        font_cta = _load_font(FONT_BOLD_CANDIDATES, 32)
        cbbox = draw.textbbox((0, 0), cta_text, font=font_cta)
        cw = (cbbox[2] - cbbox[0]) + 56
        ch = 62
        cx = (SIZE - cw) // 2
        cy = SIZE // 2 - ch // 2
        draw.rounded_rectangle((cx, cy, cx + cw, cy + ch), radius=31, fill=(238, 77, 45, 240))
        draw.text((cx + 28, cy + 12), cta_text, font=font_cta, fill=(255, 255, 255, 255))

    return overlay


def _render_slide_frame(master: Image.Image, progress: float, zoom_in: bool, overlay: Image.Image) -> np.ndarray:
    """Renders one 1080x1080 RGB numpy frame with smooth Ken Burns crop + RGBA overlay."""
    mw, mh = master.size
    min_crop = int(SIZE * 1.00)
    max_crop = mw
    t = progress if zoom_in else (1.0 - progress)
    # Smooth ease in-out
    t = t * t * (3.0 - 2.0 * t)
    crop_size = int(max_crop - (max_crop - min_crop) * t)
    left = (mw - crop_size) // 2
    top = (mh - crop_size) // 2
    cropped = master.crop((left, top, left + crop_size, top + crop_size)).resize((SIZE, SIZE), Image.Resampling.BILINEAR)
    composed = cropped.convert("RGBA")
    composed.alpha_composite(overlay)
    return np.asarray(composed.convert("RGB"), dtype=np.uint8)


def collect_folder_data(pasta: Path) -> tuple[list[Path], str, str]:
    anuncio_path = pasta / "anuncio.json"
    images: list[Path] = []
    title = pasta.name.replace("-", " ").title()
    subtitle = "Impressao 3D Alta Precisao • Envio Rapido"

    if anuncio_path.exists():
        data = json.loads(anuncio_path.read_text(encoding="utf-8"))
        shopee = data.get("shopee", {})
        impressao = data.get("impressao", {})
        title = shopee.get("titulo") or data.get("titulo") or title
        dim = impressao.get("dimensoes_aprox_peca_cm", "")
        cores = shopee.get("variacoes_cor", []) or data.get("variacoes_cor", [])
        parts = []
        if dim:
            parts.append(dim.split("(")[0].strip())
        if cores:
            parts.append(f"{len(cores)} cores")
        parts.append("PLA Biodegradavel • Envio Rapido")
        subtitle = " • ".join(p for p in parts if p)

        for name in shopee.get("imagens_shopee", []):
            p = pasta / name
            if p.exists() and p not in images:
                images.append(p)

    if len(images) < 5:
        for pattern in ("shopee_ready_*.jpg", "editada_*.jpg", "editada_*.png", "shopee_*.jpg", "original_*.jpg", "original_*.jpeg", "original_*.png", "original_*.webp"):
            for p in sorted(pasta.glob(pattern)):
                if p not in images:
                    images.append(p)
                if len(images) >= 5:
                    break
            if len(images) >= 5:
                break

    return images[:5], title, subtitle


def generate_video(
    image_paths: list[Path],
    out_path: Path,
    title: str,
    subtitle: str,
    badge: str = "IMPRESSAO 3D PREMIUM • PRONTA ENTREGA",
) -> Path:
    if not image_paths:
        raise ValueError("Nenhuma imagem encontrada para gerar o video.")

    # Ensure at least 4 slides so duration is >= 12s (Shopee min is 10s)
    slides = list(image_paths)
    while len(slides) < 4:
        slides.append(image_paths[len(slides) % len(image_paths)])
    slides = slides[:5]

    masters = [_prepare_base_canvas(p) for p in slides]
    frames_per_slide = int(round(SECONDS_PER_SLIDE * FPS))
    fade_frames = int(round(FADE_SECONDS * FPS))

    overlays = [
        _build_overlay(
            title=title,
            subtitle=subtitle,
            badge_text=badge,
            cta_text="ENVIO RAPIDO • GARANTA O SEU!" if i == len(slides) - 1 else None,
        )
        for i in range(len(slides))
    ]

    slide_frames: list[list[np.ndarray]] = []
    for idx, master in enumerate(masters):
        zoom_in = (idx % 2 == 0)
        ov = overlays[idx]
        frames = [
            _render_slide_frame(master, f / max(1, frames_per_slide - 1), zoom_in, ov)
            for f in range(frames_per_slide)
        ]
        slide_frames.append(frames)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    writer = imageio.get_writer(
        str(out_path),
        fps=FPS,
        codec="libx264",
        pixelformat="yuv420p",
        macro_block_size=8,
        ffmpeg_params=["-crf", "23", "-preset", "fast", "-movflags", "+faststart"],
    )
    try:
        for idx, frames in enumerate(slide_frames):
            start_idx = fade_frames if idx > 0 else 0
            end_idx = len(frames) - fade_frames if idx < len(slide_frames) - 1 else len(frames)
            for f in range(start_idx, end_idx):
                writer.append_data(frames[f])

            if idx < len(slide_frames) - 1:
                next_frames = slide_frames[idx + 1]
                for f in range(fade_frames):
                    alpha = (f + 1) / (fade_frames + 1)
                    a = frames[len(frames) - fade_frames + f].astype(np.float32)
                    b = next_frames[f].astype(np.float32)
                    blended = np.clip(a * (1.0 - alpha) + b * alpha, 0, 255).astype(np.uint8)
                    writer.append_data(blended)
    finally:
        writer.close()

    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera video MP4 Shopee para um anuncio.")
    parser.add_argument("--pasta", type=str, help="Pasta do anuncio (com anuncio.json e imagens)")
    parser.add_argument("--imagens", nargs="+", help="Lista explicita de imagens")
    parser.add_argument("--titulo", type=str, default=None, help="Titulo exibido no video")
    parser.add_argument("--subtitulo", type=str, default=None, help="Subtitulo exibido no video")
    parser.add_argument("--badge", type=str, default="IMPRESSAO 3D PREMIUM • PRONTA ENTREGA", help="Texto do selo superior")
    parser.add_argument("--saida", type=str, default=None, help="Caminho do MP4 de saida")
    args = parser.parse_args()

    if args.pasta:
        pasta = Path(args.pasta)
        imgs, auto_title, auto_sub = collect_folder_data(pasta)
        title = args.titulo or auto_title
        subtitle = args.subtitulo or auto_sub
        out_path = Path(args.saida) if args.saida else (pasta / "video.mp4")
    elif args.imagens:
        imgs = [Path(p) for p in args.imagens]
        title = args.titulo or "Produto Impressao 3D Premium"
        subtitle = args.subtitulo or "Alta Precisao • Pronta Entrega"
        out_path = Path(args.saida) if args.saida else (imgs[0].parent / "video.mp4")
    else:
        raise SystemExit("Informe --pasta ou --imagens.")

    result = generate_video(imgs, out_path, title, subtitle, badge=args.badge)
    size_mb = result.stat().st_size / (1024 * 1024)
    print(json.dumps({"video": str(result), "tamanho_mb": round(size_mb, 2)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
