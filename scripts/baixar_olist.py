"""Baixa o dataset Olist do Kaggle para data/ e confere se veio completo.

Uso (na raiz do repositório, só biblioteca padrão):
    python scripts/baixar_olist.py               # baixa, extrai e confere
    python scripts/baixar_olist.py --so-conferir # só confere o que está em data/
"""

import argparse
import csv
import io
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

URL = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
DESTINO = Path(__file__).resolve().parent.parent / "data"

ARQUIVOS = (
    "olist_customers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_orders_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
)


def extrair(origem, destino: Path) -> None:
    """Extrai apenas os 9 CSVs esperados, ignorando qualquer outro caminho."""
    destino.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(origem) as pacote:
        faltando = set(ARQUIVOS) - set(pacote.namelist())
        if faltando:
            raise ValueError(f"arquivos ausentes no zip: {sorted(faltando)}")
        for nome in ARQUIVOS:
            with pacote.open(nome) as entrada, open(destino / nome, "wb") as saida:
                shutil.copyfileobj(entrada, saida)


def contar(caminho: Path) -> tuple[int, int]:
    """Retorna (registros, linhas físicas), ambos sem o cabeçalho.

    São diferentes quando há quebra de linha dentro de um campo entre aspas,
    como nos comentários de avaliação. O que vale na reconciliação é registros.
    """
    texto = caminho.read_bytes().decode("utf-8-sig")
    registros = sum(1 for linha in csv.reader(io.StringIO(texto, newline="")) if linha)
    return registros - 1, len(texto.rstrip("\r\n").split("\n")) - 1


def conferir(destino: Path) -> bool:
    ok = True
    print(f"{'arquivo':<42}{'registros':>12}{'linhas':>12}")
    for nome in ARQUIVOS:
        caminho = destino / nome
        if not caminho.exists():
            print(f"{nome:<42}{'AUSENTE':>12}")
            ok = False
            continue
        registros, linhas = contar(caminho)
        print(f"{nome:<42}{registros:>12}{linhas:>12}")
        if registros <= 0:
            print("  ^ arquivo sem dados")
            ok = False
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="Baixa e confere o dataset Olist")
    parser.add_argument("--so-conferir", action="store_true")
    args = parser.parse_args()

    if not args.so_conferir:
        print("Baixando do Kaggle...")
        with tempfile.TemporaryFile() as tmp:
            with urllib.request.urlopen(URL, timeout=120) as resposta:
                shutil.copyfileobj(resposta, tmp)
            extrair(tmp, DESTINO)

    if conferir(DESTINO):
        print("OK: 9 arquivos presentes.")
        return 0
    print("ERRO: conferência falhou.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
