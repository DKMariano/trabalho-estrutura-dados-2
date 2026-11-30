"""
DGB SIM — Persistência da rede internacional (Etapa 3).

Lê o arquivo rede.json, que guarda as conexões entre os países. Os países
(vértices do Grafo) não ficam neste arquivo: vêm da Tabela Hash.

Este módulo só lê. Quem valida o conteúdo das conexões é a classe Grafo.
"""

import json
from decimal import Decimal
from pathlib import Path

# Aponta para dgb_sim/arquivos/rede.json.
CAMINHO_REDE = Path(__file__).resolve().parent / "rede.json"


def carregar_rede(caminho=None):
    """
    Lê o rede.json e devolve o dicionário inteiro do arquivo.

    Recebe o caminho do arquivo (opcional; sem ele, usa CAMINHO_REDE). O
    parâmetro existe para os testes usarem uma cópia temporária.

    Os números com casa decimal (o custo, em UC) chegam como Decimal, para a
    soma da rota ser exata. Os números inteiros continuam inteiros.

    Lança OSError se o arquivo não existir ou não puder ser lido, e ValueError
    se o conteúdo não for um JSON válido, se a raiz não for um objeto ou se a
    chave "conexoes" faltar ou não for uma lista. Não grava nada.
    """
    arquivo_rede = CAMINHO_REDE if caminho is None else Path(caminho)

    with arquivo_rede.open("r", encoding="utf-8") as arquivo:
        # JSONDecodeError e UnicodeDecodeError já são subclasses de ValueError.
        rede = json.load(arquivo, parse_float=Decimal)

    if not isinstance(rede, dict):
        raise ValueError("O arquivo da rede deve conter um objeto JSON.")

    # Sem esta checagem, a ausência da chave viraria KeyError no app.py, que
    # só trata OSError e ValueError.
    if not isinstance(rede.get("conexoes"), list):
        raise ValueError("O arquivo da rede deve ter a chave \"conexoes\" com uma lista.")

    return rede
