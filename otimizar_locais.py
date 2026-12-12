#!/usr/bin/env python3
"""Padroniza anuncio.json, fotos 1:1 e video.mp4 localmente conforme SHOPEE_RULES.md."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from gerar_video import collect_folder_data, generate_video
from preparar_midia import preparar_pasta

PILOTOS = {
    "anuncios/2026-11-12/pikachu-round-6-squid-game-3d": {
        "titulo": "Boneco Pikachu Round 6 Colecionável Máscara Triângulo 12cm Decoração Geek",
    },
    "anuncios/2026-11-12/dummy-13-articulado-classico-3d": {
        "titulo": "Dummy 13 Boneco Articulado Action Figure 13,5cm Kit Mãos Extras Montado",
    },
    "anuncios/2026-11-12/goku-kamehameha-dragon-ball-3d": {
        "titulo": "Action Figure Goku Kamehameha Dragon Ball Estatueta 14,5cm Decoração Gamer",
    },
    "anuncios/2026-11-12/kit-2-dragao-bebe-articulado-3d": {
        "titulo": "Dragão Articulado Bebê Flexível Kit 2 Miniaturas Fidget Brinquedo Decoração",
    },
    "anuncios/2026-11-10/yotei-ghost-suporte-ps5": {
        "titulo": "Suporte Controle PS5 DualSense Máscara Yotei Ghost Apoio Mesa Setup Gamer",
    },
}


def corrigir_titulo_seo(titulo: str) -> str:
    t = titulo.strip()
    # Remove prefixos proibidos ou fracos no inicio
    t = re.sub(r"^(Impress[aã]o\s*3D|PLA|PETG|3D)\s*[-•:]?\s*", "", t, flags=re.IGNORECASE).strip()
    # Se iniciar com "Kit X Algo ..." ou "Kit Algo ...", reordena colocando o objeto nas primeiras 40 letras
    m = re.match(r"^(Kit(?:\s+\d+)?\s+)(.+)$", t, flags=re.IGNORECASE)
    if m:
        resto = m.group(2).strip()
        kit_tag = m.group(1).strip()
        if len(resto) > 10 and "kit" not in resto.lower():
            t = f"{resto} {kit_tag}"
    # Remove 'Impressão 3D' do meio se passar de 100 chars, mantendo no fim apenas se couber
    t = re.sub(r"\s{2,}", " ", t).strip()
    return t[:115]


def limpar_descricao(desc: str, titulo: str) -> str:
    d = desc.strip()
    if not d:
        return (
            f"✨ {titulo}\n\n"
            "Produzido em impressão 3D de alta precisão na Bambu Lab A1 em PLA biodegradável "
            "(Envio Rápido em até 2 dias úteis).\n\n"
            "ℹ️ OBSERVAÇÕES IMPORTANTES:\n"
            "• Por ser uma peça fabricada em impressão 3D, pode apresentar sutis linhas de camada características.\n"
            "• Não acompanha controles, celulares, plantas ou itens ilustrativos das fotos.\n"
            "• Cuidados PLA: não expor diretamente ao sol forte ou calor acima de 55 °C."
        )

    lines = d.splitlines()
    if lines and ("✨" in lines[0] or len(lines[0]) < 130):
        lines[0] = f"✨ {titulo}"
    d = "\n".join(lines)
    d = re.sub(
        r"PRAZO DE PRODU[ÇC][ÃA]O\s*\(SOB ENCOMENDA\)\s*:?\s*\n?[^\n]*",
        "ENVIO RÁPIDO (PRONTA ENTREGA):\nPostagem ágil em até 2 dias úteis após confirmação do pagamento, peça revisada e bem embalada.",
        d,
        flags=re.IGNORECASE,
    )
    d = re.sub(
        r"Produzido sob demanda em impress[aã]o 3D",
        "Produzido em impressão 3D (Envio Rápido em até 2 dias úteis)",
        d,
        flags=re.IGNORECASE,
    )
    d = re.sub(
        r"sob demanda",
        "em pronta entrega",
        d,
        flags=re.IGNORECASE,
    )
    d = re.sub(
        r"consulte(?:\s+disponibilidade)?\s+no\s+chat(?:\s+ap[oó]s\s+a\s+compra)?",
        "selecionar diretamente nas variações do anúncio",
        d,
        flags=re.IGNORECASE,
    )
    if "linhas de camada" not in d.lower() and "linhas características" not in d.lower():
        d += (
            "\n\nℹ️ OBSERVAÇÃO:\n"
            "• Por ser uma peça produzida por impressão 3D, pode apresentar sutis linhas de camada "
            "características do processo."
        )
    return d


def processar_pasta(pasta: Path, titulo_forcado: str | None = None, forcar_video: bool = True) -> dict:
    jpath = pasta / "anuncio.json"
    data = json.loads(jpath.read_text(encoding="utf-8"))
    sh = data.get("shopee")
    if isinstance(sh, dict):
        titulo_orig = sh.get("titulo") or data.get("titulo") or pasta.name
        titulo_novo = titulo_forcado or corrigir_titulo_seo(titulo_orig)
        sh["titulo"] = titulo_novo
        sh["descricao"] = limpar_descricao(sh.get("descricao", ""), titulo_novo)
        sh["sob_encomenda"] = False
        sh["dias_preparo_envio"] = 2
        if not sh.get("variacoes_cor"):
            sh["variacoes_cor"] = ["Preto Fosco", "Branco", "Cinza"]
    else:
        titulo_orig = data.get("titulo") or pasta.name
        titulo_novo = titulo_forcado or corrigir_titulo_seo(titulo_orig)
        data["titulo"] = titulo_novo
        data["descricao"] = limpar_descricao(data.get("descricao", ""), titulo_novo)
        data["dias_preparo_envio"] = 2
        if not data.get("variacoes_cor"):
            data["variacoes_cor"] = ["Preto Fosco", "Branco", "Cinza"]

    data["sob_encomenda"] = False

    # 1. Prepara 5+ imagens 1:1 1080x1080 sem bordas brancas
    imgs = preparar_pasta(pasta, min_fotos=5, max_fotos=8)
    img_names = [p.name for p in imgs]
    if isinstance(sh, dict):
        sh["imagens_shopee"] = img_names
    else:
        data["imagens_shopee"] = img_names

    jpath.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Gera video.mp4 atualizado com badge PRONTA ENTREGA
    video_path = pasta / "video.mp4"
    if forcar_video or not video_path.exists():
        v_imgs, v_title, v_sub = collect_folder_data(pasta)
        generate_video(
            v_imgs,
            video_path,
            v_title,
            v_sub,
            badge="IMPRESSAO 3D PREMIUM • PRONTA ENTREGA",
        )

    return {
        "pasta": str(pasta).replace("\\", "/"),
        "titulo": titulo_novo,
        "fotos": len(img_names),
        "video_mb": round(video_path.stat().st_size / (1024 * 1024), 2) if video_path.exists() else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilotos", action="store_true")
    parser.add_argument("--todos", action="store_true")
    args = parser.parse_args()

    resultados = []
    if args.pilotos:
        for rel, cfg in PILOTOS.items():
            resultados.append(processar_pasta(Path(rel), titulo_forcado=cfg["titulo"], forcar_video=True))
    elif args.todos:
        for jpath in sorted(Path("anuncios").glob("*/*/anuncio.json")):
            rel = str(jpath.parent).replace("\\", "/")
            cfg = PILOTOS.get(rel)
            resultados.append(
                processar_pasta(
                    jpath.parent,
                    titulo_forcado=cfg["titulo"] if cfg else None,
                    forcar_video=True,
                )
            )
    else:
        raise SystemExit("Informe --pilotos ou --todos")

    print(json.dumps({"processados": len(resultados), "itens": resultados}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
