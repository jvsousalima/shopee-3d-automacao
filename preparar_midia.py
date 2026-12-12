#!/usr/bin/env python3
"""Prepara fotos 1:1 (1080x1080 sem bordas brancas) e video.mp4 pronto para Shopee."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

SIZE = 1080


def _collect_sources(pasta: Path) -> list[Path]:
    """Coleta imagens de origem em ordem de prioridade, ignorando shopee_ready_*."""
    patterns = (
        "editada_*.jpg",
        "editada_*.jpeg",
        "editada_*.png",
        "shopee_[0-9][0-9].jpg",
        "shopee_[0-9][0-9].jpeg",
        "shopee_[0-9][0-9].png",
        "original_*.webp",
        "original_*.jpg",
        "original_*.jpeg",
        "original_*.png",
    )
    seen_hashes: set[str] = set()
    sources: list[Path] = []
    for pat in patterns:
        for p in sorted(pasta.glob(pat)):
            if p.name.startswith("shopee_ready_"):
                continue
            try:
                digest = hashlib.md5(p.read_bytes()).hexdigest()
            except OSError:
                continue
            if digest in seen_hashes:
                continue
            seen_hashes.add(digest)
            sources.append(p)
    return sources


def _trim_solid_borders(im: Image.Image) -> Image.Image:
    """Remove faixas laterais/superiores solidas (ex: bordas brancas #FFF ou pretas #000)."""
    arr = np.asarray(im, dtype=np.uint8)
    h, w, _ = arr.shape
    if h < 40 or w < 40:
        return im

    def is_border_col(col: np.ndarray) -> bool:
        mean_val = col.mean()
        std_val = col.std()
        return std_val < 7.0 and (mean_val > 243.0 or mean_val < 12.0)

    left, right = 0, w - 1
    while left < w * 0.35 and is_border_col(arr[:, left, :]):
        left += 1
    while right > w * 0.65 and is_border_col(arr[:, right, :]):
        right -= 1

    top, bottom = 0, h - 1
    while top < h * 0.35 and is_border_col(arr[top, :, :]):
        top += 1
    while bottom > h * 0.65 and is_border_col(arr[bottom, :, :]):
        bottom -= 1

    if (right - left + 1) >= w * 0.45 and (bottom - top + 1) >= h * 0.45:
        if left > 0 or top > 0 or right < w - 1 or bottom < h - 1:
            return im.crop((left, top, right + 1, bottom + 1))
    return im


def _to_square_1080(im: Image.Image, zoom_detail: bool = False) -> Image.Image:
    """Converte imagem para 1080x1080 nitida sem bordas brancas solidas."""
    im = _trim_solid_borders(ImageOps.exif_transpose(im).convert("RGB"))
    w, h = im.size
    ratio = w / max(1, h)

    if zoom_detail:
        # Recorte de detalhe central (~68% do menor lado) para segunda vista sem duplicar
        side = int(min(w, h) * 0.68)
        left = (w - side) // 2
        top = (h - side) // 2
        crop = im.crop((left, top, left + side, top + side))
        out = crop.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    elif 0.72 <= ratio <= 1.39:
        # 4:3, 5:4 ou quase quadrada: fill crop direto 1:1 edge-to-edge (zero bordas)
        out = ImageOps.fit(im, (SIZE, SIZE), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    else:
        # Muito retangular (ex: 9:16 ou 16:9): fundo desfocado suave encostando nas 2 bordas maiores
        bg = ImageOps.fit(im, (SIZE, SIZE), method=Image.Resampling.LANCZOS).filter(
            ImageFilter.GaussianBlur(radius=30)
        )
        bg_arr = np.asarray(bg, dtype=np.float32) * 0.85 + 255.0 * 0.12
        canvas = Image.fromarray(np.clip(bg_arr, 0, 255).astype(np.uint8))

        scale = min(SIZE / w, SIZE / h)
        fg_w = max(1, int(w * scale))
        fg_h = max(1, int(h * scale))
        fg = im.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
        canvas.paste(fg, ((SIZE - fg_w) // 2, (SIZE - fg_h) // 2))
        out = canvas

    # Nitidez sutil e contraste equilibrado para evitar aviso de imagem embacada
    out = out.filter(ImageFilter.UnsharpMask(radius=1.1, percent=85, threshold=3))
    out = ImageEnhance.Contrast(out).enhance(1.04)
    return out


def preparar_pasta(pasta: Path, min_fotos: int = 5, max_fotos: int = 8) -> list[Path]:
    sources = _collect_sources(pasta)
    if not sources:
        raise ValueError(f"Nenhuma imagem de origem encontrada em {pasta}")

    # Remove arquivos antigos shopee_ready_*
    for old in pasta.glob("shopee_ready_*.jpg"):
        old.unlink()

    geradas: list[Path] = []
    # Primeiro gera 1 versao quadrada para cada imagem unica (ate max_fotos)
    for idx, src in enumerate(sources[:max_fotos], start=1):
        out_path = pasta / f"shopee_ready_{idx:02d}.jpg"
        with Image.open(src) as im:
            sq = _to_square_1080(im, zoom_detail=False)
            sq.save(out_path, format="JPEG", quality=93, optimize=True)
        geradas.append(out_path)

    # Se ainda tiver menos que min_fotos, gera recortes de detalhe das primeiras fontes
    src_idx = 0
    while len(geradas) < min_fotos and src_idx < len(sources):
        next_idx = len(geradas) + 1
        out_path = pasta / f"shopee_ready_{next_idx:02d}.jpg"
        with Image.open(sources[src_idx]) as im:
            sq = _to_square_1080(im, zoom_detail=True)
            sq.save(out_path, format="JPEG", quality=93, optimize=True)
        geradas.append(out_path)
        src_idx += 1

    # Caso extremo de 1 imagem unica, cria angulo levemente reescalado se ainda faltar
    while len(geradas) < min_fotos:
        next_idx = len(geradas) + 1
        out_path = pasta / f"shopee_ready_{next_idx:02d}.jpg"
        with Image.open(sources[0]) as im:
            w, h = im.size
            side = int(min(w, h) * 0.56)
            left = (w - side) // 2
            top = (h - side) // 2
            sq = im.convert("RGB").crop((left, top, left + side, top + side)).resize(
                (SIZE, SIZE), Image.Resampling.LANCZOS
            )
            sq = sq.filter(ImageFilter.UnsharpMask(radius=1.1, percent=90, threshold=3))
            sq.save(out_path, format="JPEG", quality=93, optimize=True)
        geradas.append(out_path)

    return geradas


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepara imagens 1:1 1080x1080 sem bordas brancas para Shopee.")
    parser.add_argument("--pasta", type=str, required=True, help="Pasta do anuncio")
    parser.add_argument("--min-fotos", type=int, default=5)
    parser.add_argument("--max-fotos", type=int, default=8)
    args = parser.parse_args()

    pasta = Path(args.pasta)
    geradas = preparar_pasta(pasta, min_fotos=args.min_fotos, max_fotos=args.max_fotos)
    print(json.dumps({"pasta": str(pasta), "imagens_ready": [p.name for p in geradas]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
