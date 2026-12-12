import argparse
import csv
import glob
import json
import re
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape

BASE_DIR = Path(__file__).resolve().parent
HISTORICO_PATH = BASE_DIR / "historico.json"
CSV_PATH = BASE_DIR / "planilha_modelos.csv"
XLSX_PATH = BASE_DIR / "planilha_modelos.xlsx"

COLUNAS = [
    "Data",
    "Status",
    "Site_Fonte",
    "Titulo_Original",
    "Titulo_Shopee",
    "Link_Modelo",
    "Peso_g",
    "Tempo_Impressao_h",
    "Dimensoes",
    "Custo_Filamento_BRL",
    "Custo_Total_BRL",
    "Preco_Shopee_BRL",
    "Lucro_Liquido_BRL",
    "Margem_Liquida_Pct",
    "ID_Shopee",
    "Pasta_Anuncio",
    "Anotacoes",
]

COLUNAS_NUMERICAS = {
    "Peso_g",
    "Tempo_Impressao_h",
    "Custo_Filamento_BRL",
    "Custo_Total_BRL",
    "Preco_Shopee_BRL",
    "Lucro_Liquido_BRL",
    "Margem_Liquida_Pct",
}


def detectar_site(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "makerworld" in host:
        return "MakerWorld"
    if "crealitycloud" in host:
        return "CrealityCloud"
    if "nexprint" in host:
        return "Nexprint"
    if "printables" in host:
        return "Printables"
    if "thingiverse" in host:
        return "Thingiverse"
    if "cults3d" in host:
        return "Cults3D"
    if "thangs" in host:
        return "Thangs"
    return host or "Desconhecido"


def formatar_dimensoes(impressao: dict) -> str:
    if not impressao:
        return ""
    if "dimensoes_peca_mm" in impressao and isinstance(impressao["dimensoes_peca_mm"], dict):
        d = impressao["dimensoes_peca_mm"]
        l = d.get("largura", "")
        p = d.get("profundidade", "")
        a = d.get("altura", "")
        return f"{l} x {p} x {a} mm"
    for k, v in impressao.items():
        if "dimens" in k.lower() and isinstance(v, str):
            return v
    return ""


def extrair_metricas_texto(texto: str) -> dict:
    extra = {}
    if not texto:
        return extra
    m_peso = re.search(r"(\d+(?:[.,]\d+)?)\s*g\b", texto, re.IGNORECASE)
    if m_peso:
        extra["Peso_g"] = m_peso.group(1).replace(",", ".")
    m_tempo = re.search(r"(\d+(?:[.,]\d+)?)\s*h\b", texto, re.IGNORECASE)
    if m_tempo:
        extra["Tempo_Impressao_h"] = m_tempo.group(1).replace(",", ".")
    m_id = re.search(r"Shopee\s*ID\s*(\d+)", texto, re.IGNORECASE)
    if m_id:
        extra["ID_Shopee"] = m_id.group(1)
    m_preco = re.search(r"R\$\s*(\d+(?:[.,]\d{2})?)", texto)
    if m_preco:
        extra["Preco_Shopee_BRL"] = m_preco.group(1).replace(",", ".")
    m_margem = re.search(r"margem\s*(\d+(?:[.,]\d+)?)\s*%", texto, re.IGNORECASE)
    if m_margem:
        extra["Margem_Liquida_Pct"] = m_margem.group(1).replace(",", ".")
    return extra


def carregar_csv_existente() -> dict[str, dict]:
    registros: dict[str, dict] = {}
    if not CSV_PATH.exists():
        return registros
    with open(CSV_PATH, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            url = (row.get("Link_Modelo") or "").strip().rstrip("/")
            if url:
                registros[url] = {c: (row.get(c) or "").strip() for c in COLUNAS}
    return registros


def carregar_anuncios() -> dict[str, dict]:
    por_url: dict[str, dict] = {}
    for path_str in sorted(glob.glob(str(BASE_DIR / "anuncios" / "*" / "*" / "anuncio.json"))):
        path = Path(path_str)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        src_key = next((k for k in data if k.startswith("fonte")), None)
        src = data.get(src_key, {}) if src_key else {}
        url = (src.get("url") or "").strip().rstrip("/")
        if not url:
            continue
        imp = data.get("impressao", {})
        sh = data.get("shopee", {})
        prec = data.get("precificacao", {})
        custos = prec.get("custos_brl", {})
        sh_brl = prec.get("shopee_brl", {})
        rel_folder = str(path.parent.relative_to(BASE_DIR)).replace("\\", "/")
        por_url[url] = {
            "Data": data.get("data_criacao", ""),
            "Site_Fonte": detectar_site(url),
            "Titulo_Original": src.get("titulo_original", ""),
            "Titulo_Shopee": sh.get("titulo", ""),
            "Link_Modelo": url,
            "Peso_g": str(imp.get("peso_peca_g", "") or prec.get("peso_g", "")),
            "Tempo_Impressao_h": str(imp.get("tempo_impressao_h", "") or prec.get("tempo_horas", "")),
            "Dimensoes": formatar_dimensoes(imp),
            "Custo_Filamento_BRL": str(custos.get("filamento", "")),
            "Custo_Total_BRL": str(custos.get("total_producao", "")),
            "Preco_Shopee_BRL": str(sh_brl.get("preco_sugerido", "")),
            "Lucro_Liquido_BRL": str(prec.get("lucro_brl", "")),
            "Margem_Liquida_Pct": str(prec.get("margem_liquida_sobre_venda_pct", "")),
            "Pasta_Anuncio": rel_folder,
        }
    return por_url


def salvar_csv(linhas: list[dict]) -> None:
    with open(CSV_PATH, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUNAS, delimiter=";")
        writer.writeheader()
        for row in linhas:
            writer.writerow({c: row.get(c, "") for c in COLUNAS})


def _col_letra(idx: int) -> str:
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def salvar_xlsx(linhas: list[dict]) -> None:
    # Larguras estimadas por coluna
    larguras = [12, 12, 14, 34, 46, 52, 10, 12, 28, 14, 14, 14, 14, 14, 16, 36, 55]

    rows_xml = []
    # Cabecalho (linha 1, style=1)
    header_cells = []
    for col_idx, col_name in enumerate(COLUNAS, start=1):
        ref = f"{_col_letra(col_idx)}1"
        header_cells.append(f'<c r="{ref}" s="1" t="inlineStr"><is><t>{escape(col_name)}</t></is></c>')
    rows_xml.append(f'<row r="1" ht="24" customHeight="1">{"".join(header_cells)}</row>')

    for r_idx, row in enumerate(linhas, start=2):
        cells = []
        status = (row.get("Status") or "").lower()
        row_style = 2 if status == "publicado" else (3 if status == "descartado" else 0)
        for col_idx, col_name in enumerate(COLUNAS, start=1):
            ref = f"{_col_letra(col_idx)}{r_idx}"
            val = str(row.get(col_name, "") or "").strip()
            if not val:
                cells.append(f'<c r="{ref}" s="{row_style}"/>')
                continue
            if col_name in COLUNAS_NUMERICAS:
                try:
                    num = float(val.replace(",", "."))
                    num_style = 4 if status == "publicado" else (5 if status == "descartado" else 6)
                    cells.append(f'<c r="{ref}" s="{num_style}" t="n"><v>{num}</v></c>')
                    continue
                except ValueError:
                    pass
            cells.append(
                f'<c r="{ref}" s="{row_style}" t="inlineStr"><is><t xml:space="preserve">{escape(val)}</t></is></c>'
            )
        rows_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    last_col = _col_letra(len(COLUNAS))
    last_row = max(len(linhas) + 1, 1)
    cols_xml = "".join(
        f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(larguras, start=1)
    )

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView tabSelected="1" workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        '<sheetFormatPr defaultRowHeight="18"/>'
        f"<cols>{cols_xml}</cols>"
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        f'<autoFilter ref="A1:{last_col}{last_row}"/>'
        "</worksheet>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.00"/></numFmts>'
        '<fonts count="2">'
        '<font><sz val="10"/><name val="Calibri"/></font>'
        '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="5">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFEAF5EA"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFCECEC"/></patternFill></fill>'
        "</fills>"
        '<borders count="2">'
        '<border><left/><right/><top/><bottom/><diagonal/></border>'
        '<border>'
        '<left style="thin"><color rgb="FFD9D9D9"/></left>'
        '<right style="thin"><color rgb="FFD9D9D9"/></right>'
        '<top style="thin"><color rgb="FFD9D9D9"/></top>'
        '<bottom style="thin"><color rgb="FFD9D9D9"/></bottom>'
        "</border>"
        "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="7">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1"/>'
        '<xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFill="1"/>'
        '<xf numFmtId="164" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1"/>'
        '<xf numFmtId="164" fontId="0" fillId="4" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1"/>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>'
        "</cellXfs>"
        "</styleSheet>"
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Modelos_3D" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )

    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        "</Relationships>"
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )

    with zipfile.ZipFile(XLSX_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def sincronizar() -> dict:
    existentes = carregar_csv_existente()
    anuncios = carregar_anuncios()
    historico = []
    if HISTORICO_PATH.exists():
        historico = json.loads(HISTORICO_PATH.read_text(encoding="utf-8")).get("processados", [])

    mapa: dict[str, dict] = dict(existentes)

    for item in historico:
        url = (item.get("url") or "").strip().rstrip("/")
        if not url:
            continue
        atual = dict(mapa.get(url, {c: "" for c in COLUNAS}))
        data_iso = (item.get("data") or "")[:10]
        if data_iso and not atual.get("Data"):
            atual["Data"] = data_iso
        atual["Status"] = item.get("status", atual.get("Status", ""))
        atual["Site_Fonte"] = atual.get("Site_Fonte") or detectar_site(url)
        atual["Link_Modelo"] = url
        if not atual.get("Titulo_Original"):
            atual["Titulo_Original"] = item.get("titulo", "")
        motivo = item.get("motivo", "")
        if motivo:
            atual["Anotacoes"] = motivo

        # Extrair metricas citadas no motivo quando nao houver anuncio.json
        for k, v in extrair_metricas_texto(motivo).items():
            if not atual.get(k):
                atual[k] = v

        # Sobrescrever/enriquecer com dados exatos do anuncio.json se existir
        if url in anuncios:
            for k, v in anuncios[url].items():
                if v:
                    atual[k] = v

        mapa[url] = atual

    # Garante tambem eventuais anuncios ainda nao presentes em historico.json
    for url, ad in anuncios.items():
        if url not in mapa:
            linha = {c: "" for c in COLUNAS}
            linha.update(ad)
            linha["Status"] = linha.get("Status") or "preparado"
            mapa[url] = linha

    ordem_status = {"publicado": 4, "rascunho": 3, "preparado": 2, "candidato": 1, "descartado": 0}
    linhas = sorted(
        mapa.values(),
        key=lambda r: (
            ordem_status.get((r.get("Status") or "").lower(), 0),
            r.get("Data") or "",
            r.get("Titulo_Original") or "",
        ),
        reverse=True,
    )
    salvar_csv(linhas)
    salvar_xlsx(linhas)
    return {"ok": True, "total_linhas": len(linhas), "csv": str(CSV_PATH), "xlsx": str(XLSX_PATH)}


def adicionar_ou_atualizar(args: argparse.Namespace) -> dict:
    existentes = carregar_csv_existente()
    url = args.url.strip().rstrip("/")
    linha = dict(existentes.get(url, {c: "" for c in COLUNAS}))

    linha["Data"] = args.data or linha.get("Data") or datetime.now().strftime("%Y-%m-%d")
    linha["Status"] = args.status or linha.get("Status") or ""
    linha["Site_Fonte"] = args.site or linha.get("Site_Fonte") or detectar_site(url)
    linha["Link_Modelo"] = url
    if args.titulo_original:
        linha["Titulo_Original"] = args.titulo_original
    if args.titulo_shopee:
        linha["Titulo_Shopee"] = args.titulo_shopee
    if args.peso_g is not None:
        linha["Peso_g"] = str(args.peso_g)
    if args.tempo_h is not None:
        linha["Tempo_Impressao_h"] = str(args.tempo_h)
    if args.dimensoes:
        linha["Dimensoes"] = args.dimensoes
    if args.custo_filamento is not None:
        linha["Custo_Filamento_BRL"] = str(args.custo_filamento)
    if args.custo_total is not None:
        linha["Custo_Total_BRL"] = str(args.custo_total)
    if args.preco_shopee is not None:
        linha["Preco_Shopee_BRL"] = str(args.preco_shopee)
    if args.lucro is not None:
        linha["Lucro_Liquido_BRL"] = str(args.lucro)
    if args.margem is not None:
        linha["Margem_Liquida_Pct"] = str(args.margem)
    if args.id_shopee:
        linha["ID_Shopee"] = args.id_shopee
    if args.pasta:
        linha["Pasta_Anuncio"] = args.pasta
    if args.anotacoes:
        linha["Anotacoes"] = args.anotacoes

    existentes[url] = linha
    ordem_status = {"publicado": 4, "rascunho": 3, "preparado": 2, "candidato": 1, "descartado": 0}
    linhas = sorted(
        existentes.values(),
        key=lambda r: (
            ordem_status.get((r.get("Status") or "").lower(), 0),
            r.get("Data") or "",
            r.get("Titulo_Original") or "",
        ),
        reverse=True,
    )
    salvar_csv(linhas)
    salvar_xlsx(linhas)
    return {"ok": True, "registro": linha, "total_linhas": len(linhas), "xlsx": str(XLSX_PATH), "csv": str(CSV_PATH)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Gerencia a planilha de modelos 3D e anuncios Shopee.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("sync", help="Sincroniza planilha_modelos.xlsx e .csv com historico.json e anuncios/.")

    p_add = sub.add_parser("add", help="Adiciona ou atualiza um modelo diretamente na planilha.")
    p_add.add_argument("--url", required=True)
    p_add.add_argument("--status", choices=["publicado", "rascunho", "preparado", "descartado", "candidato"], required=True)
    p_add.add_argument("--data", default=None)
    p_add.add_argument("--site", default=None)
    p_add.add_argument("--titulo-original", default=None)
    p_add.add_argument("--titulo-shopee", default=None)
    p_add.add_argument("--peso-g", type=float, default=None)
    p_add.add_argument("--tempo-h", type=float, default=None)
    p_add.add_argument("--dimensoes", default=None)
    p_add.add_argument("--custo-filamento", type=float, default=None)
    p_add.add_argument("--custo-total", type=float, default=None)
    p_add.add_argument("--preco-shopee", type=float, default=None)
    p_add.add_argument("--lucro", type=float, default=None)
    p_add.add_argument("--margem", type=float, default=None)
    p_add.add_argument("--id-shopee", default=None)
    p_add.add_argument("--pasta", default=None)
    p_add.add_argument("--anotacoes", default=None)

    args = parser.parse_args()
    if args.cmd == "sync":
        res = sincronizar()
    else:
        res = adicionar_ou_atualizar(args)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
