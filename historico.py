import argparse
import json
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
HISTORICO_PATH = BASE_DIR / "historico.json"


def carregar() -> dict:
    if not HISTORICO_PATH.exists():
        return {"processados": []}
    with open(HISTORICO_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def salvar(dados: dict) -> None:
    with open(HISTORICO_PATH, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Gerencia historico de modelos do MakerWorld.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_check = sub.add_parser("check", help="Verifica se URL/ID ja foi processado.")
    p_check.add_argument("--url", required=True)

    p_add = sub.add_parser("add", help="Registra URL/ID processado ou descartado.")
    p_add.add_argument("--url", required=True)
    p_add.add_argument("--titulo", required=True)
    p_add.add_argument("--status", choices=["publicado", "rascunho", "preparado", "descartado"], required=True)
    p_add.add_argument("--motivo", default="")

    p_list = sub.add_parser("list", help="Lista ultimos registros.")
    p_list.add_argument("--limit", type=int, default=20)

    args = parser.parse_args()
    dados = carregar()

    if args.cmd == "check":
        urls = {item["url"].rstrip("/") for item in dados.get("processados", [])}
        ja_existe = args.url.rstrip("/") in urls
        print(json.dumps({"ja_processado": ja_existe, "url": args.url}, ensure_ascii=False))
    elif args.cmd == "add":
        registro = {
            "url": args.url.rstrip("/"),
            "titulo": args.titulo,
            "status": args.status,
            "motivo": args.motivo,
            "data": datetime.now().isoformat(timespec="seconds"),
        }
        dados.setdefault("processados", []).append(registro)
        salvar(dados)
        try:
            import planilha
            planilha.sincronizar()
        except Exception:
            pass
        print(json.dumps({"ok": True, "registro": registro}, ensure_ascii=False))
    elif args.cmd == "list":
        itens = dados.get("processados", [])[-args.limit :]
        print(json.dumps(itens, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
