import argparse
import json
import math
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REGRAS_PATH = BASE_DIR / "regras.json"


def carregar_regras() -> dict:
    with open(REGRAS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def arredondar_90(valor: float) -> float:
    inteiro = math.ceil(valor)
    candidato = inteiro - 0.10
    if candidato < valor:
        candidato = inteiro + 0.90
    return round(candidato, 2)


def calcular(peso_g: float, tempo_horas: float, preco_mercado_brl: float | None = None) -> dict:
    regras = carregar_regras()
    custo_g = regras["custo_filamento_por_kg_brl"] / 1000.0
    custo_filamento = peso_g * custo_g
    custo_energia = tempo_horas * regras["custo_energia_desgaste_por_hora_brl"]
    custo_embalagem = regras["custo_embalagem_brl"]
    custo_producao = custo_filamento + custo_energia + custo_embalagem

    comissao = regras["shopee"]["comissao_padrao_pct"] / 100.0
    taxa_fixa = regras["shopee"]["taxa_fixa_por_item_brl"]
    margem_min = regras["precificacao"]["margem_liquida_minima_pct"] / 100.0
    margem_alvo = regras["precificacao"]["margem_liquida_alvo_pct"] / 100.0
    preco_minimo_global = regras["precificacao"]["preco_minimo_venda_brl"]

    # P * (1 - comissao - margem) = taxa_fixa + custo_producao
    denom_min = 1.0 - comissao - margem_min
    denom_alvo = 1.0 - comissao - margem_alvo
    if denom_min <= 0 or denom_alvo <= 0:
        raise ValueError("Soma de comissao + margem alvo deve ser menor que 100%.")

    preco_min_viavel = (taxa_fixa + custo_producao) / denom_min
    preco_alvo = (taxa_fixa + custo_producao) / denom_alvo

    if regras["precificacao"].get("arredondar_para_90", True):
        preco_min_viavel = arredondar_90(max(preco_min_viavel, preco_minimo_global))
        preco_alvo = arredondar_90(max(preco_alvo, preco_minimo_global))

    preco_final = preco_alvo
    if preco_mercado_brl is not None:
        # Se houver preco de mercado informado, tenta manter o maior possivel ate o teto de mercado
        if preco_mercado_brl >= preco_alvo:
            preco_final = arredondar_90(preco_mercado_brl) if regras["precificacao"].get("arredondar_para_90", True) else round(preco_mercado_brl, 2)
        elif preco_mercado_brl >= preco_min_viavel:
            preco_final = arredondar_90(preco_mercado_brl) if regras["precificacao"].get("arredondar_para_90", True) else round(preco_mercado_brl, 2)

    taxa_shopee = preco_final * comissao + taxa_fixa
    liquido_recebido = preco_final - taxa_shopee
    lucro_liquido = liquido_recebido - custo_producao
    margem_liquida_pct = (lucro_liquido / preco_final) * 100.0 if preco_final > 0 else 0.0
    roi_sobre_custo_pct = (lucro_liquido / custo_producao) * 100.0 if custo_producao > 0 else 0.0

    viavel = (
        margem_liquida_pct >= regras["precificacao"]["margem_liquida_minima_pct"]
        and preco_final >= preco_minimo_global
        and (preco_mercado_brl is None or preco_mercado_brl >= preco_min_viavel)
    )

    motivo_descarte = None
    if not viavel:
        margem_min_cfg = regras["precificacao"]["margem_liquida_minima_pct"]
        if preco_mercado_brl is not None and preco_mercado_brl < preco_min_viavel:
            motivo_descarte = (
                f"Preco de mercado (R$ {preco_mercado_brl:.2f}) abaixo do minimo "
                f"para {margem_min_cfg:.0f}% de margem (R$ {preco_min_viavel:.2f})."
            )
        else:
            motivo_descarte = (
                f"Margem liquida ({margem_liquida_pct:.1f}%) ou preco abaixo do minimo configurado."
            )

    desconto_ancorado_pct = float(regras["precificacao"].get("desconto_ancorado_pct", 30.0))
    fator_ancora = max(0.2, 1.0 - (desconto_ancorado_pct / 100.0))
    preco_cheio_ancorado = arredondar_90(preco_final / fator_ancora) if regras["precificacao"].get("arredondar_para_90", True) else round(preco_final / fator_ancora, 2)
    desconto_real_pct = round((1.0 - (preco_final / preco_cheio_ancorado)) * 100.0, 1) if preco_cheio_ancorado > 0 else 0.0

    return {
        "viavel": viavel,
        "motivo_descarte": motivo_descarte,
        "peso_g": round(peso_g, 2),
        "tempo_horas": round(tempo_horas, 2),
        "custos_brl": {
            "filamento": round(custo_filamento, 2),
            "energia_desgaste": round(custo_energia, 2),
            "embalagem": round(custo_embalagem, 2),
            "total_producao": round(custo_producao, 2),
        },
        "shopee_brl": {
            "preco_minimo_viavel": round(preco_min_viavel, 2),
            "preco_alvo": round(preco_alvo, 2),
            "preco_sugerido": round(preco_final, 2),
            "preco_cheio_ancorado": round(preco_cheio_ancorado, 2),
            "desconto_ancorado_pct": desconto_real_pct,
            "taxas_estimadas": round(taxa_shopee, 2),
            "liquido_recebido": round(liquido_recebido, 2),
        },
        "lucro_brl": round(lucro_liquido, 2),
        "margem_liquida_sobre_venda_pct": round(margem_liquida_pct, 2),
        "lucro_sobre_custo_pct": round(roi_sobre_custo_pct, 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Calcula precificacao Shopee para impressao 3D.")
    parser.add_argument("--peso-g", type=float, required=True, help="Peso em gramas (ex: 85)")
    parser.add_argument("--tempo-h", type=float, required=True, help="Tempo de impressao em horas (ex: 2.5)")
    parser.add_argument("--preco-mercado", type=float, default=None, help="Preco de referencia na Shopee (opcional)")
    args = parser.parse_args()

    resultado = calcular(args.peso_g, args.tempo_h, args.preco_mercado)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
