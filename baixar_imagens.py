import argparse
import json
import shutil
import urllib.request
from pathlib import Path


def baixar(urls: list[str], pasta_destino: Path) -> list[dict]:
    pasta_destino.mkdir(parents=True, exist_ok=True)
    resultados = []
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
    }
    for idx, url in enumerate(urls, start=1):
        ext = ".jpg"
        lower = url.lower().split("?")[0]
        for cand in (".png", ".webp", ".jpeg", ".jpg"):
            if lower.endswith(cand):
                ext = cand
                break
        destino = pasta_destino / f"original_{idx:02d}{ext}"
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = resp.read()
            destino.write_bytes(data)
            resultados.append({"url": url, "arquivo": str(destino), "bytes": len(data), "ok": True})
        except Exception as exc:
            resultados.append({"url": url, "arquivo": str(destino), "ok": False, "erro": str(exc)})
    return resultados


def copiar_local(arquivos: list[str], pasta_destino: Path, prefixo: str = "editada") -> list[dict]:
    pasta_destino.mkdir(parents=True, exist_ok=True)
    resultados = []
    for idx, src_str in enumerate(arquivos, start=1):
        src = Path(src_str)
        if not src.exists():
            resultados.append({"origem": src_str, "ok": False, "erro": "Arquivo nao encontrado"})
            continue
        ext = src.suffix or ".jpg"
        destino = pasta_destino / f"{prefixo}_{idx:02d}{ext}"
        shutil.copy2(src, destino)
        resultados.append({"origem": str(src), "arquivo": str(destino), "bytes": destino.stat().st_size, "ok": True})
    return resultados


def main() -> None:
    parser = argparse.ArgumentParser(description="Baixa ou copia imagens para a pasta do anuncio.")
    parser.add_argument("--destino", required=True, help="Pasta de destino do anuncio")
    parser.add_argument("--urls", nargs="+", help="URLs das imagens originais")
    parser.add_argument("--copiar-local", nargs="+", help="Caminhos locais gerados pelo image-generator")
    parser.add_argument("--prefixo", default="editada", help="Prefixo para imagens copiadas")
    args = parser.parse_args()

    saida: dict = {}
    destino = Path(args.destino)
    if args.urls:
        saida["downloads"] = baixar(args.urls, destino)
    if args.copiar_local:
        saida["copias"] = copiar_local(args.copiar_local, destino, args.prefixo)
    if not args.urls and not args.copiar_local:
        parser.error("Informe --urls ou --copiar-local")

    print(json.dumps(saida, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
