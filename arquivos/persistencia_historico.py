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


# ATENÇÃO!!
# Bruno, este arquivo foi adaptado ao novo contrato do histórico (seção 4.9).
#
# Funções ALTERADAS:
#   - carregar_historico(caminho=None): ganhou o parâmetro "caminho", para os
#     testes usarem uma cópia temporária (sem ele, usa o historico.json real).
#   - registrar_consulta(cliente_id, rota, caminho=None): agora recebe a rota
#     calculada pelo Grafo (formato 4.5.2, com a chave "nomes") e grava os
#     campos novos: saltos e custo_total_uc. Saíram custo_total_usd e demonstrativo.
#
# Função INCLUÍDA:
#   - buscar_consulta(registro_id, cliente_id, caminho=None): devolve o registro
#     só se ele for do cliente; é usada para exibir a consulta depois do PRG.
#
# HISTÓRICO APAGADO: os 37 registros antigos do arquivos/historico.json foram
# apagados, como pede a D-09 (eram fictícios: passavam por FR e usavam USD;
# continuam acessíveis no histórico do git). O arquivo agora tem só consultas
# no formato novo, gravadas pela Minha conectividade nos testes de validação.
#
# Por favor, revise e corrija o que for preciso.
# Obs: lembre de excluir do código comentários que não são importantes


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
