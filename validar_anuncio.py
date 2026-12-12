#!/usr/bin/env python3
"""Audita pastas de anuncios contra as regras de SHOPEE_RULES.md."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from PIL import Image

PREFIXOS_PROIBIDOS = ("impress", "pla ", "petg ", "3d ", "kit ", "sku ")


def _extract_fields(data: dict) -> dict:
    shopee = data.get("shopee", {})
    titulo = shopee.get("titulo") or data.get("titulo") or ""
    descricao = shopee.get("descricao") or data.get("descricao") or ""
    sob_encomenda = data.get("sob_encomenda")
    if sob_encomenda is None:
        sob_encomenda = shopee.get("sob_encomenda", False)
    dias_envio = shopee.get("dias_preparo_envio") or data.get("dias_preparo_envio") or 2
    variacoes = shopee.get("variacoes_cor") or data.get("variacoes_cor") or []
    return {
        "titulo": titulo,
        "descricao": descricao,
        "sob_encomenda": bool(sob_encomenda),
        "dias_envio": int(dias_envio),
        "variacoes": variacoes,
    }


def validar_pasta(pasta: Path) -> dict:
    anuncio_path = pasta / "anuncio.json"
    erros: list[str] = []
    avisos: list[str] = []

    if not anuncio_path.exists():
        return {"pasta": str(pasta), "ok": False, "erros": ["anuncio.json ausente"], "avisos": []}

    data = json.loads(anuncio_path.read_text(encoding="utf-8"))
    f = _extract_fields(data)

    titulo_lower = f["titulo"].strip().lower()
    if len(f["titulo"].strip()) < 30:
        erros.append("titulo muito curto (< 30 chars)")
    if any(titulo_lower.startswith(p) for p in PREFIXOS_PROIBIDOS):
        erros.append(f"titulo inicia com prefixo proibido: '{f['titulo'][:25]}'")

    if f["sob_encomenda"]:
        erros.append("sob_encomenda=True (deve ser False)")
    if f["dias_envio"] > 2:
        erros.append(f"dias_preparo_envio={f['dias_envio']} (> 2 dias)")

    desc_lower = f["descricao"].lower()
    if "consulte no chat" in desc_lower:
        erros.append("descricao contem 'consulte no chat'")
    if "sob encomenda" in desc_lower or "sob demanda" in desc_lower:
        avisos.append("descricao menciona 'sob encomenda/sob demanda'")

    ready_imgs = sorted(pasta.glob("shopee_ready_*.jpg"))
    fallback_imgs = sorted(
        list(pasta.glob("editada_*.jpg")) + list(pasta.glob("shopee_[0-9][0-9].jpg"))
    )
    imgs_check = ready_imgs if ready_imgs else fallback_imgs
    if len(imgs_check) < 5:
        erros.append(f"apenas {len(imgs_check)} imagens prontas (minimo 5)")
    else:
        for p in imgs_check:
            with Image.open(p) as im:
                w, h = im.size
                if w < 800 or h < 800 or abs(w - h) > 20:
                    erros.append(f"imagem {p.name} fora do padrao 1:1 >=800px ({w}x{h})")

    video = pasta / "video.mp4"
    if not video.exists() or video.stat().st_size < 10_000:
        erros.append("video.mp4 ausente ou invalido")

    if not f["variacoes"]:
        avisos.append("sem variacoes de cor no anuncio.json")

    return {
        "pasta": str(pasta),
        "ok": len(erros) == 0,
        "erros": erros,
        "avisos": avisos,
        "fotos_prontas": len(imgs_check),
        "tem_video": video.exists(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Valida anuncios contra SHOPEE_RULES.md")
    parser.add_argument("--pasta", type=str, help="Pasta especifica para validar")
    parser.add_argument("--todas", action="store_true", help="Valida todas as pastas em anuncios/*/*")
    args = parser.parse_args()

    alvos: list[Path] = []
    if args.pasta:
        alvos = [Path(args.pasta)]
    elif args.todas:
        alvos = sorted(p.parent for p in Path("anuncios").glob("*/*/anuncio.json"))
    else:
        raise SystemExit("Informe --pasta ou --todas")

    resultados = [validar_pasta(p) for p in alvos]
    ok_count = sum(1 for r in resultados if r["ok"])
    print(json.dumps({"total": len(resultados), "aprovados": ok_count, "resultados": resultados}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
