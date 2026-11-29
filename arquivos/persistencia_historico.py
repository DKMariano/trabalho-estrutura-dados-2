"""
DGB SIM — Persistência do histórico de consultas (diferencial, Etapa 3).

Contrato da seção 4.9 do Planejamento (D-09, B-10):
- carregar_historico(caminho=None) -> list
- registrar_consulta(cliente_id, rota, caminho=None) -> dict
- buscar_consulta(registro_id, cliente_id, caminho=None) -> dict ou None

Só a Minha conectividade grava, e só consultas que encontraram rota.
O parâmetro "caminho" permite que os testes usem uma cópia temporária.
"""

import json
from pathlib import Path
from datetime import datetime

CAMINHO_HISTORICO = Path(__file__).resolve().parent / "historico.json"


def carregar_historico(caminho=None):
    """Lista de registros; lista vazia se o arquivo não existir."""
    caminho = Path(caminho) if caminho else CAMINHO_HISTORICO

    if not caminho.exists():
        return []

    with caminho.open("r", encoding="utf-8") as arquivo:
        return json.load(arquivo)


def registrar_consulta(cliente_id, rota, caminho=None):
    """
    Grava uma consulta com rota (formato 4.5.2, com a chave "nomes").
    Gravação simples (B-10). O custo é gravado como float com 2 casas.
    """
    caminho = Path(caminho) if caminho else CAMINHO_HISTORICO
    historico = carregar_historico(caminho)
    nomes = rota.get("nomes", {})

    registro = {
        "id": max((item["id"] for item in historico), default=0) + 1,
        "cliente_id": int(cliente_id),
        "data": datetime.now().isoformat(timespec="seconds"),
        "origem": rota["origem"],
        "origem_nome": nomes.get(rota["origem"], rota["origem"]),
        "destino": rota["destino"],
        "destino_nome": nomes.get(rota["destino"], rota["destino"]),
        "criterio": rota["criterio"],
        "caminho": rota["caminho"],
        "saltos": rota["saltos"],
        "latencia_total_ms": rota["latencia_total_ms"],
        "custo_total_uc": float(round(rota["custo_total_uc"], 2)),
    }

    historico.append(registro)

    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(historico, arquivo, ensure_ascii=False, indent=4)

    return registro


def buscar_consulta(registro_id, cliente_id, caminho=None):
    """Registro pelo id, só se pertencer ao cliente (exibição depois do PRG)."""
    try:
        registro_id = int(registro_id)
        cliente_id = int(cliente_id)
    except (TypeError, ValueError):
        return None

    for registro in carregar_historico(caminho):
        if registro["id"] == registro_id and registro["cliente_id"] == cliente_id:
            return registro

    return None